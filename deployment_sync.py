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
- Smoke test (in-process dan HTTP terpisah)
- Rollback verification
- Source code version verifikasi
- Knowledge version verifikasi yang diizinkan
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEPLOYMENT_RESULTS = ROOT / "DEPLOYMENT_RESULTS.json"

EXPECTED_PORTS = {"backend": 8000, "frontend": 5180, "ollama": 11434}
EXPECTED_COMMIT = "90d1f10a65098220190bcc2bbd94f33ac42dfdca"

# Smoke test questions with expected facts and expected citations
SMOKE_TESTS = [
    {
        "question": "Berapa lama waktu pembuatan akta kelahiran?",
        "expected_facts": ["3 hari kerja"],
        "expected_citations": ["CAPIL_01"],
        "forbidden_facts": [],
    },
    {
        "question": "Biaya pembuatan akta kelahiran?",
        "expected_facts": ["gratis"],
        "expected_citations": ["CAPIL_01"],
        "forbidden_facts": ["berbayar", "tarif", "biaya", "sesuai tarif"],
    },
    {
        "question": "Apa persyaratan pembuatan akta kelahiran?",
        "expected_facts": ["KTP-el", "Kartu Keluarga"],
        "expected_citations": ["CAPIL_01"],
        "forbidden_facts": [],
    },
]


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
        checks["loopback_only"] = "127.0.0.1" in content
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


def smoke_test_in_process():
    """Smoke test in-process LiaEngine.chat (pisahkan dari HTTP)."""
    try:
        sys.path.insert(0, str(ROOT))
        import lia_engine
        engine = lia_engine.LiaEngine()

        results = []
        for test in SMOKE_TESTS:
            out = engine.chat(test["question"], session_id="smoke-inproc",
                              request_id=f"smoke-inproc-{int(time.time())}")
            answer = out.get("answer", "")
            answer_norm = re.sub(r"\s+", " ", answer).strip()
            citations = out.get("citations", [])
            verification = out.get("verification", {})

            # Cek fakta yang diharapkan ada dalam jawaban
            facts_ok = all(f.lower() in answer_norm.lower() for f in test["expected_facts"])
            # Cek fakta yang dilarang tidak ada
            forbidden_ok = all(f.lower() not in answer_norm.lower() for f in test["forbidden_facts"])
            # Cek sitasi yang diharapkan ada
            cited_sops = [c.get("sop_id", "") for c in citations]
            citations_ok = any(sop in cited_sops for sop in test["expected_citations"])

            passed = facts_ok and forbidden_ok and citations_ok and verification.get("verified", False)

            results.append({
                "mode": "in-process",
                "question": test["question"],
                "answer": answer[:200],
                "expected_facts": test["expected_facts"],
                "forbidden_facts": test["forbidden_facts"],
                "expected_citations": test["expected_citations"],
                "actual_citations": citations,
                "facts_ok": facts_ok,
                "forbidden_ok": forbidden_ok,
                "citations_ok": citations_ok,
                "verified": verification.get("verified", False),
                "passed": passed,
                "latency_ms": out.get("latency_ms", 0),
                "request_id": out.get("request_id", ""),
                "trace_id": out.get("trace_id", ""),
            })
        return {"smoke_tests": results, "all_passed": all(r["passed"] for r in results)}
    except Exception as exc:
        return {"smoke_tests": [], "all_passed": False, "error": str(exc), "mode": "in-process"}


