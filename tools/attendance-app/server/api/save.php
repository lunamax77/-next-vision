<?php
declare(strict_types=1);

header('Cache-Control: no-store');
header('Content-Type: application/json; charset=utf-8');

require __DIR__ . '/../lib/db.php';
require_once __DIR__ . '/../lib/staff_session.php';
require __DIR__ . '/../lib/audit.php';
require __DIR__ . '/../lib/GoogleSheetsClient.php';
require __DIR__ . '/../lib/geocode.php';
require __DIR__ . '/../lib/mailer.php';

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

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    respond(405, ['ok' => false, 'error' => 'method not allowed']);
}

$token = $_SERVER['HTTP_X_APP_TOKEN'] ?? '';
if (!hash_equals($config['app_token'], $token)) {
    audit_log('api_token_invalid', ['script' => basename(__FILE__)]);
    respond(401, ['ok' => false, 'error' => 'invalid app token']);
}

$raw = file_get_contents('php://input');
$input = json_decode($raw, true);
if (!is_array($input)) {
    respond(400, ['ok' => false, 'error' => 'invalid json body']);
}

$allowedTypes = ['wakeup', 'checkin', 'move', 'checkout'];
$loginId = trim((string)($input['login_id'] ?? ''));
$type = (string)($input['type'] ?? '');
$label = trim((string)($input['label'] ?? ''));
$time = (string)($input['time'] ?? '');
$lat = isset($input['lat']) ? (float)$input['lat'] : null;
$lng = isset($input['lng']) ? (float)$input['lng'] : null;
$accuracy = isset($input['accuracy']) ? (int)round((float)$input['accuracy']) : null;
$photoDataUrl = $input['photo'] ?? null;
$clientId = isset($input['client_id']) ? substr(trim((string)$input['client_id']), 0, 64) : '';
if ($clientId === '') $clientId = null;
$transportMethod = isset($input['transport_method']) && $input['transport_method'] !== null
    ? trim((string)$input['transport_method']) : null;
$route = isset($input['route']) && $input['route'] !== null ? trim((string)$input['route']) : null;
$amount = isset($input['amount']) && $input['amount'] !== null ? (int)$input['amount'] : null;
// 入店前のルール確認(出勤確認のみ。確認した項目の配列が送られてくる)
$rulesConfirmed = null;
if (isset($input['rules_confirmed']) && is_array($input['rules_confirmed']) && count($input['rules_confirmed']) > 0) {
    $rulesConfirmed = implode(' / ', array_map(static fn($v) => trim((string)$v), $input['rules_confirmed']));
    $rulesConfirmed = mb_substr($rulesConfirmed, 0, 500);
}
if ($transportMethod === '') $transportMethod = null;
if ($route === '') $route = null;

if ($loginId === '' || !in_array($type, $allowedTypes, true) || $label === '') {
    respond(400, ['ok' => false, 'error' => 'missing required fields']);
}

$typesRequiringTrip = ['checkin', 'move', 'checkout'];
if (in_array($type, $typesRequiringTrip, true) && ($transportMethod === null || $route === null || $amount === null)) {
    respond(400, ['ok' => false, 'error' => '移動手段・経路・金額は必須です']);
}

