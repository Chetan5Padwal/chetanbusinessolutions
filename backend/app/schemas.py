"""Pydantic v2 request and response schemas for FastAPI endpoints."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
PHONE_PATTERN = re.compile(r"^[+]?[\d\s()-]{7,18}$")
UTR_PATTERN = re.compile(r"^[A-Za-z0-9\-/]{6,35}$")


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    smtp_configured: bool
    whatsapp_configured: bool
    gemini_configured: bool


class EnquiryRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    business_name: str = Field(default="", max_length=160)
    contact: str = Field(..., min_length=5, max_length=160)
    message: str = Field(..., min_length=10, max_length=2000)

    @field_validator("name", "business_name", "contact", "message", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("contact")
    @classmethod
    def validate_contact(cls, value: str) -> str:
        if not EMAIL_PATTERN.match(value) and not PHONE_PATTERN.match(value):
            raise ValueError("Please provide a valid email address or phone number.")
        return value


class EnquiryResponse(BaseModel):
    ok: bool = True
    reference_id: str
    received_at: str
    stored: bool
    email_sent: bool
    message: str


class UtrConfirmationRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    amount: float = Field(..., gt=0, le=100_000_000)
    utr: str = Field(..., min_length=6, max_length=35)
    purpose: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=400)

    @field_validator("name", "utr", "purpose", "notes", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("amount", mode="before")
    @classmethod
    def parse_amount(cls, value: object) -> object:
        if isinstance(value, str):
            return value.replace(",", "").strip()
        return value

    @field_validator("utr")
    @classmethod
    def validate_utr(cls, value: str) -> str:
        if not UTR_PATTERN.match(value):
            raise ValueError(
                "UTR / reference number must be 6-35 alphanumeric characters."
            )
        return value


class UtrConfirmationResponse(BaseModel):
    ok: bool = True
    reference_id: str
    received_at: str
    verification_status: Literal["pending_manual_verification"] = (
        "pending_manual_verification"
    )
    stored: bool
    email_sent: bool
    whatsapp_message: str
    whatsapp_url: str | None = None
    message: str


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=800)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=600)
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()


class ChatResponse(BaseModel):
    ok: bool = True
    reply: str
    mode: Literal["gemini", "faq_fallback"]
    model: str | None = None
