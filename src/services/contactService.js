/**
 * Contact, UTR Validation, FastAPI Integration & WhatsApp Helper Service
 * -------------------------------------------------------------------------
 * Keeps form validation, FastAPI HTTP requests, and WhatsApp deep-linking
 * cleanly separated from UI components.
 */

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const PHONE_PATTERN = /^[+]?[\d\s()-]{7,18}$/;
const UTR_PATTERN = /^[A-Za-z0-9\-/]{6,35}$/;

export function normalizeWhatsAppDigits(rawNumber = '') {
  return String(rawNumber).replace(/\D/g, '');
}

export function isWhatsAppConfigured(rawNumber = '') {
  const digits = normalizeWhatsAppDigits(rawNumber);
  return digits.length >= 10 && digits.length <= 15;
}

export const WHATSAPP_CLICK_EVENT = 'cbs:whatsapp-enquiry-started';
export const SELECT_SOLUTION_EVENT = 'cbs:select-solution';
export const OPEN_CHAT_EVENT = 'cbs:open-chat-assistant';

export function openChatAssistant() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(OPEN_CHAT_EVENT));
  }
}

export function notifyWhatsAppEnquiryStarted() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(WHATSAPP_CLICK_EVENT));
  }
}

export function selectSolutionForEnquiry(solutionName) {
  if (typeof window !== 'undefined' && solutionName) {
    window.dispatchEvent(
      new CustomEvent(SELECT_SOLUTION_EVENT, { detail: { solutionName } }),
    );
  }
}

export function buildWhatsAppUrl(rawNumber, message) {
  if (!isWhatsAppConfigured(rawNumber)) {
    return null;
  }
  const digits = normalizeWhatsAppDigits(rawNumber);
  return `https://wa.me/${digits}?text=${encodeURIComponent(message)}`;
}

export function buildEnquiryWhatsAppMessage({
  referenceId,
  name,
  businessName,
  mobile,
  email,
  contact,
  message,
}) {
  const lines = [
    'Hello! I would like to make an enquiry:',
  ];

  if (referenceId) {
    lines.push(`• Ref ID: ${referenceId}`);
  }
  lines.push(`• Name: ${name?.trim() || '-'}`);

  if (businessName?.trim()) {
    lines.push(`• Business: ${businessName.trim()}`);
  }
  if (mobile?.trim()) {
    lines.push(`• Mobile: ${mobile.trim()}`);
  }
  if (email?.trim()) {
    lines.push(`• Email: ${email.trim()}`);
  }
  if (!mobile?.trim() && !email?.trim() && contact?.trim()) {
    lines.push(`• Contact: ${contact.trim()}`);
  }
  if (message?.trim()) {
    lines.push(`• Requirement: ${message.trim()}`);
  }

  return lines.join('\n');
}

export function buildUtrWhatsAppMessage({ referenceId, name, amount, utr, purpose, notes }) {
  const lines = [
    'Hello! I have completed a payment. Here are the details for verification:',
  ];

  if (referenceId) {
    lines.push(`• Ref ID: ${referenceId}`);
  }
  lines.push(`• Name / Business: ${name.trim()}`);
  lines.push(`• Amount Paid: ₹${String(amount).trim()}`);
  lines.push(`• UTR / Reference No: ${utr.trim()}`);

  if (purpose?.trim()) {
    lines.push(`• Purpose / Solution: ${purpose.trim()}`);
  }
  if (notes?.trim()) {
    lines.push(`• Notes: ${notes.trim()}`);
  }

  return lines.join('\n');
}

export function validateContactForm(values) {
  const errors = {};

  if (!values.name || values.name.trim().length < 2) {
    errors.name = 'Please enter your name (at least 2 characters).';
  }

  const mobileValue = (values.mobile || '').trim();
  if (!mobileValue) {
    errors.mobile = 'Please enter your mobile number.';
  } else if (!PHONE_PATTERN.test(mobileValue)) {
    errors.mobile = 'Please enter a valid mobile number (e.g. +91 98765 43210).';
  }

  const emailValue = (values.email || '').trim();
  if (emailValue && !EMAIL_PATTERN.test(emailValue)) {
    errors.email = 'Please enter a valid email address.';
  }

  if (!values.message || values.message.trim().length < 10) {
    errors.message = 'Please share a brief message (at least 10 characters).';
  }

  return errors;
}

export function validateUtrForm(values) {
  const errors = {};

  if (!values.name || values.name.trim().length < 2) {
    errors.name = 'Please enter your name or business name.';
  }

  const numericAmount = Number(String(values.amount || '').replace(/,/g, '').trim());
  if (!values.amount || Number.isNaN(numericAmount) || numericAmount <= 0) {
    errors.amount = 'Please enter a valid payment amount.';
  }

  const utrValue = (values.utr || '').trim();
  if (!utrValue) {
    errors.utr = 'Please enter the UTR or transaction reference number.';
  } else if (!UTR_PATTERN.test(utrValue)) {
    errors.utr = 'Enter a valid UTR / reference ID (6–35 letters or numbers).';
  }

  return errors;
}

