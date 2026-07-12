#!/usr/bin/env bash
set -euo pipefail

export APP_MODE=local
export APP_ENV=local
export DATABASE_URL="${DATABASE_URL:-sqlite:///./data/demo.db}"
export BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"

python database/seed_local.py

echo "frontend: http://localhost:8501"
echo "backend: http://localhost:8000"

python -m uvicorn app.backend.main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

streamlit run app/frontend/streamlit_app.py --server.port 8501 --server.address 0.0.0.0 &
FRONTEND_PID=$!

trap 'kill "$BACKEND_PID" "$FRONTEND_PID"' EXIT
wait
