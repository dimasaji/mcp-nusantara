#!/usr/bin/env bash
# STORAGE_CLEANUP_SCRIPT.sh — WP04 Automatic Maintenance
# Contract: NUS-INFRA-STORAGE-002
# Hanya menghapus item dalam allowlist. Tidak menyentuh repository, database, model aktif, atau dataset SOP.

set -euo pipefail

LOG_FILE="/data/workspace/mcp-nusantara/logs/storage-cleanup-$(date +%Y%m%d).log"
mkdir -p "$(dirname "$LOG_FILE")"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

# --- Konfigurasi ---
DATA_HOME="/data/home"
WORKSPACE="/data/workspace/mcp-nusantara"
MAX_CACHE_TOTAL="3G"          # Batas total .cache
NPM_CACHE_MAX="300M"
PIP_CACHE_MAX="500M"
UV_CACHE_MAX="500M"
LOG_RETENTION_DAYS=7
TMP_RETENTION_DAYS=1

BEFORE_DF=$(df -h /data | awk 'NR==2 {print $5}' | tr -d '%')

log "=== Mulai Cleanup (Before: /data = ${BEFORE_DF}%) ==="

# --- 1. NPM cache, _npx, & debug logs ---
if [ -d "${DATA_HOME}/.npm/_cacache" ]; then
    NPM_SIZE=$(du -sh "${DATA_HOME}/.npm/_cacache" 2>/dev/null | awk '{print $1}')
    log "Membersihkan npm cache (${NPM_SIZE})"
    rm -rf "${DATA_HOME:?}/.npm/_cacache"/*
fi
if [ -d "${DATA_HOME}/.npm/_npx" ]; then
    NPX_SIZE=$(du -sh "${DATA_HOME}/.npm/_npx" 2>/dev/null | awk '{print $1}')
    NPX_COUNT=$(find "${DATA_HOME}/.npm/_npx" -type f -mtime +${LOG_RETENTION_DAYS} 2>/dev/null | wc -l)
    if [ "$NPX_COUNT" -gt 0 ]; then
        log "Membersihkan npx cache >${LOG_RETENTION_DAYS} hari (${NPX_SIZE}, ${NPX_COUNT} file)"
        find "${DATA_HOME}/.npm/_npx" -type f -mtime +${LOG_RETENTION_DAYS} -delete 2>/dev/null || true
        find "${DATA_HOME}/.npm/_npx" -type d -empty -delete 2>/dev/null || true
    fi
fi
if [ -d "${DATA_HOME}/.npm/_logs" ]; then
    LOG_COUNT=$(find "${DATA_HOME}/.npm/_logs" -name "*.log" -mtime +${LOG_RETENTION_DAYS} -type f 2>/dev/null | wc -l)
    if [ "$LOG_COUNT" -gt 0 ]; then
        log "Menghapus ${LOG_COUNT} debug log npm >${LOG_RETENTION_DAYS} hari"
        find "${DATA_HOME}/.npm/_logs" -name "*.log" -mtime +${LOG_RETENTION_DAYS} -type f -delete 2>/dev/null || true
    fi
fi

# --- 2. uv cache ---
if [ -d "${DATA_HOME}/.cache/uv" ]; then
    UV_SIZE=$(du -sh "${DATA_HOME}/.cache/uv" 2>/dev/null | awk '{print $1}')
    log "Membersihkan uv cache (${UV_SIZE})"
    rm -rf "${DATA_HOME:?}/.cache/uv"/*
fi

# --- 3. pip cache ---
if [ -d "${DATA_HOME}/.cache/pip" ]; then
    PIP_SIZE=$(du -sh "${DATA_HOME}/.cache/pip" 2>/dev/null | awk '{print $1}')
    log "Membersihkan pip cache (${PIP_SIZE})"
    rm -rf "${DATA_HOME:?}/.cache/pip"/*
fi

# --- 4. HuggingFace XET logs ---
if [ -d "${DATA_HOME}/.cache/huggingface/xet/logs" ]; then
    XET_COUNT=$(find "${DATA_HOME}/.cache/huggingface/xet/logs" -name "*.log" -mtime +${LOG_RETENTION_DAYS} -type f 2>/dev/null | wc -l)
    if [ "$XET_COUNT" -gt 0 ]; then
        log "Menghapus ${XET_COUNT} log XET >${LOG_RETENTION_DAYS} hari"
        find "${DATA_HOME}/.cache/huggingface/xet/logs" -name "*.log" -mtime +${LOG_RETENTION_DAYS} -type f -delete 2>/dev/null || true
    fi
fi
# Jaga model Hub (dilarang otomatis)

# --- 5. Log aplikasi ---
for LOGPATH in \
    "${DATA_HOME}/.local/share/opencode/log/opencode.log" \
    "${DATA_HOME}/nusantara-vps/backend.log" \
    "${WORKSPACE}/logs/nusantara.log"; do
    if [ -f "$LOGPATH" ]; then
        LOG_SIZE=$(du -h "$LOGPATH" 2>/dev/null | awk '{print $1}')
        LOG_AGE=$(find "$LOGPATH" -mtime +${LOG_RETENTION_DAYS} -type f 2>/dev/null | wc -l)
        if [ "$LOG_AGE" -gt 0 ]; then
            log "Rotasi log ${LOGPATH} (${LOG_SIZE}, >${LOG_RETENTION_DAYS} hari)"
            : > "$LOGPATH"
        fi
    fi
done

# --- 6. Temporary files ---
if [ -d "${DATA_HOME}/nusantara-vps" ]; then
    TMP_COUNT=$(find "${DATA_HOME}/nusantara-vps" -name "*.tmp" -mtime +${TMP_RETENTION_DAYS} -type f 2>/dev/null | wc -l)
    if [ "$TMP_COUNT" -gt 0 ]; then
        log "Menghapus ${TMP_COUNT} file .tmp >${TMP_RETENTION_DAYS} hari"
        find "${DATA_HOME}/nusantara-vps" -name "*.tmp" -mtime +${TMP_RETENTION_DAYS} -type f -delete 2>/dev/null || true
    fi
fi

# --- 7. Build cache (__pycache__, .ruff_cache, .mypy_cache) ---
log "Menghapus __pycache__, .ruff_cache, .mypy_cache"
find /data/home /data/workspace -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find /data/home /data/workspace -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
find /data/home /data/workspace -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true

# --- 8. Build temp artifacts ---
find /data/home/nusantara-frontend -maxdepth 3 -type d \( -name ".vite-temp" -o -name ".build-temp-*" \) -exec rm -rf {} + 2>/dev/null || true

# --- 9. Total cache check ---
if [ -d "${DATA_HOME}/.cache" ]; then
    CACHE_TOTAL=$(du -sh "${DATA_HOME}/.cache" 2>/dev/null | awk '{print $1}')
    log "Total .cache setelah cleanup: ${CACHE_TOTAL}"
fi

AFTER_DF=$(df -h /data | awk 'NR==2 {print $5}' | tr -d '%')
FREED=$((BEFORE_DF - AFTER_DF))
log "=== Selesai Cleanup (After: /data = ${AFTER_DF}%, Bebas: ${FREED}%) ==="

exit 0