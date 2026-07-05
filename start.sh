#!/usr/bin/env bash
#
# Start the SatyaCheck backend (FastAPI) and frontend (Vite) together.
# Ctrl+C stops both. Run from anywhere:  ./start.sh   (or:  bash start.sh)
#
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/venv-linux"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
BACKEND_PORT="${BACKEND_PORT:-8000}"

cleanup() {
  trap - INT TERM EXIT
  echo
  echo "▶ Stopping SatyaCheck..."
  # Kill every process in this script's process group (backend, frontend, children).
  kill -- -$$ 2>/dev/null || true
}
trap cleanup INT TERM EXIT

# --- Pre-flight checks -------------------------------------------------------
if [ ! -x "$VENV/bin/python" ]; then
  echo "✖ Python venv not found at: $VENV"
  echo "  Create it and install deps:"
  echo "    python3 -m venv venv-linux && ./venv-linux/bin/pip install -r requirements.txt"
  exit 1
fi

if ! "$VENV/bin/python" -c "import uvicorn" 2>/dev/null; then
  echo "✖ Backend dependencies are not installed in the venv."
  echo "  Run:  ./venv-linux/bin/pip install -r requirements.txt"
  exit 1
fi

if [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "ℹ Installing frontend dependencies (first run)..."
  ( cd "$ROOT/frontend" && npm install ) || { echo "✖ npm install failed"; exit 1; }
fi

# --- Launch ------------------------------------------------------------------
echo "▶ Backend  → http://$BACKEND_HOST:$BACKEND_PORT  (API docs at /docs)"
echo "▶ Frontend → http://localhost:5173"
echo "  Press Ctrl+C to stop both."
echo

(
  cd "$ROOT/backend"
  exec "$VENV/bin/python" -m uvicorn main:app --reload --host "$BACKEND_HOST" --port "$BACKEND_PORT"
) &

(
  cd "$ROOT/frontend"
  exec npm run dev
) &

wait
