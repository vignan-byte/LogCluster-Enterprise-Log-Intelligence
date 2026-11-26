#!/bin/bash
echo "Starting LogCluster Enterprise Platform..."

# Start backend in background
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload &
BACKEND_PID=$!
echo "Backend running on http://127.0.0.1:8000 (PID: $BACKEND_PID)"

# Start frontend
cd ../frontend
npm run dev
