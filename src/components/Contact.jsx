import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  Info,
  Mail,
  MapPin,
  MessageCircle,
  Phone,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  buildEnquiryWhatsAppMessage,
  buildWhatsAppUrl,
  isWhatsAppConfigured,
  notifyWhatsAppEnquiryStarted,
  SELECT_SOLUTION_EVENT,
  submitContactEnquiry,
  validateContactForm,
} from '../services/contactService';

const INITIAL_CONTACT_FORM = {
  name: '',
  businessName: '',
  mobile: '',
  email: '',
  message: '',
};

export default function Contact() {
  const { contact, company } = siteConfig;

  const [values, setValues] = useState(INITIAL_CONTACT_FORM);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [submitState, setSubmitState] = useState(null);
  const [lastSubmittedPayload, setLastSubmittedPayload] = useState(null);
  const [copiedEnquiry, setCopiedEnquiry] = useState(false);
  const [selectedSolution, setSelectedSolution] = useState('');
  const nameInputRef = useRef(null);

  useEffect(() => {
    const handleSolutionSelected = (event) => {
      const solutionName = event?.detail?.solutionName;
      if (!solutionName) return;
      setSelectedSolution(solutionName);
      setValues((prev) => ({
        ...prev,
        message: `Hello! I am interested in the ${solutionName} for my business. Please share more details and pricing.`,
      }));
      setErrors((prev) => {
        if (!prev.message) return prev;
        const next = { ...prev };
        delete next.message;
        return next;
      });
      setTimeout(() => {
        nameInputRef.current?.focus({ preventScroll: true });
      }, 450);
    };

    window.addEventListener(SELECT_SOLUTION_EVENT, handleSolutionSelected);
    return () => window.removeEventListener(SELECT_SOLUTION_EVENT, handleSolutionSelected);
  }, []);

  const whatsAppReady = isWhatsAppConfigured(contact.whatsappNumber);
  const quickWhatsAppUrl = buildWhatsAppUrl(
    contact.whatsappNumber,
    contact.whatsappDefaultMessage,
  );

  const handleChange = (event) => {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    if (errors[name]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitState(null);

    const validationErrors = validateContactForm(values);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitContactEnquiry(values, contact);
      setLastSubmittedPayload({ ...values, referenceId: result.referenceId });
      setSubmitState({
        type: result.mode === 'live' ? 'success' : 'demo',
        emailStatus: result.emailStatus || (result.mode === 'live' ? 'sent' : 'not_configured'),
        referenceId: result.referenceId,
        text: result.message,
      });
      if (result.mode === 'live' || result.mode === 'recorded') {
        setValues(INITIAL_CONTACT_FORM);
        setSelectedSolution('');
      }
    } catch (error) {
      setSubmitState({
        type: 'error',
        text:
          error?.message ||
          'We could not send your enquiry right now. Please try again or reach out directly via WhatsApp.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopyEnquiry = async () => {
    const text = buildEnquiryWhatsAppMessage(lastSubmittedPayload || values);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedEnquiry(true);
      setTimeout(() => setCopiedEnquiry(false), 2000);
    } catch {
      setCopiedEnquiry(false);
    }
  };

  const submittedWhatsAppUrl = lastSubmittedPayload
    ? buildWhatsAppUrl(
      contact.whatsappNumber,
      buildEnquiryWhatsAppMessage(lastSubmittedPayload),
    )
    : null;

  return (
    <section
      id="contact"
      className="section section--contact-bg"
      aria-labelledby="contact-heading"
    >
      <div className="container">
        <div className="section-header">
          <p className="section-eyebrow">{contact.eyebrow}</p>
          <h2 id="contact-heading" className="section-title">
            {contact.heading}
          </h2>
          <p className="section-intro">{contact.intro}</p>
        </div>

        <div className="two-col-grid">
          {/* Left Column: Direct Contact Placeholders & WhatsApp */}
          <div className="card">
            <h3 className="card__title">Direct Contact</h3>
            <p className="card__subtitle">
              Reach out directly by email or submit your requirement using the enquiry form.
            </p>

            <div className="contact-info-list">
              {contact.phone && (
                <div className="contact-item">
                  <span className="contact-item__icon" aria-hidden="true">
                    <Phone size={18} />
                  </span>
                  <div className="detail-row">
                    <span className="detail-row__label">Phone</span>
                    {!contact.phone.startsWith('[') ? (
                      <a
                        href={`tel:${contact.phone.replace(/[^\d+]/g, '')}`}
                        className="detail-row__value"
                      >
                        {contact.phone}
                      </a>
                    ) : (
                      <span className="detail-row__value">{contact.phone}</span>
                    )}
                  </div>
                </div>
              )}

              <div className="contact-item">
                <span className="contact-item__icon" aria-hidden="true">
                  <Mail size={18} />
                </span>
                <div className="detail-row">
                  <span className="detail-row__label">Email</span>
                  {contact.email && !contact.email.startsWith('[') ? (
                    <a href={`mailto:${contact.email}`} className="detail-row__value">
                      {contact.email}
                    </a>
                  ) : (
                    <span className="detail-row__value">{contact.email}</span>
                  )}
                </div>
              </div>

              {contact.whatsappDisplay && (
                <div className="contact-item">
                  <span className="contact-item__icon" aria-hidden="true">
                    <MessageCircle size={18} />
                  </span>
                  <div className="detail-row">
                    <span className="detail-row__label">WhatsApp</span>
                    <span className="detail-row__value">{contact.whatsappDisplay}</span>
                  </div>
                </div>
              )}

              <div className="contact-item">
                <span className="contact-item__icon" aria-hidden="true">
                  <MapPin size={18} />
                </span>
                <div className="detail-row">
                  <span className="detail-row__label">Location</span>
                  <span className="detail-row__value">{company.location}</span>
                </div>
              </div>
            </div>

            {quickWhatsAppUrl && (
              <a
                href={quickWhatsAppUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn--whatsapp"
                style={{ width: '100%' }}
                onClick={notifyWhatsAppEnquiryStarted}
              >
                <MessageCircle size={17} aria-hidden="true" />
                Chat on WhatsApp
              </a>
            )}
          </div>

          {/* Right Column: Validated Enquiry Form */}
          <div className="card">
            <h3 className="card__title">Send an Enquiry</h3>
            <p className="card__subtitle">
              Tell us about your shop, business domain, or solution requirement.
            </p>

            {selectedSolution && (
              <div className="selected-pill" role="status">
                <Sparkles size={14} aria-hidden="true" />
                <span>
                  Enquiring about: <strong>{selectedSolution}</strong>
                </span>
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Clear selected solution"
                  onClick={() => setSelectedSolution('')}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              </div>
            )}

            <form className="form" onSubmit={handleSubmit} noValidate>
              <div className="form-row-2">
                <div className="field">
                  <label htmlFor="contact-name" className="field__label">
                    Your Name
                  </label>
                  <input
                    ref={nameInputRef}
                    id="contact-name"
                    name="name"
                    type="text"
                    autoComplete="name"
                    className={`field__input ${errors.name ? 'field__input--error' : ''}`}
                    placeholder="Enter your full name"
                    value={values.name}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.name)}
                    aria-describedby={errors.name ? 'contact-name-error' : undefined}
                  />
                  {errors.name && (
                    <span id="contact-name-error" className="field__error">
                      {errors.name}
                    </span>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="contact-business" className="field__label">
                    Business Name <span className="field__optional">(optional)</span>
                  </label>
                  <input
                    id="contact-business"
                    name="businessName"
                    type="text"
                    autoComplete="organization"
                    className="field__input"
                    placeholder="Shop or company name"
                    value={values.businessName}
                    onChange={handleChange}
                  />
                </div>
              </div>

              <div className="form-row-2">
                <div className="field">
                  <label htmlFor="contact-mobile" className="field__label">
                    Mobile Number
                  </label>
                  <input
                    id="contact-mobile"
                    name="mobile"
                    type="tel"
                    inputMode="tel"
                    autoComplete="tel"
                    className={`field__input ${errors.mobile ? 'field__input--error' : ''}`}
                    placeholder="+91 98765 43210"
                    value={values.mobile}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.mobile)}
                    aria-describedby={errors.mobile ? 'contact-mobile-error' : undefined}
                  />
                  {errors.mobile && (
                    <span id="contact-mobile-error" className="field__error">
                      {errors.mobile}
                    </span>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="contact-email" className="field__label">
                    Email Address <span className="field__optional">(optional)</span>
                  </label>
                  <input
                    id="contact-email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    className={`field__input ${errors.email ? 'field__input--error' : ''}`}
                    placeholder="you@example.com"
                    value={values.email}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.email)}
                    aria-describedby={errors.email ? 'contact-email-error' : undefined}
                  />
                  {errors.email && (
                    <span id="contact-email-error" className="field__error">
                      {errors.email}
                    </span>
                  )}
                </div>
              </div>

              <div className="field">
                <label htmlFor="contact-message" className="field__label">
                  Message
                </label>
                <textarea
                  id="contact-message"
                  name="message"
                  className={`field__textarea ${errors.message ? 'field__textarea--error' : ''}`}
                  placeholder="Briefly describe the website or business solution you are looking for..."
                  value={values.message}
                  onChange={handleChange}
                  aria-invalid={Boolean(errors.message)}
                  aria-describedby={errors.message ? 'contact-message-error' : undefined}
                />
                {errors.message && (
                  <span id="contact-message-error" className="field__error">
                    {errors.message}
                  </span>
                )}
              </div>

              <div className="form-actions">
                <button
                  type="submit"
                  className="btn btn--primary"
                  disabled={submitting}
                >
                  <Send size={16} aria-hidden="true" />
                  {submitting ? 'Submitting...' : 'Submit Enquiry'}
                </button>
              </div>
            </form>

            {submitState && (
              <div
                className={`notice-box ${submitState.type === 'success'
                  ? 'notice-box--success'
                  : submitState.type === 'error'
                    ? 'notice-box--error'
                    : 'notice-box--demo'
                  }`}
                role="status"
                style={{ marginTop: 18 }}
              >
                {submitState.type === 'success' ? (
                  <CheckCircle2 size={18} className="notice-box__icon" aria-hidden="true" />
                ) : submitState.type === 'error' ? (
                  <AlertCircle size={18} className="notice-box__icon" aria-hidden="true" />
                ) : (
                  <Info size={18} className="notice-box__icon" aria-hidden="true" />
                )}
                <div>
                  <p>{submitState.text}</p>
                  {submitState.type === 'success' &&
                    whatsAppReady &&
                    submittedWhatsAppUrl && (
                      <div className="form-actions" style={{ marginTop: 10 }}>
                        <a
                          href={submittedWhatsAppUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn--whatsapp btn--sm"
                          onClick={notifyWhatsAppEnquiryStarted}
                        >
                          <MessageCircle size={15} aria-hidden="true" />
                          Continue on WhatsApp
                        </a>
                      </div>
                    )}
                  {submitState.type === 'demo' && (
                    <div className="form-actions" style={{ marginTop: 10 }}>
                      {whatsAppReady && submittedWhatsAppUrl && (
                        <a
                          href={submittedWhatsAppUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn--whatsapp btn--sm"
                          onClick={notifyWhatsAppEnquiryStarted}
                        >
                          <MessageCircle size={15} aria-hidden="true" />
                          Send on WhatsApp Instead
                        </a>
                      )}
                      <button
                        type="button"
                        className="btn btn--secondary btn--sm"
                        onClick={handleCopyEnquiry}
                      >
                        {copiedEnquiry ? (
                          <>
                            <Check size={14} aria-hidden="true" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy size={14} aria-hidden="true" />
                            Copy Enquiry Text
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
