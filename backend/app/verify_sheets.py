"""CLI utility to test the Google Sheets auto-sync webhook configured in `backend/.env`.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.verify_sheets --send-test
"""

from __future__ import annotations

import argparse
import sys

from .config import get_settings
from .services import generate_reference, utc_now_iso
from .sheets_service import append_enquiry_to_google_sheet


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify backend/.env Google Sheets webhook configuration."
    )
    parser.add_argument(
        "--send-test",
        action="store_true",
        help="Append a sample test enquiry row into your Google Sheet.",
    )
    args = parser.parse_args()

    settings = get_settings()
    print("Google Sheets Sync Configuration:")
    print(
        f"  Webhook URL : {settings.google_sheets_webhook_url or '(not set)'}"
    )
    print(
        f"  Secret      : {'(set)' if settings.google_sheets_webhook_secret else '(not set)'}"
    )

    if not settings.google_sheets_configured:
        print(
            "\n[NOT CONFIGURED] Set GOOGLE_SHEETS_WEBHOOK_URL in backend/.env "
            "after deploying the Apps Script Web App."
        )
        return 1

    if not args.send_test:
        print("\n[READY] Run with --send-test to append a test row to your Enquiries sheet.")
        return 0

    result = append_enquiry_to_google_sheet(
        settings,
        reference_id=generate_reference("TEST"),
        received_at=utc_now_iso(),
        source="Website",
        name="Test Lead",
        business_name="Chetan Business Solutions",
        mobile="+91 74209 53494",
        email="chetanpadwal9725@gmail.com",
        message="Sample test row from verify_sheets confirming auto-update works!",
        email_status="sent",
        whatsapp_greeting="Pending (1-Click)",
        whatsapp_reply_url="https://wa.me/917420953494?text=Hello%20Test%20Lead%2C%20thank%20you%20for%20contacting%20Chetan%20Business%20Solutions.",
        lead_status="New",
        notes="Safe to delete this test row",
    )
    if result.synced:
        print("\n[OK] Test enquiry row appended to your Google Sheet!")
        return 0

    print(f"\n[FAILED] {result.error}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
