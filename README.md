# Business Website — Websites & Digital Solutions (React + Vite + FastAPI)

A clean, modern, responsive company website with a lightweight **FastAPI** backend to introduce your website development and digital business solutions company, showcase your 10 solution names, accept and log client enquiries, and allow clients to pay via UPI/bank transfer and confirm their UTR reference on WhatsApp.

## Architecture Overview

- **Frontend (`src/`)**: React + Vite, centralized configuration in `src/config/siteConfig.js`, responsive UI, and zero heavy libraries.
- **Backend (`backend/`)**: Lightweight FastAPI service used strictly where server-side handling helps:
  - `GET /api/health` — backend health and SMTP/WhatsApp configuration status.
  - `POST /api/enquiries` — server-side Pydantic validation, reference ID generation (`ENQ-...`), append-only JSONL logging (`backend/data/enquiries.jsonl`), and optional SMTP email alerts.
  - `POST /api/payments/utr` — server-side validation and logging of manual UTR payment confirmations (`PAY-...`, `pending_manual_verification`) to `backend/data/utr_submissions.jsonl`, returning a structured WhatsApp confirmation message.
- **Graceful Fallback**: If you preview the frontend without running FastAPI, the enquiry form switches transparently to **Demo Mode** (never pretending an email was sent) and the UTR form prepares the WhatsApp message client-side.

## Getting Started

### Prerequisites

- Node.js 18+ and npm
- Python 3.11+

### 1. Start the FastAPI Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

### 2. Start the React + Vite Frontend

In a second terminal from the project root:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173`. Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Run Automated Backend Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 4. Build Frontend for Production

```powershell
npm run build
npm run preview
```

## Customizing Your Details

### Frontend (`src/config/siteConfig.js`)

Replace the bracketed placeholders in `src/config/siteConfig.js`:
1. **Company info**: `company.name`, `company.shortMark`, `company.location`, `company.domain`.
2. **WhatsApp & contact details**: Set `contact.whatsappNumber` to digits only with country code (e.g., `'919876543210'`), plus `contact.phone`, `contact.email`, and `contact.whatsappDisplay`.
3. **UPI & Bank details**: Update `payments.upi.upiId`, `payments.upi.payeeName`, and `payments.bankTransfer`. Place your QR image at `public/upi-qr.png` and set `payments.upi.qrImagePath: '/upi-qr.png'`. Set `payments.enabled: false` to hide the Payments section.
4. **Theme colours**: Edit any hex colour inside `theme`.
5. **SEO metadata**: Update `<title>`, `<meta name="description">`, and `og:*` tags in `index.html`, and replace `public/favicon.svg` when ready.

### Backend (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and configure:
- `CORS_ORIGINS`: Allowed frontend URLs for production deployment.
- `WHATSAPP_NUMBER`: Optional server-side WhatsApp number for generating `wa.me` links on UTR submissions.
- **Gmail SMTP** (`SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`, `NOTIFY_EMAIL`, `SMTP_FROM_NAME`):
  1. Enable **2-Step Verification** on your Google Account.
  2. Create a 16-character App Password at `https://myaccount.google.com/apppasswords` and paste it into `SMTP_PASSWORD`.
  3. Verify your SMTP credentials and send a test HTML email:
     ```powershell
     cd backend
     .\.venv\Scripts\python.exe -m app.verify_smtp --send-test
     ```
  4. If `SMTP_PASSWORD` is left blank, enquiries and UTR submissions are still saved locally to `backend/data/*.jsonl` and the API reports `email_sent: false`, `email_status: "not_configured"`.

### Separate Frontend / Backend Hosting

If you deploy the frontend (e.g., Vercel/Netlify/Cloudflare Pages) separately from FastAPI (e.g., Render/Railway/Fly.io/VPS), set:

```env
VITE_API_BASE_URL=https://api.yourdomain.com
```

in your frontend environment variables and add your frontend domain to `CORS_ORIGINS` in `backend/.env`.
