# Adding Cloudflare Protection in Front of AWS EC2

Cloudflare's **Free Plan** protects your EC2 server with DDoS mitigation, Web Application Firewall (WAF), Bot Fight Mode, global CDN caching, and hides your EC2 IP address behind Cloudflare's proxy.

```text
Visitor ──(HTTPS)──► Cloudflare Edge (DDoS + WAF + CDN)
                              │ (Full Strict HTTPS)
                              ▼
                     AWS EC2 Nginx (Port 443)
                       ├── /      ──► React static build
                       └── /api/* ──► FastAPI (127.0.0.1:8000)
```

> **Note:** Cloudflare requires a domain name (it cannot proxy a raw EC2 IP address). Deploy on your EC2 IP first if needed, then follow these steps as soon as you register your domain.

---

## Step 1: Add Your Domain to Cloudflare (Free Plan)
1. Sign up at `https://dash.cloudflare.com` and click **Add a site**.
2. Enter your domain (e.g., `yourdomain.in` or `yourdomain.com`) and choose the **Free** plan.
3. Cloudflare will give you **2 Nameservers** (e.g., `aria.ns.cloudflare.com` and `bob.ns.cloudflare.com`).
4. Log in to your domain registrar (Porkbun, Namecheap, GoDaddy, BigRock, etc.) and replace the default nameservers with Cloudflare's 2 nameservers.

---

## Step 2: Point DNS to Your EC2 Elastic IP (Orange Cloud ON)
In Cloudflare → **DNS → Records**, add:

| Type | Name | Content | Proxy Status |
| :--- | :--- | :--- | :--- |
| `A` | `@` | `<Your EC2 Elastic IP>` | **Proxied (Orange Cloud)** |
| `A` | `www` | `<Your EC2 Elastic IP>` | **Proxied (Orange Cloud)** |

*Keep the **Orange Cloud (Proxied)** enabled so traffic routes through Cloudflare's DDoS/WAF protection and your EC2 IP stays hidden.*

---

## Step 3: Enable Full (Strict) HTTPS with a Free 15-Year Origin Certificate
Using a **Cloudflare Origin Certificate** on EC2 gives end-to-end encryption without needing 90-day Certbot renewals:

1. In Cloudflare → **SSL/TLS → Origin Server → Create Certificate**:
   - Keep defaults (RSA 2048, hostnames `yourdomain.com` and `*.yourdomain.com`, validity 15 years).
   - Copy the **Origin Certificate** and **Private Key**.
2. On your EC2 server, save them safely:
   ```bash
   sudo mkdir -p /etc/ssl/cloudflare
   sudo nano /etc/ssl/cloudflare/origin.crt   # paste Origin Certificate
   sudo nano /etc/ssl/cloudflare/origin.key   # paste Private Key
   sudo chmod 600 /etc/ssl/cloudflare/origin.key
   ```
3. Update `/etc/nginx/sites-available/business-website` to listen on port `443 ssl`:
   ```nginx
   server {
       listen 80;
       listen [::]:80;
       server_name yourdomain.com www.yourdomain.com;
       return 301 https://$host$request_uri;
   }

   server {
       listen 443 ssl http2;
       listen [::]:443 ssl http2;
       server_name yourdomain.com www.yourdomain.com;

       ssl_certificate     /etc/ssl/cloudflare/origin.crt;
       ssl_certificate_key /etc/ssl/cloudflare/origin.key;

       # ...keep the same root, headers, gzip, /api/, /assets/, and / blocks...
   }
   ```
4. Test and reload Nginx:
   ```bash
   sudo nginx -t && sudo systemctl reload nginx
   ```
5. In Cloudflare → **SSL/TLS → Overview**, set encryption mode to **Full (strict)**.
6. In Cloudflare → **SSL/TLS → Edge Certificates**, enable **Always Use HTTPS** and **Automatic HTTPS Rewrites**.

---

## Step 4: Turn On Free Cloudflare Security Protections
- **Security → Bots**: Enable **Bot Fight Mode** (blocks automated scrapers and form spam).
- **Security → WAF → Rate limiting rules** *(1 free rule included)*:
  - Protect `/api/*` (e.g., if URI Path starts with `/api/`, limit to 10 requests per 10 seconds -> Block).
  - Our Nginx config (`nginx.conf`) also enforces server-side rate limiting (`10 req/min` + burst `5`) as a second layer.
- **Caching → Cache Rules** *(optional)*:
  - Add a rule to **Bypass cache** when URI Path starts with `/api/` so FastAPI responses are never cached.

---

## Step 5 (Recommended): Lock EC2 Firewall to Cloudflare IPs Only
To ensure attackers cannot bypass Cloudflare by hitting your EC2 IP directly:
1. In AWS Console → **EC2 → Security Groups** for your instance:
   - Keep **SSH (22)** restricted to **My IP**.
   - Replace `0.0.0.0/0` on **HTTP (80)** and **HTTPS (443)** with Cloudflare's official IPv4 ranges from `https://www.cloudflare.com/ips-v4/`.
2. Update `CORS_ORIGINS` in `/var/www/business-website/backend/.env` to your real HTTPS domain (`https://yourdomain.com,https://www.yourdomain.com`) and run:
   ```bash
   sudo systemctl restart business-website-api
   ```
