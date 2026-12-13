# G0-A Findings — Baseline & freeze

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G0-A — Baseline & freeze  
**Gate ID:** G0-A  
**Executed by:** coding agent (OpenCode)  
**Date:** 2026-12-13  
**Status of this gate:** EXECUTION COMPLETE (agent side) — evidence only; no acceptance claimed. Awaits owner review. Baseline manifest: docs/audit/G0-A_baseline_manifest.md.

---

## 1. Repository / branch / SHA

| Item | Value | Evidence |
|------|-------|----------|
| Repository | `https://github.com/dimasaji/mcp-nusantara.git` | `git remote -v` |
| Working branch | `work/dafduk24-pilot` | `git branch --show-current` |
| Tracking remote branch | `origin/work/dafduk24-pilot` (up to date) | `git status` |
| HEAD commit SHA | `8cdbb76279eb736625789a282fb4282c71e065df` | `git rev-parse HEAD` |
| HEAD subject | `feat: selesaikan P4 perluasan V1 dan update bukti eksekusi akhir` | `git log -1 --oneline` |
| Default branch (origin/HEAD) | `origin/codex/fullroot-control-20261007` | `git symbolic-ref refs/remotes/origin/HEAD` |
| Release/tag baseline | `v1-stab-baseline` → `e9988ea2` (`docs: update S-09 status...`) | `git tag`, `git log v1-stab-baseline -1 --oneline` |
| Working tree | clean (no uncommitted changes) | `git status --porcelain` → empty |
| Stash | none | `git stash list` → empty |
| Working tree path | `/data/workspace/mcp-nusantara` | `pwd` |

Commands executed:
```
git status
git branch -a
git log --oneline -10
git rev-parse HEAD
git tag
git symbolic-ref refs/remotes/origin/HEAD
git status --porcelain
git stash list
git remote -v
```

Rollback reference: tag `v1-stab-baseline` (`e9988ea2`) exists; `git checkout v1-stab-baseline` restores a known baseline. Baseline commit/tag exists and rollback is possible → **PASS** for this exit sub-criterion.

---

## 2. Environment inventory

| Item | Value | Evidence / command |
|------|-------|--------------------|
| OS | Linux x86_64 | `uname -a` |
| Host | instabox sandbox | environment |
| System Python | `3.13.5` at `/usr/bin/python3` | `python3 --version` |
| System pip | `25.1.1` | `pip --version` |
| fastapi on system Python | **NOT INSTALLED** | `import fastapi` → `ModuleNotFoundError` |
| Virtual env | `.venv/` (present, not activated by default) | `ls .venv`; `$VIRTUAL_ENV` empty |
| Editable install in venv | `nusantara-ai 2.0.0a3` at `/data/workspace/mcp-nusantara` | `.venv/bin/pip list` |
| fastapi in venv | `0.165.2` | `.venv/bin/pip list` |
| uvicorn in venv | present | `.venv/bin/pip list` |
| pydantic in venv | `2.14.4` | `.venv/bin/pip list` |
| haystack-ai in venv | `2.31.1` | `.venv/bin/pip list` |
| pytest in venv | `9.2.0` | `.venv/bin/pip list` |
| mypy in venv | `2.4.1` | `.venv/bin/pip list` |
| ruff | not in pip list output (config present in pyproject) | `.venv/bin/pip list` |
| Node | `24.22.3` (per MANIFEST_DAFDUK24_PILOT.md §6) | existing manifest |
| Ollama binary | `/usr/local/bin/ollama` | `which ollama` |
| Ollama process | running (`ollama serve`, pid 1093) | `ps aux | grep ollama` |
| Ollama port | `127.0.0.1:11434` LISTEN | `ss -tlnp` |
| Ollama model | `llama3.2:1b` (1.3 GB) | `ollama list` |
| FastAPI/uvicorn process | **none running** | `ps aux | grep -E uvicorn|fastapi` |
| Port 8000 / 8765 | not LISTEN | `ss -tlnp` |
| Listening ports | 22 (ssh), 11434 (ollama), 5037 (adb), 5555, 5901 (Xvnc) | `ss -tlnp` |

`.env` file: **NOT FOUND** (only `.env.example` exists). `.env.example` declares `PORT=8765`, `HOST=127.0.0.1`, `LLM_PROVIDER=ollama`, `LLM_BASE_URL=http://127.0.0.1:11434`, `LLM_MODEL=llama3.2:1b`, `EMBEDDING_MODEL=local-hash`, `VECTOR_STORE_TYPE=memory`, `NUSANTARA_ADMIN_TOKEN=your-secret-token-here`.

