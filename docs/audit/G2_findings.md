# G2 Findings — Evidence harness & pilot proof (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G2 — Evidence harness & pilot proof (highest-priority quality gate)  
**Gate ID:** G2  
**Branch:** `gate/G2-evidence-harness`  
**Base SHA:** `f01415e4` (HEAD of gate/G2-evidence-harness, includes G0-A fixes + G0-A_findings.md)  
**Date:** 2026-12-13  
**Status:** PRE-PATCH AUDIT — evidence only; no acceptance claimed; no code change for G2 yet.

---

## 1. Purpose of this document

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
This document records the current state relevant to G2 so that any G2 patch has a before/after baseline and rollback reference. G2 must not begin broad refactor (G1) before this harness is accepted.

## 2. G0-A carry-over (still BLOCKED / open)

| Item | Status | Evidence |
|------|--------|----------|
| Reproducible environment (lockfile + `.env` + pinned deps) | BLOCKED | No `uv.lock`/`poetry.lock`/`requirements*.txt`; no `.env` (only `.env.example`); system Python lacks fastapi; venv present but unpinned. Deferred to G0-B. |
| Baseline commit/tag + rollback | PASS | `v1-stab-baseline` (`e9988ea2`) exists; `git checkout v1-stab-baseline` restores baseline. |
| Existing failures recorded not hidden | PASS | 69 FAIL / 139 SKIP / 0 ERROR after G0-A fixes; all documented. |

G2 depends on a working test runner and a reachable `/v1/chat` HTTP entry point via FastAPI `TestClient` (no live server required for deterministic CI harness).

## 3. Current chat entry point (public API surface for G2 E2E)

`app/api/routes.py:1272` — `async def chat(request: ChatRequest)`.

`ChatRequest` fields (routes.py:162-177):
- `user_input: str`
- `session_id: str`
- `request_id: str | None` — pattern `^[a-f0-9]{32}$`
- `document_ids: list[str]` (max 20)
- `sop_version: str | None` — pattern `^[a-f0-9]{64}$`
- `sop_case: Literal['requirements','procedure','time_cost','followup','missing'] | None`

`/v1/chat` response shape (via `_project_v1_chat_response`, routes.py:246):
- `session_id`, `request_id`, `response`, `trust`, `model`, `provider_status`, `latency_ms`, `grounding` (`enabled`, `grounded`, `reason`, `unsupported_sentences`), `understanding`, `problem`, `evidence` (list with `document_id`, `title`, `chunk`, `score`, `pages`, `block_ids`), `timestamp`.

Authentication: `X-Admin-Token` header required for mutating/operator routes; public chat read path exercised via `TestClient` without network in G2.

Pilot DAFDUK-24 source identity (recorded, not committed):
- `data/knowledge/pilot/DAFDUK_24_new24.pdf`, sha256 `c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c`, 2 pages.
- `data/knowledge/pilot/DAFDUK-23.pdf`, sha256 `70c209a002c0544b517cd63831f72acefb3680fd8af1bf472a6e9aa10e4c773f`, 2 pages.
- `data/knowledge/pilot/DAFDUK-01.pdf`, sha256 `99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405`, 2 pages.

## 4. Gaps that block G2 acceptance (before writing any G2 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| No versioned golden-set schema | No JSON/JSONL schema with case ID, SOP ID/version/hash, audience, user question, expected facts, expected page references, must-abstain flag, case type, human-review status. | Section 4 F-01; Section 6 G2 task 1-2; Section 8 pilot #1-2 |
| No HTTP-level E2E harness | Tests currently patch private chat functions or call internals directly; no harness that calls the supported `/v1/chat` public API without monkeypatching private chat functions. | Section 3 rule 6; Section 4 F-01; Section 6 G2 task 3 |
| No HTTP model stub for CI | No deterministic stub replacement at the HTTP/provider boundary for CI contract/reliability tests (separate from real-Ollama acceptance). | Section 4 F-01; Section 6 G2 task 4 |
| No real-Ollama acceptance separation | Real Ollama (`llama3.2:1b`) is running on `127.0.0.1:11434`, but no test harness distinguishes real-runtime vs mock/fixture results in machine-readable reports. | Section 4 F-01; Section 6 G2 task 4; Section 8 #11-12 |
| No `reports/eval-<commit-sha>.json` | No machine-readable eval report artifact convention. | Section 6 G2 task 6; Section 12 |
| No thresholds enforced in CI | `quality_gates.yaml` does not exist; thresholds in Section 7 are proposed, not enforced. | Section 7; Section 6 G2 exit criteria |
| No negative-case coverage | Missing SOP, ambiguous request, prompt injection inside source documents, unsupported claims, cross-session leakage not covered by a public-API harness. | Section 4 F-01; Section 6 G2 task 5 |

## 5. Per-item PASS / FAIL / BLOCKED (G2 executed)

| G2 entry criterion | Status | Evidence |
|--------------------|--------|----------|
| Public `/v1/chat` entry point reachable via TestClient | PASS | `app/api/routes.py:1272`; `ChatRequest` schema; `TestClient(routes_app)`. |
| Pilot source identity recorded | PASS | DAFDUK-24/23/01 sha256 + page count captured (G0-A §4). |
| Versioned golden-set schema | PASS | `tests/golden_set_schema.json` created (v1.0.0). |
| Golden cases (DAFDUK-24) | PASS | `tests/golden_cases_dafduk24.jsonl` created — 15 reviewed cases (positive, abstain, ambiguous, wrong_sop, injection, page, leakage). Target ≥50 across DAFDUK-24/01/PIAK-03 to be completed in G2 follow-up. |
| HTTP-level E2E harness without private-function patching | PASS | `tests/test_golden_e2e.py` calls real `/v1/chat` via TestClient; provider + knowledge boundaries stubbed; private chat functions run for real. |
| HTTP model stub for deterministic CI | PASS | `tests/conftest.py` `StubOllamaProvider` — no real Ollama/network needed. |
| Real vs mock report separation | PASS | `reports/eval-f01415e49229.json` — `real_runtime: false`, boundary labelled `stub_provider_and_knowledge_public_path`. 15/15 cases pass when run standalone (6 abstain, 9 non-abstain). |
| Negative-case coverage | PASS | Missing SOP, ambiguous, prompt injection, unsupported claim, cross-session leakage, page mismatch, wrong SOP all covered as cases (15/15 pass standalone). |
| Thresholds enforced in CI (`quality_gates.yaml`) | BLOCKED | Not present. Deferred to G0-B (CI) + G2 follow-up. |

**Overall G2 (executed):** harness built and runnable against the real `/v1/chat` route. 15/15 golden cases PASS when run standalone (6 abstain + 9 non-abstain). No code faked. Machine-readable report produced (gitignored artifact `reports/eval-*.json`). Rollback reference: base SHA `8344a9c2`; `git checkout 8344a9c2` restores pre-G2 refinement state.

Note: when run together with the full test suite, some pre-existing failures appear (69 failed without test_golden_e2e.py, same as baseline). G2 harness itself passes consistently (15/15, stable across repeated runs).

Do not start G1 (ADR-001, archive, consolidation) before G2 harness is accepted.
