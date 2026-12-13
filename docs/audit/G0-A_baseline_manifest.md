# Baseline Manifest — G0-A (NUS-V1-FS-CONTRACT-002 v1.1.0)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G0-A — Baseline & freeze  
**Gate ID:** G0-A  
**Executed by:** coding agent (OpenCode)  
**Date:** 2026-12-13  
**Status:** Execution complete; evidence only; no acceptance claimed. Awaits owner review.  
**Source:** docs/audit/G0-A_findings.md

---

## 1. Repository / branch / SHA

| Item | Value |
|------|-------|
| Repository | https://github.com/dimasaji/mcp-nusantara.git |
| Working branch (execution) | `gate/G1-official-runtime-path` |
| HEAD commit SHA | `dd9efc3ba5860c4b2dab2b7acbe41b971acb0a99` |
| HEAD subject | docs: record test import redirection in G1 findings |
| Default branch (origin/HEAD) | `origin/codex/fullroot-control-20261007` |
| Release/tag baseline | `v1-stab-baseline` → `e9988ea2` |
| Working tree | clean |
| Stash | none |
| Working tree path | /data/workspace/mcp-nusantara |

Rollback reference: tag `v1-stab-baseline` (`e9988ea2`); `git checkout v1-stab-baseline` restores a known baseline.

## 2. Environment inventory

| Item | Value |
|------|-------|
| OS | Linux x86_64 (instabox sandbox) |
| System Python | 3.13.5 at /usr/bin/python3 (fastapi NOT installed) |
| Virtual env | .venv/ present, editable install nusantara-ai 2.0.0a3 |
| fastapi in venv | 0.165.2 |
| uvicorn in venv | present |
| pydantic in venv | 2.14.4 |
| haystack-ai in venv | 2.31.1 |
| pytest in venv | 9.2.0 |
| mypy in venv | 2.4.1 |
| ruff | config present in pyproject.toml (not in pip list) |
| Node | 24.22.3 |
| Ollama binary | /usr/local/bin/ollama |
| Ollama process | running (ollama serve, pid 1093) |
| Ollama port | 127.0.0.1:11434 LISTEN |
| Ollama model | llama3.2:1b (1.3 GB) |
| FastAPI/uvicorn process | none running |
| Port 8000 / 8765 | not LISTEN |
| Listening ports | 22 (ssh), 11434 (ollama), 5037 (adb), 5555, 5901 (Xvnc) |

.env file: NOT FOUND (only .env.example).  
Lockfile: NONE (uv.lock, poetry.lock, requirements*.txt absent).  
Reproducible clean install: BLOCKED (no lockfile, no .env, system Python lacks fastapi). Carried to G0-B.

## 3. Entry points and application structure

- Entry point: app/main.py — FastAPI, title "Nusantara Core + Hermes API", version "0.1.0".
- Read-only mode routes (9): /, /assistant, /docs, /docs/oauth2-redirect, /health, /openapi.json, /redoc, /ui, /v1/runtime/attestation
- Normal mode registers api_router (/v1/chat, /v1/problem/analyze, /v1/workflow/create, /v1/knowledge/..., /v1/publication/..., /v1/developer-core, /v1/metrics, /v1/health/detail, /v1/chat/history), inspection_preview_router, control_plane_router.
- /v1/chat at app/api/routes.py:1272 → HermesAgent.execute_v1 (app/hermes/agent.py:407).
- Lifespan: starts knowledge-folder monitor task every 5s unless read-only/ATTESTATION.
- Import side-effect test (read-only): importing app.main did not start workers, connect to services, or mutate global process state.

app/ subdirectories: action, api, approval, context, core, devcore, developer_core, evaluation, exceptions, execution, experience, governance, handoff, hermes, improvement, knowledge, language, mcp, memory, models, observability, orchestration, policy, problem, rag, reasoning, research, runtime, security, service, skills, tools, trust, ui, v2, workflow.

## 4. Databases, models, and data

