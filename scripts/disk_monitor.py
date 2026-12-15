#!/usr/bin/env python3
"""Disk usage monitoring untuk /data dan / dengan warning/critical/stop-write states.

Kontrak NUS-V1-FS-CONTINUE-4GB-001, section 3 (VPS storage safety — hard constraint):

- Normal: at least 6 GB free AND usage < 75%
- Warning: below 6 GB free OR usage >= 75%
- Critical: below 4 GB free OR usage >= 85%
- Stop-write: below 3 GB free (stop builds, installs, OCR, model downloads, ingestion)

Exit codes:
  0 = OK (normal)
  1 = Warning
  2 = Critical
  3 = Stop-write

Monitoring never automatically deletes files.
"""
import shutil
import sys
import json
from pathlib import Path

# Thresholds per kontrak section 3
STOP_WRITE_FREE_GB = 3
CRITICAL_FREE_GB = 4
WARNING_FREE_GB = 6
CRITICAL_PCT = 85
WARNING_PCT = 75


def human_readable_size(bytes_val: int) -> str:
    """Convert bytes to human-readable string (GB/MB/KB)."""
    gb = bytes_val / (1024 ** 3)
    if gb >= 1:
        return f"{gb:.2f} GB"
    mb = bytes_val / (1024 ** 2)
    if mb >= 1:
        return f"{mb:.2f} MB"
    kb = bytes_val / 1024
    if kb >= 1:
        return f"{kb:.2f} KB"
    return f"{bytes_val} B"


def classify_state(free_gb: float, usage_pct: float) -> str:
    """Classify disk state per kontrak thresholds."""
    if free_gb < STOP_WRITE_FREE_GB:
        return "STOP_WRITE"
    if free_gb < CRITICAL_FREE_GB or usage_pct >= CRITICAL_PCT:
        return "CRITICAL"
    if free_gb < WARNING_FREE_GB or usage_pct >= WARNING_PCT:
        return "WARNING"
    return "OK"


def state_exit_code(state: str) -> int:
    """Map state to meaningful exit code."""
    return {
        "OK": 0,
        "WARNING": 1,
        "CRITICAL": 2,
        "STOP_WRITE": 3,
    }.get(state, 1)


def check_disk(path: str) -> dict:
    total, used, free = shutil.disk_usage(path)
    total_gb = total / (1024 ** 3)
    used_gb = used / (1024 ** 3)
    free_gb = free / (1024 ** 3)
    pct = round((used / total) * 100, 1)
    state = classify_state(free_gb, pct)

    # Get mount identity
    mount_info = _get_mount_info(path)

    return {
        "path": str(path),
        "mount": mount_info.get("mount", ""),
        "filesystem": mount_info.get("filesystem", ""),
        "total_bytes": total,
        "used_bytes": used,
        "free_bytes": free,
        "total_human": human_readable_size(total),
        "used_human": human_readable_size(used),
        "free_human": human_readable_size(free),
        "usage_percent": pct,
        "free_gb": round(free_gb, 2),
        "state": state,
        "exit_code": state_exit_code(state),
        "thresholds": {
            "warning_free_gb": WARNING_FREE_GB,
            "critical_free_gb": CRITICAL_FREE_GB,
            "stop_write_free_gb": STOP_WRITE_FREE_GB,
            "warning_pct": WARNING_PCT,
            "critical_pct": CRITICAL_PCT,
        },
    }


def _get_mount_info(path: str) -> dict:
    """Best-effort mount/filesystem identity for a path."""
    try:
        import subprocess
        result = subprocess.run(
            ["df", "-T", path],
            capture_output=True, text=True, timeout=5,
        )
        lines = result.stdout.strip().splitlines()
        if len(lines) >= 2:
            parts = lines[1].split()
            if len(parts) >= 2:
                return {"filesystem": parts[0], "mount": parts[6] if len(parts) > 6 else path}
    except Exception:
        pass
    return {"filesystem": "", "mount": path}


def main():
    paths = ["/data", "/"]
    results = [check_disk(p) for p in paths]

    # Determine overall state (worst case)
    state_priority = {"OK": 0, "WARNING": 1, "CRITICAL": 2, "STOP_WRITE": 3}
    worst_state = max(results, key=lambda r: state_priority.get(r["state"], 0))["state"]

    output = {
        "checks": results,
        "overall_state": worst_state,
        "overall_exit_code": state_exit_code(worst_state),
        "auto_delete": False,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    sys.exit(state_exit_code(worst_state))


if __name__ == "__main__":
    main()
