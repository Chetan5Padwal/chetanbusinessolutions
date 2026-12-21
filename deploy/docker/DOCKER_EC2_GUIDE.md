# Chetan Business Solutions — Docker & AWS EC2 Production Guide

**Deployment Target:** Single AWS EC2 Ubuntu server (`3.111.135.117`, `/opt/business-website`) managed with **Docker Compose** behind the shared **Caddy** reverse proxy (`medical_store_caddy`) on private Docker network `web_proxy`. *(Not Amazon ECS — Compose is intentionally used for single-host EC2 management.)*

---

## 1. Architecture & Stack Alignment

| Layer | Implemented in `business-website` | Notes |
|---|---|---|
| **Frontend** | React 19 + Vite 6 (`dist/`) served by `nginxinc/nginx-unprivileged:1.27-alpine` | Multi-stage Docker build, non-root UID `101`, internal port `8080` |
| **Backend** | FastAPI + Uvicorn on `python:3.12-slim` | Non-root UID `1000` (`appuser`), production-only deps, internal port `8000` |
| **Reverse Proxy & TLS** | Caddy (`medical_store_caddy`) on shared private network `web_proxy` | Automatic Let's Encrypt HTTPS, HTTP→HTTPS redirect, security headers |
| **Persistence** | Host bind mount `./backend/data:/app/data` (JSONL logs) + Google Sheets Apps Script sync | Backed up externally in Google Sheets and on EC2 disk |
| **PostgreSQL / AWS S3 / Razorpay** | **Not used** by `chetanbusinessolutions.in` | This site is a business/enquiry portal (payments removed). For future e-commerce clients, add Amazon RDS (PostgreSQL), private S3 bucket with EC2 IAM role, and Razorpay server-side signature verification. |

---

## 2. Explanation of Every Configuration File

### A. Frontend Dockerfile (`Dockerfile.frontend`)
1. `FROM node:20-alpine AS builder` — Lightweight Alpine Node.js image used only at build time (discarded from final image).
2. `COPY package.json package-lock.json ./` + `RUN npm ci --no-audit --no-fund` — Copies lockfile before source code so Docker caches `node_modules` across source-only edits.
3. `COPY index.html vite.config.js ./`, `COPY public ./public`, `COPY src ./src`, `RUN npm run build` — Compiles the Vite React bundle into `/app/dist`.
4. `FROM nginxinc/nginx-unprivileged:1.27-alpine` — Official non-root Nginx runtime (UID `101`), listening on unprivileged port `8080`.
5. `COPY --chown=nginx:nginx ...` — Places hardened Nginx SPA config (`deploy/docker/frontend.nginx.conf`) and built `/app/dist` assets with correct non-root ownership.
6. `USER nginx` + `EXPOSE 8080` — Enforces non-root execution and documents internal port `8080`.
7. `HEALTHCHECK ... /healthz` — Confirms Nginx responds `200 ok` on `127.0.0.1:8080/healthz` every 30s.

