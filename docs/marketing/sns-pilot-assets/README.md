# SNSパイロット用画像（2週間試走）

再生成: `python3 tools/sns_post.py docs/marketing/sns-pilot-assets/spec.json docs/marketing/sns-pilot-assets/`（Pillow のみ。文言・価格・写真は `spec.json` を編集）
フォント: Zen Maru Gothic（Regular/Bold/Black の .ttf を `SNS_FONT_DIR` か `~/.fonts` に置く。取得URLは `tools/sns_post.py` 冒頭。フォントはコミットしない）
出力: pilot-01〜08 がフィード 1080×1350、story-* がストーリー 1080×1920（下部に「プロフィールのリンクから相談」CTA付き）。価格は spec の文字列をそのまま描画する。
