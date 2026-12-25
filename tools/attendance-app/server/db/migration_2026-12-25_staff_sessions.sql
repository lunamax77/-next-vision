CREATE TABLE IF NOT EXISTS staff_sessions (
  token_hash CHAR(64) CHARACTER SET ascii NOT NULL,
  account_id INT UNSIGNED NOT NULL,
  expires_at DATETIME NOT NULL,
  PRIMARY KEY (token_hash),
  KEY idx_session_expiry (expires_at),
  KEY idx_session_staff (account_id),
  CONSTRAINT fk_session_staff FOREIGN KEY (account_id) REFERENCES staff_accounts(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 既存のパスワードハッシュや有効状態は変更しない
UPDATE staff_accounts SET password_plain = NULL WHERE password_plain IS NOT NULL;