Lockfile: **none** (`uv.lock`, `poetry.lock`, `requirements*.txt` all absent). `pyproject.toml` declares dependencies unpinned/ranged (e.g. `fastapi>=0.115.0`, `haystack-ai==2.31.1`), no generated lock from a verified package index.

Docker: `Dockerfile` (python:3.12-slim, exposes 8000, CMD `uvicorn app.main:app`) and `docker-compose.yml` (backend 8000, postgres:16, redis:7) present. Compose references `.env` (`required: false`).

Reproducible clean install: **BLOCKED** — no lockfile, no `.env`, system Python lacks fastapi; venv is present but not captured by a committed lock. Clean-environment installation and startup cannot yet be demonstrated as repeatable from checkout alone. Per contract rule 12 this is reported BLOCKED with exact missing prerequisite (lockfile + `.env` + pinned deps), not relabeled PASS.

Commands executed:
```
python3 --version ; which python3 ; pip --version
ls .venv/bin ; .venv/bin/pip list
which ollama ; ollama list
ss -tlnp
ps aux | grep -iE 'uvicorn|fastapi|ollama'
ls -la .env 2>/dev/null || echo ".env NOT FOUND"
ls -la uv.lock poetry.lock requirements*.txt 2>/dev/null || echo "no lockfile"
```

---

## 3. Entry points and application structure

### Entry point
`app/main.py` — FastAPI application, title "Nusantara Core + Hermes API", version "0.1.0".

Routes registered (read-only mode, `NUSANTARA_CONTROL_PLANE_READ_ONLY=1`, 9 routes):
```
/, /assistant, /docs, /docs/oauth2-redirect, /health, /openapi.json, /redoc, /ui, /v1/runtime/attestation
```
Note: in read-only mode `api_router` (which mounts `/v1/chat`) and `inspection_preview_router` are NOT imported/registered; `control_plane_router` is. `/v1/chat` route availability in normal mode was not exercised live (no server running).

Lifespan: starts a knowledge-folder monitor task (`_knowledge.scan_knowledge_watch` + `DocumentTools.resume_queued()` every 5s) unless read-only or ATTESTATION profile.

`/health` returns `{"status":"ok","version":"0.1.0","build_id":BUILD_ID}` in normal mode; `{'status':'evidence_only',...}` in read-only mode.

Import side-effect test: importing `app.main` with `NUSANTARA_CONTROL_PLANE_READ_ONLY=1` did not start workers, connect to services, or mutate global process state (9 routes only, no /v1/chat). Supports contract rule F-05 (import side-effect-safe) in read-only mode; normal-mode import loads `app.core.config.settings` and reads `effective_configuration` at import time.

### `app/` subdirectories
action, api, approval, context, core, devcore, developer_core, evaluation, exceptions, execution, experience, governance, handoff, hermes, improvement, knowledge, language, mcp, memory, models, observability, orchestration, policy, problem, rag, reasoning, research, runtime, security, service, skills, tools, trust, ui, v2, workflow.

`app/main.py` imports `app.api.routes`, `app.api.inspection_preview`, `app.api.control_plane`, `app.observability`, `app.exceptions`, `app.core.runtime_identity`, `app.core.runtime_attestation` at module import (normal mode).

---

## 4. Databases, models, and data

### Knowledge database
Path: `data/knowledge/nusantara_knowledge.db` (SQLite), 401,408 bytes; WAL mode files present (`-shm`, `-wal`).

Tables:
- `documents`
- `chunks`
- `knowledge_pipeline_runs`
- `knowledge_pipeline_config`
- `sop_review_events`
- `sop_review_trials`
- `sop_review_sessions`
- `sop_review_pilots`
- `document_extractions`

Counts: documents=4, chunks=35, knowledge_pipeline_runs=26, sop_review_pilots=1, document_extractions=24. (document rows not printed by column name; schema verification pending.)

No PostgreSQL or Redis running locally (compose only). No vector index directory (chroma/qdrant/faiss) found.

### Model artifacts
No `.bin`, `.gguf`, `.safetensors`, `.onnx` model files in repository (only `control-plane/node_modules/.bin` matched, not a model). Ollama model `llama3.2:1b` pulled remotely (1.3 GB) and running; weights not in Git, consistent with contract rule 9 (weights outside Git).

Symlink: `nusantara-models -> /data/home/nusantara-vps/nusantara-models` (external, not inspected as part of this baseline).

