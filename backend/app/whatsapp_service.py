"""Meta WhatsApp Cloud API webhook parsing, signature verification, and auto-reply service."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings
from .schemas import EMAIL_PATTERN

logger = logging.getLogger(__name__)


def normalize_contact_to_whatsapp_id(contact: str, default_country_code: str = "91") -> str | None:
    """Converts a phone number entered in the enquiry form into WhatsApp digits (e.g. 917420953494).

    Returns None when the contact is an email address or does not look like a valid phone number.
    """
    raw = (contact or "").strip()
    if not raw or EMAIL_PATTERN.match(raw):
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return f"{default_country_code}{digits}"
    if 11 <= len(digits) <= 15:
        return digits
    return None


def build_customer_whatsapp_greeting_url(
    mobile: str,
    *,
    customer_name: str,
    reference_id: str,
    company_name: str = "Chetan Business Solutions",
) -> str | None:
    """Builds a 1-click wa.me link for the owner to greet the customer directly from WhatsApp Business."""
    wa_id = normalize_contact_to_whatsapp_id(mobile)
    if not wa_id:
        return None
    greeting = (
        f"Hi {customer_name.strip() or 'there'}, thank you for contacting {company_name} "
        f"regarding your enquiry ({reference_id}). We have received your message and will get back to you shortly!"
    )
    return f"https://wa.me/{wa_id}?text={quote(greeting, safe='')}"


@dataclass(frozen=True)
class IncomingWhatsAppMessage:
    message_id: str
    sender_wa_id: str
    sender_name: str
    message_type: str
    text: str
    timestamp: str


@dataclass(frozen=True)
class WhatsAppReplyResult:
    status: str  # "sent" | "not_configured" | "cooldown" | "failed"
    sent: bool
    error: str | None = None


def verify_meta_signature(
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Verifies Meta's X-Hub-Signature-256 header when WHATSAPP_APP_SECRET is set."""
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def _extract_message_text(msg: dict[str, Any]) -> str:
    msg_type = str(msg.get("type") or "unknown")
    if msg_type == "text":
        return str((msg.get("text") or {}).get("body") or "").strip()
    if msg_type == "button":
        return str((msg.get("button") or {}).get("text") or "").strip()
    if msg_type == "interactive":
        interactive = msg.get("interactive") or {}
        if "button_reply" in interactive:
            return str((interactive.get("button_reply") or {}).get("title") or "").strip()
        if "list_reply" in interactive:
            return str((interactive.get("list_reply") or {}).get("title") or "").strip()
    media = msg.get(msg_type)
    if isinstance(media, dict) and media.get("caption"):
        return str(media.get("caption")).strip()
    return f"[{msg_type} message]"


def extract_incoming_messages(payload: dict[str, Any]) -> list[IncomingWhatsAppMessage]:
    """Extracts user-sent WhatsApp messages from a Meta Cloud API webhook payload."""
    messages: list[IncomingWhatsAppMessage] = []
    entries = payload.get("entry")
    if not isinstance(entries, list):
        return messages

    for entry in entries:
        changes = (entry or {}).get("changes")
        if not isinstance(changes, list):
            continue
        for change in changes:
            value = (change or {}).get("value") or {}
            raw_messages = value.get("messages")
            if not isinstance(raw_messages, list):
                continue

            contacts_map: dict[str, str] = {}
            for contact in value.get("contacts") or []:
                wa_id = str((contact or {}).get("wa_id") or "").strip()
                profile_name = str(((contact or {}).get("profile") or {}).get("name") or "").strip()
                if wa_id and profile_name:
                    contacts_map[wa_id] = profile_name

            for raw_msg in raw_messages:
                if not isinstance(raw_msg, dict):
                    continue
                sender_wa_id = str(raw_msg.get("from") or "").strip()
                message_id = str(raw_msg.get("id") or "").strip()
                if not sender_wa_id or not message_id:
                    continue
                messages.append(
                    IncomingWhatsAppMessage(
                        message_id=message_id,
                        sender_wa_id=sender_wa_id,
                        sender_name=contacts_map.get(sender_wa_id, "WhatsApp Visitor"),
                        message_type=str(raw_msg.get("type") or "unknown"),
                        text=_extract_message_text(raw_msg),
                        timestamp=str(raw_msg.get("timestamp") or ""),
                    )
                )

    return messages


def _state_file(data_dir: Path) -> Path:
    return data_dir / "whatsapp_reply_state.json"


