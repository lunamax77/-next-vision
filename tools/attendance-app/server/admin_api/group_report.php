<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
require __DIR__ . '/../lib/db.php';
require __DIR__ . '/../lib/group_report.php';
require __DIR__ . '/../lib/audit.php';
audit_log('admin_access', ['script' => basename(__FILE__), 'method' => $_SERVER['REQUEST_METHOD'] ?? '']);
if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
    http_response_code(405);
    exit;
}
try {
    $db = attendance_db(require __DIR__ . '/../config.php');
    $now = new DateTimeImmutable('now', new DateTimeZone('Asia/Tokyo'));
    $day = $now->setTime(0, 0);
    $q = $db->prepare('SELECT slot_jst, status, wakeup_count, checkin_count FROM group_report_delivery
        WHERE slot_jst >= ? AND slot_jst < ? ORDER BY slot_jst');
    $q->execute([$day->format('Y-m-d H:i:s'), $day->modify('+1 day')->format('Y-m-d H:i:s')]);
    $results = [];
    foreach ($q as $row) {
        $results[substr($row['slot_jst'], 11, 5)] = $row;
    }
    $slots = [];
    foreach (GROUP_REPORT_TIMES as $time) {
        $date = new DateTimeImmutable($day->format('Y-m-d') . ' ' . $time, $day->getTimezone());
        $slots[$time] = $results[$time] ?? ['status' => $now < $date->modify('+5 minutes') ? 'waiting' : 'missing'];
    }
    $preview = group_report_build($db, min($now, $date));
    echo json_encode(['ok' => true, 'to' => GROUP_REPORT_TO, 'slots' => $slots, 'preview' => $preview['body']], JSON_UNESCAPED_UNICODE);
} catch (Throwable $e) {
    http_response_code(500);
    echo '{"ok":false}';
}
