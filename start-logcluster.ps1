# ==============================================================================
# LogCluster V6.1.0 Production Reliability Release — Unified Launch Orchestrator (Windows)
# Tagline: Observe. Detect. Understand. Investigate. Verify.
# ==============================================================================

$ErrorActionPreference = "Stop"

$venvPython = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"
$altVenvPython = Join-Path $PSScriptRoot "backend\venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $pythonExe = $venvPython
} elseif (Test-Path $altVenvPython) {
    $pythonExe = $altVenvPython
} else {
    $sysPy = Get-Command python -ErrorAction SilentlyContinue
    if (-not $sysPy) {
        throw "Python 3.10+ not found in backend\.venv, backend\venv, or PATH."
    }
    $pythonExe = $sysPy.Source
}

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  LogCluster V6.1.0 — Enterprise Log Intelligence Platform" -ForegroundColor Cyan
Write-Host "  Observe. Detect. Understand. Investigate. Verify." -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

# 1. Port Conflict Detection
Write-Host "`n[1/6] Scanning Network Ports (8000, 5173)..." -ForegroundColor Yellow

function Assert-PortAvailable($port) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conns) {
        foreach ($c in $conns) {
            $pidToCheck = $c.OwningProcess
            if ($pidToCheck -and $pidToCheck -gt 4) {
                throw "Port $port is already occupied by PID $pidToCheck. Stop that process before launching LogCluster."
            }
        }
    }
}

Assert-PortAvailable 8000
Assert-PortAvailable 5173
Write-Host "  Ports 8000 and 5173 are verified available." -ForegroundColor Green

# 2. Verify Prerequisites
Write-Host "`n[2/6] Verifying System Prerequisites..." -ForegroundColor Yellow
$pyVer = & $pythonExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
Write-Host "  Detected Python ($pythonExe): $pyVer" -ForegroundColor Green

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    throw "Node.js is not found in PATH. Please install Node.js 18+."
}
$nodeVer = node --version
Write-Host "  Detected Node.js: $nodeVer" -ForegroundColor Green

# 3. Database Schema Migrations
Write-Host "`n[3/6] Applying Alembic Migrations..." -ForegroundColor Yellow
Push-Location (Join-Path $PSScriptRoot "backend")
& $pythonExe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    Pop-Location
    throw "Database migration failed. Please inspect backend/alembic logs."
}
Write-Host "  Alembic schema revision is synchronized." -ForegroundColor Green
Pop-Location

# 4. Launch Dedicated Durable Background Worker
Write-Host "`n[4/6] Starting Durable Background Processing Worker..." -ForegroundColor Yellow
$workerProcess = Start-Process -FilePath $pythonExe -ArgumentList "-m", "app.worker" -WorkingDirectory (Join-Path $PSScriptRoot "backend") -PassThru -NoNewWindow
Write-Host "  Worker started with PID: $($workerProcess.Id)" -ForegroundColor Green

# 5. Launch FastAPI Enterprise API Server
Write-Host "`n[5/6] Starting FastAPI Backend API Server on http://127.0.0.1:8000..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $pythonExe -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory (Join-Path $PSScriptRoot "backend") -PassThru -NoNewWindow
Write-Host "  Backend API server running with PID: $($backendProcess.Id)" -ForegroundColor Green

# Wait for backend readiness probe
Write-Host "  Waiting for FastAPI readiness probe..." -ForegroundColor DarkGray
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2 -ErrorAction SilentlyContinue
        if ($resp -and $resp.status -eq "ok" -and $resp.database -eq "healthy" -and $resp.version -eq "6.1.0") {
            $ready = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 1000
    }
}

if ($ready) {
    Write-Host "  Backend API is operational and healthy (V6.1.0)." -ForegroundColor Green
} else {
    Stop-Process -Id $backendProcess.Id, $workerProcess.Id -Force -ErrorAction SilentlyContinue
    throw "Backend health verification failed."
}

# 6. Launch Frontend UI Dev Server & Open Browser
Write-Host "`n[6/6] Starting React / Vite Frontend UI on http://localhost:5173..." -ForegroundColor Yellow
Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host "  LogCluster V6.1.0 Platform is accessible at:" -ForegroundColor Cyan
Write-Host "    Mission Control   : http://localhost:5173" -ForegroundColor White
Write-Host "    NEXUS Commerce    : http://localhost:5173/commerce" -ForegroundColor White
Write-Host "    Incident Replay   : http://localhost:5173/replay" -ForegroundColor White
Write-Host "    Interactive Docs  : http://127.0.0.1:8000/api/v1/docs" -ForegroundColor White
Write-Host "    System Diagnostics: http://127.0.0.1:8000/api/v1/system/info" -ForegroundColor White
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "`nPress Ctrl+C to terminate all LogCluster processes gracefully.`n" -ForegroundColor DarkGray

Start-Process "http://localhost:5173"

try {
    Push-Location (Join-Path $PSScriptRoot "frontend")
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
