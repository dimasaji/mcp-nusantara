#!/bin/bash
# ==============================================================================
# Nusantara V1 — Stable Startup Script (Linux / Instabox 2 / PC Linux)
# Menjalankan backend Lean Intelligence Engine + frontend dev server di localhost.
# Tidak menggunakan Tailscale / Cloudflare. Tidak dibuka ke publik internet.
# Port backend: 8020 (dipastikan tidak berubah)
# ==============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# --- Environment ---
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[INFO] .env dibuat dari .env.example (sesuaikan jika perlu)."
fi
set -a
. ./.env
set +a

export NUSANTARA_HOST="${NUSANTARA_HOST:-127.0.0.1}"
export NUSANTARA_PORT="${NUSANTARA_PORT:-8020}"
export OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2:1b}"
export NUSANTARA_REQUEST_TIMEOUT="${NUSANTARA_REQUEST_TIMEOUT:-120}"
export CIRCUIT_BREAKER_COOLDOWN_SECONDS="${CIRCUIT_BREAKER_COOLDOWN_SECONDS:-30}"

VENV="${ROOT}/.venv-nusantara"
FRONTEND_DIR="${ROOT}/frontend"

echo "============================================================"
echo " Nusantara V1 — Stable Startup (Linux / Instabox 2)"
echo "============================================================"
echo "Backend  : http://${NUSANTARA_HOST}:${NUSANTARA_PORT}"
echo "Frontend : http://localhost:5173"
echo "Knowledge DB: ${NUSANTARA_KNOWLEDGE_DB:-./data/knowledge/production_knowledge.db}"
echo "Ollama   : ${OLLAMA_URL} / ${OLLAMA_MODEL}"
echo "============================================================"

# --- Stop existing instances ---
echo "[INFO] Menghentikan instance lama (jika ada)..."
pkill -f "lia_engine.py" 2>/dev/null || true
pkill -f "vite" 2>/dev/null || true
sleep 2

# --- Ollama ---
if command -v ollama >/dev/null 2>&1; then
  if ! pgrep -x ollama >/dev/null 2>&1; then
    echo "[INFO] Menyalakan Ollama..."
    nohup ollama serve >/tmp/nusantara-ollama.log 2>&1 &
    sleep 3
  fi
  if curl -s "${OLLAMA_URL}/api/tags" >/dev/null 2>&1; then
    echo "[OK] Ollama siap."
  else
    echo "[WARN] Ollama belum siap di ${OLLAMA_URL}. Deep path akan dialirkan ke safe fallback."
  fi
else
  echo "[WARN] Ollama tidak ditemukan. LLM lokal tidak tersedia; backend tetap jalan (faktual struktur)."
fi

# --- Backend (Python venv) ---
if [ -d "${VENV}" ]; then
  echo "[INFO] Menyalakan backend di port ${NUSANTARA_PORT}..."
  source "${VENV}/bin/activate"
  nohup python3 "${ROOT}/lia_engine.py" >/tmp/nusantara-backend.log 2>&1 &
  BACKEND_PID=$!
  echo $BACKEND_PID > /tmp/nusantara-backend.pid
else
  echo "[ERROR] Virtual environment ${VENV} tidak ditemukan. Jalankan install.sh terlebih dahulu."
  exit 1
fi

# Tunggu backend siap
echo "[INFO] Menunggu backend siap..."
for i in $(seq 1 30); do
  if curl -s "http://${NUSANTARA_HOST}:${NUSANTARA_PORT}/v1/readiness" >/dev/null 2>&1; then
    echo "[OK] Backend siap di http://${NUSANTARA_HOST}:${NUSANTARA_PORT}/v1/readiness"
    break
  fi
  sleep 1
done

if ! curl -s "http://${NUSANTARA_HOST}:${NUSANTARA_PORT}/v1/readiness" >/dev/null 2>&1; then
  echo "[ERROR] Backend gagal menyala. Lihat /tmp/nusantara-backend.log"
  exit 1
fi

# --- Frontend (React + Vite) ---
if [ -d "${FRONTEND_DIR}/node_modules" ]; then
  echo "[INFO] Menyalakan frontend dev server (port 5173)..."
  (cd "${FRONTEND_DIR}" && nohup npm run dev >/tmp/nusantara-frontend.log 2>&1 &)
  echo $! > /tmp/nusantara-frontend.pid

  for i in $(seq 1 30); do
    if curl -s "http://localhost:5173" >/dev/null 2>&1; then
      echo "[OK] Frontend siap di http://localhost:5173"
      break
    fi
    sleep 1
  done
else
  echo "[WARN] Frontend node_modules tidak ditemukan. Jalankan install.sh, lalu build frontend."
  echo "       Atau: cd frontend && npm install && npm run build"
fi

echo ""
echo "============================================================"
echo " Semua layanan berjalan di localhost (tidak dibuka ke publik)."
echo " Log: /tmp/nusantara-backend.log, /tmp/nusantara-frontend.log"
echo " PID backend: ${BACKEND_PID}"
echo "============================================================"
