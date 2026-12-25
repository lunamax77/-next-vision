<?php
declare(strict_types=1);

header('Cache-Control: no-store');
header('Content-Type: application/json; charset=utf-8');

require __DIR__ . '/../lib/db.php';
require_once __DIR__ . '/../lib/staff_session.php';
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

$token = $_SERVER['HTTP_X_APP_TOKEN'] ?? '';
if (!hash_equals($config['app_token'], $token)) {
    audit_log('api_token_invalid', ['script' => basename(__FILE__)]);
    respond(401, ['ok' => false, 'error' => 'invalid app token']);
}

$loginId = trim((string)($_GET['login_id'] ?? ''));
if ($loginId === '') {
    respond(400, ['ok' => false, 'error' => 'missing login_id']);
}

// 今月(日本時間)の範囲を UTC に変換して絞り込む(recorded_at は UTC で保存されている)
$jst = new DateTimeZone('Asia/Tokyo');
$utc = new DateTimeZone('UTC');
// ?month=YYYY-MM で過去月も参照できる(最大12か月前まで)。省略時は今月
$monthParam = (string)($_GET['month'] ?? '');
$monthStart = new DateTime('first day of this month 00:00:00', $jst);
if (preg_match('/^(\d{4})-(\d{2})$/', $monthParam, $mm)) {
    $req = new DateTime(sprintf('%s-%s-01 00:00:00', $mm[1], $mm[2]), $jst);
    $limit = (clone $monthStart)->modify('-12 months');
    if ($req <= $monthStart && $req >= $limit) {
        $monthStart = $req;
    }
}
$monthEnd = (clone $monthStart)->modify('+1 month');
$fromUtc = (clone $monthStart)->setTimezone($utc)->format('Y-m-d H:i:s');
$toUtc = (clone $monthEnd)->setTimezone($utc)->format('Y-m-d H:i:s');

try {
    $pdo = attendance_db($config);
    staff_require_session($pdo, $loginId);
    $stmt = $pdo->prepare(
        'SELECT id, type, label, transport_method, route, amount, recorded_at, location_mismatch, corrected_at
         FROM attendance_records
         WHERE login_id = :login_id AND recorded_at >= :from_utc AND recorded_at < :to_utc AND deleted_at IS NULL
         ORDER BY recorded_at DESC'
    );
    $stmt->execute(['login_id' => $loginId, 'from_utc' => $fromUtc, 'to_utc' => $toUtc]);
    $rows = $stmt->fetchAll();
    // 各記録の最新の訂正申請の状態
    $corr = [];
    if (count($rows) > 0) {
        $ids = implode(',', array_map(static fn($r) => (int)$r['id'], $rows));
        try {
            $q = $pdo->query("SELECT record_id, request_type, status, reject_reason, created_at FROM correction_requests WHERE record_id IN ($ids) ORDER BY created_at ASC");
            foreach ($q->fetchAll() as $c) {
                $corr[(int)$c['record_id']] = $c; // 後勝ち = 最新
            }
        } catch (Throwable $e) {
            // テーブル未作成(DB更新前)
        }
    }
} catch (Throwable $e) {
    error_log('records.php DB error: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => 'db error']);
}

$records = array_map(static function (array $r) use ($corr): array {
    $c = $corr[(int)$r['id']] ?? null;
    return [
        'id' => (int)$r['id'],
        'type' => $r['type'],
        'label' => $r['label'],
        'transport_method' => $r['transport_method'],
        'route' => $r['route'],
        'amount' => $r['amount'] !== null ? (int)$r['amount'] : null,
        'time' => $r['recorded_at'],
        'location_mismatch' => (int)$r['location_mismatch'] === 1,
        'corrected' => !empty($r['corrected_at']),
        'correction' => $c ? ['type' => $c['request_type'], 'status' => $c['status'], 'reject_reason' => $c['reject_reason']] : null,
    ];
}, $rows);

respond(200, [
    'ok' => true,
    'month' => $monthStart->format('Y-m'),
    'records' => $records,
]);