### B. Backend Dockerfile (`backend/Dockerfile`)
1. `FROM python:3.12-slim` — Minimal maintained Debian-slim Python 3.12 base image.
2. `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 ...` — Prevents `.pyc` clutter, ensures immediate stdout/stderr Docker logs, and disables pip cache bloat.
3. `groupadd --gid 1000 appuser && useradd --uid 1000 ...` — Creates non-root user `appuser` (UID `1000` matches EC2's `ubuntu` user so `./backend/data:/app/data` remains cleanly writable).
4. `COPY requirements.txt .` + `RUN pip install --no-cache-dir -r requirements.txt` — Installs **only** production runtime dependencies (`pytest` lives in `requirements-dev.txt`).
5. `COPY --chown=appuser:appuser app ./app` + `mkdir -p /app/data` — Copies FastAPI app source with non-root ownership. `.env`, `.venv`, `tests/`, and `data/` are blocked by `backend/.dockerignore`.
6. `USER appuser` + `EXPOSE 8000` — Enforces non-root execution on internal port `8000`.
7. `HEALTHCHECK ... /api/health` — Polls FastAPI's `/api/health` every 30s (checked by Compose `depends_on: condition: service_healthy`).
8. `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]` — Runs 2 Uvicorn workers honoring Caddy proxy headers.

### C. Build Context Exclusions (`.dockerignore` & `backend/.dockerignore`)
* **Root `.dockerignore`**: Excludes `.git`, `node_modules`, `dist`, `backend`, `.env*`, `*.pem`, `*.tar.gz`, and PDFs so only frontend build inputs enter the build context.
* **`backend/.dockerignore`**: Excludes `.venv`, `.env*`, `data/`, `tests/`, `scripts/`, `*.pem`, and `__pycache__` so secrets and test artifacts can never leak into the backend image.

### D. Docker Compose (`docker-compose.yml`)
* **`image: ...:${IMAGE_TAG:-latest}`**: Supports version-tagged builds for clean, instant rollbacks.
* **`expose` (no `ports`)**: Keeps `8000` and `8080` strictly inside private Docker network `web_proxy` — never exposed publicly on EC2.
* **`read_only: true` + `tmpfs` + `cap_drop: [ALL]` + `no-new-privileges:true`**: Hardens both containers against filesystem tampering and privilege escalation; only `/app/data` (bind mount) and small `tmpfs` scratch paths are writable.
* **`restart: unless-stopped`**: Automatically recovers containers after crashes or EC2 reboots.
* **`logging` (`json-file`, `max-size: 10m`, `max-file: 3`)**: Prevents container logs from filling the EC2 root volume.
* **`depends_on: condition: service_healthy`**: Starts frontend only once backend `/api/health` passes.

### E. Reverse Proxy (`deploy/docker/business.caddy`)
* **`chetanbusinessolutions.in`**: Terminates HTTPS via Let's Encrypt automatically and redirects HTTP (`80`) → HTTPS (`443`).
* **`www.chetanbusinessolutions.in`**: Permanent 301 redirect to `https://chetanbusinessolutions.in{uri}`.
* **`@business_backend` (`path /api/*`)**: Proxies API calls to `business_website_backend:8000` forwarding `X-Real-IP` and `CF-Connecting-IP`.
* **Default `handle`**: Proxies all SPA routes to `business_website_frontend:8080`.
* **Security headers**: Sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, strips `Server`. `Strict-Transport-Security` (HSTS) is commented and should only be uncommented once HTTPS is verified on all covered hostnames/subdomains.

---

## 3. Environment Variables & Secret Classification

See `backend/.env.example` for the full placeholder template.

| Variable | Classification | Purpose |
|---|---|---|
| `APP_NAME`, `CORS_ORIGINS`, `DATA_DIR` | Non-Secret | App metadata, allowed origins, persistent JSONL path |
| `WHATSAPP_NUMBER`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_API_VERSION`, `WHATSAPP_AUTO_REPLY_TEXT`, `WHATSAPP_REPLY_COOLDOWN_SECONDS`, `WHATSAPP_ENQUIRY_TEMPLATE_NAME`, `WHATSAPP_ENQUIRY_TEMPLATE_LANG` | Non-Secret | Public WhatsApp number & Meta Cloud API settings |
| `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET` | **SECRET** | Meta Cloud API auth & webhook HMAC signature verification |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_SSL`, `SMTP_TIMEOUT`, `SMTP_USER`, `NOTIFY_EMAIL`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SEND_CUSTOMER_EMAIL_ACK` | Non-Secret | Gmail SMTP transport & sender/recipient settings |
| `SMTP_PASSWORD` | **SECRET** | 16-char Google App Password |
| `GOOGLE_SHEETS_WEBHOOK_URL`, `GOOGLE_SHEETS_TIMEOUT` | Non-Secret | Google Apps Script Web App endpoint |
| `GOOGLE_SHEETS_WEBHOOK_SECRET` | **SECRET** | Shared webhook secret verified by Apps Script `doPost()` |
| `GEMINI_MODEL`, `CHAT_RATE_LIMIT_PER_MIN` | Non-Secret | AI chat model & rate limit |
| `GEMINI_API_KEY` | **SECRET** | Optional Gemini API key |

### Recommended AWS Secret Management (Production Upgrade)
On EC2, keep `backend/.env` at `chmod 600` (owner `ubuntu` only) — or upgrade to **AWS Systems Manager Parameter Store (SecureString)** / **AWS Secrets Manager** using an EC2 Instance IAM Role with least-privilege `ssm:GetParametersByPath` (or `secretsmanager:GetSecretValue`) permission so secrets are pulled dynamically at deploy time instead of stored long-term on disk:
```bash
# Example: fetch secrets from SSM Parameter Store into a chmod-600 runtime env file
aws ssm get-parameters-by-path \
  --path "/chetan-business-solutions/prod/" \
  --with-decryption \
  --query "Parameters[*].[Name,Value]" --output text \
  | awk -F'\t' '{sub(".*/","",$1); print $1"="$2}' > /opt/business-website/backend/.env
chmod 600 /opt/business-website/backend/.env
```

---

## 4. Step-by-Step Build, Tag, Deploy & Verification (EC2 + Docker Compose)

> **Production Safety Rule:** Never deploy, overwrite Caddy config, or restart services on EC2 without explicit approval. Always verify locally first.

### Step 1: Local Pre-Deploy Checks
```powershell
# Backend unit tests
Set-Location backend
.\.venv\Scripts\pytest.exe -v

# Frontend production build check
Set-Location ..
npm.cmd run build
```

### Step 2: Tag Previous Running Images on EC2 (for Instant Rollback)
```bash
cd /opt/business-website
docker tag business-website-backend:latest business-website-backend:rollback 2>/dev/null || true
docker tag business-website-frontend:latest business-website-frontend:rollback 2>/dev/null || true
```

### Step 3: Build & Deploy Tagged Release (Zero Disruption to Co-Hosted Sites)
```bash
cd /opt/business-website
chmod 600 backend/.env

# Ensure host data dir matches non-root container UID 1000 (ubuntu)
mkdir -p backend/data
chown -R 1000:1000 backend/data

# Build and recreate ONLY business-website services (never touches medical_store_caddy or medical store containers)
export IMAGE_TAG="v$(date +%Y%m%d-%H%M)"
docker compose build
docker tag "business-website-backend:${IMAGE_TAG}" business-website-backend:latest
docker tag "business-website-frontend:${IMAGE_TAG}" business-website-frontend:latest
docker compose up -d --remove-orphans
```
* **Expected Downtime:** ~2–5 seconds during container swap for `chetanbusinessolutions.in` only. Co-hosted sites (`medical_store_caddy` and medical store services) experience **0 seconds** downtime.

### Step 4: Update Caddy Upstream Port (One-Time When Switching Frontend 80 → 8080)
When upgrading from root Nginx (`:80`) to unprivileged Nginx (`:8080`), update the Caddy route for `business_website_frontend:80` → `business_website_frontend:8080`, validate Caddy config **before** reloading, then reload gracefully (zero dropped connections):
```bash
# Validate syntax first
docker exec medical_store_caddy caddy validate --config /etc/caddy/Caddyfile

# Zero-downtime reload
docker exec medical_store_caddy caddy reload --config /etc/caddy/Caddyfile
```

### Step 5: Verify Live Health, Non-Root Execution & Public HTTPS
```bash
# 1. Confirm both containers are healthy
docker compose ps

# 2. Verify non-root execution inside both containers
docker exec business_website_backend id
docker exec business_website_frontend id

# 3. Verify internal health endpoints through Caddy network (not public ports)
docker exec medical_store_caddy wget -qO- http://business_website_backend:8000/api/health
docker exec medical_store_caddy wget -qO- http://business_website_frontend:8080/healthz

# 4. Verify external HTTPS & HTTP->HTTPS redirect
curl -sI http://chetanbusinessolutions.in | head -n 5
curl -sI https://chetanbusinessolutions.in/api/health
```

---

## 5. Rollback Procedure

If any health check or smoke test fails after deployment:
```bash
cd /opt/business-website

# Roll back to the pre-deploy tagged images
IMAGE_TAG=rollback docker compose up -d --no-build

# If Caddyfile was changed, restore previous Caddyfile backup and reload:
# cp /path/to/Caddyfile.bak /path/to/Caddyfile
# docker exec medical_store_caddy caddy reload --config /etc/caddy/Caddyfile

# Verify restored services
docker compose ps
docker exec medical_store_caddy wget -qO- http://business_website_backend:8000/api/health
```

---

## 6. Persistence, Backup & Tenant Isolation

* **Persistent Data:** `./backend/data/enquiries.jsonl` and `./backend/data/utr_submissions.jsonl` (bind-mounted into `/app/data`), plus real-time external replication to Google Sheets.
* **Backup Strategy:**
  ```bash
  # Snapshot persistent JSONL data with timestamp
  tar -czf /home/ubuntu/backups/cbs-data-$(date +%Y%m%d).tar.gz -C /opt/business-website/backend data
  ```
* **Multi-Site Isolation on Shared EC2:** `business-website` runs in its own Compose project (`/opt/business-website`), separate container names, separate `./backend/data` volume, and separate `backend/.env` — completely isolated from co-hosted medical store services. If multi-tenant database tables are introduced in a future client portal, enforce tenant-scoped authorization and `WHERE tenant_id = ...` filtering on every API query (never rely on domain routing alone).

---

## 7. Security Checklist

- [x] Separate Dockerfiles for frontend (multi-stage Vite → Nginx) and backend (`python:3.12-slim`)
- [x] Non-root execution in both containers (`nginx` UID `101`, `appuser` UID `1000`)
- [x] `.dockerignore` in both root and `backend/` blocking `.env*`, `*.pem`, `.venv`, `node_modules`, `.git`, `data/`
- [x] Production-only Python dependencies in `backend/requirements.txt` (`pytest` isolated in `requirements-dev.txt`)
- [x] `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true` in `docker-compose.yml`
- [x] Zero internal application ports published to host (`8000` and `8080` reachable only on private `web_proxy` network)
- [x] AWS Security Group restricts SSH (`22`) to admin IPv4 `/32` only; public inbound limited to `80`/`443`
- [x] Secrets excluded from Git (`.gitignore`) and Docker images (`.dockerignore`), `chmod 600 backend/.env` on EC2
- [x] Health checks and Docker log rotation (`10m × 3`) configured on both services
- [x] Valid Let's Encrypt HTTPS + HTTP→HTTPS redirect; HSTS enabled only after verifying all covered hostnames

---

## 8. Troubleshooting Guide

| Symptom | Diagnostic Command | Fix |
|---|---|---|
| Backend container unhealthy or crash-looping | `docker logs --tail 100 business_website_backend` | Check missing/malformed variable in `backend/.env` or permission on `./backend/data` (`chown -R 1000:1000 backend/data`). |
| Frontend returns `502 Bad Gateway` via Caddy | `docker ps` & `docker exec medical_store_caddy wget -qO- http://business_website_frontend:8080/healthz` | Verify Caddy proxies to port `8080` (not `80`) and both containers are attached to `web_proxy`. |
| Read-only filesystem write error in Nginx | `docker logs --tail 50 business_website_frontend` | Confirm `tmpfs` mounts `/tmp` and `/var/cache/nginx` with `mode=1777` in `docker-compose.yml`. |
| SSH to EC2 times out (`port 22`) | Check current public IPv4 (`curl -4 ifconfig.me`) | Update AWS EC2 Security Group `sg-081154e6668ad6ead` SSH inbound rule to your current IPv4 `/32` (not IPv6). |
| Enquiry email or Sheet sync fails | `docker exec business_website_backend python -m app.verify_sheets` | Verify `SMTP_PASSWORD` / `GOOGLE_SHEETS_WEBHOOK_URL` in `backend/.env` and recreate backend (`docker compose up -d --force-recreate business_website_backend`). |
