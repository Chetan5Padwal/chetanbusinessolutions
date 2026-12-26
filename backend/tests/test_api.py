"""Automated tests for FastAPI enquiries, UTR confirmation, and AI chat endpoints."""

from __future__ import annotations

import hashlib
import hmac
import json
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(
    tmp_path: Path,
    whatsapp_number: str = "",
    chat_rate_limit_per_min: int = 20,
    smtp_configured: bool = False,
    google_sheets_webhook_url: str = "",
    whatsapp_verify_token: str = "",
    whatsapp_access_token: str = "",
    whatsapp_phone_number_id: str = "",
    whatsapp_enquiry_template_name: str = "",
) -> TestClient:
    settings = Settings(
        app_name="Test Business API",
        data_dir=tmp_path / "data",
        whatsapp_number=whatsapp_number,
        whatsapp_verify_token=whatsapp_verify_token,
        whatsapp_access_token=whatsapp_access_token,
        whatsapp_phone_number_id=whatsapp_phone_number_id,
        whatsapp_app_secret="",
        whatsapp_enquiry_template_name=whatsapp_enquiry_template_name,
        google_sheets_webhook_url=google_sheets_webhook_url,
        gemini_api_key="",
        llm_base_url="",
        openai_api_key="",
        chat_rate_limit_per_min=chat_rate_limit_per_min,
        smtp_host="smtp.gmail.com" if smtp_configured else "",
        smtp_user="owner@gmail.com" if smtp_configured else "",
        smtp_password="abcd efgh ijkl mnop" if smtp_configured else "",
        notify_email="owner@gmail.com" if smtp_configured else "",
        smtp_from_email="owner@gmail.com" if smtp_configured else "",
        smtp_from_name="Chetan Business Solutions",
        send_customer_email_ack=True,
    )
    return TestClient(create_app(settings_override=settings))


