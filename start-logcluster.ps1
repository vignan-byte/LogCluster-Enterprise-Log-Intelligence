$pythonExe = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $pythonExe)) {
    throw "V6 Python environment not found."
}

# ==============================================================================
# LogCluster V6.0 Final Enterprise Release — Unified Launch Orchestrator (Windows PowerShell)
# Tagline: Observe. Detect. Understand. Investigate. Verify.
# Course: INT396 — Unsupervised Learning (Engineering Excellence)
# ==============================================================================

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  LogCluster V6.0.0 — Enterprise Log Intelligence Platform" -ForegroundColor Cyan
Write-Host "  Observe. Detect. Understand. Investigate. Verify." -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

# 1. Port Conflict Detection & Stale Process Cleanup
Write-Host "`n[1/6] Scanning Network Ports (8000, 5173)..." -ForegroundColor Yellow

function Release-PortIfOccupied($port) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conns) {
        foreach ($c in $conns) {
            $pidToKill = $c.OwningProcess
            if ($pidToKill -and $pidToKill -gt 4) {
                Write-Host "  Port $port occupied by PID $pidToKill. Gracefully terminating..." -ForegroundColor DarkYellow
                throw "Port $port is occupied by PID $pidToKill."
            }
        }
        Start-Sleep -Milliseconds 800
    }
}

Release-PortIfOccupied 8000
Release-PortIfOccupied 5173
Write-Host "  Ports 8000 and 5173 are verified available." -ForegroundColor Green

# 2. Verify Prerequisites
Write-Host "`n[2/6] Verifying System Prerequisites..." -ForegroundColor Yellow

$pythonCmd = Get-Command $pythonExe -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Error "Python is not found in PATH. Please install Python 3.10+."
    exit 1
}
$pyVer = & $pythonExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
Write-Host "  Detected Python: $pyVer" -ForegroundColor Green

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    Write-Error "Node.js is not found in PATH. Please install Node.js 18+."
    exit 1
}
$nodeVer = node --version
Write-Host "  Detected Node.js: $nodeVer" -ForegroundColor Green

# 3. Database Schema Migrations & Isolation Handshake
Write-Host "`n[3/6] Applying Alembic Migrations & Baseline Isolation..." -ForegroundColor Yellow
Push-Location "$PSScriptRoot/backend"
& $pythonExe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    Write-Error "Database migration failed. Please check backend/alembic logs."
    Pop-Location
    exit 1
}
Write-Host "  Alembic schema revision is synchronized." -ForegroundColor Green
Pop-Location

# 4. Launch Dedicated Durable Background Worker
Write-Host "`n[4/6] Starting Durable Background Processing Worker..." -ForegroundColor Yellow
$workerProcess = Start-Process -FilePath $pythonExe -ArgumentList "-m", "app.worker" -WorkingDirectory "$PSScriptRoot/backend" -PassThru -NoNewWindow
Write-Host "  Worker started with PID: $($workerProcess.Id)" -ForegroundColor Green

# 5. Launch FastAPI Enterprise API Server
Write-Host "`n[5/6] Starting FastAPI Backend API Server on http://127.0.0.1:8000..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $pythonExe -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory "$PSScriptRoot/backend" -PassThru -NoNewWindow
Write-Host "  Backend API server running with PID: $($backendProcess.Id)" -ForegroundColor Green

# Wait for backend readiness probe
Write-Host "  Waiting for FastAPI readiness probe..." -ForegroundColor DarkGray
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2 -ErrorAction SilentlyContinue
        if ($resp -and $resp.status -eq "ok" -and $resp.database -eq "healthy" -and $resp.version -eq "6.0.0") {
            $ready = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 1000
    }
}

if ($ready) {
    Write-Host "  Backend API is fully operational and healthy." -ForegroundColor Green
} else {
    Stop-Process -Id $backendProcess.Id,$workerProcess.Id -Force -ErrorAction SilentlyContinue; throw "Backend health verification failed."
}

# 6. Launch Frontend UI Dev Server & Open Browser
Write-Host "`n[6/6] Starting React / Vite Frontend UI on http://localhost:5173..." -ForegroundColor Yellow
Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host "  LogCluster V6.0 Platform is accessible at:" -ForegroundColor Cyan
Write-Host "    Mission Control   : http://localhost:5173" -ForegroundColor White
Write-Host "    NEXUS Commerce    : http://localhost:5173/commerce" -ForegroundColor White
Write-Host "    Incident Replay   : http://localhost:5173/replay" -ForegroundColor White
Write-Host "    Interactive Docs  : http://127.0.0.1:8000/api/v1/docs" -ForegroundColor White
Write-Host "    System Diagnostics: http://127.0.0.1:8000/api/v1/system/info" -ForegroundColor White
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "`nPress Ctrl+C to terminate all LogCluster processes gracefully.`n" -ForegroundColor DarkGray

# Open default browser
Start-Process "http://localhost:5173"

try {
    Push-Location "$PSScriptRoot/frontend"
    npm.cmd run dev -- --strictPort
}
finally {
    Write-Host "`nTerminating LogCluster services..." -ForegroundColor Yellow
    if ($backendProcess -and -not $backendProcess.HasExited) {
        Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($workerProcess -and -not $workerProcess.HasExited) {
        Stop-Process -Id $workerProcess.Id -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
    Write-Host "All LogCluster processes cleanly terminated." -ForegroundColor Green
}


