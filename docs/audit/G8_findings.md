# G8 Findings — Controlled SOP expansion (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G8 — Controlled SOP expansion  
**Gate ID:** G8  
**Branch:** gate/G8-controlled-sop-expansion (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b (includes G0-A + G0-B + G1 + G3 + G4 + G5 + G6 + G7)  
**Date:** 2026-12-13  
**Status:** PRE-PATCH AUDIT — evidence only; no acceptance claimed; no code change for G8 yet.  
**Evidence:** `app/knowledge/engine.py` (ingest pipeline), `app/knowledge/sop_review.py` (review pipeline), `app/knowledge/schemas.py` (SOP data model), `app/api/routes.py` (ingest/review endpoints), `tests/golden_retrieval_set.jsonl` (G3 golden set).

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state SOP expansion sebelum dan sesudah patch G8, termasuk SOP schema, ingest/review/approval lifecycle, golden cases per SOP, dan coverage/regression tracking.

---

## 2. Before: state SOP expansion (G8)

### 2.1 SOP data model

| Item | Nilai | Temuan |
|------|-------|--------|
| SOP data model | Ada | `app/knowledge/schemas.py` — DocumentIngestRequest, TextChunk, Evidence, Metadata dengan source_sha256, pipeline_status, source_pages |
| Service ID | Ada | document_id sebagai SHA-256 hash |
| Requirements/steps/duration/fee/output | Parsial | `app/knowledge/grounding.py:120` service_answer_facts — mengekstrak requirements, procedure, duration, cost, channel, who, output dari evidence |
| Version/effective date | Ada | metadata.revision, source_sha256 |
| Source hash | Ada | metadata.source_sha256 |
| Page references | Ada | metadata.source_pages, citation_pages |
| Version/effective date validation | Parsial | knowledge_pipeline_config, knowledge_pipeline_runs |

**Finding:** SOP data model sebagian ada tetapi tidak semua field divalidasi secara konsisten sebelum approval/indexing.

### 2.2 Ingest/review/approval lifecycle

| Item | Nilai | Temuan |
|------|-------|--------|
| Ingest | Ada | `app/knowledge/engine.py:322` process_knowledge_source — extract, validate, deduplicate, index |
| Review | Ada | `app/knowledge/sop_review.py` SOPReview — source review, decisions |
| Approval | Ada | sop_review_sessions, sop_review_events, sop_review_pilots, publication decisions |
| Publish | Ada | `app/api/routes.py` publication endpoints |
| Source hash validation | Ada | STORED_SOURCE_INTEGRITY_MISMATCH check |
| Human review mandatory | Parsial | source_authority='UNVERIFIED', revision_status='NOT_CONFIRMED_CURRENT' default |

**Finding:** Lifecycle ada tetapi human review dan source validation belum enforced secara konsisten untuk semua SOP sebelum activation.

### 2.3 Golden cases per SOP

| Item | Nilai | Temuan |
|------|-------|--------|
| Golden cases per SOP | Tidak ada | Tidak ada minimal 5 golden cases per active SOP |
| Golden case schema | Ada (G3) | `tests/golden_retrieval_set.jsonl` — case_id, sop_id, query, expected_document_ids, expected_pages, must_abstain, case_type |
| Human review status | Tidak ada | human_reviewed=false di semua cases |

**Finding:** Tidak ada golden cases per SOP yang enforced. G3 golden set belum memiliki human_reviewed=true.

### 2.4 Coverage/regression tracking

| Item | Nilai | Temuan |
|------|-------|--------|
| Coverage tracking | Tidak ada | Tidak ada tracking coverage per SOP |
| Regression tracking | Ada (G2/G4) | tests/test_golden_e2e.py, tests/test_g4_stability_20turn.py — regression protection |

**Finding:** Tidak ada coverage/regression tracking per SOP corpus.

---

## 3. Gaps blocking G8 acceptance (before writing any G8 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| No per-SOP golden cases (min 5 per active SOP) | Tidak ada golden cases dengan human_reviewed | Section 6 G8 task 3; Section 13 V1 done |
| No human review enforcement before SOP activation | source_authority='UNVERIFIED' default | Section 6 G8 task 2; Section 10 #6 |
| No coverage/regression tracking per SOP corpus | Tidak ada tracking | Section 6 G8 task 4 |
| SOP source validation before publication | Parsial | integrity check ada, approval workflow belum enforced |

---

## 4. Per-item PASS / FAIL / BLOCKED (G8 pre-patch)

| G8 exit sub-criterion | Status | Evidence |
|-----------------------|--------|----------|
| One SOP schema and ingest/review/approval lifecycle | PARTIAL | Schema ada, lifecycle ada, approval belum enforced |
| Version, source hash, effective date, page references, human review | PARTIAL | Semua field ada, human review belum enforced |
| At least 5 golden cases per active SOP | BLOCKED | Tidak ada golden cases per SOP |
| Coverage/regression tracking across SOP corpus | BLOCKED | Tidak ada tracking |
| No SOP production-active without validation + golden cases | BLOCKED | Tidak ada enforcement |

**Overall G8 (pre-patch):** SOP expansion belum memenuhi G8 — golden cases per SOP belum ada, human review enforcement belum ada, coverage/regression tracking belum ada. Tidak ada kode yang diubah. Rollback reference: base SHA `dd9efc3b`.

---

## 5. Plan (executed after this audit)

1. Enforce human review + source validation before SOP activation (source_authority='VERIFIED', revision_status='CONFIRMED_CURRENT').
2. Create minimal 5 golden cases per active SOP (DAFDUK-24, DAFDUK-23, DAFDUK-01) with human_reviewed=true.
3. Add coverage/regression tracking for SOP corpus.
4. Add SOP activation gate — SOP tidak boleh production-active tanpa validation + golden cases.
5. Produk `reports/eval-g8-<sha>.json`; update `quality_gates.yaml`.
6. Update `docs/audit/G8_findings.md` dengan before/after dan PASS/FAIL/BLOCKED.
7. Rollback tag `pre-gate/G8-<tanggal>` sebelum perubahan beresiko (Section 11 #7).

Do not claim V1 done before G8 exit criteria met.
