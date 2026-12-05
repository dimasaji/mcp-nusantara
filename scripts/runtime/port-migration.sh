#!/usr/bin/env bash
# ==============================================================================
# Nusantara V1 — Port Migration Script
# Migrasi semua konfigurasi port dari port lama (8020/8021/8765/5173)
# ke port standar (Backend 8000, Frontend 5180, Ollama 11434).
# Membuat cadangan otomatis di scripts/runtime/rollback/ sebelum perubahan.
# Tidak membuka layanan ke publik.
# ==============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

ROLLBACK_DIR="${ROOT}/scripts/runtime/rollback"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${ROLLBACK_DIR}/${TIMESTAMP}"

echo "============================================================"
echo " Nusantara V1 — Port Migration"
echo "============================================================"
echo "Target: Backend 8000 | Frontend 5180 | Ollama 11434"
echo "Cadangan: ${BACKUP_DIR}"
echo ""

# --- Buat direktori cadangan ---
mkdir -p "${BACKUP_DIR}"

# --- Cadangkan file yang akan diubah ---
echo "[INFO] Membuat cadangan file konfigurasi..."
for f in .env .env.example lia_engine.py frontend/.env.example start-linux.sh start-windows.bat scripts/sync/benchmark/run_master_benchmark.py; do
  if [ -f "${ROOT}/${f}" ]; then
    mkdir -p "${BACKUP_DIR}/$(dirname "${f}")"
    cp "${ROOT}/${f}" "${BACKUP_DIR}/${f}"
    echo "  [CADANG] ${f}"
  fi
done

# --- Simpan cadangan untuk rollback.sh ---
cp "${ROOT}/.env" "${ROLLBACK_DIR}/.env" 2>/dev/null || true
cp "${ROOT}/.env.example" "${ROLLBACK_DIR}/.env.example" 2>/dev/null || true
cp "${ROOT}/lia_engine.py" "${ROLLBACK_DIR}/lia_engine.py" 2>/dev/null || true
cp "${ROOT}/frontend/.env.example" "${ROLLBACK_DIR}/frontend/.env.example" 2>/dev/null || true
cp "${ROOT}/start-linux.sh" "${ROLLBACK_DIR}/start-linux.sh" 2>/dev/null || true
cp "${ROOT}/start-windows.bat" "${ROLLBACK_DIR}/start-windows.bat" 2>/dev/null || true
cp "${ROOT}/scripts/sync/benchmark/run_master_benchmark.py" "${ROLLBACK_DIR}/run_master_benchmark.py" 2>/dev/null || true

echo ""
echo "[INFO] Melakukan migrasi port..."

# --- 1. .env ---
if [ -f .env ]; then
  sed -i 's/^PORT=.*/PORT=8000/' .env
  sed -i 's/^NUSANTARA_PORT=.*/NUSANTARA_PORT=8000/' .env
  sed -i 's|^LLM_BASE_URL=.*|LLM_BASE_URL=http://127.0.0.1:11434|' .env
  sed -i 's|^OLLAMA_URL=.*|OLLAMA_URL=http://127.0.0.1:11434|' .env
  echo "  [MIGRASI] .env -> PORT=8000, NUSANTARA_PORT=8000, OLLAMA_URL=11434"
fi

# --- 2. .env.example ---
if [ -f .env.example ]; then
  sed -i 's/^PORT=.*/PORT=8000/' .env.example
  sed -i 's/^NUSANTARA_PORT=.*/NUSANTARA_PORT=8000/' .env.example
  sed -i 's|^LLM_BASE_URL=.*|LLM_BASE_URL=http://127.0.0.1:11434|' .env.example
  sed -i 's|^OLLAMA_URL=.*|OLLAMA_URL=http://127.0.0.1:11434|' .env.example
  echo "  [MIGRASI] .env.example -> PORT=8000, NUSANTARA_PORT=8000, OLLAMA_URL=11434"
fi

# --- 3. lia_engine.py ---
if [ -f lia_engine.py ]; then
  sed -i 's/PORT = _env_int("NUSANTARA_PORT", 8021)/PORT = _env_int("NUSANTARA_PORT", 8000)/' lia_engine.py
  echo "  [MIGRASI] lia_engine.py -> default port 8000"
fi

# --- 4. frontend/.env.example ---
if [ -f frontend/.env.example ]; then
  sed -i 's|VITE_NUSANTARA_BACKEND_URL=http://127.0.0.1:8021|VITE_NUSANTARA_BACKEND_URL=http://127.0.0.1:8000|' frontend/.env.example
  echo "  [MIGRASI] frontend/.env.example -> VITE_NUSANTARA_BACKEND_URL=http://127.0.0.1:8000"
fi

# --- 5. start-linux.sh ---
if [ -f start-linux.sh ]; then
  sed -i 's/NUSANTARA_PORT=.*8021/NUSANTARA_PORT=8000/' start-linux.sh
  sed -i 's/port 5173/port 5180/g' start-linux.sh
  sed -i 's/localhost:5173/localhost:5180/g' start-linux.sh
  echo "  [MIGRASI] start-linux.sh -> port 8000 backend, 5180 frontend"
fi

# --- 6. start-windows.bat ---
if [ -f start-windows.bat ]; then
  sed -i 's/NUSANTARA_PORT=.*8021/NUSANTARA_PORT=8000/' start-windows.bat
  sed -i 's/port 5173/port 5180/g' start-windows.bat
  sed -i 's/localhost:5173/localhost:5180/g' start-windows.bat
  echo "  [MIGRASI] start-windows.bat -> port 8000 backend, 5180 frontend"
fi

# --- 7. run_master_benchmark.py ---
if [ -f scripts/sync/benchmark/run_master_benchmark.py ]; then
  sed -i 's|API_BASE = "http://127.0.0.1:802[01]"|API_BASE = "http://127.0.0.1:8000"|' scripts/sync/benchmark/run_master_benchmark.py
  echo "  [MIGRASI] run_master_benchmark.py -> API_BASE=http://127.0.0.1:8000"
fi

echo ""
echo "============================================================"
echo " Migrasi port selesai."
echo " Cadangan disimpan di: ${BACKUP_DIR}"
echo " Untuk rollback: bash scripts/runtime/rollback.sh"
echo "============================================================"
