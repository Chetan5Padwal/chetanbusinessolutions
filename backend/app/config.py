"""Environment-driven settings for the FastAPI backend.

No secrets are hard-coded here. Copy `.env.example` to `.env` and populate
your real values when deploying.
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


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _clean_smtp_password(raw: str) -> str:
    """Normalizes SMTP passwords (strips spaces Google includes in App Passwords)."""
    return "".join((raw or "").split())


@dataclass(frozen=True)
class Settings:
    app_name: str = field(
        default_factory=lambda: os.getenv("APP_NAME", "Business Website API")
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
            )
        )
    )
    data_dir: Path = field(
        default_factory=lambda: Path(os.getenv("DATA_DIR", str(BACKEND_DIR / "data")))
    )

    # Optional WhatsApp number (digits only with country code, e.g. 917420953494)
    whatsapp_number: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_NUMBER", "").strip()
    )

    # Optional Meta WhatsApp Cloud API settings (incoming webhook + outbound template replies)
    whatsapp_verify_token: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
    )
    whatsapp_access_token: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    )
    whatsapp_phone_number_id: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    )
    whatsapp_app_secret: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_APP_SECRET", "").strip()
    )
    whatsapp_api_version: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_API_VERSION", "v21.0").strip()
        or "v21.0"
    )
    whatsapp_auto_reply_text: str = field(
        default_factory=lambda: os.getenv(
            "WHATSAPP_AUTO_REPLY_TEXT",
            "We will get back to you shortly - Chetan Business Solutions",
        ).strip()
    )
    whatsapp_reply_cooldown_seconds: int = field(
        default_factory=lambda: int(
            os.getenv("WHATSAPP_REPLY_COOLDOWN_SECONDS", "86400")
        )
    )
    # Approved Meta Utility template for proactive WhatsApp replies to website form enquiries
    whatsapp_enquiry_template_name: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_ENQUIRY_TEMPLATE_NAME", "").strip()
    )
    whatsapp_enquiry_template_lang: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_ENQUIRY_TEMPLATE_LANG", "en").strip()
        or "en"
    )

    # Optional LLM / Gemini / OpenAI-compatible gateway settings for the AI assistant (/api/chat)
    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip()
    )
    gemini_model: str = field(
        default_factory=lambda: (
            os.getenv("GEMINI_MODEL")
            or os.getenv("GEMINI_CHAT_MODEL")
            or "gemini-2.5-flash"
        ).strip()
    )
    llm_base_url: str = field(
        default_factory=lambda: (
            os.getenv("LLM_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or os.getenv("base_url")
            or ""
        ).strip()
    )
    # Optional OpenAI-compatible embeddings for Hybrid Vector RAG (/embeddings)
    openai_api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip()
    )
    openai_embedding_model: str = field(
        default_factory=lambda: os.getenv(
            "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
        ).strip()
    )
    chat_rate_limit_per_min: int = field(
        default_factory=lambda: int(os.getenv("CHAT_RATE_LIMIT_PER_MIN", "20"))
    )

    # Optional Google Sheets auto-sync webhook (Google Apps Script Web App URL)
    google_sheets_webhook_url: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEETS_WEBHOOK_URL", "").strip()
    )
    google_sheets_webhook_secret: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEETS_WEBHOOK_SECRET", "").strip()
    )
    google_sheets_timeout: int = field(
        default_factory=lambda: int(os.getenv("GOOGLE_SHEETS_TIMEOUT", "15"))
    )

    # SMTP settings for live email alerts & customer auto-acknowledgements
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "").strip())
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", "").strip())
    smtp_password: str = field(
        default_factory=lambda: _clean_smtp_password(os.getenv("SMTP_PASSWORD", ""))
    )
    notify_email: str = field(
        default_factory=lambda: os.getenv("NOTIFY_EMAIL", "").strip()
    )
    smtp_from_email: str = field(
        default_factory=lambda: os.getenv("SMTP_FROM_EMAIL", "").strip()
    )
    smtp_from_name: str = field(
        default_factory=lambda: os.getenv(
            "SMTP_FROM_NAME", "Chetan Business Solutions"
        ).strip()
    )
    smtp_use_ssl: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("SMTP_USE_SSL"), default=False)
    )
    smtp_timeout: int = field(
        default_factory=lambda: int(os.getenv("SMTP_TIMEOUT", "15"))
    )
    send_customer_email_ack: bool = field(
        default_factory=lambda: _parse_bool(
            os.getenv("SEND_CUSTOMER_EMAIL_ACK"), default=True
        )
    )

    def __post_init__(self) -> None:
        cleaned_password = _clean_smtp_password(self.smtp_password)
        if cleaned_password != self.smtp_password:
            object.__setattr__(self, "smtp_password", cleaned_password)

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

    @property
    def embeddings_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_embedding_model)

    @property
    def google_sheets_configured(self) -> bool:
        return bool(self.google_sheets_webhook_url)

    @property
    def whatsapp_cloud_api_configured(self) -> bool:
        return bool(self.whatsapp_access_token and self.whatsapp_phone_number_id)

    @property
    def customer_whatsapp_ack_configured(self) -> bool:
        return bool(
            self.whatsapp_cloud_api_configured and self.whatsapp_enquiry_template_name
        )

    @property
    def use_implicit_ssl(self) -> bool:
        return self.smtp_use_ssl or self.smtp_port == 465


def get_settings() -> Settings:
    return Settings()
