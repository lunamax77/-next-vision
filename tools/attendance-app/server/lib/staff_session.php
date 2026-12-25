<?php
declare(strict_types=1);

// Cookieは勤怠スタッフAPIだけに送る。DBには照合用のハッシュのみを置く。
const STAFF_COOKIE = '__Secure-attendance-session';
const STAFF_LIFETIME = 86400;

function staff_cookie_hash(): string
{
    $value = $_COOKIE[STAFF_COOKIE] ?? null;
    return is_string($value) && preg_match('/^[a-f0-9]{64}$/D', $value) ? hash('sha256', $value) : '';
}

function staff_set_cookie(string $value, int $expiry): void
{
    if (!setcookie(STAFF_COOKIE, $value, [
        'expires' => $expiry,
        'path' => rtrim(dirname($_SERVER['SCRIPT_NAME']), '/') . '/',
        'secure' => true,
        'httponly' => true,
        'samesite' => 'Strict',
    ])) {
        throw new RuntimeException('session cookie unavailable');
    }
}

function staff_forget_session(PDO $db): void
{
    $hash = staff_cookie_hash();
    if ($hash !== '') {
        $db->prepare('DELETE FROM staff_sessions WHERE token_hash=?')->execute([$hash]);
    }
}

function staff_start_session(PDO $db, int $account, int $lifetime): void
{
    $secret = bin2hex(random_bytes(32));
    $expiry = time() + max(1, min(STAFF_LIFETIME, $lifetime));
    staff_forget_session($db);
    $db->prepare('INSERT INTO staff_sessions (token_hash,account_id,expires_at) VALUES (?,?,?)')
        ->execute([hash('sha256', $secret), $account, gmdate('Y-m-d H:i:s', $expiry)]);
    staff_set_cookie($secret, $expiry);
}

function staff_require_session(PDO $db, string $loginId): void
{
    $hash = staff_cookie_hash();
    if ($hash !== '') {
        $stmt = $db->prepare('SELECT a.login_id FROM staff_sessions s JOIN staff_accounts a ON a.id=s.account_id
            WHERE s.token_hash=? AND s.expires_at>? AND a.is_active=1');
        $stmt->execute([$hash, gmdate('Y-m-d H:i:s')]);
        $owner = $stmt->fetchColumn();
        if (is_string($owner) && $owner !== '' && $owner === $loginId) {
            return;
        }
    }
    respond(401, ['ok'=>false, 'code'=>'login_required',
        'error'=>'再ログインしてください。未送信の打刻は同じIDでログインすると再送します。']);
}
