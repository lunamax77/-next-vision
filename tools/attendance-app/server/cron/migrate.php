<?php
/**
 * DBマイグレーション自動適用。
 * server/db/migration_*.sql のうち未適用のものを日付順に実行し、schema_migrations に記録する。
 * 毎時の hourly.sh から deploy.php の直後に実行される(手動: ?token=<deploy_token>)。
 *
 * 初回実行時は、2026-12-24 より前のマイグレーションは手作業で適用済みとして記録だけ行う(ベースライン)。
 */
declare(strict_types=1);

require __DIR__ . '/../lib/db.php';

$isCli = PHP_SAPI === 'cli';
if (!$isCli) {
    header('Content-Type: text/plain; charset=utf-8');
}
$configPath = __DIR__ . '/../config.php';
if (!is_readable($configPath)) {
    echo "config.php missing\n";
    exit(1);
}
$config = require $configPath;
if (!$isCli) {
    $expected = (string)($config['deploy_token'] ?? '');
    $given = (string)($_SERVER['HTTP_X_DEPLOY_TOKEN'] ?? $_GET['token'] ?? '');
    if ($expected === '' || !hash_equals($expected, $given)) {
        http_response_code(401);
        echo "invalid token\n";
        exit;
    }
}

const BASELINE_BEFORE = '2026-12-24';
$log = static function (string $line): void {
    echo $line, "\n";
    @file_put_contents(__DIR__ . '/../deploy.log', date('c') . ' migrate: ' . $line . "\n", FILE_APPEND);
};

try {
    $pdo = attendance_db($config);
    // 本番でテスト打刻せずに保存の前提条件を点検する。DBの変更は行わない。
    if (!$isCli && ($_GET['verify'] ?? '') === '1') {
        header('Cache-Control: no-store');
        $pdo->query('SELECT login_id, client_id, type, recorded_at, location_mismatch, sheet_synced,
            rules_confirmed, deleted_at FROM attendance_records LIMIT 0');
        $pdo->query('SELECT token_hash, account_id, expires_at FROM staff_sessions LIMIT 0');
        $keys = $pdo->query("SHOW INDEX FROM attendance_records WHERE Key_name='uniq_login_client'")->fetchAll();
        $unique = [];
        foreach ($keys as $part) {
            if (!(int)$part['Non_unique']) $unique[(int)$part['Seq_in_index']] = $part['Column_name'];
        }
        ksort($unique);
        if (array_values($unique) !== ['login_id', 'client_id']) {
            throw new RuntimeException('missing unique login and client ID index');
        }
        if ($pdo->query("SHOW COLUMNS FROM staff_accounts LIKE 'password_plain'")->fetch()
            && $pdo->query("SELECT COUNT(*) FROM staff_accounts WHERE password_plain IS NOT NULL")->fetchColumn()) {
            throw new RuntimeException('legacy password cleanup incomplete');
        }
        echo "verified: staff sessions, unique login/client ID, no stored plaintext staff passwords\n";
        exit;
    }
    $pdo->exec('CREATE TABLE IF NOT EXISTS schema_migrations (
        filename VARCHAR(200) NOT NULL,
        applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (filename)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4');

    $applied = $pdo->query('SELECT filename FROM schema_migrations')->fetchAll(PDO::FETCH_COLUMN);
    $applied = array_flip($applied);

    $files = glob(__DIR__ . '/../db/migration_*.sql') ?: [];
    sort($files);
    $ran = 0;
    foreach ($files as $path) {
        $name = basename($path);
        if (isset($applied[$name])) {
            continue;
        }
        // ファイル名の日付部分でベースライン判定
        if (preg_match('/^migration_(\d{4}-\d{2}-\d{2})/', $name, $m) && $m[1] < BASELINE_BEFORE) {
            $pdo->prepare('INSERT IGNORE INTO schema_migrations (filename) VALUES (:f)')->execute(['f' => $name]);
            $log("baseline: $name (記録のみ)");
            continue;
        }
        $sql = (string)file_get_contents($path);
        // コメント行を除き、; で文に分割
        $lines = array_filter(array_map('rtrim', explode("\n", $sql)), static fn($l) => trim($l) !== '' && strpos(trim($l), '--') !== 0);
        $statements = array_filter(array_map('trim', explode(';', implode("\n", $lines))), static fn($s) => $s !== '');
        $clearLegacy = $name === 'migration_2026-12-25_staff_sessions.sql';
        if ($clearLegacy) {
            // 新規構築したDBには旧列がない。既存DBではログイン用ハッシュの欠落時に消去しない。
            $clearLegacy = (bool)$pdo->query("SHOW COLUMNS FROM staff_accounts LIKE 'password_plain'")->fetch();
            if (!$clearLegacy) {
                $statements = array_filter($statements, static fn($s) => strpos($s, 'UPDATE staff_accounts ') !== 0);
            } elseif ($pdo->query("SELECT COUNT(*) FROM staff_accounts WHERE password_plain IS NOT NULL
                AND (password_hash IS NULL OR password_hash='')")->fetchColumn()) {
                throw new RuntimeException('staff password hash missing');
            }
        }
        foreach ($statements as $stmt) {
            try {
                $pdo->exec($stmt);
            } catch (PDOException $e) {
                // 既に列/テーブルがある場合(手作業で適用済み)は成功扱い
                $code = (int)($e->errorInfo[1] ?? 0);
                if (in_array($code, [1060, 1050, 1061], true)) {
                    $log("skip (already exists): $name");
                    continue;
                }
                throw $e;
            }
        }
        if ($clearLegacy) {
            if ($pdo->query("SELECT COUNT(*) FROM staff_accounts WHERE password_plain IS NOT NULL")->fetchColumn()) {
                throw new RuntimeException('legacy password cleanup incomplete');
            }
            $log('verified: no stored plaintext staff passwords');
        }
        $pdo->prepare('INSERT IGNORE INTO schema_migrations (filename) VALUES (:f)')->execute(['f' => $name]);
        $log("applied: $name");
        $ran++;
    }
    $log($ran === 0 ? 'up to date' : "done ($ran applied)");
} catch (Throwable $e) {
    $log('ERROR ' . $e->getMessage());
    if (!$isCli) {
        http_response_code(500);
    }
    exit(1);
}
