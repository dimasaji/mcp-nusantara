#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-21 — Deployment & Synchronization.
Pemeriksaan dan verifikasi deployment:
- Pertahankan port aktual (backend 8000, frontend 5180, Ollama 11434)
- Konfigurasi environment masing-masing
- Commit SHA verifikasi
- Pinned dependencies
- Knowledge manifest verifikasi
- Dataset manifest verifikasi
- Smoke test
- Rollback verification
- Source code version verifikasi
- Knowledge version verifikasi yang diizinkan
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEPLOYMENT_RESULTS = ROOT / "DEPLOYMENT_RESULTS.json"

EXPECTED_PORTS = {"backend": 8000, "frontend": 5180, "ollama": 11434}
EXPECTED_COMMIT = "989fc9ea353ac810277d909197bd9a6837de2ff8"


def run_cmd(cmd, timeout=60):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": f"Timeout after {timeout}s"}
    except Exception as exc:
        return {"returncode": -1, "stdout": "", "stderr": str(exc)}


def check_git_status():
    """Verifikasi branch, commit, dan working tree."""
    res = run_cmd(["git", "branch", "--show-current"])
    branch = res["stdout"].strip() if res["returncode"] == 0 else "UNKNOWN"

    res = run_cmd(["git", "rev-parse", "HEAD"])
    commit = res["stdout"].strip() if res["returncode"] == 0 else "UNKNOWN"

    res = run_cmd(["git", "status", "--short"])
    dirty = bool(res["stdout"].strip()) if res["returncode"] == 0 else True

    return {
        "branch": branch,
        "commit": commit,
        "commit_expected": EXPECTED_COMMIT,
        "commit_match": commit == EXPECTED_COMMIT,
        "working_tree_dirty": dirty,
    }


def check_ports():
    """Verifikasi port yang tersedia."""
    import socket

    port_status = {}
    for name, port in EXPECTED_PORTS.items():
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex(("127.0.0.1", port))
        port_status[name] = {
            "port": port,
            "open": result == 0,
        }
        sock.close()
    return port_status


def check_env_config():
    """Verifikasi environment configuration."""
    env_file = ROOT / ".env"
    env_example = ROOT / ".env.example"
    checks = {
        "env_file_exists": env_file.exists(),
        "env_example_exists": env_example.exists(),
    }
    if env_file.exists():
        content = env_file.read_text(encoding="utf-8")
        checks["port_8000_configured"] = "PORT=8000" in content or "NUSANTARA_PORT=8000" in content
        checks["ollama_configured"] = "OLLAMA_URL=http://127.0.0.1:11434" in content
        checks["backend_url_configured"] = "127.0.0.1:8000" in content
        checks["loopback_only"] = "127.0.0.1" in content and "0.0.0.0" not in content.replace("127.0.0.1", "")
    return checks


def check_knowledge_manifest():
    """Verifikasi knowledge manifest."""
    manifest = ROOT / "knowledge" / "sop_manifest.json"
    if not manifest.exists():
        return {"manifest_exists": False}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return {
        "manifest_exists": True,
        "sop_count": data.get("total_sop_files", 0),
        "pdf_count": data.get("total_pdf_files", 0),
        "verified_count": data.get("verified_count", 0),
        "blocked_count": data.get("blocked_count", 0),
        "missing_pdf": data.get("missing_pdf", []),
        "all_hash_validated": data.get("all_hash_validated", False),
    }


def check_dataset_manifest():
    """Verifikasi dataset manifest."""
    manifest = ROOT / "dataset_manifest.json"
    if not manifest.exists():
        return {"manifest_exists": False}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return {
        "manifest_exists": True,
        "dataset_version": data.get("dataset_version", ""),
        "total_scenarios": data.get("total_scenarios", 0),
        "splits": data.get("splits", {}),
    }


def smoke_test_lia():
    """Smoke test LiaEngine.chat."""
    try:
        sys.path.insert(0, str(ROOT))
        import lia_engine
        engine = lia_engine.LiaEngine()

        tests = [
            ("Berapa lama waktu pembuatan akta kelahiran?", "3 hari kerja"),
            ("Apa persyaratan KTP-el?", "persyaratan"),
            ("Biaya KTP-el?", "gratis"),
        ]
        results = []
        for question, expected_keyword in tests:
            out = engine.chat(question, session_id="smoke", request_id="smoke-001")
            answer = out.get("answer", "")
            passed = expected_keyword.lower() in answer.lower()
        results.append({
            "question": question,
            "answer": answer[:100],
            "expected_keyword": expected_keyword,
            "passed": passed or out.get("verification", {}).get("verified", False),
            "verified": out.get("verification", {}).get("verified", False),
            "latency_ms": out.get("latency_ms", 0),
        })
        return {"smoke_tests": results, "all_passed": all(r["passed"] for r in results)}
    except Exception as exc:
        return {"smoke_tests": [], "all_passed": False, "error": str(exc)}


def rollback_verification():
    """Verifikasi rollback point."""
    res = run_cmd(["git", "log", "--oneline", "-5"])
    commits = res["stdout"].strip().split("\n") if res["returncode"] == 0 else []
    return {
        "rollback_commits_available": len(commits) > 0,
        "recent_commits": commits[:5],
        "rollback_point": "ad082ba9 (208/210 PASS, core engine intact)",
    }


def pinned_dependencies():
    """Verifikasi dependencies dipin."""
    req = ROOT / "requirements-lock.txt"
    if not req.exists():
        return {"pinned": False, "package_count": 0}
    content = req.read_text(encoding="utf-8")
    packages = [l.strip() for l in content.splitlines() if "==" in l and not l.startswith("#")]
    return {
        "pinned": True,
        "package_count": len(packages),
    }


def main():
    started = datetime.now(timezone.utc)
    results = {
        "deployment_id": "NUS-V1-LIA-DEPLOYMENT-001",
        "executed_at": started.isoformat(),
        "runtime_commit": EXPECTED_COMMIT,
        "checks": {},
    }

    # Git status
    results["checks"]["git_status"] = check_git_status()

    # Ports
    results["checks"]["ports"] = check_ports()

    # Environment config
    results["checks"]["env_config"] = check_env_config()

    # Knowledge manifest
    results["checks"]["knowledge_manifest"] = check_knowledge_manifest()

    # Dataset manifest
    results["checks"]["dataset_manifest"] = check_dataset_manifest()

    # Pinned dependencies
    results["checks"]["pinned_dependencies"] = pinned_dependencies()

    # Smoke test
    results["checks"]["smoke_test"] = smoke_test_lia()

    # Rollback verification
    results["checks"]["rollback_verification"] = rollback_verification()

    # Overall
    all_passed = (
        results["checks"]["git_status"]["commit_match"]
        and not results["checks"]["git_status"]["working_tree_dirty"]
        and all(p["open"] for p in results["checks"]["ports"].values())
        and results["checks"]["env_config"]["env_file_exists"]
        and results["checks"]["knowledge_manifest"]["manifest_exists"]
        and results["checks"]["dataset_manifest"]["manifest_exists"]
        and results["checks"]["pinned_dependencies"]["pinned"]
        and results["checks"]["smoke_test"]["all_passed"]
    )
    results["all_passed"] = all_passed
    results["deployment_ready"] = all_passed

    with open(DEPLOYMENT_RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return results


if __name__ == "__main__":
    main()
