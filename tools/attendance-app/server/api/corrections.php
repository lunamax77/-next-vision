<?php
/**
 * スタッフ用: 訂正申請の一覧(GET)と新規申請(POST)。
 */
declare(strict_types=1);

header('Cache-Control: no-store');
header('Content-Type: application/json; charset=utf-8');

require __DIR__ . '/../lib/db.php';
require_once __DIR__ . '/../lib/staff_session.php';
require __DIR__ . '/../lib/audit.php';
require __DIR__ . '/../lib/mailer.php';
require __DIR__ . '/../lib/corrections.php';

function respond(int $status, array $body): void
{
    http_response_code($status);
    echo json_encode($body, JSON_UNESCAPED_UNICODE);
    exit;
}

$configPath = __DIR__ . '/../config.php';
if (!is_readable($configPath)) {
    respond(500, ['ok' => false, 'error' => 'server not configured (config.php missing)']);
}
$config = require $configPath;

$token = $_SERVER['HTTP_X_APP_TOKEN'] ?? '';
if (!hash_equals($config['app_token'], $token)) {
    audit_log('api_token_invalid', ['script' => basename(__FILE__)]);
    respond(401, ['ok' => false, 'error' => 'invalid app token']);
}

try {
    $pdo = attendance_db($config);
} catch (Throwable $e) {
    respond(500, ['ok' => false, 'error' => 'db error']);
}

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    $loginId = trim((string)($_GET['login_id'] ?? ''));
    staff_require_session($pdo, $loginId);
    if ($loginId === '') {
        respond(400, ['ok' => false, 'error' => 'missing login_id']);
    }
    try {
        $stmt = $pdo->prepare(
            'SELECT * FROM correction_requests WHERE login_id = :l AND created_at >= (UTC_TIMESTAMP() - INTERVAL 70 DAY)
             ORDER BY created_at DESC LIMIT 100'
        );
        $stmt->execute(['l' => $loginId]);
        $rows = $stmt->fetchAll();
    } catch (Throwable $e) {
        respond(200, ['ok' => true, 'requests' => [], 'note' => 'db not migrated']);
    }
    respond(200, ['ok' => true, 'requests' => array_map('correction_format_request', $rows)]);
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    respond(405, ['ok' => false, 'error' => 'method not allowed']);
}

$input = json_decode(file_get_contents('php://input') ?: '', true);
if (!is_array($input)) {
    respond(400, ['ok' => false, 'error' => 'invalid json']);
}
$loginId = trim((string)($input['login_id'] ?? ''));
staff_require_session($pdo, $loginId);
$recordId = (int)($input['record_id'] ?? 0);
$requestType = (string)($input['request_type'] ?? 'update');
$reason = mb_substr(trim((string)($input['reason'] ?? '')), 0, 500);
if ($loginId === '' || $recordId <= 0) {
    respond(400, ['ok' => false, 'error' => 'missing login_id or record_id']);
}
if (!in_array($requestType, ['update', 'delete'], true)) {
    respond(400, ['ok' => false, 'error' => 'invalid request_type']);
}
if ($reason === '') {
    respond(400, ['ok' => false, 'error' => '申請理由を入力してください']);
}

try {
    $stmt = $pdo->prepare('SELECT * FROM attendance_records WHERE id = :id AND login_id = :l AND deleted_at IS NULL LIMIT 1');
    $stmt->execute(['id' => $recordId, 'l' => $loginId]);
    $record = $stmt->fetch();
    if (!$record) {
        respond(404, ['ok' => false, 'error' => '対象の打刻が見つかりません']);
    }
    [$wStart, $wEnd] = correction_window_utc();
    if ($record['recorded_at'] < $wStart || $record['recorded_at'] >= $wEnd) {
        respond(400, ['ok' => false, 'error' => '訂正できるのは当月と前月の打刻のみです']);
    }
    $stmt = $pdo->prepare("SELECT COUNT(*) FROM correction_requests WHERE record_id = :id AND status = 'pending'");
    $stmt->execute(['id' => $recordId]);
    if ((int)$stmt->fetchColumn() > 0) {
        respond(409, ['ok' => false, 'error' => 'この打刻には承認待ちの申請があります']);
    }

    $before = correction_snapshot($record);
    $after = null;
    if ($requestType === 'update') {
        [$after, $err] = correction_normalize_after(is_array($input['after'] ?? null) ? $input['after'] : []);
        if ($err !== null) {
            respond(400, ['ok' => false, 'error' => $err]);
        }
        $afterUtc = $after['recorded_at_utc'];
        if ($afterUtc < $wStart || $afterUtc >= $wEnd) {
            respond(400, ['ok' => false, 'error' => '訂正後の日時は当月または前月にしてください']);
        }
        unset($after['recorded_at_utc']);
    }

    $stmt = $pdo->prepare(
        'INSERT INTO correction_requests (record_id, login_id, request_type, status, before_json, after_json, reason)
         VALUES (:record_id, :login_id, :request_type, \'pending\', :before_json, :after_json, :reason)'
    );
    $stmt->execute([
        'record_id' => $recordId,
        'login_id' => $loginId,
        'request_type' => $requestType,
        'before_json' => json_encode($before, JSON_UNESCAPED_UNICODE),
        'after_json' => $after !== null ? json_encode($after, JSON_UNESCAPED_UNICODE) : null,
        'reason' => $reason,
    ]);
    $id = (int)$pdo->lastInsertId();
    audit_log('correction_requested', ['id' => $id, 'login_id' => $loginId, 'record_id' => $recordId, 'type' => $requestType]);

    // エリアの通知先にメール
    $mailSent = false;
    try {
        $acc = $pdo->prepare('SELECT display_name, area FROM staff_accounts WHERE login_id = :l');
        $acc->execute(['l' => $loginId]);
        $account = $acc->fetch() ?: ['display_name' => $record['staff_name'], 'area' => ''];
        $area = trim((string)($account['area'] ?? ''));
        if ($area !== '') {
            $r = $pdo->prepare('SELECT emails FROM area_notifications WHERE area = :a');
            $r->execute(['a' => $area]);
            $rule = $r->fetch();
            if ($rule) {
                $lines = [
                    '打刻の' . ($requestType === 'delete' ? '削除' : '訂正') . '申請がありました。管理画面「訂正申請」で承認または差し戻しをしてください。',
                    '',
                    '氏名: ' . $account['display_name'],
                    'エリア: ' . $area,
                    '対象: ' . $before['label'] . ' ' . $before['time_jst'],
                ];
                if ($after !== null) {
                    $lines[] = '訂正後: ' . $after['label'] . ' ' . $after['time_jst']
                        . ($after['route'] ? ' / ' . $after['route'] : '')
                        . ($after['amount'] !== null ? ' / ' . number_format($after['amount']) . '円' : '');
                }
                $lines[] = '理由: ' . $reason;
                $lines[] = '';
                $lines[] = '管理画面: ' . rtrim((string)($config['admin_url'] ?? ''), '/') . '/corrections.html';
                $mailSent = send_notification_mail(
                    parse_email_list($rule['emails']),
                    '【勤怠・訂正申請】' . $account['display_name'] . ' ' . $before['label'] . ' ' . $before['time_jst'],
                    implode("\n", $lines),
                    (string)($config['notify_from'] ?? 'attendance@localhost')
                );
            }
        }
    } catch (Throwable $e) {
        // メール失敗は申請自体の失敗にしない
    }

    respond(200, ['ok' => true, 'id' => $id, 'mail_sent' => $mailSent]);
} catch (Throwable $e) {
    error_log('corrections.php error: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => 'db error(DBの更新がまだの可能性があります)']);
}
