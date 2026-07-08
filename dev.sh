#!/usr/bin/env bash
# One command to run the whole thing locally: backend (:8000) + frontend (:5173).
# First run sets up the Python venv and installs npm deps.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

# --- backend ---
cd "$ROOT/backend"
[ -d .venv ] || python3 -m venv .venv
./.venv/bin/pip install -q -r requirements.txt
./.venv/bin/python -m uvicorn app.main:app --port 8000 &
BACKEND_PID=$!
trap "kill $BACKEND_PID 2>/dev/null" EXIT

# --- frontend ---
cd "$ROOT/frontend"
[ -d node_modules ] || npm install
npm run dev
