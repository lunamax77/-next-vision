<?php
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
require __DIR__ . '/../lib/db.php';
require __DIR__ . '/../lib/staff_session.php';
$config = require __DIR__ . '/../config.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || empty($config['app_token'])
    || !hash_equals($config['app_token'], $_SERVER['HTTP_X_APP_TOKEN'] ?? '')) {
    http_response_code(403);
    echo '{"ok":false}';
    exit;
}
try {
    staff_forget_session(attendance_db($config));
    staff_set_cookie('', 1);
    echo '{"ok":true}';
} catch (Throwable $e) {
    http_response_code(503);
    echo '{"ok":false}';
}
