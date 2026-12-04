# VPS ARCHITECTURE AUDIT — NUSANTARA V1

**Contract:** NUSANTARA V1 VPS MIGRATION
**Phase:** 1 — Read-only Architecture Audit
**Date:** 2026-11-12
**Repository:** C:\Users\dmaza\mcp-starter
**Branch:** codex/fullroot-control-20261007
**HEAD:** c3ac1669

---

## 1. Repository Structure

- **Root:** C:\Users\dmaza\mcp-starter
- **Git branch:** codex/fullroot-control-20261007
- **Git HEAD:** c3ac1669
- **Working tree:** clean (no uncommitted tracked changes)
- **Untracked:** .venv-laya/, docs/audit/, nusantara-models/, output/, scripts/Audit-SOP.ps1, service/, Modelfile, where, whoami

## 2. Backend Entry Point

- **File:** app/main.py
- **Framework:** FastAPI + Uvicorn
- **Startup:** `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- **Config:** app/core/config.py (Settings via pydantic)
- **Composition:** settings.effective_configuration → KnowledgeEngine, Hermes, etc.

## 3. Frontend

- **Directory:** control-plane/
- **Framework:** React + Vite + TypeScript
- **Entry:** control-plane/src/main.tsx
- **Build:** `npm run build` (outputs to control-plane/dist/)
- **Dev port:** 5180
- **Production:** Static files served by Caddy/nginx

## 4. API Routes

### Core Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /v1/health | Health check |
| GET | /v1/health/detail | Detailed health (Ollama, model) |
| POST | /v1/chat | Chat with grounding |
| GET | /v1/chat/history | Chat history |
| POST | /v1/knowledge/search | Knowledge search |
| POST | /v1/knowledge/pipeline/documents | Upload document |
| GET | /v1/knowledge/pipeline/status | Pipeline status |
| GET | /v1/knowledge/pipeline/reviews/{id} | Review detail |
| POST | /v1/knowledge/pipeline/reviews/{id}/process | Trigger extraction |
| POST | /v1/knowledge/pipeline/reviews/{id}/metadata | Confirm metadata |
| POST | /v1/knowledge/pipeline/reviews/{id}/decision | Approve/reject/defer |
| GET | /v1/knowledge/pipeline/reviews/{id}/source | Source file download |
| POST | /v1/knowledge/pipeline/reviews/{id}/citation | Citation PDF |
| GET | /v1/knowledge/pipeline/runs/{id}/retry | Retry failed extraction |

## 5. Database

- **Engine:** SQLite (via SQLiteVectorStore)
- **Path:** data/knowledge/nusantara_knowledge.db
- **Size:** 55.3 MB
- **Tables:** documents (64), chunks (721), knowledge_pipeline_runs (175), knowledge_pipeline_config (1), sop_review_events (712), sop_review_trials (144), sop_review_sessions (55), sop_review_pilots (14), document_extractions (193)

### Source Documents
- **Directory:** data/knowledge/source-documents/
- **Count:** 60 files
- **Total size:** 54.6 MB

## 6. OCR/Docling Dependencies

- **Docling venv:** .venv-docling/ (Python with docling, torch, etc.)
- **Docling models:** nusantara-models/docling/ (TableFormer, layout, etc.)
- **Tesseract:** C:/Program Files/Tesseract-OCR/tesseract.exe
- **Languages:** ind + eng
- **PSM:** 6
- **Table mode:** accurate (cell_matching=True)
- **Preprocessing:** disabled (threads=1 for stability)
- **Timeout:** 900s

## 7. Environment Variables (names only)

From .env.example (26 variables):
APP_NAME, APP_VERSION, DEBUG, HOST, PORT, LLM_PROVIDER, LLM_CONTEXT_TOKENS, LLM_BASE_URL, LLM_MODEL, CONTEXT_WINDOW_SIZE, SESSION_TIMEOUT_MINUTES, EMBEDDING_MODEL, VECTOR_STORE_TYPE, CHUNK_SIZE, CHUNK_OVERLAP, RETRIEVAL_TOP_K, PRIVACY_FILTER_ENABLED, LOG_LEVEL, NUSANTARA_LAYA_ENABLED, NUSANTARA_LAYA_BASE_URL, NUSANTARA_LAYA_TIMEOUT_S, NUSANTARA_LAYA_MIN_PROBABILITY, NUSANTARA_LAYA_MIN_MARGIN, NUSANTARA_ADMIN_TOKEN, NUS_LANGCHAIN_ENABLED, NUS_LANGGRAPH_ENABLED

## 8. Authentication & Authorization

- **Admin token:** NUSANTARA_ADMIN_TOKEN (shared, not per-user)
- **Mechanism:** hmac.compare_digest (fail-closed)
- **Source:** .env file or environment variable
- **Session binding:** sop_review_sessions table
- **Pilot gating:** is_pilot() checks document metadata/title

## 9. Provider Configuration

- **Current:** Ollama (gemma3n:e2b-it-q4_K_M)
- **OpenRouter:** Provider exists, not configured (no API key)
- **Cost governance:** CostLedger with $1.00 budget, $0.05 per-request cap
- **Feature flags:** NUS_LANGCHAIN_ENABLED=false, NUS_LANGGRAPH_ENABLED=false

## 10. Ports & Services

| Port | Service | Public? |
|---|---|---|
| 8000 | Backend (FastAPI) | No (internal) |
| 5180 | Frontend (Vite dev) | No (internal) |
| 11434 | Ollama | No (internal) |
| 8765 | (configured but not used) | No |

## 11. Background Workers

- Docling: ThreadPoolExecutor(max_workers=1)
- IndoBERT: subprocess (nusantara-models/.venv)
- Haystack: cleaning pipeline (in-process)

## 12. Test Suite

- 149 test files in tests/
- Key tests: test_knowledge_pipeline, test_sop_review, test_langchain_adapter, test_langgraph_workflow, test_langchain_hardening, test_backend_runtime_fixture
- Control plane: tests/ in control-plane/ (Vitest)

## 13. Dependencies

- Python: 3.13 (main venv), 3.13 (docling venv)
- Node.js: (for frontend)
- Ollama: installed, models: gemma3n, llama3.2:1b, tinyllama
- Tesseract: installed (ind+eng)
- pymupdf, cv2, numpy: for OCR preprocessing

## 14. VPS Requirements

- **OS:** Ubuntu 24.04 LTS
- **CPU:** 4 vCPU
- **RAM:** 8 GB (minimum), 12-16 GB recommended
- **Storage:** 100-150 GB NVMe
- **Docker:** Engine + Compose
- **Reverse proxy:** Caddy (HTTPS)

## 15. Blockers for VPS Migration

1. **No Dockerfile** — needs to be created
2. **No Docker Compose** — needs to be designed
3. **No .env for production** — needs secrets management
4. **Docling venv** — needs to be containerized
5. **Tesseract** — needs to be installed in container
6. **Ollama** — needs to run in container or as separate service
7. **Frontend build** — needs production build (dist/)
8. **Database migration** — SQLite to PostgreSQL? Or keep SQLite?
9. **Backup/restore** — needs scripts
10. **Health checks** — need to be defined for containers

---

**Status: PASS (Phase 1 audit complete, no changes made)**

**Next step: Awaiting operator approval for Phase 2 (Deployment Design).**
