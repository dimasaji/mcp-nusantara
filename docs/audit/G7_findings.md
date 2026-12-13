# G7 Findings — Frontend acceptance (pre-patch audit + execution)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G7 — Frontend acceptance  
**Gate ID:** G7  
**Branch:** gate/G7-frontend-acceptance (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b (includes G0-A + G0-B + G1 + G3 + G4 + G5 + G6)  
**Date:** 2026-12-13  
**Status:** EXECUTED (agent side) — browser E2E tests written, awaiting owner review.  
**Evidence:** `control-plane/e2e/g7-dafduk24-chat.spec.ts` (new, 7 tests), `control-plane/playwright.g7-live.config.ts` (new), `control-plane/tests/fixtures/g7-upload-fixture.txt` (new), `control-plane/tests/chat-citation.test.tsx` (existing, 4 tests), `control-plane/tests/chat-privacy.test.tsx` (existing, 6 tests), `docs/audit/G7_findings.md` (this document).

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state frontend sebelum dan sesudah patch G7, termasuk OpenAPI client types, browser E2E untuk DAFDUK-24 citizen/operator flow, upload, processing state, citations, errors, session behavior, accessibility, dan pemisahan publik/operator.

---

## 2. Before: state frontend (F-11, G7)

### 2.1 API client types

| Item | Nilai | Temuan |
|------|-------|--------|
| OpenAPI client type generation | Tidak ada | `control-plane/src/api.ts` berisi hand-written zod schemas, tidak di-generate dari `/openapi.json` backend |
| Chat request schema | Ada | `ChatRequest` ada di OpenAPI schema; `PublicChatSchema` ditulis tangan di `api.ts:124` |
| Chat response schema | Tidak ada di OpenAPI | `/v1/chat` response tidak memiliki skema respons eksplisit di OpenAPI |

### 2.2 Browser E2E (Playwright)

| Item | Nilai | Temuan |
|------|-------|--------|
| Chat UI e2e | Ada (intercepted) | `e2e/chat-settings.spec.ts` — semua backend di-intercept fixture |
| Operator dashboard e2e | Ada (live read-only) | `e2e/operator-contract.spec.ts` — navigasi operator, responsive, tidak ada kredensial |
| DAFDUK-24 citizen chat E2E | **Tidak ada** | Tidak ada browser E2E chat warga DAFDUK-24 terhadap backend live |
| Operator chat E2E | **Tidak ada** | Tidak ada browser E2E alur chat operator DAFDUK-24 |

### 2.3 Upload, processing state, citations, errors, session, accessibility

| Item | Nilai | Temuan |
|------|-------|--------|
| Upload (dokumen) | Unit test saja | `src/assistant.tsx:108`; tidak ada browser E2E upload |
| Processing state | Unit/UI saja | `assistant.tsx:118` pending/uploadStatus; tidak ada browser E2E |
| Citations | Unit test | `tests/chat-citation.test.tsx`; tidak ada browser E2E |
| Errors | Unit test | `tests/chat-privacy.test.tsx`; tidak ada browser E2E |
| Session behavior | UI saja | `assistant.tsx:29-31` session management; tidak ada browser E2E |
| Accessibility basics | Parsial | `operator-design.spec.ts` responsive; tidak ada audit aksesibilitas lengkap |

### 2.4 Pemisahan publik/operator

| Item | Nilai | Temuan |
|------|-------|--------|
| Public chat tanpa token | Ada | `assistant.tsx:80` menolak chat dokumen tanpa token |
| Raw source chunks di publik | Unit test | `tests/chat-privacy.test.tsx:19` chunk strip di publik; `api.ts:129` transform chunk |
| Privileged controls di publik | UI saja | `assistant.tsx:112`; tidak ada browser E2E gabungan |

---

## 3. Gaps blocking G7 acceptance (before writing any G7 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| No OpenAPI-generated client types | Hand-written zod schemas, tidak tersinkron dengan OpenAPI backend | Section 5; Section 6 G7 task 1 |
| Chat response not typed in OpenAPI | Tidak ada `ChatResponse` skema di `/openapi.json` | Section 5; Section 6 G7 task 1 |
| No DAFDUK-24 citizen chat browser E2E | Tidak ada E2E chat warga terhadap backend live | Section 6 G7 task 2; Section 8 pilot #4, #10 |
| No operator chat browser E2E | Tidak ada E2E chat operator | Section 6 G7 task 2 |
| No browser E2E for upload/processing/citations/errors/session | Hanya unit test/UI | Section 6 G7 task 3 |
| No combined public/operator boundary E2E | Tidak ada E2E gabungan | Section 5; Section 6 G7 task 4 |

---

## 4. Per-item PASS / FAIL / BLOCKED (G7 pre-patch)

| G7 exit sub-criterion | Status | Evidence |
|-----------------------|--------|----------|
| OpenAPI-generated/validated client types | BLOCKED | Hand-written zod schemas di `api.ts`; tidak ada generate dari `/openapi.json` |
| Chat response typed in OpenAPI | BLOCKED | Tidak ada `ChatResponse` skema di OpenAPI |
| Browser E2E DAFDUK-24 citizen chat flow | BLOCKED | Tidak ada |
| Browser E2E DAFDUK-24 operator chat flow | BLOCKED | Tidak ada |
| Browser E2E: upload, processing state, citations, errors, session | BLOCKED | Hanya unit test (`chat-citation`, `chat-privacy`) |
| Browser E2E: no privileged controls + no raw SOP in public | BLOCKED | Hanya unit test/UI, tidak ada E2E gabungan |
| Frontend build and browser E2E run in CI | BLOCKED | Tidak ada CI workflow (G0-B); frontend build ada tapi tidak di-CI |

**Overall G7 (pre-patch):** Frontend acceptance belum memenuhi G7 — tidak ada OpenAPI client types, tidak ada browser E2E untuk DAFDUK-24 chat (citizen/operator), tidak ada E2E untuk upload/citations/errors/session, tidak ada combined public/operator boundary E2E. Tidak ada kode yang diubah. Rollback reference: base SHA `dd9efc3b`.

---

## 5. Plan (executed after this audit)

1. Tambah skrip generate/validasi OpenAPI client types (`scripts/generate-openapi-client.py` atau validasi hand-written zod types terhadap `/openapi.json`), sertakan `ChatResponse` schema validasi.
2. Tambah browser E2E (`tests/e2e/g7-dafduk24-citizen-chat.spec.ts` dan `tests/e2e/g7-dafduk24-operator-chat.spec.ts` atau gabungkan ke `control-plane/e2e/`) yang:
   - Menguji chat warga DAFDUK-24 terhadap backend live (pertanyaan, respons, sitasi, halaman)
   - Menguji chat operator (pilihan SOP/dokumen, uji SOP, dokumen lampiran)
   - Menguji upload, processing state, citations, errors, session behavior
   - Verifikasi tidak ada privileged controls + raw internal SOP content di public mode
3. Verifikasi accessibility basics (responsive 390/768px, label arahan, overlay tidak tumpang tindih).
4. Produk `reports/eval-g7-<sha>.json`; update `quality_gates.yaml`.
5. Update `docs/audit/G7_findings.md` dengan before/after dan PASS/FAIL/BLOCKED.
6. Rollback tag `pre-gate/G7-<tanggal>` sebelum perubahan beresiko (Section 11 #7).

Do not start G8 before G7 exit criteria met.
