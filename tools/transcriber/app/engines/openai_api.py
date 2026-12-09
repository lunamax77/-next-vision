"""OpenAI互換の音声認識API。音声が社外に送信されるため、利用は代表の承認後に。

OPENAI_BASE_URL を社内で立てた互換サーバー(例: faster-whisper-server)に向ければ
社内完結でも使えます。
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional

import httpx

from .. import audio
from ..config import settings
from .base import Engine, EngineError, ProgressFn, Segment

CHUNK_SEC = 600.0  # 25MB制限を避けるため10分ごとに分割


class OpenAIEngine(Engine):
    name = "openai"
    sends_audio_outside = True

    def _post(self, path: Path, language: Optional[str], prompt: str) -> dict:
        if not settings.openai_api_key and "api.openai.com" in settings.openai_base_url:
            raise EngineError("OPENAI_API_KEY が設定されていません")
        data = {
            "model": settings.openai_stt_model,
            "response_format": "verbose_json",
            "timestamp_granularities[]": "segment",
        }
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt
        headers = {"Authorization": f"Bearer {settings.openai_api_key}"} if settings.openai_api_key else {}
        with path.open("rb") as f:
            r = httpx.post(
                f"{settings.openai_base_url}/audio/transcriptions",
                headers=headers, data=data,
                files={"file": (path.name, f, "audio/mpeg")},
                timeout=600,
            )
        if r.status_code >= 400:
            raise EngineError(f"音声認識APIエラー ({r.status_code}): {r.text[:300]}")
        return r.json()

    def transcribe(self, wav_path: Path, language: Optional[str], glossary: str = "",
                   progress: Optional[ProgressFn] = None) -> list[Segment]:
        duration = audio.probe_duration(wav_path)
        prompt = ("用語: " + "、".join(glossary.split())) if glossary else ""
        out: list[Segment] = []
        with tempfile.TemporaryDirectory() as td:
            start = 0.0
            while start < max(duration, 0.01):
                length = min(CHUNK_SEC, duration - start) if duration else CHUNK_SEC
                chunk = audio.cut(wav_path, Path(td) / f"c{int(start)}.mp3", start, length)
                res = self._post(chunk, language, prompt)
                segs = res.get("segments") or []
                if not segs and res.get("text"):
                    segs = [{"start": 0.0, "end": length, "text": res["text"]}]
                for s in segs:
                    text = (s.get("text") or "").strip()
                    if text:
                        out.append({"start": start + float(s["start"]), "end": start + float(s["end"]), "text": text})
                start += CHUNK_SEC
                if progress and duration:
                    progress(min(1.0, start / duration))
                if not duration:
                    break
        return out
