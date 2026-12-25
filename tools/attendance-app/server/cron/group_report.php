<?php
declare(strict_types=1);

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}
require __DIR__ . '/../lib/db.php';
require __DIR__ . '/../lib/mailer.php';
require __DIR__ . '/../lib/group_report.php';

$slot = group_report_slot(new DateTimeImmutable('now'));
if (!$slot) {
    exit;
}
$prefix = 'group-report ' . $slot->format('Y-m-d H:i') . ' JST ';
try {
    $config = require __DIR__ . '/../config.php';
    $db = attendance_db($config);
    $result = group_report_send($db, $slot, $config['notify_from'] ?? 'attendance@d-creation-o.com', 'send_notification_mail');
    echo $prefix . $result . "\n";
    exit($result === 'failed' ? 1 : 0);
} catch (Throwable $e) {
    echo $prefix . 'error ' . get_class($e) . ' ' . $e->getCode() . "\n";
    exit(1);
}
