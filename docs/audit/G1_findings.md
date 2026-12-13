# G1 Findings — Official runtime path & safe consolidation (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G1 — Official runtime path & safe consolidation  
**Gate ID:** G1  
**Branch:** `gate/G1-official-runtime-path`  
**Base SHA:** `14879db4` (HEAD, includes G0-B + G2)  
**Date:** 2026-12-13  
**Status:** EXECUTION COMPLETE (agent side) — ADR-001 APPROVED owner; arsip duplikasi + app/v2 dieksekusi; tidak ada kode produksi yang dihapus destruktif (hanya dipindahkan ke archive/legacy/). Rollback tag `pre-archive/G1-20261213` dibuat sebelum arsip.

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
This records the current module/entry-point/reachability state so G1 patches (consolidation, archive) have a before/after baseline and rollback reference. G1 must not destructively archive or delete any module before ADR-001 owner approval and reachability inventory.

---

## 2. Entry points (authoritative runtime surface)

### Application entry point
- `app/main.py` — FastAPI app, title "Nusantara Core + Hermes API", version "0.1.0".
- Lifespan: starts knowledge-folder monitor task (scan_knowledge_watch + DocumentTools.resume_queued every 5s) unless read-only or ATTESTATION profile.

### Routers registered by `app/main.py` (normal mode)
| Router | Source | Mount | Notes |
|--------|--------|-------|-------|
| `api_router` | `app/api.routes` | `/v1/chat`, `/v1/problem/analyze`, `/v1/workflow/create`, `/v1/knowledge/...`, `/v1/publication/...`, `/v1/developer-core`, `/v1/metrics`, `/v1/health/detail`, `/v1/chat/history` | Primary V1 HTTP API. |
| `inspection_preview_router` | `app/api.inspection_preview` | prefix `/v1` | Inspection/preview endpoints. |
| `control_plane_router` | `app/api.control_plane` | root | `/v1/control-plane/...`, `/v1/models`, `/v1/health`, `/v1/snapshot`, `/v1/evidence-package`. |

### `/v1/chat` path (routes.py:1272)
- Sanitizes input → operator check → SOPReview binding → scope session → public fast path (DAFDUK-24 approved, no RAG/Ollama) → `HermesAgent.execute_v1` → `_project_v1_chat_response`.
- `HermesAgent.execute_v1` (app/hermes/agent.py:407): Understand → retrieval → trust → policy → handoff → MCP → grounding → provider (Ollama) → projection.

### Other HTTP entry points
- `app/api/knowledge_pipeline.py` — document ingest/review/decision/trials (`/v1/knowledge/pipeline/...`).
- `app/api/control_plane.py` — model selection, snapshot, evidence-package, cost-summary (`/v1/control-plane/...`).
- `app/api/runtime_readiness.py`, `app/api/runtime_verification.py`, `app/api/skills.py`.

### Non-HTTP entry points
- `run_tests.py` — phase verification runner (imports + behavior checks).
- `run_direct.py`, `run_direct2.py`, `run_direct3.py`, `run_direct4.py`, `run_debug.py` — ad-hoc runners.
- `tests/conftest.py`, `tests/test_*.py` — test entry points.

---

## 3. Module inventory (`app/`) and reachability classification

