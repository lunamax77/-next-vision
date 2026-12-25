#!/bin/sh
# CoreServer の CRON から毎時0分に実行。9〜11時の30分は別ジョブ group_half.sh。
#   /bin/sh /virtual/dcreation/public_html/attendance/server/cron/hourly.sh
# 内容: GitHubからの自動更新 → DB変更の自動適用 → スプレッドシート未反映分の再送 → セキュリティ監視 → (11時台のみ)出勤状況サマリー送信

cd "$(dirname "$0")" || exit 1
LOG=../cron.log

# CoreServer では php84 等が CGI 版の場合がある。HTTP 用の認証を
# 変更せず、実際に CLI として起動できる PHP 7.4 以上だけを使用する。
PHP=""
for c in /usr/local/bin/php84cli /usr/local/php84/bin/php84 /usr/local/bin/php84 /usr/bin/php84 \
         /usr/local/bin/php83cli /usr/local/php83/bin/php83 /usr/local/bin/php83 /usr/bin/php83 \
         /usr/local/bin/php82cli /usr/local/bin/php81cli /usr/local/bin/php80cli \
         /usr/local/bin/php74cli /usr/local/bin/php /usr/bin/php php; do
  command -v "$c" >/dev/null 2>&1 || continue
  if [ "$("$c" -r 'if (PHP_VERSION_ID >= 70400) echo PHP_SAPI;' 2>/dev/null)" = "cli" ]; then
    PHP="$c"
    break
  fi
done
if [ -z "$PHP" ]; then
  echo "$(date '+%Y-%m-%d %H:%M:%S') PHP CLI >= 7.4 not found" >> "$LOG"
  exit 1
fi

if [ "${1:-}" = "--group-half" ]; then
  exec "$PHP" group_report.php >> "$LOG" 2>&1
fi
echo "===== $(date '+%Y-%m-%d %H:%M:%S') ($PHP)" >> "$LOG"
"$PHP" ../deploy.php >> "$LOG" 2>&1
# DBの変更(server/db/migration_*.sql)を自動適用
"$PHP" migrate.php >> "$LOG" 2>&1
H=$(TZ=Asia/Tokyo date +%H)
case "$H" in
  09|10|11|12) "$PHP" group_report.php >> "$LOG" 2>&1 ;;
esac
# シート追記に失敗した打刻(sheet_synced=0)を自動で復旧
"$PHP" resync_sheet.php >> "$LOG" 2>&1
"$PHP" security_check.php >> "$LOG" 2>&1
if [ "$H" = "11" ]; then
  "$PHP" daily_summary.php >> "$LOG" 2>&1
fi

# ログが肥大化しないよう直近500行だけ残す
tail -n 500 "$LOG" > "$LOG.tmp" 2>/dev/null && mv "$LOG.tmp" "$LOG"