try {
    $pdo = attendance_db($config);
    staff_require_session($pdo, $loginId);
    $stmt = $pdo->prepare(
        'SELECT display_name, is_active, group_name, area, nearest_station, nearest_station_lat, nearest_station_lng
         FROM staff_accounts WHERE login_id = :login_id'
    );
    $stmt->execute(['login_id' => $loginId]);
    $account = $stmt->fetch();
} catch (Throwable $e) {
    error_log('attendance save.php account lookup error: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => 'db error']);
}

if (!$account || (int)$account['is_active'] !== 1) {
    respond(401, ['ok' => false, 'error' => 'アカウントが無効です。再度ログインしてください。']);
}
$staffName = $account['display_name'];

$recordedAt = date('Y-m-d H:i:s');
try {
    $dt = new DateTime($time !== '' ? $time : 'now');
    $recordedAt = $dt->format('Y-m-d H:i:s');
} catch (Exception $e) {
    // fall back to server time
}

// 重複防止: 端末が応答を受け取れず再送してきた場合、同じ打刻は登録しない。
//   1) 端末が付けたID(client_id)が同じ
//   2) 旧バージョンの端末向け: 同じ人・同じ種別・同じ秒の打刻
$existing = static function () use ($pdo, $loginId, $clientId, $type, $recordedAt) {
    $cols = 'id, address, lat, lng, location_mismatch, sheet_synced';
    if ($clientId !== null) {
        $stmt = $pdo->prepare("SELECT $cols FROM attendance_records WHERE login_id=? AND client_id=? LIMIT 1");
        $stmt->execute([$loginId, $clientId]);
        $row = $stmt->fetch();
        if ($row) return $row;
    }
    $stmt = $pdo->prepare("SELECT $cols FROM attendance_records WHERE login_id=? AND type=? AND recorded_at=? AND deleted_at IS NULL LIMIT 1");
    $stmt->execute([$loginId, $type, $recordedAt]);
    return $stmt->fetch();
};
$duplicate = static function (array $row): void {
    respond(200, [
        'ok'=>true, 'id'=>(int)$row['id'], 'duplicate'=>true,
        'sheet_synced'=>(bool)$row['sheet_synced'], 'address'=>$row['address'],
        'maps_url'=>($row['lat'] !== null && $row['lng'] !== null) ? maps_link((float)$row['lat'], (float)$row['lng']) : null,
        'location_mismatch'=>(bool)$row['location_mismatch'],
    ]);
};
try {
    if ($prior = $existing()) $duplicate($prior);
} catch (Throwable $e) {
    respond(503, ['ok'=>false, 'error'=>'重複確認に失敗しました。未送信のまま再試行します。']);
}

$address = null;
$mapsUrl = null;
if ($lat !== null && $lng !== null) {
    $mapsUrl = maps_link($lat, $lng);
    try {
        $address = reverse_geocode($lat, $lng);
    } catch (Throwable $e) {
        error_log('attendance save.php geocode error: ' . $e->getMessage());
        // 住所が取れなくても記録自体は続行する
    }
}

// 出勤・退勤確認時、登録した最寄駅から大きく離れた場所からの打刻は警告フラグを立てる
$locationMismatchThresholdM = 3000;
$locationMismatch = false;
$typesRequiringLocationCheck = ['checkin', 'checkout'];
if (
    in_array($type, $typesRequiringLocationCheck, true) &&
    $lat !== null && $lng !== null &&
    $account['nearest_station_lat'] !== null && $account['nearest_station_lng'] !== null
) {
    $distance = distance_meters(
        $lat,
        $lng,
        (float)$account['nearest_station_lat'],
        (float)$account['nearest_station_lng']
    );
    $locationMismatch = $distance > $locationMismatchThresholdM;
}

// 外部通信はロックの外。スタッフ単位で重複確認とINSERTだけを直列化する。
try {
    $pdo->beginTransaction();
    $lock = $pdo->prepare('SELECT id FROM staff_accounts WHERE login_id=? AND is_active=1 FOR UPDATE');
    $lock->execute([$loginId]);
    if (!$lock->fetchColumn()) {
        $pdo->rollBack();
        respond(401, ['ok'=>false, 'error'=>'再ログインしてください']);
    }
    staff_require_session($pdo, $loginId);
    if ($prior = $existing()) {
        $pdo->rollBack();
        $duplicate($prior);
    }

    $photoPath = null;
    $photoUrl = null;
    if (is_string($photoDataUrl) && strncmp($photoDataUrl, 'data:image/', 11) === 0) {
        if (strlen($photoDataUrl) > 4_000_000) {
            respond(400, ['ok' => false, 'error' => 'photo too large']);
        }
        [, $b64] = explode(',', $photoDataUrl, 2) + [1 => ''];
        $binary = base64_decode($b64, true);
        if ($binary === false) {
            respond(400, ['ok' => false, 'error' => 'invalid photo data']);
        }

        $subdir = date('Y/m');
        $dir = rtrim($config['uploads_dir'], '/') . '/' . $subdir;
        if (!is_dir($dir) && !mkdir($dir, 0755, true) && !is_dir($dir)) {
            respond(500, ['ok' => false, 'error' => 'failed to create upload dir']);
        }
        $filename = $type . '_' . date('YmdHis') . '_' . bin2hex(random_bytes(4)) . '.jpg';
        $fullPath = $dir . '/' . $filename;
        if (file_put_contents($fullPath, $binary) !== strlen($binary)) {
            throw new RuntimeException('photo write failed');
        }

        $photoPath = $subdir . '/' . $filename;
        $photoUrl = rtrim($config['uploads_url_base'], '/') . '/' . $subdir . '/' . $filename;
    }

    $params = [
        'login_id' => $loginId,
        'staff_name' => $staffName,
        'type' => $type,
        'label' => $label,
        'transport_method' => $transportMethod,
        'route' => $route,
        'amount' => $amount,
        'recorded_at' => $recordedAt,
        'lat' => $lat,
        'lng' => $lng,
        'address' => $address,
        'accuracy_m' => $accuracy,
        'photo_path' => $photoPath,
        'location_mismatch' => $locationMismatch ? 1 : 0,
    ];
    $params['client_id'] = $clientId;
    $params['rules_confirmed'] = $rulesConfirmed;
    $cols = array_keys($params);
    $sql = 'INSERT INTO attendance_records (' . implode(', ', $cols) . ') VALUES (:' . implode(', :', $cols) . ')';
    $pdo->prepare($sql)->execute($params);
    $id = (int)$pdo->lastInsertId();
    $pdo->commit();
} catch (Throwable $e) {
    if ($pdo->inTransaction()) {
        $pdo->rollBack();
        if (isset($fullPath) && is_file($fullPath)) @unlink($fullPath);
    }
    // 同時挿入の競合を成功扱いにするのは、原記録の存在を確認できた場合だけ。
    if ($e instanceof PDOException && (int)($e->errorInfo[1] ?? 0) === 1062) {
        if ($prior = $existing()) $duplicate($prior);
    }
    error_log('attendance save failed: ' . $e->getCode());
    respond(503, ['ok'=>false, 'error'=>'打刻を保存できませんでした。自動で再送します。']);
}

// recorded_at は UTC で保存しているので、人が読む場所(シート・メール)では日本時間に直す
$recordedAtJst = (new DateTime($recordedAt, new DateTimeZone('UTC')))
    ->setTimezone(new DateTimeZone('Asia/Tokyo'))
    ->format('Y-m-d H:i:s');

$sheetSynced = false;
if (!empty($config['google']['enabled'])) {
    try {
        $client = new GoogleSheetsClient(
            $config['google']['service_account_json'],
            $config['google']['spreadsheet_id'],
            $config['google']['sheet_range']
        );
        $client->appendRow([
            $recordedAtJst,
            $staffName,
            $label,
            $transportMethod,
            $route,
            $amount,
            $address,
            $mapsUrl,
            $accuracy,
            $photoUrl,
            $locationMismatch ? '⚠ 最寄駅から離れています' : '',
            $rulesConfirmed !== null ? '確認済' : '',
        ]);
        $sheetSynced = true;
        $pdo->prepare('UPDATE attendance_records SET sheet_synced = 1 WHERE id = :id')
            ->execute(['id' => $id]);
    } catch (Throwable $e) {
        error_log('attendance save.php Sheets sync error: ' . $e->getMessage());
        // サーバーのエラーログの場所が分からない環境向けに、一時的に専用ログにも書き出す
        @file_put_contents(
            __DIR__ . '/../sheets_debug.log',
            date('c') . ' ' . $e->getMessage() . "\n",
            FILE_APPEND
        );
        // DB保存はできているのでエラーにはしない
    }
}

// エリア別メール通知(管理画面「エリア別メール通知」で設定したエリアのみ)
$mailSent = false;
$area = trim((string)($account['area'] ?? ''));
if ($area !== '') {
    try {
        $stmt = $pdo->prepare('SELECT emails, notify_types FROM area_notifications WHERE area = :area');
        $stmt->execute(['area' => $area]);
        $rule = $stmt->fetch();
        if ($rule && in_array($type, explode(',', $rule['notify_types']), true)) {
            $recipients = parse_email_list($rule['emails']);
            [$subject, $body] = build_attendance_mail([
                'staff_name' => $staffName,
                'area' => $area,
                'group_name' => trim((string)($account['group_name'] ?? '')),
                'label' => $label,
                'time_jst' => $recordedAtJst,
                'transport_method' => $transportMethod,
                'route' => $route,
                'amount' => $amount,
                'address' => $address,
                'maps_url' => $mapsUrl,
                'photo_url' => $photoUrl,
                'location_mismatch' => $locationMismatch,
                'rules_confirmed' => $rulesConfirmed,
                'admin_url' => $config['admin_url'] ?? (rtrim(dirname($config['uploads_url_base'], 2), '/') . '/admin/'),
            ]);
            $from = $config['notify_from'] ?? ('attendance@' . ($_SERVER['SERVER_NAME'] ?? 'localhost'));
            $mailSent = send_notification_mail($recipients, $subject, $body, $from);
            if (!$mailSent) {
                @file_put_contents(__DIR__ . '/../sheets_debug.log', date('c') . " mail() failed for area {$area}\n", FILE_APPEND);
            }
        }
    } catch (Throwable $e) {
        error_log('attendance save.php mail error: ' . $e->getMessage());
        @file_put_contents(__DIR__ . '/../sheets_debug.log', date('c') . ' mail error: ' . $e->getMessage() . "\n", FILE_APPEND);
    }
}

respond(200, [
    'ok' => true,
    'id' => $id,
    'sheet_synced' => $sheetSynced,
    'mail_sent' => $mailSent,
    'address' => $address,
    'maps_url' => $mapsUrl,
    'location_mismatch' => $locationMismatch,
]);
