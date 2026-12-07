# Deploying to Google Cloud Run (React + FastAPI + Gemini AI Chatbot)

This deployment bundles your **React frontend**, **FastAPI backend**, and **Gemini AI FAQ Chatbot** into a **single serverless Cloud Run container** (`Dockerfile.cloudrun`) that scales to zero when idle.

```text
Visitor ─(HTTPS)─► Google Cloud Run ($PORT)
                     └─ Nginx
                         ├── /      ──► React production build
                         └── /api/* ──► FastAPI + Gemini AI (127.0.0.1:8000)
```

---

## Step 1: Claim Your Google Cloud Credits & Gemini API Key
1. If you have **Google AI Pro** (\$10/mo credits) or **Google AI Ultra** (\$40–\$100/mo credits):
   - Open **Google AI Studio** (`https://aistudio.google.com`) and claim your monthly Google Developer Program Cloud credits on your linked Google Cloud Billing account.
2. Create an API key in **Google AI Studio → Get API key** (`GEMINI_API_KEY`).
   - *Tip:* Even without `GEMINI_API_KEY`, the chatbot still works using the built-in grounded FAQ fallback.

---

## Step 2: Configure `gcloud` CLI
Install the Google Cloud CLI, then run:
```powershell
gcloud auth login
gcloud config set project YOUR_GCP_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
```

---

## Step 3: Build & Deploy to Cloud Run
From `c:\OWN WEBSITE\business-website`:

```powershell
# Build the container image with Cloud Build using Dockerfile.cloudrun
gcloud builds submit --config=- . <<'EOF'
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args: ['build', '-f', 'Dockerfile.cloudrun', '-t', 'gcr.io/$PROJECT_ID/business-website:latest', '.']
images:
  - 'gcr.io/$PROJECT_ID/business-website:latest'
EOF
```

*(PowerShell alternative without heredoc — build using `cloudbuild.yaml` or `gcloud run deploy` after renaming `Dockerfile.cloudrun` to `Dockerfile` in a deploy branch.)*

Or build and push directly with local Docker:
```powershell
$PROJECT_ID = "YOUR_GCP_PROJECT_ID"
$REGION = "asia-south1" # Mumbai (or use us-central1 for US Always Free egress)

gcloud auth configure-docker "$REGION-docker.pkg.dev"
gcloud artifacts repositories create web-apps --repository-format=docker --location=$REGION

docker build -f Dockerfile.cloudrun -t "$REGION-docker.pkg.dev/$PROJECT_ID/web-apps/business-website:latest" .
docker push "$REGION-docker.pkg.dev/$PROJECT_ID/web-apps/business-website:latest"

gcloud run deploy business-website `
  --image "$REGION-docker.pkg.dev/$PROJECT_ID/web-apps/business-website:latest" `
  --region $REGION `
  --allow-unauthenticated `
  --min-instances 0 `
  --max-instances 3 `
  --memory 512Mi `
  --cpu 1 `
  --set-env-vars "WHATSAPP_NUMBER=917840973494,GEMINI_MODEL=gemini-2.5-flash,GEMINI_API_KEY=YOUR_GEMINI_API_KEY"
```

> **Security Tip:** For production, store `GEMINI_API_KEY` and SMTP passwords in **Google Secret Manager** and pass `--set-secrets="GEMINI_API_KEY=gemini-api-key:latest"` instead of plain `--set-env-vars`.

---

## Step 4: Cost Controls & Persistence Notes
- **`--min-instances 0`** ensures Cloud Run scales to zero when nobody is visiting (\$0 idle cost, and stays inside Cloud Run's Always Free tier of 2M requests/month for small business traffic).
- **`--max-instances 3`** caps unexpected traffic spikes so your bill stays predictable.
- **Persistence note:** Cloud Run containers have an ephemeral `/tmp` filesystem, so configure **SMTP email alerts** (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `NOTIFY_EMAIL`) or connect Firestore/Cloud SQL if you want permanent server-side enquiry storage on Cloud Run.

---

## Step 5: Map a Custom Domain (Optional)
In **Google Cloud Console → Cloud Run → Manage Custom Domains** (or behind **Cloudflare**), map your domain (e.g. `chetanbusinessolutions.in`) to the Cloud Run service with free managed HTTPS.
