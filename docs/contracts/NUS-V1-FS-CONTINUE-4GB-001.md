# NUSANTARA V1 — FULL-STACK ENGINEERING CONTINUATION CONTRACT

**Contract ID:** NUS-V1-FS-CONTINUE-4GB-001  
**Date:** 2026-12-15  
**Development repository:** dimasaji/mcp-nusantara  
**Execution branch:** engineering/fullstack-continuation-4gb-20261215  
**Integration target:** dimasaji/nusantara-llm  
**Pilot:** DAFDUK-24 only  
**Mode:** Continue existing work; additive and evidence-driven.

## 1. Mission

Continue from accepted audit evidence and existing implementation. Do not repeat a repository-wide audit unless a concrete code change, regression, missing evidence, or active failure requires a focused re-check.

Required lifecycle:

**Existing audit/evidence → checkpoint verification → implementation → focused tests → regression tests → runtime proof → acceptance → closeout.**

Preserve verified code. Do not rebuild from zero, create V2, introduce unrelated features, or expand to 43 SOPs before DAFDUK-24 passes acceptance.

## 2. Evidence-first checkpoint

Use existing artifacts as the baseline:
- NUS-V1-FS-CONTRACT-002 in MCP Nusantara.
- Existing technical audit and evidence index in Nusantara LLM.
- AUDIT_STATUS.md and AUDIT_EVIDENCE_INDEX.md.
- MCP_NUSANTARA_V1_INTEGRATION.md.
- Existing G0-A results, DAFDUK-24 pilot reports, tests, PRs, and commit history.

Classify every requirement:
- PASS-VALID: reproducible evidence still matches current code/configuration.
- PASS-STALE: passed previously, but relevant code/configuration changed.
- FAIL: test or runtime check failed.
- NOT-PROVEN: evidence is insufficient or absent.
- BLOCKED: cannot test due to a named dependency/environment issue.

Do not repeat PASS-VALID tests unnecessarily. Work on PASS-STALE, FAIL, NOT-PROVEN, and BLOCKED only. Record commit SHA, command, environment, exit code, test counts, timestamp, and evidence location.

## 3. VPS storage safety — hard constraint

Latest reported capacity is 20 GB total, approximately 16 GB used and 4.1 GB free (80% used). This is reported evidence, not a live measurement. Measure before any substantial write operation.

### Guardrails
- Normal operating target: at least 6 GB free.
- Hard floor: 4 GB free.
- Warning: below 6 GB free OR filesystem usage at/above 75%.
- Critical: below 4 GB free OR filesystem usage at/above 85%.
- Stop-write: below 3 GB free. Stop builds, package installs, OCR batches, model downloads, and ingestion until safely recovered.
- Estimate peak temporary/output space before every build, install, OCR, index, or test operation.
- Measure free space before and after each such operation.

### Prohibited without explicit approval
- Pulling/downloading large AI models.
- Creating another Python virtual environment or duplicating dependencies.
- Reinstalling all dependencies as generic troubleshooting.
- Bulk OCR, embedding, or indexing of all 43 SOPs.
- Deleting original SOPs, source documents, databases, persistent indexes, audit evidence, or user data.
- Broad destructive deletion commands against cache, workspace, home, or environment directories.
- Cleaning caches while active processes may be using them.

### Safe storage procedure
1. Measure df -hT /data and df -i /data.
2. Identify large directories on the same filesystem with bounded du commands.
3. Identify owner, active process use, reproducibility, and dependencies.
4. Classify candidates as disposable cache, rebuildable artifact, active dependency, source/evidence, or unknown.
5. Report exact path, size, expected recovery, and risk before deletion.
6. Delete only confirmed disposable/rebuildable items, one category at a time.
7. Re-measure and record actual recovered space.

The existing scripts/disk_monitor.py in Nusantara LLM uses a single 85% threshold and reports status. Improve it through a focused change with tests: report mount/filesystem identity, total/used/free bytes and human-readable sizes, warning/critical/stop-write states, and meaningful exit codes. Monitoring must never automatically delete files.

## 4. Full-stack implementation scope

### Backend — Python / FastAPI
- Trace the real request path: API route → orchestration → retrieval → evidence assembly → answer composition → response serialization.
- Establish one canonical DAFDUK-24 runtime path only after proving call sites and compatibility.
- Validate request/response schemas and stable error envelopes.
- Preserve request IDs and diagnostic context without exposing secrets or restricted SOP content.
- Verify database/index initialization, persistence, migrations, and restart behavior.
- Enforce authorization at the backend boundary, not only in the frontend.
- Add bounded timeouts, safe retries, and resource limits for OCR, ingestion, and retrieval.
- Preserve existing endpoint compatibility unless a tested migration is approved.

### Knowledge and AI pipeline
For DAFDUK-24 only, verify:
1. Original PDF identity, version, and SHA-256.
2. PDF readability and page count.
3. OCR/extraction completeness and page provenance.
4. Text cleaning preserves numbering, tables, requirements, and meaning.
5. Metadata: SOP ID, title, version, effective status, audience, and page.
6. Chunking, embedding model identity, and vector dimension.
7. Persistent index write/read and restart persistence.
8. Retrieval relevance and SOP isolation.
9. Evidence-to-answer traceability and page-level citations.
10. Abstention for absent, conflicting, or insufficient evidence.

