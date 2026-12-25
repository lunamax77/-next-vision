<?php

function generate_login_id(PDO $pdo): string
{
    for ($i = 0; $i < 30; $i++) {
        $candidate = 'staff' . str_pad((string)random_int(1, 9999), 4, '0', STR_PAD_LEFT);
        // 退職等でアカウントを削除しても打刻と訂正履歴は残る。過去のIDを再割当しない。
        $stmt = $pdo->prepare('SELECT EXISTS(SELECT 1 FROM staff_accounts WHERE login_id = ?)
            OR EXISTS(SELECT 1 FROM attendance_records WHERE login_id = ?)
            OR EXISTS(SELECT 1 FROM correction_requests WHERE login_id = ?)');
        $stmt->execute([$candidate, $candidate, $candidate]);
        if ((int)$stmt->fetchColumn() === 0) {
            return $candidate;
        }
    }
    throw new RuntimeException('failed to generate a unique login id');
}

function generate_temp_password(): string
{
    $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789';
    $out = '';
    for ($i = 0; $i < 10; $i++) {
        $out .= $chars[random_int(0, strlen($chars) - 1)];
    }
    return $out;
}
