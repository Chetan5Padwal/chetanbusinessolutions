"""Environment-driven settings for the FastAPI backend.

No secrets or personal contact details are hard-coded here. Copy `.env.example`
to `.env` and populate your real values when deploying.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _parse_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Business Website API")
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
            )
        )
    )
    data_dir: Path = Path(os.getenv("DATA_DIR", str(BACKEND_DIR / "data")))

    # Optional WhatsApp number (digits only with country code, e.g. 919876543210)
    whatsapp_number: str = os.getenv("WHATSAPP_NUMBER", "").strip()

    # Optional Gemini API settings for the AI FAQ assistant (/api/chat)
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    chat_rate_limit_per_min: int = int(os.getenv("CHAT_RATE_LIMIT_PER_MIN", "20"))

    # Optional SMTP settings for real email alerts
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
    notify_email: str = os.getenv("NOTIFY_EMAIL", "").strip()
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "").strip()

    @property
    def smtp_configured(self) -> bool:
        return bool(
            self.smtp_host
            and self.smtp_user
            and self.smtp_password
            and self.notify_email
        )

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)


def get_settings() -> Settings:
    return Settings()
