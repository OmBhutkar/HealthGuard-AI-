"""
Application settings, loaded from environment variables / .env file.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
DATA_DIR = BASE_DIR / "data"

load_dotenv(BASE_DIR / ".env")


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def _secret_key() -> str:
    """Use SECRET_KEY from env, else persist a generated one so sessions survive restarts."""
    key = _env("SECRET_KEY")
    if key:
        return key
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    key_file = DATA_DIR / ".secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_urlsafe(48)
    key_file.write_text(key)
    return key


@dataclass(frozen=True)
class Settings:
    app_name: str = "HealthGuard AI"
    version: str = "2.0.0"

    secret_key: str = field(default_factory=_secret_key)
    session_max_age: int = 60 * 60 * 12  # 12 hours

    # ChromaDB persistent storage
    chroma_dir: Path = field(default_factory=lambda: Path(_env("CHROMA_DIR") or DATA_DIR / "chroma"))
    legacy_excel_dir: Path = DATA_DIR

    # Groq LLM
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY"))
    groq_model: str = field(default_factory=lambda: _env("GROQ_MODEL", "openai/gpt-oss-120b"))
    groq_fast_model: str = field(default_factory=lambda: _env("GROQ_FAST_MODEL", "openai/gpt-oss-20b"))
    groq_stt_model: str = field(default_factory=lambda: _env("GROQ_STT_MODEL", "whisper-large-v3-turbo"))

    # Local emergency number used in AI guidance
    emergency_number: str = field(default_factory=lambda: _env("EMERGENCY_NUMBER", "112"))

    # Built-in super administrator
    admin_username: str = field(default_factory=lambda: _env("ADMIN_USERNAME", "Healthguard_AI"))
    admin_password: str = field(default_factory=lambda: _env("ADMIN_PASSWORD", ""))

    # Semantic search (ChromaDB embedding index for patients)
    semantic_search: bool = field(
        default_factory=lambda: _env("SEMANTIC_SEARCH", "true").lower() in ("1", "true", "yes")
    )

    @property
    def ai_enabled(self) -> bool:
        return bool(self.groq_api_key)


settings = Settings()

ADMIN_USER_ID = "ADMIN"

SIGNUP_ROLES = ["Caregiver", "Nurse", "Doctor", "Family Member"]
