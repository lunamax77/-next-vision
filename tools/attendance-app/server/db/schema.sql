-- 勤怠確認アプリ 試作版 DBスキーマ
-- CoreServer (Value-Domain) の MySQL で実行してください

CREATE TABLE IF NOT EXISTS staff_accounts (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  login_id VARCHAR(30) NOT NULL,      -- スタッフ用ログインID(例: staff0001)
  password_hash VARCHAR(255) NOT NULL,
  display_name VARCHAR(100) NOT NULL,
  group_name VARCHAR(100) NULL,           -- 所属グループ(任意)
  area VARCHAR(100) NULL,                 -- エリア(九州・関西（本社） 等。メール通知の振り分けに使用)
  phone_number VARCHAR(20) NULL,          -- 電話番号
  nearest_station VARCHAR(100) NULL,      -- 最寄駅(自由記述)
  nearest_station_lat DECIMAL(10,6) NULL, -- 最寄駅の座標(自動取得・取得失敗時はNULL)
  nearest_station_lng DECIMAL(10,6) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_login_id (login_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS attendance_records (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  login_id VARCHAR(30) NULL,        -- staff_accounts.login_id
  client_id VARCHAR(64) NULL,       -- 端末が付ける打刻ID(二重登録防止)
  staff_name VARCHAR(100) NOT NULL,
  type VARCHAR(20) NOT NULL,        -- wakeup / checkin / move / checkout
  label VARCHAR(50) NOT NULL,       -- 表示名(起床確認 等)
  transport_method VARCHAR(20) NULL, -- 移動手段(徒歩/電車/車 等)
  route VARCHAR(255) NULL,           -- 経路(自由記述)
  amount INT NULL,                   -- 金額(円)
  recorded_at DATETIME NOT NULL,    -- 端末側で取得した記録日時(UTC)
  lat DECIMAL(10,6) NULL,
  lng DECIMAL(10,6) NULL,
  address VARCHAR(255) NULL,        -- 逆ジオコーディングで取得した住所
  accuracy_m INT NULL,
  photo_path VARCHAR(255) NULL,     -- サーバー上の保存パス
  location_mismatch TINYINT(1) NOT NULL DEFAULT 0, -- 出勤確認時、登録した最寄駅から離れている場合1
  rules_confirmed VARCHAR(500) NULL,  -- 入店前のルール確認(出勤確認時に確認した項目。NULL=未確認/対象外)
  corrected_at DATETIME NULL,         -- 訂正が反映された日時(履歴は correction_requests)
  deleted_at DATETIME NULL,           -- 削除(論理削除)された日時
  sheet_synced TINYINT(1) NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_staff_time (staff_name, recorded_at),
  UNIQUE KEY uniq_login_client (login_id, client_id),
  KEY idx_login_time (login_id, recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS area_notifications (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  area VARCHAR(100) NOT NULL,                 -- エリア名(staff_accounts.area と一致させる)
  emails VARCHAR(500) NOT NULL,               -- 通知先メールアドレス(カンマ区切りで複数可)
  notify_types VARCHAR(100) NOT NULL DEFAULT 'wakeup,checkin,move,checkout',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_area (area)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS push_subscriptions (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  endpoint TEXT NOT NULL,
  p256dh VARCHAR(255) NOT NULL,
  auth VARCHAR(255) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS correction_requests (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  record_id INT UNSIGNED NOT NULL,            -- attendance_records.id
  login_id VARCHAR(30) NOT NULL,              -- 申請者(スタッフ)。管理者の直接訂正は 'admin'
  request_type VARCHAR(10) NOT NULL,          -- update / delete
  status VARCHAR(10) NOT NULL DEFAULT 'pending', -- pending / approved / rejected
  before_json TEXT NOT NULL,                  -- 変更前の値(JSON)
  after_json TEXT NULL,                       -- 変更後の値(JSON。delete の場合 NULL)
  reason VARCHAR(500) NOT NULL,               -- 申請理由
  reject_reason VARCHAR(500) NULL,            -- 差し戻し理由
  processed_by VARCHAR(50) NULL,              -- 処理者(admin)
  processed_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_record (record_id),
  KEY idx_login_status (login_id, status),
  KEY idx_status (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS group_report_delivery (
  slot_jst DATETIME NOT NULL,
  status VARCHAR(12) NOT NULL,
  wakeup_count INT UNSIGNED NULL,
  checkin_count INT UNSIGNED NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (slot_jst)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS staff_enrollments (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  token_hash CHAR(64) CHARACTER SET ascii NOT NULL,
  browser_hash CHAR(64) CHARACTER SET ascii NULL,
  status VARCHAR(12) NOT NULL DEFAULT 'invited',
  expires_at DATETIME NOT NULL,
  submitted_at DATETIME NULL,
  display_name VARCHAR(100) NULL,
  phone_number VARCHAR(20) NULL,
  nearest_station VARCHAR(100) NULL,
  group_name VARCHAR(100) NULL,
  area VARCHAR(100) NULL,
  lat DECIMAL(10,6) NULL,
  lng DECIMAL(10,6) NULL,
  reason VARCHAR(300) NULL,
  account_id INT UNSIGNED NULL,
  revision INT UNSIGNED NOT NULL DEFAULT 0,
  mail_status VARCHAR(12) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_enroll_token (token_hash),
  UNIQUE KEY uniq_enroll_phone (phone_number),
  KEY idx_enroll_status (status, expires_at),
  CONSTRAINT fk_enroll_staff FOREIGN KEY (account_id) REFERENCES staff_accounts(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS staff_sessions (
  token_hash CHAR(64) CHARACTER SET ascii NOT NULL,
  account_id INT UNSIGNED NOT NULL,
  expires_at DATETIME NOT NULL,
  PRIMARY KEY (token_hash),
  KEY idx_session_expiry (expires_at),
  KEY idx_session_staff (account_id),
  CONSTRAINT fk_session_staff FOREIGN KEY (account_id) REFERENCES staff_accounts(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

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
