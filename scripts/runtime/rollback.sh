#!/usr/bin/env bash
# ==============================================================================
# Nusantara V1 — Rollback Script
# Kembalikan konfigurasi port ke kondisi sebelumnya (sebelum migrasi ke 8000/5180/11434)
# Menggunakan cadangan .env dan skrip startup yang tersimpan di scripts/runtime/rollback/
# ==============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

ROLLBACK_DIR="${ROOT}/scripts/runtime/rollback"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

echo "============================================================"
echo " Nusantara V1 — Rollback"
echo "============================================================"

if [ ! -d "${ROLLBACK_DIR}" ]; then
  echo "[ERROR] Direktori rollback ${ROLLBACK_DIR} tidak ditemukan."
  echo "        Tidak ada cadangan untuk dikembalikan."
  exit 1
fi

# --- Restore .env ---
if [ -f "${ROLLBACK_DIR}/.env" ]; then
  cp "${ROLLBACK_DIR}/.env" "${ROOT}/.env"
  echo "[OK] .env dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan .env di ${ROLLBACK_DIR}/"
fi

# --- Restore .env.example ---
if [ -f "${ROLLBACK_DIR}/.env.example" ]; then
  cp "${ROLLBACK_DIR}/.env.example" "${ROOT}/.env.example"
  echo "[OK] .env.example dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan .env.example di ${ROLLBACK_DIR}/"
fi

# --- Restore lia_engine.py ---
if [ -f "${ROLLBACK_DIR}/lia_engine.py" ]; then
  cp "${ROLLBACK_DIR}/lia_engine.py" "${ROOT}/lia_engine.py"
  echo "[OK] lia_engine.py dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan lia_engine.py di ${ROLLBACK_DIR}/"
fi

# --- Restore frontend/.env.example ---
if [ -f "${ROLLBACK_DIR}/frontend/.env.example" ]; then
  cp "${ROLLBACK_DIR}/frontend/.env.example" "${ROOT}/frontend/.env.example"
  echo "[OK] frontend/.env.example dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan frontend/.env.example di ${ROLLBACK_DIR}/"
fi

# --- Restore start-linux.sh ---
if [ -f "${ROLLBACK_DIR}/start-linux.sh" ]; then
  cp "${ROLLBACK_DIR}/start-linux.sh" "${ROOT}/start-linux.sh"
  echo "[OK] start-linux.sh dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan start-linux.sh di ${ROLLBACK_DIR}/"
fi

# --- Restore start-windows.bat ---
if [ -f "${ROLLBACK_DIR}/start-windows.bat" ]; then
  cp "${ROLLBACK_DIR}/start-windows.bat" "${ROOT}/start-windows.bat"
  echo "[OK] start-windows.bat dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan start-windows.bat di ${ROLLBACK_DIR}/"
fi

# --- Restore run_master_benchmark.py ---
if [ -f "${ROLLBACK_DIR}/run_master_benchmark.py" ]; then
  cp "${ROLLBACK_DIR}/run_master_benchmark.py" "${ROOT}/scripts/sync/benchmark/run_master_benchmark.py"
  echo "[OK] run_master_benchmark.py dikembalikan dari cadangan"
else
  echo "[WARN] Tidak ada cadangan run_master_benchmark.py di ${ROLLBACK_DIR}/"
fi

echo ""
echo "============================================================"
echo " Rollback selesai pada ${TIMESTAMP}."
echo " Silakan restart layanan dengan skrip startup."
echo "============================================================"
