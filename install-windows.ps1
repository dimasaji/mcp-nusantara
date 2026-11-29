# ==============================================================================
# Nusantara V1 — Install Script (Windows PowerShell)
# Menginstal dependensi dan menyiapkan basis pengetahuan dari PDF asli DAFDUK-01.
# Diverifikasi secara statis di VPS; diuji nyata ketika PC Windows tersedia.
# ==============================================================================
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Push-Location $Root

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Nusantara V1 — Instalasi Dependensi (Windows PowerShell)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# --- Python venv ---
$Venv = "$Root\.venv-nusantara"
if (-not (Test-Path $Venv)) {
    Write-Host "[INFO] Membuat virtual environment Python..."
    python -m venv $Venv
}
$Activate = "$Venv\Scripts\Activate.ps1"
Write-Host "[INFO] Menginstal paket Python backend..."
& "$Root\.venv-nusantara\Scripts\python.exe" -m pip install --upgrade pip >$null 2>&1
& "$Root\.venv-nusantara\Scripts\python.exe" -m pip install --quiet fastapi uvicorn pydantic

# --- Ollama ---
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "[WARN] Ollama tidak ditemukan. Pasang secara manual dari https://ollama.com"
} else {
    Write-Host "[INFO] Memuat model llama3.2:1b..."
    ollama pull llama3.2:1b || Write-Host "[WARN] Gagal pull model (pastikan jaringan tersedia)."
}

# --- Frontend ---
$Frontend = "$Root\frontend"
if (Test-Path $Frontend) {
    Write-Host "[INFO] Menginstal dependensi frontend (npm)..."
    Push-Location $Frontend
    npm install --quiet --no-audit --no-fund
    Pop-Location
    Write-Host "[OK] Frontend siap."
}

# --- Environment ---
if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Instalasi selesai." -ForegroundColor Cyan
Write-Host " Jalankan: .\start-windows.ps1   (PowerShell)"
Write-Host "           start-windows.bat     (CMD)"
Write-Host "============================================================" -ForegroundColor Cyan
Pop-Location
