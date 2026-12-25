<?php
declare(strict_types=1);
require __DIR__ . '/../lib/enrollment.php';

enroll_run(true, static function (PDO $db, array $input, array $config): array {
    $action = $input['action'];
    $now = gmdate('Y-m-d H:i:s');
    if ($action === 'list') {
        $rows = $db->query("SELECT e.id, e.status, e.revision, e.reason, e.expires_at, e.submitted_at,
            e.mail_status, COALESCE(e.display_name,s.display_name) AS display_name,
            e.phone_number, e.nearest_station, e.group_name, e.area, e.lat IS NOT NULL AS located,
            s.login_id FROM staff_enrollments e LEFT JOIN staff_accounts s ON e.account_id=s.id
            WHERE e.status<>'done' ORDER BY CASE e.status WHEN 'pending' THEN 0 WHEN 'returned' THEN 1
            WHEN 'approved' THEN 2 ELSE 3 END, e.id DESC")->fetchAll();
        foreach ($rows as &$item) {
            $item['expired'] = $item['expires_at'] <= $now;
        }
        return ['requests'=>$rows];
    }
    if ($action === 'invite') {
        enroll_require((bool)enroll_choices($db), 'スタッフのエリアとグループを先に登録してください。');
        $token = bin2hex(random_bytes(32));
        enroll_query($db, 'INSERT INTO staff_enrollments (token_hash, expires_at) VALUES (?,?)',
            [hash('sha256', $token), enroll_deadline()]);
        $id = (int)$db->lastInsertId();
        audit_log('enrollment_invited', ['id'=>$id]);
        return ['id'=>$id,'token'=>$token];
    }

    $db->beginTransaction();
    $id = (int)($input['id'] ?? 0);
    $row = enroll_query($db, 'SELECT * FROM staff_enrollments WHERE id=? FOR UPDATE', [$id])->fetch();
    enroll_require($row && $row['status'] !== 'done' && $row['status'] === ($input['status'] ?? null)
        && (int)$row['revision'] === ($input['revision'] ?? null), '状態が変わりました。最新の一覧を確認してください。');
    $out = [];
    if ($action === 'reissue') {
        $token = bin2hex(random_bytes(32));
        enroll_query($db, 'UPDATE staff_enrollments SET token_hash=?, browser_hash=NULL, expires_at=? WHERE id=?',
            [hash('sha256', $token), enroll_deadline(), $id]);
        $out = ['id'=>$id, 'token'=>$token];
    } elseif ($action === 'cancel') {
        enroll_require($row['status'] !== 'approved', '承認済みのアカウントはスタッフ画面で管理してください。');
        enroll_query($db, 'DELETE FROM staff_enrollments WHERE id=?', [$id]);
    } else {
        enroll_require($row['status'] === 'pending', '承認待ちの申請がありません。');
        if ($action === 'resend') {
            enroll_require($row['mail_status'] === 'failed', '再送可能な通知がありません。');
            enroll_query($db, "UPDATE staff_enrollments SET mail_status='sending' WHERE id=?", [$id]);
            $db->commit();
            return ['sent'=>enroll_notify($db, $config, $row)];
        }
        if ($action === 'return') {
            $reason = enroll_text($input, 'reason', 300);
            enroll_query($db, "UPDATE staff_enrollments SET status='returned', reason=?, expires_at=? WHERE id=?",
                [$reason, enroll_deadline(), $id]);
        } else {
            enroll_require($action === 'approve', '操作を確認してください。', 400);
            enroll_require($row['expires_at'] > $now, '招待の期限切れです。本人を確認してリンクを再発行してください。');
            enroll_validate($db, $row);
            enroll_available($db, $row['phone_number'], true);
            $login = generate_login_id($db);
            // 承認時にIDを確保。本人の初回設定までログイン・打刻はできない。
            enroll_query($db, 'INSERT INTO staff_accounts (login_id,password_hash,display_name,phone_number,
                nearest_station,group_name,area,nearest_station_lat,nearest_station_lng,is_active) VALUES (?,?,?,?,?,?,?,?,?,0)',
                [$login, password_hash(bin2hex(random_bytes(32)), PASSWORD_BCRYPT), $row['display_name'], $row['phone_number'],
                 $row['nearest_station'], $row['group_name'], $row['area'], $row['lat'], $row['lng']]);
            $account = (int)$db->lastInsertId();
            enroll_query($db, "UPDATE staff_enrollments SET status='approved', account_id=?, expires_at=?,
                display_name=NULL, phone_number=NULL, nearest_station=NULL, group_name=NULL, area=NULL, lat=NULL, lng=NULL
                WHERE id=?", [$account, enroll_deadline(), $id]);
            $out = ['login_id'=>$login];
        }
    }
    $db->commit();
    audit_log('enrollment_' . $action, ['id'=>$id]);
    return $out;
});