Never substitute another SOP as evidence. Keep warga and operator policies distinct. Public answers must not expose raw internal SOP text. Do not call retrieval/indexing or prompt configuration “model training.”

### Frontend — React / TypeScript
- Verify real API base URL, authentication/session behavior, contracts, and error handling.
- Verify PDF/Excel upload only where the existing backend actually supports it; do not invent unsupported capability.
- Display upload, processing, indexing, success, and failure states truthfully.
- Render source title and page citations when returned by the backend.
- Preserve warga/operator route distinction and authorization.
- Verify mobile layout, keyboard operation, loading, retry, and empty states.
- Run typecheck, lint, tests, and production build only when disk headroom permits.

### Integration and operations
- Confirm one documented service start/stop/restart path.
- Health/readiness must reflect dependencies, not merely process existence.
- Verify logs, request IDs, redaction, and actionable errors.
- Confirm backup/restore for originals, metadata, and persistent indexes.
- Bound temporary-file and log retention.
- Keep PC/VPS/GitHub synchronization reproducible; no force push or blind overwrite.

## 5. DAFDUK-24 acceptance gate

Accept the pilot only against the approved original DAFDUK-24 PDF:
- Correct source hash and approved version.
- Extraction covers expected pages and preserves relevant content.
- Metadata and approval state are correct.
- Index survives service restart.
- Warga retrieves only permitted evidence.
- Operator retrieves correct operator evidence.
- No cross-SOP contamination.
- Answers are natural, complete, and evidence-grounded.
- Citations resolve to the correct source and page.
- Insufficient evidence causes clear abstention.
- Unauthorized access to internal material is denied.
- Real HTTP E2E passes against the running backend.
- Browser E2E passes against real frontend/backend integration.
- Regression tests pass.
- Disk never falls below the 4 GB hard floor.

Mocks and fixtures are acceptable for unit tests only. They cannot replace real-PDF, real-index, real-HTTP, and browser acceptance evidence.

## 6. Test strategy

Run cheapest tests first:
1. Static and import checks.
2. Unit tests for changed modules.
3. API/schema contract tests.
4. Integration tests using isolated temporary data.
5. DAFDUK-24 retrieval/evidence tests.
6. HTTP E2E against running backend.
7. Browser E2E against running frontend and backend.
8. Regression suite for affected behavior.

Estimate disk use before tests. Keep temporary artifacts in a controlled location. Remove only test-owned artifacts after confirming evidence is no longer needed. Report skipped, mocked, xfailed, and blocked tests separately. PASS requires command exit code, test counts, and relevant logs.

## 7. Git workflow

- Work only on branch engineering/fullstack-continuation-4gb-20261215 for this contract.
- Do not commit directly to the default branch.
- Inspect working tree and preserve user changes before editing.
- Make small, logically separated commits.
- Map each code change to an audit finding or failing test.
- Do not copy the entire MCP repository into Nusantara LLM.
- Reconcile files selectively, review conflicts, and test.
- Do not merge PR #26 or another PR without checking base/head, changed files, evidence, and overlap.
- Never commit credentials, tokens, private keys, environment secrets, cache, virtual environments, model weights, or runtime data.
- Open a PR only when changes and evidence are reviewable.

## 8. Phases and deliverables

### Phase A — Resume from evidence
Create docs/engineering/CONTINUATION_CHECKPOINT.md containing existing artifact/commit references, status classification, exact next incomplete task, and proof that valid completed work was not repeated.

### Phase B — Storage safety
Deliver before/after disk baseline, safe cleanup evidence, tested disk monitor with warning/critical/stop-write behavior, and proof that no automatic deletion occurs.

### Phase C — Root-cause fixes
Deliver finding → root cause → changed code → test mapping. Make minimal backend, AI/knowledge, frontend, and operations changes as evidence requires. No speculative refactor.

### Phase D — DAFDUK-24 acceptance
Deliver source hash/version, extraction/index evidence, warga/operator matrix, retrieval/citation evidence, HTTP and browser E2E logs, regression results, and disk headroom measurements.

### Phase E — Closeout
Update AUDIT_STATUS.md, AUDIT_EVIDENCE_INDEX.md, and continuation checkpoint. Report commit SHAs, PR, PASS/FAIL/BLOCKED status, limitations, and decision: ACCEPTED, NOT ACCEPTED, or BLOCKED.

Only after DAFDUK-24 is ACCEPTED may staged onboarding of remaining SOPs be proposed. The 43-SOP rollout needs its own capacity estimate, document inventory, and regression matrix.

## 9. Definition of Done

This contract is complete only when:
1. Work resumes from prior evidence, not a repeated full audit.
2. Changes are committed on the designated branch.
3. Every code change maps to a verified finding or failing test.
4. Backend, knowledge, frontend, and operations changes have appropriate tests.
5. DAFDUK-24 passes real-source, real-runtime, HTTP, and browser acceptance.
6. Regression results and remaining blockers are explicit.
7. Disk monitor works and the 4 GB hard floor is maintained.
8. Audit status and evidence index match the final commit.
9. PR is reviewable and no unapproved destructive action occurred.

**No completion claim without reproducible evidence.**
