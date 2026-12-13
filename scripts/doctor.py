"""Nusantara V1 doctor / preflight readiness check.

Cross-platform, stdlib-only. Reports component-specific failures (never
relabels BLOCKED as PASS). Exit code 0 = all critical checks pass;
non-zero = one or more components missing/unavailable.

Usage:
    python scripts/doctor.py
    python scripts/doctor.py --json
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS: dict[str, dict] = {}
CRITICAL_FAIL = 0


def check(name: str, ok: bool, detail: str, critical: bool = True) -> None:
    global CRITICAL_FAIL
    RESULTS[name] = {"ok": ok, "detail": detail, "critical": critical}
    if critical and not ok:
        CRITICAL_FAIL += 1


def _cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=15)


def python_check() -> None:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    ok = sys.version_info >= (3, 12)
    check("python", ok, f"Python {version} (requires >=3.12)", critical=True)


def node_check() -> None:
    node = shutil.which("node")
    if not node:
        check("node", False, "node binary not found on PATH", critical=True)
        return
    r = _cmd([node, "--version"])
    ok = r.returncode == 0
    check("node", ok, f"node {r.stdout.strip()} at {node}" if ok else "node version query failed",
          critical=True)


def port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def ollama_check() -> None:
    host, port = "127.0.0.1", 11434
    if not port_open(host, port):
        check("ollama", False, f"Ollama not reachable on {host}:{port}", critical=True)
        return
    r = _cmd(["curl", "-s", f"http://{host}:{port}/api/tags"])
    ok = r.returncode == 0 and "llama3.2:1b" in r.stdout
    check("ollama", ok, f"Ollama reachable on {host}:{port}; model llama3.2:1b present"
          if ok else f"Ollama reachable but llama3.2:1b not listed: {r.stdout.strip()[:120]}",
          critical=True)


def fastapi_check() -> None:
    try:
        import fastapi  # noqa: F401
        check("fastapi", True, "fastapi importable", critical=True)
    except Exception as exc:
        check("fastapi", False, f"fastapi not importable: {exc}", critical=True)


def app_import_check() -> None:
    old = os.environ.get("NUSANTARA_CONTROL_PLANE_READ_ONLY")
    os.environ["NUSANTARA_CONTROL_PLANE_READ_ONLY"] = "1"
    try:
        sys.path.insert(0, str(ROOT))
        import app.main  # noqa: F401
        check("app.import", True, "app.main imports cleanly (read-only mode)", critical=True)
    except Exception as exc:
        check("app.import", False, f"app.main import failed: {exc}", critical=True)
    finally:
        if old is None:
            os.environ.pop("NUSANTARA_CONTROL_PLANE_READ_ONLY", None)
        else:
            os.environ["NUSANTARA_CONTROL_PLANE_READ_ONLY"] = old
        if str(ROOT) in sys.path:
            sys.path.remove(str(ROOT))


def port_check() -> None:
    checks = [("backend", 8000), ("ollama", 11434), ("frontend", 5180)]
    for name, port in checks:
        occ = port_open("127.0.0.1", port)
        check(f"port:{port}", occ, f"port {port} {'in use' if occ else 'free'} on 127.0.0.1",
              critical=False)


def path_check() -> None:
    for p in ["data", "data/knowledge", "tests", "docs"]:
        path = ROOT / p
        ok = path.exists() and os.access(path, os.W_OK | os.R_OK)
        check(f"path:{p}", ok, f"{p} exists and is readable/writable" if ok else f"{p} missing or not accessible",
              critical=True)


def env_check() -> None:
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"
    ok = example.exists()
    detail = ".env.example present" if ok else ".env.example missing"
    if not env_file.exists():
        detail += "; .env absent (derive from .env.example — do not commit secrets)"
    check("env", ok, detail, critical=True)


def disk_check() -> None:
    try:
        st = shutil.disk_usage(ROOT)
        free_gb = st.free / (1024 ** 3)
        ok = free_gb >= 1.0
        check("disk", ok, f"{free_gb:.1f} GB free on {ROOT} (requires >=1 GB)", critical=True)
    except Exception as exc:
        check("disk", False, f"disk query failed: {exc}", critical=True)


def main() -> int:
    json_only = "--json" in sys.argv
    python_check()
    node_check()
    fastapi_check()
    app_import_check()
    ollama_check()
    port_check()
    path_check()
    env_check()
    disk_check()

    if json_only:
        print(json.dumps({"results": RESULTS, "critical_fail": CRITICAL_FAIL,
                          "ok": CRITICAL_FAIL == 0}, indent=2))
    else:
        print("Nusantara V1 doctor / preflight readiness")
        print("=" * 50)
        for name, res in RESULTS.items():
            status = "PASS" if res["ok"] else ("BLOCKED" if res["critical"] else "WARN")
            print(f"[{status}] {name}: {res['detail']}")
        print("=" * 50)
        print(f"Critical failures: {CRITICAL_FAIL}")
        if CRITICAL_FAIL:
            print("Readiness: NOT READY — fix critical components above.")
        else:
            print("Readiness: READY.")

    return 1 if CRITICAL_FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
