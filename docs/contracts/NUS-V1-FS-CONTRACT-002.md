# NUSANTARA V1 — MASTER FULL-STACK ENGINEERING AUDIT & EXECUTION CONTRACT

**Contract ID:** NUS-V1-FS-CONTRACT-002  
**Version:** 1.1.0  
**Effective date:** 2026-12-13  
**Repository:** dimasaji/mcp-nusantara  
**Scope:** Nusantara V1 — Disdukcapil Kota Tangerang; Knowledge Agent; DAFDUK-24 pilot  
**Authority:** Product-owner decisions remain with the repository owner.  
**Status:** MASTER CONTRACT — GOVERNING EXECUTION BASELINE; no gate is presumed passed.

---

## 1. Authority and precedence

This is the master engineering contract for V1 full-stack audit, remediation, verification, and delivery in this repository.

1. It governs implementation sequence, evidence requirements, acceptance gates, rollback, and reporting for this scope.
2. Existing contracts and plans remain historical or subordinate references where they overlap. Do not silently delete or rewrite them.
3. If another V1 instruction conflicts with this contract, stop and report the conflict. This contract controls execution sequencing and evidence rules; product-owner decisions and explicit security/privacy approvals cannot be inferred.
4. This document does not declare any audit finding, test, pilot, or gate complete. Only reproducible evidence can change a status.
5. The initial audit is a static assessment supplied on 2026-12-13. Metrics and findings must be revalidated against the current checkout and commit before code changes.

**Primary objective:** make one supported, explainable, reproducible V1 runtime work correctly end-to-end before expanding scope or adding intelligence features.

## 2. Executive diagnosis

The supplied static audit describes high code volume but insufficient proof of runtime behavior. Key reported risks:

- Tests may replace core chat functions and validate response shape rather than the actual chat path.
- LIA reference capabilities and the active chat/RAG path may not be connected.
- A significant portion of backend code may not be reachable from the FastAPI entry point.
- Runtime dependencies, embedding worker, model artifacts, database, and local configuration may not be reproducible from the repository.
- Retrieval may contain placeholder/hash embeddings, full-table vector scans, and configuration parameters that are declared but not integrated.
- Large functions and import-time singletons make the chat path difficult to test and safely change.
- Operator identity, authorization, rate limiting, file access, egress, retention, and audit attribution need stronger controls.
- Latency and retrieval quality have not been measured against a representative reviewed golden set.

These are claims to verify, not permission to delete modules or assert defects without checking the current checkout.

### Evidence labels

- **VERIFIED:** directly observed in current repository/runtime, with path, line, command, and SHA.
- **INFERRED:** supported by static structure but not proven in runtime.
- **NEEDS-TEST:** requires executable test, real service, or target-device measurement.
- **BLOCKED:** test cannot run because a dependency, service, credential, artifact, or environment is unavailable.
- **PASS / FAIL:** reserved for an executed acceptance criterion with retained output.

## 3. Non-negotiable engineering rules

1. Freeze scope to V1. No V2, multi-agent, autonomous self-learning, WhatsApp, n8n, or unrelated features during G0–G6.
2. Do not rebuild the application from zero.
3. Preserve verified behavior and public API compatibility.
4. No destructive refactor, archive, or deletion before dependency, runtime, and test impact analysis.
5. No new dependency without declaration, pinned/locked version, license/security review, and reproducible installation evidence.
6. New tests must exercise public interfaces and dependency injection. Do not monkeypatch private chat functions as a substitute for end-to-end behavior.
7. Mocks may support deterministic CI infrastructure tests, but must never be reported as proof of real-model or real-SOP acceptance.
8. Never send SOP contents, citizen data, credentials, tokens, or private operational data to external providers.
9. Never commit citizen data, secrets, local databases, model weights, private PDFs, runtime logs, or sensitive generated artifacts.
10. No public API/schema change without an explicit versioning and compatibility plan.
11. Every implementation change must be small, reviewable, reproducible, and rollbackable.
12. If a required environment is unavailable, report BLOCKED with the exact missing prerequisite. Do not relabel it PASS.
13. Do not claim completion based on code presence, line counts, screenshots alone, mocked tests, or an agent narrative.
14. Keep public answers grounded in approved sources; abstain rather than invent facts.
15. Separate citizen/public response path from privileged operator capabilities.

