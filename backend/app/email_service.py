"""SMTP email delivery service with HTML + plain-text templates and Reply-To support."""

from __future__ import annotations

import html
import logging
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Literal

from .config import Settings
from .schemas import EMAIL_PATTERN

logger = logging.getLogger(__name__)

EmailStatus = Literal["sent", "not_configured", "failed"]
IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


@dataclass(frozen=True)
class EmailDeliveryResult:
    status: EmailStatus
    sent: bool
    error: str | None = None


def extract_reply_to_email(contact: str) -> str | None:
    """Returns a sanitized email address suitable for Reply-To, or None if not an email."""
    candidate = (contact or "").strip()
    if not candidate or "\r" in candidate or "\n" in candidate:
        return None
    if EMAIL_PATTERN.match(candidate):
        return candidate
    return None


def _format_display_timestamp(iso_timestamp: str) -> str:
    try:
        parsed = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        ist_time = parsed.astimezone(IST_TIMEZONE)
        return ist_time.strftime("%d %b %Y, %I:%M %p IST")
    except ValueError:
        return iso_timestamp


def _render_contact_html(contact: str) -> str:
    escaped = html.escape(contact)
    reply_email = extract_reply_to_email(contact)
    if reply_email:
        href = html.escape(f"mailto:{reply_email}", quote=True)
        return f'<a href="{href}" style="color:#1D4ED8;text-decoration:none;">{escaped}</a>'
    tel_digits = re.sub(r"[^\d+]", "", contact or "")
    if tel_digits:
        href = html.escape(f"tel:{tel_digits}", quote=True)
        return f'<a href="{href}" style="color:#1D4ED8;text-decoration:none;">{escaped}</a>'
    return escaped


