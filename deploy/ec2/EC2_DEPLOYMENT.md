# Deploying to AWS EC2 (Ubuntu + Nginx + FastAPI)

This guide deploys both the **React + Vite frontend** and **FastAPI backend** onto a single AWS EC2 Ubuntu instance behind **Nginx** and **systemd**.

```text
Internet (Port 80 / 443)
        │
     [Nginx]
     ├── /       ──► React production build (/var/www/business-website/dist)
     └── /api/*  ──► FastAPI / Uvicorn (127.0.0.1:8000, managed by systemd)
```

---

## Step 1: Personalize Your Config First
Before uploading, update your real business details in `src/config/siteConfig.js`:
- `company.name`, `company.location`, `company.domain`
- `contact.phone`, `contact.email`, `contact.whatsappDisplay`, `contact.whatsappNumber` (e.g. `'919876543210'`)
- `payments.upi.upiId`, `payments.upi.payeeName`, `payments.bankTransfer`, and optional `public/upi-qr.png`

---

## Step 2: Launch an EC2 Instance (AWS Console)
1. Go to **AWS EC2 → Launch Instance**.
2. **AMI**: Ubuntu Server 24.04 LTS (or 22.04 LTS) — Free Tier eligible.
3. **Instance type**: `t2.micro` or `t3.micro` (1 vCPU, 1 GB RAM is plenty).
4. **Key pair**: Create or choose a `.pem` key pair (save it safely on your PC).
5. **Security Group (Firewall)** — allow only:
   - **SSH (22)**: My IP
   - **HTTP (80)**: Anywhere (`0.0.0.0/0`)
   - **HTTPS (443)**: Anywhere (`0.0.0.0/0`)
   - *(Keep port 8000 closed — Nginx talks to FastAPI over localhost only.)*
6. Launch the instance and copy its **Public IPv4 address**.

---

## Step 3: Upload the Project to EC2

### Option A — Via `scp` from Windows PowerShell (no Git repo needed)
First, SSH in once and create `/var/www/business-website`:
```powershell
ssh -i "C:\path\to\your-key.pem" ubuntu@<EC2_PUBLIC_IP> "sudo mkdir -p /var/www/business-website && sudo chown -R ubuntu:ubuntu /var/www/business-website"
```

Then copy your project files (excluding `node_modules`, `dist`, and local `.venv`):
```powershell
cd "c:\OWN WEBSITE\business-website"
tar --exclude=node_modules --exclude=dist --exclude=backend/.venv --exclude=backend/data -czf site.tar.gz .
scp -i "C:\path\to\your-key.pem" site.tar.gz ubuntu@<EC2_PUBLIC_IP>:/var/www/business-website/
Remove-Item site.tar.gz
```

SSH into EC2 and extract:
```bash
ssh -i "C:\path\to\your-key.pem" ubuntu@<EC2_PUBLIC_IP>
cd /var/www/business-website
tar -xzf site.tar.gz && rm site.tar.gz
```

### Option B — Via Git (Recommended for easy future updates)
Push `business-website` to GitHub, then on EC2:
```bash
sudo mkdir -p /var/www/business-website
sudo chown -R ubuntu:ubuntu /var/www/business-website
git clone <YOUR_REPO_URL> /var/www/business-website
```

---

## Step 4: Run the Deployment Script on EC2
```bash
cd /var/www/business-website
sed -i 's/\r$//' deploy/ec2/deploy.sh
chmod +x deploy/ec2/deploy.sh
./deploy/ec2/deploy.sh
```

Visit `http://<EC2_PUBLIC_IP>` in your browser!
- Frontend: `http://<EC2_PUBLIC_IP>/`
- FastAPI health check: `http://<EC2_PUBLIC_IP>/api/health`

---

## Step 5: Configure Backend Environment (Optional SMTP & WhatsApp)
Edit `/var/www/business-website/backend/.env` on EC2:
```bash
nano /var/www/business-website/backend/.env
```
Add your `CORS_ORIGINS` (your domain), optional `WHATSAPP_NUMBER`, and optional SMTP settings, then restart FastAPI:
```bash
sudo systemctl restart business-website-api
```

---

## Step 6: Point Your Domain & Enable Free HTTPS (Let's Encrypt)
1. In your domain DNS settings, create an **A Record** pointing `@` (and `www`) to `<EC2_PUBLIC_IP>`.
2. Update `server_name` in `/etc/nginx/sites-available/business-website`:
   ```bash
   sudo sed -i 's/server_name _;/server_name yourdomain.com www.yourdomain.com;/' /etc/nginx/sites-available/business-website
   sudo nginx -t && sudo systemctl reload nginx
   ```
3. Install Certbot and issue a free auto-renewing SSL certificate:
   ```bash
   sudo apt-get install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
   ```

---

## Useful EC2 Maintenance Commands
- **Check FastAPI status & logs**:
  ```bash
  sudo systemctl status business-website-api
  sudo journalctl -u business-website-api -n 50 --no-pager
  ```
- **View logged enquiries & UTR submissions**:
  ```bash
  cat /var/www/business-website/backend/data/enquiries.jsonl
  cat /var/www/business-website/backend/data/utr_submissions.jsonl
  ```
- **Redeploy after updates**:
  ```bash
  cd /var/www/business-website && ./deploy/ec2/deploy.sh
  ```