def _load_reply_state(data_dir: Path) -> dict[str, float]:
    path = _state_file(data_dir)
    if not path.exists():
        return {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(parsed, dict):
            return {str(k): float(v) for k, v in parsed.items()}
    except Exception:
        logger.warning("Could not read %s; resetting cooldown state.", path)
    return {}


def _save_reply_state(data_dir: Path, state: dict[str, float]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    _state_file(data_dir).write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def should_send_auto_reply(
    data_dir: Path,
    sender_wa_id: str,
    cooldown_seconds: int,
    *,
    now: float | None = None,
) -> bool:
    if cooldown_seconds <= 0:
        return True
    current_time = time.time() if now is None else now
    state = _load_reply_state(data_dir)
    last_sent = state.get(sender_wa_id)
    if last_sent is None:
        return True
    return (current_time - last_sent) >= cooldown_seconds


def mark_auto_reply_sent(
    data_dir: Path,
    sender_wa_id: str,
    *,
    now: float | None = None,
) -> None:
    current_time = time.time() if now is None else now
    state = _load_reply_state(data_dir)
    state[sender_wa_id] = current_time
    _save_reply_state(data_dir, state)


def send_whatsapp_auto_reply(
    settings: Settings,
    *,
    to_wa_id: str,
    reply_to_message_id: str | None = None,
    custom_text: str | None = None,
) -> WhatsAppReplyResult:
    """Sends a WhatsApp text reply via the official Meta WhatsApp Cloud API."""
    if not settings.whatsapp_cloud_api_configured:
        return WhatsAppReplyResult(status="not_configured", sent=False)

    if not should_send_auto_reply(
        settings.data_dir,
        to_wa_id,
        settings.whatsapp_reply_cooldown_seconds,
    ):
        return WhatsAppReplyResult(status="cooldown", sent=False)

    reply_text = (custom_text or settings.whatsapp_auto_reply_text).strip()
    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    body: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_wa_id,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": reply_text,
        },
    }
    if reply_to_message_id:
        body["context"] = {"message_id": reply_to_message_id}

    try:
        response = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.whatsapp_access_token}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=15.0,
        )
        if 200 <= response.status_code < 300:
            mark_auto_reply_sent(settings.data_dir, to_wa_id)
            logger.info("WhatsApp auto-reply sent to %s", to_wa_id)
            return WhatsAppReplyResult(status="sent", sent=True)

        logger.error(
            "WhatsApp Cloud API returned %s for recipient=%s: %s",
            response.status_code,
            to_wa_id,
            response.text[:300],
        )
        return WhatsAppReplyResult(
            status="failed",
            sent=False,
            error=f"WhatsApp API error ({response.status_code})",
        )
    except Exception as exc:
        logger.exception("WhatsApp auto-reply request failed for %s: %s", to_wa_id, exc)
        return WhatsAppReplyResult(
            status="failed",
            sent=False,
            error=f"WhatsApp request failed: {type(exc).__name__}",
        )


def send_whatsapp_enquiry_template(
    settings: Settings,
    *,
    to_wa_id: str,
    customer_name: str,
    reference_id: str,
) -> WhatsAppReplyResult:
    """Sends a business-initiated Meta WhatsApp Utility template reply to a website enquirer.

    Requires an approved Utility template (WHATSAPP_ENQUIRY_TEMPLATE_NAME) with two body
    placeholders: {{1}} = customer name, {{2}} = enquiry reference ID.
    Example template body:
      "Hi {{1}}, thank you for your enquiry ({{2}}). We will get back to you shortly - Chetan Business Solutions."
    """
    if not settings.customer_whatsapp_ack_configured:
        return WhatsAppReplyResult(status="not_configured", sent=False)

    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    body: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_wa_id,
        "type": "template",
        "template": {
            "name": settings.whatsapp_enquiry_template_name,
            "language": {"code": settings.whatsapp_enquiry_template_lang},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": customer_name[:60] or "there"},
                        {"type": "text", "text": reference_id},
                    ],
                }
            ],
        },
    }

    try:
        response = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.whatsapp_access_token}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=15.0,
        )
        if 200 <= response.status_code < 300:
            logger.info(
                "WhatsApp enquiry acknowledgement template sent to %s (ref=%s)",
                to_wa_id,
                reference_id,
            )
            return WhatsAppReplyResult(status="sent", sent=True)

        logger.error(
            "WhatsApp template API returned %s for recipient=%s: %s",
            response.status_code,
            to_wa_id,
            response.text[:300],
        )
        return WhatsAppReplyResult(
            status="failed",
            sent=False,
            error=f"WhatsApp template API error ({response.status_code})",
        )
    except Exception as exc:
        logger.exception("WhatsApp enquiry template failed for %s: %s", to_wa_id, exc)
        return WhatsAppReplyResult(
            status="failed",
            sent=False,
            error=f"WhatsApp template request failed: {type(exc).__name__}",
        )
