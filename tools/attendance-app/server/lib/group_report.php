<?php
declare(strict_types=1);

const GROUP_REPORT_TO = 'data@d-creation-o.com';
const GROUP_REPORT_TIMES = ['09:00', '09:30', '10:00', '10:30', '11:00', '11:30', '12:00'];

// 起動の遅れを5分まで許容。過去の未配信分をまとめて送ることはしない。
function group_report_slot(DateTimeImmutable $now): ?DateTimeImmutable
{
    $now = $now->setTimezone(new DateTimeZone('Asia/Tokyo'));
    $minute = (int)$now->format('i');
    if ($minute % 30 >= 5) {
        return null;
    }
    $slot = $now->setTime((int)$now->format('G'), $minute < 30 ? 0 : 30);
    return in_array($slot->format('H:i'), GROUP_REPORT_TIMES, true) ? $slot : null;
}

function group_report_build(PDO $db, DateTimeImmutable $slot): array
{
    $jst = new DateTimeZone('Asia/Tokyo');
    $utc = new DateTimeZone('UTC');
    $slot = $slot->setTimezone($jst);
    // 各スタッフの種別ごとの初回だけを数える。日付境界は日本時間。
    $stmt = $db->prepare("SELECT s.login_id, s.group_name, s.display_name, r.type, MIN(r.recorded_at) AS first_at
        FROM staff_accounts s LEFT JOIN attendance_records r
        ON r.login_id = s.login_id AND r.deleted_at IS NULL AND r.type IN ('wakeup', 'checkin')
        AND r.recorded_at >= ? AND r.recorded_at <= ?
        WHERE s.is_active = 1
        GROUP BY s.login_id, s.group_name, s.display_name, r.type
        ORDER BY s.group_name, first_at, s.display_name, s.login_id");
    $stmt->execute([
        $slot->setTime(0, 0)->setTimezone($utc)->format('Y-m-d H:i:s'),
        $slot->setTimezone($utc)->format('Y-m-d H:i:s'),
    ]);
    $labels = ['wakeup' => '起床', 'checkin' => '出勤'];
    $counts = ['wakeup' => 0, 'checkin' => 0];
    $groups = [];
    foreach ($stmt as $row) {
        $group = trim((string)$row['group_name']);
        $group = $group === '' ? 'グループ未設定' : $group;
        $groups[$group] = $groups[$group] ?? ['wakeup' => [], 'checkin' => []];
        $type = $row['type'];
        if ($type === null) {
            continue;
        }
        $time = (new DateTimeImmutable($row['first_at'], $utc))->setTimezone($jst);
        $name = preg_replace('/[\r\n]+/u', ' ', $row['display_name']);
        $groups[$group][$type][] = $time->format('H:i') . '  ' . $name;
        $counts[$type]++;
    }
    $total = sprintf('起床 %d名 ／ 出勤 %d名', $counts['wakeup'], $counts['checkin']);
    $title = $slot->format('n/j H:i') . ' 時点';
    $lines = [$title . '　グループ別打刻報告', '全体　' . $total];
    foreach ($groups as $group => $records) {
        $lines[] = '';
        $lines[] = '【' . preg_replace('/[\r\n]+/u', ' ', (string)$group) . '】';
        foreach ($labels as $key => $label) {
            $lines[] = $label . '　' . count($records[$key]) . '名';
            foreach ($records[$key] as $entry) {
                $lines[] = '  ' . $entry;
            }
        }
    }
    $lines[] = '';
    $lines[] = '日本時間の当日0時から集計時刻まで。登録中のスタッフの初回打刻を種別ごとに集計しています。';
    return ['subject' => '【勤怠】' . $title . ' ' . $total, 'body' => implode("\n", $lines), 'counts' => $counts];
}

// 一意キーで同時実行を排除。送信結果が不明な場合は自動再送しない。
function group_report_send(PDO $db, DateTimeImmutable $slot, string $from, callable $send): string
{
    $key = $slot->format('Y-m-d H:i:s');
    $report = group_report_build($db, $slot);
    try {
        $db->prepare("INSERT INTO group_report_delivery (slot_jst, status) VALUES (?, 'sending')")->execute([$key]);
    } catch (PDOException $e) {
        if ($e->getCode() !== '23000') {
            throw $e;
        }
        $retry = $db->prepare("UPDATE group_report_delivery SET status='sending' WHERE slot_jst=? AND status='failed'");
        $retry->execute([$key]);
        if (!$retry->rowCount()) {
            return 'duplicate';
        }
    }
    $status = $send([GROUP_REPORT_TO], $report['subject'], $report['body'], $from) ? 'sent' : 'failed';
    $db->prepare('UPDATE group_report_delivery SET status=?, wakeup_count=?, checkin_count=? WHERE slot_jst=?')
        ->execute([$status, $report['counts']['wakeup'], $report['counts']['checkin'], $key]);
    return $status;
}