def test_health_endpoint(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["smtp_configured"] is False
    assert body["whatsapp_configured"] is False
    assert body["gemini_configured"] is False


def test_create_enquiry_success_and_logs_jsonl(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    response = client.post(
        "/api/enquiries",
        json={
            "name": "Asha Verma",
            "business_name": "City Medical Store",
            "contact": "+91 98765 43210",
            "message": "Looking for a medical store digital ordering website.",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["ok"] is True
    assert body["reference_id"].startswith("ENQ-")
    assert body["stored"] is True
    assert body["email_sent"] is False
    assert body["whatsapp_greeting_status"] == "Pending (1-Click)"

    log_file = tmp_path / "data" / "enquiries.jsonl"
    assert log_file.exists()
    saved = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert saved["name"] == "Asha Verma"
    assert saved["reference_id"] == body["reference_id"]


def test_create_enquiry_validation_rejects_bad_contact(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    response = client.post(
        "/api/enquiries",
        json={
            "name": "Asha",
            "contact": "not-valid",
            "message": "Need a business website soon.",
        },
    )
    assert response.status_code == 422


def test_record_utr_confirmation_success(tmp_path: Path) -> None:
    client = make_client(tmp_path, whatsapp_number="919876543210")
    response = client.post(
        "/api/payments/utr",
        json={
            "name": "Rajesh Traders",
            "amount": "5000",
            "utr": "412345678901",
            "purpose": "Distributor and Retailer Ordering Portal",
            "notes": "Advance payment",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["ok"] is True
    assert body["reference_id"].startswith("PAY-")
    assert body["verification_status"] == "pending_manual_verification"
    assert body["stored"] is True
    assert body["whatsapp_url"].startswith("https://wa.me/919876543210?text=")
    assert "412345678901" in body["whatsapp_message"]

    log_file = tmp_path / "data" / "utr_submissions.jsonl"
    assert log_file.exists()
    saved = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert saved["utr"] == "412345678901"


def test_record_utr_validation_rejects_short_utr(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    response = client.post(
        "/api/payments/utr",
        json={
            "name": "Rajesh Traders",
            "amount": 5000,
            "utr": "123",
        },
    )
    assert response.status_code == 422


def test_chat_endpoint_faq_fallback_answers_solutions_and_payments(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    res1 = client.post("/api/chat", json={"message": "What solutions do you offer?"})
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["mode"] == "faq_fallback"
    assert "Medical Store Digital Ordering Website" in body1["reply"]

    res2 = client.post("/api/chat", json={"message": "How do I pay via UPI and share UTR?"})
    assert res2.status_code == 200
    body2 = res2.json()
    assert "paytm.s4miozz@pty" in body2["reply"]


def test_chat_endpoint_rate_limit(tmp_path: Path) -> None:
    client = make_client(tmp_path, chat_rate_limit_per_min=2)
    assert client.post("/api/chat", json={"message": "Hi"}).status_code == 200
    assert client.post("/api/chat", json={"message": "Solutions?"}).status_code == 200
    assert client.post("/api/chat", json={"message": "Third request"}).status_code == 429


def test_enquiry_with_email_sends_owner_and_customer_ack_emails(
    tmp_path: Path, monkeypatch: Any
) -> None:
    sent_messages: list[EmailMessage] = []

    class _FakeSmtp:
        def __enter__(self) -> _FakeSmtp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def ehlo(self) -> None:
            return None

        def starttls(self, context: object = None) -> None:
            return None

        def login(self, user: str, password: str) -> None:
            assert password == "abcdefghijklmnop"

        def send_message(self, msg: EmailMessage) -> None:
            sent_messages.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", lambda *args, **kwargs: _FakeSmtp())

    client = make_client(
        tmp_path,
        whatsapp_number="917420953494",
        smtp_configured=True,
    )
    res = client.post(
        "/api/enquiries",
        json={
            "name": "Sneha Patil",
            "business_name": "Patil Diagnostics",
            "contact": "sneha@example.com",
            "message": "Need a medical ordering website for our store.",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["email_sent"] is True
    assert body["customer_notified"] is True
    assert body["customer_notify_channel"] == "email"
    assert body["whatsapp_greeting_status"] == "Not Applicable"
    assert "confirmation email has been sent" in body["message"]

    # 1st email goes to owner, 2nd email goes to customer
    assert len(sent_messages) == 2
    assert sent_messages[0]["To"] == "owner@gmail.com"
    assert sent_messages[0]["Reply-To"] == "sneha@example.com"
    assert sent_messages[1]["To"] == "sneha@example.com"
    assert "get back to you shortly" in sent_messages[1]["Subject"]


def test_enquiry_with_mobile_sends_whatsapp_template_and_syncs_sheet(
    tmp_path: Path, monkeypatch: Any
) -> None:
    http_calls: list[dict[str, Any]] = []

    class _FakeResponse:
        status_code = 200
        text = '{"ok": true}'

        def json(self) -> dict[str, Any]:
            return {"ok": True}

    def fake_post(url: str, **kwargs: Any) -> _FakeResponse:
        http_calls.append({"url": url, "json": kwargs.get("json")})
        return _FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)

    client = make_client(
        tmp_path,
        whatsapp_number="917420953494",
        whatsapp_access_token="EAAG-token",
        whatsapp_phone_number_id="123456789",
        whatsapp_enquiry_template_name="enquiry_acknowledgement",
        google_sheets_webhook_url="https://script.google.com/macros/s/test/exec",
    )
    res = client.post(
        "/api/enquiries",
        json={
            "name": "Ramesh Deshmukh",
            "business_name": "Mobile Shopee",
            "contact": "98765 43210",
            "message": "Looking for an inventory and billing website.",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["customer_notified"] is True
    assert body["customer_notify_channel"] == "whatsapp"
    assert body["whatsapp_greeting_status"] == "Sent (Auto)"
    assert body["sheet_synced"] is True

    # Verify WhatsApp template call + Google Sheets webhook call
    wa_call = next(c for c in http_calls if "graph.facebook.com" in c["url"])
    assert wa_call["json"]["to"] == "919876543210"
    assert wa_call["json"]["type"] == "template"
    assert wa_call["json"]["template"]["name"] == "enquiry_acknowledgement"

    sheet_call = next(c for c in http_calls if "script.google.com" in c["url"])
    assert sheet_call["json"]["name"] == "Ramesh Deshmukh"
    assert sheet_call["json"]["whatsapp_greeting"] == "Sent (Auto)"
    assert sheet_call["json"]["whatsapp_reply_url"].startswith("https://wa.me/919876543210?text=")


def test_whatsapp_webhook_verification_and_auto_reply(
    tmp_path: Path, monkeypatch: Any
) -> None:
    wa_calls: list[dict[str, Any]] = []

    class _FakeResp:
        status_code = 200
        text = "{}"

    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: (wa_calls.append({"url": url, "json": kw.get("json")}), _FakeResp())[1],
    )

    client = make_client(
        tmp_path,
        whatsapp_verify_token="secret-verify",
        whatsapp_access_token="EAAG-token",
        whatsapp_phone_number_id="999888",
    )
    verify = client.get(
        "/api/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "secret-verify", "hub.challenge": "42"},
    )
    assert verify.status_code == 200
    assert verify.text == "42"

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"wa_id": "919876543210", "profile": {"name": "Amit"}}],
                            "messages": [
                                {
                                    "from": "919876543210",
                                    "id": "wamid.1",
                                    "timestamp": "1733440000",
                                    "type": "text",
                                    "text": {"body": "Hello, need a website"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    res = client.post("/api/whatsapp/webhook", json=payload)
    assert res.status_code == 200
    assert res.json() == {"ok": True, "processed": 1, "replied": 1}
    assert wa_calls[0]["json"]["to"] == "919876543210"


def test_enquiry_with_separate_mobile_and_email_fields(
    tmp_path: Path, monkeypatch: Any
) -> None:
    sent_emails: list[EmailMessage] = []
    sheet_calls: list[dict[str, Any]] = []

    class _FakeSmtp:
        def __enter__(self) -> _FakeSmtp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def ehlo(self) -> None:
            return None

        def starttls(self, context: object = None) -> None:
            return None

        def login(self, user: str, password: str) -> None:
            return None

        def send_message(self, msg: EmailMessage) -> None:
            sent_emails.append(msg)

    class _FakeSheetResp:
        status_code = 200
        text = '{"ok": true}'

        def json(self) -> dict[str, Any]:
            return {"ok": True}

    monkeypatch.setattr(smtplib, "SMTP", lambda *args, **kwargs: _FakeSmtp())
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: (sheet_calls.append(kw.get("json") or {}), _FakeSheetResp())[1],
    )

    client = make_client(
        tmp_path,
        whatsapp_number="917420953494",
        smtp_configured=True,
        google_sheets_webhook_url="https://script.google.com/macros/s/test/exec",
    )
    res = client.post(
        "/api/enquiries",
        json={
            "name": "Nikhil Joshi",
            "business_name": "Joshi Pharmacy",
            "mobile": "+91 98765 43210",
            "email": "nikhil@example.com",
            "message": "Looking for a medical store ordering website.",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["customer_notified"] is True
    assert body["customer_notify_channel"] == "email"
    assert body["whatsapp_greeting_status"] == "Pending (1-Click)"
    assert body["sheet_synced"] is True
    assert len(sent_emails) == 2
    owner_email_raw = sent_emails[0].as_string()
    assert "Send WhatsApp Greeting" in owner_email_raw
    assert "https://wa.me/919876543210?text=" in owner_email_raw
    assert sheet_calls[0]["mobile"] == "+91 98765 43210"
    assert sheet_calls[0]["email"] == "nikhil@example.com"
    assert sheet_calls[0]["whatsapp_greeting"] == "Pending (1-Click)"
    assert sheet_calls[0]["whatsapp_reply_url"].startswith("https://wa.me/919876543210?text=")


def test_chat_intelligent_typo_tolerance_context_memory_and_hinglish(tmp_path: Path) -> None:
    client = make_client(tmp_path, whatsapp_number="917420953494")

    # 1. Typo tolerance ("medcal" -> Medical Store) + dynamic follow-ups + WhatsApp CTA
    res1 = client.post("/api/chat", json={"message": "Need a medcal stor website"})
    assert res1.status_code == 200
    body1 = res1.json()
    assert "Medical Store Digital Ordering Website" in body1["reply"]
    assert "service will be deployed within 1 week" in body1["reply"].lower()
    assert body1["suggested_solution"] == "Medical Store Digital Ordering Website"
    assert len(body1["suggestions"]) >= 2
    assert body1["whatsapp_url"].startswith("https://wa.me/917420953494?text=")

    # 2. Multi-turn context memory: follow-up pricing asks to call/meet with ZERO rupee figures
    res2 = client.post(
        "/api/chat",
        json={
            "message": "kitna kharcha aayega?",
            "history": [
                {"role": "user", "content": "Need a medical store website"},
                {"role": "assistant", "content": body1["reply"]},
            ],
        },
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert "₹" not in body2["reply"]
    assert "call" in body2["reply"].lower()
    assert "meeting" in body2["reply"].lower()
    assert "+91 74209 53494" in body2["reply"]
    assert body2["suggested_solution"] == "Medical Store Digital Ordering Website"

    # 3. Sensitive data safety guardrail
    res3 = client.post("/api/chat", json={"message": "my upi pin is 123456"})
    assert res3.status_code == 200
    body3 = res3.json()
    assert "never share" in body3["reply"].lower()
    assert body3["lead_captured"] is False

    # 4. Domain & hosting stays concise with zero internal technical leakage
    res4 = client.post("/api/chat", json={"message": "Do you handle domain & hosting?"})
    assert res4.status_code == 200
    body4 = res4.json()
    assert "Yes, we handle the complete technical setup so you don't have to worry about the backend." in body4["reply"]
    assert "service will be deployed within 1 week" in body4["reply"].lower()
    for hidden in ("aws", "ec2", "docker", "cloudflare"):
        assert hidden not in body4["reply"].lower()


def test_chat_auto_captures_visitor_mobile_to_email_and_google_sheet(
    tmp_path: Path, monkeypatch: Any
) -> None:
    sent_emails: list[EmailMessage] = []
    sheet_calls: list[dict[str, Any]] = []

    class _FakeSmtp:
        def __enter__(self) -> _FakeSmtp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def ehlo(self) -> None:
            return None

        def starttls(self, context: object = None) -> None:
            return None

        def login(self, user: str, password: str) -> None:
            return None

        def send_message(self, msg: EmailMessage) -> None:
            sent_emails.append(msg)

    class _FakeSheetResp:
        status_code = 200
        text = '{"ok": true}'

        def json(self) -> dict[str, Any]:
            return {"ok": True}

    monkeypatch.setattr(smtplib, "SMTP", lambda *args, **kwargs: _FakeSmtp())
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: (sheet_calls.append(kw.get("json") or {}), _FakeSheetResp())[1],
    )

    client = make_client(
        tmp_path,
        whatsapp_number="917420953494",
        smtp_configured=True,
        google_sheets_webhook_url="https://script.google.com/macros/s/test/exec",
    )

    res = client.post(
        "/api/chat",
        json={
            "message": "My name is Kiran, call me on 9876543210 for a coaching class portal",
            "history": [],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["lead_captured"] is True
    assert body["lead_reference_id"].startswith("CHAT-")
    assert "Kiran" in body["reply"]
    assert body["suggested_solution"] == "Coaching Class Management Portal"

    # Verify owner email + Google Sheet sync with Source="AI Chat"
    assert len(sent_emails) == 1
    assert "Send WhatsApp Greeting" in sent_emails[0].as_string()
    assert len(sheet_calls) == 1
    assert sheet_calls[0]["source"] == "AI Chat"
    assert sheet_calls[0]["name"] == "Kiran"
    assert sheet_calls[0]["mobile"] == "+91 98765 43210"
    assert sheet_calls[0]["whatsapp_reply_url"].startswith("https://wa.me/919876543210?text=")


def test_chat_hybrid_vector_embeddings_rag_and_caching(
    tmp_path: Path, monkeypatch: Any
) -> None:
    embed_calls: list[list[str]] = []
    chat_payloads: list[dict[str, Any]] = []

    class _FakeResp:
        def __init__(self, body: dict[str, Any]) -> None:
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return self._body

    async def fake_async_post(self: Any, url: str, **kwargs: Any) -> _FakeResp:
        payload = kwargs.get("json") or {}
        if url.endswith("/embeddings"):
            inputs = list(payload.get("input") or [])
            embed_calls.append(inputs)
            data = []
            for idx, text in enumerate(inputs):
                lower = text.lower()
                if "medical store" in lower or "syrups" in lower or "physician notes" in lower:
                    vec = [1.0, 0.0, 0.0]
                elif "coaching" in lower:
                    vec = [0.0, 1.0, 0.0]
                else:
                    vec = [0.0, 0.0, 1.0]
                data.append({"index": idx, "embedding": vec})
            return _FakeResp({"data": data})

        chat_payloads.append(payload)
        return _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "content": "We can build a Medical Store Digital Ordering Website for your pharmacy!"
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_async_post)

    settings = Settings(
        app_name="Test RAG API",
        data_dir=tmp_path / "data",
        whatsapp_number="917420953494",
        whatsapp_app_secret="",
        gemini_api_key="sk-test-chat",
        gemini_model="google/gemma-4-31b-it",
        llm_base_url="https://aicredits.in/v1",
        openai_api_key="sk-test-embed",
        openai_embedding_model="text-embedding-3-small",
        smtp_host="",
        smtp_user="",
        smtp_password="",
        notify_email="",
    )
    client = TestClient(create_app(settings_override=settings))

    # Zero-keyword paraphrase: no keyword overlap at all, pure semantic vector retrieval!
    res1 = client.post(
        "/api/chat",
        json={"message": "I want to sell syrups and tablets with physician notes"},
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["mode"] == "gemini"
    assert body1["model"] == "google/gemma-4-31b-it"
    assert body1["suggested_solution"] == "Medical Store Digital Ordering Website"
    assert (tmp_path / "data" / "kb_embeddings_cache.json").exists()
    # First call: 1 batch call for KB chunks + 1 call for user query
    assert len(embed_calls) == 2
    assert len(embed_calls[0]) > 5
    assert len(embed_calls[1]) == 1
    assert "Medical Store Digital Ordering Website" in chat_payloads[0]["messages"][0]["content"]

    # Second call reuses cached KB vectors -> only 1 extra embedding call (for the query)
    res2 = client.post(
        "/api/chat",
        json={"message": "Can people upload doctor slips for syrups?"},
    )
    assert res2.status_code == 200
    assert len(embed_calls) == 3
    assert len(embed_calls[2]) == 1


def test_chat_multilingual_marathi_hindi_and_devanagari_lead_capture(
    tmp_path: Path, monkeypatch: Any
) -> None:
    sheet_calls: list[dict[str, Any]] = []

    class _FakeSheetResp:
        status_code = 200
        text = '{"ok": true}'

        def json(self) -> dict[str, Any]:
            return {"ok": True}

    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: (sheet_calls.append(kw.get("json") or {}), _FakeSheetResp())[1],
    )

    client = make_client(
        tmp_path,
        whatsapp_number="917420953494",
        google_sheets_webhook_url="https://script.google.com/macros/s/test/exec",
    )

    # 1. Marathi domain & hosting query -> concise Marathi reply + 1-week promise + zero tech leakage
    res_mr = client.post(
        "/api/chat",
        json={
            "message": "डोमेन आणि होस्टिंग तुम्ही देता का?",
            "language": "mr",
        },
    )
    assert res_mr.status_code == 200
    body_mr = res_mr.json()
    assert "तांत्रिक सेटअप" in body_mr["reply"]
    assert "within 1 week" in body_mr["reply"].lower()
    for hidden in ("aws", "ec2", "docker", "cloudflare"):
        assert hidden not in body_mr["reply"].lower()
    assert any("?" in s or "किंमत" in s or "सेवा" in s for s in body_mr["suggestions"])

    # 2. Hindi/Hinglish domain & hosting query -> concise Hindi reply + 1-week promise
    res_hi = client.post(
        "/api/chat",
        json={
            "message": "क्या Domain और Hosting आप handle करते हैं?",
            "language": "hi",
        },
    )
    assert res_hi.status_code == 200
    body_hi = res_hi.json()
    assert "technical setup" in body_hi["reply"].lower()
    assert "within 1 week" in body_hi["reply"].lower()

    # 3. Devanagari spoken digits in Marathi auto-capture lead into Google Sheets
    res_mr_lead = client.post(
        "/api/chat",
        json={
            "message": "माझा नंबर ९८७६५ ४३२१० आहे, मला मेडिकल साठी वेबसाइट हवी आहे",
            "language": "mr",
        },
    )
    assert res_mr_lead.status_code == 200
    body_mr_lead = res_mr_lead.json()
    assert body_mr_lead["lead_captured"] is True
    assert body_mr_lead["lead_reference_id"].startswith("CHAT-")
    assert "धन्यवाद" in body_mr_lead["reply"]
    assert "within 1 week" in body_mr_lead["reply"].lower()
    assert len(sheet_calls) == 1
    assert sheet_calls[0]["source"] == "AI Chat"
    assert sheet_calls[0]["mobile"] == "+91 98765 43210"

    # 4. Spaced spoken English/Hinglish digits also capture mobile automatically
    res_spaced = client.post(
        "/api/chat",
        json={
            "message": "mera number 98 765 43211 hai callback chahiye",
            "language": "hi",
        },
    )
    assert res_spaced.status_code == 200
    body_spaced = res_spaced.json()
    assert body_spaced["lead_captured"] is True
    assert "धन्यवाद" in body_spaced["reply"]
    assert sheet_calls[1]["mobile"] == "+91 98765 43211"


def test_chat_llm_receives_marathi_and_hindi_language_instructions(
    tmp_path: Path, monkeypatch: Any
) -> None:
    captured_system_prompts: list[str] = []

    class _FakeResp:
        def __init__(self, content: str) -> None:
            self._content = content

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"choices": [{"message": {"content": self._content}}]}

    async def fake_async_post(self: Any, url: str, **kwargs: Any) -> _FakeResp:
        payload = kwargs.get("json") or {}
        messages = payload.get("messages") or []
        if messages:
            captured_system_prompts.append(messages[0].get("content", ""))
        return _FakeResp("नमस्कार! आम्ही तुमच्या दुकानासाठी वेबसाइट तयार करून देऊ.")

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_async_post)

    settings = Settings(
        app_name="Test Multilingual LLM API",
        data_dir=tmp_path / "data",
        whatsapp_number="917420953494",
        whatsapp_app_secret="",
        gemini_api_key="sk-test-chat",
        gemini_model="google/gemma-4-31b-it",
        llm_base_url="https://aicredits.in/v1",
        openai_api_key="",
        smtp_host="",
        smtp_user="",
        smtp_password="",
        notify_email="",
    )
    client = TestClient(create_app(settings_override=settings))

    res_mr = client.post(
        "/api/chat",
        json={"message": "मला किराणा दुकानासाठी वेबसाइट हवी आहे", "language": "mr"},
    )
    assert res_mr.status_code == 200
    assert "within 1 week" in res_mr.json()["reply"].lower()
    assert "Marathi (मराठी)" in captured_system_prompts[0]
    assert "STRICT NO-PRICING RULE" in captured_system_prompts[0]
    assert "₹10,000" not in captured_system_prompts[0]

    res_hi = client.post(
        "/api/chat",
        json={"message": "mujhe shop ke liye website chahiye", "language": "hi"},
    )
    assert res_hi.status_code == 200
    assert "Hindi / Hinglish (हिन्दी)" in captured_system_prompts[1]

    # Direct pricing/expenditure queries in Marathi, Hindi & English must NEVER disclose any price
    for lang, query, expected_phrase in (
        ("mr", "संपूर्ण सेटअपला किती खर्च येईल?", "माहिती देऊ शकत नाही"),
        ("hi", "complete setup ka total price kya hai?", "जानकारी नहीं दे सकते"),
        ("en", "What will be the expenditure for complete setup?", "cannot share pricing or setup cost details"),
    ):
        r = client.post("/api/chat", json={"message": query, "language": lang})
        assert r.status_code == 200
        reply = r.json()["reply"]
        assert "₹" not in reply
        assert "जानकारी नहीं देते" not in reply
        for banned in ("10,000", "18,000", "25,000", "55,000", "90,000", "4,000"):
            assert banned not in reply
        assert "+91 74209 53494" in reply
        assert expected_phrase in reply.lower()
        assert "within 1 week" in reply.lower()
