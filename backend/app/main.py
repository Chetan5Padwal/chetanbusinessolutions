"""FastAPI application for enquiries, customer auto-replies, Google Sheets sync, WhatsApp webhooks, UTR logging, and AI FAQ chat."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from .config import Settings, get_settings
from .knowledge import extract_lead_from_message, get_one_week_note
from .email_service import (
    build_customer_enquiry_ack_email,
    build_enquiry_email,
    build_utr_email,
    extract_reply_to_email,
    send_smtp_email,
)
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
    utc_now_iso,
)
from .sheets_service import append_enquiry_to_google_sheet
from .whatsapp_service import (
    build_customer_whatsapp_greeting_url,
    extract_incoming_messages,
    normalize_contact_to_whatsapp_id,
    send_whatsapp_auto_reply,
    send_whatsapp_enquiry_template,
    verify_meta_signature,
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
        version="1.2.0",
        description=(
            "FastAPI backend for business enquiries, automatic email/WhatsApp acknowledgements, "
            "Google Sheets CRM sync, manual UTR payment confirmations, and Gemini FAQ assistant."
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
            embeddings_configured=settings.embeddings_configured,
            google_sheets_configured=settings.google_sheets_configured,
            whatsapp_auto_reply_configured=settings.whatsapp_cloud_api_configured,
            customer_email_ack_enabled=bool(
                settings.smtp_configured and settings.send_customer_email_ack
            ),
            customer_whatsapp_ack_configured=settings.customer_whatsapp_ack_configured,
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
            "mobile": payload.mobile,
            "email": payload.email,
            "contact": payload.contact,
            "message": payload.message,
        }
        append_jsonl_record(settings.data_dir, "enquiries.jsonl", record)

        # 1. Prepare 1-click WhatsApp greeting URL & attempt automatic Meta Cloud API greeting
        customer_notified = False
        customer_notify_channel = "none"
        customer_mobile = payload.mobile or ("" if extract_reply_to_email(payload.contact) else payload.contact)
        customer_wa_id = normalize_contact_to_whatsapp_id(customer_mobile)
        customer_whatsapp_url = build_customer_whatsapp_greeting_url(
            customer_mobile,
            customer_name=payload.name,
            reference_id=reference_id,
            company_name=settings.smtp_from_name or "Chetan Business Solutions",
        )

        whatsapp_greeting_status = "Pending (1-Click)" if customer_wa_id else "Not Applicable"
        if customer_wa_id and settings.customer_whatsapp_ack_configured:
            wa_result = send_whatsapp_enquiry_template(
                settings,
                to_wa_id=customer_wa_id,
                customer_name=payload.name,
                reference_id=reference_id,
            )
            if wa_result.sent:
                customer_notified = True
                customer_notify_channel = "whatsapp"
                whatsapp_greeting_status = "Sent (Auto)"

        # 2. Notify business owner via rich HTML + plain-text email (with 1-click WhatsApp Greeting button!)
        subject, text_body, html_body, reply_to = build_enquiry_email(
            reference_id=reference_id,
            received_at=received_at,
            name=payload.name,
            business_name=payload.business_name,
            mobile=payload.mobile,
            email=payload.email,
            contact=payload.contact,
            message=payload.message,
            customer_whatsapp_url=customer_whatsapp_url,
            whatsapp_greeting_status=whatsapp_greeting_status,
        )
        delivery = send_smtp_email(
            settings,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            reply_to=reply_to,
        )

        # 3. Auto-acknowledge customer via Email whenever an email address is provided (free via Gmail SMTP)
        customer_email = extract_reply_to_email(payload.email or payload.contact)
        if customer_email and settings.smtp_configured and settings.send_customer_email_ack:
            support_phone = (
                f"+{settings.whatsapp_number[:2]} {settings.whatsapp_number[2:7]} {settings.whatsapp_number[7:]}"
                if len(settings.whatsapp_number) == 12
                else "+91 74209 53494"
            )
            ack_subject, ack_text, ack_html = build_customer_enquiry_ack_email(
                reference_id=reference_id,
                name=payload.name,
                business_name=payload.business_name,
                message=payload.message,
                company_name=settings.smtp_from_name or "Chetan Business Solutions",
                support_phone=support_phone,
                support_email=settings.notify_email or "chetanpadwal9725@gmail.com",
            )
            ack_delivery = send_smtp_email(
                settings,
                subject=ack_subject,
                text_body=ack_text,
                html_body=ack_html,
                reply_to=settings.notify_email,
                to_email=customer_email,
            )
            if ack_delivery.sent:
                customer_notified = True
                customer_notify_channel = "email"

        # 4. Auto-append enquiry to Google Sheet (with WhatsApp Greeting status & clickable 1-click link!)
        sheet_result = append_enquiry_to_google_sheet(
            settings,
            reference_id=reference_id,
            received_at=received_at,
            source="Website",
            name=payload.name,
            business_name=payload.business_name,
            mobile=payload.mobile,
            email=payload.email,
            contact=payload.contact,
            message=payload.message,
            email_status=delivery.status,
            whatsapp_greeting=whatsapp_greeting_status,
            whatsapp_reply_url=customer_whatsapp_url or "",
        )

        if delivery.status == "sent":
            if customer_notify_channel == "email":
                response_message = (
                    f"Thank you! Your enquiry ({reference_id}) was submitted and a confirmation email "
                    "has been sent to you. We will get back to you shortly."
                )
            elif customer_notify_channel == "whatsapp":
                response_message = (
                    f"Thank you! Your enquiry ({reference_id}) was submitted and a WhatsApp confirmation "
                    "has been sent to your mobile. We will get back to you shortly."
                )
            else:
                response_message = (
                    f"Thank you! Your enquiry ({reference_id}) was submitted successfully. "
                    "We will get back to you shortly."
                )
        elif delivery.status == "failed":
            response_message = (
                f"Your enquiry ({reference_id}) was saved by the backend, but email delivery "
                "could not be completed right now. You can also send it directly on WhatsApp below."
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
            email_sent=delivery.sent,
            email_status=delivery.status,
            sheet_synced=sheet_result.synced,
            customer_notified=customer_notified,
            customer_notify_channel=customer_notify_channel,
            whatsapp_greeting_status=whatsapp_greeting_status,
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

        subject, text_body, html_body = build_utr_email(
            reference_id=reference_id,
            received_at=received_at,
            name=payload.name,
            amount_formatted=format_amount(payload.amount),
            utr=payload.utr,
            purpose=payload.purpose,
            notes=payload.notes,
        )
        delivery = send_smtp_email(
            settings,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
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
            email_sent=delivery.sent,
            email_status=delivery.status,
            whatsapp_message=whatsapp_message,
            whatsapp_url=whatsapp_url,
            message=response_message,
        )

    @app.get("/api/whatsapp/webhook", response_class=PlainTextResponse, tags=["WhatsApp"])
    def verify_whatsapp_webhook(
        hub_mode: str = Query(default="", alias="hub.mode"),
        hub_verify_token: str = Query(default="", alias="hub.verify_token"),
        hub_challenge: str = Query(default="", alias="hub.challenge"),
        settings: Settings = Depends(resolve_settings),
    ) -> PlainTextResponse:
        """Handles Meta WhatsApp Cloud API webhook verification handshake."""
        if (
            settings.whatsapp_verify_token
            and hub_mode == "subscribe"
            and hub_verify_token == settings.whatsapp_verify_token
        ):
            return PlainTextResponse(content=hub_challenge, status_code=200)
        raise HTTPException(
            status_code=403, detail="Invalid WhatsApp webhook verify token."
        )

    @app.post("/api/whatsapp/webhook", tags=["WhatsApp"])
    async def receive_whatsapp_webhook(
        request: Request,
        settings: Settings = Depends(resolve_settings),
    ) -> dict[str, object]:
        """Receives incoming WhatsApp messages, logs them, and sends an automated acknowledgement."""
        raw_body = await request.body()
        signature = request.headers.get("X-Hub-Signature-256")
        if not verify_meta_signature(raw_body, signature, settings.whatsapp_app_secret):
            raise HTTPException(status_code=401, detail="Invalid webhook signature.")

        try:
            payload = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON payload.") from exc

        incoming_messages = extract_incoming_messages(
            payload if isinstance(payload, dict) else {}
        )
        replied_count = 0

        for incoming in incoming_messages:
            reference_id = generate_reference("WA")
            received_at = utc_now_iso()

            reply_result = send_whatsapp_auto_reply(
                settings,
                to_wa_id=incoming.sender_wa_id,
                reply_to_message_id=incoming.message_id,
            )
            if reply_result.sent:
                replied_count += 1

            record = {
                "reference_id": reference_id,
                "received_at": received_at,
                "message_id": incoming.message_id,
                "sender_wa_id": incoming.sender_wa_id,
                "sender_name": incoming.sender_name,
                "message_type": incoming.message_type,
                "text": incoming.text,
                "auto_reply_status": reply_result.status,
            }
            append_jsonl_record(settings.data_dir, "whatsapp_enquiries.jsonl", record)

            email_status = "not_configured"
            if settings.smtp_configured and reply_result.status != "cooldown":
                subject, text_body, html_body, _ = build_enquiry_email(
                    reference_id=reference_id,
                    received_at=received_at,
                    name=incoming.sender_name,
                    business_name="WhatsApp Enquiry",
                    contact=f"+{incoming.sender_wa_id}",
                    message=incoming.text,
                )
                email_delivery = send_smtp_email(
                    settings,
                    subject=subject,
                    text_body=text_body,
                    html_body=html_body,
                )
                email_status = email_delivery.status

            wa_greeting_label = "Sent (Auto)" if reply_result.sent else "Pending (1-Click)"
            wa_quick_url = build_customer_whatsapp_greeting_url(
                incoming.sender_wa_id,
                customer_name=incoming.sender_name,
                reference_id=reference_id,
                company_name=settings.smtp_from_name or "Chetan Business Solutions",
            )
            append_enquiry_to_google_sheet(
                settings,
                reference_id=reference_id,
                received_at=received_at,
                source="WhatsApp",
                name=incoming.sender_name,
                business_name="-",
                mobile=f"+{incoming.sender_wa_id}",
                email="",
                contact=f"+{incoming.sender_wa_id}",
                message=incoming.text,
                email_status=email_status,
                whatsapp_greeting=wa_greeting_label,
                whatsapp_reply_url=wa_quick_url or "",
            )

        return {
            "ok": True,
            "processed": len(incoming_messages),
            "replied": replied_count,
        }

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
        reply, mode, model_name, intel = await generate_chat_reply(
            settings,
            message=payload.message,
            history=history_dicts,
            language=payload.language,
        )

        # Automatic smart lead capture whenever a visitor shares a mobile number or email in chat
        lead_captured = False
        lead_reference_id: str | None = None
        extracted = extract_lead_from_message(payload.message)
        if extracted.has_contact:
            lead_reference_id = generate_reference("CHAT")
            received_at = utc_now_iso()
            visitor_name = extracted.name or "Website Chat Visitor"

            recent_user_context = [
                turn.content for turn in payload.history[-4:] if turn.role == "user"
            ]
            context_parts = [*recent_user_context, payload.message]
            combined_requirement = " | ".join(part.strip() for part in context_parts if part.strip())[:1800]
            if intel.suggested_solution and intel.suggested_solution.lower() not in combined_requirement.lower():
                combined_requirement = f"[{intel.suggested_solution}] {combined_requirement}"

            customer_whatsapp_url = (
                build_customer_whatsapp_greeting_url(
                    extracted.mobile,
                    customer_name=visitor_name,
                    reference_id=lead_reference_id,
                    company_name=settings.smtp_from_name or "Chetan Business Solutions",
                )
                if extracted.mobile
                else None
            )
            wa_greeting_status = "Pending (1-Click)" if extracted.mobile else "Not Applicable"

            append_jsonl_record(
                settings.data_dir,
                "enquiries.jsonl",
                {
                    "reference_id": lead_reference_id,
                    "received_at": received_at,
                    "source": "AI Chat",
                    "name": visitor_name,
                    "business_name": intel.suggested_solution or "AI Chat Enquiry",
                    "mobile": extracted.mobile,
                    "email": extracted.email,
                    "contact": " / ".join(p for p in (extracted.mobile, extracted.email) if p),
                    "message": combined_requirement,
                },
            )

            email_status = "not_configured"
            if settings.smtp_configured:
                subject, text_body, html_body, reply_to = build_enquiry_email(
                    reference_id=lead_reference_id,
                    received_at=received_at,
                    name=visitor_name,
                    business_name=intel.suggested_solution or "AI Chat Enquiry",
                    mobile=extracted.mobile,
                    email=extracted.email,
                    contact=" / ".join(p for p in (extracted.mobile, extracted.email) if p),
                    message=combined_requirement,
                    customer_whatsapp_url=customer_whatsapp_url,
                    whatsapp_greeting_status=wa_greeting_status,
                )
                delivery = send_smtp_email(
                    settings,
                    subject=subject,
                    text_body=text_body,
                    html_body=html_body,
                    reply_to=reply_to,
                )
                email_status = delivery.status

                if extracted.email and settings.send_customer_email_ack:
                    support_phone = (
                        f"+{settings.whatsapp_number[:2]} {settings.whatsapp_number[2:7]} {settings.whatsapp_number[7:]}"
                        if len(settings.whatsapp_number) == 12
                        else "+91 74209 53494"
                    )
                    ack_subject, ack_text, ack_html = build_customer_enquiry_ack_email(
                        reference_id=lead_reference_id,
                        name=visitor_name,
                        business_name=intel.suggested_solution or "",
                        message=combined_requirement,
                        company_name=settings.smtp_from_name or "Chetan Business Solutions",
                        support_phone=support_phone,
                        support_email=settings.notify_email or "chetanpadwal9725@gmail.com",
                    )
                    send_smtp_email(
                        settings,
                        subject=ack_subject,
                        text_body=ack_text,
                        html_body=ack_html,
                        reply_to=settings.notify_email,
                        to_email=extracted.email,
                    )

            append_enquiry_to_google_sheet(
                settings,
                reference_id=lead_reference_id,
                received_at=received_at,
                source="AI Chat",
                name=visitor_name,
                business_name=intel.suggested_solution or "-",
                mobile=extracted.mobile,
                email=extracted.email,
                contact=" / ".join(p for p in (extracted.mobile, extracted.email) if p),
                message=combined_requirement,
                email_status=email_status,
                whatsapp_greeting=wa_greeting_status,
                whatsapp_reply_url=customer_whatsapp_url or "",
                notes="Captured automatically via AI Chat Assistant",
            )

            contact_display = " / ".join(p for p in (extracted.mobile, extracted.email) if p)
            topic_note = f" regarding **{intel.suggested_solution}**" if intel.suggested_solution else ""
            if payload.language == "mr":
                lead_ack = (
                    f"धन्यवाद{f', {extracted.name}' if extracted.name else ''}! "
                    f"तुमची संपर्क माहिती (**{contact_display}**) **Chetan Business Solutions** टीमकडे पाठवली आहे "
                    f"(Ref: `{lead_reference_id}`). आम्ही लवकरच तुमच्याशी संपर्क करू!"
                )
            elif payload.language == "hi":
                lead_ack = (
                    f"धन्यवाद{f', {extracted.name}' if extracted.name else ''}! "
                    f"आपकी contact details (**{contact_display}**) **Chetan Business Solutions** टीम को भेज दी गई हैं "
                    f"(Ref: `{lead_reference_id}`)। हम जल्दी ही आपसे संपर्क करेंगे!"
                )
            else:
                lead_ack = (
                    f"Thank you{f', {extracted.name}' if extracted.name else ''}! "
                    f"I have shared your contact details (**{contact_display}**){topic_note} with our team at "
                    f"**Chetan Business Solutions** (Ref: `{lead_reference_id}`). We will get back to you shortly!"
                )
            # If the user ALSO asked a specific product/pricing question in the same message, keep that answer too
            if intel.intent not in {"contact", "fallback", "contextual_fallback", "greeting", "thanks"}:
                reply = f"{lead_ack}\n\n{reply}"
            else:
                reply = lead_ack
            lead_captured = True

        # Build contextual WhatsApp CTA URL when relevant
        whatsapp_url: str | None = None
        if (intel.show_whatsapp or lead_captured) and is_whatsapp_configured(settings.whatsapp_number):
            wa_prompt = (
                f"Hello! I was chatting with your website assistant about {intel.suggested_solution} and would like to know more."
                if intel.suggested_solution
                else "Hello! I was chatting with your website assistant on chetanbusinessolutions.in and would like to discuss a project."
            )
            if lead_reference_id:
                wa_prompt = f"{wa_prompt} (Ref: {lead_reference_id})"
            whatsapp_url = build_whatsapp_url(settings.whatsapp_number, wa_prompt)

        if "within 1 week" not in reply.lower():
            reply = f"{reply.rstrip()}\n\n{get_one_week_note(payload.language)}"

        return ChatResponse(
            reply=reply,
            mode=mode,
            model=model_name,
            suggestions=intel.suggestions,
            suggested_solution=intel.suggested_solution,
            whatsapp_url=whatsapp_url,
            lead_captured=lead_captured,
            lead_reference_id=lead_reference_id,
        )

    return app


app = create_app()
