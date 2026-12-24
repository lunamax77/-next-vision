-- 入店(出勤確認)前のルール確認の記録用
ALTER TABLE attendance_records
  ADD COLUMN rules_confirmed VARCHAR(500) NULL AFTER location_mismatch;