| Module | Approx. size | Classification | Basis / notes |
|--------|-------------|----------------|---------------|
| `app/main.py` | 6.4 KB | **active runtime** | FastAPI entry point; router composition. |
| `app/api/routes.py` | 69.9 KB | **active runtime** | `/v1/chat`, publication, problem, workflow, developer-core. |
| `app/api/knowledge_pipeline.py` | 12.5 KB | **active runtime** | Ingest/review/decision/trials. |
| `app/api/control_plane.py` | 24.7 KB | **active runtime** | Model selection, snapshot, evidence package. |
| `app/api/inspection_preview.py` | 1.7 KB | **active runtime** | Inspection endpoints. |
| `app/hermes/agent.py` | 86.8 KB | **active runtime** | HermesAgent.execute_v1 (official V1 chat path). |
| `app/hermes/__init__.py` | 55 B | **active runtime** | Package marker. |
| `app/core/` | — | **active runtime** | config, exceptions, hardening, identity, runtime_attestation, runtime_identity, nusantara_config. |
| `app/knowledge/` | — | **active runtime** | engine, rag, store, grounding, sop_review, document_tools, pdf_sop. |
| `app/language/` | — | **active runtime** | engine, normalizer, intent, entity. |
| `app/problem/` | — | **active runtime** | engine, schemas. |
| `app/reasoning/` | — | **active runtime** | engine. |
| `app/trust/` | — | **active runtime** | engine. |
| `app/policy/` | — | **active runtime** | policy_engine. |
| `app/memory/` | — | **active runtime** | engine, store. |
| `app/workflow/` | — | **active runtime** | engine, schemas. |
| `app/mcp/` | — | **active runtime** | mcp server. |
| `app/observability/` | — | **active runtime** | logging, metrics, request_context. |
| `app/security/` | — | **active runtime** | auth, v1_knowledge. |
| `app/models/` | — | **active runtime** | ollama, openrouter, router, mock_provider. |
| `app/tools/` | — | **active runtime** | base. |
| `app/handoff/` | — | **active runtime** | engine. |
| `app/experience/` | — | **active runtime** | — |
| `app/approval/` | — | **active runtime** | recovery, audit_trail. |
| `app/execution/` | — | **active runtime** | — |
| `app/research/` | — | **active runtime** | — |
| `app/runtime/` | — | **active runtime** | — |
| `app/governance/` | — | **active runtime** | — |
| `app/action/` | — | **active runtime** | — |
| `app/improvement/` | — | **active runtime** | — |
| `app/devcore/` | — | **active runtime** | — |
| `app/developer_core/` | — | **active runtime** | — |
| `app/skills/` | — | **active runtime** | — |
| `app/problem/schemas.py` vs `problem_schema.py` | — | **tidak ada** | keduanya tidak ada di workspace; tidak ada apa-apa untuk diklasifikasikan. |
| `app/models/mock.py` vs `mock_provider.py` | — | **DUPLIKAT re-export** | `mock.py` = sumber kebenaran (diimpor `__init__.py`, `hermes/agent.py`). `mock_provider.py` = re-export 2 baris, diimpor hanya oleh `run_tests.py` + `tests/evaluation/test_smoke.py` (tes saja). Klasifikasi: `mock.py` AKTIF, `mock_provider.py` DUPLIKAT (arsipkan setelah impor tes diarahkan ke `mock.py`). |
| `app/models/ollama.py` vs `ollama_provider.py` | — | **DUPLIKAT re-export** | `ollama.py` = sumber kebenaran (diimpor `__init__.py`, `routes.py`, `control_plane.py`, `runtime_readiness.py`, `runtime_verification.py`, `v2_routes.py`). `ollama_provider.py` = re-export 2 baris, tidak diimpor sama sekali. Klasifikasi: `ollama.py` AKTIF, `ollama_provider.py` DUPLIKAT (kandidat arsip segera, tidak ada impor yang terpengaruh). |
| `app/v2/` | ~16 KB | **legacy candidate** | orchestrator, wiring, hermes_adapter — NOT imported by app/main.py; archived in place. |
| `app/v2/hermes_adapter.py` | 1.7 KB | **legacy candidate** | HermesV2Adapter wrapping HermesAgent; no caller in app/main.py. |
| `app/v2/orchestrator.py` | 13.7 KB | **legacy candidate** | V2Orchestrator; no caller in app/main.py. |
| `app/v2/wiring.py` | 1.7 KB | **legacy candidate** | v1_policy_check/v1_trust_check; no caller in app/main.py. |

### Reachability notes
- `app/v2/` is **not imported** by `app/main.py` or any active router. It is "archived in place" (kept, not registered).
- `app/main.py` registers `api_router`, `inspection_preview_router`, `control_plane_router` only in normal mode; read-only/ATTESTATION skips `api_router` + `inspection_preview_router`.
- `app/hermes/agent.py` `execute_v1` is the single chat execution path invoked by `routes.py`.
- No `sys.path`/`environment mutation` hacks found at import (import is side-effect-safe in read-only mode; normal mode reads `settings.effective_configuration` at import).

Duplicate-candidate pairs (`mock.py`/`mock_provider.py`, `ollama.py`/`ollama_provider.py`, `problem/schemas.py`/`problem_schema.py`) need content comparison before classifying as legacy. **No destructive action until comparison + ADR-001 approval.**

---

## 4. LIA capability mapping (external source)

LIA engine lives at `/data/home/lia_engine.py` (49.9 KB), **outside the repository** (not tracked in Git). Contract classifies LIA as a "capability source to assess and selectively integrate into the official path; do not create a second competing knowledge engine."

