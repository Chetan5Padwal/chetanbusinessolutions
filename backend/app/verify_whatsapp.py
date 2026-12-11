"""CLI utility to test Meta WhatsApp Cloud API settings configured in `backend/.env`.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.verify_whatsapp
    .\\.venv\\Scripts\\python.exe -m app.verify_whatsapp --send-test 917420953494
"""

from __future__ import annotations

import argparse
import sys

import httpx

from .config import get_settings
from .whatsapp_service import send_whatsapp_auto_reply


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify backend/.env Meta WhatsApp Cloud API configuration."
    )
    parser.add_argument(
        "--send-test",
        metavar="PHONE_DIGITS",
        default="",
        help="Send a live test auto-reply message to this WhatsApp number (digits with country code, e.g. 917420953494).",
    )
    args = parser.parse_args()

    settings = get_settings()
    print("Meta WhatsApp Cloud API Configuration:")
    print(f"  API Version     : {settings.whatsapp_api_version}")
    print(f"  Verify Token    : {'(set)' if settings.whatsapp_verify_token else '(not set)'}")
    print(f"  Phone Number ID : {settings.whatsapp_phone_number_id or '(not set)'}")
    print(f"  Access Token    : {'(set, ' + str(len(settings.whatsapp_access_token)) + ' chars)' if settings.whatsapp_access_token else '(not set)'}")
    print(f"  App Secret      : {'(set)' if settings.whatsapp_app_secret else '(optional, not set)'}")
    print(f"  Auto-Reply Text : {settings.whatsapp_auto_reply_text}")

    if not settings.whatsapp_cloud_api_configured:
        print(
            "\n[NOT CONFIGURED] Please set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID "
            "in backend/.env from Meta Developer Portal -> WhatsApp -> API Setup."
        )
        return 1

    # Check phone number metadata via Meta Graph API
    info_url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}"
    )
    try:
        res = httpx.get(
            info_url,
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
            params={"fields": "display_phone_number,verified_name,quality_rating"},
            timeout=15.0,
        )
        if 200 <= res.status_code < 300:
            data = res.json()
            print("\n[OK] Connected to Meta WhatsApp Cloud API!")
            print(f"  Display Phone  : {data.get('display_phone_number', '-')}")
            print(f"  Verified Name  : {data.get('verified_name', '-')}")
            print(f"  Quality Rating : {data.get('quality_rating', '-')}")
        else:
            print(f"\n[AUTH FAILED] Meta Graph API returned HTTP {res.status_code}: {res.text[:300]}")
            return 2
    except Exception as exc:
        print(f"\n[CONNECTION FAILED] {type(exc).__name__}: {exc}")
        return 2

    if args.send_test:
        target = "".join(ch for ch in args.send_test if ch.isdigit())
        result = send_whatsapp_auto_reply(
            settings,
            to_wa_id=target,
            custom_text=settings.whatsapp_auto_reply_text,
        )
        if result.sent:
            print(f"\n[OK] Live WhatsApp auto-reply sent to +{target}!")
            return 0
        print(f"\n[SEND RESULT: {result.status}] {result.error or ''}")
        return 0 if result.status == "cooldown" else 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
