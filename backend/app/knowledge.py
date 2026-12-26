"""Intelligent grounded RAG knowledge base, context-aware matcher, and chat lead extractor.

Powers both:
1. Instant zero-cost intelligent assistant (`faq_fallback` mode) with typo tolerance,
   Hinglish/Marathi-English understanding, multi-turn conversation memory, multi-intent
   answers, and dynamic contextual follow-up chips.
2. True RAG context retrieval injected into Google Gemini when `GEMINI_API_KEY` is set.

Edit `BUSINESS_FACTS` and `KNOWLEDGE_CHUNKS` whenever business details change so the
assistant stays 100% grounded and never invents unverified claims.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

BUSINESS_FACTS: dict[str, Any] = {
    "company_name": "Chetan Business Solutions",
    "short_mark": "CBS",
    "domain": "chetanbusinessolutions.in",
    "location": "Talegaon Dabhade, Maharashtra (serving Pune, PCMC, Mumbai & across India)",
    "email": "chetanpadwal9725@gmail.com",
    "phone_display": "+91 74209 53494",
    "whatsapp_display": "+91 74209 53494",
    "whatsapp_digits": "917420953494",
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
        "Merchant Onboarding — Configuring QR Code and Soundbox",
        "Payment Gateway Integration",
    ],
}

# Patterns for automatic lead extraction and sensitive-data safety guardrails
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_INDIAN_MOBILE_RE = re.compile(r"(?:\+?91[\s\-]?)?([6-9]\d{4}[\s\-]?\d{5})\b")
_SENSITIVE_RE = re.compile(
    r"\b(?:upi\s*pin|atm\s*pin|cvv|cvc|otp|card\s*number|password|mpin)\b",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[a-z0-9\u0900-\u097f]+")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

SUPPORTED_LANGUAGES = ("en", "mr", "hi")

LOCALIZED_SUGGESTIONS: dict[str, dict[str, list[str]]] = {
    "mr": {
        "default": [
            "तुम्ही कोणत्या सेवा देता?",
            "मेडिकल / दुकानासाठी वेबसाईट?",
            "सेवा किती दिवसांत सुरू होईल?",
            "डोमेन आणि होस्टिंग तुम्ही देता का?",
        ],
        "solution": [
            "डेमो दाखवाल का?",
            "ऑनलाईन पेमेंट जोडता येईल का?",
            "कॉल किंवा मीटिंग ठरवायची आहे",
        ],
        "solution_medical": [
            "प्रिस्क्रिप्शन अपलोड कसे काम करते?",
            "ऑनलाईन पेमेंट जोडता येईल का?",
            "डेमो दाखवाल का?",
        ],
        "solution_coaching": [
            "स्टुडंट ॲडमिशन फॉर्म मिळेल का?",
            "गुगल शीटमध्ये चौकशी सेव्ह होईल का?",
            "डेमो दाखवाल का?",
        ],
        "solution_restaurant": [
            "मेनू आणि दर स्वतः बदलता येतील का?",
            "व्हॉट्सॲपवर थेट ऑर्डर येईल का?",
            "डेमो दाखवाल का?",
        ],
        "solution_crm_sheets": [
            "व्हॉट्सॲप ग्रीटिंग कसे काम करते?",
            "ईमेल अलर्ट पण मिळतो का?",
            "कॉल किंवा मीटिंग ठरवायची आहे",
        ],
        "solution_merchant_onboarding": [
            "बँक सेटलमेंट कसे होते?",
            "पेमेंट गेटवे पण जोडता का?",
            "कॉल किंवा मीटिंग ठरवायची आहे",
        ],
        "solution_gateway_integration": [
            "कोणते पेमेंट गेटवे जोडता येतात?",
            "यूपीआय आणि कार्ड दोन्ही चालतील का?",
            "कॉल किंवा मीटिंग ठरवायची आहे",
        ],
        "solution_ai_chatbot": [
            "आमच्या व्यवसायाची माहिती चॅटबॉटला कशी द्यायची?",
            "ग्राहकाचा मोबाईल नंबर आपोआप सेव्ह होतो का?",
            "डेमो दाखवाल का?",
        ],
        "pricing": [
            "कॉल किंवा मीटिंग ठरवायची आहे",
            "डेमो दाखवाल का?",
            "तुम्ही कोणत्या सेवा देता?",
        ],
    },
    "hi": {
        "default": [
            "आप कौन-कौन सी सेवाएँ देते हैं?",
            "मेडिकल / दुकान की वेबसाइट चाहिए",
            "कितने दिन में शुरू होगा?",
            "क्या डोमेन और होस्टिंग आप संभालते हैं?",
        ],
        "solution": [
            "क्या लाइव डेमो देख सकते हैं?",
            "ऑनलाइन पेमेंट जोड़ सकते हैं क्या?",
            "कॉल या मीटिंग कैसे रखें?",
        ],
        "solution_medical": [
            "प्रिस्क्रिप्शन अपलोड कैसे काम करता है?",
            "ऑनलाइन पेमेंट जोड़ सकते हैं क्या?",
            "क्या लाइव डेमो देख सकते हैं?",
        ],
        "solution_merchant_onboarding": [
            "बैंक सेटलमेंट कैसे होता है?",
            "पेमेंट गेटवे भी जोड़ते हैं क्या?",
            "कॉल या मीटिंग कैसे रखें?",
        ],
        "solution_ai_chatbot": [
            "चैटबॉट को हमारे बिज़नेस की जानकारी कैसे देंगे?",
            "कस्टमर का मोबाइल नंबर अपने आप सेव होता है क्या?",
            "क्या लाइव डेमो देख सकते हैं?",
        ],
        "pricing": [
            "कॉल या मीटिंग कैसे रखें?",
            "क्या लाइव डेमो देख सकते हैं?",
            "आप कौन-कौन सी सेवाएँ देते हैं?",
        ],
    },
}


def get_pricing_reply(language: str = "en") -> str:
    if language == "mr":
        return (
            "तुमच्या गरजेची संपूर्ण माहिती घेतल्याशिवाय किंवा डील फायनल करण्यापूर्वी आम्ही सेटअपची किंमत किंवा खर्चाबद्दल माहिती देऊ शकत नाही. "
            f"कृपया आमच्याशी **{BUSINESS_FACTS['whatsapp_display']}** वर थेट कॉल करा किंवा एक छोटी मीटिंग ठरवा — "
            "किंवा तुमचा मोबाईल नंबर येथे शेअर करा, आम्ही तुम्हाला कॉल करू.\n\n"
            "**सेवा १ आठवड्यात (within 1 week) डिप्लॉय केली जाईल.**"
        )
    if language == "hi":
        return (
            "आपकी पूरी जानकारी समझे बिना या डील फाइनल करने से पहले हम सेटअप की कीमत या खर्च के बारे में जानकारी नहीं दे सकते। "
            f"कृपया हमें **{BUSINESS_FACTS['whatsapp_display']}** पर सीधे कॉल करें या एक छोटी मीटिंग रखें — "
            "या अपना mobile number यहाँ शेयर करें, हम आपको कॉल कर लेंगे।\n\n"
            "**Service 1 हफ्ते में (within 1 week) deploy हो जाएगी।**"
        )
    return (
        "We cannot share pricing or setup cost details before understanding your complete requirements or finalizing the deal. "
        f"Please call us directly on **{BUSINESS_FACTS['whatsapp_display']}** or schedule a quick meeting with us — "
        "or share your mobile number right here and we'll give you a call.\n\n"
        "**Service will be deployed within 1 week.**"
    )


def get_hosting_reply(language: str = "en") -> str:
    if language == "mr":
        return (
            "होय, संपूर्ण तांत्रिक सेटअप आम्हीच सांभाळतो — तुम्हाला बॅकएंडची अजिबात काळजी करण्याची गरज नाही.\n\n"
            "**सेवा १ आठवड्यात (within 1 week) डिप्लॉय केली जाईल.**"
        )
    if language == "hi":
        return (
            "हाँ, पूरा technical setup हम खुद handle करते हैं — आपको backend की कोई tension लेने की ज़रूरत नहीं है।\n\n"
            "**Service 1 हफ्ते में (within 1 week) deploy हो जाएगी।**"
        )
    return (
        "Yes, we handle the complete technical setup so you don't have to worry about the backend.\n\n"
        "**Service will be deployed within 1 week.**"
    )


def get_one_week_note(language: str = "en") -> str:
    if language == "mr":
        return "**सेवा १ आठवड्यात (within 1 week) डिप्लॉय केली जाईल.**"
    if language == "hi":
        return "**Service 1 हफ्ते में (within 1 week) deploy हो जाएगी।**"
    return "**Service will be deployed within 1 week.**"


def localize_suggestions(
    suggestions: list[str],
    language: str = "en",
    *,
    category: str = "default",
    chunk_id: str | None = None,
) -> list[str]:
    if language not in LOCALIZED_SUGGESTIONS:
        return suggestions
    lang_map = LOCALIZED_SUGGESTIONS[language]
    if chunk_id and chunk_id in lang_map:
        return list(lang_map[chunk_id])
    return list(lang_map.get(category) or lang_map["default"])

_STOPWORDS = frozenset(
    {
        "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of", "in",
        "on", "for", "with", "at", "by", "from", "and", "or", "it", "this", "that",
        "i", "me", "my", "we", "our", "you", "your", "do", "does", "did", "can",
        "could", "would", "should", "will", "what", "which", "who", "how", "when",
        "where", "why", "please", "pls", "tell", "about", "need", "want", "looking",
        "have", "has", "get", "make", "give", "some", "more", "info", "details",
        "hai", "he", "ka", "ki", "ke", "ko", "mein", "me", "se", "aur", "kya", "ahe",
    }
)


@dataclass(frozen=True)
class KnowledgeChunk:
    id: str
    title: str
    category: str
    keywords: tuple[str, ...]
    phrases: tuple[str, ...] = ()
    reply: str = ""
    rag_summary: str = ""
    solution_name: str | None = None
    suggestions: tuple[str, ...] = ()
    show_whatsapp: bool = False


@dataclass(frozen=True)
class ExtractedLead:
    mobile: str = ""
    email: str = ""
    name: str = ""

    @property
    def has_contact(self) -> bool:
        return bool(self.mobile or self.email)


@dataclass(frozen=True)
class ChatIntelligenceResult:
    reply: str
    suggestions: list[str] = field(default_factory=list)
    suggested_solution: str | None = None
    show_whatsapp: bool = False
    matched_chunks: list[KnowledgeChunk] = field(default_factory=list)
    intent: str = "general"


KNOWLEDGE_CHUNKS: tuple[KnowledgeChunk, ...] = (
    # --- Greeting & Introduction ---
    KnowledgeChunk(
        id="greeting",
        title="Welcome & Greeting",
        category="greeting",
        keywords=("hello", "hi", "hey", "namaste", "namaskar", "hii", "hiii", "morning", "afternoon", "evening"),
        phrases=("good morning", "good afternoon", "good evening", "how are you"),
        reply=(
            "Hello! Welcome to **Chetan Business Solutions** (Talegaon Dabhade, Pune). "
            "I can help you explore our websites, digital ordering portals, Google Sheets CRM automation, "
            "AI assistants, or book a quick call / demo.\n\n"
            "What type of business are you looking to build for?"
        ),
        rag_summary="Chetan Business Solutions (CBS) is based in Talegaon Dabhade, Maharashtra, building websites, custom portals, workflow automation, and AI assistants for shops and SMEs.",
        suggestions=(
            "What solutions do you offer?",
            "Medical / Shop website?",
            "How many days to launch?",
            "AI Chatbot for my site?",
        ),
    ),
    # --- Company & Location ---
    KnowledgeChunk(
        id="about_company",
        title="About Chetan Business Solutions & Location",
        category="company",
        keywords=("company", "about", "chetan", "cbs", "location", "address", "where", "talegaon", "pune", "pcmc", "mumbai", "maharashtra", "city", "office", "based"),
        phrases=("who are you", "where are you located", "which city", "about your company", "about you"),
        reply=(
            "**Chetan Business Solutions (CBS)** is based in **Talegaon Dabhade, Maharashtra**, "
            "serving local shops and growing SMEs across **Talegaon, PCMC, Pune, Mumbai, and pan-India**.\n\n"
            "We specialize in fast, mobile-friendly business websites, domain-specific ordering portals, "
            "auto-updating Google Sheets + WhatsApp lead workflows, and AI website assistants."
        ),
        rag_summary="Company: Chetan Business Solutions (CBS), located in Talegaon Dabhade, Maharashtra; serves Talegaon, PCMC, Pune, Mumbai, and across India.",
        suggestions=(
            "What solutions do you offer?",
            "How does the process work?",
            "How can I contact you?",
        ),
    ),
    # --- All Solutions Overview ---
    KnowledgeChunk(
        id="solutions_overview",
        title="All 12 Digital Solutions",
        category="solutions",
        keywords=("solution", "solutions", "service", "services", "offer", "offerings", "catalog", "list", "all", "products", "software", "digital"),
        phrases=("what do you do", "what do you build", "what solutions", "what services", "list of services"),
        reply=(
            "At **Chetan Business Solutions**, we build custom business websites and these **12 tailored digital solutions**:\n"
            + "\n".join(f"• {name}" for name in BUSINESS_FACTS["solutions"])
            + "\n\nTell me your business type (e.g., medical store, tuition class, mobile shop, merchant QR/Soundbox, or payment gateway) "
            "and I'll share the exact features & timeline!"
        ),
        rag_summary="Solutions offered: " + ", ".join(BUSINESS_FACTS["solutions"]) + ".",
        suggestions=(
            "Medical store website",
            "Coaching / Tuition portal",
            "How many days to launch?",
            "AI Chatbot with RAG",
        ),
    ),
    # --- 1. Medical Store ---
    KnowledgeChunk(
        id="solution_medical",
        title="Medical Store Digital Ordering Website",
        category="solution_detail",
        keywords=("medical", "pharmacy", "chemist", "medicine", "medicines", "pharma", "prescription", "drugstore", "dukan", "dawai"),
        phrases=("medical store", "medical shop", "pharmacy website", "prescription upload", "medicine ordering"),
        solution_name="Medical Store Digital Ordering Website",
        reply=(
            "Our **Medical Store Digital Ordering Website** helps local pharmacies accept online orders smoothly:\n"
            "• Searchable medicine & healthcare product catalog\n"
            "• Easy customer prescription photo upload\n"
            "• Instant WhatsApp & email order alerts to your store\n"
            "• Simple admin panel to manage products, stock & order status\n"
            "• Custom domain with HTTPS & mobile-first design\n\n"
            "Would you like a live demo or quick call? Share your mobile number right here or click **Enquire for This Solution** below!"
        ),
        rag_summary="Medical Store Digital Ordering Website includes medicine catalog, prescription upload, WhatsApp/email order alerts, admin dashboard, and mobile-first HTTPS deployment.",
        suggestions=(
            "How many days to launch?",
            "Can I see a demo?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 2. Coaching / Tuition Class ---
    KnowledgeChunk(
        id="solution_coaching",
        title="Coaching Class Management Portal",
        category="solution_detail",
        keywords=("coaching", "tuition", "tution", "classes", "academy", "institute", "school", "college", "student", "students", "batch", "batches", "teacher", "courses", "syllabus"),
        phrases=("coaching class", "tuition class", "coaching portal", "student portal", "demo class"),
        solution_name="Coaching Class Management Portal",
        reply=(
            "Our **Coaching Class Management Portal** is built for tuition classes, JEE/NEET/CET academies, and training institutes:\n"
            "• Course & batch schedule showcase with faculty & topper highlights\n"
            "• Student/parent admission & free demo-class booking form\n"
            "• Auto-updating Google Sheet CRM + instant WhatsApp follow-up link for every enquiry\n"
            "• Downloadable brochures, syllabus PDFs & fee structure notices\n\n"
            "Share your institute name or mobile number and we'll schedule a quick call & demo!"
        ),
        rag_summary="Coaching Class Management Portal includes batch schedules, topper showcase, demo booking, brochure/syllabus downloads, and Google Sheet + WhatsApp enquiry tracking.",
        suggestions=(
            "How many days to launch?",
            "Can I see a demo?",
            "Can we add an AI enquiry bot?",
        ),
        show_whatsapp=True,
    ),
    # --- 3. Restaurant QR Menu ---
    KnowledgeChunk(
        id="solution_restaurant",
        title="Restaurant QR Menu and Ordering System",
        category="solution_detail",
        keywords=("restaurant", "cafe", "food", "menu", "qr", "dining", "table", "kitchen", "bakery", "catering", "dhaba", "tiffin"),
        phrases=("qr menu", "restaurant website", "food ordering", "digital menu"),
        solution_name="Restaurant QR Menu and Ordering System",
        reply=(
            "Our **Restaurant QR Menu and Ordering System** modernizes dine-in and takeaway orders:\n"
            "• Scan-to-view mobile digital menu (update prices/items anytime — no reprinting!)\n"
            "• Veg/Non-Veg filters, combos & chef specials\n"
            "• Direct table or takeaway ordering via website or WhatsApp\n"
            "• Zero third-party aggregator commission on direct orders\n\n"
            "Want to try a sample layout? Drop your mobile number or tap WhatsApp below!"
        ),
        rag_summary="Restaurant QR Menu and Ordering System offers scannable mobile digital menus, instant price updates, and direct zero-commission WhatsApp/web orders.",
        suggestions=(
            "How many days to launch?",
            "Can I see a demo?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 4. Small Business CRM / Google Sheets Automation ---
    KnowledgeChunk(
        id="solution_crm_sheets",
        title="Small Business CRM & Google Sheets Automation",
        category="solution_detail",
        keywords=("crm", "lead", "leads", "sheet", "sheets", "spreadsheet", "excel", "gform", "gforms", "automation", "workflow", "followup", "tracker", "dashboard", "pipeline"),
        phrases=("google sheet", "google sheets", "google form", "lead management", "small business crm", "auto update"),
        solution_name="Small Business CRM and Lead Management",
        reply=(
            "Our **Small Business CRM & Google Sheets Automation** captures and organizes every customer enquiry automatically:\n"
            "• Website enquiries instantly log into your live Google Sheet with IST timestamps\n"
            "• Built-in **Summary KPI dashboard** & color-coded Lead Status dropdowns\n"
            "• Instant owner Gmail alerts + 1-click **Send WhatsApp Greeting** button\n"
            "• Optional customer confirmation emails & follow-up reminders\n\n"
            "This works great both standalone or bundled with your business website!"
        ),
        rag_summary="Small Business CRM and Lead Management automates website lead capture into Google Sheets with KPI dashboards, Gmail alerts, and 1-click WhatsApp follow-ups.",
        suggestions=(
            "Does WhatsApp auto-reply work?",
            "How does the process work?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 5. Real Estate CRM ---
    KnowledgeChunk(
        id="solution_real_estate",
        title="Real Estate Enquiry and Site-Visit CRM",
        category="solution_detail",
        keywords=("real", "estate", "property", "properties", "builder", "flat", "flats", "plot", "plots", "broker", "site", "visit", "bhk", "construction"),
        phrases=("real estate", "site visit", "property website", "builder website"),
        solution_name="Real Estate Enquiry and Site-Visit CRM",
        reply=(
            "Our **Real Estate Enquiry & Site-Visit CRM** is designed for builders, developers, and property consultants:\n"
            "• Project & 1/2/3 BHK / plot showcase with floor plans & brochure downloads\n"
            "• Instant site-visit scheduling with customer mobile capture\n"
            "• Automated lead sheet + instant WhatsApp & email alerts to your sales team\n\n"
            "Share your project details or phone number for a quick demo!"
        ),
        rag_summary="Real Estate Enquiry and Site-Visit CRM showcases properties/brochures, captures site-visit bookings, and logs leads to Google Sheets + WhatsApp.",
        suggestions=(
            "How many days to launch?",
            "Can we add an AI enquiry bot?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 6. Hotel & Resort ---
    KnowledgeChunk(
        id="solution_hotel",
        title="Hotel and Resort Booking Enquiry Website",
        category="solution_detail",
        keywords=("hotel", "resort", "villa", "homestay", "lodge", "rooms", "room", "stay", "booking", "guest", "lonavala", "farmhouse"),
        phrases=("hotel website", "resort booking", "room booking", "villa booking"),
        solution_name="Hotel and Resort Booking Enquiry Website",
        reply=(
            "Our **Hotel & Resort Booking Enquiry Website** drives direct commission-free bookings:\n"
            "• High-impact room & amenity galleries with tariff highlights\n"
            "• Check-in/check-out date & guest count enquiry form\n"
            "• Instant WhatsApp booking confirmation workflow & Google Sheet register\n\n"
            "Let us know your property name or phone number to see how it fits!"
        ),
        rag_summary="Hotel and Resort Booking Enquiry Website showcases rooms/amenities and captures direct booking enquiries via web form and WhatsApp without OTA commissions.",
        suggestions=(
            "How many days to launch?",
            "How does the process work?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 7. Distributor / B2B / Mobile / Stationery / E-Commerce ---
    KnowledgeChunk(
        id="solution_distributor_ecom",
        title="E-Commerce, Shop & Distributor Ordering Portals",
        category="solution_detail",
        keywords=("ecommerce", "ecom", "catalog", "catalogue", "cart", "ordering", "distributor", "retailer", "wholesale", "b2b", "mobile", "electronics", "stationery", "grocery", "kirana", "hardware", "garment", "clothing"),
        phrases=("online store", "ecommerce website", "mobile shop", "stationery shop", "distributor portal", "b2b portal", "retailer ordering", "shopping website", "local shop", "shop website", "store website"),
        solution_name="Distributor and Retailer Ordering Portal",
        reply=(
            "We build **custom Shop E-Commerce & Distributor–Retailer Ordering Portals** (ideal for medical stores, mobile shops, stationers, wholesalers & local brands):\n"
            "• Clean product catalog with categories, search & price management\n"
            "• Customer/retailer cart checkout + WhatsApp & email order alerts\n"
            "• Dedicated Admin Dashboard to add/edit products & track orders\n"
            "• Mobile-friendly design on your own domain\n\n"
            "Tell me what products you sell and whether you need B2C or B2B wholesale ordering!"
        ),
        rag_summary="Distributor and Retailer Ordering Portal & local E-Commerce websites include searchable catalogs, cart/WhatsApp ordering, admin panel, and mobile-friendly setup on your own domain.",
        suggestions=(
            "How many days to launch?",
            "Can I see a demo?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 8. Service Appointment & Job Tracking ---
    KnowledgeChunk(
        id="solution_service_jobs",
        title="Service Appointment and Job Tracking System",
        category="solution_detail",
        keywords=("appointment", "appointments", "clinic", "doctor", "dentist", "salon", "spa", "garage", "repair", "servicing", "job", "tracking", "slot", "booking", "pathology", "lab"),
        phrases=("appointment booking", "job tracking", "repair shop", "clinic website", "service center"),
        solution_name="Service Appointment and Job Tracking System",
        reply=(
            "Our **Service Appointment & Job Tracking System** is built for clinics, repair centers, salons, and service providers:\n"
            "• Online appointment / service request booking with time preferences\n"
            "• Job card & repair status tracking (Received → In Progress → Ready)\n"
            "• Automated customer updates via WhatsApp & Email\n\n"
            "Share your service business type and we'll tailor a clean workflow for you!"
        ),
        rag_summary="Service Appointment and Job Tracking System handles appointment slots, job/repair status tracking, and customer WhatsApp/email alerts.",
        suggestions=(
            "How many days to launch?",
            "How does the process work?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 9. Customer Document Portal ---
    KnowledgeChunk(
        id="solution_documents",
        title="Customer Document Self-Service Portal",
        category="solution_detail",
        keywords=("document", "documents", "selfservice", "invoice", "invoices", "report", "reports", "pdf", "download", "ca", "accountant", "tax", "compliance", "records"),
        phrases=("document portal", "self service", "download reports", "client portal"),
        solution_name="Customer Document Self-Service Portal",
        reply=(
            "Our **Customer Document Self-Service Portal** lets your clients securely access their files 24/7:\n"
            "• Private login per client for bills, tax filings, lab reports, or certificates\n"
            "• Organized document upload & instant PDF download\n"
            "• Cuts repetitive WhatsApp/phone calls asking for old copies\n\n"
            "Great for CAs, labs, consultants, and B2B agencies — reach out for a quick walkthrough!"
        ),
        rag_summary="Customer Document Self-Service Portal provides secure login-protected access for clients to download invoices, reports, and PDFs 24/7.",
        suggestions=(
            "How many days to launch?",
            "Do you handle domain & hosting?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 10. AI Assistant & RAG Chatbot ---
    KnowledgeChunk(
        id="solution_ai_chatbot",
        title="AI FAQ & RAG Knowledge-Base Assistant",
        category="solution_detail",
        keywords=("ai", "chatbot", "chat", "bot", "rag", "assistant", "gemini", "gpt", "llm", "knowledge", "brochure", "automated", "intelligent", "faq"),
        phrases=("ai chatbot", "ai assistant", "with rag", "without rag", "knowledge base", "website chatbot"),
        solution_name="AI FAQ and Knowledge-Base Assistant",
        reply=(
            "We build **AI Website Assistants** in two practical tiers:\n"
            "• **Smart FAQ / Prompt Assistant (Without RAG):** Instant 24/7 answers on your services, timings & FAQs + automatic visitor mobile/email capture.\n"
            "• **RAG Knowledge-Base Assistant (With RAG):** Trained strictly on your company PDFs, rules, policies, price lists & brochures so it answers accurately without guessing — and emails/syncs qualified leads automatically!\n\n"
            "Want an assistant like this one trained on your own business?"
        ),
        rag_summary="AI FAQ and Knowledge-Base Assistant is available without RAG (FAQ/prompt bot) or with RAG (trained on company PDFs, policies, brochures) with automated lead extraction.",
        suggestions=(
            "How does RAG work?",
            "How many days to launch?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 11. Merchant Onboarding — QR Code & Soundbox ---
    KnowledgeChunk(
        id="solution_merchant_onboarding",
        title="Merchant Onboarding — Configuring QR Code and Soundbox",
        category="solution_detail",
        keywords=("merchant", "onboarding", "soundbox", "speaker", "qr", "qrcode", "bharatpe", "paytm", "phonepe", "gpay", "pos", "settlement", "kyc"),
        phrases=("merchant onboarding", "soundbox", "qr code", "qr code and soundbox", "configuring qr", "payment speaker"),
        solution_name="Merchant Onboarding — Configuring QR Code and Soundbox",
        reply=(
            "Our **Merchant Onboarding — Configuring QR Code and Soundbox** service gets your shop ready for smooth, verified digital payments:\n"
            "• End-to-end merchant account onboarding & KYC documentation guidance\n"
            "• Business QR code generation, standee/counter setup & bank settlement verification\n"
            "• Audio Soundbox configuration & live test transaction check for instant voice payment alerts\n"
            "• Staff walkthrough on checking daily settlements & transaction history\n\n"
            "Share your shop name or mobile number right here and we'll help you get onboarded quickly!"
        ),
        rag_summary="Merchant Onboarding — Configuring QR Code and Soundbox covers shop merchant KYC onboarding, UPI business QR code setup, Soundbox voice-alert configuration, and bank settlement verification.",
        suggestions=(
            "Merchant onboarding details?",
            "Payment gateway integration?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- 12. Payment Gateway Integration ---
    KnowledgeChunk(
        id="solution_gateway_integration",
        title="Payment Gateway Integration",
        category="solution_detail",
        keywords=("gateway", "razorpay", "cashfree", "payu", "stripe", "ccavenue", "instamojo", "checkout", "webhook", "integration", "onlinepayment"),
        phrases=("gateway integration", "payment gateway", "razorpay integration", "online checkout", "accept online payments"),
        solution_name="Payment Gateway Integration",
        reply=(
            "Our **Payment Gateway Integration** service enables secure online UPI, Card, and NetBanking checkout directly on your website or web portal:\n"
            "• Integration with leading Indian gateways (**Razorpay, Cashfree, PayU, PhonePe PG**)\n"
            "• Secure server-side payment signature & webhook verification (prevents fake payment confirmations)\n"
            "• Automatic order status updates, customer receipts & settlement tracking\n"
            "• Complete test-mode (sandbox) and live production verification\n\n"
            "Tell us which website or platform you want to integrate and share your mobile number for a quick call!"
        ),
        rag_summary="Payment Gateway Integration integrates Razorpay, Cashfree, PayU, or PhonePe PG into websites/portals with secure server-side webhook verification, UPI/Card/NetBanking checkout, and automated receipts.",
        suggestions=(
            "How many days to launch?",
            "Can I see a demo?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- Pricing & Budget (No prices in chat — invite to call or meet) ---
    KnowledgeChunk(
        id="pricing",
        title="Pricing & Setup Expenditure Enquiries",
        category="pricing",
        keywords=(
            "price", "pricing", "cost", "costs", "charge", "charges", "quote", "quotation",
            "estimate", "budget", "expenditure", "expense", "expenses", "fee", "fees", "rate",
            "rates", "package", "packages", "plan", "plans", "subscription", "amc", "monthly",
            "yearly", "kitna", "kharcha", "kharch", "kiti", "rupees", "rs", "inr", "paise",
            "किंमत", "खर्च", "किती", "पैसे", "बजेट", "फी", "कीमत", "खर्चा", "कितना", "रुपये",
        ),
        phrases=(
            "how much", "kitna kharcha", "kiti kharch", "what is the cost", "starting price",
            "monthly charges", "price list", "total expenditure", "complete setup",
            "किती खर्च", "किंमत किती", "कितना खर्च", "कितना खर्चा",
        ),
        reply=(
            "We cannot share pricing or setup cost details before understanding your complete requirements or finalizing the deal. "
            f"Please call us directly on **{BUSINESS_FACTS['whatsapp_display']}** or schedule a quick meeting with us — "
            "or share your mobile number right here and we'll give you a call.\n\n"
            "**Service will be deployed within 1 week.**"
        ),
        rag_summary="NEVER discuss or estimate any pricing, cost, fee, or setup expenditure in chat. Always politely say we cannot share pricing before understanding complete requirements or finalizing the deal, and ask the visitor to call +91 74209 53494 or schedule a meeting.",
        suggestions=(
            "How can I contact you?",
            "How many days to launch?",
            "Can I see a demo?",
        ),
        show_whatsapp=True,
    ),
    # --- Timeline & How We Work ---
    KnowledgeChunk(
        id="timeline_process",
        title="Delivery Timeline & How We Work",
        category="process",
        keywords=("timeline", "time", "days", "weeks", "long", "fast", "duration", "process", "steps", "launch", "delivery", "kaise", "work", "workflow", "start", "procedure"),
        phrases=("how long", "how many days", "how does it work", "how to start", "delivery time", "kaise kaam karta", "when can it go live"),
        reply=(
            "Here is our simple **3-step launch process**:\n"
            "1. **Understand & Scope (Day 1):** Quick call or meeting to finalize your pages and features.\n"
            "2. **Design & Build:** Fast, clean implementation tailored to your business with live preview.\n"
            "3. **Live Launch & Handover:** Deployed on your custom domain with mobile optimization and full walkthrough.\n\n"
            "**Service will be deployed within 1 week.** Ready to kick off? Share your mobile number right here or submit the Contact form!"
        ),
        rag_summary="Process: 1) Quick call/meeting to finalize scope, 2) Fast design & build, 3) Live domain deployment & walkthrough. Service will be deployed within 1 week.",
        suggestions=(
            "Do you handle domain & hosting?",
            "Can I see a demo?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- Domain, Hosting, Security & Maintenance ---
    KnowledgeChunk(
        id="hosting_security",
        title="Domain, Hosting & Technical Setup",
        category="infrastructure",
        keywords=("domain", "hosting", "host", "server", "aws", "ec2", "cloud", "ssl", "https", "secure", "security", "cloudflare", "maintenance", "support", "backup", "backups", "mobile", "responsive", "seo", "डोमेन", "होस्टिंग", "बॅकएंड", "सर्वर"),
        phrases=("custom domain", "is it secure", "who handles hosting", "domain and hosting", "domain & hosting", "do you handle domain", "डोमेन आणि होस्टिंग", "domain और hosting"),
        reply=(
            "Yes, we handle the complete technical setup so you don't have to worry about the backend.\n\n"
            "**Service will be deployed within 1 week.**"
        ),
        rag_summary="Yes, we handle the complete technical setup so you don't have to worry about the backend. Do not disclose internal server/cloud/Docker/Cloudflare details.",
        suggestions=(
            "How many days to launch?",
            "What solutions do you offer?",
            "How can I contact you?",
        ),
    ),
    # --- WhatsApp & Email Automation ---
    KnowledgeChunk(
        id="whatsapp_automation",
        title="WhatsApp & Email Enquiry Automation",
        category="features",
        keywords=("whatsapp", "watsapp", "wp", "greeting", "autoreply", "notification", "notifications", "alert", "alerts", "gmail", "smtp"),
        phrases=("whatsapp greeting", "auto reply", "whatsapp integration", "whatsapp ordering", "email alert"),
        reply=(
            "We build practical **WhatsApp & Email automations** right into your website:\n"
            "• Instant **Gmail alerts** when any customer submits an enquiry, with a 1-click green **Send WhatsApp Greeting** button\n"
            "• Automatic **customer confirmation emails** via Gmail\n"
            "• **Google Sheet lead sync** with a clickable `Send Greeting` link per customer\n"
            "• Optional **Meta WhatsApp Cloud API** integration for 100% hands-free automated WhatsApp replies\n\n"
            "Want this set up for your business?"
        ),
        rag_summary="WhatsApp and Email automation includes instant owner Gmail alerts with 1-click WhatsApp greeting buttons, automatic customer confirmation emails, Google Sheet sync, and optional Meta WhatsApp Cloud API.",
        suggestions=(
            "How many days to launch?",
            "What solutions do you offer?",
            "How can I contact you?",
        ),
        show_whatsapp=True,
    ),
    # --- Demo Request ---
    KnowledgeChunk(
        id="demo_request",
        title="Request a Live Demo",
        category="demo",
        keywords=("demo", "sample", "example", "examples", "portfolio", "preview", "trial", "show", "see"),
        phrases=("see a demo", "live demo", "show sample", "previous work", "book a demo"),
        reply=(
            "We'd love to show you a **live working demo** tailored to your industry!\n"
            "Simply type your **10-digit mobile number** (or email) right here in the chat along with your business type, "
            "or tap **Chat on WhatsApp** below — Chetan will share a live demo link and walkthrough with you shortly."
        ),
        rag_summary="Live demos are arranged on request — visitors can share their mobile number in chat, submit the Contact form, or message on WhatsApp (+91 74209 53494).",
        suggestions=(
            "Medical store website",
            "Coaching / Tuition portal",
            "How many days to launch?",
        ),
        show_whatsapp=True,
    ),
    # --- Payments & UTR (Kept for existing clients & test compatibility) ---
    KnowledgeChunk(
        id="payments_utr",
        title="Existing Client UPI & UTR Payment Verification",
        category="payments",
        keywords=("pay", "payment", "payments", "upi", "qr", "utr", "paytm", "bank", "transfer", "receipt", "gpay", "phonepe"),
        phrases=("how do i pay", "share utr", "upi id", "payment details", "bank transfer"),
        reply=(
            f"Existing clients can pay via UPI ID **{BUSINESS_FACTS['upi_id']}** "
            f"(Payee: **{BUSINESS_FACTS['upi_payee']}**) or bank transfer, and share the **UTR / transaction reference** "
            f"on WhatsApp ({BUSINESS_FACTS['whatsapp_display']}) for manual verification and receipt.\n\n"
            "*(Security reminder: Please never share UPI PINs, OTPs, or card/CVV details.)*"
        ),
        rag_summary=(
            f"Existing clients can pay via UPI ({BUSINESS_FACTS['upi_id']}, Payee: {BUSINESS_FACTS['upi_payee']}) "
            f"and share their UTR / transaction reference on WhatsApp ({BUSINESS_FACTS['whatsapp_display']}) for manual verification."
        ),
        suggestions=(
            "How can I contact you?",
            "What solutions do you offer?",
        ),
        show_whatsapp=True,
    ),
    # --- Contact & Reach Out ---
    KnowledgeChunk(
        id="contact",
        title="Contact Details & Enquiry Options",
        category="contact",
        keywords=("contact", "phone", "call", "number", "mobile", "email", "mail", "reach", "enquiry", "enquire", "talk", "speak", "connect", "sampark"),
        phrases=("contact details", "phone number", "call you", "get in touch", "talk to someone", "whatsapp number"),
        reply=(
            "You can reach **Chetan Business Solutions** directly:\n"
            f"• **Phone / WhatsApp:** {BUSINESS_FACTS['whatsapp_display']}\n"
            f"• **Email:** {BUSINESS_FACTS['email']}\n"
            f"• **Location:** Talegaon Dabhade, Maharashtra\n"
            f"• **Quick Option:** Type your **mobile number** right here in this chat and we'll call/WhatsApp you back shortly!"
        ),
        rag_summary=(
            f"Contact Chetan Business Solutions: Phone/WhatsApp {BUSINESS_FACTS['whatsapp_display']}, "
            f"Email {BUSINESS_FACTS['email']}, Location Talegaon Dabhade, Maharashtra, or Contact form on {BUSINESS_FACTS['domain']}."
        ),
        suggestions=(
            "What solutions do you offer?",
            "How many days to launch?",
            "Can I see a demo?",
        ),
        show_whatsapp=True,
    ),
    # --- Thanks / Closing ---
    KnowledgeChunk(
        id="thanks",
        title="Thank You / Closing",
        category="closing",
        keywords=("thanks", "thank", "thankyou", "thx", "ok", "okay", "great", "awesome", "nice", "bye", "dhanyawad", "shukriya"),
        phrases=("thank you", "sounds good", "got it", "all good"),
        reply=(
            "You're very welcome! Whenever you're ready to discuss your website or digital solution, "
            f"just drop your mobile number here or message us on WhatsApp at **{BUSINESS_FACTS['whatsapp_display']}**. "
            "Have a great day!"
        ),
        rag_summary="",
        suggestions=(
            "What solutions do you offer?",
            "Can I see a demo?",
        ),
        show_whatsapp=True,
    ),
)

_CHUNKS_BY_ID: dict[str, KnowledgeChunk] = {chunk.id: chunk for chunk in KNOWLEDGE_CHUNKS}


def contains_sensitive_financial_info(text: str) -> bool:
    return bool(_SENSITIVE_RE.search(text or ""))


def extract_lead_from_message(text: str) -> ExtractedLead:
    """Detects a visitor mobile number (Latin or Devanagari digits) or email shared inside chat."""
    raw = (text or "").strip().translate(_DEVANAGARI_DIGITS)
    if not raw or contains_sensitive_financial_info(raw):
        return ExtractedLead()

    email_match = _EMAIL_RE.search(raw)
    email = email_match.group(0).strip() if email_match else ""
    # Ignore if the visitor simply pasted our own business email
    if email.lower() == BUSINESS_FACTS["email"].lower():
        email = ""

    mobile = ""
    # Normalize spaced spoken digits (e.g. "98 765 43210" or "9 8 7 6 5 4 3 2 1 0")
    mobile_match = _INDIAN_MOBILE_RE.search(raw)
    if not mobile_match:
        compact_runs = re.findall(r"(?:\+?91)?[\s\-]*(?:[6-9](?:[\s\-]*\d){9})", raw)
        if compact_runs:
            digits_only = re.sub(r"\D", "", compact_runs[0])[-10:]
            if len(digits_only) == 10 and digits_only != BUSINESS_FACTS["whatsapp_digits"][-10:]:
                mobile = f"+91 {digits_only[:5]} {digits_only[5:]}"
    else:
        digits = re.sub(r"\D", "", mobile_match.group(1))
        # Ignore if visitor pasted our own business phone number
        if len(digits) == 10 and digits != BUSINESS_FACTS["whatsapp_digits"][-10:]:
            mobile = f"+91 {digits[:5]} {digits[5:]}"

    # Optional light name extraction ("I am Ramesh", "my name is Sneha Patil")
    name = ""
    name_match = re.search(
        r"\b(?:my name is|i am|this is|i'm)\s+([A-Z]?[a-z]{2,20}(?:\s+[A-Z]?[a-z]{2,20})?)",
        raw,
        re.IGNORECASE,
    )
    if name_match:
        candidate = name_match.group(1).strip()
        stop_names = {"looking", "interested", "calling", "messaging", "asking", "from", "here", "ready", "planning"}
        if candidate.split()[0].lower() not in stop_names:
            name = candidate.title()

    return ExtractedLead(mobile=mobile, email=email, name=name)


def _tokenize(text: str) -> list[str]:
    return [tok for tok in _WORD_RE.findall((text or "").lower()) if tok not in _STOPWORDS and len(tok) >= 2]


def _fuzzy_keyword_match(token: str, keyword: str) -> float:
    if token == keyword:
        return 1.0
    # Standard plural/inflection match (e.g. "websites" -> "website", "chatbots" -> "chatbot")
    if len(token) >= 4 and len(keyword) >= 4:
        if token in (f"{keyword}s", f"{keyword}es") or keyword in (f"{token}s", f"{token}es"):
            return 0.92
        # Fuzzy typo tolerance for words of length >= 5 (e.g. "medcal" -> "medical", "pricng" -> "pricing")
        if len(token) >= 5 and len(keyword) >= 5 and abs(len(token) - len(keyword)) <= 2 and token[0] == keyword[0]:
            ratio = SequenceMatcher(None, token, keyword).ratio()
            if ratio >= 0.86:
                return 0.90
    return 0.0


def _score_chunk(chunk: KnowledgeChunk, lowered: str, tokens: list[str]) -> float:
    score = 0.0
    # Exact phrase bonuses are strongest
    for phrase in chunk.phrases:
        if phrase in lowered:
            score += 4.5

    matched_keywords = 0
    for kw in chunk.keywords:
        best = 0.0
        for tok in tokens:
            m = _fuzzy_keyword_match(tok, kw)
            if m > best:
                best = m
        if best > 0:
            # Specific solution chunks deserve slightly higher weight than generic overview
            weight = 2.6 if chunk.category == "solution_detail" else 2.0
            score += best * weight
            matched_keywords += 1

    # Small bonus for multiple distinct keyword hits in the same chunk
    if matched_keywords >= 2:
        score += 1.0
    return score


def retrieve_relevant_chunks(
    user_message: str,
    history: list[dict[str, str]] | None = None,
    *,
    top_k: int = 3,
) -> list[tuple[KnowledgeChunk, float]]:
    """Lightweight local RAG retriever with phrase, stem, and typo-tolerant scoring."""
    lowered = (user_message or "").lower().strip()
    tokens = _tokenize(lowered)

    scored: list[tuple[KnowledgeChunk, float]] = []
    for chunk in KNOWLEDGE_CHUNKS:
        s = _score_chunk(chunk, lowered, tokens)
        if s > 0:
            scored.append((chunk, s))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]


def _detect_prior_solution_from_history(history: list[dict[str, str]] | None) -> KnowledgeChunk | None:
    """Looks back across recent chat turns to remember which solution the visitor was discussing."""
    if not history:
        return None
    for turn in reversed(history[-6:]):
        text = (turn.get("content") or "").lower()
        tokens = _tokenize(text)
        best_chunk: KnowledgeChunk | None = None
        best_score = 0.0
        for chunk in KNOWLEDGE_CHUNKS:
            if chunk.category != "solution_detail":
                continue
            s = _score_chunk(chunk, text, tokens)
            if s > best_score:
                best_score = s
                best_chunk = chunk
        if best_chunk and best_score >= 2.5:
            return best_chunk
    return None


def build_system_instruction(
    *,
    retrieved_chunks: list[KnowledgeChunk] | None = None,
    active_solution: str | None = None,
    language: str = "en",
    is_followup: bool = False,
) -> str:
    """Builds a grounded, consultative RAG system prompt for Gemma 4 in the chosen language."""
    solutions_bullet_list = "\n".join(f"- {item}" for item in BUSINESS_FACTS["solutions"])

    rag_section = ""
    if retrieved_chunks:
        snippets = [
            f"[{c.title}]: {c.rag_summary or c.reply}"
            for c in retrieved_chunks
            if (c.rag_summary or c.reply)
        ]
        if snippets:
            rag_section = "\n\nMost relevant retrieved knowledge for this question:\n" + "\n".join(
                f"- {line}" for line in snippets
            )

    context_hint = (
        f"\n- Active solution in conversation: {active_solution}"
        if active_solution
        else ""
    )

    followup_rule = (
        "3. **CONVERSATION CONTINUITY:** This is a follow-up turn in an ongoing chat. "
        "DO NOT start with 'नमस्कार', 'नमस्ते', 'Hello', or 'Welcome to Chetan Business Solutions' again! "
        "Jump straight into directly answering the visitor's specific question in a warm, natural, human way "
        "(avoid dumping the same generic brochure bullets repeatedly). End with ONE short, helpful follow-up question "
        "relevant to their business so the conversation feels genuinely consultative.\n"
        if is_followup
        else (
            "3. **CONVERSATION STYLE:** Sound like a warm, knowledgeable Pune business consultant — clear, friendly, "
            "and practical (short direct answer + 2–4 crisp points max, never robotic or overly long). "
            "End with ONE short, natural follow-up question tailored to their business.\n"
        )
    )

    if language == "mr":
        language_rule = (
            "2. **CRITICAL LANGUAGE RULE:** The visitor selected **Marathi (मराठी)**. "
            "Reply strictly in warm, natural, everyday spoken **Pune/Maharashtra Marathi in Devanagari script** "
            "(use respectful, friendly phrasing like 'नक्कीच!', 'हो नक्की!', 'तुमच्या दुकानासाठी...', 'करून देतो' — "
            "avoid stiff bookish translations like 'पुरवतो' or 'व्यवस्थापित करण्यासाठी'). "
            "Write ALL business terms naturally in Devanagari Marathi (e.g., चेतन बिझनेस सोल्युशन्स, वेबसाईट, व्हॉट्सॲप, "
            "क्यूआर कोड, साउंडबॉक्स, पेमेंट गेटवे, सीआरएम, एआय असिस्टंट, डेमो, मोबाईल नंबर) — DO NOT mix English Latin words "
            "inside Marathi sentences (only keep +91 74209 53494 and the final 1-week line). "
            "Always end with: \"सेवा १ आठवड्यात (within 1 week) डिप्लॉय केली जाईल.\""
        )
    elif language == "hi":
        language_rule = (
            "2. **CRITICAL LANGUAGE RULE:** The visitor selected **Hindi / Hinglish (हिन्दी)**. "
            "Reply naturally like a warm, helpful local consultant in clean **Hindi (Devanagari script)** "
            "that shop owners immediately connect with (write common terms in Devanagari like वेबसाइट, व्हाट्सएप, "
            "क्यूआर कोड, साउंडबॉक्स, पेमेंट गेटवे, मोबाइल नंबर). "
            "Always end with: \"सर्विस १ हफ्ते में (within 1 week) डिप्लॉय हो जाएगी।\""
        )
    else:
        language_rule = (
            "2. **LANGUAGE RULE:** Reply in warm, crisp, natural **Indian Business English** "
            "(understand Marathi, Hindi, or Hinglish inputs seamlessly). "
            "Always include: \"Service will be deployed within 1 week.\""
        )

    return (
        f"You are the intelligent, warm, human-sounding website consultant for **{BUSINESS_FACTS['company_name']}** "
        f"({BUSINESS_FACTS['domain']}), located in {BUSINESS_FACTS['location']}.\n\n"
        "Strict grounding & behavior rules:\n"
        "1. Answer ONLY using the verified facts and retrieved knowledge below. Never invent past client "
        "names, fake testimonials, certifications, or unverified promises.\n"
        f"{language_rule}\n"
        f"{followup_rule}"
        "4. If a visitor asks for a demo, meeting, or callback, invite them to speak or type their mobile number "
        "right in the chat, call us directly, submit the Contact form, or tap WhatsApp.\n"
        "5. Never ask for or accept UPI PINs, OTPs, passwords, or card/CVV details.\n"
        "6. In EVERY response, always include the 1-week deployment promise.\n"
        "7. NEVER disclose internal technical architecture (such as AWS, EC2, Docker, containers, Cloudflare, "
        "servers, or databases). If asked about domain, hosting, or technical setup, answer concisely: "
        "\"Yes, we handle the complete technical setup so you don't have to worry about the backend.\" (translated into the visitor's chosen language).\n"
        "8. STRICT NO-PRICING RULE: NEVER mention, estimate, or discuss any price, cost, budget, fee, subscription rate, "
        "rupee amount (₹ / Rs), or complete setup expenditure in any reply — even if the visitor asks directly. "
        "If asked about price, cost, or setup expenditure, ALWAYS politely say that we cannot share pricing/cost details "
        "before understanding their complete requirements or finalizing the deal — in Hindi use 'जानकारी नहीं दे सकते' "
        "(never 'जानकारी नहीं देते'), in Marathi use 'माहिती देऊ शकत नाही', in English use 'We cannot share pricing or setup cost details "
        "before understanding your complete requirements or finalizing the deal' — and ask them "
        f"to call {BUSINESS_FACTS['whatsapp_display']} or schedule a meeting (or leave their mobile number for a call).\n\n"
        "Verified company facts:\n"
        f"- Company: {BUSINESS_FACTS['company_name']} ({BUSINESS_FACTS['short_mark']})\n"
        f"- Location: {BUSINESS_FACTS['location']}\n"
        f"- Solutions offered:\n{solutions_bullet_list}\n"
        "- Deployment timeline: Service will be deployed within 1 week.\n"
        f"- Existing client payments: UPI ({BUSINESS_FACTS['upi_id']}, Payee: {BUSINESS_FACTS['upi_payee']}) with manual UTR verification via WhatsApp.\n"
        f"- Contact: Phone / WhatsApp {BUSINESS_FACTS['whatsapp_display']}, Email {BUSINESS_FACTS['email']}, Website {BUSINESS_FACTS['domain']}."
        f"{context_hint}"
        f"{rag_section}"
    )


def analyze_and_answer_locally(
    user_message: str,
    history: list[dict[str, str]] | None = None,
    *,
    language: str = "en",
) -> ChatIntelligenceResult:
    """Produces a smart, context-aware, multi-intent grounded reply without external API cost."""
    lang = language if language in SUPPORTED_LANGUAGES else "en"

    # Safety guardrail: never accept sensitive banking secrets
    if contains_sensitive_financial_info(user_message):
        if lang == "mr":
            warn_reply = (
                "तुमच्या सुरक्षिततेसाठी कृपया **UPI PIN, OTP, पासवर्ड किंवा कार्ड/CVV माहिती** कधीही शेअर करू नका. "
                f"Chetan Business Solutions अशी माहिती कधीही मागत नाही.\n\n{get_one_week_note(lang)}"
            )
        elif lang == "hi":
            warn_reply = (
                "आपकी सुरक्षा के लिए कृपया **UPI PIN, OTP, password या card/CVV details** कभी share न करें। "
                f"Chetan Business Solutions कभी ऐसी जानकारी नहीं मांगता।\n\n{get_one_week_note(lang)}"
            )
        else:
            warn_reply = (
                "For your safety, please **never share UPI PINs, OTPs, passwords, or card/CVV details** "
                "in chat or forms. Chetan Business Solutions will never ask for them.\n\n"
                f"If you need to verify a completed payment, simply share the **UTR reference number** on WhatsApp ({BUSINESS_FACTS['whatsapp_display']})."
            )
        return ChatIntelligenceResult(
            reply=warn_reply,
            suggestions=localize_suggestions(["How can I contact you?", "What solutions do you offer?"], lang),
            show_whatsapp=True,
            intent="safety_warning",
        )

    ranked = retrieve_relevant_chunks(user_message, history, top_k=3)
    prior_solution = _detect_prior_solution_from_history(history)

    if not ranked:
        # Context-aware fallback when no keyword matched
        if prior_solution:
            return ChatIntelligenceResult(
                reply=(
                    f"For the **{prior_solution.title}**, we customize the layout and features "
                    "to match your exact business workflow.\n\n"
                    f"Share your **10-digit mobile number** right here in chat, call us on "
                    f"**{BUSINESS_FACTS['whatsapp_display']}**, or message us on WhatsApp to schedule a quick meeting!"
                ),
                suggestions=localize_suggestions(
                    ["How many days to launch?", "Can I see a demo?", "How can I contact you?"],
                    lang,
                    category="solution",
                ),
                suggested_solution=prior_solution.solution_name,
                show_whatsapp=True,
                matched_chunks=[prior_solution],
                intent="contextual_fallback",
            )
        if lang == "mr":
            fb_reply = (
                "**Chetan Business Solutions** मध्ये तुमचे स्वागत आहे! आम्ही दुकाने व व्यवसायांसाठी वेबसाईट, "
                "मेडिकल/कोचिंग/ऑर्डरिंग पोर्टल्स, Google Sheets CRM, QR/Soundbox सेटअप, Payment Gateway आणि AI चॅटबॉट बनवून देतो.\n\n"
                f"तुमच्या व्यवसायाबद्दल सांगा किंवा तुमचा **मोबाईल नंबर** येथे टाका — आम्ही लगेच संपर्क करू!\n\n{get_one_week_note(lang)}"
            )
        elif lang == "hi":
            fb_reply = (
                "**Chetan Business Solutions** में आपका स्वागत है! हम दुकानों और businesses के लिए websites, "
                "medical/coaching/ordering portals, Google Sheets CRM, QR/Soundbox setup, Payment Gateway और AI chatbots बनाते हैं।\n\n"
                f"अपने business के बारे में बताइए या अपना **mobile number** यहाँ लिखिए/बोलिए — हम जल्दी संपर्क करेंगे!\n\n{get_one_week_note(lang)}"
            )
        else:
            fb_reply = (
                "Thanks for reaching out to **Chetan Business Solutions**! "
                "We build custom websites, ordering portals (medical stores, tuition classes, mobile/retail shops, restaurants), "
                "Google Sheets + WhatsApp lead CRMs, Merchant QR/Soundbox setup, Payment Gateway integration, and AI website assistants.\n\n"
                "Tell me what kind of business you run — or share your **mobile number** right here for a quick callback!"
            )
        return ChatIntelligenceResult(
            reply=fb_reply,
            suggestions=localize_suggestions(
                [
                    "What solutions do you offer?",
                    "Medical / Shop website?",
                    "How many days to launch?",
                    "AI Chatbot for my site?",
                ],
                lang,
            ),
            show_whatsapp=True,
            intent="fallback",
        )

    top_chunk, top_score = ranked[0]
    matched_chunks = [c for c, _ in ranked]
    active_solution_chunk = top_chunk if top_chunk.solution_name else prior_solution

    # Concise non-technical domain & hosting reply (localized)
    if top_chunk.id == "hosting_security":
        return ChatIntelligenceResult(
            reply=get_hosting_reply(lang),
            suggestions=localize_suggestions(list(top_chunk.suggestions)[:3], lang, category="pricing"),
            suggested_solution=active_solution_chunk.solution_name if active_solution_chunk else None,
            show_whatsapp=False,
            matched_chunks=matched_chunks,
            intent="hosting_security",
        )

    # Strict no-pricing policy: never quote prices/expenditure — always invite to call or meet
    if top_chunk.id == "pricing":
        return ChatIntelligenceResult(
            reply=get_pricing_reply(lang),
            suggestions=localize_suggestions(list(top_chunk.suggestions)[:3], lang, category="pricing"),
            suggested_solution=active_solution_chunk.solution_name if active_solution_chunk else None,
            show_whatsapp=True,
            matched_chunks=matched_chunks,
            intent=f"{prior_solution.id}:pricing" if prior_solution else "pricing",
        )

    # Multi-intent smart merge: e.g., user asks "Medical store website price" or "Coaching portal how many days"
    if len(ranked) >= 2:
        second_chunk, second_score = ranked[1]
        categories = {top_chunk.category, second_chunk.category}
        if (
            second_score >= 2.0
            and "solution_detail" in categories
            and bool(categories & {"pricing", "process", "demo"})
        ):
            sol_chunk = top_chunk if top_chunk.category == "solution_detail" else second_chunk
            other_chunk = second_chunk if sol_chunk is top_chunk else top_chunk

            if other_chunk.id == "pricing":
                reply = f"{sol_chunk.reply}\n\n{get_pricing_reply(lang)}"
            elif other_chunk.id == "timeline_process":
                reply = (
                    f"{sol_chunk.reply}\n\n"
                    f"**Launch Timeline:** {get_one_week_note(lang)}"
                )
            else:
                reply = (
                    f"{sol_chunk.reply}\n\n"
                    "**Live Demo:** Drop your mobile number here or tap **Chat on WhatsApp** below and we'll share a live walkthrough!"
                )

            return ChatIntelligenceResult(
                reply=reply,
                suggestions=localize_suggestions(
                    list(sol_chunk.suggestions or other_chunk.suggestions)[:3],
                    lang,
                    category="solution",
                ),
                suggested_solution=sol_chunk.solution_name,
                show_whatsapp=True,
                matched_chunks=matched_chunks,
                intent=f"{sol_chunk.id}+{other_chunk.id}",
            )

    # Contextual follow-up: user asks "how long?" / "demo?" right after discussing a specific solution
    if top_chunk.id in {"timeline_process", "demo_request"} and prior_solution:
        prefix = f"Regarding the **{prior_solution.title}**:\n\n"
        return ChatIntelligenceResult(
            reply=prefix + top_chunk.reply,
            suggestions=localize_suggestions(list(top_chunk.suggestions)[:3], lang, category="pricing"),
            suggested_solution=prior_solution.solution_name,
            show_whatsapp=True,
            matched_chunks=[prior_solution, top_chunk],
            intent=f"{prior_solution.id}:{top_chunk.id}",
        )

    sugg_cat = "solution" if top_chunk.category == "solution_detail" else ("pricing" if top_chunk.id == "pricing" else "default")
    return ChatIntelligenceResult(
        reply=top_chunk.reply,
        suggestions=localize_suggestions(
            list(top_chunk.suggestions)[:4],
            lang,
            category=sugg_cat,
            chunk_id=top_chunk.id,
        ),
        suggested_solution=active_solution_chunk.solution_name if active_solution_chunk else None,
        show_whatsapp=top_chunk.show_whatsapp,
        matched_chunks=matched_chunks,
        intent=top_chunk.id,
    )


def answer_from_faq_fallback(
    user_message: str,
    history: list[dict[str, str]] | None = None,
) -> str:
    """Backward-compatible wrapper returning just the grounded reply text."""
    return analyze_and_answer_locally(user_message, history).reply
