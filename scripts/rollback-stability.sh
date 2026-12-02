#!/bin/bash
# ==============================================================================
# Nusantara V1 — Rollback Script
# Kembali ke branch engineering/lia-hybrid-intelligence-v1 (sebelum stabilitas)
# Port backend: 8020 (dipastikan tidak berubah)
# ==============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PREVIOUS_BRANCH="engineering/lia-hybrid-intelligence-v1"
PREVIOUS_COMMIT="5bd81d1"

echo "============================================================"
echo " Nusantara V1 — Rollback Script"
echo "============================================================"
echo "Branch saat ini: $(git branch --show-current)"
echo "Target rollback: ${PREVIOUS_BRANCH} @ ${PREVIOUS_COMMIT}"
echo "============================================================"

# --- Stop running instances ---
echo "[INFO] Menghentikan instance yang berjalan..."
pkill -f "lia_engine.py" 2>/dev/null || true
pkill -f "vite" 2>/dev/null || true
sleep 2

# --- Git rollback ---
echo "[INFO] Melakukan git rollback ke ${PREVIOUS_BRANCH}..."
git checkout "${PREVIOUS_BRANCH}"
git pull origin "${PREVIOUS_BRANCH}"
git reset --hard "${PREVIOUS_COMMIT}"

echo "[INFO] Rollback selesai. Branch sekarang: $(git branch --show-current)"
echo "[INFO] Commit: $(git log --oneline -1)"

# --- Verifikasi ---
echo "[INFO] Memverifikasi backend dapat dimulai..."
if [ -d "${ROOT}/.venv-nusantara" ]; then
  source "${ROOT}/.venv-nusantara/bin/activate"
  python -c "import lia_engine; print('[OK] lia_engine dapat diimpor')" || {
    echo "[ERROR] lia_engine gagal diimpor setelah rollback."
    exit 1
  }
else
  echo "[WARN] Virtual environment tidak ditemukan, melewati verifikasi impor."
fi

echo ""
echo "============================================================"
echo " Rollback selesai. Silakan mulai ulang layanan:"
echo "  ./scripts/start-linux-stable.sh"
echo "============================================================"
