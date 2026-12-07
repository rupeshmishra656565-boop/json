#!/usr/bin/env bash
# DEV ONLY starter for the Google Cloud JSON extractor.
# For the live site, follow DEPLOY-PRODUCTION.md instead — do not use
# this script in production.
# Starts the FastAPI backend (port 8000) and the Next.js frontend (port 3000).
# Stop everything with Ctrl-C.
set -e
cd "$(dirname "$0")"

# --- backend/.env -----------------------------------------------------------
if [ ! -f backend/.env ]; then
  echo "Creating backend/.env from .env.example..."
  cp backend/.env.example backend/.env
  # Fill in a random session secret so there is one less thing to do by hand.
  python3 -c "
import re, secrets
p = 'backend/.env'
s = open(p).read()
s = re.sub(r'^SESSION_SECRET=.*$', 'SESSION_SECRET=' + secrets.token_hex(32), s, flags=re.M)
open(p, 'w').write(s)
"
  echo ""
  echo "  backend/.env is ready except for two values you must fill in:"
  echo "    GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET"
  echo "  See GET-OAUTH-CREDENTIALS.md for the 5-minute steps."
  echo "  Then run ./start.sh again."
  exit 1
fi

# Fail fast with a clear message if the two Google values are still empty.
if ! grep -qE '^GOOGLE_CLIENT_ID=.+' backend/.env || ! grep -qE '^GOOGLE_CLIENT_SECRET=.+' backend/.env; then
  echo "backend/.env is missing GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET."
  echo "See GET-OAUTH-CREDENTIALS.md for the 5-minute steps, then run ./start.sh again."
  exit 1
fi

# --- backend ----------------------------------------------------------------
# Use a project venv: system pip is externally-managed on most machines,
# so plain `pip install` fails. The venv is created once and reused.
if [ ! -x backend/.venv/bin/uvicorn ]; then
  echo "First run: creating backend/.venv and installing dependencies..."
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q -r backend/requirements.txt
fi

echo "Starting backend on http://localhost:8000 ..."
(cd backend && .venv/bin/uvicorn main:app --port 8000) &
BACKEND_PID=$!

# --- frontend ---------------------------------------------------------------
echo "Starting frontend on http://localhost:3000 ..."
(cd frontend-next && (npm install --silent >/dev/null 2>&1 || true) && npm run dev) &
FRONTEND_PID=$!

trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; wait 2>/dev/null; echo "Stopped."' INT TERM
echo ""
echo "Open http://localhost:3000  (Ctrl-C stops both)"
wait
