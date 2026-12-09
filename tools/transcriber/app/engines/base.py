from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable, Optional, TypedDict

import numpy as np

from .. import audio


class Word(TypedDict):
    start: float
    end: float
    word: str


class Segment(TypedDict, total=False):
    start: float
    end: float
    text: str
    speaker: str
    words: list[Word]


ProgressFn = Callable[[float], None]


class EngineError(RuntimeError):
    pass


class Engine:
    name = "base"
    sends_audio_outside = False

    def transcribe(
        self,
        wav_path: Path,
        language: Optional[str],
        glossary: str = "",
        progress: Optional[ProgressFn] = None,
    ) -> list[Segment]:
        raise NotImplementedError

    def transcribe_array(
        self, samples: np.ndarray, language: Optional[str], glossary: str = "", prompt: str = ""
    ) -> list[Segment]:
        """ライブ用: 16kHz float32 の短い音声を文字起こしする(既定は一時WAV経由)。"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "chunk.wav"
            pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()
            audio.write_wav(p, pcm)
            return self.transcribe(p, language, glossary)
