-- 打刻の訂正申請・直接訂正・削除(論理削除)
ALTER TABLE attendance_records
  ADD COLUMN corrected_at DATETIME NULL AFTER rules_confirmed,
  ADD COLUMN deleted_at DATETIME NULL AFTER corrected_at;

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
