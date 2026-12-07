#!/usr/bin/env bash
set -euo pipefail

export PORT="${PORT:-8080}"
envsubst '${PORT}' < /etc/nginx/templates/business-website.conf.template > /etc/nginx/conf.d/default.conf

# Start FastAPI on internal loopback port 8000
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 &
UVICORN_PID=$!

# Start Nginx in foreground on Cloud Run's $PORT
nginx -g "daemon off;" &
NGINX_PID=$!

cleanup() {
  kill -TERM "$UVICORN_PID" "$NGINX_PID" 2>/dev/null || true
}
trap cleanup SIGTERM SIGINT

wait -n "$UVICORN_PID" "$NGINX_PID"
cleanup
wait || true
