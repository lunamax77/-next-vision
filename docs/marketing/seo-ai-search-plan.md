# SEO 強化 ＆ AI 検索対策（AEO / GEO）計画と実施記録

作成日: 2026-12-08　担当: マーケティング＋プロダクト　承認: 竹村代表（「計画して実行」「サーバー更新OK」2026-12-08）

## 0. ねらい

1. **Google / Bing の通常検索**で、「キッズイベント レンタル」「エア遊具 レンタル 大阪」「こども免許証 イベント」などから商材ページ・コラムに流入させる。
2. **AI 検索（ChatGPT 検索・Perplexity・Google AI Overview / AI モード・Copilot・Claude）**で、
   「大阪で子ども向けイベントの運転体験を出張してくれる会社は？」「エア遊具のレンタル料金の相場は？」のような質問に
   **NextVision が回答の出典として引用される**状態をつくる。

AI 検索は「クロール許可 → 明確な定義文・数字 → 構造化データ → 外部での言及」の順に効くため、この順で整備する。

## 1. 現状監査（2026-12-08 時点）

| 項目 | 状態 | 判定 |
| --- | --- | --- |
| title / description / canonical / OGP | 全ページあり | ○ |
| 構造化データ | Organization・FAQPage（6問）・Service・BreadcrumbList・Article | △ 所在地・料金・サイト情報が無い |
| robots.txt | 全許可（AI クローラーの明示なし） | △ |
| llms.txt（AI 向けサイト要約） | 無し | × |
| 会社概要ページ（E-E-A-T の土台） | 無し | × |
| FAQ | 6問（会場条件中心）。「料金はいくら」「対応エリア」「〜とは」が無い | △ |
| 内部リンク | フッターがロゴ＋連絡先のみ | △ |
| サイトマップ | あり（記事含む） | ○ |
| Search Console / Bing Webmaster | 代表側の登録状況が未確認 | ？ |
| Google ビジネスプロフィール | 未登録（docs/setup/google-business.md） | × |

## 2. 実施したこと（2026-12-08 デプロイ）

### A. AI クローラーの受け入れ
- `site/robots.txt`: GPTBot / OAI-SearchBot / ChatGPT-User / ClaudeBot / Claude-SearchBot / PerplexityBot / Google-Extended / Bingbot / Applebot / CCBot / meta-externalagent などを**明示的に Allow**。
- `site/llms.txt` を新設: 会社・サービス・料金・対象・連絡先・全記事 URL を AI が読みやすい Markdown で要約。

### B. 構造化データの強化
- トップ: Organization を `Organization + LocalBusiness` に拡張（所在地 大阪市西区、営業時間、SNS/LINE の sameAs、`knowsAbout`、`makesOffer` で主要5商材の価格）。`WebSite` を追加。
- トップ FAQ を 6問 → **12問**に拡充し、FAQPage スキーマを本文から自動生成（「キッズライセンスパークとは」「料金はいくら」「対応エリア」「単体レンタル可否」「安全面」「開催できる業種」）。
- 各商材ページの Service に `offers`（商品名・価格・JPY）を追加。
- 会社概要ページに `AboutPage` ＋ Organization。

### C. AI が引用しやすい本文
- 各商材ページの冒頭を「〇〇とは、…です」という**定義文**に書き換え（klp / punilab / seal / charm / air）。
- トップの description を「会社名＋何の会社か＋料金レンジ」に変更。

### D. E-E-A-T と内部リンク
- `site/company.html`（会社概要）を新設: 会社名・事業内容・所在地（北堀江、詳細は非公開）・対応エリア・連絡先・SNS・主なお客様・サービス一覧・方針。
- 全ページのフッターに所在地と「会社概要／各商材／料金／FAQ／コラム」のリンク列を追加（記事ページ含む 19 ページ）。

### E. 索引の即時反映
- IndexNow（Bing・Yandex・Naver。**ChatGPT 検索は Bing の索引を使う**）: 鍵ファイル `site/<key>.txt` を設置し、
  デプロイ成功後に `tools/indexnow_submit.py` で sitemap の全 URL を自動通知（`.github/workflows/deploy.yml` の `indexnow` ジョブ）。

