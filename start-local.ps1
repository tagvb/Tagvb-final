$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$BackendEnv = Join-Path $BackendDir ".env"
$FrontendEnv = Join-Path $FrontendDir ".env"
$UvicornExe = Join-Path $BackendDir ".venv\Scripts\uvicorn.exe"
$PidFile = Join-Path $RootDir ".tagvb-pids.local"
$LogDir = Join-Path $RootDir ".logs.local"

if (-not (Test-Path $BackendEnv)) {
    Write-Error "Missing backend\.env. Copy backend\.env.example to backend\.env and configure DATABASE_URL."
}
if (-not (Test-Path $UvicornExe)) {
    Write-Error "Missing backend\.venv\Scripts\uvicorn.exe. Create the Python venv and install backend\requirements.txt first."
}
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Error "Missing frontend\node_modules. Run 'npm install' inside frontend\ first."
}

if (-not (Test-Path $FrontendEnv)) {
    "VITE_API_URL=http://127.0.0.1:8000" | Set-Content -Path $FrontendEnv -Encoding UTF8
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

# Clear any stale processes on ports 8000 or 5173 first
$existingListeners = Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
if ($existingListeners) {
    Write-Host "Stopping existing processes on ports 8000/5173..." -ForegroundColor Yellow
    foreach ($procId in $existingListeners) {
        if ($procId -gt 0) {
            cmd /c "taskkill /PID $procId /T /F >nul 2>&1"
        }
    }
    Start-Sleep -Seconds 1
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

$BackendOutLog = Join-Path $LogDir "backend.out.log"
$BackendErrLog = Join-Path $LogDir "backend.err.log"
$FrontendOutLog = Join-Path $LogDir "frontend.out.log"
$FrontendErrLog = Join-Path $LogDir "frontend.err.log"

Write-Host "Starting TAG-VB Backend (FastAPI + Supabase PostgreSQL) on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $UvicornExe `
    -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $BackendOutLog `
    -RedirectStandardError $BackendErrLog `
    -WindowStyle Hidden `
    -PassThru

Write-Host "Starting TAG-VB Frontend (React + Vite) on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput $FrontendOutLog `
    -RedirectStandardError $FrontendErrLog `
    -WindowStyle Hidden `
    -PassThru

@{
    backend_pid  = $backendProc.Id
    frontend_pid = $frontendProc.Id
    started_at   = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# Wait for both endpoints to become ready
$deadline = (Get-Date).AddSeconds(25)
$backendReady = $false
$frontendReady = $false

while ((Get-Date) -lt $deadline -and (-not $backendReady -or -not $frontendReady)) {
    if (-not $backendReady) {
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) { $backendReady = $true }
        } catch {}
    }
    if (-not $frontendReady) {
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) { $frontendReady = $true }
        } catch {}
    }
    if (-not $backendReady -or -not $frontendReady) {
        Start-Sleep -Milliseconds 500
    }
}

$dbLine = (Select-String -Path $BackendEnv -Pattern "^DATABASE_URL=" | Select-Object -First 1).Line
$dbHost = if ($dbLine -and $dbLine.Contains("@")) { $dbLine.Split("@")[-1] } else { "configured in backend\.env" }
$ledgerLine = (Select-String -Path $BackendEnv -Pattern "^LEDGER_SUPABASE_URL=" | Select-Object -First 1).Line
$ledgerHost = if ($ledgerLine -and $ledgerLine.Contains("=")) { $ledgerLine.Split("=", 2)[1].Trim() } else { "not configured (ledger recording pending)" }

Write-Host ""
Write-Host "=== TAG-VB Local Stack ===" -ForegroundColor Green
Write-Host "Frontend : http://127.0.0.1:5173/   (ready=$frontendReady, PID=$($frontendProc.Id))"
Write-Host "Backend  : http://127.0.0.1:8000    (ready=$backendReady, PID=$($backendProc.Id))"
Write-Host "API Docs : http://127.0.0.1:8000/docs"
Write-Host "Database : $dbHost"
Write-Host "Ledger   : $ledgerHost"
Write-Host "Logs     : $LogDir"
Write-Host "Stop     : .\stop-local.ps1 (or double-click stop-local.bat)"
