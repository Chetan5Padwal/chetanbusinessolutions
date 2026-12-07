import { useEffect, useState } from 'react';
import { CheckCircle2, MessageCircle, X } from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  buildWhatsAppUrl,
  notifyWhatsAppEnquiryStarted,
  WHATSAPP_CLICK_EVENT,
} from '../services/contactService';

export default function FloatingWhatsApp() {
  const [showHint, setShowHint] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const { contact, payments } = siteConfig;

  const waUrl = buildWhatsAppUrl(
    contact.whatsappNumber,
    contact.whatsappDefaultMessage,
  );

  useEffect(() => {
    let dismissTimer = null;

    const handleWhatsAppClick = () => {
      setShowConfirmation(true);
      if (dismissTimer) {
        clearTimeout(dismissTimer);
      }
      dismissTimer = setTimeout(() => {
        setShowConfirmation(false);
      }, 7000);
    };

    window.addEventListener(WHATSAPP_CLICK_EVENT, handleWhatsAppClick);
    return () => {
      window.removeEventListener(WHATSAPP_CLICK_EVENT, handleWhatsAppClick);
      if (dismissTimer) {
        clearTimeout(dismissTimer);
      }
    };
  }, []);

  if (waUrl) {
    return (
      <>
        {showConfirmation && (
          <div
            className="floating-wa__toast floating-wa__toast--success"
            role="status"
            aria-live="polite"
          >
            <div className="floating-wa__toast-header">
              <span className="floating-wa__toast-title">
                <CheckCircle2 size={16} aria-hidden="true" />
                Thank you for reaching out!
              </span>
              <button
                type="button"
                className="icon-btn"
                aria-label="Close message"
                onClick={() => setShowConfirmation(false)}
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>
            <p>
              Opening WhatsApp — once you send your enquiry, we will get in touch with you shortly.
            </p>
          </div>
        )}

        <a
          href={waUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="floating-wa"
          aria-label="Enquire on WhatsApp"
          onClick={notifyWhatsAppEnquiryStarted}
        >
          <MessageCircle size={19} aria-hidden="true" />
          <span>WhatsApp</span>
        </a>
      </>
    );
  }

  return (
    <>
      {showHint && (
        <div className="floating-wa__toast" role="dialog" aria-label="WhatsApp setup note">
          <div className="floating-wa__toast-header">
            <span>WhatsApp Button Ready</span>
            <button
              type="button"
              className="icon-btn"
              aria-label="Close message"
              onClick={() => setShowHint(false)}
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
          <p>
            Add your real WhatsApp number to <code>contact.whatsappNumber</code> in{' '}
            <code>src/config/siteConfig.js</code> to launch direct chats here.
          </p>
          <div className="form-actions" style={{ marginTop: 10 }}>
            <a
              href="#contact"
              className="btn btn--primary btn--sm"
              onClick={() => setShowHint(false)}
            >
              Enquiry Form
            </a>
            {payments.enabled && (
              <a
                href="#payments"
                className="btn btn--secondary btn--sm"
                onClick={() => setShowHint(false)}
              >
                Share UTR
              </a>
            )}
          </div>
        </div>
      )}

      <button
        type="button"
        className="floating-wa"
        aria-expanded={showHint}
        onClick={() => setShowHint((prev) => !prev)}
      >
        <MessageCircle size={19} aria-hidden="true" />
        <span>WhatsApp</span>
      </button>
    </>
  );
}
