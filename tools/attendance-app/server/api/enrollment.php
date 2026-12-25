<?php
declare(strict_types=1);
require __DIR__ . '/../lib/enrollment.php';

enroll_run(false, static function (PDO $db, array $input, array $config): array {
    $action = $input['action'];
    $invalid = 'この招待は無効または期限切れです。管理者に再発行を依頼してください。';
    foreach (['token', 'browser'] as $key) {
        enroll_require(is_string($input[$key] ?? null) && preg_match('/^[0-9a-f]{64}$/D', $input[$key]), $invalid, 403);
    }
    $browser = hash('sha256', $input['browser']);
    $db->beginTransaction();
    $row = enroll_query($db, 'SELECT * FROM staff_enrollments WHERE token_hash=? AND expires_at>? FOR UPDATE',
        [hash('sha256', $input['token']), gmdate('Y-m-d H:i:s')])->fetch();
    enroll_require((bool)$row, $invalid, 403);
    $id = (int)$row['id'];
    $state = $row['status'];
    if ($row['browser_hash'] !== null) {
        enroll_require(hash_equals($row['browser_hash'], $browser),
            '申請に使ったブラウザでお開きください。端末変更時は管理者にご相談ください。', 403);
    } elseif ($state !== 'invited') {
        // 管理者が本人確認の上でリンクを再発行した場合だけ、新端末を登録。
        enroll_query($db, 'UPDATE staff_enrollments SET browser_hash=? WHERE id=?', [$browser, $id]);
    }
    if ($action === 'view') {
        $out = ['status'=>$state, 'revision'=>(int)$row['revision']];
        if ($state === 'invited' || $state === 'returned') {
            $out['choices'] = enroll_choices($db);
            if ($state === 'returned') {
                $out['fields'] = array_intersect_key($row, array_flip(['display_name','phone_number','nearest_station','area','group_name']));
                $out['reason'] = $row['reason'];
            }
        } elseif ($state === 'approved' || $state === 'done') {
            $out['login_id'] = enroll_query($db, 'SELECT login_id FROM staff_accounts WHERE id=?', [$row['account_id']])->fetchColumn();
        }
        return $out;
    }
    if ($action === 'submit') {
        enroll_require(in_array($state, ['invited','returned'], true) && ($input['revision'] ?? null) === (int)$row['revision'],
            '申請状態が変わりました。画面を更新してください。');
        $fields = enroll_validate($db, $input);
        enroll_available($db, $fields['phone_number'], false);
        $other = enroll_query($db, 'SELECT 1 FROM staff_enrollments WHERE phone_number=? AND id<>?',
            [$fields['phone_number'], $id])->fetchColumn();
        enroll_require(!$other, '同じ情報で申請済みです。管理者に確認してください。');
        $point = null;
        try {
            $point = geocode_station($fields['nearest_station']);
        } catch (Throwable $e) {
            // 駅の座標を取得できなかった場合は承認画面で知らせる。
        }
        $revision = (int)$row['revision'] + 1;
        enroll_query($db, "UPDATE staff_enrollments SET status='pending', display_name=?, phone_number=?,
            nearest_station=?, group_name=?, area=?, lat=?, lng=?, reason=NULL, browser_hash=?, submitted_at=?,
            revision=?, mail_status='sending', expires_at=? WHERE id=?",
            [$fields['display_name'], $fields['phone_number'], $fields['nearest_station'], $fields['group_name'],
             $fields['area'], $point['lat'] ?? null, $point['lng'] ?? null, $browser, gmdate('Y-m-d H:i:s'),
             $revision, enroll_deadline(), $id]);
        $db->commit();
        audit_log('enrollment_submitted', ['id'=>$id,'revision'=>$revision]);
        enroll_notify($db, $config, $fields + ['id'=>$id,'revision'=>$revision]);
        return ['status'=>'pending'];
    }
    enroll_require($action === 'activate' && $state === 'approved', '初回設定は利用できません。');
    $password = $input['password'] ?? null;
    enroll_require(is_string($password) && mb_strlen(trim($password), 'UTF-8') >= 10
        && strlen($password) <= 72 && strpos($password, "\0") === false,
        'パスワードは10文字以上、72バイト以内で入力してください。', 422);
    $account = enroll_query($db, 'SELECT login_id FROM staff_accounts WHERE id=? AND is_active=0 AND password_plain IS NULL FOR UPDATE',
        [$row['account_id']])->fetch();
    enroll_require((bool)$account, 'アカウント状態が変わりました。管理者にご相談ください。');
    enroll_query($db, 'UPDATE staff_accounts SET password_hash=?, is_active=1 WHERE id=?',
        [password_hash($password, PASSWORD_BCRYPT), $row['account_id']]);
    enroll_query($db, "UPDATE staff_enrollments SET status='done', expires_at=? WHERE id=?", [enroll_deadline(), $id]);
    $db->commit();
    audit_log('enrollment_activated', ['id'=>$id]);
    return ['status'=>'done', 'login_id'=>$account['login_id']];
});
