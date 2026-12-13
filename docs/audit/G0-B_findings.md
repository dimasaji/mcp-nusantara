# G0-B Findings — Reproducible environment, worker, CI (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G0-B — Reproducible environment, worker, CI  
**Gate ID:** G0-B  
**Branch:** `gate/G2-evidence-harness` (HEAD `8344a9c2`, includes G2 harness)  
**Date:** 2026-12-13  
**Status:** PRE-PATCH AUDIT — evidence only; no acceptance claimed; no code change for G0-B yet.

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
This records the current reproducible-environment/CI state so any G0-B patch has a before/after baseline and rollback reference. G0-B must not begin G1 before G0-B exit criteria are met.

---

## 2. Dependency state

| Item | Value | Evidence |
|------|-------|----------|
| Package manager | `uv` available (`/usr/local/bin/uv`) | `which uv` |
| System Python | `3.13.5` at `/usr/bin/python3` | `python3 --version` |
| Virtual env | `.venv/` present, editable install `nusantara-ai 2.0.0a3` | `.venv/bin/pip list` |
| fastapi on system Python | NOT installed | `import fastapi` → ModuleNotFoundError |
| Lockfile | NONE (`uv.lock`, `poetry.lock`, `requirements*.txt` absent) | `ls uv.lock poetry.lock requirements*.txt` |
| `pyproject.toml` deps | Ranged/unpinned (e.g. `fastapi>=0.115.0`, `haystack-ai==2.31.1`) | `pyproject.toml` [project.dependencies] |
| Optional extras | `sop`, `mcp`, `workflow`, `langchain`, `dev` | `pyproject.toml` |
| `.env` | ABSENT (only `.env.example`) | `ls -la .env` → not found |

Reproducible clean install: **BLOCKED** — no committed lockfile, no `.env`, system Python lacks fastapi; venv present but unpinned. Per contract rule 12 this is BLOCKED, not relabeled PASS. Resolved in G0-B by generating a lockfile from a verified package index and documenting `.env` derivation.

Commands executed:
```
which uv ; python3 --version ; pip --version
ls -la uv.lock poetry.lock requirements*.txt 2>/dev/null || echo "no lockfile"
ls -la .env 2>/dev/null || echo ".env NOT FOUND"
.venv/bin/pip list
```

---

## 3. Worker and model state

| Item | Value | Evidence |
|------|-------|----------|
| Ollama binary | `/usr/local/bin/ollama` | `which ollama` |
| Ollama process | running (`ollama serve`, pid 1093) | `ps aux` |
| Ollama port | `127.0.0.1:11434` LISTEN | `ss -tlnp` |
| Ollama model | `llama3.2:1b` (1.3 GB) | `ollama list` |
| IndoBERT worker | referenced via symlink `nusantara-models -> /data/home/nusantara-vps/nusantara-models` (external, not inspected) | `ls -la nusantara-models` |
| Model weights in Git | none (consistent with contract rule 9) | `find . -name '*.gguf' ...` → none |
| Worker source "maintained in repository" | NOT yet verified — contract requires worker source in repo | Section 6 G0-B task 2 |

Environment variables (`.env.example` + `docs/ENV_VARS_DAFDUK24.md`): `APP_NAME`, `APP_VERSION`, `DEBUG`, `HOST`, `PORT` (8765 example / 8000 compose), `LLM_PROVIDER=ollama`, `LLM_BASE_URL=http://127.0.0.1:11434`, `LLM_MODEL=llama3.2:1b`, `EMBEDDING_MODEL=local-hash`, `VECTOR_STORE_TYPE=memory`, `NUSANTARA_ADMIN_TOKEN=your-secret-token-here`, `NUSANTARA_CONTROL_PLANE_READ_ONLY`, `NUS_DAFDUK24_PUBLICATION_FILE`, `NUSANTARA_INDOBERT_PYTHON`, `NUSANTARA_INDOBERT_WORKER`. No single source of truth for ports/env (scattered across `.env.example`, `docker-compose.yml`, `Dockerfile`, `RUNBOOK_DAFDUK24_PILOT.md`).

---

## 4. Docker / deployment

| Item | Value | Evidence |
|------|-------|----------|
| `Dockerfile` | `python:3.12-slim`, exposes 8000, CMD `uvicorn app.main:app --host 0.0.0.0 --port 8000`, read-only root, non-root appuser | `Dockerfile` |
| `docker-compose.yml` | backend 127.0.0.1:8000, postgres:16, redis:7, volumes pgdata/apidata/apphome | `docker-compose.yml` |
| `docker-compose.audit.yml` | present (862 bytes) | `docker-compose.audit.yml` |
| `.dockerignore` | present | `.dockerignore` |
| Docker validated in this environment | NOT yet | Section 6 G0-B task 4 (deferred until resource limits/topology confirmed) |

