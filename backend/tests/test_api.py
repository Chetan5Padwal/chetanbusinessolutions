"""Automated tests for FastAPI enquiries, UTR confirmation, and AI chat endpoints."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(
    tmp_path: Path,
    whatsapp_number: str = "",
    chat_rate_limit_per_min: int = 20,
) -> TestClient:
    settings = Settings(
        app_name="Test Business API",
        data_dir=tmp_path / "data",
        whatsapp_number=whatsapp_number,
        gemini_api_key="",
        chat_rate_limit_per_min=chat_rate_limit_per_min,
        smtp_host="",
        smtp_user="",
        smtp_password="",
        notify_email="",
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
