"""CLI utility to test Gmail / SMTP credentials configured in `backend/.env`.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.verify_smtp
    .\\.venv\\Scripts\\python.exe -m app.verify_smtp --send-test
"""

from __future__ import annotations

import argparse
import smtplib
import ssl
import sys

from .config import get_settings
from .email_service import build_enquiry_email, send_smtp_email
from .services import generate_reference, utc_now_iso


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify backend/.env SMTP settings and optionally send a test email."
    )
    parser.add_argument(
        "--send-test",
        action="store_true",
        help="Send a sample HTML + plain-text enquiry email to NOTIFY_EMAIL.",
    )
    args = parser.parse_args()

    settings = get_settings()
    print("SMTP Configuration Summary:")
    print(f"  Host         : {settings.smtp_host or '(not set)'}")
    print(f"  Port         : {settings.smtp_port} ({'SSL' if settings.use_implicit_ssl else 'STARTTLS'})")
    print(f"  User         : {settings.smtp_user or '(not set)'}")
    print(f"  Password     : {'(set, ' + str(len(settings.smtp_password)) + ' chars)' if settings.smtp_password else '(not set)'}")
    print(f"  Notify Email : {settings.notify_email or '(not set)'}")
    print(f"  From         : {settings.smtp_from_name} <{settings.smtp_from_email or settings.smtp_user or 'not set'}>")

    if not settings.smtp_configured:
        print("\n[NOT CONFIGURED] Please populate SMTP_HOST, SMTP_USER, SMTP_PASSWORD, and NOTIFY_EMAIL in backend/.env.")
        return 1

    if args.send_test:
        subject, text_body, html_body, reply_to = build_enquiry_email(
            reference_id=generate_reference("TEST"),
            received_at=utc_now_iso(),
            name="SMTP Test Sender",
            business_name="Chetan Business Solutions",
            contact=settings.notify_email,
            message="This is a live test enquiry email from your FastAPI backend verifying Gmail SMTP delivery.",
        )
        result = send_smtp_email(
            settings,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            reply_to=reply_to,
        )
        if result.sent:
            print(f"\n[OK] Test email sent successfully to {settings.notify_email}!")
            return 0
        print(f"\n[FAILED] {result.error}")
        return 2

    # Connection + login check only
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
        print("\n[OK] SMTP connection, TLS, and authentication succeeded!")
        print("Run with --send-test to send a sample HTML email to NOTIFY_EMAIL.")
        return 0
    except smtplib.SMTPAuthenticationError as exc:
        print(
            f"\n[AUTH FAILED] Gmail rejected the credentials (code {exc.smtp_code}).\n"
            "Make sure 2-Step Verification is enabled and SMTP_PASSWORD is a 16-character Google App Password."
        )
        return 2
    except Exception as exc:
        print(f"\n[CONNECTION FAILED] {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
