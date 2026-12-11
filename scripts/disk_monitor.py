#!/usr/bin/env python3
"""Disk usage monitoring untuk /data dan / dengan alert threshold 85%."""
import shutil
import sys
import json
from pathlib import Path

THRESHOLD_PCT = 85


def check_disk(path: str) -> dict:
    total, used, free = shutil.disk_usage(path)
    pct = round((used / total) * 100, 1)
    return {
        "path": str(path),
        "total_bytes": total,
        "used_bytes": used,
        "free_bytes": free,
        "usage_percent": pct,
        "alert": pct >= THRESHOLD_PCT,
        "threshold_pct": THRESHOLD_PCT,
    }


def main():
    results = [check_disk("/"), check_disk("/data")]
    alerts = [r for r in results if r["alert"]]
    output = {
        "checks": results,
        "alert_count": len(alerts),
        "status": "CRITICAL" if alerts else "OK",
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    sys.exit(1 if alerts else 0)


if __name__ == "__main__":
    main()
