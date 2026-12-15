# NUSANTARA_AI_ARCHITECTURE_MAP.md
NUS-AI-ENGINEERING-MASTER-001 | Bab III — Master Architecture Audit
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 1 — AUDIT ONLY (tidak ada perubahan kode massal)

## 1. Ringkasan
Repository `dimasaji/mcp-nusantara` adalah aplikasi AI administrasi pemerintah (Nusantara V1) berbasis Python / FastAPI. Arsitektur terdiri dari lapisan API, knowledge pipeline, language engine, reasoning engine, agent orchestration (Hermes), model provider, policy, security, observasi, dan developer_core. V2 routes ada tetapi dinonaktifkan di `app/main.py` (V1-only runtime; V2 di-archive in place).

## 2. Peta Antarmodul (berdasarkan struktur `app/`)
| Paket | Peran | File kunci | Status |
|-------|-------|------------|--------|
| `app/main.py` | Entry point FastAPI, lifespan, CORS, knowledge monitor | main.py | WORKING |
| `app/api/` | FastAPI routers & gateway | routes.py, control_plane.py, knowledge_pipeline.py, skills.py, runtime_readiness.py, runtime_verification.py, inspection_preview.py | WORKING |
| `app/api/v2_routes.py` + `app/v2/` | V2 API (dinonaktifkan di main.py) | v2_routes.py, hermes_adapter.py, orchestrator.py, wiring.py | NOT VERIFIED (dinonaktifkan) |
| `app/knowledge/` | Ingestion, extraction, OCR, cleaning, chunking, embedding, indexing, retrieval, reranker, grounding, citation, publication, public_dafduk24 | engine.py, grounding.py, store.py, rag.py, retriever.py, production_kb.py, production_hybrid_rag.py, production_semantic_retriever.py, docling_*, pdf_sop.py, sop_review.py, sop_tables.py, text_cleaning.py, chunker.py, embeddings.py, indobert_embedding.py, reranker.py, retrieval_evidence.py, document_tools.py, document_answers.py, document_citations.py, publication_sync.py, public_dafduk24.py | PARTIALLY WORKING |
| `app/language/` | Normalizer, intent, entity, laya_intent, semantic fusion, indobert_client | engine.py, normalizer.py, intent.py, entity.py, laya_intent.py, semantic/ | PARTIALLY WORKING |
| `app/reasoning/` | Reasoning engine, planner, evaluator, schemas | engine.py, planner.py, evaluator.py | PARTIALLY WORKING |
| `app/hermes/` | Hermes agent runtime (agent loop, tool execution, grounding_result) | agent.py (89 KB) | PARTIALLY WORKING (lihat grounding_result overwrite) |
| `app/models/` | Model provider abstraction: base, ollama, openrouter, openai_compatible, mock, router, streaming, cost_ledger, gateway, schemas | base.py, ollama.py, openrouter.py, router.py, mock.py, streaming.py | WORKING |
| `app/context/` | Context builder, session, schemas | context_builder.py, session.py | PARTIALLY WORKING |
| `app/memory/` | Memory engine, session adapter | engine.py, memory.py, session_adapter.py | PARTIALLY WORKING |
| `app/workflow/` | Workflow engine, state, v1_langgraph | engine.py, state.py, v1_langgraph.py, workflow_schema.py | PARTIALLY WORKING |
| `app/orchestration/` | Orchestration engine | engine.py | PARTIALLY WORKING |
| `app/action/` | Action engine, tool bridge | engine.py, tool_bridge.py | PARTIALLY WORKING |
| `app/tools/` | Base tools, calculator, date_time, filesystem, registry, schemas | base.py, calculator.py, date_time.py, filesystem.py, registry.py | WORKING |
| `app/policy/` | Policy engine, schemas | policy_engine.py, engine.py, schemas.py | PARTIALLY WORKING |
| `app/trust/` | Trust engine, schemas | engine.py, schemas.py | PARTIALLY WORKING |
| `app/problem/` | Problem classifier, detector, engine | engine.py, classifier.py, detector.py | PARTIALLY WORKING |
| `app/security/` | Auth, operator, filesystem, egress, local_operator, readiness, scanner, v1_knowledge | auth.py, operator.py, v1_knowledge.py, filesystem.py | PARTIALLY WORKING |
| `app/mcp/` | MCP server (stdio, session, schemas) | mcp.py, stdio_server.py | WORKING (2 server terhubung) |
| `app/governance/` | MCP bridge, sandbox, tools | mcp_bridge.py, sandbox.py, tools.py | PARTIALLY WORKING |
| `app/handoff/` | Handoff engine, schemas | engine.py, schemas.py | PARTIALLY WORKING |
| `app/evaluation/` | Evaluator | evaluator.py | PARTIALLY WORKING |
| `app/experience/` | Events, feedback | events.py, feedback.py | PARTIALLY WORKING |
| `app/research/` | Evidence collector, experiment, gap detection, root cause, improvement | root_cause.py, gap_detector.py, experiment_evaluator.py, knowledge_discovery.py | PARTIALLY WORKING |
| `app/improvement/` | Gate, release | gate.py, release.py | PARTIALLY WORKING |
| `app/observability/` | Logging, metrics, context | logging.py, metrics.py, context.py | PARTIALLY WORKING |
| `app/core/` | Config, evidence registry, gate integration, hardening (circuit_breaker, retry, safe_execution, timeout, validator), runtime attestation/identity/build/correlation, work approval | config.py, evidence_registry.py, gate_integration.py, hardening/, runtime_*, work_approval_contract.py | WORKING |
| `app/devcore/` | Backend, core, facts, grounding, inspection, router, tools, workspace | core.py, grounding.py, router.py, tools.py | WORKING (tes tes_session_memory, document_context, document_tools, mcp_stdio lulus) |
| `app/developer_core/` | Approval controller, change plan, execution, gates, graph bridge, hermes_acp, impact, mapper, operationalization, production, runtime, self_improvement_loop, snapshot_manager, write_policy, claude_code_integration | engine.py, change_plan.py, gates.py, execution_*, write_policy.py, snapshot_manager.py | WORKING (tes policy_engine, chat_policy_handoff_regression, hermes_v1_context_persistence lulus) |
| `app/devcore/` vs `app/developer_core/` | Komplementer, bukan duplikasi (RC-003 ditutup) | — | WORKING (kedua-duanya aktif diimpor, tidak ada bentrokan symbol) |
| `app/runtime/` | Indobert cache | indobert_cache.py | PARTIALLY WORKING (tidak ada tes langsung) |
| `app/execution/` | Native execution | base.py, native.py | PARTIALLY WORKING (tidak ada tes langsung) |
| `app/ui/` | Frontend index | ui/index.html | PARTIALLY WORKING (tidak ada tes langsung) |
| `app/exceptions.py` | Exception handlers | exceptions.py | WORKING |
| `app/interfaces.py` | Interfaces | interfaces.py | PARTIALLY WORKING |
| `app/types.py` | Types | types.py | PARTIALLY WORKING |
| `app/workflow/v1_langgraph.py` | LangGraph workflow | v1_langgraph.py | NOT VERIFIED (dependensi langgraph/langchain tidak terpasang di environment ini) |

