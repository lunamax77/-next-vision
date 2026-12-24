<?php
/**
 * 管理者用: 訂正申請の一覧・承認・差し戻し、打刻の直接訂正・削除。
 *  GET  → { pending: [...], recent: [...] }
 *  POST { action: approve | reject | direct_update | direct_delete, ... }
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
try {
    $pdo = attendance_db($config);
} catch (Throwable $e) {
    respond(500, ['ok' => false, 'error' => 'db error']);
}
$admin = $_SERVER['PHP_AUTH_USER'] ?? 'admin';

function fetch_requests(PDO $pdo, string $where, array $params, int $limit): array
{
    $stmt = $pdo->prepare(
        "SELECT q.*, a.display_name AS staff_name, a.area
         FROM correction_requests q LEFT JOIN staff_accounts a ON a.login_id = q.login_id
         WHERE $where ORDER BY q.created_at DESC LIMIT $limit"
    );
    $stmt->execute($params);
    return array_map('correction_format_request', $stmt->fetchAll());
}

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    try {
        $pending = fetch_requests($pdo, "q.status = 'pending'", [], 200);
        $recent = fetch_requests($pdo, "q.status <> 'pending'", [], 50);
    } catch (Throwable $e) {
        respond(500, ['ok' => false, 'error' => 'DBの更新(correction_requests)がまだのようです: ' . $e->getMessage()]);
    }
    respond(200, ['ok' => true, 'pending' => $pending, 'recent' => $recent]);
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    respond(405, ['ok' => false, 'error' => 'method not allowed']);
}
$input = json_decode(file_get_contents('php://input') ?: '', true);
if (!is_array($input)) {
    respond(400, ['ok' => false, 'error' => 'invalid json']);
}
$action = (string)($input['action'] ?? '');

function load_record(PDO $pdo, int $id): array
{
    $stmt = $pdo->prepare('SELECT * FROM attendance_records WHERE id = :id AND deleted_at IS NULL LIMIT 1');
    $stmt->execute(['id' => $id]);
    $r = $stmt->fetch();
    if (!$r) {
        respond(404, ['ok' => false, 'error' => '対象の打刻が見つかりません(削除済みの可能性があります)']);
    }
    return $r;
}

try {
    if ($action === 'approve' || $action === 'reject') {
        $id = (int)($input['id'] ?? 0);
        $stmt = $pdo->prepare("SELECT * FROM correction_requests WHERE id = :id AND status = 'pending' LIMIT 1");
        $stmt->execute(['id' => $id]);
        $req = $stmt->fetch();
        if (!$req) {
            respond(404, ['ok' => false, 'error' => '承認待ちの申請が見つかりません']);
        }
        if ($action === 'reject') {
            $reason = mb_substr(trim((string)($input['reject_reason'] ?? '')), 0, 500);
            if ($reason === '') {
                respond(400, ['ok' => false, 'error' => '差し戻し理由を入力してください']);
            }
            $pdo->prepare("UPDATE correction_requests SET status = 'rejected', reject_reason = :r, processed_by = :by, processed_at = UTC_TIMESTAMP() WHERE id = :id")
                ->execute(['r' => $reason, 'by' => $admin, 'id' => $id]);
            audit_log('correction_rejected', ['id' => $id, 'by' => $admin]);
            respond(200, ['ok' => true]);
        }
        $record = load_record($pdo, (int)$req['record_id']);
        $result = [];
        if ($req['request_type'] === 'delete') {
            $result = correction_apply_delete($pdo, $config, $record);
        } else {
            [$after, $err] = correction_normalize_after(json_decode($req['after_json'], true) ?: []);
            if ($err !== null) {
                respond(400, ['ok' => false, 'error' => '申請内容が不正です: ' . $err]);
            }
            $result = correction_apply_update($pdo, $config, $record, $after);
        }
        $pdo->prepare("UPDATE correction_requests SET status = 'approved', processed_by = :by, processed_at = UTC_TIMESTAMP() WHERE id = :id")
            ->execute(['by' => $admin, 'id' => $id]);
        audit_log('correction_approved', ['id' => $id, 'by' => $admin, 'record_id' => (int)$req['record_id'], 'sheet' => $result['sheet'] ?? null]);
        respond(200, ['ok' => true, 'sheet' => $result['sheet'] ?? null]);
    }

    if ($action === 'direct_update' || $action === 'direct_delete') {
        $recordId = (int)($input['record_id'] ?? 0);
        $reason = mb_substr(trim((string)($input['reason'] ?? '')), 0, 500);
        if ($reason === '') {
            respond(400, ['ok' => false, 'error' => '訂正理由を入力してください']);
        }
        $record = load_record($pdo, $recordId);
        $before = correction_snapshot($record);
        $after = null;
        if ($action === 'direct_update') {
            [$after, $err] = correction_normalize_after(is_array($input['after'] ?? null) ? $input['after'] : []);
            if ($err !== null) {
                respond(400, ['ok' => false, 'error' => $err]);
            }
        }
        // 履歴として申請レコードを作り、即時承認扱いにする
        $afterStore = $after;
        if ($afterStore !== null) {
            unset($afterStore['recorded_at_utc']);
        }
        $pdo->prepare(
            "INSERT INTO correction_requests (record_id, login_id, request_type, status, before_json, after_json, reason, processed_by, processed_at)
             VALUES (:record_id, :login_id, :t, 'approved', :b, :a, :reason, :by, UTC_TIMESTAMP())"
        )->execute([
            'record_id' => $recordId,
            'login_id' => $record['login_id'],
            't' => $action === 'direct_delete' ? 'delete' : 'update',
            'b' => json_encode($before, JSON_UNESCAPED_UNICODE),
            'a' => $afterStore !== null ? json_encode($afterStore, JSON_UNESCAPED_UNICODE) : null,
            'reason' => '[管理者による直接' . ($action === 'direct_delete' ? '削除' : '訂正') . '] ' . $reason,
            'by' => $admin,
        ]);
        $histId = (int)$pdo->lastInsertId();
        // 同じ打刻の承認待ち申請は自動で差し戻し
        $pdo->prepare("UPDATE correction_requests SET status = 'rejected', reject_reason = '管理者が直接訂正したため', processed_by = :by, processed_at = UTC_TIMESTAMP() WHERE record_id = :id AND status = 'pending'")
            ->execute(['by' => $admin, 'id' => $recordId]);
        $result = $action === 'direct_delete'
            ? correction_apply_delete($pdo, $config, $record)
            : correction_apply_update($pdo, $config, $record, $after);
        audit_log($action, ['history_id' => $histId, 'by' => $admin, 'record_id' => $recordId, 'sheet' => $result['sheet'] ?? null]);
        respond(200, ['ok' => true, 'sheet' => $result['sheet'] ?? null]);
    }

    respond(400, ['ok' => false, 'error' => 'unknown action']);
} catch (Throwable $e) {
    error_log('admin corrections.php error: ' . $e->getMessage());
    respond(500, ['ok' => false, 'error' => $e->getMessage()]);
}