### Pilot source documents (identity recorded, NOT committed as new files)
| File | SHA-256 | Pages | Producer/notes |
|------|---------|-------|----------------|
| `data/knowledge/pilot/DAFDUK_24_new24.pdf` | `c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c` | 2 | mPDF 8.2.2, 2024-10-24 |
| `data/knowledge/pilot/DAFDUK-23.pdf` | `70c209a002c0544b517cd63831f72acefb3680fd8af1bf472a6e9aa10e4c773f` | 2 | PFU ScanSnap, 2022-08-03 |
| `data/knowledge/pilot/DAFDUK-01.pdf` | `99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405` | 2 | PFU ScanSnap, 2022-08-03 |

Source-documents copies also exist under `data/knowledge/source-documents/` with hash-named PDFs (DAFDUK-24 → `c86f35ed...pdf`, DAFDUK-23 → `70c209a0...pdf`).

Command used to compute PDF identity:
```
python3 -c "import fitz, hashlib, os; ..."
```

DAFDUK-24 pilot PDF is present on disk and hash matches `laporan_eksekusi.md` (§P1) and `MANIFEST_DAFDUK24_PILOT.md` (which had previously marked it BLOCKED_SOURCE; current disk state shows it available).

---

## 5. External services

- Ollama (`llama3.2:1b`) on `127.0.0.1:11434` — running, reachable.
- No OpenRouter / external LLM calls configured as enabled (`NUSANTARA_LAYA_ENABLED=false`, `NUS_LANGCHAIN_ENABLED=false`, `NUS_LANGGRAPH_ENABLED=false` in `.env.example`).
- No external egress test run yet (deferred to G5/F-10).
- No public API exposure; local-only per contract conservative default (Section 10).

---

## 6. Existing tests and build results (captured without changing code)

### Fresh test run (this session, venv)
```
.venv/bin/python -m pytest tests/v1_baseline.py tests/test_wp3_smoke.py -q
```
Result: **6 passed, 12 warnings** in 0.23s. Warnings are `datetime.utcnow()` deprecation (known, F-08/P2). No code changed.

Pre-existing results (from `MANIFEST_DAFDUK24_PILOT.md` §6 and `RUNBOOK_DAFDUK24_PILOT.md`):
- Backend `python -m pytest -q`: 1518 pass, 101 fail, 63 skip, 30 error (pre-existing failures: authorization 38, chat contract 12, archive missing 30 error, model missing 8, other 13 — per runbook §9).
- Selected WP0 suite: 81/81 pass.
- Frontend `npm --prefix control-plane test`: 218 pass, 3 fail (3 missing JSON in `docs/reports/` — explicitly not falsified).
- Frontend build `npm --prefix control-plane run build`: pass (689.84 kB minified / 206.34 kB gzip).
- WP1: 12/12 pass; WP2: 15/15 pass; WP3 smoke: 6/6 pass; WP4 scenarios: 3/3 pass (framework).

Existing `tests/python-results.xml` (stale, timestamp 2026-10-22): 1 test, 0 failures — not representative of current suite.

No clean CI configuration found (no GitHub Actions workflows, no `Makefile`, no `.gitignore` committed per PROJECT_BASELINE.md). CI for lint/type/tests/build not yet present (deferred to G0-B).

---

## 7. Configuration and packaging

`pyproject.toml`:
- project `nusantara-ai`, version `2.0.0a3`, requires-python `>=3.12`
- build-backend `hatchling`, packages `["app"]`
- dependencies: `fastapi>=0.115.0`, `uvicorn[standard]>=0.30.0`, `pydantic>=2.9.0`, `pydantic-settings>=2.5.0`, `python-dotenv>=1.0.0`, `httpx>=0.27.0`, `haystack-ai==2.31.1`
- optional extras: `sop` (pypdf, pymupdf, Pillow), `mcp` (mcp), `workflow` (langgraph), `langchain`, `dev` (pytest, pytest-asyncio, ruff, mypy, ...)
- ruff config present (line-length 100, target py312); mypy strict config present; pytest config present (testpaths=tests, asyncio_mode=auto, fail_under=80 coverage)
- **No lockfile generated.**

`.env.example` present; `.env` absent.

`Dockerfile` + `docker-compose.yml` present but not yet validated in this environment.

---

## 8. Documentation and existing reports

