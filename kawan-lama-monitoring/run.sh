#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Load .env (skip comments and blank lines)
export $(grep -v '^#' .env | grep -v '^$' | xargs)

# One-time setup (run manually before first launch):
#   python -m venv .venv
#   source .venv/bin/activate          # or .venv\Scripts\activate on Windows
#   pip install -r api/requirements.txt -r collector/requirements.txt
#   psql "$DATABASE_URL" -f db/schema.sql
#   python db/seed.py
#
# Retention cron (daily):
#   psql "$DATABASE_URL" -c "SELECT efactory.purge_old();"

source .venv/bin/activate

# API
uvicorn api.main:app --host "$API_HOST" --port "$API_PORT" &   API=$!

# Collector — one process, one DB pool; dummy/real per machine via COLLECTOR_* in .env
python -m collector &                                           COL=$!

# Frontend (build once, then preview; use `npm run dev` during development)
( cd frontend && npm run build && npm run preview -- --host --port 5173 ) & FE=$!

trap "kill $API $COL $FE 2>/dev/null || true" EXIT
wait
