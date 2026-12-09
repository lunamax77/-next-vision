"""リアルタイム文字起こし(WebSocket)。

ブラウザから 16kHz/モノラル/16bit PCM を受け取り、無音の区切りごとに文字起こしして返す。
録音終了後は、全体を高精度モデル+話者分離で処理し直す(ライブ結果は下書き扱い)。
"""
from __future__ import annotations

import asyncio
import json
import logging

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from . import audio, db, jobs
from .engines import get_engine

log = logging.getLogger(__name__)

SR = audio.SAMPLE_RATE
MIN_CHUNK = 2.5 * SR      # これより短い区切りでは処理しない
MAX_CHUNK = 12.0 * SR     # 無音がなくてもここで区切る
SILENCE_TAIL = int(0.5 * SR)
FRAME = int(0.1 * SR)


class LiveSession:
    def __init__(self, rec_id: str, language: str | None):
        self.rec_id = rec_id
        self.language = None if language in (None, "", "auto") else language
        self.writer = audio.WavAppender(jobs.rec_dir(rec_id) / "original.wav")
        self.buf = np.zeros(0, dtype=np.float32)
        self.buf_offset = 0.0           # buf の先頭が録音開始から何秒目か
        self.noise = 0.01               # 環境ノイズの推定値
        self.prev_text = ""
        self.busy = False
        self.engine = get_engine(live=True)
        self.glossary = db.get_setting("glossary")

    def add(self, pcm16: bytes) -> None:
        self.writer.write(pcm16)
        x = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        self.buf = np.concatenate([self.buf, x])
        for i in range(0, len(x) - FRAME + 1, FRAME):
            r = float(np.sqrt(np.mean(x[i:i + FRAME] ** 2)) + 1e-6)
            # 静かなフレームで追従し、うるさいフレームではゆっくり上げる(環境が変わっても追従)
            self.noise = self.noise * 0.9 + r * 0.1 if r < self.noise * 2 else self.noise * 1.002

    def _cut_point(self, force: bool) -> int:
        n = len(self.buf)
        if n < MIN_CHUNK and not force:
            return 0
        thresh = max(0.006, self.noise * 2.5)
        tail = self.buf[-SILENCE_TAIL:]
        if force or float(np.sqrt(np.mean(tail ** 2))) < thresh:
            return n
        if n >= MAX_CHUNK:
            # 後半で一番静かな位置で切る
            start = int(n * 0.5)
            frames = [(float(np.sqrt(np.mean(self.buf[i:i + FRAME] ** 2))), i)
                      for i in range(start, n - FRAME, FRAME)]
            return min(frames)[1] + FRAME if frames else n
        return 0

    def take_chunk(self, force: bool = False) -> tuple[np.ndarray, float] | None:
        cut = self._cut_point(force)
        if not cut:
            return None
        chunk, offset = self.buf[:cut], self.buf_offset
        self.buf = self.buf[cut:]
        self.buf_offset += cut / SR
        if float(np.sqrt(np.mean(chunk ** 2))) < max(0.004, self.noise * 1.5):
            return None  # ほぼ無音
        return chunk, offset

    def transcribe(self, chunk: np.ndarray, offset: float) -> list[dict]:
        segs = self.engine.transcribe_array(chunk, self.language, self.glossary, self.prev_text)
        out = []
        for s in segs:
            text = s["text"].strip()
            if not text:
                continue
            seg = {"start": offset + s["start"], "end": offset + s["end"], "text": text, "speaker": "S1"}
            seg["id"] = db.append_segment(self.rec_id, seg)
            out.append(seg)
            self.prev_text = (self.prev_text + text)[-200:]
        return out


async def handle(ws: WebSocket, rec_id: str) -> None:
    rec = db.get_recording(rec_id)
    if rec is None or rec["status"] != "recording":
        await ws.close(code=4404)
        return
    await ws.accept()
    try:
        sess = LiveSession(rec_id, rec.get("language"))
    except Exception as e:
        await ws.send_json({"type": "error", "message": str(e)})
        await ws.close()
        return
    if rec.get("speakers") in (None, {}):
        db.update_recording(rec_id, speakers={"S1": "話者1"})

    send_lock = asyncio.Lock()
    pending: set[asyncio.Task] = set()
    finalize = True
    last_saved = 0.0

    async def run_chunk(chunk: np.ndarray, offset: float) -> None:
        sess.busy = True
        try:
            segs = await asyncio.to_thread(sess.transcribe, chunk, offset)
            async with send_lock:
                for s in segs:
                    await ws.send_json({"type": "segment", **s})
        except Exception as e:
            log.warning("ライブ文字起こし失敗: %s", e)
            try:
                async with send_lock:
                    await ws.send_json({"type": "error", "message": str(e)})
            except Exception:
                pass
        finally:
            sess.busy = False

    def maybe_schedule(force: bool = False) -> None:
        if sess.busy and not force:
            return
        got = sess.take_chunk(force)
        if got:
            t = asyncio.create_task(run_chunk(*got))
            pending.add(t)
            t.add_done_callback(pending.discard)

    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if msg.get("bytes"):
                sess.add(msg["bytes"])
                maybe_schedule()
                if sess.writer.seconds - last_saved >= 5:
                    last_saved = sess.writer.seconds
                    db.update_recording(rec_id, duration=last_saved)
            elif msg.get("text"):
                data = json.loads(msg["text"])
                if data.get("type") == "stop":
                    finalize = bool(data.get("finalize", True))
                    break
    except WebSocketDisconnect:
        pass
    finally:
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        try:
            got = sess.take_chunk(force=True)
            if got:
                for s in await asyncio.to_thread(sess.transcribe, *got):
                    try:
                        await ws.send_json({"type": "segment", **s})
                    except Exception:
                        pass
        except Exception as e:
            log.warning("最後の区間の文字起こし失敗: %s", e)
        sess.writer.close()
        await asyncio.to_thread(_finish, rec_id, sess.writer.seconds, finalize)
        try:
            await ws.send_json({"type": "finished"})
            await ws.close()
        except Exception:
            pass


def _finish(rec_id: str, seconds: float, finalize: bool) -> None:
    d = jobs.rec_dir(rec_id)
    if seconds < 0.5:
        db.update_recording(rec_id, status="error", error="録音データがありません", duration=0)
        return
    audio.to_playback(d / "original.wav", d / "audio.mp3")
    db.update_recording(rec_id, duration=seconds, audio_file=f"{rec_id}/audio.mp3",
                        status="done", progress=1.0, stage="")
    if finalize:
        jobs.enqueue(rec_id)
