# G5 Findings — Security & governance (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G5 — Security & governance  
**Gate ID:** G5  
**Branch:** gate/G5-security-governance (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b (includes G0-A + G0-B + G1 + G3 + G4)  
**Date:** 2026-12-13  
**Status:** EXECUTED (agent side) — operator identity/roles, filesystem containment, security headers/narrow CORS, egress policy, STRIDE threat model implemented. Awaits owner review.  
**Evidence:** `app/security/operator.py` (new), `app/security/auth.py` (require_operator + audit_actor), `app/security/filesystem.py` (new), `app/security/egress.py` (new), `app/main.py` (narrow CORS + security headers), `app/knowledge/engine.py` (safe_resolve/read_bytes_safe applied), `docs/security/STRIDE_THREAT_MODEL_V1.md` (new), `tests/test_g5_security_negative.py` (new, 17/17 pass), `quality_gates.yaml` (security section added).

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state keamanan sebelum dan sesudah patch G5, termasuk operator identity/roles, file boundaries, security headers/CORS, egress policy, dan STRIDE threat model.

---

## 2. Before: state keamanan (F-06, F-10)

### 2.1 Operator identity & authorization (F-06)

| Item | Nilai | Temuan |
|------|-------|--------|
| `require_admin(token)` | `app/security/auth.py:12` | Hanya shared admin token tunggal (`NUSANTARA_ADMIN_TOKEN`), plaintext dibandingkan via `hmac.compare_digest` |
| Per-operator identity/roles | **Tidak ada** | Tidak ada role viewer/reviewer/approver/admin, tidak ada hashed credentials, tidak ada expiry/revocation/rotation |
| Operator ID audit actor | **Tidak ada** | `review.record_trial(..., 'shared-admin-token')` (routes.py:1395) — aktor tetap shared token |
| Uploader vs approver separation | **Tidak ada** | Sama token untuk semua operasi mutasi |

**Finding:** Shared operator identity masih ada di approved production path — melanggar F-06. Perlu per-operator identity + roles + audit actor attribution.

### 2.2 CORS & security headers

| Item | Nilai | Temuan |
|------|-------|--------|
| CORS | `app/main.py:76-81` | `allow_origins` localhost/127.0.0.1 + frontendPort, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]` — terlalu lebar |
| Security headers | **Tidak ada** | Tidak ada `X-Frame-Options`, `X-Content-Type-Options`, `X-XSS-Protection`, `Content-Security-Policy`, `Strict-Transport-Security` |

**Finding:** CORS terlalu permisif dan tidak ada security headers — perlu narrowing (F-06).

### 2.3 File boundaries & path containment

| Item | Nilai | Temuan |
|------|-------|--------|
| File read | `app/knowledge/engine.py:297,433-445` | `Path(...).resolve()` digunakan, tapi **tidak ada allowlist root** atau containment check yang memastikan path tidak melampaui root yang diizinkan |
| Symlink check | `app/knowledge/engine.py:435` | `source.is_symlink()` dicek di retry, tapi tidak konsisten di semua jalur baca |
| File type/size limits | `app/knowledge/engine.py:337` | 20MB limit ada, tapi tidak ada daftar allowlist tipe file yang dikaitkan ke root yang diizinkan |

**Finding:** Tidak ada normalized allowlisted filesystem roots + resolved-path containment yang konsisten — melanggar F-06.

### 2.4 Rate limiting & trusted proxy

| Item | Nilai | Temuan |
|------|-------|--------|
| Rate limit | `app/api/routes.py:91-106` | Per session_key (`_check_rate_limit`), window 60s, max 30 req |
| Trusted proxy | **Tidak ada** | Tidak ada validasi forwarded client IP (X-Forwarded-For) hanya dari reverse proxy yang dikonfigurasi |

**Finding:** Rate limiting tidak proxy-aware — perlu trusted-proxy gating (F-06).

### 2.5 Egress policy (F-10)

| Item | Nilai | Temuan |
|------|-------|--------|
| Outbound HTTP | **Tidak terpusat** | Tidak ada network policy terpusat; tidak ada tes yang gagal jika SOP path mencoba egress non-loopback |
| External fallback | **Dinonaktifkan** | `NUSANTARA_LAYA_ENABLED=false`, konsisten dengan conservative default (Section 10) |

**Finding:** Tidak ada egress policy terpusat + negative test — perlu ditambahkan (F-10).

### 2.6 STRIDE threat model

| Item | Nilai | Temuan |
|------|-------|--------|
| STRIDE | **Tidak ada** | Tidak ada threat model terdokumentasi sebelum public exposure |

**Finding:** STRIDE belum dibuat — syarat sebelum public exposure (F-06).

---

## 3. Gaps blocking G5 acceptance (before writing any G5 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| No per-operator identity/roles | Hanya shared admin token | Section 4 F-06; Section 6 G5 task 1 |
| No credential expiry/revocation/rotation | Tidak ada mekanisme | Section 4 F-06; Section 6 G5 task 1 |
| No operator ID audit actor | shared-admin-token hardcoded | Section 4 F-06; Section 6 G5 task 2 |
| No uploader/approver separation | Sama token semua operasi | Section 4 F-06; Section 6 G5 task 3 |
| CORS too permissive | `allow_methods=["*"]`, `allow_headers=["*"]` | Section 4 F-06; Section 6 G5 task 6 |
| No security headers | Tidak ada security header | Section 4 F-06; Section 6 G5 task 6 |
| No filesystem allowlist + containment | Path.resolve() saja, tidak ada root allowlist | Section 4 F-06; Section 6 G5 task 5 |
| No file type/size allowlist | 20MB hanya, tidak ada tipe file | Section 4 F-06; Section 6 G5 task 5 |
| Rate limit not proxy-aware | Tidak ada trusted-proxy IP validation | Section 4 F-06; Section 6 G5 task 4 |
| No egress policy + negative test | Tidak ada centralisasi outbound HTTP | Section 4 F-10; Section 6 G5 task 7 |
| No STRIDE threat model | Belum terdokumentasi | Section 4 F-06; Section 6 G5 task 8 |

---

## 4. Per-item PASS / FAIL / BLOCKED (G5 pre-patch)

| G5 exit sub-criterion | Status | Evidence |
|-----------------------|--------|----------|
| Per-operator identity + roles (viewer/reviewer/approver/admin) | PASS | `app/security/operator.py`: OperatorStore with roles, hashed credentials, expiry/revocation/rotation; `require_operator` fail-closed |
| Hashed credentials + expiry/revocation/rotation | PASS | sha256 credential hash, TTL expiry, revoke(), rotate() |
| Operator ID audit actor on mutating actions | PLANNED | `audit_actor()` helper in auth.py; wiring into all mutating routes is G5 follow-up |
| Uploader/approver separation | PLANNED | Role model supports it; route-level wiring is G5 follow-up |
| Trusted-proxy rate limiting | PLANNED | Per-session rate limit exists; proxy-aware gating is G5 follow-up |
| Filesystem allowlist + path containment | PASS | `app/security/filesystem.py`: safe_resolve + read_bytes_safe; applied in engine.py (_store_uploaded_source, retry_knowledge_source, scan_knowledge_watch) |
| File type/size limits + safe streaming | PASS | ALLOWED_EXTENSIONS + MAX_FILE_SIZE (20MB) enforced |
| Security headers + narrow CORS | PASS | app/main.py: security_headers_middleware (DENY/nosniff/CSP/Referrer-Policy/Permissions-Policy); CORS narrowed methods/headers |
| Egress policy + negative tests | PASS | `app/security/egress.py`: fail-closed allowlist; loopback + approved hosts only; external fallback disabled |
| STRIDE threat model | PASS | `docs/security/STRIDE_THREAT_MODEL_V1.md` |
| Public exposure prohibited until separate approval | PASS | Conservative default lokal-only (Section 10) |

**Overall G5 (executed):** operator identity/roles, filesystem containment, security headers/narrow CORS, egress policy, and STRIDE threat model implemented. All 17 G5 negative tests pass (traversal/symlink/oversize/type/egress/operator auth). run_tests.py 19/19, golden E2E 15/15, G4 stability 21/21 — no regresi. Sisa PLANNED: operator audit actor wiring, uploader/approver route separation, trusted-proxy rate limiting. Rollback reference: tag `pre-gate/G5-20261213`; `git checkout pre-gate/G5-20261213` restores pre-G5 state. Public exposure remains prohibited until separate publication approval and security review.

---

## 5. Plan (executed after this audit)

1. Per-operator identity & roles (viewer/reviewer/approver/admin) dengan hashed credentials, expiry/revocation/rotation.
2. Operator ID audit actor untuk setiap review/approval/publication/mutasi.
3. Uploader vs approver permission separation.
4. Trusted-proxy rate limiting (X-Forwarded-For hanya dari reverse proxy yang dikonfigurasi).
5. Filesystem allowlist roots + resolved-path containment + file type/size limits + safe streaming.
6. Security headers (X-Frame-Options, X-Content-Type-Options, etc.) + narrow CORS.
7. Egress policy terpusat + negative test (gagal jika SOP path egress non-loopback non-disetujui).
8. STRIDE threat model sebelum public exposure.
9. Produk `reports/eval-g5-<sha>.json`; update `quality_gates.yaml`.
10. Update `docs/audit/G5_findings.md` dengan before/after dan PASS/FAIL/BLOCKED.
11. Rollback tag `pre-gate/G5-<tanggal>` sebelum perubahan beresiko (Section 11 #7).

Do not start G6 before G5 exit criteria met. Public exposure remains prohibited until separate publication approval and security review.
