-- 在籍者がいないエリア・グループも登録画面で選べるようにする一覧
CREATE TABLE IF NOT EXISTS staff_options (
  kind VARCHAR(10) NOT NULL,
  name VARCHAR(100) NOT NULL,
  sort_order INT NOT NULL DEFAULT 0,
  PRIMARY KEY (kind, name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT IGNORE INTO staff_options (kind, name, sort_order) VALUES
  ('area', '関西（本社）', 1),
  ('area', '北陸', 2),
  ('area', '東海', 3),
  ('area', '沖縄', 4),
  ('group', 'ドコモRS・SV', 1),
  ('group', 'ドコモ特販', 2),
  ('group', 'ドコモ北陸イベント', 3),
  ('group', 'SB週末', 4),
  ('group', 'SB5勤務', 5),
  ('group', '正社員', 6);

-- 通知先。本社の設定(通知する種別)は引き継いで名前だけ変える
UPDATE area_notifications SET area = '関西（本社）' WHERE area = '本社';
INSERT INTO area_notifications (area, emails, notify_types) VALUES
  ('関西（本社）', 'data@d-creation-o.com', 'wakeup,checkin,move,checkout'),
  ('北陸', 'data@d-creation-o.com', 'wakeup,checkin,move,checkout'),
  ('東海', 'data@d-creation-o.com', 'wakeup,checkin,move,checkout'),
  ('沖縄', 'data@d-creation-o.com', 'wakeup,checkin,move,checkout')
ON DUPLICATE KEY UPDATE emails = VALUES(emails);

-- 北陸イベントを先に移し、残りの本社を改名する
UPDATE staff_accounts SET area = '北陸' WHERE area = '本社' AND group_name = 'ドコモ北陸イベント';
UPDATE staff_accounts SET area = '関西（本社）' WHERE area = '本社';
UPDATE staff_enrollments SET area = '北陸' WHERE area = '本社' AND group_name = 'ドコモ北陸イベント';
UPDATE staff_enrollments SET area = '関西（本社）' WHERE area = '本社';