## 4. Audit findings register

Severity: **P0** blocks a defensible V1 completion claim; **P1** is a high operational/security/quality risk; **P2** is material technical debt; **P3** is maintainability/documentation work.

### F-01 — P0 — Tests do not yet prove real chat behavior

**Reported concern:** tests replace private chat completion functions; pilot evidence uses deterministic encoders or isolated fixtures; historical benchmark scores may call LIA directly with answer-derived hints.

**Required remediation**
- Define a versioned golden-set schema: case ID, SOP ID/version/hash, audience, user question, expected facts, expected page references, must-abstain flag, case type, and human-review status.
- Build an HTTP-level E2E harness that calls the supported chat API without patching private chat functions.
- Use a deterministic HTTP model stub only for CI contract/reliability tests; separately run real Ollama and real approved SOP documents for acceptance.
- Measure fact accuracy, source/SOP selection accuracy, citation-page accuracy, abstain precision/recall, unsupported-claim rate, p50/p95 latency, and session isolation.
- Include negative cases: missing SOP, ambiguous request, prompt injection inside source documents, unsupported claims, and cross-session leakage.

**Acceptance:** machine-readable reports are produced from the real public API; mock and real-runtime results are separately labelled; thresholds are enforced by CI where the relevant environment is available.

### F-02 — P0 — Competing knowledge/chat paths and unreachable modules

**Reported concern:** LIA bridge appears test-only; active chat appears to use the current RAG and agent path; static import reachability suggests substantial backend code is not called by the main application.

**Required remediation**
- Produce an authoritative runtime call graph from the current entry point, including lazy imports, route registration, dependency injection, plugin/tool registration, scheduled jobs, scripts, and supported external entry points.
- Approve one official V1 chat execution path through an ADR.
- Treat LIA as a capability source to assess and selectively integrate into that official path; do not create a second competing knowledge engine.
- Classify modules as active runtime, supported auxiliary entry point, test-only, legacy candidate, or unknown.
- Archive only after call-graph, tests, packaging, and operational-use checks. Record every archive in docs/ARCHIVE_INDEX.md.
- Do not use import reachability alone as proof that code is dead.

**Acceptance:** official runtime path is documented; module classifications are evidence-backed; no supported capability is removed; coverage/reachability target is measured and explained.

### F-03 — P0 — Environment and deployment are not reproducible

**Reported concern:** embedding worker/model environment may be absent; dependency declarations may not match imports; no complete clean-install/CI/container path may exist; database and ports may differ across machines.

**Required remediation**
- Inventory Python, Node, system, model, OCR, and document-processing dependencies from actual imports and execution paths.
- Define dependency groups/extras (api, models, docs, dev) and generate a valid lock from a verified package index.
- Put maintained worker source in the repository; keep large model weights outside Git and document acquisition, version, checksum, and storage requirements.
- Add a doctor/preflight command that reports exact checks and remediation for Python, Node, worker, model, Ollama, database, ports, writable paths, and disk.
- Add container/deployment definitions only after confirming target deployment model and resource limits.
- Add CI for lint, type checks (incremental), backend tests, frontend tests, and frontend build.
- Document actual PC/VPS ports and environment configuration in one source of truth.

**Acceptance:** clean environment installation and startup are repeatable; readiness reports component-specific failures; secrets and private SOP data are not baked into images or commits.

### F-04 — P1 — Retrieval quality, dimensions, and performance

**Reported concern:** vector search may scan and deserialize every chunk; hash placeholders may have dimensions inconsistent with declared embedding dimensions; some RAG settings may be declared but not integrated; embedding configuration may disagree with validators.

