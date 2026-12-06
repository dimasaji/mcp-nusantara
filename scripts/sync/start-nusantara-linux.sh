#!/bin/bash
# ==============================================================================
# Nusantara V1 — Startup Script (Linux / VPS Instabox 2)
# Menjalankan backend Lean Intelligence Engine di localhost.
# Tidak menggunakan Tailscale / Cloudflare. Tidak dibuka ke publik.
# Port standar: Backend 8000, Frontend 5180, Ollama 11434
# ==============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# --- Environment ---
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[INFO] .env dibuat dari .env.example"
fi

# Load environment variables
set -a
. ./.env
set +a

# Override ports to standard values
export NUSANTARA_HOST="${NUSANTARA_HOST:-127.0.0.1}"
export NUSANTARA_PORT="${NUSANTARA_PORT:-8000}"
export OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2:1b}"

echo "============================================================"
echo "Nusantara V1 — Lean Intelligence Engine (Linux)"
echo "============================================================"
echo "Backend  : http://${NUSANTARA_HOST}:${NUSANTARA_PORT}"
echo "Ollama   : ${OLLAMA_URL} / ${OLLAMA_MODEL}"
echo "============================================================"

# --- Ollama ---
if ! command -v ollama &> /dev/null; then
  echo "[WARN] Ollama tidak ditemukan. LLM lokal tidak tersedia; backend tetap jalan."
else
  if ! pgrep -x ollama > /dev/null 2>&1; then
    echo "[INFO] Menyalakan Ollama..."
    ollama serve > /dev/null 2>&1 &
    sleep 3
  fi
  echo "[OK] Ollama di ${OLLAMA_URL}"
fi

# --- Backend (Python) ---
echo "[INFO] Menyalakan backend di port ${NUSANTARA_PORT}..."
if [ -f ".venv/bin/activate" ]; then
  . .venv/bin/activate
elif [ -f ".venv-nusantara/bin/activate" ]; then
  . .venv-nusantara/bin/activate
fi

# Check if backend already running
if curl -s http://127.0.0.1:${NUSANTARA_PORT}/v1/health > /dev/null 2>&1; then
  echo "[INFO] Backend sudah berjalan di port ${NUSANTARA_PORT}"
else
  nohup python lia_engine.py > backend.log 2>&1 &
  sleep 5
  if curl -s http://127.0.0.1:${NUSANTARA_PORT}/v1/health > /dev/null 2>&1; then
    echo "[OK] Backend berjalan di port ${NUSANTARA_PORT}"
  else
    echo "[ERROR] Backend gagal start. Lihat backend.log"
    cat backend.log | tail -20
    exit 1
  fi
fi

echo ""
echo "Semua layanan berjalan di localhost (tidak dibuka ke publik)."
echo "Backend : http://${NUSANTARA_HOST}:${NUSANTARA_PORT}"
echo "Ollama  : ${OLLAMA_URL}"