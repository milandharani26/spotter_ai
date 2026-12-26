#!/usr/bin/env bash
# Runs the API and the web app side by side; Ctrl-C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."

cleanup() { kill 0 2>/dev/null || true; }
trap cleanup EXIT INT TERM

(cd backend && .venv/bin/python manage.py migrate --verbosity 0 \
  && .venv/bin/python manage.py createcachetable \
  && exec .venv/bin/python manage.py runserver 127.0.0.1:8000) &
(cd frontend && exec npm run dev -- --port 5173 --strictPort) &

echo "API  → http://127.0.0.1:8000/api/health"
echo "App  → http://localhost:5173"
wait