**Required remediation**
- Remove placeholder/hash embeddings from production runtime. They may exist only in clearly isolated test support.
- Validate embedding model identity, output dimension, normalization, and stored-index compatibility at startup and ingest.
- Benchmark relevant candidates (including current IndoBERT and suitable multilingual embedding models) on a reviewed Indonesian Dukcapil golden set.
- Compare lexical BM25/FTS5, dense retrieval, and hybrid fusion (for example RRF); add reranking only if measured benefit justifies cost.
- Measure recall@k, MRR, precision, latency, RAM, index size, and cold/warm behavior.
- Integrate similarity thresholds and weights only after calibration on held-out cases.
- Optimize vector storage/search only after profiling shows the bottleneck and expected corpus scale is confirmed.

**Acceptance:** retrieval quality and latency meet thresholds on the target corpus/device, with model comparison report and reproducible configuration.

### F-05 — P1 — Chat orchestration and import-time side effects

**Reported concern:** very large orchestration functions mix intent, retrieval, gates, policy, trust, handoff, model I/O, and grounding; heavyweight singletons/workers may start at import time.

**Required remediation**
- Define explicit typed stages: Understand → Plan/Route → Retrieve → Relevance Gate → Compose → Grounding Validate → Public/Operator Projection.
- Keep I/O and external resources behind injected interfaces.
- Assemble runtime dependencies through an application container and FastAPI lifespan.
- Ensure importing the application module does not start workers, connect to services, or mutate global process state.
- Emit structured stage traces: stage name, duration, decision, reason code, and safe correlation/request ID.
- Refactor incrementally using a strangler approach with golden-set regression protection.
- Do not impose arbitrary function-length limits as the sole quality metric; prioritize cohesive responsibilities and testable interfaces.

**Acceptance:** stages are independently testable; import is side-effect-safe; dependency injection replaces private-function patching; no regression in accepted behavior.

### F-06 — P1 — Operator identity, authorization, and file boundaries

**Reported concern:** shared admin token, weak actor attribution, proxy-aware rate-limit concerns, incomplete path restrictions, unbounded file reads, and incomplete security headers/retention controls.

**Required remediation**
- Introduce per-operator identity and roles (viewer, reviewer, approver, admin) with securely hashed credentials/tokens, expiry, revocation, and rotation.
- Record operator ID for every review, approval, publication, and other mutating action.
- Separate uploader and approver permissions where appropriate.
- Trust forwarded client IP headers only from explicitly configured reverse proxies.
- Enforce normalized allowlisted filesystem roots, resolved-path containment, file type/size limits, and safe streaming reads.
- Add appropriate security headers and narrowly scoped CORS.
- Define chat/session retention, deletion, access control, and encryption requirements consistent with applicable privacy obligations.
- Complete a STRIDE-style threat model before any public exposure.

**Acceptance:** role-based negative tests pass; no shared operator identity remains in approved production path; file traversal/oversize tests pass; audit actor attribution is complete.

### F-07 — P1 — Latency and conversation quality

**Reported concern:** streaming may be disabled or superficial; model generation is non-streaming; request stages have no measured latency budget; local model capacity may be constrained.

**Required remediation**
- Instrument per-stage and end-to-end latency, queue wait, model time, retrieval time, and error rates.
- Establish target-device baselines before selecting or upgrading models.
- Prefer deterministic composition for structured SOP facts (requirements, steps, fee, duration, output); use local LLM for language realization only when beneficial.
- Cache retrieval only with keys that include SOP/version/index identity and normalized query; define invalidation.
- Add streaming only after sentence/chunk-level grounding validation prevents unverified text reaching the user.
- Test local model candidates on actual hardware, including RAM/VRAM, context, Indonesian fluency, instruction adherence, and latency.

**Acceptance:** latency objectives are measured on named hardware and dataset; 20 consecutive conversations complete without session loss or unhandled error; no unvalidated claim is streamed.

### F-08 — P2 — Error handling, typing, and code hygiene

**Required remediation**
- Replace swallowed broad exceptions with typed domain errors and structured logs where practical.
- Audit empty pass blocks individually; preserve intentional exception handlers with explanatory comments.
- Remove runtime sys.path and environment mutation hacks.
- Rename modules that can shadow Python standard-library modules; verify imports from repository root and installed package.
- Run Ruff and staged type checks in CI.
- Fix encoding/mojibake in maintained source and docs.