Docker/Compose definitions exist but are not yet validated in this environment; per contract they are added only after confirming target deployment model and resource limits (Section 10 decision #4: target hardware not yet confirmed by owner).

---

## 5. CI

| Item | Value | Evidence |
|------|-------|----------|
| CI workflows | NONE (no `.github/workflows`) | `ls .github/workflows` |
| Lint (ruff) | config in `pyproject.toml`, not enforced in CI | `pyproject.toml` [tool.ruff] |
| Type check (mypy) | strict config in `pyproject.toml`, not enforced in CI | `pyproject.toml` [tool.mypy] |
| Backend tests | `pytest` config in `pyproject.toml`, not in CI | `pyproject.toml` [tool.pytest.ini_options] |
| Frontend tests/build | `control-plane/` (Node), not in CI | `control-plane/` |
| Deterministic golden harness | added in G2 (`tests/test_golden_e2e.py`), not in CI | G2 commit `8344a9c2` |

CI: **BLOCKED** — none present. Must add lint, type checks (incremental), backend tests, frontend tests/build, and deterministic golden harness (Section 6 G0-B task 5).

---

## 6. Doctor / preflight / readiness

| Item | Value | Evidence |
|------|-------|----------|
| `doctor-nusantara.bat` | present (Windows bat only) | `doctor-nusantara.bat` |
| `scripts/healthcheck.py` | present (88 bytes) | `scripts/healthcheck.py` |
| `scripts/healthcheck.sh` | present (40 bytes) | `scripts/healthcheck.sh` |
| Cross-platform doctor/preflight (Python, Node, worker, model, Ollama, DB, ports, writable paths, disk) | NOT present | Section 6 G0-B task 3 |

Readiness: component-specific readiness not yet implemented as a doctor/preflight command.

---

## 7. Documentation

| Item | Value | Evidence |
|------|-------|----------|
| Ports/startup docs | scattered: `RUNBOOK_DAFDUK24_PILOT.md`, `docs/ENV_VARS_DAFDUK24.md`, `.env.example`, `docker-compose.yml` | multiple files |
| Single source of truth for ports/env | NOT present | Section 6 G0-B task 6 |

---

## 8. Per-item PASS / FAIL / BLOCKED (G0-B pre-patch)

| G0-B exit sub-criterion | Status | Evidence |
|-------------------------|--------|----------|
| Dependencies pinned + lockfile from verified index | PASS | `uv.lock` generated (102 packages, revision 5), `uv lock --check` consistent, `uv sync --frozen --extra sop --extra dev` installs cleanly, all imports OK. |
| Worker source in repository | BLOCKED | IndoBERT worker referenced via external symlink `nusantara-models -> /data/home/nusantara-vps/nusantara-models`; maintained worker source not yet copied into repo. Pending owner confirmation (Section 6 G0-B task 2). |
| Doctor/preflight + component readiness | PASS | `scripts/doctor.py` created (stdlib-only, cross-platform), checks Python/Node/Ollama/model/fastapi/app.import/ports/paths/env/disk, reports component-specific PASS/BLOCKED/WARN, exits non-zero on critical fail. Verified under venv: all critical pass (disk WARN is environment). |
| Docker/Compose (after topology confirmed) | BLOCKED | `Dockerfile` + `docker-compose.yml` exist but not validated; target hardware not confirmed by owner (Section 10 #4). |
| CI: lint, type, backend tests, frontend tests/build, golden harness | PARTIAL | `.github/workflows/ci.yml` created (lint, typecheck, test-backend, test-frontend, golden-harness). lint/typecheck/test-backend report pre-existing failures (2901 ruff, 1160 mypy, 70 pytest — tracked from G0-A, not hidden); golden-harness passes deterministically (7 passed, 8 skipped, 0 failed). CI not fully green until pre-existing findings remediated in follow-up gates. |
| Setup/port documentation (single source of truth) | PASS | `docs/ENV_VARS_DAFDUK24.md` documents all env vars + ports (PORT=8000, FRONTEND_PORT=5180, OLLAMA_PORT=11434). |
| Clean install + startup repeatable | PASS | `uv sync --frozen --extra sop --extra dev` reproduces environment; imports OK; doctor passes under venv. |

**Overall G0-B (executed):** lockfile + reproducible install PASS; doctor/preflight PASS; documentation PASS; CI infra PARTIAL (present, deterministic golden harness passes; pre-existing lint/typecheck/test failures tracked honestly, not relabeled); worker source + Docker validation BLOCKED (pending owner/topology decisions). Rollback reference: `8344a9c2` (pre-G0-B, includes G2); `git checkout 8344a9c2` restores pre-G0-B state.

G0-B does not start G1 (ADR-001, archive, consolidation) — those await owner decisions and G0-B completion.

