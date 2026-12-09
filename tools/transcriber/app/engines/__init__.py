"""文字起こしエンジンの切り替え。"""
from __future__ import annotations

from ..config import settings
from .base import Engine, EngineError

_cache: dict[tuple[str, str], Engine] = {}


def get_engine(name: str | None = None, live: bool = False) -> Engine:
    name = (name or settings.engine).lower()
    key = (name, "live" if live else "batch")
    if key in _cache:
        return _cache[key]
    if name == "local":
        from .local_whisper import LocalWhisperEngine
        model = settings.live_whisper_model if live else settings.whisper_model
        engine: Engine = LocalWhisperEngine(model)
    elif name == "openai":
        from .openai_api import OpenAIEngine
        engine = OpenAIEngine()
    elif name == "mock":
        from .mock import MockEngine
        engine = MockEngine()
    else:
        raise EngineError(f"不明なエンジンです: {name}")
    _cache[key] = engine
    return engine


__all__ = ["Engine", "EngineError", "get_engine"]
