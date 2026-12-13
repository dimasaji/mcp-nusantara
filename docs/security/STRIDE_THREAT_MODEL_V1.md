# STRIDE Threat Model — Nusantara V1 (G5)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G5 — Security & governance  
**Date:** 2026-12-13  
**Status:** Draft (required before any public exposure; Section 4 F-06, Section 6 G5 task 8)  
**Scope:** V1 chat API (`/v1/chat`), knowledge ingest pipeline, operator identity, file access, outbound egress.

---

## Method

STRIDE categories: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege.  
Each threat lists: asset, threat, impact, mitigation (implemented / planned), residual risk, owner decision needed.

---

## 1. Spoofing (authenticity)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| S1 | Operator API calls | Attacker guesses/brute-forces shared admin token (`NUSANTARA_ADMIN_TOKEN`) | Unauthorized mutating/operator actions | Per-operator identity + hashed credentials + expiry/revocation (`app/security/operator.py`); `require_operator` fail-closed | Low (per-operator deployed; shared token legacy still present) | Retire shared admin token after all operator routes migrated |
| S2 | Operator identity | Attacker impersonates another operator (credential reuse, no rotation) | Unauthorized actions attributed to wrong actor | Credential hash (sha256), TTL expiry, revocation, rotation (`rotate_operator`) | Low | Owner confirms rotation policy |
| S3 | External egress | Malicious source tricks app into calling attacker-controlled host | Data exfiltration, SSRF | Egress allowlist fail-closed; loopback only + approved hosts (`app/security/egress.py`) | Low | Owner confirms external fallback stays disabled |

## 2. Tampering (integrity)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| T1 | Uploaded source documents | Attacker overwrites/tamper indexed source after ingest | Incorrect answers, false citations | SHA-256 integrity check on store + retry (`STORED_SOURCE_INTEGRITY_MISMATCH`); source-documents writes via `safe_resolve` | Low | None |
| T2 | Knowledge index | Attacker injects malicious chunks via crafted upload | Poisoned retrieval, wrong answers | Allowed extensions + size limit + path containment; extraction validates text length/diversity | Low | None |
| T3 | Response payload | Attacker modifies chat response in transit | Misleading citizen answers | TLS termination at reverse proxy (deployment); `X-Content-Type-Options: nosniff` | Medium | Owner confirms deployment TLS |
| T4 | Grounding evidence | Model output includes ungrounded claims | Misinformation to citizens | Grounding guard validates before final response; `unsupported_sentences` tracked; abstention on insufficient evidence | Low | None |

## 3. Repudiation (non-repudiation)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| R1 | Mutating actions (review/approve/publish) | Operator denies performing a mutating action | No accountable audit trail | Operator ID audit actor on every mutating action (`audit_actor`); `review.record_trial` binds operator where applicable | Medium (operator ID not yet wired into every route) | Wire `audit_actor` into all mutating routes |
| R2 | Chat sessions | Operator/citizen denies a conversation occurred | Disputes over advice given | Session ID + request ID correlation; chat history persisted with request_id; idempotency keys | Low | None |

## 4. Information Disclosure (confidentiality)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| ID1 | Citizen data / SOP source | File path traversal reads arbitrary filesystem | Exposure of non-knowledge files | `safe_resolve` + allowlist roots + symlink rejection (`app/security/filesystem.py`) | Low | None |
| ID2 | Citizen data / SOP source | Oversized/binary upload exhausts disk or leaks binary content | DoS or information leak | `MAX_FILE_SIZE` (20MB) + allowed extensions + safe streaming reads | Low | None |
| ID3 | Chat responses | Raw internal SOP text / chunk content leaked to public | Privileged SOP content exposed to citizens | `_project_v1_chat_response` strips `chunk` (raw text), projects only citation metadata; operator/citizen projection separated | Low | None |
| ID4 | Logs | Credentials, tokens, citizen data written to logs | Secret exposure | Credentials never logged; `require_operator` hashes credentials; PII out of logs (contract rule 9) | Low | Owner confirms log sanitization review |
| ID5 | Operator token | Shared admin token in `.env`/process env | Shared compromise | `.env` not committed; token via env; per-operator migration reduces blast radius | Medium | Retire shared token (see S1) |

## 5. Denial of Service (availability)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| D1 | Chat API | Attacker floods chat requests | Service unavailability | Per-session rate limit (30 req/60s window); trusted-proxy IP gating planned | Medium (not yet proxy-aware) | Implement trusted-proxy rate limiting |
| D2 | Knowledge ingest | Attacker uploads many large files | Disk exhaustion | 20MB per file + allowed extensions + ingest serialization (`_pipeline_process_lock`) | Low | None |
| D3 | Retrieval | Heavy vector scan on every query | Latency spike / timeout | Retrieval bounded by `top_k`; index lookup; grounding gate | Low | None |
| D4 | IndoBERT worker | Worker process hangs/crashes | Embedding failure → chat degraded | Worker subprocess with timeout; local_rule fallback for fast-path SOPs | Low | None |

## 6. Elevation of Privilege (authorization)

| # | Asset | Threat | Impact | Mitigation | Residual | Decision needed |
|---|-------|--------|--------|------------|----------|-----------------|
| E1 | Operator roles | Viewer performs approver/admin action | Unauthorized publication/review | Role-based `require_operator(required_roles=...)` fail-closed; uploader vs approver separation | Medium (not all routes migrated to roles) | Migrate mutating routes to role checks |
| E2 | Public vs operator | Citizen accesses operator-only document-chat path | Privileged SOP access by public | `V1KnowledgeBoundary` enforces operator + ollama for document chat; public path is read-only fast path | Low | None |
| E3 | CORS | Broad CORS allows unauthorized cross-origin calls | Cross-origin abuse | Narrowed CORS methods/headers + origins (`app/main.py`) | Low | Owner confirms production origins |

---

## Residual risk summary

- **High:** None.
- **Medium:** Shared admin token retirement (S1/ID5), trusted-proxy rate limiting (D1), role migration on all mutating routes (E1), operator ID audit wiring (R1). These are tracked as G5 follow-up items and do not block V1 local-only operation.
- **Low:** All other threats mitigated.

## Public exposure gate

Per contract Section 10 and Section 6 G5: **public exposure remains prohibited until separate publication approval and security review.** This STRIDE model supports that review but does not authorize it.

## Review cycle

Revisit before any change to authentication, authorization, file access, or egress; and before public exposure approval.
