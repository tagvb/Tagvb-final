$ErrorActionPreference = "SilentlyContinue"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $RootDir ".tagvb-pids.local"
$killed = @()

if (Test-Path $PidFile) {
    $info = Get-Content -Path $PidFile -Raw | ConvertFrom-Json
    foreach ($procId in @($info.backend_pid, $info.frontend_pid)) {
        if ($procId -and [int]$procId -gt 0) {
            cmd /c "taskkill /PID $procId /T /F >nul 2>&1"
            $killed += [int]$procId
        }
    }
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
}

$listeners = Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $listeners) {
    if ($procId -gt 0 -and ($killed -notcontains $procId)) {
        cmd /c "taskkill /PID $procId /T /F >nul 2>&1"
        $killed += [int]$procId
    }
}

Start-Sleep -Milliseconds 500
$remaining = Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen -ErrorAction SilentlyContinue
if ($remaining) {
    Write-Host "Warning: Some processes are still listening on ports 8000/5173." -ForegroundColor Yellow
} else {
    Write-Host "TAG-VB local backend (8000) and frontend (5173) stopped cleanly." -ForegroundColor Green
}
