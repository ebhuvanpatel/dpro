Write-Host "Starting Hotel Management System (FastAPI + React)..." -ForegroundColor Cyan

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

$backendProc = Start-Process -FilePath "python" -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $backendDir -PassThru
Write-Host "Backend started on http://127.0.0.1:8000 (PID: $($backendProc.Id))" -ForegroundColor Green

$frontendProc = Start-Process -FilePath "npm" -ArgumentList "run", "dev" -WorkingDirectory $frontendDir -PassThru
Write-Host "Frontend started on http://localhost:5173 (PID: $($frontendProc.Id))" -ForegroundColor Green

Write-Host "Press Ctrl+C to stop (or close spawned windows)." -ForegroundColor Yellow
try {
    Wait-Process -Id $backendProc.Id, $frontendProc.Id
} finally {
    if (!$backendProc.HasExited) { Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue }
    if (!$frontendProc.HasExited) { Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue }
}