def build_enquiry_email(
    *,
    reference_id: str,
    received_at: str,
    name: str,
    business_name: str,
    contact: str = "",
    mobile: str = "",
    email: str = "",
    message: str,
    customer_whatsapp_url: str | None = None,
    whatsapp_greeting_status: str = "",
) -> tuple[str, str, str, str | None]:
    """Builds subject, plain-text body, HTML body, and optional Reply-To header."""
    resolved_email = extract_reply_to_email(email or contact)
    resolved_mobile = (mobile or ("" if resolved_email else contact)).strip()
    reply_to = resolved_email
    display_time = _format_display_timestamp(received_at)
    business_display = business_name or "-"
    mobile_display = resolved_mobile or "-"
    email_display = resolved_email or "-"
    greeting_display = whatsapp_greeting_status or "Not Applicable"

    subject = f"[{reference_id}] New Website Enquiry from {name}"

    text_body = (
        f"New Website Enquiry ({reference_id})\n"
        f"{'=' * 48}\n"
        f"Received          : {display_time}\n"
        f"Name              : {name}\n"
        f"Business          : {business_display}\n"
        f"Mobile            : {mobile_display}\n"
        f"Email             : {email_display}\n"
        f"WhatsApp Greeting : {greeting_display}\n"
        f"\nMessage:\n{message}\n"
    )
    if customer_whatsapp_url:
        text_body += f"\n1-Click Send WhatsApp Greeting:\n{customer_whatsapp_url}\n"
    if reply_to:
        text_body += f"\nTip: Reply directly to this email to respond to {name} ({reply_to}).\n"

    escaped_ref = html.escape(reference_id)
    escaped_time = html.escape(display_time)
    escaped_name = html.escape(name)
    escaped_business = html.escape(business_display)
    escaped_message = html.escape(message).replace("\n", "<br>")
    mobile_html = _render_contact_html(resolved_mobile) if resolved_mobile else "-"
    email_html = _render_contact_html(resolved_email) if resolved_email else "-"
    greeting_badge_bg = "#DCFCE7" if greeting_display.startswith("Sent") else "#FEF3C7"
    greeting_badge_fg = "#166534" if greeting_display.startswith("Sent") else "#92400E"

    wa_action_block = ""
    if customer_whatsapp_url:
        safe_wa_url = html.escape(customer_whatsapp_url, quote=True)
        wa_button_label = (
            f"Open WhatsApp Chat with {escaped_name}"
            if greeting_display.startswith("Sent")
            else f"Send WhatsApp Greeting to {escaped_name}"
        )
        wa_action_block = (
            '<div style="margin-top:20px;">'
            f'<a href="{safe_wa_url}" target="_blank" rel="noopener noreferrer" '
            'style="display:inline-block;padding:12px 20px;background-color:#15803D;color:#FFFFFF;'
            'text-decoration:none;border-radius:8px;font-size:14px;font-weight:600;">'
            f'{wa_button_label} &rarr;</a>'
            '</div>'
        )

    reply_banner = ""
    if reply_to:
        reply_banner = (
            '<p style="margin:16px 0 0;padding:12px 14px;background-color:#EFF6FF;'
            'border-left:4px solid #1D4ED8;border-radius:6px;font-size:13px;color:#1E3A8A;">'
            f"<strong>Quick Reply:</strong> Reply directly to this email to respond to "
            f"{escaped_name} ({html.escape(reply_to)})."
            "</p>"
        )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:24px 12px;background-color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0F172A;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;background-color:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="background-color:#1D4ED8;padding:20px 24px;color:#FFFFFF;">
        <div style="font-size:12px;letter-spacing:0.06em;text-transform:uppercase;opacity:0.85;margin-bottom:4px;">New Website Enquiry</div>
        <div style="font-size:20px;font-weight:700;line-height:1.3;">{escaped_name}</div>
        <div style="margin-top:8px;display:inline-block;padding:4px 10px;background-color:rgba(255,255,255,0.18);border-radius:999px;font-size:12px;font-weight:600;">
          Ref: {escaped_ref}
        </div>
      </td>
    </tr>
    <tr>
      <td style="padding:24px;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;font-size:14px;">
          <tr>
            <td style="padding:8px 0;color:#64748B;width:135px;vertical-align:top;border-bottom:1px solid #F1F5F9;">Received</td>
            <td style="padding:8px 0;color:#0F172A;font-weight:500;border-bottom:1px solid #F1F5F9;">{escaped_time}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;vertical-align:top;border-bottom:1px solid #F1F5F9;">Name</td>
            <td style="padding:8px 0;color:#0F172A;font-weight:600;border-bottom:1px solid #F1F5F9;">{escaped_name}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;vertical-align:top;border-bottom:1px solid #F1F5F9;">Business</td>
            <td style="padding:8px 0;color:#0F172A;border-bottom:1px solid #F1F5F9;">{escaped_business}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;vertical-align:top;border-bottom:1px solid #F1F5F9;">Mobile No</td>
            <td style="padding:8px 0;color:#0F172A;font-weight:500;border-bottom:1px solid #F1F5F9;">{mobile_html}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;vertical-align:top;border-bottom:1px solid #F1F5F9;">Email</td>
            <td style="padding:8px 0;color:#0F172A;font-weight:500;border-bottom:1px solid #F1F5F9;">{email_html}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;vertical-align:top;">WhatsApp Greeting</td>
            <td style="padding:8px 0;">
              <span style="display:inline-block;padding:2px 9px;border-radius:999px;background-color:{greeting_badge_bg};color:{greeting_badge_fg};font-size:12px;font-weight:600;">
                {html.escape(greeting_display)}
              </span>
            </td>
          </tr>
        </table>

        <div style="margin-top:20px;">
          <div style="font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:#64748B;margin-bottom:8px;">
            Enquiry Message
          </div>
          <div style="padding:16px;background-color:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;font-size:14px;line-height:1.65;color:#0F172A;">
            {escaped_message}
          </div>
        </div>
        {wa_action_block}
        {reply_banner}
      </td>
    </tr>
    <tr>
      <td style="padding:14px 24px;background-color:#F8FAFC;border-top:1px solid #E2E8F0;font-size:12px;color:#64748B;">
        Sent automatically by your Business Website FastAPI backend.
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, text_body, html_body, reply_to


