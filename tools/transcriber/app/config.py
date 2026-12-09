"""設定の読み込み(環境変数 > .env > 既定値)。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """依存を増やさないための最小限の .env 読み込み。既存の環境変数は上書きしない。"""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split(" #", 1)[0].strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


_load_dotenv(ROOT / ".env")


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


@dataclass
class Settings:
    host: str = _get("HOST", "127.0.0.1")
    port: int = int(_get("PORT", "8765") or 8765)
    app_password: str = _get("APP_PASSWORD")
    data_dir: Path = (ROOT / _get("DATA_DIR", "./data")).resolve()

    engine: str = _get("ENGINE", "local").lower()
    whisper_model: str = _get("WHISPER_MODEL", "large-v3-turbo")
    live_whisper_model: str = _get("LIVE_WHISPER_MODEL", "small")
    whisper_device: str = _get("WHISPER_DEVICE", "auto")
    whisper_compute_type: str = _get("WHISPER_COMPUTE_TYPE", "default")

    openai_api_key: str = _get("OPENAI_API_KEY")
    openai_base_url: str = _get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    openai_stt_model: str = _get("OPENAI_STT_MODEL", "whisper-1")

    diarization: bool = _get("DIARIZATION", "off").lower() in ("on", "1", "true", "yes")
    hf_token: str = _get("HF_TOKEN")
    diarization_model: str = _get("DIARIZATION_MODEL", "pyannote/speaker-diarization-3.1")

    anthropic_api_key: str = _get("ANTHROPIC_API_KEY")
    claude_model: str = _get("CLAUDE_MODEL", "claude-opus-5-5")
    claude_effort: str = _get("CLAUDE_EFFORT", "medium")

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "transcriber.db"

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key or _get("ANTHROPIC_AUTH_TOKEN"))

    @property
    def engine_sends_audio_outside(self) -> bool:
        return self.engine == "openai"


settings = Settings()
settings.audio_dir.mkdir(parents=True, exist_ok=True)
