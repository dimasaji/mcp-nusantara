@echo off
:: ==============================================================================
:: Nusantara V1 — Stable Startup Script (Windows / PC Nusantara)
:: Menjalankan backend Lean Intelligence Engine + frontend dev server di localhost.
:: Tidak menggunakan Tailscale / Cloudflare. Tidak dibuka ke publik internet.
:: Port backend: 8020 (dipastikan tidak berubah)
:: ==============================================================================
setlocal EnableDelayedExpansion

set "ROOT=%~dp0.."
cd /d "%ROOT%"

:: --- Environment ---
if not exist .env (
  copy .env.example .env >nul
  echo [INFO] .env dibuat dari .env.example
)
for /f "usebackq delims=" %%a in (.env) do (
  set "%%a"
)

set NUSANTARA_HOST=%NUSANTARA_HOST:~1,-1%
if "%NUSANTARA_HOST%"=="" set NUSANTARA_HOST=127.0.0.1
set NUSANTARA_PORT=%NUSANTARA_PORT%
if "%NUSANTARA_PORT%"=="" set NUSANTARA_PORT=8020

echo ============================================================
echo Nusantara V1 — Stable Startup (Windows / PC Nusantara)
echo ============================================================
echo Backend  : http://%NUSANTARA_HOST%:%NUSANTARA_PORT%
echo Frontend : http://localhost:5173
echo Ollama   : %OLLAMA_URL% / %OLLAMA_MODEL%
echo ============================================================

:: --- Stop existing instances ---
echo [INFO] Menghentikan instance lama (jika ada)...
taskkill /f /im python.exe 2>nul || true
taskkill /f /im node.exe 2>nul || true
timeout /t 3 /nobreak >nul

:: --- Ollama ---
where ollama >nul 2>&1
if %errorlevel% equ 0 (
  tasklist | findstr /i "ollama" >nul 2>&1
  if %errorlevel% neq 0 (
    echo [INFO] Menyalakan Ollama...
    start /b ollama serve >nul 2>&1
    timeout /t 3 /nobreak >nul
  )
  curl -s %OLLAMA_URL%/api/tags >nul 2>&1
  if %errorlevel% equ 0 (
    echo [OK] Ollama siap.
  ) else (
    echo [WARN] Ollama belum siap di %OLLAMA_URL%. Deep path akan dialirkan ke safe fallback.
  )
) else (
  echo [WARN] Ollama tidak ditemukan. LLM lokal tidak tersedia; backend tetap jalan (faktual struktur).
)

:: --- Backend (Python venv) ---
set "VENV=%ROOT%\.venv-nusantara"
if exist "%VENV%" (
  echo [INFO] Menyalakan backend di port %NUSANTARA_PORT%...
  call "%VENV%\Scripts\activate.bat"
  start /b python "%ROOT%\lia_engine.py" > /tmp/nusantara-backend.log 2>&1
  echo !TIME! > /tmp/nusantara-backend.pid
) else (
  echo [ERROR] Virtual environment %VERN% tidak ditemukan. Jalankan install.sh terlebih dahulu.
  exit /b 1
)

:: Tunggu backend siap
echo [INFO] Menunggu backend siap...
for /l %%i in (1,1,30) do (
  curl -s http://%NUSANTARA_HOST%:%NUSANTARA_PORT%/v1/readiness >nul 2>&1
  if %errorlevel% equ 0 (
    echo [OK] Backend siap di http://%NUSANTARA_HOST%:%NUSANTARA_PORT%/v1/readiness
    goto :frontend
  )
  timeout /t 1 /nobreak >nul
)
echo [ERROR] Backend gagal menyala. Lihat /tmp/nusantara-backend.log
exit /b 1

:frontend
set "FRONTEND_DIR=%ROOT%\frontend"
if exist "%FRONTEND_DIR%\node_modules" (
  echo [INFO] Menyalakan frontend dev server (port 5173)...
  start /b "" cmd /c "cd /d "%FRONTEND_DIR%" && npm run dev" > /tmp/nusantara-frontend.log 2>&1
  
  for /l %%i in (1,1,30) do (
    curl -s http://localhost:5173 >nul 2>&1
    if %errorlevel% equ 0 (
      echo [OK] Frontend siap di http://localhost:5173
      goto :done
    )
    timeout /t 1 /nobreak >nul
  )
) else (
  echo [WARN] Frontend node_modules tidak ditemukan. Jalankan install.sh, lalu build frontend.
  echo        Atau: cd frontend && npm install && npm run build
)

:done
echo.
echo ============================================================
echo Semua layanan berjalan di localhost (tidak dibuka ke publik).
echo Log: /tmp/nusantara-backend.log, /tmp/nusantara-frontend.log
echo ============================================================