**Acceptance:** static checks run in CI; error paths are observable; imports work from supported working directories.

### F-09 — P2 — SOP structure, evaluation, and governance

**Required remediation**
- Adopt a validated SOP data model: service ID, requirements, steps, duration, fee, output, legal basis, version, effective date, source hash, and page references.
- Validate extracted fields and page mapping before approval/indexing.
- Maintain separate public-safe and operator-only content projections.
- Each active SOP must have reviewed golden cases; an SOP without sufficient verified evidence cannot be marked production-active.
- Keep regulatory currency and source authority explicit; do not silently treat an outdated SOP as current law.

**Acceptance:** source version/hash and page provenance are traceable; schema validation and human review are mandatory before publication.

### F-10 — P2 — Privacy and network egress

**Required remediation**
- Keep SOP and citizen-data paths local-first.
- Centralize outbound HTTP access behind an auditable network policy.
- Add tests that fail if SOP path attempts non-approved non-loopback egress.
- Classify data and explicitly define which non-SOP, non-citizen requests may use external providers.
- Keep credentials and payloads out of logs.

**Acceptance:** egress tests and threat review pass; external fallback remains disabled until separately approved.

### F-11 — P3 — Frontend contracts and documentation

**Required remediation**
- Generate or validate frontend API types from backend OpenAPI.
- Add browser-level tests for the approved pilot flow.
- Remove or isolate reference/demo assets from production bundles.
- Document ports, startup, health checks, operator states, upload lifecycle, and failure states.
- Ensure UI shows citations and uncertainty/abstention clearly.

**Acceptance:** frontend build and browser E2E run in CI or are explicitly BLOCKED with environment evidence.

## 5. Target V1 architecture

    Browser (React)
      └── OpenAPI-typed API client
           └── FastAPI application (container + lifespan)
                ├── Authentication / Authorization
                ├── Request ID / Audit / Stage Trace
                ├── Official V1 Chat Pipeline
                │    ├── Understand: normalization, intent, entities
                │    ├── Plan/Route: citizen vs operator, SOP vs non-SOP
                │    ├── Retrieve: approved local knowledge
                │    ├── Gate: relevance and evidence sufficiency
                │    ├── Compose: deterministic SOP facts + optional local LLM wording
                │    ├── Validate: grounding, citation, abstention
                │    └── Project: public-safe or operator response
                ├── Knowledge Pipeline
                │    └── ingest → extract → validate → review → approve → index
                ├── Embedding Worker (isolated, observable)
                └── Operations: health, metrics, logs, backup/restore, doctor

Architecture principles:
- One official V1 chat path; LIA capabilities are integrated selectively into it.
- One authoritative knowledge store/index contract; no competing knowledge engines.
- Local-first for SOP and citizen data.
- External fallback is disabled by default and requires separate owner/security approval.
- Abstain rather than guess.
- No autonomous agents or self-learning in V1.
- Public users never receive raw internal SOP text or privileged operator data.
- Model output is not a source of truth; approved evidence is.

## 6. Execution gates and dependencies

Required sequence:

    G0-A Baseline & freeze
       ↓
    G2 Evidence harness & pilot proof
       ↓
    G0-B Reproducible environment, worker, CI
       ↓
    G1 Official runtime path & safe consolidation
       ↓
    G3 Retrieval quality
       ↓
    G4 Chat pipeline & latency
       ↓
    G5 Security & governance
       ↓
    G6 Operations & recovery
       ↓
    G7 Frontend browser acceptance
       ↓
    G8 Controlled SOP expansion

This intentionally splits G0. Build the minimum baseline first; establish the evidence harness before broad refactoring; then complete deployment reproducibility. No gate may be skipped to meet an estimated date.

### G0-A — Baseline and freeze

