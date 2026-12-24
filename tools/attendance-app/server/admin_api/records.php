<?php
/**
 * 管理者用: スタッフの打刻一覧(直接訂正の対象を探す用)。
 *  GET ?login_id=xxx&month=YYYY-MM  または ?date=YYYY-MM-DD(全員)
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');

require __DIR__ . '/../lib/db.php';
require __DIR__ . '/../lib/audit.php';
audit_log('admin_access', ['script' => basename(__FILE__), 'method' => $_SERVER['REQUEST_METHOD'] ?? '']);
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
$pdo = attendance_db($config);

$jst = new DateTimeZone('Asia/Tokyo');
$utc = new DateTimeZone('UTC');
$loginId = trim((string)($_GET['login_id'] ?? ''));
$date = trim((string)($_GET['date'] ?? ''));
$month = trim((string)($_GET['month'] ?? ''));

if (preg_match('/^\d{4}-\d{2}-\d{2}$/', $date)) {
    $start = new DateTime($date . ' 00:00:00', $jst);
    $end = (clone $start)->modify('+1 day');
} elseif (preg_match('/^(\d{4})-(\d{2})$/', $month, $m)) {
    $start = new DateTime(sprintf('%s-%s-01 00:00:00', $m[1], $m[2]), $jst);
    $end = (clone $start)->modify('+1 month');
} else {
    $start = new DateTime('first day of this month 00:00:00', $jst);
    $end = (clone $start)->modify('+1 month');
}
$params = ['s' => (clone $start)->setTimezone($utc)->format('Y-m-d H:i:s'), 'e' => (clone $end)->setTimezone($utc)->format('Y-m-d H:i:s')];
$where = 'r.recorded_at >= :s AND r.recorded_at < :e AND r.deleted_at IS NULL';
if ($loginId !== '') {
    $where .= ' AND r.login_id = :l';
    $params['l'] = $loginId;
}
$stmt = $pdo->prepare(
    "SELECT r.id, r.login_id, r.staff_name, r.type, r.label, r.transport_method, r.route, r.amount, r.recorded_at, r.location_mismatch, r.corrected_at,
            (SELECT COUNT(*) FROM correction_requests q WHERE q.record_id = r.id AND q.status = 'pending') AS pending_count
     FROM attendance_records r WHERE $where ORDER BY r.recorded_at DESC LIMIT 500"
);
$stmt->execute($params);
$rows = array_map(static function (array $r): array {
    return [
        'id' => (int)$r['id'],
        'login_id' => $r['login_id'],
        'staff_name' => $r['staff_name'],
        'type' => $r['type'],
        'label' => $r['label'],
        'transport_method' => $r['transport_method'],
        'route' => $r['route'],
        'amount' => $r['amount'] !== null ? (int)$r['amount'] : null,
        'time_jst' => utc_to_jst_string($r['recorded_at']),
        'location_mismatch' => (int)$r['location_mismatch'] === 1,
        'corrected' => !empty($r['corrected_at']),
        'pending' => (int)$r['pending_count'] > 0,
    ];
}, $stmt->fetchAll());

$staff = $pdo->query('SELECT login_id, display_name, group_name FROM staff_accounts WHERE is_active = 1 ORDER BY display_name')->fetchAll();
respond(200, ['ok' => true, 'from' => $start->format('Y-m-d'), 'records' => $rows, 'staff' => $staff]);
