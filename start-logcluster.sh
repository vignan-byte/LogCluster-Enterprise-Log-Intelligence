#!/usr/bin/env bash
# ==============================================================================
# LogCluster V6.1.0 Production Reliability Release — Unified Launch Script (POSIX Bash)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -x "$SCRIPT_DIR/backend/.venv/bin/python" ]; then
  PYTHON_BIN="$SCRIPT_DIR/backend/.venv/bin/python"
elif [ -x "$SCRIPT_DIR/backend/venv/bin/python" ]; then
  PYTHON_BIN="$SCRIPT_DIR/backend/venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  echo "Python 3.10+ is required but not installed."
  exit 1
fi

command -v node >/dev/null 2>&1 || { echo "Node.js is required but not installed."; exit 1; }

echo "================================================================="
echo "  LogCluster V6.1.0 — Enterprise Log Intelligence Platform"
echo "  Observe. Detect. Understand. Investigate. Verify."
echo "================================================================="

echo -e "\n[1/5] Verifying System Prerequisites..."
echo "  Python ($PYTHON_BIN): $($PYTHON_BIN --version)"
echo "  Node.js: $(node --version)"

echo -e "\n[2/5] Applying Database Migrations..."
cd "$SCRIPT_DIR/backend"
"$PYTHON_BIN" -m alembic upgrade head
echo "  Database schema up to date."

cleanup() {
  echo -e "\nShutting down LogCluster services..."
  if [ -n "$WORKER_PID" ]; then kill "$WORKER_PID" 2>/dev/null || true; fi
  if [ -n "$BACKEND_PID" ]; then kill "$BACKEND_PID" 2>/dev/null || true; fi
  echo "All services stopped."
}
trap cleanup EXIT INT TERM

echo -e "\n[3/5] Starting Background Processing Worker..."
"$PYTHON_BIN" -m app.worker &
WORKER_PID=$!
echo "  Worker running with PID $WORKER_PID"

echo -e "\n[4/5] Starting FastAPI Backend on http://127.0.0.1:8000..."
"$PYTHON_BIN" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!
echo "  Backend running with PID $BACKEND_PID"

echo -e "\n[5/5] Starting React / Vite Frontend..."
echo "  Frontend Dashboard : http://localhost:5173"
echo "  API Docs           : http://127.0.0.1:8000/api/v1/docs"
echo "  System Diagnostics : http://127.0.0.1:8000/api/v1/system/info"

cd "$SCRIPT_DIR/frontend"
npm run dev -- --strictPort