**Tasks**
- Record current default branch, commit SHA, working tree state, and release/tag baseline.
- Inventory actual runtime entry points, environment variables, ports, databases, model files, workers, and external services.
- Capture existing tests/build results without changing code.
- Record pilot source identity (hash/version/page count) without committing private source files.
- Create docs/audit/G0-A_findings.md and a baseline manifest.

**Exit criteria**
- Baseline commit/tag exists and rollback is possible.
- Runtime/environment inventory is reproducible.
- Existing failures are recorded as FAIL or BLOCKED, not hidden.

### G2 — Evidence harness and pilot proof (highest-priority quality gate)

**Tasks**
- Create versioned golden-set schema and at least 50 reviewed cases across DAFDUK-24, DAFDUK-01, and PIAK-03; initial acceptance focus remains DAFDUK-24.
- Include audience, intent, expected facts, expected SOP/source, page references, and must-abstain labels.
- Build public-API E2E tests without patching private chat functions.
- Use HTTP model stub for deterministic CI; keep separate real-Ollama acceptance.
- Test real approved SOP ingestion/indexing and browser chat.
- Test missing evidence, ambiguous question, prompt injection, wrong SOP, page mismatch, and cross-session isolation.
- Produce reports/eval-<commit-sha>.json and a human-readable report.

**Exit criteria**
- Every case has human review and traceable source/page references.
- Real-runtime and mock-runtime reports are clearly separated.
- Metrics and thresholds are enforced; unavailable real runtime is BLOCKED.
- No large refactor begins until this harness is usable.

### G0-B — Reproducible environment and CI

**Tasks**
- Verify and pin dependencies and lockfiles.
- Bring maintained worker source into the repository.
- Add doctor/preflight and component-specific readiness.
- Add Docker/Compose only after confirming resource limits and deployment topology.
- Add CI: lint, backend tests, frontend tests, build, and deterministic golden harness.
- Add setup and port documentation.

**Exit criteria**
- Clean install and startup succeed in a documented environment.
- CI is green on the working branch.
- Missing model weights are detected with clear remediation; they are not silently substituted.

### G1 — Official runtime path and safe consolidation

**Tasks**
- Write ADR-001 describing the official chat path and decision rationale.
- Obtain explicit owner approval before archiving/removing legacy subsystems.
- Map LIA capabilities; port only measured, useful capabilities into the official path.
- Inventory all modules and auxiliary entry points before classifying reachability.
- Archive approved legacy modules with index and migration notes.
- Remove runtime path/environment hacks.

**Exit criteria**
- ADR accepted by owner.
- No supported entry point is broken.
- Golden set remains at or above baseline.
- Runtime path and archive index are reviewed.

### G3 — Retrieval quality

**Tasks**
- Remove production hash-placeholder embedding.
- Verify dimensions and model identity across ingest/query/index.
- Benchmark candidate embeddings on held-out Indonesian Dukcapil cases.
- Compare lexical, dense, and hybrid retrieval.
- Calibrate thresholds and optional reranker.
- Measure concurrency, RAM, latency, recall@5, and MRR.

**Proposed targets (validate on named hardware and corpus):**
- recall@5 ≥ 0.90
- p95 retrieval < 300 ms for the agreed 55-SOP benchmark corpus
- 10 concurrent requests without timeout or index corruption

### G4 — Chat pipeline and quality

**Tasks**
- Introduce typed stages and stage trace.
- Move object creation to application lifespan/container.
- Implement deterministic structured-fact answers for requirements, steps, fee, duration, and output.
- Use LLM only where it improves wording without changing facts.
- Validate grounding and citations before final response.
- Add measured latency budgets and 20-turn stability test.

**Proposed targets (target device and dataset must be recorded):**
- deterministic factual path p95 < 3 seconds
- local-LLM path p95 < 12 seconds
- 20 sequential conversations without error or lost session
- no ungrounded claims in accepted golden cases

### G5 — Security and governance

**Tasks**
- Per-operator identity, roles, credential expiry/revocation, and audit actor.
- Upload/review/approval separation.
- Trusted-proxy rate limiting.
- Filesystem allowlists, path containment, size/type limits.
- Security headers and narrow CORS.
- Egress policy and negative tests.
- Retention/encryption policy and STRIDE threat model.

