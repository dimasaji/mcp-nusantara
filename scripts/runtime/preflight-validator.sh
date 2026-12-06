#!/usr/bin/env bash
# ==============================================================================
# Nusantara V1 — Runtime Preflight Validator
# Memvalidasi konfigurasi port, environment, dan dependensi sebelum runtime
# dijalankan. Tidak memodifikasi file, hanya melaporkan status.
# ==============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PASS=0
FAIL=0
WARN=0

check() {
  local name="$1"
  shift
  if eval "$@"; then
    echo "[PASS] $name"
    PASS=$((PASS + 1))
  else
    echo "[FAIL] $name"
    FAIL=$((FAIL + 1))
  fi
}

warn() {
  echo "[WARN] $1"
  WARN=$((WARN + 1))
}

echo "============================================================"
echo " Nusantara V1 — Preflight Validator"
echo "============================================================"

# --- 1. File konfigurasi utama ---
echo ""
echo "--- File Konfigurasi ---"

check ".env exists" test -f .env
check ".env.example exists" test -f .env.example
check "config/local-services.json exists" test -f config/local-services.json
check "frontend/.env.example exists" test -f frontend/.env.example

# --- 2. Port standar di config/local-services.json ---
echo ""
echo "--- Port Standar (config/local-services.json) ---"

BACKEND_PORT_JSON=$(python3 -c "import json;print(json.load(open('config/local-services.json'))['backendPort'])" 2>/dev/null || echo "ERR")
check "config backendPort=8000" test "$BACKEND_PORT_JSON" = "8000"

FRONTEND_PORT_JSON=$(python3 -c "import json;print(json.load(open('config/local-services.json'))['frontendPort'])" 2>/dev/null || echo "ERR")
check "config frontendPort=5180" test "$FRONTEND_PORT_JSON" = "5180"

OLLAMA_PORT_JSON=$(python3 -c "import json;print(json.load(open('config/local-services.json'))['ollamaPort'])" 2>/dev/null || echo "ERR")
check "config ollamaPort=11434" test "$OLLAMA_PORT_JSON" = "11434"

# --- 3. Port di .env ---
echo ""
echo "--- Port di .env ---"

ENV_PORT=$(grep -E '^NUSANTARA_PORT=' .env 2>/dev/null | cut -d= -f2 || echo "ERR")
check ".env NUSANTARA_PORT=8000" test "$ENV_PORT" = "8000"

ENV_HOST=$(grep -E '^NUSANTARA_HOST=' .env 2>/dev/null | cut -d= -f2 || echo "ERR")
check ".env NUSANTARA_HOST=127.0.0.1" test "$ENV_HOST" = "127.0.0.1"

OLLAMA_ENV_URL=$(grep -E '^OLLAMA_URL=' .env 2>/dev/null | cut -d= -f2- || echo "ERR")
check ".env OLLAMA_URL=http://127.0.0.1:11434" test "$OLLAMA_ENV_URL" = "http://127.0.0.1:11434"

# --- 4. Port di frontend/.env.example ---
echo ""
echo "--- Frontend Backend URL ---"

FRONTEND_ENV_URL=$(grep -E '^VITE_NUSANTARA_BACKEND_URL=' frontend/.env.example 2>/dev/null | cut -d= -f2- || echo "ERR")
check "frontend VITE_NUSANTARA_BACKEND_URL=http://127.0.0.1:8000" test "$FRONTEND_ENV_URL" = "http://127.0.0.1:8000"

# --- 5. Port di lia_engine.py ---
echo ""
echo "--- lia_engine.py Default Port ---"

LIA_PORT=$(grep -E 'PORT = _env_int\("NUSANTARA_PORT"' lia_engine.py 2>/dev/null | grep -oE '[0-9]+' | head -1 || echo "ERR")
check "lia_engine.py default port=8000" test "$LIA_PORT" = "8000"

# --- 6. Port di start-linux.sh ---
echo ""
echo "--- start-linux.sh ---"

grep -qE 'NUSANTARA_PORT.*8000' start-linux.sh 2>/dev/null
check "start-linux.sh uses port 8000" test $? -eq 0

# --- 7. Port di start-windows.bat ---
echo ""
echo "--- start-windows.bat ---"

grep -qE 'NUSANTARA_PORT.*8000' start-windows.bat 2>/dev/null
check "start-windows.bat uses port 8000" test $? -eq 0

# --- 8. Port di run_master_benchmark.py ---
echo ""
echo "--- Master Benchmark API Base ---"

grep -qE 'API_BASE = "http://127.0.0.1:8000"' scripts/sync/benchmark/run_master_benchmark.py 2>/dev/null
check "run_master_benchmark.py API_BASE=http://127.0.0.1:8000" test $? -eq 0

# --- 9. Tidak ada hardcoded port 8021 di file konfigurasi aktif ---
echo ""
echo "--- Tidak Ada Hardcoded Port Lama (8021) di Konfigurasi Aktif ---"

ACTIVE_FILES=".env .env.example lia_engine.py frontend/.env.example start-linux.sh start-windows.bat scripts/sync/benchmark/run_master_benchmark.py config/local-services.json frontend/vite.config.ts"
OLD_PORT_FOUND=0
for f in $ACTIVE_FILES; do
  if [ -f "$f" ] && grep -qE '802[01]' "$f" 2>/dev/null; then
    echo "  [DITEMUKAN] $f mengandung port 8020/8021"
    OLD_PORT_FOUND=1
  fi
done
check "Tidak ada port 8020/8021 di file konfigurasi aktif" test "$OLD_PORT_FOUND" -eq 0

# --- 10. Python dependencies ---
echo ""
echo "--- Python Dependencies ---"

venv/bin/python -c "import fastapi, uvicorn" 2>/dev/null
check "venv: fastapi + uvicorn tersedia" test $? -eq 0

# --- 11. Node.js / frontend ---
echo ""
echo "--- Frontend Dependencies ---"

test -d frontend/node_modules
check "frontend: node_modules tersedia" test $? -eq 0

command -v npm >/dev/null 2>&1
check "npm tersedia" test $? -eq 0

# --- 12. Ollama ---
echo ""
echo "--- Ollama ---"

command -v ollama >/dev/null 2>&1
check "ollama CLI tersedia" test $? -eq 0

echo ""
echo "============================================================"
echo " Hasil Preflight: Pass=${PASS} Fail=${FAIL} Warn=${WARN}"
echo "============================================================"

if [ "$FAIL" -gt 0 ]; then
  exit 1
fi
exit 0
