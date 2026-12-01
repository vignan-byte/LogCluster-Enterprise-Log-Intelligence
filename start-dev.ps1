# PowerShell Development Launch Script for LogCluster V6.1.0
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   Starting LogCluster V6.1.0 Enterprise Dev Services     " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$backendDir = Join-Path $PSScriptRoot "backend"
$frontendDir = Join-Path $PSScriptRoot "frontend"

Write-Host "[1/2] Launching FastAPI Backend (Hosted Worker Mode) on http://127.0.0.1:8000..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backendDir'; `$env:LOGCLUSTER_HOSTED_WORKER='1'; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

Write-Host "[2/2] Launching Vite Frontend on http://localhost:5173..." -ForegroundColor Green
Set-Location $frontendDir
npm.cmd run dev