**Exit criteria:** authorization, traversal, oversize, egress, retention, and audit tests pass. Public exposure remains prohibited until separate publication approval and security review.

### G6 — Operations and recovery

**Tasks**
- Component readiness endpoints with explicit degraded reasons.
- Structured logs, request IDs, and per-stage metrics.
- Backup and restore procedure for SQLite and required metadata.
- Restore drill with hashes and integrity checks.
- Disk monitoring, log rotation, service restart policy, and incident runbook.

**Exit criteria:** restore drill succeeds from a real backup; restored artifacts pass integrity checks; runbook is actionable.

### G7 — Frontend acceptance

**Tasks**
- OpenAPI-generated/validated client types.
- Browser E2E for approved DAFDUK-24 citizen and operator flows.
- Verify upload, processing state, citations, errors, session behavior, and accessibility basics.
- Ensure no privileged controls or raw internal SOP content appear in public mode.

**Exit criteria:** browser tests pass against official runtime and are retained as evidence.

### G8 — Controlled SOP expansion

**Tasks**
- Use one SOP schema and ingest/review/approval lifecycle.
- Require version, source hash, effective date, page references, and human review.
- Generate and review at least five golden cases per active SOP.
- Track coverage and regression across the approved SOP corpus.

**Exit criteria:** no SOP may be marked production-active without source validation and its own passing golden cases. Expansion starts only after DAFDUK-24 pilot acceptance.

## 7. Quality gates and proposed thresholds

| Metric | Proposed threshold | Notes |
|---|---:|---|
| Fact accuracy | ≥ 0.95 | Human-reviewed expected facts |
| Citation page accuracy | ≥ 0.95 | Correct source and page |
| SOP/source selection accuracy | ≥ 0.95 | Correct SOP for request |
| Abstain recall | ≥ 0.90 | Must-abstain cases |
| Unsupported-claim rate | ≤ 0.02 | Unsupported factual claims |
| Retrieval recall@5 | ≥ 0.90 | Held-out retrieval cases |
| Deterministic factual p95 | < 3 s | Named target hardware |
| Local LLM p95 | < 12 s | Named model and hardware |

Thresholds must be recorded in quality_gates.yaml with dataset version, evaluator version, and rationale. Do not tune against the held-out acceptance set. Report sample size and confidence limitations; a small dataset does not establish production-grade reliability.

## 8. Pilot definition — DAFDUK-24

DAFDUK-24 is the first acceptance pilot, not a universal substitute for other SOPs.

The pilot must prove:
1. Exact approved PDF/source is identified by hash, version, and page count.
2. Ingestion and extraction preserve meaningful page mapping and table order.
3. Extracted facts are validated before publication/indexing.
4. Citizen questions are handled in plain Indonesian, including natural paraphrases.
5. Operator questions follow a distinct privileged route.
6. Retrieval selects DAFDUK-24 only when relevant and does not force unrelated questions into it.
7. Answered facts match the approved source.
8. Citations identify the correct document and page.
9. Insufficient or missing evidence produces a clear abstention.
10. Browser E2E succeeds through the official runtime.
11. Audit logs contain request ID, source/version, safe stage trace, and operator identity where applicable.
12. Results reproduce after service restart.

Fixture, mock, deterministic encoder, direct-LIA benchmark, and isolated-database results must be labelled as such. They do not replace this acceptance.

## 9. HOLD items

| Item | Reopening condition |
|---|---|
| Hermes Core / Developer Agent / Self-Learning | G0–G5 pass and golden-set stability for at least two weeks; separate owner approval |
| Multi-agent / autonomous workflow | V1 accepted, measurable need, bounded permissions, cost and security review |
| WhatsApp / n8n | G5 pass and explicit channel/provider decision |
| External LLM fallback | Egress controls, data classification, security review, and owner approval |
| Public release | G5–G7 pass, operational readiness, and explicit publication approval |
| Pentest | Before public exposure; scope and remediation process approved |