def build_utr_email(
    *,
    reference_id: str,
    received_at: str,
    name: str,
    amount_formatted: str,
    utr: str,
    purpose: str = "",
    notes: str = "",
) -> tuple[str, str, str]:
    """Builds subject, plain-text body, and HTML body for a UTR payment confirmation."""
    display_time = _format_display_timestamp(received_at)
    purpose_display = purpose or "-"
    notes_display = notes or "-"

    subject = f"[{reference_id}] Payment UTR Submitted by {name}"

    text_body = (
        f"Payment UTR Confirmation Logged ({reference_id})\n"
        f"{'=' * 48}\n"
        f"Status          : pending_manual_verification\n"
        f"Received        : {display_time}\n"
        f"Name / Business : {name}\n"
        f"Amount          : INR {amount_formatted}\n"
        f"UTR / Reference : {utr}\n"
        f"Purpose         : {purpose_display}\n"
        f"Notes           : {notes_display}\n"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:24px 12px;background-color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0F172A;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;background-color:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="background-color:#15803D;padding:20px 24px;color:#FFFFFF;">
        <div style="font-size:12px;letter-spacing:0.06em;text-transform:uppercase;opacity:0.9;margin-bottom:4px;">Payment UTR Confirmation</div>
        <div style="font-size:20px;font-weight:700;line-height:1.3;">INR {html.escape(amount_formatted)} &mdash; {html.escape(name)}</div>
        <div style="margin-top:8px;display:inline-block;padding:4px 10px;background-color:rgba(255,255,255,0.2);border-radius:999px;font-size:12px;font-weight:600;">
          Ref: {html.escape(reference_id)} &bull; Pending Manual Verification
        </div>
      </td>
    </tr>
    <tr>
      <td style="padding:24px;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;font-size:14px;">
          <tr>
            <td style="padding:8px 0;color:#64748B;width:140px;border-bottom:1px solid #F1F5F9;">Received</td>
            <td style="padding:8px 0;color:#0F172A;border-bottom:1px solid #F1F5F9;">{html.escape(display_time)}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;border-bottom:1px solid #F1F5F9;">Name / Business</td>
            <td style="padding:8px 0;color:#0F172A;font-weight:600;border-bottom:1px solid #F1F5F9;">{html.escape(name)}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;border-bottom:1px solid #F1F5F9;">Amount</td>
            <td style="padding:8px 0;color:#15803D;font-weight:700;border-bottom:1px solid #F1F5F9;">INR {html.escape(amount_formatted)}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;border-bottom:1px solid #F1F5F9;">UTR / Ref No.</td>
            <td style="padding:8px 0;color:#0F172A;font-family:monospace;font-weight:600;border-bottom:1px solid #F1F5F9;">{html.escape(utr)}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;border-bottom:1px solid #F1F5F9;">Purpose</td>
            <td style="padding:8px 0;color:#0F172A;border-bottom:1px solid #F1F5F9;">{html.escape(purpose_display)}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#64748B;">Notes</td>
            <td style="padding:8px 0;color:#0F172A;">{html.escape(notes_display)}</td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="padding:14px 24px;background-color:#F8FAFC;border-top:1px solid #E2E8F0;font-size:12px;color:#64748B;">
        Verify this UTR against your bank statement before confirming receipt.
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, text_body, html_body


def build_customer_enquiry_ack_email(
    *,
    reference_id: str,
    name: str,
    business_name: str,
    message: str,
    company_name: str = "Chetan Business Solutions",
    support_phone: str = "+91 74209 53494",
    support_email: str = "chetanpadwal9725@gmail.com",
) -> tuple[str, str, str]:
    """Builds a warm HTML + plain-text auto-acknowledgement email for the customer."""
    subject = f"We will get back to you shortly ({reference_id}) — {company_name}"

    text_body = (
        f"Hello {name},\n\n"
        f"Thank you for reaching out to {company_name}!\n"
        f"We have received your enquiry ({reference_id}) and will get back to you shortly.\n\n"
        f"Your Enquiry Summary:\n"
        f"- Reference ID : {reference_id}\n"
        f"- Business     : {business_name or '-'}\n"
        f"- Message      : {message}\n\n"
        f"Need a quicker response? Reply directly to this email or call/WhatsApp us at {support_phone}.\n\n"
        f"Warm regards,\n"
        f"{company_name}\n"
        f"https://chetanbusinessolutions.in\n"
    )

    escaped_name = html.escape(name)
    escaped_ref = html.escape(reference_id)
    escaped_business = html.escape(business_name or "-")
    escaped_message = html.escape(message).replace("\n", "<br>")
    escaped_company = html.escape(company_name)
    escaped_phone = html.escape(support_phone)
    escaped_email = html.escape(support_email)
    tel_href = html.escape(f"tel:{re.sub(r'[^\\d+]', '', support_phone)}", quote=True)
    wa_digits = re.sub(r"\D", "", support_phone)
    wa_href = html.escape(f"https://wa.me/{wa_digits}", quote=True)

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:24px 12px;background-color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0F172A;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;background-color:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="background:linear-gradient(135deg,#0F172A 0%,#1D4ED8 100%);padding:24px;color:#FFFFFF;">
        <div style="font-size:12px;letter-spacing:0.06em;text-transform:uppercase;opacity:0.85;margin-bottom:4px;">{escaped_company}</div>
        <div style="font-size:20px;font-weight:700;line-height:1.3;">Thank you for your enquiry, {escaped_name}!</div>
        <div style="margin-top:8px;display:inline-block;padding:4px 10px;background-color:rgba(255,255,255,0.18);border-radius:999px;font-size:12px;font-weight:600;">
          Ref: {escaped_ref}
        </div>
      </td>
    </tr>
    <tr>
      <td style="padding:24px;font-size:14px;line-height:1.65;color:#334155;">
        <p style="margin:0 0 14px;font-size:15px;color:#0F172A;font-weight:600;">
          We have received your message and will get back to you shortly.
        </p>
        <p style="margin:0 0 18px;">
          Our team reviews every enquiry personally so we can share the right solution and timeline for your business.
        </p>

        <div style="padding:16px;background-color:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;margin-bottom:18px;">
          <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#64748B;margin-bottom:8px;">
            Your Submitted Requirement
          </div>
          <div style="font-size:13px;color:#475569;margin-bottom:6px;">
            <strong>Business:</strong> {escaped_business}
          </div>
          <div style="font-size:14px;color:#0F172A;">
            {escaped_message}
          </div>
        </div>

        <p style="margin:0;font-size:13px;color:#475569;">
          Need an immediate chat? Reply directly to this email (<a href="mailto:{escaped_email}" style="color:#1D4ED8;text-decoration:none;">{escaped_email}</a>),
          call <a href="{tel_href}" style="color:#1D4ED8;text-decoration:none;">{escaped_phone}</a>,
          or message us on <a href="{wa_href}" style="color:#15803D;font-weight:600;text-decoration:none;">WhatsApp</a>.
        </p>
      </td>
    </tr>
    <tr>
      <td style="padding:14px 24px;background-color:#F8FAFC;border-top:1px solid #E2E8F0;font-size:12px;color:#64748B;">
        {escaped_company} &bull; Talegaon Dabhade, Maharashtra &bull; chetanbusinessolutions.in
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, text_body, html_body


def send_smtp_email(
    settings: Settings,
    *,
    subject: str,
    text_body: str,
    html_body: str | None = None,
    reply_to: str | None = None,
    to_email: str | None = None,
) -> EmailDeliveryResult:
    """Sends a multipart HTML + plain-text email via SMTP when configured.

    Distinguishes between:
    - `not_configured`: SMTP settings are incomplete (no attempt made)
    - `sent`: SMTP server accepted the message
    - `failed`: SMTP server rejected or timed out (details logged server-side)
    """
    if not settings.smtp_configured:
        return EmailDeliveryResult(status="not_configured", sent=False)

    recipient = (to_email or settings.notify_email).strip()
    if not recipient:
        return EmailDeliveryResult(status="not_configured", sent=False)

    from_address = settings.smtp_from_email or settings.smtp_user
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = (
        formataddr((settings.smtp_from_name, from_address))
        if settings.smtp_from_name
        else from_address
    )
    msg["To"] = recipient

    clean_reply_to = extract_reply_to_email(reply_to or "")
    if clean_reply_to:
        msg["Reply-To"] = clean_reply_to

    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    ssl_context = ssl.create_default_context()

    try:
        if settings.use_implicit_ssl:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout,
                context=ssl_context,
            ) as server:
                server.ehlo()
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout,
            ) as server:
                server.ehlo()
                server.starttls(context=ssl_context)
                server.ehlo()
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        logger.info("SMTP email sent to %s (subject=%r)", recipient, subject)
        return EmailDeliveryResult(status="sent", sent=True)
    except smtplib.SMTPAuthenticationError as exc:
        logger.error(
            "SMTP authentication failed for user=%s host=%s:%s (code=%s). "
            "For Gmail, ensure 2-Step Verification is enabled and use a 16-char App Password.",
            settings.smtp_user,
            settings.smtp_host,
            settings.smtp_port,
            exc.smtp_code,
        )
        return EmailDeliveryResult(
            status="failed",
            sent=False,
            error="SMTP authentication failed. Verify SMTP_USER and Gmail App Password.",
        )
    except Exception as exc:
        logger.exception(
            "SMTP delivery failed via %s:%s for subject=%r: %s",
            settings.smtp_host,
            settings.smtp_port,
            subject,
            exc,
        )
        return EmailDeliveryResult(
            status="failed",
            sent=False,
            error=f"SMTP delivery failed: {type(exc).__name__}",
        )
