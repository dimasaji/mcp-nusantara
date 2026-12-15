#!/usr/bin/env bash
# STORAGE_HEALTH_CHECK.sh — WP05 Runtime Verification
# Contract: NUS-INFRA-STORAGE-002
# Memeriksa disk usage, inode, alert threshold, dan runtime Nusantara.

set -euo pipefail

LOG_FILE="/data/workspace/mcp-nusantara/logs/storage-health-$(date +%Y%m%d).log"
mkdir -p "$(dirname "$LOG_FILE")"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

# --- Disk & Inode ---
DATA_USE=$(df -h /data | awk 'NR==2 {print $5}' | tr -d '%')
DATA_INODE=$(df -i /data | awk 'NR==2 {print $5}' | tr -d '%')

log "Disk /data: ${DATA_USE}% | Inode: ${DATA_INODE}%"

# --- Alert thresholds ---
if [ "$DATA_USE" -ge 95 ]; then
    log "CRITICAL: Disk /data >= 95%"
elif [ "$DATA_USE" -ge 90 ]; then
    log "WARNING: Disk /data >= 90%"
elif [ "$DATA_USE" -ge 80 ]; then
    log "WARNING: Disk /data >= 80%, trigger cleanup"
    /data/workspace/mcp-nusantara/STORAGE_CLEANUP_SCRIPT.sh
elif [ "$DATA_USE" -ge 70 ]; then
    log "INFO: Disk /data >= 70%"
fi

if [ "$DATA_INODE" -ge 70 ]; then
    log "WARNING: Inode /data >= 70%"
fi

# --- Large file detection ---
LARGE_FILES=$(find /data -xdev -type f -size +500M -printf '%s %p\n' 2>/dev/null | sort -nr | head -10)
if [ -n "$LARGE_FILES" ]; then
    log "File besar terdeteksi:"
    echo "$LARGE_FILES" | while read -r size path; do
        log "  ${size} ${path}"
    done
fi

# --- Runtime Verification ---
log "=== Runtime Verification ==="

# 1. OpenCode CLI
if command -v opencode >/dev/null 2>&1; then
    if opencode --version >/dev/null 2>&1; then
        log "OpenCode CLI: OK"
    else
        log "OpenCode CLI: ERROR"
    fi
else
    log "OpenCode CLI: not found (skip)"
fi

# 2. FastAPI backend health
if command -v curl >/dev/null 2>&1; then
    if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
        log "FastAPI backend: OK"
    else
        log "FastAPI backend: not responding (skip if not running)"
    fi
else
    log "curl: not found (skip backend check)"
fi

# 3. Frontend Nusantara
if [ -d "/data/home/nusantara-frontend/package.json" ] || [ -f "/data/home/nusantara-frontend/package.json" ]; then
    if [ -d "/data/home/nusantara-frontend/node_modules" ] || [ -d "/data/home/nusantara-frontend/control-plane/node_modules" ]; then
        log "Frontend Nusantara: dependencies present"
    else
        log "Frontend Nusantara: node_modules missing"
    fi
else
    log "Frontend Nusantara: package.json not found at expected path"
fi

# 4. Knowledge retrieval
if [ -d "/data/home/nusantara-vps/data/knowledge" ] || [ -d "/data/workspace/mcp-nusantara/data" ]; then
    log "Knowledge base: present"
else
    log "Knowledge base: not found"
fi

# 5. Dataset DAFDUK-24
if find /data -name "*DAFDUK*" -o -name "*dafduk*" 2>/dev/null | grep -q .; then
    log "Dataset DAFDUK-24: present"
else
    log "Dataset DAFDUK-24: not found (verify path)"
fi

log "=== Health Check Selesai ==="
exit 0