## 10. Owner decisions still required

These decisions are not automatically approved by this contract:

1. **ADR-001:** approve the single official runtime path and proposed LIA capability integration/archive policy.
2. **Public citation metadata:** approve which metadata may be displayed to citizens (document title/number, page, version, effective date).
3. **Fallback policy:** confirm SOP and citizen-data questions remain local-only and whether any non-SOP, non-citizen request may use an external provider.
4. **Target hardware:** confirm supported PC/VPS CPU, RAM, storage, and concurrency profile.
5. **Quality thresholds:** approve or revise the proposed thresholds in Section 7.
6. **SOP activation authority:** identify who reviews and approves extracted SOP content before it becomes active.

Until a decision is recorded, use the conservative safe default: local-only for SOP/citizen data, no external fallback, no public exposure, and no destructive archive.

## 11. Per-gate workflow, branch, and rollback

For each gate:
1. Create a dedicated branch named gate/Gx-short-description.
2. Record base branch and base SHA.
3. Audit first; write docs/audit/Gx_findings.md before patching.
4. Keep pull requests small and single-purpose.
5. Add or update tests with the code change.
6. Run required commands and preserve raw/summary outputs.
7. Create a pre-gate rollback tag or immutable reference before risky changes.
8. Do not force-push shared branches or rewrite history.
9. Do not merge a gate until acceptance evidence is reviewed.
10. If acceptance fails, stop, preserve logs, and revert to pre-gate state rather than layering speculative fixes.

## 12. Mandatory evidence report

Every gate report must include:
- Contract ID and gate ID.
- Repository, branch, base SHA, resulting SHA.
- Environment (OS, Python/Node versions, hardware, model, DB/index identity).
- Exact commands executed.
- Exit codes and concise output; link full logs where safe.
- Files changed and reason for each change.
- Tests run, tests not run, and why.
- Before/after metrics with dataset and evaluator versions.
- Real-runtime versus mock/fixture distinction.
- PASS / FAIL / BLOCKED per criterion.
- Known risks and unresolved findings.
- Rollback tag/reference.
- Links to evidence artifacts.

Do not include secrets, citizen records, private SOP source content, or sensitive logs in reports.

## 13. V1 definition of done

Nusantara V1 is complete only when all applicable conditions are evidenced:
- G0-A through G6 pass.
- Official runtime path and ADR are approved.
- DAFDUK-24 real-source browser pilot passes.
- Golden-set quality thresholds pass on reviewed, versioned cases.
- Each active SOP has its own reviewed golden cases and source provenance.
- 20 sequential conversations pass.
- Retrieval quality and latency are measured on agreed target hardware.
- Security and egress controls pass.
- Backup/restore drill passes with integrity verification.
- No unresolved P0/P1 findings remain.
- Frontend acceptance passes for supported flows.
- AUDIT_STATUS.md links every completion claim to reproducible evidence.
- Public release has separate explicit owner approval.

A gate marked BLOCKED is not passed. A code module existing in the repository is not evidence that the feature works.

## 14. Initial execution instruction

The first coding-agent task is:

> Execute G0-A only under NUS-V1-FS-CONTRACT-002. Inspect the current repository and runtime before changing files. Record repository/branch/SHA, working tree, entry points, environment, dependencies, ports, services, model and database availability, current tests, and existing pilot evidence. Write docs/audit/G0-A_findings.md first. Do not refactor, archive, add features, or claim runtime acceptance. Return a per-item PASS/FAIL/BLOCKED report with exact commands and evidence. After G0-A is reviewed, prepare G2 harness work. Do not start G1 or broad refactoring before the evidence harness is accepted.

## 15. Change control

This contract may be amended only through a versioned change with:
- reason and affected sections,
- compatibility/impact analysis,
- owner approval where product/security policy is affected,
- migration and rollback plan,
- updated acceptance evidence.

**Current status:** MASTER CONTRACT RECORDED. Execution status: NOT STARTED / NOT VERIFIED by this commit.  
**Governing principle:** Evidence first. Correctness before intelligence. Stability before expansion.
