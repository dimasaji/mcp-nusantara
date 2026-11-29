# ==============================================================================
# Nusantara V1 — Startup Script (Windows PowerShell)
# Menjalankan backend Lean Intelligence Engine + frontend dev server di localhost.
# Tidak menggunakan Tailscale / Cloudflare. Tidak dibuka ke publik.
# ==============================================================================
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Push-Location $Root

# --- Environment ---
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Get-Content .env | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { Set-Content -Path env:\$matches[1] -Value $matches[2] }
}
if (-not $env:NUSANTARA_PORT) { $env:NUSANTARA_PORT = '8020' }
if (-not $env:NUSANTARA_HOST) { $env:NUSANTARA_HOST = '127.0.0.1' }
if (-not $env:OLLAMA_URL) { $env:OLLAMA_URL = 'http://127.0.0.1:11434' }
if (-not $env:OLLAMA_MODEL) { $env:OLLAMA_MODEL = 'llama3.2:1b' }

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Nusantara V1 — Lean Intelligence Engine (Windows)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Backend  : http://$env:NUSANTARA_HOST:$env:NUSANTARA_PORT"
Write-Host "Ollama   : $env:OLLAMA_URL / $env:OLLAMA_MODEL"
Write-Host "============================================================" -ForegroundColor Cyan

# --- Ollama ---
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    if (-not (Get-Process ollama -ErrorAction SilentlyContinue)) {
        Write-Host "[INFO] Menyalakan Ollama..."
        Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 3
    }
}

# --- Backend (Python venv) ---
if (Test-Path ".venv-nusantara\Scripts\Activate.ps1") {
    & ".venv-nusantara\Scripts\Activate.ps1"
} else {
    Write-Host "[WARN] Virtual environment tidak ditemukan. Jalankan install-windows.ps1 terlebih dahulu."
}
Write-Host "[INFO] Menyalakan backend di port $env:NUSANTARA_PORT..."
Start-Process python -ArgumentList "lia_engine.py" -WindowStyle Hidden
Start-Sleep -Seconds 4

# --- Frontend ---
$Frontend = "$Root\frontend"
if (Test-Path $Frontend\package.json) {
    Write-Host "[INFO] Menyalakan frontend dev server (port 5173)..."
    Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$Frontend'; npm run dev`"" -WindowStyle Hidden
    Write-Host "[OK] Frontend: http://localhost:5173 (proxy ke backend via NUSANTARA_BACKEND_URL)"
} else {
    Write-Host "[WARN] Frontend dependencies belum terpasang. Jalankan install-windows.ps1."
}

Write-Host ""
Write-Host "Semua layanan berjalan di localhost (tidak dibuka ke publik)." -ForegroundColor Cyan
Pop-Location
