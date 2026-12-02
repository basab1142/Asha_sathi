"""Settings loaded from .env. Import `settings` everywhere; never read os.environ directly."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    tg_bot_token: str = os.getenv("TG_BOT_TOKEN", "")
    tg_webhook_secret: str = os.getenv("TG_WEBHOOK_SECRET", "")
    allowed_tg_ids: list[str] = field(default_factory=lambda: _list("ALLOWED_TG_IDS"))

    db_path: str = os.getenv("DB_PATH", "data/asha.db")
    timezone: str = os.getenv("TIMEZONE", "Asia/Kolkata")


settings = Settings()


def today() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()