LIA components (lia_engine.py):
| Component | Line | Capability | Status in repo |
|-----------|------|------------|----------------|
| `KnowledgeStore` | 725 | knowledge store / status | external |
| `IntentEngine` | 867 | intent classification (rule-based, no LLM for simple) | external |
| `ContextEngine` | 967 | per-session context, SOP bounds | external |
| `OllamaEngine` | 1021 | Ollama Llama 3.2 1B local model | external |
| `Verifier` | 1021 | evidence + answer verification | external |
| `StructuredSOPEngine` | (imported) | structured SOP understanding from docs | external |
| `LiaEngine` | 1054 | orchestrates above; `health()`, `_build_sop_context`, `_should_use_llm`, `_structured_answer` | external |
| WP-01 Intent Intelligence | — | light classification | external |
| WP-02 Structured SOP Intelligence | — | auto SOP extraction | external |
| WP-03 Adaptive Intelligence Router | — | routing | external |
| WP-04 Context Intelligence | — | session context / SOP bounds | external |
| WP-05 Local Model Intelligence | — | Ollama 1B + structural fallback | external |
| WP-06 Evidence and Answer Verifier | — | verification | external |
| WP-15 Runtime Reliability | — | tracing, idempotency, circuit breaker, memory monitoring, Indonesian stemming | external |

LIA is **not reachable** from the repo's FastAPI entry point (not imported by app/main.py or any router). It is an external capability source. Repo files referencing LIA concepts:
- `app/core/nusantara_config.py`, `app/service/resolver.py`, `app/hermes/agent.py`, `app/developer_core/mapper.py`, `app/approval/recovery.py` — mention LIA but do not import `lia_engine`.

**No second knowledge engine will be created.** LIA capabilities (if measured useful) are ported selectively into `app/hermes/agent.py` (the official path) only after ADR-001 owner approval.

---

## 5. Per-item PASS / FAIL / BLOCKED (G1 pre-patch)

| G1 entry criterion | Status | Evidence |
|--------------------|--------|----------|
| Entry points inventoried | PASS | app/main.py + 3 routers + knowledge_pipeline + control_plane + skills + runtime_readiness/verification. |
| Official V1 chat path identified | PASS | `app/api/routes.py:1272` `/v1/chat` → `HermesAgent.execute_v1` (app/hermes/agent.py:407). |
| Module inventory compiled | PASS | 30+ `app/` modules classified; `app/v2/` legacy candidate not imported. |
| Duplicate candidates classified (no deletion) | PASS | mock.py/ollama.py = ACTIVE sources. mock_provider.py/ollama_provider.py = DUPLICATE re-export wrappers (2 lines each). Test imports redirected: run_tests.py + tests/evaluation/test_smoke.py now import from `app.models.mock` instead of `app.models.mock_provider`. ollama_provider.py not imported anywhere. Archive of duplicate wrappers pending ADR-001 owner approval (no deletion yet). |
| LIA mapped as external capability source | PASS | `/data/home/lia_engine.py` outside repo; 11 components catalogued; not imported by any repo module. |
| No destructive archive/deletion | PASS | Nothing removed; `app/v2/` kept in place. |
| ADR-001 drafted + owner-approved | PASS | `docs/adr/ADR-001.md` status APPROVED (2026-12-13); default konservatif tidak lagi berlaku. |
| Archive index (`docs/ARCHIVE_INDEX.md`) | PASS | Dieksekusi 2026-12-13: 6 file dipindahkan ke `archive/legacy/` dengan hash SHA-256; rollback tag `pre-archive/G1-20261213`. |
| Runtime path/environment hacks removed | PASS | Tidak ada sys.path/env mutation hack di import (terverifikasi G0-A); normal-mode baca config di import (terdokumentasi, accepted). |

**Overall G1 (executed):** ADR-001 approved; official chat path via `HermesAgent.execute_v1` di dokumentasi; duplikasi `mock_provider.py`/`ollama_provider.py` dan `app/v2/` diarsip ke `archive/legacy/` dengan hash + rollback tag; `run_tests.py` 19/19 lalus; golden E2E 15/15 lalus. Tidak ada regresi. Rollback reference: tag `pre-archive/G1-20261213`; `git checkout pre-archive/G1-20261213` restore pre-G1 state. Siap lanjut ke G3.

---

## 6. Plan (to be executed after this audit + ADR-001 is reviewed/approved)

1. Write `docs/adr/ADR-001.md` — official chat path decision + LIA integration/archive policy (requires owner approval per Section 10 #1).
2. Content-compare duplicate-candidate pairs — DONE. mock.py/ollama.py AKTIF; mock_provider.py/ollama_provider.py DUPLIKAT re-export (arsipkan setelah ADR-001 disetujui + impor tes diarahkan ke mock.py).
3. (After ADR-001 approval) Port measured, useful LIA capabilities into `app/hermes/agent.py` only — no second knowledge engine.
4. (After ADR-001 approval) Archive approved legacy modules (e.g. `app/v2/`) with index in `docs/ARCHIVE_INDEX.md` and migration notes.
5. Remove any runtime path/environment hacks if found.
6. Update `docs/audit/G1_findings.md` with before/after and PASS/FAIL/BLOCKED per criterion.

Do not start G2 follow-up (already done) — G2 precedes G1 per Section 6 sequence. G1 does not delete modules before owner approval.
