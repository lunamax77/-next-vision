"""動作確認用のダミーエンジン(実際の音声認識はしない)。"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np

from .. import audio
from .base import Engine, ProgressFn, Segment

_LINES = [
    "本日はお集まりいただきありがとうございます。",
    "それでは来月のイベント出展について確認していきます。",
    "会場の搬入は朝八時からで問題ないでしょうか。",
    "はい、トラックは二台手配済みです。",
    "見積書は今週中に先方へ提出する予定です。",
    "では担当は営業チームでお願いします。",
]


class MockEngine(Engine):
    name = "mock"

    def transcribe(self, wav_path: Path, language: Optional[str], glossary: str = "",
                   progress: Optional[ProgressFn] = None) -> list[Segment]:
        duration = audio.probe_duration(wav_path) or 30.0
        segs: list[Segment] = []
        t, i, step = 0.0, 0, 5.0
        while t < duration:
            end = min(duration, t + step)
            text = _LINES[i % len(_LINES)]
            words = []
            n = max(1, len(text) // 4)
            for k in range(n):
                ws = t + (end - t) * k / n
                we = t + (end - t) * (k + 1) / n
                words.append({"start": ws, "end": we, "word": text[k * 4:(k + 1) * 4] if k < n - 1 else text[k * 4:]})
            segs.append({"start": t, "end": end, "text": text, "words": words})
            t, i = end, i + 1
            if progress:
                progress(min(1.0, t / duration))
        return segs

    def transcribe_array(self, samples: np.ndarray, language: Optional[str], glossary: str = "",
                         prompt: str = "") -> list[Segment]:
        dur = len(samples) / audio.SAMPLE_RATE
        if float(np.sqrt(np.mean(samples ** 2))) < 0.003:
            return []
        return [{"start": 0.0, "end": dur, "text": _LINES[int(dur * 10) % len(_LINES)]}]
