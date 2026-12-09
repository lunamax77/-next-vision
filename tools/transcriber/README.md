# NV 文字起こし(社内用・Notta型AI文字起こし)

会議・商談・打合せの音声を **文字起こし → 話者分け → AI議事録** にする社内Webアプリです。
初期設定では **音声は社内のPC/サーバーの中だけで処理** し、外部には送りません。

## できること

| 機能 | 内容 |
|---|---|
| ファイル取り込み | mp3 / m4a / wav / mp4 / mov / webm など。ドラッグ&ドロップ、複数ファイル可 |
| ブラウザ録音 | マイクのみ / **マイク+PCの音**(Zoom・Meet・Teams などのWeb会議を録音) |
| リアルタイム文字起こし | 録音しながら文字を表示。終了後に高精度モデルで全体を仕上げ直す |
| 話者の識別 | pyannote による自動話者分離(任意)。手動での振り分け・名前の変更も可 |
| 編集 | 本文をクリックして直接修正(自動保存)。話者の付け替え |
| 再生と同期 | 発言の時刻をクリックで頭出し。再生中の発言をハイライト、速度 0.75〜2倍 |
| 検索 | 全録音のタイトル・本文・要約・メモを横断検索。録音内の本文検索 |
| AI要約 | 議事録 / 要点 / ToDo抽出 / 商談メモ / インタビュー / 自由指示(Claude) |
| AIに質問 | 「決定事項は?」など、内容への質問に根拠の時刻つきで回答 |
| 用語集 | 社名・人名・専門用語を登録すると認識されやすくなる |
| 書き出し | Word / Markdown / テキスト / 字幕(SRT・VTT)/ JSON / コピー |
| ログイン | `APP_PASSWORD` を設定すると社内LAN共有時にパスワード保護 |

## 起動方法

必要なもの: Python 3.10以上、ffmpeg

```bash
cd tools/transcriber
pip install -r requirements.txt
cp .env.example .env      # 必要に応じて編集
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

ブラウザで http://127.0.0.1:8765 を開きます。

- **初回のみ**、Whisperモデル(large-v3-turbo で約1.6GB)のダウンロードが走ります。
- 社内LANで共有する場合は `.env` で `HOST=0.0.0.0` と `APP_PASSWORD` を設定してください。
  ブラウザ録音は `https` か `localhost` でしか動かないため、他のPCから録音も使う場合は
  社内の https リバースプロキシ(Caddy など)を前に置きます。

### 動作確認だけしたいとき(モデル不要)

```bash
ENGINE=mock python3 -m uvicorn app.main:app --port 8765
```

ダミーの文章が返るテストモードです。

## 精度と速度の目安

| 環境 | 推奨設定 | 1時間の音声の処理時間(目安) |
|---|---|---|
| NVIDIA GPU (VRAM 6GB以上) | `WHISPER_MODEL=large-v3` か `large-v3-turbo` | 数分 |
| CPUのみ(一般的なPC) | `WHISPER_MODEL=large-v3-turbo`(または `medium`) | 30分〜1時間程度 |

日本語の精度を最優先するなら、GPU付きのPCを1台用意して `large-v3` を使うのがおすすめです。

## 話者の識別を有効にする(任意)

1. `pip install pyannote.audio`
2. Hugging Face のアカウントで `pyannote/speaker-diarization-3.1` の利用条件に同意し、トークンを発行
3. `.env` に `DIARIZATION=on` と `HF_TOKEN=...` を設定

無効のときは全員が「話者1」になり、画面上で手動で振り分けられます。

## 外部送信についての注意(社内ルール)

既定の設定(`ENGINE=local`、AIキーなし)では、**データは一切社外に出ません**。
次の設定を有効にすると社外へのデータ送信が発生するため、**竹村代表の承認を得てから** 有効にしてください。

| 設定 | 送信されるもの | 送信先 |
|---|---|---|
| `ANTHROPIC_API_KEY`(AI要約・質問) | 文字起こしの**テキスト**(音声は送らない) | Anthropic (Claude) |
| `ENGINE=openai` | **音声** | OpenAI(または設定した互換API) |
| モデルの初回ダウンロード | なし(受信のみ) | Hugging Face |

## ファイル構成

```
app/
  main.py          Webサーバー(API・認証)
  jobs.py          文字起こしジョブ(バックグラウンドで順番に処理)
  live.py          リアルタイム文字起こし(WebSocket)
  engines/         文字起こしエンジン(local=faster-whisper / openai / mock)
  diarize.py       話者分離と、発言への話者の割り当て
  ai.py            Claude による要約・質問応答
  exporters.py     書き出し
  db.py / audio.py 保存(SQLite)と音声変換(ffmpeg)
static/            画面(ビルド不要のHTML/CSS/JS)
tests/             自動テスト(pytest)
data/              音声とDB(Git管理外)
```

## テスト

```bash
python3 -m pytest -q
```

取り込み・文字起こし・編集・書き出し・検索・ライブ録音・AI(モック)・ログインまでを通しで確認します。
