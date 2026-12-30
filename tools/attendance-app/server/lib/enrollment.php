<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/audit.php';
require_once __DIR__ . '/geocode.php';
require_once __DIR__ . '/mailer.php';
require_once __DIR__ . '/staff_auth.php';

class EnrollmentError extends RuntimeException {}

function enroll_require(bool $ok, string $message, int $code = 409): void
{
    if (!$ok) {
        throw new EnrollmentError($message, $code);
    }
}

function enroll_query(PDO $db, string $sql, array $args = []): PDOStatement
{
    $stmt = $db->prepare($sql);
    $stmt->execute($args);
    return $stmt;
}

function enroll_deadline(): string
{
    return gmdate('Y-m-d H:i:s', time() + 7 * 86400);
}

function enroll_choices(PDO $db): array
{
    $used = $db->query("SELECT DISTINCT area, group_name FROM staff_accounts
        WHERE is_active=1 AND area<>'' AND group_name<>'' ORDER BY area, group_name")->fetchAll(PDO::FETCH_ASSOC);
    $options = staff_options($db);
    $choices = [];
    foreach ($options['area'] as $area) {
        foreach ($options['group'] as $group) {
            $choices[] = ['area'=>$area, 'group_name'=>$group];
        }
    }
    // 一覧に無くても、在籍者が使っている組み合わせは引き続き選べる。
    foreach ($used as $pair) {
        if (!in_array($pair, $choices, true)) $choices[] = $pair;
    }
    return $choices;
}

function enroll_phone(string $value): string
{
    $value = mb_convert_kana($value, 'ns', 'UTF-8');
    return preg_replace('/[\s()（）ー‐−－-]+/u', '', $value);
}

function enroll_available(PDO $db, string $phone, bool $locking): void
{
    $rows = $db->query("SELECT phone_number FROM staff_accounts WHERE phone_number IS NOT NULL" .
        ($locking ? ' FOR UPDATE' : ''));
    foreach ($rows as $row) {
        enroll_require(enroll_phone($row['phone_number']) !== $phone,
            '同じ電話番号が登録済みです。管理者に確認してください。');
    }
}

function enroll_text(array $data, string $key, int $max = 100): string
{
    $v = $data[$key] ?? null;
    enroll_require(is_string($v), '未入力の項目があります。', 422);
    $v = preg_replace('/^\s+|\s+$/u', '', $v);
    enroll_require($v !== '' && mb_strlen($v, 'UTF-8') <= $max && !preg_match('/[\p{C}<>"\x27]|^[=+@-]/u', $v),
        '入力内容に空欄、使用できない文字、または長すぎる項目があります。', 422);
    return $v;
}

function enroll_validate(PDO $db, array $data): array
{
    $fields = [];
    foreach (['display_name','nearest_station','group_name','area'] as $key) {
        $fields[$key] = enroll_text($data, $key);
    }
    $phone = enroll_phone(enroll_text($data, 'phone_number', 24));
    enroll_require((bool)preg_match('/^0[0-9]{9,10}$/D', $phone), '電話番号は0から始まる10〜11桁で入力してください。', 422);
    $fields['phone_number'] = $phone;
    enroll_require(in_array(['area'=>$fields['area'], 'group_name'=>$fields['group_name']], enroll_choices($db), true),
        'エリアとグループを選び直してください。', 422);
    enroll_require(!preg_match('/https?:|[\/\\\\]|[0-9]{7}/iu', $fields['nearest_station']), '駅名だけを入力してください。', 422);
    return $fields;
}

// メール処理は申請を確定した後に実行する。失敗は管理画面から再送できる。
function enroll_notify(PDO $db, array $config, array $row): bool
{
    $id = (int)$row['id'];
    $title = (int)$row['revision'] > 1 ? 'スタッフ登録の再申請' : 'スタッフ登録申請';
    $subject = '【勤怠】' . $title . ' #' . $id;
    $body = implode("\n", [
        $title . 'を受け付けました。',
        '氏名　' . $row['display_name'],
        'エリア　' . $row['area'],
        'グループ　' . $row['group_name'],
        '',
        '管理画面で申請内容を確認してください。',
        'https://d-creation-o.com/attendance/admin/enrollments.html#request-' . $id,
    ]);
    try {
        $ok = send_notification_mail(['data@d-creation-o.com'], $subject, $body,
            $config['notify_from'] ?? 'attendance@d-creation-o.com');
    } catch (Throwable $e) {
        $ok = false;
    }
    enroll_query($db, 'UPDATE staff_enrollments SET mail_status=? WHERE id=? AND revision=?',
        [$ok ? 'sent' : 'failed', $id, $row['revision']]);
    audit_log('enrollment_notification', ['id'=>$id, 'sent'=>$ok]);
    return $ok;
}

function enroll_run(bool $admin, callable $handler): void
{
    header('Cache-Control: no-store');
    header('Content-Type: application/json; charset=utf-8');
    $db = null;
    try {
        $input = [];
        if ($admin && $_SERVER['REQUEST_METHOD'] === 'GET') {
            $input['action'] = 'list';
        } else {
            enroll_require($_SERVER['REQUEST_METHOD'] === 'POST', 'POSTが必要です。', 405);
            enroll_require(strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0])) === 'application/json'
                && ($_SERVER['HTTP_X_ENROLLMENT'] ?? '') === '1'
                && ($_SERVER['HTTP_SEC_FETCH_SITE'] ?? 'same-origin') === 'same-origin', 'この画面からは操作できません。', 403);
            $input = json_decode(file_get_contents('php://input', false, null, 0, 8193), true);
            enroll_require(is_array($input) && is_string($input['action'] ?? null), 'リクエストが不正です。', 400);
        }
        $config = require __DIR__ . '/../config.php';
        $db = attendance_db($config);
        $out = $handler($db, $input, $config);
        if ($db->inTransaction()) {
            $db->commit();
        }
        echo json_encode(['ok'=>true] + $out, JSON_UNESCAPED_UNICODE);
    } catch (Throwable $e) {
        if ($db && $db->inTransaction()) {
            $db->rollBack();
        }
        if ($e instanceof EnrollmentError) {
            http_response_code($e->getCode());
            $message = $e->getMessage();
        } elseif ($e instanceof PDOException && (int)($e->errorInfo[1] ?? 0) === 1062) {
            http_response_code(409);
            $message = '同じ情報で申請済みです。管理者に確認してください。';
        } else {
            error_log('enrollment: ' . get_class($e) . ' ' . $e->getCode() . ' line ' . $e->getLine());
            http_response_code(500);
            $message = '処理できませんでした。画面を更新してご確認ください。';
        }
        echo json_encode(['ok'=>false,'error'=>$message], JSON_UNESCAPED_UNICODE);
    }
}
