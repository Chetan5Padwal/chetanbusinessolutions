#!/usr/bin/env bash
set -euo pipefail

# One-command Ubuntu 22.04/24.04 EC2 setup & deployment script
# Usage (on EC2):
#   cd /var/www/business-website
#   chmod +x deploy/ec2/deploy.sh
#   ./deploy/ec2/deploy.sh

APP_DIR="/var/www/business-website"
BACKEND_DIR="$APP_DIR/backend"
SERVICE_NAME="business-website-api"
NGINX_SITE="/etc/nginx/sites-available/business-website"

echo "==> [1/6] Installing system packages (Nginx, Python venv, curl)..."
sudo apt-get update -y
sudo apt-get install -y nginx python3-venv python3-pip curl

if ! command -v node >/dev/null 2>&1 || [ "$(node -v | sed 's/v//' | cut -d. -f1)" -lt 18 ]; then
  echo "==> Installing Node.js 20 LTS..."
  curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

echo "==> [2/6] Building React + Vite frontend..."
cd "$APP_DIR"
npm ci --no-audit --no-fund || npm install --no-audit --no-fund
npm run build

echo "==> [3/6] Setting up FastAPI virtual environment..."
cd "$BACKEND_DIR"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
mkdir -p "$BACKEND_DIR/data"

if [ ! -f "$BACKEND_DIR/.env" ]; then
  cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
  echo "    Created backend/.env from .env.example (edit it to add SMTP or WhatsApp settings)."
fi

echo "==> [4/6] Installing & starting systemd service ($SERVICE_NAME)..."
sudo cp "$APP_DIR/deploy/ec2/$SERVICE_NAME.service" "/etc/systemd/system/$SERVICE_NAME.service"
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME"
sudo systemctl restart "$SERVICE_NAME"

echo "==> [5/6] Configuring & reloading Nginx..."
sudo cp "$APP_DIR/deploy/ec2/nginx.conf" "$NGINX_SITE"
sudo ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/business-website
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl enable nginx
sudo systemctl reload nginx

echo "==> [6/6] Verifying live health endpoint..."
sleep 2
curl -fsS http://127.0.0.1/api/health
echo ""
echo "Deployment complete! Your site is live on port 80."
