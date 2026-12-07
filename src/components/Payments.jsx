import { useState } from 'react';
import {
  Check,
  Copy,
  Info,
  MessageCircle,
  QrCode,
  ShieldCheck,
} from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  isWhatsAppConfigured,
  submitUtrConfirmation,
  validateUtrForm,
} from '../services/contactService';

const INITIAL_UTR_FORM = {
  name: '',
  amount: '',
  utr: '',
  purpose: '',
  notes: '',
};

export default function Payments() {
  const { payments, contact, solutions } = siteConfig;

  const [formValues, setFormValues] = useState(INITIAL_UTR_FORM);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [copiedUpi, setCopiedUpi] = useState(false);
  const [copiedMessage, setCopiedMessage] = useState(false);
  const [preparedMessage, setPreparedMessage] = useState('');
  const [statusMessage, setStatusMessage] = useState(null);

  if (!payments.enabled) {
    return null;
  }

  const whatsAppReady = isWhatsAppConfigured(contact.whatsappNumber);

  const handleCopyText = async (text, onCopied) => {
    try {
      await navigator.clipboard.writeText(text);
      onCopied(true);
      setTimeout(() => onCopied(false), 2000);
    } catch {
      onCopied(false);
    }
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormValues((prev) => ({ ...prev, [name]: value }));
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
    const validationErrors = validateUtrForm(formValues);
    setErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitUtrConfirmation(formValues, contact);
      setPreparedMessage(result.whatsappMessage);

      const refPrefix = result.referenceId ? `Reference ${result.referenceId} logged via FastAPI. ` : '';

      if (result.whatsappUrl) {
        window.open(result.whatsappUrl, '_blank', 'noopener,noreferrer');
        setStatusMessage({
          type: 'success',
          text: `${refPrefix}WhatsApp opened with your payment UTR details. Please tap send in WhatsApp to complete confirmation.`,
        });
      } else {
        setStatusMessage({
          type: result.backendRecorded ? 'success' : 'demo',
          text: `${refPrefix}WhatsApp number is still a placeholder in src/config/siteConfig.js. Once you add your real number, this button will open WhatsApp directly. You can copy the formatted UTR message below.`,
        });
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section id="payments" className="section" aria-labelledby="payments-heading">
      <div className="container">
        <div className="section-header">
          <p className="section-eyebrow">{payments.eyebrow}</p>
          <h2 id="payments-heading" className="section-title">
            {payments.heading}
          </h2>
          <p className="section-intro">{payments.intro}</p>
        </div>

        <div className="two-col-grid">
          {/* Left Card: Static Editable UPI & Bank Details */}
          <div className="card">
            <h3 className="card__title">Payment Details</h3>
            <p className="card__subtitle">
              Scan the UPI QR code or transfer directly, then confirm your UTR on the right.
            </p>

            <div className="upi-box">
              <div
                className={`qr-frame ${payments.upi.qrImagePath ? 'qr-frame--image' : ''}`}
                aria-label="UPI QR code"
              >
                {payments.upi.qrImagePath ? (
                  <img
                    src={payments.upi.qrImagePath}
                    alt={`UPI QR code for ${payments.upi.payeeName}`}
                    loading="lazy"
                  />
                ) : (
                  <>
                    <QrCode size={42} strokeWidth={1.5} aria-hidden="true" />
                    <span className="qr-frame__caption">
                      Add your QR image path in siteConfig.js
                    </span>
                  </>
                )}
              </div>

              <div className="upi-meta">
                <div className="detail-row">
                  <span className="detail-row__label">Payee Name</span>
                  <span className="detail-row__value">{payments.upi.payeeName}</span>
                </div>

                <div className="detail-row">
                  <span className="detail-row__label">UPI ID</span>
                  <div className="copy-inline">
                    <span className="detail-row__value">{payments.upi.upiId}</span>
                    <button
                      type="button"
                      className="btn btn--secondary btn--sm"
                      onClick={() => handleCopyText(payments.upi.upiId, setCopiedUpi)}
                    >
                      {copiedUpi ? (
                        <>
                          <Check size={14} aria-hidden="true" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy size={14} aria-hidden="true" />
                          Copy
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {payments.bankTransfer.enabled && (
              <div className="bank-grid" aria-label="Bank transfer details">
                <div className="detail-row">
                  <span className="detail-row__label">Account Holder</span>
                  <span className="detail-row__value">
                    {payments.bankTransfer.accountHolder}
                  </span>
                </div>
                <div className="detail-row">
                  <span className="detail-row__label">Bank Name</span>
                  <span className="detail-row__value">
                    {payments.bankTransfer.bankName}
                  </span>
                </div>
                <div className="detail-row">
                  <span className="detail-row__label">Account Number</span>
                  <span className="detail-row__value">
                    {payments.bankTransfer.accountNumber}
                  </span>
                </div>
                <div className="detail-row">
                  <span className="detail-row__label">IFSC Code</span>
                  <span className="detail-row__value">
                    {payments.bankTransfer.ifscCode}
                  </span>
                </div>
              </div>
            )}

            <div className="notice-box notice-box--info">
              <ShieldCheck size={18} className="notice-box__icon" aria-hidden="true" />
              <span>{payments.verificationNotice}</span>
            </div>
          </div>

          {/* Right Card: Share UTR / Payment Proof via WhatsApp */}
          <div className="card">
            <h3 className="card__title">Share Payment Details (UTR)</h3>
            <p className="card__subtitle">
              Fill in your transaction reference to prepare a structured WhatsApp confirmation message.
            </p>

            <form className="form" onSubmit={handleSubmit} noValidate>
              <div className="form-row-2">
                <div className="field">
                  <label htmlFor="utr-name" className="field__label">
                    Your Name / Business
                  </label>
                  <input
                    id="utr-name"
                    name="name"
                    type="text"
                    className={`field__input ${errors.name ? 'field__input--error' : ''}`}
                    placeholder="e.g. Rajesh Traders"
                    value={formValues.name}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.name)}
                    aria-describedby={errors.name ? 'utr-name-error' : undefined}
                  />
                  {errors.name && (
                    <span id="utr-name-error" className="field__error">
                      {errors.name}
                    </span>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="utr-amount" className="field__label">
                    Amount Paid (₹)
                  </label>
                  <input
                    id="utr-amount"
                    name="amount"
                    type="text"
                    inputMode="decimal"
                    className={`field__input ${errors.amount ? 'field__input--error' : ''}`}
                    placeholder="e.g. 5000"
                    value={formValues.amount}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.amount)}
                    aria-describedby={errors.amount ? 'utr-amount-error' : undefined}
                  />
                  {errors.amount && (
                    <span id="utr-amount-error" className="field__error">
                      {errors.amount}
                    </span>
                  )}
                </div>
              </div>

              <div className="form-row-2">
                <div className="field">
                  <label htmlFor="utr-ref" className="field__label">
                    UTR / Transaction Reference No.
                  </label>
                  <input
                    id="utr-ref"
                    name="utr"
                    type="text"
                    className={`field__input ${errors.utr ? 'field__input--error' : ''}`}
                    placeholder="e.g. 412345678901"
                    value={formValues.utr}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors.utr)}
                    aria-describedby={errors.utr ? 'utr-ref-error' : undefined}
                  />
                  {errors.utr && (
                    <span id="utr-ref-error" className="field__error">
                      {errors.utr}
                    </span>
                  )}
                </div>

                <div className="field">
                  <label htmlFor="utr-purpose" className="field__label">
                    Purpose <span className="field__optional">(optional)</span>
                  </label>
                  <select
                    id="utr-purpose"
                    name="purpose"
                    className="field__select"
                    value={formValues.purpose}
                    onChange={handleChange}
                  >
                    <option value="">Select a solution or website project</option>
                    <option value="Custom Business Website">Custom Business Website</option>
                    {solutions.items.map((item) => (
                      <option key={item.id} value={item.name}>
                        {item.name}
                      </option>
                    ))}
                    <option value="Other / Invoice Payment">Other / Invoice Payment</option>
                  </select>
                </div>
              </div>

              <div className="field">
                <label htmlFor="utr-notes" className="field__label">
                  Notes <span className="field__optional">(optional)</span>
                </label>
                <input
                  id="utr-notes"
                  name="notes"
                  type="text"
                  className="field__input"
                  placeholder="Invoice number or advance / final milestone"
                  value={formValues.notes}
                  onChange={handleChange}
                />
              </div>

              <div className="form-actions">
                <button type="submit" className="btn btn--whatsapp" disabled={submitting}>
                  <MessageCircle size={17} aria-hidden="true" />
                  {submitting
                    ? 'Preparing...'
                    : whatsAppReady
                      ? 'Share UTR on WhatsApp'
                      : 'Prepare WhatsApp UTR Message'}
                </button>
              </div>
            </form>

            {statusMessage && (
              <div
                className={`notice-box ${
                  statusMessage.type === 'success'
                    ? 'notice-box--success'
                    : 'notice-box--demo'
                }`}
                role="status"
                style={{ marginTop: 16 }}
              >
                <Info size={18} className="notice-box__icon" aria-hidden="true" />
                <span>{statusMessage.text}</span>
              </div>
            )}

            {preparedMessage && (
              <div className="preview-box">
                <span className="detail-row__label">WhatsApp Message Preview</span>
                <pre className="preview-box__pre">{preparedMessage}</pre>
                <button
                  type="button"
                  className="btn btn--secondary btn--sm"
                  onClick={() => handleCopyText(preparedMessage, setCopiedMessage)}
                >
                  {copiedMessage ? (
                    <>
                      <Check size={14} aria-hidden="true" />
                      Message Copied
                    </>
                  ) : (
                    <>
                      <Copy size={14} aria-hidden="true" />
                      Copy Message
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