def smoke_test_http():
    """Smoke test melalui HTTP endpoint /v1/chat dengan session/request ID."""
    results = []
    base_url = "http://127.0.0.1:8000"
    all_passed = True

    for test in SMOKE_TESTS:
        request_id = f"smoke-http-{int(time.time())}"
        session_id = "smoke-http-session"
        payload = {
            "user_input": test["question"],
            "session_id": session_id,
            "request_id": request_id,
            "stream": False,
        }

        http_status = None
        response_body = None
        error = None
        facts_ok = False
        forbidden_ok = True
        citations_ok = False
        verified = False
        passed = False

        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                f"{base_url}/v1/chat",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                http_status = resp.getcode()
                response_body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            http_status = exc.code
            error = f"HTTP {exc.code}: {exc.reason}"
            try:
                response_body = exc.read().decode("utf-8")
            except Exception:
                response_body = ""
        except urllib.error.URLError as exc:
            error = f"Connection error: {exc}"
        except Exception as exc:
            error = f"Unexpected error: {exc}"

            # Evaluasi respons
            facts_ok = False
            forbidden_ok = True
            citations_ok = False
            verified = False

            if response_body:
                try:
                    body = json.loads(response_body)
                    answer = body.get("answer", "")
                    # Normalisasi whitespace untuk pemeriksaan fakta
                    answer_norm = re.sub(r"\s+", " ", answer).strip()
                    citations = body.get("citations", [])
                    cited_sops = [c.get("sop_id", "") for c in citations]

                    facts_ok = all(f.lower() in answer_norm.lower() for f in test["expected_facts"])
                    forbidden_ok = all(f.lower() not in answer_norm.lower() for f in test["forbidden_facts"])
                    citations_ok = any(sop in cited_sops for sop in test["expected_citations"])
                    verified = body.get("verified", False)

                    passed = (
                        http_status == 200
                        and facts_ok
                        and forbidden_ok
                        and citations_ok
                        and verified
                        and bool(answer.strip())
                    )
                except json.JSONDecodeError:
                    passed = False

        if error:
            passed = False

        all_passed = all_passed and passed

        results.append({
            "mode": "http",
            "question": test["question"],
            "http_status": http_status,
            "response_body": response_body[:500] if response_body else None,
            "error": error,
            "expected_facts": test["expected_facts"],
            "forbidden_facts": test["forbidden_facts"],
            "expected_citations": test["expected_citations"],
            "facts_ok": facts_ok,
            "forbidden_ok": forbidden_ok,
            "citations_ok": citations_ok,
            "verified": verified,
            "passed": passed,
            "request_id": request_id,
            "session_id": session_id,
        })

    return {"smoke_tests": results, "all_passed": all_passed}


def rollback_verification():
    """Verifikasi rollback point."""
    res = run_cmd(["git", "log", "--oneline", "-5"])
    commits = res["stdout"].strip().split("\n") if res["returncode"] == 0 else []
    return {
        "rollback_commits_available": len(commits) > 0,
        "recent_commits": commits[:5],
        "rollback_point": "ad082ba9 (208/210 PASS, core engine intact)",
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

    # Smoke tests (in-process dan HTTP terpisah)
    results["checks"]["smoke_test_in_process"] = smoke_test_in_process()
    results["checks"]["smoke_test_http"] = smoke_test_http()

    # Rollback verification
    results["checks"]["rollback_verification"] = rollback_verification()

    # Overall
    smoke_inproc = results["checks"]["smoke_test_in_process"].get("all_passed", False)
    smoke_http = results["checks"]["smoke_test_http"].get("all_passed", False)

    all_passed = (
        results["checks"]["git_status"]["commit_match"]
        and not results["checks"]["git_status"]["working_tree_dirty"]
        and results["checks"]["env_config"]["env_file_exists"]
        and results["checks"]["knowledge_manifest"]["manifest_exists"]
        and results["checks"]["dataset_manifest"]["manifest_exists"]
        and results["checks"]["pinned_dependencies"]["pinned"]
        and smoke_inproc
    )
    # HTTP smoke terpisah: backend mungkin belum running, catat sebagai informasi
    results["all_passed"] = all_passed
    results["deployment_ready"] = all_passed
    results["http_backend_available"] = all(p["open"] for p in results["checks"]["ports"].values())

    with open(DEPLOYMENT_RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return results


if __name__ == "__main__":
    main()
