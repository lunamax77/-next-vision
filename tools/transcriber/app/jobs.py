"""文字起こしジョブの実行(バックグラウンドの1スレッドで順番に処理)。"""
from __future__ import annotations

import logging
import queue
import threading
import time
from pathlib import Path

from . import audio, db, diarize
from .config import settings
from .engines import get_engine

log = logging.getLogger(__name__)

_q: "queue.Queue[str]" = queue.Queue()
_started = False
_start_lock = threading.Lock()


def rec_dir(rec_id: str) -> Path:
    d = settings.audio_dir / rec_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def original_path(rec_id: str) -> Path | None:
    for p in rec_dir(rec_id).glob("original.*"):
        return p
    return None


def enqueue(rec_id: str) -> None:
    db.update_recording(rec_id, status="queued", progress=0, stage="待機中", error="")
    _q.put(rec_id)


def queue_position(rec_id: str) -> int:
    return list(_q.queue).index(rec_id) + 1 if rec_id in _q.queue else 0


def start_worker() -> None:
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
    for rec_id in db.recover_interrupted():
        enqueue(rec_id)
    threading.Thread(target=_loop, name="transcribe-worker", daemon=True).start()


def _loop() -> None:
    while True:
        rec_id = _q.get()
        try:
            process(rec_id)
        except Exception as e:  # 1件の失敗で止めない
            log.exception("文字起こし失敗: %s", rec_id)
            db.update_recording(rec_id, status="error", error=str(e), stage="")
        finally:
            _q.task_done()


def default_speaker_names(segments: list[dict], existing: dict[str, str]) -> dict[str, str]:
    names = dict(existing)
    for s in segments:
        spk = s.get("speaker")
        if spk and spk not in names:
            names[spk] = f"話者{spk[1:]}" if spk[1:].isdigit() else spk
    return names


def process(rec_id: str) -> None:
    rec = db.get_recording(rec_id)
    if rec is None:
        return
    src = original_path(rec_id)
    if src is None:
        raise RuntimeError("元の音声ファイルが見つかりません")

    d = rec_dir(rec_id)
    t0 = time.time()
    db.update_recording(rec_id, status="processing", stage="音声を変換中", progress=0.02)
    wav = audio.to_wav16k(src, d / "work.wav")
    duration = audio.probe_duration(wav)
    if not rec.get("audio_file"):
        audio.to_playback(src, d / "audio.mp3")
    db.update_recording(rec_id, duration=duration, audio_file=f"{rec_id}/audio.mp3", progress=0.05)

    engine = get_engine(rec.get("engine") or None)
    glossary = db.get_setting("glossary")
    use_diar = diarize.available() and rec.get("num_speakers", 0) != 1
    span = 0.80 if use_diar else 0.93

    last = [0.0]

    def on_progress(p: float) -> None:
        if p - last[0] >= 0.01:
            last[0] = p
            db.update_recording(rec_id, progress=0.05 + span * p)

    db.update_recording(rec_id, stage="文字起こし中", engine=engine.name)
    language = rec.get("language") or None
    if language == "auto":
        language = None
    segments = engine.transcribe(wav, language, glossary, on_progress)

    if use_diar:
        db.update_recording(rec_id, stage="話者を識別中", progress=0.86)
        try:
            turns = diarize.diarize(wav, rec.get("num_speakers") or 0)
            segments = diarize.assign_speakers(segments, turns)
        except Exception as e:  # 話者分離に失敗しても文字起こしは残す
            log.warning("話者分離に失敗: %s", e)
    for s in segments:
        s.setdefault("speaker", "S1")
        if not s["speaker"]:
            s["speaker"] = "S1"
        s.pop("words", None)

    db.replace_segments(rec_id, segments)  # type: ignore[arg-type]
    speakers = default_speaker_names(segments, rec.get("speakers") or {})  # type: ignore[arg-type]
    db.update_recording(
        rec_id, status="done", stage="", progress=1.0, speakers=speakers,
        duration=duration or (segments[-1]["end"] if segments else 0),
    )
    try:
        wav.unlink()
    except OSError:
        pass
    log.info("完了 %s (%.1f秒の音声を%.1f秒で処理)", rec_id, duration, time.time() - t0)