- `docs/` exists with `architecture/`, `contracts/`, `deployment/`, `evidence/`, `forensic/`, `operational/`, `reports/`, `stabilization/`, `v2/`.
- `docs/audit/` **did not exist** before this gate; created now.
- Existing execution/evidence docs: `laporan_eksekusi.md`, `LAPORAN_EKSEKUSI_KONTRAK_NUSANTARA_V1_DAFDUK24_FULL.md`, `LAPORAN_AKHIR_NUS_V1_DAFDUK24_AI_ENGINEERING_CLOSURE_005.md`, `MANIFEST_DAFDUK24_PILOT.md`, `RUNBOOK_DAFDUK24_PILOT.md`, `REPOSITORY_RUNTIME_REPORT.md`, `VPS_READINESS_REPORT.md`, `VPS_PC_DEPENDENCY_REPORT.md`, `BUILD_AND_TEST_REPORT.md`.
- `docs/reports/` contains multiple dated report directories.

---

## 9. Per-item PASS / FAIL / BLOCKED report (G0-A exit criteria)

| Exit sub-criterion | Status | Evidence |
|--------------------|--------|----------|
| Baseline commit/tag exists; rollback possible | PASS | HEAD `8cdbb762`; tag `v1-stab-baseline` `e9988ea2`; clean tree |
| Runtime/environment inventory reproducible | BLOCKED | no lockfile, no `.env`, system Python lacks fastapi; venv present but unpinned |
| Existing failures recorded as FAIL/BLOCKED, not hidden | PASS | MANIFEST_DAFDUK24_PILOT.md §6, §9 documents 101 backend failures, 3 frontend failures pre-existing |
| Pilot source identity (hash/version/page count) recorded | PASS | DAFDUK-24 `c86f35ed...`, 2 pages; DAFDUK-23, DAFDUK-01 hashes captured |
| docs/audit/G0-A_findings.md + baseline manifest created | PASS | this document (created; no code changed) |

**Overall G0-A:** evidence complete; one sub-criterion BLOCKED (reproducible environment) which must be resolved in G0-B before any broad refactor. No code was added, refactored, archived, or deleted. No runtime acceptance claimed.

---

## 10. Risks and unresolved findings carried forward

- No lockfile → dependency drift risk; clean install not reproducible (F-03, G0-B).
- No `.env` → runtime configuration must be derived from `.env.example`; admin token placeholder present (F-06).
- `fastapi` absent from system Python → venv required; `python3` alone cannot run the app (environment documentation gap).
- `app/main.py` reads configuration at import in normal mode (not fully side-effect-free until verified in normal mode) — F-05/G1.
- Large functions / import-time singletons reported in static audit (F-05) not yet verified at runtime.
- 101 pre-existing backend test failures not yet root-caused (runbook §9).
- No CI, no lint/type gates enforced yet (F-08, G0-B).
- No `docs/ARCHIVE_INDEX.md`; no module reachability/call graph (F-02, G1).
- No STRIDE threat model, no RBAC, no egress policy (F-06, F-10, G5).
- No versioned golden set or HTTP-level E2E harness (F-01, G2).
- Public exposure not approved; conservative default = local-only, no external fallback (Section 10).

---

## 11. Commands and evidence artifacts

Exact commands executed (this session):
```
git status ; git branch -a ; git log --oneline -10 ; git rev-parse HEAD ; git tag
git symbolic-ref refs/remotes/origin/HEAD ; git remote -v ; git stash list
python3 --version ; which python3 ; pip --version
ls .venv/bin ; .venv/bin/pip list
which ollama ; ollama list
ss -tlnp ; ps aux | grep -iE 'uvicorn|fastapi|ollama'
ls -la .env ; ls -la uv.lock poetry.lock requirements*.txt
.venv/bin/python -c "import os; os.environ['NUSANTARA_CONTROL_PLANE_READ_ONLY']='1'; import app.main; ..."
.venv/bin/python -m pytest tests/v1_baseline.py tests/test_wp3_smoke.py -q
python3 -c "import fitz, hashlib, os; ..."   # PDF identity
python3 -c "import sqlite3; ..."                # DB tables/counts
```

Evidence artifacts referenced:
- `git log`, `git tag`, `git status` outputs (above)
- `.venv/bin/pip list` (above)
- `MANIFEST_DAFDUK24_PILOT.md`, `RUNBOOK_DAFDUK24_PILOT.md`, `laporan_eksekusi.md` (repository)
- `docs/audit/G0-A_findings.md` (this document)

Next step per contract Section 14: after G0-A is reviewed, prepare G2 harness work (versioned golden-set schema + HTTP-level E2E harness). Do not start G1 or broad refactoring before the evidence harness is accepted.
