"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    DATA_DIR = Path(tempfile.gettempdir()) / "fixmemory_data"
else:
    DATA_DIR = BASE_DIR / "data"
LOCAL_STORE_PATH = DATA_DIR / "repairs.json"

load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)

_PLACEHOLDER_MARKERS = (
    "your_new_api_key",
    "your_groq_api_key",
    "your_api_key",
    "changeme",
    "replace_me",
    "placeholder",
)


def is_valid_secret(value: str | None) -> bool:
    """Return True if a secret env var is populated and not a placeholder."""
    if not value:
        return False
    cleaned = value.strip()
    if len(cleaned) < 8:
        return False
    lowered = cleaned.lower()
    return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


@dataclass(frozen=True)
class Settings:
    """Runtime settings for FixMemory."""

    hindsight_url: str
    hindsight_api_key: str
    hindsight_bank_id: str
    hindsight_bank_name: str
    groq_api_key: str
    groq_model: str
    backend_url: str

    @property
    def hindsight_configured(self) -> bool:
        return bool(self.hindsight_url.strip()) and is_valid_secret(self.hindsight_api_key)

    @property
    def groq_configured(self) -> bool:
        return is_valid_secret(self.groq_api_key)


def get_settings() -> Settings:
    """Read current environment settings (reloading .env if updated)."""
    load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)
    return Settings(
        hindsight_url=os.getenv("HINDSIGHT_URL", "https://api.hindsight.ai").strip(),
        hindsight_api_key=os.getenv("HINDSIGHT_API_KEY", "").strip(),
        hindsight_bank_id=os.getenv("HINDSIGHT_BANK_ID", "solar-field-team").strip() or "solar-field-team",
        hindsight_bank_name=os.getenv("HINDSIGHT_BANK_NAME", "Solar Field Team").strip() or "Solar Field Team",
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b",
        backend_url=os.getenv("FIXMEMORY_BACKEND_URL", "http://127.0.0.1:8000").strip(),
    )
