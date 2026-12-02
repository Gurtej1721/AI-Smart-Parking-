# Start SmartPark AI services locally (Windows PowerShell)
param(
    [switch]$SkipFrontend
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Py = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Py)) {
    Write-Error "Virtual environment not found at $Py. Run setup instructions in README.md first."
}

Write-Host "Running database migrations and seed check..." -ForegroundColor Cyan
Push-Location (Join-Path $Root "backend")
& $Py -m alembic upgrade head
Pop-Location
& $Py (Join-Path $Root "scripts\seed_db.py")

Write-Host "Starting Backend API on http://localhost:8000 ..." -ForegroundColor Green
$backendProc = Start-Process -FilePath $Py -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8000" -WorkingDirectory (Join-Path $Root "backend") -PassThru

Write-Host "Starting AI Vision Service on http://localhost:8001 ..." -ForegroundColor Green
$aiProc = Start-Process -FilePath $Py -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8001" -WorkingDirectory (Join-Path $Root "ai-service") -PassThru

if (-not $SkipFrontend) {
    Write-Host "Starting Frontend Dev Server on http://localhost:5173 ..." -ForegroundColor Green
    $feProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory (Join-Path $Root "frontend") -PassThru
    Write-Host "All services launched. PIDs -> Backend: $($backendProc.Id), AI: $($aiProc.Id), Frontend: $($feProc.Id)" -ForegroundColor Cyan
} else {
    Write-Host "Backend ($($backendProc.Id)) and AI Service ($($aiProc.Id)) launched." -ForegroundColor Cyan
}
