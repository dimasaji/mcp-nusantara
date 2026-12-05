#!/usr/bin/env bash
# ==============================================================================
# Nusantara V1 — Shutdown Script
# Menghentikan semua layanan Nusantara V1 (backend, frontend, ollama)
# hanya pada loopback. Tidak membuka layanan ke publik.
# ==============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

HOST="${NUSANTARA_HOST:-127.0.0.1}"
BACKEND_PORT="${NUSANTARA_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5180}"

echo "============================================================"
echo " Nusantara V1 — Shutdown"
echo "============================================================"

# --- Hentikan backend (lia_engine.py / uvicorn) ---
echo "[INFO] Menghentikan backend di port ${BACKEND_PORT}..."
pkill -f "lia_engine.py" 2>/dev/null && echo "[OK] Backend (lia_engine.py) dihentikan" || echo "[INFO] Tidak ada proses lia_engine.py"
pkill -f "uvicorn.*app.main:app" 2>/dev/null && echo "[OK] Backend (uvicorn app.main:app) dihentikan" || echo "[INFO] Tidak ada proses uvicorn app.main:app"

# --- Hentikan frontend (vite) ---
echo "[INFO] Menghentikan frontend di port ${FRONTEND_PORT}..."
pkill -f "vite.*--port 5180" 2>/dev/null && echo "[OK] Frontend (vite :5180) dihentikan" || echo "[INFO] Tidak ada proses vite :5180"
pkill -f "vite.*--port 5173" 2>/dev/null && echo "[OK] Frontend (vite :5173) dihentikan" || true

# --- Hentikan Ollama (opsional, karena Ollama biasanya dijalankan terpisah) ---
echo "[INFO] Memeriksa Ollama di port 11434..."
if curl -s "http://127.0.0.1:11434/api/tags" >/dev/null 2>&1; then
  echo "[INFO] Ollama masih berjalan di 11434 (biarkan berjalan, biasanya layanan terpisah)"
else
  echo "[INFO] Ollama tidak terdeteksi di 11434"
fi

# Verifikasi port sudah bebas
sleep 1
echo ""
echo "[INFO] Verifikasi port..."
if command -v ss >/dev/null 2>&1; then
  for port in ${BACKEND_PORT} ${FRONTEND_PORT} 11434; do
    if ss -tlnp 2>/dev/null | grep -q ":${port} "; then
      echo "[WARN] Port ${port} masih terdeteksi"
    else
      echo "[OK] Port ${port} bebas"
    fi
  done
else
  echo "[INFO] ss tidak tersedia, lewati verifikasi port"
fi

echo "============================================================"
echo " Selesai. Semua layanan Nusantara V1 telah dihentikan."
echo "============================================================"
