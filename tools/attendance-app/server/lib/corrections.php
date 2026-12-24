<?php
/**
 * 打刻の訂正・削除の共通処理(スタッフの申請 → 管理者の承認、管理者の直接訂正)。
 */
declare(strict_types=1);

require_once __DIR__ . '/GoogleSheetsClient.php';
require_once __DIR__ . '/geocode.php';

const CORRECTION_TYPE_LABELS = ['wakeup' => '起床確認', 'checkin' => '出勤確認', 'move' => '移動確認', 'checkout' => '退勤確認'];

/** 訂正対象にできる期間(当月+前月、日本時間)の UTC 範囲 */
function correction_window_utc(): array
{
    $jst = new DateTimeZone('Asia/Tokyo');
    $utc = new DateTimeZone('UTC');
    $start = (new DateTime('first day of this month 00:00:00', $jst))->modify('-1 month');
    $end = (new DateTime('first day of next month 00:00:00', $jst));
    return [
        (clone $start)->setTimezone($utc)->format('Y-m-d H:i:s'),
        (clone $end)->setTimezone($utc)->format('Y-m-d H:i:s'),
    ];
}

function utc_to_jst_string(string $utc): string
{
    return (new DateTime($utc, new DateTimeZone('UTC')))->setTimezone(new DateTimeZone('Asia/Tokyo'))->format('Y-m-d H:i:s');
}

/** "YYYY-MM-DD HH:MM" or "YYYY-MM-DDTHH:MM"(日本時間)を UTC の DB 形式に */
function jst_input_to_utc(string $jst): ?string
{
    $jst = str_replace('T', ' ', trim($jst));
    if (!preg_match('/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?$/', $jst)) {
        return null;
    }
    try {
        return (new DateTime($jst, new DateTimeZone('Asia/Tokyo')))->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d H:i:s');
    } catch (Throwable $e) {
        return null;
    }
}

/** 記録(DB行)を申請・表示用の配列に */
function correction_snapshot(array $r): array
{
    return [
        'type' => $r['type'],
        'label' => $r['label'],
        'time_jst' => utc_to_jst_string($r['recorded_at']),
        'transport_method' => $r['transport_method'],
        'route' => $r['route'],
        'amount' => $r['amount'] !== null ? (int)$r['amount'] : null,
    ];
}

/**
 * 入力(after)を検証して正規化する。戻り値 [normalized, error]
 */
function correction_normalize_after(array $after): array
{
    $type = (string)($after['type'] ?? '');
    if (!isset(CORRECTION_TYPE_LABELS[$type])) {
        return [null, '種別が不正です'];
    }
    $utc = jst_input_to_utc((string)($after['time_jst'] ?? ''));
    if ($utc === null) {
        return [null, '日時の形式が不正です'];
    }
    $transport = isset($after['transport_method']) ? trim((string)$after['transport_method']) : '';
    $route = isset($after['route']) ? trim((string)$after['route']) : '';
    $amountRaw = $after['amount'] ?? null;
    $amount = ($amountRaw === null || $amountRaw === '') ? null : (int)$amountRaw;
    if (in_array($type, ['checkin', 'move', 'checkout'], true)) {
        if ($transport === '' || $route === '' || $amount === null) {
            return [null, '出勤・移動・退勤は移動手段・経路・金額が必要です'];
        }
    } else {
        $transport = $transport !== '' ? $transport : null;
        $route = $route !== '' ? $route : null;
    }
    return [[
        'type' => $type,
        'label' => CORRECTION_TYPE_LABELS[$type],
        'time_jst' => (new DateTime($utc, new DateTimeZone('UTC')))->setTimezone(new DateTimeZone('Asia/Tokyo'))->format('Y-m-d H:i:s'),
        'recorded_at_utc' => $utc,
        'transport_method' => $transport ?: null,
        'route' => $route ?: null,
        'amount' => $amount,
    ], null];
}

function correction_sheet_client(array $config): ?GoogleSheetsClient
{
    if (empty($config['google']['enabled'])) {
        return null;
    }
    return new GoogleSheetsClient(
        $config['google']['service_account_json'],
        $config['google']['spreadsheet_id'],
        $config['google']['sheet_range']
    );
}

/** シート1行分の値(save.php と同じ並び + L列 ルール確認 + M列 訂正) */
function correction_sheet_row(array $r, array $config, string $note): array
{
    $uploadsBase = rtrim($config['uploads_url_base'], '/');
    $lat = $r['lat'] !== null ? (float)$r['lat'] : null;
    $lng = $r['lng'] !== null ? (float)$r['lng'] : null;
    return [
        utc_to_jst_string($r['recorded_at']),
        $r['staff_name'],
        $r['label'],
        $r['transport_method'],
        $r['route'],
        $r['amount'] !== null ? (int)$r['amount'] : null,
        $r['address'],
        ($lat !== null && $lng !== null) ? maps_link($lat, $lng) : null,
        $r['accuracy_m'] !== null ? (int)$r['accuracy_m'] : null,
        $r['photo_path'] ? $uploadsBase . '/' . $r['photo_path'] : null,
        (int)$r['location_mismatch'] === 1 ? '⚠ 最寄駅から離れています' : '',
        !empty($r['rules_confirmed']) ? '確認済' : '',
        $note,
    ];
}

