"""FastAPI application for enquiries, UTR logging, and Gemini AI FAQ chat."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .schemas import (
    ChatRequest,
    ChatResponse,
    EnquiryRequest,
    EnquiryResponse,
    HealthResponse,
    UtrConfirmationRequest,
    UtrConfirmationResponse,
)
from .services import (
    SlidingWindowRateLimiter,
    append_jsonl_record,
    build_utr_whatsapp_message,
    build_whatsapp_url,
    format_amount,
    generate_chat_reply,
    generate_reference,
    is_whatsapp_configured,
    send_smtp_notification,
    utc_now_iso,
)


def _resolve_client_ip(request: Request) -> str:
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip.strip()
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def create_app(settings_override: Settings | None = None) -> FastAPI:
    initial_settings = settings_override or get_settings()
    chat_limiter = SlidingWindowRateLimiter(window_seconds=60)

    app = FastAPI(
        title=initial_settings.app_name,
        version="1.1.0",
        description=(
            "Lightweight FastAPI backend for business enquiries, manual UTR payment "
            "confirmations, and Gemini-powered FAQ assistant."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=initial_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    def resolve_settings() -> Settings:
        return settings_override or get_settings()

    @app.get("/api/health", response_model=HealthResponse, tags=["System"])
    def health_check(settings: Settings = Depends(resolve_settings)) -> HealthResponse:
        return HealthResponse(
            service=settings.app_name,
            smtp_configured=settings.smtp_configured,
            whatsapp_configured=is_whatsapp_configured(settings.whatsapp_number),
            gemini_configured=settings.gemini_configured,
        )

    @app.post(
        "/api/enquiries",
        response_model=EnquiryResponse,
        status_code=201,
        tags=["Enquiries"],
    )
    def create_enquiry(
        payload: EnquiryRequest,
        settings: Settings = Depends(resolve_settings),
    ) -> EnquiryResponse:
        reference_id = generate_reference("ENQ")
        received_at = utc_now_iso()

        record = {
            "reference_id": reference_id,
            "received_at": received_at,
            "name": payload.name,
            "business_name": payload.business_name,
            "contact": payload.contact,
            "message": payload.message,
        }
        append_jsonl_record(settings.data_dir, "enquiries.jsonl", record)

        email_body = (
            f"New Website Enquiry ({reference_id})\n"
            f"Received: {received_at}\n"
            f"Name: {payload.name}\n"
            f"Business: {payload.business_name or '-'}\n"
            f"Contact: {payload.contact}\n\n"
            f"Message:\n{payload.message}\n"
        )
        email_sent = send_smtp_notification(
            settings,
            subject=f"[{reference_id}] New Website Enquiry from {payload.name}",
            body=email_body,
        )

        if email_sent:
            response_message = (
                f"Thank you! Your enquiry ({reference_id}) was saved and an email notification was sent."
            )
        else:
            response_message = (
                f"Your enquiry ({reference_id}) was validated and recorded by the FastAPI backend. "
                "SMTP email delivery is not configured yet, so no email was sent."
            )

        return EnquiryResponse(
            reference_id=reference_id,
            received_at=received_at,
            stored=True,
            email_sent=email_sent,
            message=response_message,
        )

    @app.post(
        "/api/payments/utr",
        response_model=UtrConfirmationResponse,
        status_code=201,
        tags=["Payments"],
    )
    def record_utr_confirmation(
        payload: UtrConfirmationRequest,
        settings: Settings = Depends(resolve_settings),
    ) -> UtrConfirmationResponse:
        reference_id = generate_reference("PAY")
        received_at = utc_now_iso()

        record = {
            "reference_id": reference_id,
            "received_at": received_at,
            "verification_status": "pending_manual_verification",
            "name": payload.name,
            "amount": payload.amount,
            "utr": payload.utr,
            "purpose": payload.purpose,
            "notes": payload.notes,
        }
        append_jsonl_record(settings.data_dir, "utr_submissions.jsonl", record)

        email_body = (
            f"Payment UTR Confirmation Logged ({reference_id})\n"
            f"Status: pending_manual_verification\n"
            f"Received: {received_at}\n"
            f"Name / Business: {payload.name}\n"
            f"Amount: INR {format_amount(payload.amount)}\n"
            f"UTR / Reference: {payload.utr}\n"
            f"Purpose: {payload.purpose or '-'}\n"
            f"Notes: {payload.notes or '-'}\n"
        )
        email_sent = send_smtp_notification(
            settings,
            subject=f"[{reference_id}] Payment UTR Submitted by {payload.name}",
            body=email_body,
        )

        whatsapp_message = build_utr_whatsapp_message(
            reference_id=reference_id,
            name=payload.name,
            amount=payload.amount,
            utr=payload.utr,
            purpose=payload.purpose,
            notes=payload.notes,
        )
        whatsapp_url = build_whatsapp_url(settings.whatsapp_number, whatsapp_message)

        response_message = (
            f"Payment reference ({reference_id}) has been logged for manual bank verification. "
            "Share the prepared message on WhatsApp to notify us immediately."
        )

        return UtrConfirmationResponse(
            reference_id=reference_id,
            received_at=received_at,
            stored=True,
            email_sent=email_sent,
            whatsapp_message=whatsapp_message,
            whatsapp_url=whatsapp_url,
            message=response_message,
        )

    @app.post(
        "/api/chat",
        response_model=ChatResponse,
        tags=["AI Assistant"],
    )
    async def chat_with_assistant(
        payload: ChatRequest,
        request: Request,
        settings: Settings = Depends(resolve_settings),
    ) -> ChatResponse:
        client_ip = _resolve_client_ip(request)
        if not chat_limiter.allow(client_ip, settings.chat_rate_limit_per_min):
            raise HTTPException(
                status_code=429,
                detail="Too many chat requests. Please wait a moment and try again.",
            )

        history_dicts = [turn.model_dump() for turn in payload.history]
        reply, mode, model_name = await generate_chat_reply(
            settings,
            message=payload.message,
            history=history_dicts,
        )

        return ChatResponse(
            reply=reply,
            mode=mode,
            model=model_name,
        )

    return app


app = create_app()
