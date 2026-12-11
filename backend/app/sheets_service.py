"""Google Sheets auto-append integration via Google Apps Script Web App webhook."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx

from .config import Settings

logger = logging.getLogger(__name__)

IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))
SheetSyncStatus = Literal["synced", "not_configured", "failed"]


@dataclass(frozen=True)
class SheetSyncResult:
    status: SheetSyncStatus
    synced: bool
    error: str | None = None


def format_ist_timestamp(iso_timestamp: str) -> str:
    try:
        parsed = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        ist_time = parsed.astimezone(IST_TIMEZONE)
        return ist_time.strftime("%d %b %Y, %I:%M %p IST")
    except ValueError:
        return iso_timestamp


def append_enquiry_to_google_sheet(
    settings: Settings,
    *,
    reference_id: str,
    received_at: str,
    source: str,
    name: str,
    business_name: str,
    mobile: str = "",
    email: str = "",
    contact: str = "",
    message: str,
    email_status: str,
    whatsapp_greeting: str = "Not Applicable",
    whatsapp_reply_url: str = "",
    lead_status: str = "New",
    notes: str = "",
) -> SheetSyncResult:
    """Appends a new enquiry row to the configured Google Sheet via Apps Script webhook."""
    if not settings.google_sheets_configured:
        return SheetSyncResult(status="not_configured", synced=False)

    email_label = {
        "sent": "Sent",
        "failed": "Failed",
        "not_configured": "Not Configured",
    }.get(email_status, email_status)

    resolved_contact = contact or " / ".join(part for part in (mobile, email) if part)
    payload = {
        "secret": settings.google_sheets_webhook_secret,
        "reference_id": reference_id,
        "received_at_ist": format_ist_timestamp(received_at),
        "source": source,
        "name": name,
        "business_name": business_name or "-",
        "mobile": mobile or "",
        "email": email or "",
        "contact": resolved_contact,
        "message": message,
        "email_alert": email_label,
        "whatsapp_greeting": whatsapp_greeting or "Not Applicable",
        "whatsapp_reply_url": whatsapp_reply_url or "",
        "lead_status": lead_status,
        "notes": notes,
    }

    try:
        response = httpx.post(
            settings.google_sheets_webhook_url,
            json=payload,
            timeout=float(settings.google_sheets_timeout),
            follow_redirects=True,
        )
        if 200 <= response.status_code < 300:
            try:
                data = response.json()
            except ValueError:
                data = {}
            if isinstance(data, dict) and data.get("ok") is False:
                error_msg = str(data.get("error") or "Google Sheet rejected request.")
                logger.error("Google Sheets webhook rejected %s: %s", reference_id, error_msg)
                return SheetSyncResult(status="failed", synced=False, error=error_msg)

            logger.info("Synced enquiry %s to Google Sheet.", reference_id)
            return SheetSyncResult(status="synced", synced=True)

        logger.error(
            "Google Sheets webhook HTTP %s for %s: %s",
            response.status_code,
            reference_id,
            response.text[:250],
        )
        return SheetSyncResult(
            status="failed",
            synced=False,
            error=f"Google Sheets webhook HTTP {response.status_code}",
        )
    except Exception as exc:
        logger.exception("Google Sheets sync failed for %s: %s", reference_id, exc)
        return SheetSyncResult(
            status="failed",
            synced=False,
            error=f"Google Sheets sync failed: {type(exc).__name__}",
        )