/**
 * 訂正を DB とシートに反映する。戻り値: ['sheet' => 'updated'|'appended'|'skipped'|'error: ...']
 */
function correction_apply_update(PDO $pdo, array $config, array $record, array $after): array
{
    $before = correction_snapshot($record);
    $stmt = $pdo->prepare(
        'UPDATE attendance_records
         SET type = :type, label = :label, recorded_at = :recorded_at, transport_method = :tm, route = :route, amount = :amount, corrected_at = UTC_TIMESTAMP()
         WHERE id = :id'
    );
    $stmt->execute([
        'type' => $after['type'],
        'label' => $after['label'],
        'recorded_at' => $after['recorded_at_utc'],
        'tm' => $after['transport_method'],
        'route' => $after['route'],
        'amount' => $after['amount'],
        'id' => (int)$record['id'],
    ]);
    $updated = $pdo->query('SELECT * FROM attendance_records WHERE id = ' . (int)$record['id'])->fetch();

    $sheet = 'skipped';
    try {
        $client = correction_sheet_client($config);
        if ($client) {
            $note = '訂正済(' . (new DateTime('now', new DateTimeZone('Asia/Tokyo')))->format('Y-m-d') . ')';
            $row = correction_sheet_row($updated, $config, $note);
            // 元の位置情報・写真・確認欄などは再生成しない。Sheets API は null のセルを保持する。
            // 日時、種別、移動手段、経路、金額の差分と M 列の訂正履歴だけを更新する。
            $changes = array_fill(0, count($row), null);
            foreach ([0 => 'recorded_at', 2 => 'label', 3 => 'transport_method', 4 => 'route', 5 => 'amount'] as $i => $field) {
                if ($record[$field] !== $updated[$field]) {
                    $changes[$i] = $row[$i] ?? '';
                }
            }
            $changes[12] = $note;
            $ok = $client->updateRowByKey($before['time_jst'], $record['staff_name'], $before['label'], $changes);
            if ($ok) {
                $sheet = 'updated';
            } else {
                $client->appendRows([$row]);
                $sheet = 'appended';
            }
            $pdo->prepare('UPDATE attendance_records SET sheet_synced = 1 WHERE id = :id')->execute(['id' => (int)$record['id']]);
        }
    } catch (Throwable $e) {
        $sheet = 'error: ' . $e->getMessage();
        @file_put_contents(__DIR__ . '/../sheets_debug.log', date('c') . ' correction update: ' . $e->getMessage() . "\n", FILE_APPEND);
    }
    return ['sheet' => $sheet];
}

/** 削除(論理削除)を DB とシートに反映する */
function correction_apply_delete(PDO $pdo, array $config, array $record): array
{
    $pdo->prepare('UPDATE attendance_records SET deleted_at = UTC_TIMESTAMP() WHERE id = :id')->execute(['id' => (int)$record['id']]);
    $sheet = 'skipped';
    try {
        $client = correction_sheet_client($config);
        if ($client) {
            $ok = $client->deleteRowByKey(utc_to_jst_string($record['recorded_at']), $record['staff_name'], $record['label']);
            $sheet = $ok ? 'deleted' : 'not_found';
        }
    } catch (Throwable $e) {
        $sheet = 'error: ' . $e->getMessage();
        @file_put_contents(__DIR__ . '/../sheets_debug.log', date('c') . ' correction delete: ' . $e->getMessage() . "\n", FILE_APPEND);
    }
    return ['sheet' => $sheet];
}

/** 申請レコードを表示用に整形 */
function correction_format_request(array $q, ?array $account = null): array
{
    return [
        'id' => (int)$q['id'],
        'record_id' => (int)$q['record_id'],
        'login_id' => $q['login_id'],
        'staff_name' => $account['display_name'] ?? ($q['staff_name'] ?? $q['login_id']),
        'area' => $account['area'] ?? ($q['area'] ?? null),
        'request_type' => $q['request_type'],
        'status' => $q['status'],
        'before' => json_decode($q['before_json'], true),
        'after' => $q['after_json'] !== null ? json_decode($q['after_json'], true) : null,
        'reason' => $q['reason'],
        'reject_reason' => $q['reject_reason'],
        'processed_by' => $q['processed_by'],
        'processed_at' => $q['processed_at'] !== null ? utc_to_jst_string($q['processed_at']) : null,
        'created_at' => utc_to_jst_string($q['created_at']),
    ];
}
