<?php
declare(strict_types=1);

header('Cache-Control: no-store');
header('Content-Type: application/json; charset=utf-8');

require __DIR__ . '/../lib/db.php';
require __DIR__ . '/../lib/staff_session.php';
require __DIR__ . '/../lib/audit.php';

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

// 旧JSはログイン成功時に必ずパスワードを平文保存する。新規保存を防ぐため更新を促す。
// これは画面の互換性確認のみ。認証そのものにはパスワードとサーバーセッションを使う。
if (($_SERVER['HTTP_X_ATTENDANCE_CLIENT'] ?? '') !== '2') {
    respond(409, ['ok'=>false, 'error'=>'画面を再読み込みしてください。ホーム画面のアプリは一度閉じて開き直してください。未送信の打刻は同じIDで再送できます。']);
}

$raw = file_get_contents('php://input');
$input = json_decode($raw, true);
if (!is_array($input)) {
    respond(400, ['ok' => false, 'error' => 'invalid json body']);
}

$loginId = trim((string)($input['login_id'] ?? ''));
$password = (string)($input['password'] ?? '');
if ($loginId === '' || $password === '') {
    respond(400, ['ok' => false, 'error' => 'IDとパスワードを入力してください']);
}

try {
    $pdo = attendance_db($config);
    $pdo->prepare('DELETE FROM staff_sessions WHERE expires_at<=?')->execute([gmdate('Y-m-d H:i:s')]);
    $pdo->beginTransaction();
    $stmt = $pdo->prepare(
        'SELECT id, login_id, password_hash, display_name, nearest_station, is_active FROM staff_accounts WHERE login_id = :login_id FOR UPDATE'
    );
    $stmt->execute(['login_id' => $loginId]);
    $row = $stmt->fetch();
} catch (Throwable $e) {
    error_log('login.php DB error: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => 'db error']);
}

if (!$row || (int)$row['is_active'] !== 1 || !password_verify($password, $row['password_hash'])) {
    $pdo->rollBack();
    audit_log('login_failed', ['login_id' => $loginId]);
    respond(401, ['ok' => false, 'error' => 'IDまたはパスワードが違います']);
}

try {
    // 旧版の有効なログインから移行するとき、24時間の期限を延長しない。
    $lifetime = (int)($input['remaining_seconds'] ?? STAFF_LIFETIME);
    staff_start_session($pdo, (int)$row['id'], $lifetime);
    $pdo->commit();
} catch (Throwable $e) {
    if ($pdo->inTransaction()) $pdo->rollBack();
    respond(503, ['ok' => false, 'error' => 'ログインを完了できませんでした。通信を確認して再度お試しください。']);
}

$loginId = $row['login_id'];
audit_log('login_ok', ['login_id' => $loginId]);
respond(200, [
    'ok' => true,
    'authenticated' => true,
    'login_id' => $loginId,
    'display_name' => $row['display_name'],
    'nearest_station' => $row['nearest_station'],
]);
