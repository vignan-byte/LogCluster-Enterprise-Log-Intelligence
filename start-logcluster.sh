#!/usr/bin/env bash
# ==============================================================================
# LogCluster V4.0 Enterprise Platform — Unified Launch Script (POSIX Bash)
# ==============================================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "================================================================="
echo "  LogCluster V4.0 — Enterprise Log Intelligence Platform"
echo "================================================================="

# 1. Verify Prerequisites
echo -e "\n[1/5] Verifying System Prerequisites..."
command -v python3 >/dev/null 2>&1 || { echo "Python3 is required but not installed."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Node.js is required but not installed."; exit 1; }

echo "  Python: $(python3 --version)"
echo "  Node.js: $(node --version)"

# 2. Database Migrations
echo -e "\n[2/5] Applying Database Migrations..."
cd "$SCRIPT_DIR/backend"
python3 -m alembic upgrade head
echo "  Database schema up to date."

# Cleanup handler on exit
cleanup() {
  echo -e "\nShutting down LogCluster services..."
  if [ -n "$WORKER_PID" ]; then kill "$WORKER_PID" 2>/dev/null || true; fi
  if [ -n "$BACKEND_PID" ]; then kill "$BACKEND_PID" 2>/dev/null || true; fi
  echo "All services stopped."
}
trap cleanup EXIT INT TERM

# 3. Launch Background Worker
echo -e "\n[3/5] Starting Background Processing Worker..."
python3 -m app.worker &
WORKER_PID=$!
echo "  Worker running with PID $WORKER_PID"

# 4. Launch FastAPI Server
echo -e "\n[4/5] Starting FastAPI Backend on http://127.0.0.1:8000..."
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!
echo "  Backend running with PID $BACKEND_PID"

# 5. Launch Frontend
echo -e "\n[5/5] Starting React / Vite Frontend..."
echo "  Frontend Dashboard : http://localhost:5173"
echo "  API Docs           : http://127.0.0.1:8000/api/v1/docs"
echo "  Readiness Probe    : http://127.0.0.1:8000/api/v1/ready"

cd "$SCRIPT_DIR/frontend"
npm run dev
