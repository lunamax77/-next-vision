"""ffmpeg を使った音声変換。"""
from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000


class AudioError(RuntimeError):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-3:]
        raise AudioError("音声の変換に失敗しました: " + " / ".join(tail))
    return proc


def probe_duration(path: Path) -> float:
    proc = _run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(path),
    ])
    try:
        return float(json.loads(proc.stdout)["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        return 0.0


def to_wav16k(src: Path, dst: Path) -> Path:
    """文字起こし用: 16kHz / モノラル / 16bit PCM。動画は音声だけ取り出す。"""
    _run([
        "ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn",
        "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(dst),
    ])
    return dst


def to_playback(src: Path, dst: Path) -> Path:
    """再生用: どのブラウザでも再生できる MP3(モノラル 64kbps)。"""
    _run([
        "ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn",
        "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k", str(dst),
    ])
    return dst


def cut(src: Path, dst: Path, start: float, length: float, fmt_args: list[str] | None = None) -> Path:
    args = fmt_args or ["-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "libmp3lame", "-b:a", "48k"]
    _run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{length:.3f}",
        "-i", str(src), *args, str(dst),
    ])
    return dst


def read_wav(path: Path) -> np.ndarray:
    """16bit PCM WAV を float32 [-1, 1] で読む。"""
    with wave.open(str(path), "rb") as w:
        frames = w.readframes(w.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def write_wav(path: Path, pcm16: bytes) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm16)


class WavAppender:
    """ライブ録音を少しずつ WAV に書き足す(ヘッダは close 時に確定)。"""

    def __init__(self, path: Path):
        self.path = path
        self._w = wave.open(str(path), "wb")
        self._w.setnchannels(1)
        self._w.setsampwidth(2)
        self._w.setframerate(SAMPLE_RATE)
        self.samples = 0

    def write(self, pcm16: bytes) -> None:
        self._w.writeframes(pcm16)
        self.samples += len(pcm16) // 2

    @property
    def seconds(self) -> float:
        return self.samples / SAMPLE_RATE

    def close(self) -> None:
        self._w.close()
