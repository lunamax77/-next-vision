"""ダミーエンジンで、取り込み〜文字起こし〜編集〜書き出し〜ライブ録音まで通しで確認する。"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pytest

TMP = Path(tempfile.mkdtemp(prefix="nvt-test-"))
os.environ.update({"ENGINE": "mock", "DATA_DIR": str(TMP), "DIARIZATION": "off", "ANTHROPIC_API_KEY": "", "APP_PASSWORD": ""})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app import ai, diarize  # noqa: E402
from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


def make_audio(path: Path, seconds: float = 12.0) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-ac", "1", str(path)],
        check=True,
    )
    return path


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def wait_done(client, rec_id: str, timeout: float = 30) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        r = client.get(f"/api/recordings/{rec_id}").json()
        if r["status"] in ("done", "error"):
            return r
        time.sleep(0.2)
    raise AssertionError("タイムアウト")


def upload(client, name="会議.mp3", seconds=12.0, **form) -> dict:
    p = make_audio(TMP / name, seconds)
    with p.open("rb") as f:
        r = client.post("/api/recordings", files={"file": (name, f, "audio/mpeg")}, data=form)
    assert r.status_code == 200, r.text
    return r.json()


def test_upload_transcribe_edit_export(client):
    rec = upload(client, title="営業定例")
    assert rec["title"] == "営業定例"
    done = wait_done(client, rec["id"])
    assert done["status"] == "done", done["error"]
    assert done["duration"] == pytest.approx(12.0, abs=0.2)
    assert done["audio_url"].endswith("audio.mp3")
    segs = done["segments"]
    assert len(segs) >= 2 and all(s["speaker"] == "S1" for s in segs)
    assert done["speakers"] == {"S1": "話者1"}

    # 再生用ファイル(Range対応)
    r = client.get(done["audio_url"], headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100

    # 本文の修正と話者名の変更
    sid = segs[0]["id"]
    assert client.patch(f"/api/recordings/{rec['id']}/segments/{sid}", json={"text": "修正した文章"}).status_code == 200
    assert client.patch(f"/api/recordings/{rec['id']}", json={"speakers": {"S1": "竹村", "S2": "佐藤"}}).status_code == 200
    assert client.patch(f"/api/recordings/{rec['id']}/segments/{sid}", json={"speaker": "S2"}).status_code == 200
    assert client.patch(f"/api/recordings/{rec['id']}/segments/{sid}", json={"speaker": "S9"}).status_code == 400

    # 書き出し
    txt = client.get(f"/api/recordings/{rec['id']}/export?fmt=txt").text
    assert "佐藤: 修正した文章" in txt and "[00:00:00]" in txt
    plain = client.get(f"/api/recordings/{rec['id']}/export?fmt=txt&time=0&speaker=0").text
    assert "\n修正した文章" in plain and "佐藤" not in plain
    srt = client.get(f"/api/recordings/{rec['id']}/export?fmt=srt").text
    assert "00:00:00,000 --> 00:00:05,000" in srt
    assert client.get(f"/api/recordings/{rec['id']}/export?fmt=vtt").text.startswith("WEBVTT")
    md = client.get(f"/api/recordings/{rec['id']}/export?fmt=md").text
    assert md.startswith("# 営業定例") and "佐藤" in md
    data = json.loads(client.get(f"/api/recordings/{rec['id']}/export?fmt=json").text)
    assert data["segments"][0]["speaker"] == "佐藤"
    docx = client.get(f"/api/recordings/{rec['id']}/export?fmt=docx")
    assert docx.status_code == 200 and docx.content[:2] == b"PK"
    assert "filename*=UTF-8''" in docx.headers["content-disposition"]

    # 検索(本文ヒット)
    hits = client.get("/api/recordings", params={"q": "修正した"}).json()
    assert [h["id"] for h in hits] == [rec["id"]] and "修正した" in hits[0]["hit"]
    assert client.get("/api/recordings", params={"q": "存在しない語"}).json() == []

    # 再文字起こし
    r = client.post(f"/api/recordings/{rec['id']}/retranscribe", json={"num_speakers": 2})
    assert r.status_code == 200
    again = wait_done(client, rec["id"])
    assert again["status"] == "done" and again["num_speakers"] == 2
    assert again["speakers"]["S1"] == "竹村"  # 付けた名前は残る

    # 削除
    assert client.delete(f"/api/recordings/{rec['id']}").status_code == 200
    assert client.get(f"/api/recordings/{rec['id']}").status_code == 404
    assert not (settings.audio_dir / rec["id"]).exists()


def test_video_upload_and_bad_files(client):
    p = TMP / "movie.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=6:size=160x120:rate=10",
                    "-f", "lavfi", "-i", "sine=duration=6", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(p)], check=True)
    with p.open("rb") as f:
        rec = client.post("/api/recordings", files={"file": ("movie.mp4", f, "video/mp4")}).json()
    assert wait_done(client, rec["id"])["status"] == "done"

    r = client.post("/api/recordings", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400
    r = client.post("/api/recordings", files={"file": ("empty.mp3", b"", "audio/mpeg")})
    assert r.status_code == 400

    with io.BytesIO(b"not audio at all") as f:
        bad = client.post("/api/recordings", files={"file": ("broken.mp3", f, "audio/mpeg")}).json()
    res = wait_done(client, bad["id"])
    assert res["status"] == "error" and "変換に失敗" in res["error"]


def test_glossary_settings(client):
    assert client.put("/api/settings", json={"glossary": " ネクストビジョン 竹村 "}).json() == {"glossary": "ネクストビジョン 竹村"}
    assert client.get("/api/settings").json()["glossary"] == "ネクストビジョン 竹村"


def test_ai_disabled_and_mocked(client, monkeypatch):
    rec = upload(client, name="ai.mp3", seconds=6)
    wait_done(client, rec["id"])
    assert client.get("/api/config").json()["ai_enabled"] is False
    assert client.post(f"/api/recordings/{rec['id']}/summary", json={"template": "minutes"}).status_code == 400

    captured = {}

    def fake_stream(system, messages):
        captured["system"], captured["messages"] = system, messages
        yield "## 概要\n"
        yield "- 搬入は8時から [00:00:10]"

    monkeypatch.setattr(type(settings), "ai_enabled", property(lambda self: True))
    monkeypatch.setattr(ai, "_stream", fake_stream)
    r = client.post(f"/api/recordings/{rec['id']}/summary", json={"template": "minutes"})
    assert r.status_code == 200 and "搬入は8時から" in r.text
    assert "[00:00:00] 話者1:" in captured["system"]
    assert client.get(f"/api/recordings/{rec['id']}").json()["summary"].startswith("## 概要")

    r = client.post(f"/api/recordings/{rec['id']}/chat", json={"question": "搬入は何時?"})
    assert r.status_code == 200
    chats = client.get(f"/api/recordings/{rec['id']}/chat").json()
    assert [c["role"] for c in chats] == ["user", "assistant"]
    # 2回目は履歴つきで送られる
    client.post(f"/api/recordings/{rec['id']}/chat", json={"question": "担当は?"})
    assert [m["role"] for m in captured["messages"]] == ["user", "assistant", "user"]

    def failing(system, messages):
        raise ai.AIUnavailable("APIキーが正しくありません")
        yield  # pragma: no cover

    monkeypatch.setattr(ai, "_stream", failing)
    r = client.post(f"/api/recordings/{rec['id']}/summary", json={"template": "todo"})
    assert "\u0000ERROR:APIキーが正しくありません" in r.text
    assert client.get(f"/api/recordings/{rec['id']}").json()["summary"].startswith("## 概要")  # 上書きされない


def _pcm(seconds: float, amp: float) -> bytes:
    t = np.arange(int(16000 * seconds)) / 16000
    return (np.sin(2 * np.pi * 300 * t) * amp * 32767).astype(np.int16).tobytes()


def test_live_recording(client):
    rec = client.post("/api/live/start", json={"title": "ライブ会議"}).json()
    assert rec["status"] == "recording"
    got = []
    with client.websocket_connect(f"/api/live/{rec['id']}/ws") as ws:
        for _ in range(3):  # 話す(3秒)→黙る(1秒) を3回
            for _ in range(30):
                ws.send_bytes(_pcm(0.1, 0.3))
            for _ in range(10):
                ws.send_bytes(_pcm(0.1, 0.0))
        ws.send_text(json.dumps({"type": "stop"}))
        while True:
            m = ws.receive_json()
            if m["type"] == "finished":
                break
            got.append(m)
    segs = [m for m in got if m["type"] == "segment"]
    assert len(segs) >= 3, got
    assert segs[0]["start"] == pytest.approx(0.0, abs=0.01)
    assert segs[1]["start"] == pytest.approx(4.0, abs=0.6)

    done = wait_done(client, rec["id"])  # 終了後に高精度で再処理される
    assert done["status"] == "done" and done["duration"] == pytest.approx(12.0, abs=0.2)
    assert done["audio_url"]
    # 終わったら再接続はできない
    with pytest.raises(Exception):
        with client.websocket_connect(f"/api/live/{rec['id']}/ws") as ws:
            ws.receive_json()


def test_assign_speakers_splits_on_turns():
    segs = [{
        "start": 0.0, "end": 4.0, "text": "はいそうですね了解です",
        "words": [
            {"start": 0.0, "end": 0.5, "word": "はい"},
            {"start": 0.5, "end": 1.5, "word": "そうですね"},
            {"start": 2.1, "end": 3.0, "word": "了解"},
            {"start": 3.0, "end": 4.0, "word": "です"},
        ],
    }, {"start": 5.0, "end": 6.0, "text": "次に行きます"}]
    turns = [(0.0, 1.8, "S1"), (2.0, 4.2, "S2"), (4.8, 6.5, "S1")]
    out = diarize.assign_speakers(segs, turns)
    assert [(s["speaker"], s["text"]) for s in out] == [("S1", "はいそうですね"), ("S2", "了解です"), ("S1", "次に行きます")]


def test_auth_required(client, monkeypatch):
    monkeypatch.setattr(settings, "app_password", "secret")
    assert client.get("/api/me").json() == {"auth_required": True, "authed": False}
    assert client.get("/api/recordings").status_code == 401
    assert client.post("/api/login", json={"password": "違う"}).status_code == 401
    r = client.post("/api/login", json={"password": "secret"})
    assert r.status_code == 200
    assert client.get("/api/recordings").status_code == 200
    client.post("/api/logout")
    client.cookies.clear()
    assert client.get("/api/recordings").status_code == 401
