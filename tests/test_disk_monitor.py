"""Tests for scripts/disk_monitor.py — Phase B storage safety.

Kontrak NUS-V1-FS-CONTINUE-4GB-001, section 3:
- Normal: at least 6 GB free AND usage < 75%
- Warning: below 6 GB free OR usage >= 75%
- Critical: below 4 GB free OR usage >= 85%
- Stop-write: below 3 GB free

Monitoring must never automatically delete files.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "disk_monitor.py"


# ---- Helper function tests ----

def test_classify_ok():
    from disk_monitor import classify_state
    assert classify_state(free_gb=10.0, usage_pct=50.0) == "OK"


def test_classify_warning_by_free_gb():
    from disk_monitor import classify_state
    assert classify_state(free_gb=5.0, usage_pct=50.0) == "WARNING"


def test_classify_warning_by_pct():
    from disk_monitor import classify_state
    assert classify_state(free_gb=10.0, usage_pct=75.0) == "WARNING"


def test_classify_critical_by_free_gb():
    from disk_monitor import classify_state
    assert classify_state(free_gb=3.5, usage_pct=50.0) == "CRITICAL"


def test_classify_critical_by_pct():
    from disk_monitor import classify_state
    assert classify_state(free_gb=10.0, usage_pct=85.0) == "CRITICAL"


def test_classify_stop_write():
    from disk_monitor import classify_state
    assert classify_state(free_gb=2.5, usage_pct=50.0) == "STOP_WRITE"


def test_state_exit_codes():
    from disk_monitor import state_exit_code
    assert state_exit_code("OK") == 0
    assert state_exit_code("WARNING") == 1
    assert state_exit_code("CRITICAL") == 2
    assert state_exit_code("STOP_WRITE") == 3


def test_human_readable_size():
    from disk_monitor import human_readable_size
    assert "GB" in human_readable_size(1024 ** 3)
    assert "MB" in human_readable_size(1024 ** 2)
    assert "KB" in human_readable_size(1024)
    assert "B" in human_readable_size(100)


# ---- Integration test against real filesystem ----

def test_disk_monitor_runs_and_exits():
    """Run disk_monitor.py as subprocess; verify JSON output and exit code."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, timeout=30,
    )
    output = json.loads(result.stdout)
    assert "checks" in output
    assert "overall_state" in output
    assert "overall_exit_code" in output
    assert "auto_delete" in output
    assert output["auto_delete"] is False, "Monitoring must never auto-delete files"

    # Every check must have required fields
    for check in output["checks"]:
        assert "path" in check
        assert "total_bytes" in check
        assert "used_bytes" in check
        assert "free_bytes" in check
        assert "usage_percent" in check
        assert "state" in check
        assert "exit_code" in check
        assert check["state"] in ("OK", "WARNING", "CRITICAL", "STOP_WRITE")
        assert check["exit_code"] == {
            "OK": 0, "WARNING": 1, "CRITICAL": 2, "STOP_WRITE": 3,
        }[check["state"]]


def test_data_filesystem_identity():
    """Check that /data check reports mount/filesystem identity."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, timeout=30,
    )
    output = json.loads(result.stdout)
    data_check = next(c for c in output["checks"] if c["path"] == "/data")
    assert data_check["mount"] != "", "Mount identity must be reported"
    assert data_check["filesystem"] != "", "Filesystem identity must be reported"


def test_disk_monitor_exit_code_matches_worst_state():
    """Overall exit code must match worst state across all checks."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, timeout=30,
    )
    output = json.loads(result.stdout)
    worst = max(
        output["checks"],
        key=lambda c: {"OK": 0, "WARNING": 1, "CRITICAL": 2, "STOP_WRITE": 3}[c["state"]],
    )
    assert output["overall_state"] == worst["state"]
    assert output["overall_exit_code"] == worst["exit_code"]
    assert result.returncode == output["overall_exit_code"]
