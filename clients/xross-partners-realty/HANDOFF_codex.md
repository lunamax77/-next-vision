# 引き継ぎ書：Xross Partners Realty HP の本番反映（Codex 向け）

作成：2026-12-06（Claude Code → Codex）
依頼者・承認者：株式会社ネクストビジョン 竹村代表（本番反映は 2026-12-06 に代表承認済み）

---

## 1. やってほしいこと

リポジトリにある最新の HP ファイル2つを、CORESERVER の公開フォルダに**上書きアップロード**し、公開サイトで反映を確認する。

| ファイル（リポジトリ内） | アップロード先のファイル名 | サイズ（バイト） | SHA-256 |
|---|---|---|---|
| `clients/xross-partners-realty/hp/index.html` | `index.html` | 334,454 | `0a790de600a03d852fa8eec5c8d9d92498a4bae3ef37830f847f672d987a19f4` |
| `clients/xross-partners-realty/hp/privacy.html` | `privacy.html` | 208,184 | `c83b9a4f141c4eca13d073a18824e3777d30d8302db3f63f49dcd2b31245577d` |

- リポジトリ：`https://github.com/lunamax77/-next-vision`
- ブランチ：`claude/hp-production-discussion-adds0q`（コミット `6f802ff` 以降）
- アップロード前に、サイズと SHA-256 が上の表と一致することを確認してください。

## 2. サーバー情報

- ホスティング：CORESERVER（GMO）
- アカウント名：`xpr0615`（サーバー：`v2006.coreserver.jp`）
- 公開フォルダ：`domains/xpr0615.com/public_html/`
- 公開URL：https://xpr0615.com/ （SSL 有効）
- 現在の `public_html` の中身：`cgi-bin/`、`index.html`、`privacy.html`

**ログイン情報（コントロールパネル／FTP／SSH）はこの文書にもリポジトリにもありません。** 竹村代表から直接受け取ってください。受け取った情報は、ファイル・コミット・ログに残さないでください。

### アップロード方法（どちらか）

- **A. コントロールパネル（ブラウザ操作）**
  1. https://cp.coreserver.jp/ にログイン
  2. 「ツール」→「ファイルマネージャー」
  3. `domains` → `xpr0615.com` → `public_html` を開く
  4. 上部オレンジのバーの「アップロード」から2ファイルを選び、上書きする
- **B. FTP / SFTP**：接続情報は CORESERVER のコントロールパネルで確認し、`domains/xpr0615.com/public_html/` に2ファイルを上書き転送する。

## 3. 注意（過去に起きたトラブル）

- **ファイル名は正確に。** 以前、`index (1).html` という名前で上がって反映されず、403 になったことがあります。
- **`.htaccess` は置かないでください。** 以前、文字コード指定の `.htaccess` を置いて 403 になりました。
- `domains/xpr0615.v2006.coreserver.jp/`（サーバーの仮アドレス用）には触らないでください。
- 2ファイル以外は変更しないでください（`cgi-bin/` もそのまま）。
- ファイルマネージャーで `index.html` をクリックすると、中身を直接編集する画面が開きます。誤って保存しないよう注意してください。

## 4. 反映の確認方法

アップロード後、次のコマンドで公開サイトを取得し、最新版と一致するか確かめてください。

```bash
curl -sS -A "Mozilla/5.0" -o live_index.html   https://xpr0615.com/
curl -sS -A "Mozilla/5.0" -o live_privacy.html https://xpr0615.com/privacy.html
sha256sum live_index.html live_privacy.html   # 上の表の SHA-256 と一致すれば完了
grep -c "大阪府知事（1）第67470号" live_index.html   # 2 になるはず（会社概要とフッター）
```

- サーバーの自動アクセス対策で、`<title>One moment, please...</title>`（約12KB）の待機ページが返ることがあります。その場合は 20 秒ほど待って取り直してください。
- 古い版（2026-11-05 版）のサイズは index.html 300,968 バイト／privacy.html 174,722 バイトです。この数字が返る間は、まだ反映されていません。

## 5. 今回の更新内容（参考）

- 宅地建物取引業免許：「準備中」→「大阪府知事（1）第67470号」（会社概要の表・フッター）
- ヘッダー／フッターのロゴを、近似 SVG から支給ロゴの画像に差し替え（紺地のフッターとダークモードでは白タイルに載せる）

## 6. これまでの経緯と残作業

- HP はパスワードなしで公開済み。noindex なし。
- 反映済み：新しい代表写真、電話・FAX・メール、Googleマップ、Instagram（https://www.instagram.com/xross_pr/）・LINE（https://lin.ee/pIReG4a）、プライバシーポリシーページ。
- **未対応：お問い合わせフォーム。** `index.html` の `action="https://formspree.io/f/★ここにFormspreeのフォームIDを入れる★"` に、Formspree のフォームIDを入れる必要があります（アカウント作成は代表側）。
- プライバシーポリシーの内容は、Xross 社 代表 東様の確認待ち。

## 7. 会社のルール（必読）

リポジトリ直下の `CLAUDE.md` のとおり、**社外に影響する行為（公開・送信・登録など）は竹村代表の承認が必要**です。今回の2ファイルの本番反映は承認済みです。それ以外の公開・外部サービス登録・送信は、実行前に代表に確認してください。
