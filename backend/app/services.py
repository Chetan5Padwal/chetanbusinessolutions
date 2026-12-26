"""Storage, optional SMTP notification, Gemini AI chat, and WhatsApp services."""

from __future__ import annotations

import json
import re
import smtplib
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings
from .knowledge import (
    ChatIntelligenceResult,
    KnowledgeChunk,
    analyze_and_answer_locally,
    build_system_instruction,
    localize_suggestions,
)
from .rag_embeddings import retrieve_semantic_chunks

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
VERTEX_EXPRESS_API_BASE = (
    "https://aiplatform.googleapis.com/v1/publishers/google/models"
)


class SlidingWindowRateLimiter:
    """Lightweight per-IP sliding-window rate limiter for chat abuse protection."""

    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_key: str, max_requests: int) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[client_key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            return False
        bucket.append(now)
        return True


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def generate_reference(prefix: str) -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = uuid.uuid4().hex[:6].upper()
    return f"{prefix}-{date_part}-{token}"


def append_jsonl_record(data_dir: Path, filename: str, record: dict[str, Any]) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / filename
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return target


def normalize_whatsapp_digits(raw: str) -> str:
    return re.sub(r"\D", "", raw or "")


def is_whatsapp_configured(raw: str) -> bool:
    digits = normalize_whatsapp_digits(raw)
    return 10 <= len(digits) <= 15


def build_whatsapp_url(raw_number: str, message: str) -> str | None:
    if not is_whatsapp_configured(raw_number):
        return None
    digits = normalize_whatsapp_digits(raw_number)
    return f"https://wa.me/{digits}?text={quote(message, safe='')}"


def format_amount(amount: float) -> str:
    return str(int(amount)) if amount.is_integer() else f"{amount:.2f}"


def build_utr_whatsapp_message(
    *,
    reference_id: str,
    name: str,
    amount: float,
    utr: str,
    purpose: str = "",
    notes: str = "",
) -> str:
    lines = [
        "Hello! I have completed a payment. Here are the details for verification:",
        f"• Ref ID: {reference_id}",
        f"• Name / Business: {name}",
        f"• Amount Paid: ₹{format_amount(amount)}",
        f"• UTR / Reference No: {utr}",
    ]
    if purpose:
        lines.append(f"• Purpose / Solution: {purpose}")
    if notes:
        lines.append(f"• Notes: {notes}")
    return "\n".join(lines)


def send_smtp_notification(
    settings: Settings,
    *,
    subject: str,
    body: str,
) -> bool:
    """Sends a plain-text notification email ONLY when SMTP is configured."""
    if not settings.smtp_configured:
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from_email or settings.smtp_user
    msg["To"] = settings.notify_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False


async def generate_chat_reply(
    settings: Settings,
    *,
    message: str,
    history: list[dict[str, str]],
    language: str = "en",
) -> tuple[str, str, str | None, ChatIntelligenceResult]:
    """Generates an intelligent, RAG-grounded assistant reply using Gemini/Gemma when
    configured, or falls back to the built-in context-aware RAG knowledge engine.

    Returns `(reply_text, mode, model_name, intelligence_metadata)`.
    """
    local_result = analyze_and_answer_locally(message, history, language=language)

    if local_result.intent in {"safety_warning", "hosting_security"}:
        return local_result.reply, "faq_fallback", None, local_result

    # Hybrid Vector RAG: merge semantic OpenAI embeddings retrieval with local keyword matches
    merged_chunks: list[KnowledgeChunk] = list(local_result.matched_chunks)
    if settings.embeddings_configured:
        # Enrich short follow-up queries with the previous user turn so RAG keeps business context
        rag_query = message
        if history and len(message.strip()) < 90:
            last_user_turn = next(
                (str(t.get("content", "")).strip() for t in reversed(history[-6:]) if t.get("role") == "user"),
                "",
            )
            if last_user_turn and last_user_turn.lower() != message.strip().lower():
                rag_query = f"{last_user_turn} {message}"

        semantic_hits = await retrieve_semantic_chunks(settings, rag_query, top_k=3)
        if semantic_hits:
            seen_ids = {chunk.id for chunk in merged_chunks}
            semantic_chunks = [chunk for chunk, _ in semantic_hits]
            # Put high-confidence semantic hits first when keyword matcher fell back
            if local_result.intent in {"fallback", "contextual_fallback"}:
                top_sem = semantic_chunks[0]
                merged_chunks = [*semantic_chunks, *[c for c in merged_chunks if c.id not in {x.id for x in semantic_chunks}]]
                resolved_solution = (
                    next((c.solution_name for c in semantic_chunks if c.solution_name), None)
                    or local_result.suggested_solution
                )
                sugg_cat = "solution" if resolved_solution else "default"
                local_result = ChatIntelligenceResult(
                    reply=top_sem.reply or local_result.reply,
                    suggestions=localize_suggestions(
                        list(top_sem.suggestions) if top_sem.suggestions else local_result.suggestions,
                        language,
                        category=sugg_cat,
                        chunk_id=top_sem.id,
                    ),
                    suggested_solution=resolved_solution,
                    show_whatsapp=top_sem.show_whatsapp or local_result.show_whatsapp,
                    matched_chunks=merged_chunks[:4],
                    intent=f"semantic:{top_sem.id}",
                )
            else:
                for sem_chunk in semantic_chunks:
                    if sem_chunk.id not in seen_ids:
                        merged_chunks.append(sem_chunk)
                        seen_ids.add(sem_chunk.id)
                local_result = ChatIntelligenceResult(
                    reply=local_result.reply,
                    suggestions=local_result.suggestions,
                    suggested_solution=local_result.suggested_solution
                    or next((c.solution_name for c in semantic_chunks if c.solution_name), None),
                    show_whatsapp=local_result.show_whatsapp
                    or any(c.show_whatsapp for c in semantic_chunks[:1]),
                    matched_chunks=merged_chunks[:4],
                    intent=local_result.intent,
                )

    # Deterministic guardrails: never risk LLM disclosing internal hosting architecture or pricing
    if local_result.intent == "pricing" or local_result.intent.endswith(":pricing"):
        return local_result.reply, "faq_fallback", None, local_result

    if not settings.gemini_configured:
        return local_result.reply, "faq_fallback", None, local_result

    has_prior_assistant = any(turn.get("role") == "assistant" for turn in history)
    system_prompt = build_system_instruction(
        retrieved_chunks=local_result.matched_chunks,
        active_solution=local_result.suggested_solution,
        language=language,
        is_followup=has_prior_assistant,
    )
    max_tokens_budget = 850 if language in {"mr", "hi"} else 620

    # Path A: OpenAI-compatible gateway (e.g. aicredits.in / OpenRouter / LiteLLM)
    if settings.llm_base_url:
        oai_messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt}
        ]
        for turn in history[-10:]:
            role = "assistant" if turn.get("role") == "assistant" else "user"
            content = str(turn.get("content", "")).strip()
            if content:
                oai_messages.append({"role": role, "content": content})
        oai_messages.append({"role": "user", "content": message})

        oai_url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
        oai_payload = {
            "model": settings.gemini_model,
            "messages": oai_messages,
            "temperature": 0.4,
            "max_tokens": max_tokens_budget,
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    oai_url,
                    headers={
                        "Authorization": f"Bearer {settings.gemini_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=oai_payload,
                )
                response.raise_for_status()
                data = response.json()

            choices = data.get("choices") or []
            content_raw = (
                choices[0].get("message", {}).get("content", "") if choices else ""
            )
            text = str(content_raw or "").strip()
            if text:
                return text, "gemini", settings.gemini_model, local_result
        except Exception:
            pass

        return local_result.reply, "faq_fallback", None, local_result

    # Path B: Native Google AI Studio (`AIza...`) or Vertex AI Express (`AQ....`)
    contents: list[dict[str, Any]] = []
    for turn in history[-6:]:
        gemini_role = "model" if turn.get("role") == "assistant" else "user"
        contents.append(
            {
                "role": gemini_role,
                "parts": [{"text": turn.get("content", "")}],
            }
        )
    contents.append({"role": "user", "parts": [{"text": message}]})

    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 480,
        },
    }

    api_base = (
        VERTEX_EXPRESS_API_BASE
        if settings.gemini_api_key.startswith("AQ.")
        else GEMINI_API_BASE
    )
    url = f"{api_base}/{settings.gemini_model}:generateContent"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                params={"key": settings.gemini_api_key},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(part.get("text", "") for part in parts).strip()
        if text:
            return text, "gemini", settings.gemini_model, local_result
    except Exception:
        pass

    return local_result.reply, "faq_fallback", None, local_result