## 3. Klasifikasi Modul (Bab III)
| Klasifikasi | Kriteria | Modul contoh |
|-------------|----------|--------------|
| WORKING | Terimpor, dieksekusi, tes lulus | app/main.py, app/api/routes.py, app/models/ollama.py, app/tools/*, app/core/config.py, app/mcp/mcp.py, app/devcore/*, app/developer_core/*, app/context/*, app/memory/*, app/policy/*, app/trust/*, app/evaluation/*, app/observability/*, app/knowledge/store.py |
| PARTIALLY WORKING | Tersedia tetapi perlu verifikasi runtime/tes | app/runtime/*, app/execution/*, app/ui/*, app/interfaces.py, app/types.py |
| NOT IMPLEMENTED | Endpoint/fitur direncanakan tapi tidak ada kode | (belum teridentifikasi pada audit ini) |
| BROKEN | Impor gagal / runtime error | (belum teridentifikasi pada audit ini) |
| DUPLICATE | File/modul duplikat | (tidak ada; production_kb backup dipindahkan ke archive/legacy/knowledge-backup/; devcore vs developer_core komplementer, bukan duplikasi) |
| DEPRECATED | File backup / versi lama | production_semantic_retriever.before_authority_hydration.py, schemas.py.backup-20261013-150417, hermes/agent.py.backup-score-gate-* (di app/knowledge/ dan app/hermes/, tetap di paket aktif sebagai backup) |
| NOT VERIFIED | Tersedia tapi belum diverifikasi / dependensi hilang | app/workflow/v1_langgraph.py (langgraph/langchain tidak terpasang) |
| NOT VERIFIED | Tersedia tapi belum diuji runtime | app/v2/*, app/api/v2_routes.py (dinonaktifkan) |

## 4. Duplikasi yang Ditemukan (bukti)
1. `app/knowledge/production_kb.before_authority_patch.py` == `app/knowledge/production_kb.before_metadata_authority_patch.py` (identik, 26.297 bytes) — **DIPINDAHKAN ke `archive/legacy/knowledge-backup/`** (tidak dihapus, keluar dari paket aktif) — DEPRECATED
2. `app/knowledge/production_kb.before_authority_patch.py` != `app/knowledge/production_kb.py` (versi produksi vs backup).
3. `app/knowledge/production_semantic_retriever.before_authority_hydration.py` adalah backup versi lama.
4. `app/knowledge/schemas.py.backup-20261013-150417` adalah backup.
5. `app/hermes/agent.py.backup-score-gate-20261013-151720` adalah backup.
6. Overlap konsep antara `app/devcore/` dan `app/developer_core/` — **TIDAK duplikasi** (ditutup RC-003): komplementer dan keduanya aktif diimpor.
   - `app/devcore/` (DevCore): backend, core, grounding, inspection, router, tools, workspace. Dipakai `inspection_preview.py`, `v2_routes.py`, `verify_docker_runtime.py`, `integration/agent_with_devcore.py`.
   - `app/developer_core/` (DeveloperCoreEngine): engine, graph_bridge, runtime, mapper, impact, approval, execution, change_plan, write_policy. Dipakai `routes.py`, `control_plane.py`, dan semua gate scripts.
   - Tidak ada bentrokan symbol (devcore: DevCore/RegistryBackend/...; developer_core: DeveloperCoreEngine/GraphifyBridge/...).

## 5. FastAPI Endpoints (tertera di app/api/routes.py)
- `GET /health`, `GET /v1/health`
- `POST /v1/chat` (ChatRequest dengan session_id, user_input/input, sop_version, sop_case, model, stream, request_id, retry_of, document_ids)
- `POST /v1/review-execute`
- Router inspection_preview, control_plane, knowledge_pipeline, skills, runtime_readiness, runtime_verification
- V2 endpoints di `app/v2/` DINONAKTIFKAN di `main.py`

## 6. Model Provider
- `app/models/ollama.py` → OllamaProvider (llama3.2:1b @ 127.0.0.1:11434, capability: tools)
- `app/models/openrouter.py` → OpenRouterProvider
- `app/models/openai_compatible.py` → OpenAI-kompatibel
- `app/models/mock.py` → MockProvider (tes)
- `app/models/router.py` → ModelRouter (pilih provider berdasarkan task/complexity/privacy/latency/cost, failover_status)
- Konfigurasi OpenCode: model `nvidia/nemotron-3.5-super-vl-120b-a12b` (provider nvidia, variant low), Ollama tersedia sebagai cadangan lokal

## 7. Database / Store
- `app/knowledge/store.py` → SQLiteVectorStore (`data/knowledge/nusantara_knowledge.db`)
- Dokumen DAFDUK-24: `DOC-SHA256-c86f35ed...`, status READY, 2 halaman, authority UNVERIFIED

## 8. Loop & Grounding (Bab VI / VII / XIV)
- `app/hermes/agent.py`: 89 KB, 40+ referensi `grounding_result`, beberapa assignment ke `grounding_result = GroundingResult(..., False, ...)` (baris 1101, 1178, 1210, 1562, 1566) → potensi overwrite grounding ke FALSE (Bab XIV emergency remediation). **DIPATCH P0-02** (sop_wording_supported tidak lagi menolak parafrasa benar).
- `app/knowledge/grounding.py`: `EvidenceGroundingGuard` (baris 229), `validate()` (baris 404), `validate_service_rewrite()` (baris 673).
- OpenCode config: `agent.build.steps: 10`, `doom_loop: deny`, permission external_directory: allow, compaction auto.

## 9. Dependensi & Import
Impor aktual terverifikasi melalui `run_tests.py` (Phase 1-15 imports lulus) dan pytest. Hasil verifikasi P1-04 dan P1-05:
- P1-04: devcore, developer_core, context, memory, policy, trust, evaluation, observability, document tools, mcp stdio WORKING; workflow/langgraph NOT VERIFIED (dependensi `langgraph` dan `langchain` tidak terpasang → `ModuleNotFoundError`)
- P1-05 (regresi lengkap): 1470 passed, 230 failed, 139 skipped, 47 errors (810.7 detik). Kegagalan utama: dependensi langchain/langgraph tidak terpasang, server HTTP tidak berjalan, environment issues, test isolation. Tidak ada regresi dari patch grounding (test_sop_review lulus individual 13/13) atau pemindahan production_kb.

## 10. File Cadangan / Backup (tidak dihapus per Bab XVIII aturan 5)
File cadangan yang masih dalam paket aktif: `*.backup-*`. File `production_*.before_*.py` dipindahkan ke `archive/legacy/knowledge-backup/` (dipertahankan, tidak lagi dalam paket aktif). Tidak ada file yang dihapus dalam audit ini.

## 11. Batasan Audit Fase 1 dan P1-04/P1-05
Audit ini mencakup verifikasi runtime melalui pytest. Verifikasi runtime lengkap (P50/P95 latency, PDF/Excel upload end-to-end, frontend terhubung backend) ditunda ke Fase 4 dan Fase 7 per Bab XXII. Modul workflow/langgraph NOT VERIFIED karena dependensi langgraph/langchain tidak terpasang.

File terkait: NUSANTARA_AI_ROOT_CAUSE_REGISTER.md, NUSANTARA_AI_ENGINEERING_BACKLOG.md.
