#!/usr/bin/env bash
# ==============================================================================
# Nusantara V1 — Runtime Preflight & Health Check
# Memverifikasi semua layanan berjalan pada port standar:
#   Backend : 8000
#   Frontend: 5180
#   Ollama  : 11434
# Tidak membuka layanan ke publik.
# ==============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

# Muat .env jika ada
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

HOST="${NUSANTARA_HOST:-127.0.0.1}"
BACKEND_PORT="${NUSANTARA_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5180}"
OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"

BACKEND_URL="http://${HOST}:${BACKEND_PORT}"
FRONTEND_URL="http://${HOST}:${FRONTEND_PORT}"

PASS=0
FAIL=0

check() {
  local name="$1" url="$2" expected="${3:-200}"
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$url" 2>/dev/null || echo "000")
  if [ "$code" = "$expected" ]; then
    echo "[OK] $name -> $url (HTTP $code)"
    PASS=$((PASS + 1))
  else
    echo "[FAIL] $name -> $url (HTTP $code, expected $expected)"
    FAIL=$((FAIL + 1))
  fi
}

echo "============================================================"
echo " Nusantara V1 — Health Check"
echo "============================================================"
echo "Host      : $HOST"
echo "Backend   : $BACKEND_URL"
echo "Frontend  : $FRONTEND_URL"
echo "Ollama    : $OLLAMA_URL"
echo "------------------------------------------------------------"

check "Backend /v1/health"    "${BACKEND_URL}/v1/health"
check "Backend /health"       "${BACKEND_URL}/health"
check "Backend /v1/knowledge/status" "${BACKEND_URL}/v1/knowledge/status"
check "Ollama /api/tags"      "${OLLAMA_URL}/api/tags"
check "Frontend /"            "${FRONTEND_URL}/"

echo "------------------------------------------------------------"
echo "Total: $((PASS + FAIL)) | Pass: $PASS | Fail: $FAIL"
echo "============================================================"

if [ "$FAIL" -gt 0 ]; then
  exit 1
fi
exit 0