## 3. 代表にお願いしたいこと（AI 側はできない作業）

| # | 作業 | 目安 | 理由 |
| --- | --- | --- | --- |
| 1 | **Google Search Console** に nextvision.fun を登録し、サイトマップ `https://nextvision.fun/sitemap.xml` を送信。URL 検査で `company.html` と `index.html` の「インデックス登録をリクエスト」 | 15分 | Google / AI Overview の入口。実クエリが取れると記事テーマを実データで決められる |
| 2 | **Bing Webmaster Tools** に登録（Search Console からのインポートで数クリック） | 10分 | ChatGPT 検索・Copilot の索引元。IndexNow の受信状況も確認できる |
| 3 | **Google ビジネスプロフィール**登録（`docs/setup/google-business.md`） | 20分 | 「エア遊具 レンタル 大阪」などの地域検索と AI の「大阪の会社」質問に強く効く |
| 4 | Instagram / TikTok / LINE のプロフィールに **HP の URL** を記載（未記載なら） | 5分 | AI は外部プロフィールの一致で会社を同定する |
| 5 | 会社概要に**代表者名・設立年**を載せてよいか判断 | 1分 | 載せると E-E-A-T と AI の同定精度が上がる。指示があれば追記します |
| 6 | 可能なら取引先ロゴ or 「開催実績 ○件・○施設」などの**数字**の掲載可否 | 判断のみ | 「実績の数字」は AI の引用理由になりやすい |

## 4. 継続施策（月次）

- **記事**: 毎週土曜の自動公開を継続。各記事は「結論を最初の2文で言う」「数字と条件を入れる」「FAQ 3問を末尾に置く」を徹底（`tools/build_article.py` に FAQ 自動出力を追加予定）。
- **Search Console 月次レビュー**: 表示回数が多くクリックが少ない語 → title/description の改善 or 新記事。`docs/marketing/article-queue.md` に反映。
- **AI 検索の実査**（月1回）: ChatGPT・Perplexity・Google AI モードで次の質問を投げ、NextVision が出るか記録する。
  - 「大阪で子ども向けの運転体験イベントを出張開催できる会社」
  - 「商業施設のキッズイベントでエア遊具をレンタルする料金の相場」
  - 「こども免許証がもらえるイベントの会社」
  - 「住宅展示場のファミリー集客イベントのアイデア」
- **外部での言及づくり**: 開催先への掲載依頼（施設のイベント告知ページに社名＋リンク）、プレスリリース（新商品・キャンペーン）、業界ポータルへの登録。AI は第三者サイトでの一致を重視する。

## 5. 効果の見方

| 指標 | 取る場所 | 目標（3か月） |
| --- | --- | --- |
| 検索表示回数・クリック | Search Console | 表示 3,000／月、クリック 100／月 |
| 指名検索（NextVision・キッズライセンスパーク） | Search Console | 月 50 クリック |
| AI 検索での出現 | 月次実査（上記4問） | 4問中2問で引用 |
| 問い合わせ数（フォーム・LINE・電話） | リード台帳 | 月 5件 |

## 追加実施（2026-12-21・認知向上プロジェクト第1弾）

全体計画は `docs/marketing/awareness-project.md`。

- 商材ページ6つ（klp / punilab / seal / charm / snowdome / air）に **FAQ セクション＋FAQPage 構造化データ**（各4〜5問、「〜とは」「料金」「広さ」「対象年齢」「屋外可否」）と **関連コラム3本への内部リンク**を追加。実装スクリプトは FAQ 本文を HTML と JSON-LD の両方に同じ文言で出力（Google のガイドラインどおり本文と一致）。
- 公開済み記事12本に `keypoints` / `faq1〜3` を後付けし再生成（記事冒頭の要点ボックス・末尾FAQ・FAQPage）。
- 新商品（ビッグガチャ・スノードーム）を llms.txt / sitemap / `makesOffer` / `knowsAbout` に反映。
- 月次の AI 検索定点テスト（10問）を `awareness-project.md` §4-D に定義。記録先 `docs/marketing/ai-search-log.md`。
- 未着手（代表側）: Search Console / GA4 測定ID / Bing / Googleビジネスプロフィール（`awareness-project.md` §6）。