function joinApiUrl(baseUrl = '', path = '') {
  const cleanBase = String(baseUrl || '').replace(/\/+$/, '');
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${cleanBase}${cleanPath}`;
}

/**
 * Submits an enquiry to the FastAPI backend (`POST /api/enquiries`), or to a
 * custom `apiEndpoint` override if configured.
 *
 * If the FastAPI server is offline (e.g., static frontend preview), falls back
 * transparently to Demo Mode without claiming an email was sent.
 */
export async function submitContactEnquiry(payload, contactConfig) {
  const endpoint =
    (contactConfig?.apiEndpoint || '').trim() ||
    joinApiUrl(contactConfig?.apiBaseUrl, contactConfig?.enquiriesEndpoint || '/api/enquiries');

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        name: payload.name,
        business_name: payload.businessName || '',
        mobile: (payload.mobile || '').trim(),
        email: (payload.email || '').trim(),
        contact:
          (payload.mobile || '').trim() ||
          (payload.email || '').trim() ||
          (payload.contact || '').trim(),
        message: payload.message,
      }),
    });

    if (response.status === 422) {
      const errorBody = await response.json().catch(() => null);
      const firstDetail = errorBody?.detail?.[0]?.msg;
      throw new Error(firstDetail || 'Please check the form fields and try again.');
    }

    if (response.status === 404 || response.status >= 502) {
      return {
        ok: true,
        mode: 'demo',
        emailSent: false,
        referenceId: null,
        message:
          'Demo mode: your enquiry passed validation, but the FastAPI backend is not running yet so no email was sent.',
      };
    }

    if (!response.ok) {
      throw new Error(`Request failed with status ${response.status}`);
    }

    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
      return {
        ok: true,
        mode: 'demo',
        emailSent: false,
        referenceId: null,
        message:
          'Demo mode: your enquiry passed validation, but the FastAPI backend is not running yet so no email was sent.',
      };
    }

    const data = await response.json();
    const isLiveEmail = Boolean(data.email_sent);
    const emailStatus = data.email_status || (isLiveEmail ? 'sent' : 'not_configured');

    return {
      ok: true,
      mode: isLiveEmail ? 'live' : 'recorded',
      emailSent: isLiveEmail,
      emailStatus,
      referenceId: data.reference_id || null,
      message:
        data.message ||
        (isLiveEmail
          ? 'Thank you. Your enquiry has been submitted successfully.'
          : 'Your enquiry was saved by the FastAPI backend (SMTP email is not configured yet).'),
    };
  } catch (error) {
    if (error instanceof TypeError) {
      return {
        ok: true,
        mode: 'demo',
        emailSent: false,
        referenceId: null,
        message:
          'Demo mode: your enquiry passed validation, but the FastAPI backend is not running yet so no email was sent.',
      };
    }
    throw error;
  }
}

/**
 * Logs a manual UTR payment confirmation via FastAPI (`POST /api/payments/utr`)
 * and returns a reference ID + structured WhatsApp confirmation message.
 * Falls back gracefully to client-side message preparation when FastAPI is offline.
 */
export async function submitUtrConfirmation(payload, contactConfig) {
  const endpoint = joinApiUrl(
    contactConfig?.apiBaseUrl,
    contactConfig?.utrEndpoint || '/api/payments/utr',
  );

  const fallbackMessage = buildUtrWhatsAppMessage(payload);
  const fallbackWaUrl = buildWhatsAppUrl(contactConfig?.whatsappNumber, fallbackMessage);

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        name: payload.name,
        amount: payload.amount,
        utr: payload.utr,
        purpose: payload.purpose || '',
        notes: payload.notes || '',
      }),
    });

    const contentType = response.headers.get('content-type') || '';
    if (!response.ok || !contentType.includes('application/json')) {
      return {
        backendRecorded: false,
        referenceId: null,
        whatsappMessage: fallbackMessage,
        whatsappUrl: fallbackWaUrl,
      };
    }

    const data = await response.json();
    const messageText = data.whatsapp_message || fallbackMessage;
    const whatsappUrl =
      data.whatsapp_url ||
      buildWhatsAppUrl(contactConfig?.whatsappNumber, messageText);

    return {
      backendRecorded: true,
      referenceId: data.reference_id || null,
      whatsappMessage: messageText,
      whatsappUrl,
      serverMessage: data.message,
    };
  } catch {
    return {
      backendRecorded: false,
      referenceId: null,
      whatsappMessage: fallbackMessage,
      whatsappUrl: fallbackWaUrl,
    };
  }
}

/**
 * Sends a visitor question to the FastAPI AI FAQ Assistant (`POST /api/chat`).
 */
export async function sendChatMessage(
  { message, history = [], language = 'en' },
  contactConfig,
) {
  const endpoint = joinApiUrl(
    contactConfig?.apiBaseUrl,
    contactConfig?.chatEndpoint || '/api/chat',
  );

  const response = await fetch(endpoint, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      message,
      history: history.slice(-6),
      language,
    }),
  });

  if (response.status === 429) {
    throw new Error('Too many messages right now. Please wait a minute and try again.');
  }

  if (!response.ok) {
    throw new Error('The assistant is temporarily unavailable. Please use WhatsApp or the Contact form.');
  }

  const data = await response.json();
  return {
    reply: data.reply,
    mode: data.mode || 'faq_fallback',
    model: data.model || null,
    suggestions: Array.isArray(data.suggestions) ? data.suggestions : [],
    suggestedSolution: data.suggested_solution || null,
    whatsappUrl: data.whatsapp_url || null,
    leadCaptured: Boolean(data.lead_captured),
    leadReferenceId: data.lead_reference_id || null,
  };
}
