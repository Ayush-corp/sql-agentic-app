#!/usr/bin/env bash
set -euo pipefail

export APP_ENV="${APP_ENV:-production}"
export APP_MODE="${APP_MODE:-local}"
export AWS_REGION="${AWS_REGION:-ap-south-1}"
export DATABASE_URL="${DATABASE_URL:-sqlite:////app/data/demo.db}"
export BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:8000}"
export PUBLIC_BACKEND_LABEL="${PUBLIC_BACKEND_LABEL:-Internal FastAPI backend in the same Lightsail container}"
export BACKEND_ROOT_PATH="${BACKEND_ROOT_PATH:-/backend}"
export BEDROCK_MODEL_ID="${BEDROCK_MODEL_ID:-amazon.nova-micro-v1:0}"
export SEED_SQLITE_ON_START="${SEED_SQLITE_ON_START:-true}"

mkdir -p /app/data

echo "[startup] SQL Analyst Agent single-container boot"
echo "[startup] public proxy: Nginx on 0.0.0.0:8501"
echo "[startup] public frontend: / -> Streamlit on 127.0.0.1:8502"
echo "[startup] public backend: /backend -> FastAPI on 127.0.0.1:8000"
echo "[startup] internal backend: FastAPI on 127.0.0.1:8000"
echo "[startup] app mode: $APP_MODE"
echo "[startup] database url: $DATABASE_URL"
echo "[startup] seed sqlite on start: $SEED_SQLITE_ON_START"

if [[ "$DATABASE_URL" == "sqlite:////app/data/demo.db" && "$SEED_SQLITE_ON_START" == "true" ]]; then
  echo "[startup] seeding SQLite demo database with current schema"
  python database/seed_local.py
fi

echo "[startup] starting FastAPI backend"
python -m uvicorn app.backend.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

echo "[startup] starting Streamlit frontend"
streamlit run app/frontend/streamlit_app.py \
  --server.port 8502 \
  --server.address 127.0.0.1 \
  --server.headless true &
FRONTEND_PID=$!

echo "[startup] starting Nginx public reverse proxy"
nginx -g "daemon off;" &
NGINX_PID=$!

echo "[startup] ready: public / -> Streamlit, public /backend -> FastAPI"

trap 'kill "$BACKEND_PID" "$FRONTEND_PID" "$NGINX_PID"' EXIT
wait -n "$BACKEND_PID" "$FRONTEND_PID" "$NGINX_PID"
