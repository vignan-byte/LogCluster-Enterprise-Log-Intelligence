# PowerShell Development Launch Script for LogCluster
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   Starting LogCluster Enterprise Platform Services       " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Start FastAPI Backend in new window
Write-Host "[1/2] Launching FastAPI Backend on http://localhost:8000..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd LogCluster\backend; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

# 2. Start React Vite Frontend
Write-Host "[2/2] Launching Vite Frontend on http://localhost:5173..." -ForegroundColor Green
Set-Location LogCluster\frontend
npm run dev
