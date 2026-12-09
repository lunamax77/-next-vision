"""話者分離と、文字起こし結果への話者の割り当て。"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

from .config import settings
from .engines.base import Segment

log = logging.getLogger(__name__)

Turn = tuple[float, float, str]  # (start, end, speaker)

_pipeline = None
_lock = threading.Lock()


class DiarizationUnavailable(RuntimeError):
    pass


def available() -> bool:
    if not settings.diarization:
        return False
    try:
        import pyannote.audio  # noqa: F401
        return True
    except ImportError:
        return False


def _load():
    global _pipeline
    if _pipeline is None:
        try:
            from pyannote.audio import Pipeline
        except ImportError as e:
            raise DiarizationUnavailable("pyannote.audio がインストールされていません") from e
        try:
            _pipeline = Pipeline.from_pretrained(settings.diarization_model, token=settings.hf_token or None)
        except TypeError:  # pyannote 3.x
            _pipeline = Pipeline.from_pretrained(settings.diarization_model, use_auth_token=settings.hf_token or None)
        if _pipeline is None:
            raise DiarizationUnavailable("話者分離モデルを読み込めませんでした (HF_TOKEN と利用規約の同意を確認)")
        try:
            import torch
            if torch.cuda.is_available():
                _pipeline.to(torch.device("cuda"))
        except Exception:  # pragma: no cover
            pass
    return _pipeline


def diarize(wav_path: Path, num_speakers: int = 0) -> list[Turn]:
    pipe = _load()
    kwargs = {"num_speakers": num_speakers} if num_speakers > 0 else {}
    with _lock:
        result = pipe(str(wav_path), **kwargs)
    annotation = getattr(result, "speaker_diarization", result)  # pyannote 4.x / 3.x
    labels: dict[str, str] = {}
    turns: list[Turn] = []
    for seg, _, label in annotation.itertracks(yield_label=True):
        if label not in labels:
            labels[label] = f"S{len(labels) + 1}"
        turns.append((float(seg.start), float(seg.end), labels[label]))
    return turns


def _speaker_at(start: float, end: float, turns: list[Turn]) -> Optional[str]:
    """区間と最も重なる話者。重ならなければ最も近い話者。"""
    best, best_ov = None, 0.0
    for ts, te, spk in turns:
        if te < start:
            continue
        if ts > end:
            break
        ov = min(end, te) - max(start, ts)
        if ov > best_ov:
            best, best_ov = spk, ov
    if best is not None:
        return best
    mid = (start + end) / 2
    nearest = min(turns, key=lambda t: min(abs(t[0] - mid), abs(t[1] - mid)), default=None)
    return nearest[2] if nearest else None


def assign_speakers(segments: list[Segment], turns: list[Turn]) -> list[Segment]:
    """単語単位のタイムスタンプがあれば、話者が切り替わる位置で文を分割する。"""
    if not turns:
        return segments
    turns = sorted(turns)
    out: list[Segment] = []
    for seg in segments:
        words = seg.get("words") or []
        if len(words) < 2:
            out.append({**seg, "speaker": _speaker_at(seg["start"], seg["end"], turns) or ""})
            continue
        cur: Optional[Segment] = None
        for w in words:
            spk = _speaker_at(w["start"], w["end"], turns) or ""
            if cur is not None and cur["speaker"] == spk:
                cur["text"] += w["word"]
                cur["end"] = w["end"]
                cur["words"].append(w)
            else:
                if cur is not None:
                    out.append(cur)
                cur = {"start": w["start"], "end": w["end"], "text": w["word"], "speaker": spk, "words": [w]}
        if cur is not None:
            out.append(cur)
    # 1〜2文字だけの断片は前の発言にくっつける
    merged: list[Segment] = []
    for s in out:
        s["text"] = s["text"].strip()
        if not s["text"]:
            continue
        if merged and (len(s["text"]) <= 2 or merged[-1]["speaker"] == s["speaker"] and s["start"] - merged[-1]["end"] < 0.3 and len(merged[-1]["text"]) < 40):
            prev = merged[-1]
            joiner = "" if _is_cjk(prev["text"][-1:]) or _is_cjk(s["text"][:1]) else " "
            prev["text"] = prev["text"] + joiner + s["text"]
            prev["end"] = max(prev["end"], s["end"])
            continue
        merged.append(s)
    return merged


def _is_cjk(ch: str) -> bool:
    return bool(ch) and ord(ch) > 0x2E80
