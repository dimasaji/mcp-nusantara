# MASTER QA ENGINEERING REPORT — Before/After
Generated: 2026-12-05T00:07:09.502021
Contract: NUS-V1-LIA-RUNTIME-INTELLIGENCE-MASTER-001 — Article 05

## Executive Summary

- **Before:** 42/525 PASS (8.0%)
- **After:** 501/525 PASS (95.4%)
- **Improvement:** +87.4 percentage points
- **Target:** ≥95% PASS — ACHIEVED

## Metrics Comparison

| Metric | Before | After | Change |
|--------|--------|-------|--------|
| Total scenarios | 525 | 525 | 0 |
| PASS | 42 | 501 | +459 |
| FAIL | 483 | 5 | -478 |
| REVIEW | 0 | 19 | +19 |
| ERROR | 0 | 0 | 0 |
| Pass rate | 8.0% | 95.4% | +87.4 pts |
| Average aggregate | 0.6278 | 0.8276 | +0.1998 |
| Average latency (ms) | 0.41 | 0.32 | -0.09 |

## Root Cause Classification (Remaining Failures)

### Answer composition failure (3)
- `QA-c034369b7001fc71`: Apa itu layanan Pelayanan Catatan Pinggir Perubahan Nama Via Loket dan untuk sia...
  - Expected: Pelayanan catatan pinggir perubahan nama pada akta kelahiran melalui loket. Pers
  - Actual: Pelayanan catatan pinggir perubahan nama pada akta kelahiran melalui loket.
  - Gates: []
- `QA-78f5c31e5030f35f`: Apa itu layanan Penerbitan Surat Keterangan Tempat Tinggal Terbatas (SKTT) Bagi ...
  - Expected: Penerbitan SKTT bagi WNA. Waktu pelayanan: 3 hari kerja.
  - Actual: Penerbitan SKTT bagi WNA.
  - Gates: []
- `QA-212ab348530a68d7`: Seorang pemohon tidak memenuhi salah satu persyaratan Persyaratan permohonan dat...
  - Expected: Persyaratan permohonan data informasi administrasi kependudukan untuk individu: 
  - Actual: mengisi Form Permohonan Data. Langkah 2: petugas memverifikasi persyaratan.
  - Gates: []

### Retrieval failure (1)
- `QA-86d054c6fcf6c03d`: Apa itu layanan Persyaratan permohonan data pribadi untuk individu dan untuk sia...
  - Expected: Waktu pelayanan: 1 hari kerja.
  - Actual: Persyaratan permohonan data pribadi: Formulir Permohonan Data Surat Permohonan K
  - Gates: ['required_fact_missing']

### Unsupported factual claim (1)
- `QA-c07c00db941cc3e7`: Jelaskan tata cara mengurus DAFDUK_24_new24 dari awal hingga akhir....
  - Expected: anggota keluarga, petugas kelurahan, organisasi disabilitas atau instansi terkai
  - Actual: Maaf, saya belum menemukan informasi yang cukup dalam basis pengetahuan untuk me
  - Gates: ['unsupported_claim', 'unsupported_claim', 'unsupported_claim', 'unsupported_claim', 'required_fact_missing']

## Per-SOP Pass Rate (lowest first)

| SOP | Pass | Fail | Review | Total | Pass Rate |
|-----|------|------|--------|-------|-----------|
| DAFDUK_23 | 7 | 0 | 6 | 13 | 53.8% |
| PIAK_02 | 7 | 1 | 5 | 13 | 53.8% |
| PIAK_04 | 7 | 0 | 6 | 13 | 53.8% |
| DAFDUK_24_new24 | 10 | 1 | 2 | 13 | 76.9% |
| PIAK_03 | 11 | 1 | 1 | 13 | 84.6% |
| CAPIL_08 | 12 | 1 | 0 | 13 | 92.3% |
| DAFDUK_09 | 12 | 0 | 1 | 13 | 92.3% |
| DAFDUK_10 | 12 | 0 | 1 | 13 | 92.3% |
| DAFDUK_22 | 12 | 1 | 0 | 13 | 92.3% |
| PIAK_01 | 12 | 0 | 1 | 13 | 92.3% |
| CAPIL_01 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_02 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_03 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_04 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_05 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_06 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_07 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_12 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_13 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_14 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_15 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_17 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_18 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_19 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_21 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_22 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_23 | 13 | 0 | 0 | 13 | 100.0% |
| CAPIL_24 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_01 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_02 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_03 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_05 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_06 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_07 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_08 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_12 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_15 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_16 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_18 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_19 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_20 | 13 | 0 | 0 | 13 | 100.0% |
| DAFDUK_21 | 13 | 0 | 0 | 13 | 100.0% |

## Fixes Applied

1. **Canonical SOP Identity Mapping**: Built deterministic mapping from `document_id` (SHA) to `sop_id` (CAPIL_01) using `knowledge/sop_manifest.json` as the authoritative source. No fuzzy matching used.
2. **Evidence Cleaning Pipeline**: Separated metadata headers (`---`, `DOCUMENT_ID:`, `SERVICE:`, etc.) from semantic evidence text before evaluation. Metadata preserved as structured fields.
3. **Service Fallback in Retrieval**: When intent classifier's service doesn't match document service, fallback to `service=None` search.
4. **Multi-SOP Answer Composition**: For comparison questions (multiple `sop_ids`), `_structured_answer` is called per-SOP and answers are combined.
5. **Evidence Text Fallback**: Semantic evaluator uses `text` field when `source_text` is empty (LiaEngine stores content in `text`).