- Knowledge DB: data/knowledge/nusantara_knowledge.db (SQLite, WAL), 401,408 bytes.
- Tables: documents(4), chunks(35), knowledge_pipeline_runs(60), knowledge_pipeline_config(1), sop_review_events(171), sop_review_trials(26), sop_review_sessions(38), sop_review_pilots(2), document_extractions(30).
- No PostgreSQL/Redis running locally. No vector index directory (chroma/qdrant/faiss). No chunk_embeddings table.
- No .bin/.gguf/.safetensors/.onnx model files in repository.
- Ollama model llama3.2:1b pulled remotely (1.3 GB); weights outside Git (contract rule 9).
- Symlink: nusantara-models -> /data/home/nusantara-vps/nusantara-models (external, IndoBERT worker).

Pilot source documents (identity recorded, NOT committed):
| File | SHA-256 | Pages |
|------|---------|-------|
| data/knowledge/pilot/DAFDUK_24_new24.pdf | c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c | 2 |
| data/knowledge/pilot/DAFDUK-23.pdf | 70c209a002c0544b517cd63831f72acefb3680fd8af1bf472a6e9aa10e4c773f | 2 |
| data/knowledge/pilot/DAFDUK-01.pdf | 99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405 | 2 |

## 5. External services

- Ollama (llama3.2:1b) on 127.0.0.1:11434 — running, reachable.
- No OpenRouter / external LLM enabled (NUSANTARA_LAYA_ENABLED=false, etc.).
- No public API exposure; local-only per conservative default (Section 10).

## 6. Existing tests and build results (captured without changing code)

- Fresh run: .venv/bin/python -m pytest tests/v1_baseline.py tests/test_wp3_smoke.py -q → 6 passed, 12 warnings.
- Pre-existing backend pytest: 1518 pass, 101 fail, 63 skip, 30 error (authorization 38, chat contract 12, archive missing 30 error, model missing 8, other 13).
- Selected WP0 suite: 81/81 pass. Frontend test: 218 pass, 3 fail (3 missing JSON in docs/reports/). Frontend build: pass.
- WP1: 12/12; WP2: 15/15; WP3 smoke: 6/6; WP4 scenarios: 3/3.
- No CI configuration (no .github/workflows). Deferred to G0-B.

## 7. Configuration and packaging

- pyproject.toml: project nusantara-ai 2.0.0a3, requires-python >=3.12, build-backend hatchling, packages ["app"].
- Dependencies: fastapi>=0.115.0, uvicorn[standard]>=0.30.0, pydantic>=2.9.0, pydantic-settings>=2.5.0, python-dotenv>=1.0.0, httpx>=0.27.0, haystack-ai==2.31.1.
- Extras: sop (pypdf, pymupdf, Pillow), mcp (mcp), workflow (langgraph), langchain, dev (pytest, pytest-asyncio, ruff, mypy, ...).
- No lockfile generated. .env.example present; .env absent.
- Dockerfile + docker-compose.yml present but not validated.

## 8. Per-item PASS / FAIL / BLOCKED (G0-A exit criteria)

| Exit sub-criterion | Status | Evidence |
|--------------------|--------|----------|
| Baseline commit/tag exists; rollback possible | PASS | HEAD dd9efc3b; tag v1-stab-baseline e9988ea2; clean tree |
| Runtime/environment inventory reproducible | BLOCKED | no lockfile, no .env, system Python lacks fastapi; venv unpinned → G0-B |
| Existing failures recorded as FAIL/BLOCKED, not hidden | PASS | MANIFEST_DAFDUK24_PILOT.md §6, §9 |
| Pilot source identity recorded | PASS | DAFDUK-24/23/01 hashes + page counts captured |
| docs/audit/G0-A_findings.md + baseline manifest created | PASS | this manifest + G0-A_findings.md |

**Overall G0-A:** evidence complete; one sub-criterion BLOCKED (reproducible environment) resolved in G0-B. No code added, refactored, archived, or deleted. No runtime acceptance claimed. Execution side complete; awaiting owner review.
