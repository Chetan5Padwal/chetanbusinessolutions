"""Grounded business FAQ knowledge base and fallback responder.

Edit these facts whenever your business details change. Both the Gemini system
prompt and the instant FAQ fallback use this single source of truth so the
assistant never invents pricing, timelines, or unverified claims.
"""

from __future__ import annotations

from dataclasses import dataclass

BUSINESS_FACTS = {
    "domain": "chetanbusinessolutions.in",
    "email": "chetanpadwal9725@gmail.com",
    "phone_display": "+91 78409 73494",
    "whatsapp_display": "+91 78409 73494",
    "upi_id": "paytm.s4miozz@pty",
    "upi_payee": "Chetan Sahadev Padwal",
    "solutions": [
        "Medical Store Digital Ordering Website",
        "Coaching Class Management Portal",
        "Restaurant QR Menu and Ordering System",
        "Small Business CRM and Lead Management",
        "Real Estate Enquiry and Site-Visit CRM",
        "Hotel and Resort Booking Enquiry Website",
        "Distributor and Retailer Ordering Portal",
        "Service Appointment and Job Tracking System",
        "Customer Document Self-Service Portal",
        "AI FAQ and Knowledge-Base Assistant",
    ],
}


def build_system_instruction() -> str:
    solutions_bullet_list = "\n".join(f"- {item}" for item in BUSINESS_FACTS["solutions"])
    return (
        "You are the helpful, concise website assistant for the digital solutions company at "
        f"{BUSINESS_FACTS['domain']}.\n\n"
        "Strict rules:\n"
        "1. Answer ONLY using the verified facts below. Never invent pricing, delivery timelines, "
        "past client names, certifications, or business history.\n"
        "2. Keep answers brief (2-5 sentences or a short bullet list), clear, and professional.\n"
        "3. If a visitor asks for a quote, custom project timeline, or demo, invite them to submit "
        "the Contact / Enquiry form on the website or message on WhatsApp.\n"
        "4. Never ask for or accept UPI PINs, OTPs, passwords, or card/CVV details.\n\n"
        "Verified facts:\n"
        "- What we build: Modern websites for local shops and domain-specific businesses, business "
        "software, digital solutions, and workflow automation for small and medium-sized businesses.\n"
        f"- Solutions offered:\n{solutions_bullet_list}\n"
        f"- Payments: Existing clients can pay via UPI ({BUSINESS_FACTS['upi_id']}, Payee: "
        f"{BUSINESS_FACTS['upi_payee']}) or the QR code in the Payments section, and share their "
        "UTR / transaction reference via the Share UTR on WhatsApp form for manual verification.\n"
        f"- Contact: Phone / WhatsApp {BUSINESS_FACTS['whatsapp_display']}, Email "
        f"{BUSINESS_FACTS['email']}, or the Enquiry form on {BUSINESS_FACTS['domain']}."
    )


@dataclass(frozen=True)
class FaqRule:
    keywords: tuple[str, ...]
    reply: str


FAQ_RULES: tuple[FaqRule, ...] = (
    FaqRule(
        keywords=("solution", "service", "offer", "build", "website", "shop", "crm", "portal", "restaurant", "medical", "hotel", "coaching", "chatbot"),
        reply=(
            "We develop custom websites for local shops and businesses, along with these 10 digital solutions:\n"
            + "\n".join(f"• {name}" for name in BUSINESS_FACTS["solutions"])
            + "\n\nUse the Enquiry form or WhatsApp button to discuss what fits your business."
        ),
    ),
    FaqRule(
        keywords=("pay", "payment", "upi", "qr", "utr", "paytm", "bank", "transfer", "receipt"),
        reply=(
            f"Existing clients can pay using UPI ID {BUSINESS_FACTS['upi_id']} "
            f"(Payee: {BUSINESS_FACTS['upi_payee']}) or scan the Paytm QR code in the Payments section. "
            "After paying, fill in the 'Share Payment Details (UTR)' form to send your UTR directly on "
            "WhatsApp for manual verification. (Please never share UPI PINs or card details.)"
        ),
    ),
    FaqRule(
        keywords=("price", "pricing", "cost", "charge", "quote", "budget", "fee", "rate", "timeline", "how long"),
        reply=(
            "Pricing and timelines depend on your specific shop or business requirements. "
            f"Please share your requirement via the Enquiry form on {BUSINESS_FACTS['domain']} or "
            f"message us on WhatsApp at {BUSINESS_FACTS['whatsapp_display']} for a tailored quote."
        ),
    ),
    FaqRule(
        keywords=("contact", "phone", "call", "whatsapp", "email", "mail", "reach", "enquiry", "enquire", "demo"),
        reply=(
            f"You can reach us directly via:\n"
            f"• Phone / WhatsApp: {BUSINESS_FACTS['whatsapp_display']}\n"
            f"• Email: {BUSINESS_FACTS['email']}\n"
            f"• Enquiry Form: scroll to the Contact section on {BUSINESS_FACTS['domain']}."
        ),
    ),
    FaqRule(
        keywords=("hello", "hi", "hey", "namaste", "good morning", "good evening"),
        reply=(
            "Hello! I can help you with our website development & digital solutions, payment/UTR "
            "confirmation steps, or how to start an enquiry. What would you like to know?"
        ),
    ),
)


def answer_from_faq_fallback(user_message: str) -> str:
    lowered = user_message.lower()
    for rule in FAQ_RULES:
        if any(keyword in lowered for keyword in rule.keywords):
            return rule.reply

    return (
        "Thanks for your question! We build custom websites for shops and small-to-medium businesses "
        "along with 10 tailored digital solutions (such as ordering websites, CRMs, portals, and AI FAQ assistants). "
        f"For specific project details or a quote, please submit the Enquiry form or message us on WhatsApp at "
        f"{BUSINESS_FACTS['whatsapp_display']}."
    )
