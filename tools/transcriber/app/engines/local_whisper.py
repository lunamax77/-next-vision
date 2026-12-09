"""faster-whisper による社内完結の文字起こし。音声は外部に送信されない。"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

import numpy as np

from ..config import settings
from .base import Engine, EngineError, ProgressFn, Segment

log = logging.getLogger(__name__)

# 日本語の句読点を出しやすくするための書き出し例
_JA_STYLE_PROMPT = "こんにちは。今日は、よろしくお願いします。"


def _device_and_type() -> tuple[str, str]:
    device = settings.whisper_device
    if device == "auto":
        try:
            import ctranslate2
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:  # pragma: no cover
            device = "cpu"
    ctype = settings.whisper_compute_type
    if ctype in ("", "default"):
        ctype = "float16" if device == "cuda" else "int8"
    return device, ctype


class LocalWhisperEngine(Engine):
    name = "local"

    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:  # pragma: no cover
                raise EngineError("faster-whisper がインストールされていません (pip install faster-whisper)") from e
            device, ctype = _device_and_type()
            log.info("Whisperモデルを読み込み中: %s (%s/%s)", self.model_name, device, ctype)
            try:
                self._model = WhisperModel(self.model_name, device=device, compute_type=ctype)
            except Exception as e:
                raise EngineError(
                    f"Whisperモデル「{self.model_name}」を読み込めませんでした。初回はモデルのダウンロードが必要です: {e}"
                ) from e
        return self._model

    def _prompt(self, language: Optional[str], glossary: str, prev: str = "") -> Optional[str]:
        parts = []
        if language in (None, "", "ja"):
            parts.append(_JA_STYLE_PROMPT)
        if glossary:
            parts.append("用語: " + "、".join(w for w in glossary.split() if w))
        if prev:
            parts.append(prev[-200:])
        return " ".join(parts) or None

    def _run(self, source, language: Optional[str], glossary: str, prev: str, word_ts: bool,
             vad: bool, total: float, progress: Optional[ProgressFn]) -> list[Segment]:
        model = self._load()
        with self._lock:
            seg_iter, info = model.transcribe(
                source,
                language=language or None,
                beam_size=5,
                vad_filter=vad,
                vad_parameters={"min_silence_duration_ms": 500} if vad else None,
                word_timestamps=word_ts,
                initial_prompt=self._prompt(language, glossary, prev),
                hotwords=" ".join(glossary.split()) or None,
                condition_on_previous_text=True,
            )
            total = total or float(getattr(info, "duration", 0) or 0)
            out: list[Segment] = []
            for s in seg_iter:
                text = s.text.strip()
                if not text:
                    continue
                seg: Segment = {"start": float(s.start), "end": float(s.end), "text": text}
                if word_ts and s.words:
                    seg["words"] = [
                        {"start": float(w.start), "end": float(w.end), "word": w.word} for w in s.words
                    ]
                out.append(seg)
                if progress and total:
                    progress(min(1.0, s.end / total))
        return out

    def transcribe(self, wav_path: Path, language: Optional[str], glossary: str = "",
                   progress: Optional[ProgressFn] = None) -> list[Segment]:
        return self._run(str(wav_path), language, glossary, "", True, True, 0.0, progress)

    def transcribe_array(self, samples: np.ndarray, language: Optional[str], glossary: str = "",
                         prompt: str = "") -> list[Segment]:
        return self._run(samples.astype(np.float32), language, glossary, prompt, False, True,
                         len(samples) / 16000, None)
