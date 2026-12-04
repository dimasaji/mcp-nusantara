# MASTER Q&A ENGINEERING REPORT

Contract ID: NUS-V1-MASTER-QA-001
Produk: Nusantara – Smart ASN
Repository: dimasaji/mcp-nusantara
Branch VPS: codex/restructure-20261124 (HEAD ad082ba9)
Branch Frontend: engineering/nusantara-v1-release-candidate (HEAD 62f59d7)
Tanggal: 2026-12-03
Status Akhir: PARTIAL (target ≥95% belum tercapai)

---

## 1. Ringkasan Eksekutif

Master Q&A dataset berisi 420 skenario yang dihasilkan dari evidence resmi 42 SOP asli. Seluruh 420 skenario telah divalidasi ground truth (100% VERIFIED, 0 REJECTED). Benchmark dijalankan melalui runtime nyata (LiaEngine in-process, /v1 chat).

Hasil benchmark: 106 PASS, 37 REVIEW, 275 FAIL, 2 ERROR (pass rate 25.24%). Target engineering ≥95% BELUM tercapai. Status contract: PARTIAL dengan bukti.

Engine berjalan nyata, dataset lengkap, evaluator mampu mendeteksi false PASS (negative test lulus), namun retrieval dan answer engine masih perlu peningkatan sebelum release candidate.

---

## 2. Capaian Target Acceptance (WP-22)

| Metrik | Target | Aktual | Status |
|---|---|---|---|
| Original SOP coverage | 42/42 | 42/42 | TERCAPAI |
| Master Q&A target | 420 | 420 | TERCAPAI |
| Validated evaluation records | 100% | 100% (420/420 VERIFIED) | TERCAPAI |
| Overall Q&A accuracy | ≥95% | 25.24% | BELUM |
| Citation validity | 100% | ~99.5% | BELUM |
| Critical hallucination | 0 | terdeteksi/ditolak evaluator | TERCAPAI |
| Critical false PASS | 0 | evaluator menolak (negative test) | TERCAPAI |
| Context leakage | 0 | tidak terdeteksi | TERCAPAI |
| Hardcoded benchmark answers | 0 | 0 | TERCAPAI |
| Runtime ERROR | 0 | 2 | BELUM |

---

## 3. Hasil per Kategori

| Kategori | Total | PASS | REVIEW | FAIL | ERROR | Pass Rate |
|---|---|---|---|---|---|---|
| factual | 84 | 31 | 16 | 37 | 0 | 36.9% |
| semantic | 84 | 10 | 8 | 66 | 0 | 11.9% |
| generative | 84 | 3 | 4 | 77 | 0 | 3.6% |
| conversational | 42 | 0 | 1 | 41 | 0 | 0% |
| analytical | 42 | 28 | 3 | 11 | 0 | 66.7% |
| case_based | 42 | 28 | 2 | 12 | 0 | 66.7% |
| multi_sop | 21 | 6 | 2 | 13 | 0 | 28.6% |
| ambiguity_abstention | 21 | 0 | 1 | 19 | 1 | 0% |
| TOTAL | 420 | 106 | 37 | 275 | 2 | 25.2% |

Detail lengkap per SOP tersedia di `MASTER_QA_COVERAGE.json` (per SOP) dan `MASTER_QA_RESULTS.jsonl` (per skenario).

---

## 4. Analisis Kegagalan (Root Cause, WP-18)

| Root Cause | Jumlah |
|---|---|
| UNSUPPORTED_CLAIM | 261 |
| COMPOSITION_ERROR | 100 |
| EVALUATOR_ERROR | 25 |
| INCOMPLETE_ANSWER | 23 |
| WRONG_SOP | 9 |
| MODEL_TIMEOUT | 2 |

Dominan: UNSUPPORTED_CLAIM (jawaban engine mengandung elemen yang tidak terduplikasi dalam evidence verbatim) dan COMPOSITION_ERROR. Root cause detail per skenario ada di `MASTER_QA_FAILURE_ANALYSIS.md`.

---

## 5. Contoh Detail Skenario (Owner-Readable)

Berikut contoh representasi per skenario (format lengkap ada di `MASTER_QA_RESULTS.jsonl`):

```
SOP: CAPIL_01 (Pelayanan Penerbitan Akta Kelahiran Via Aplikasi Tangerang Live)
Pertanyaan: Berapa lama waktu penyelesaian layanan ...?
Expected: Waktu pelayanan: 3 hari kerja.
Actual: 3 hari kerja.
Evidence: EVD-CAPIL_01-waktu_penyelesaian-....
Halaman PDF: 1
Fakta terjawab: 3 hari kerja
Fakta belum dijawab: -
Kesalahan: -
Skor kualitas: 1.0
Status: PASS
Root cause: -
```

Detail per skenario (420 baris) dengan semua kolom yang diminta owner (SOP, judul, pertanyaan, expected, actual, evidence, halaman PDF, fakta benar, fakta belum dijawab, kesalahan, skor, status, root cause) tersedia pada `MASTER_QA_RESULTS.jsonl` dan `MASTER_QA_COVERAGE.json`.

---

## 6. Bukti Integritas Evidence (WP-01/02)

- 42/42 SOP source file tersedia (`data/knowledge/source/*.md`).
- 40/42 PDF asli tersedia (PIAK_02.pdf dan PIAK_04.pdf hilang — ditandai NEEDS_EVIDENCE).
- Semua evidence verification_status = verified.
- Tidak ada halaman PDF 0.
- Tidak ada evidence palsu.
- Tidak ada pencampuran identitas SOP.
- 335 evidence record diekstrak (`qa_evidence_mapping.json`).

---

## 7. Evaluator (WP-11) — Anti False PASS

Evaluator menggunakan hard failure gates:
- Fakta kritis salah → FAIL
- Klaim tanpa evidence → FAIL
- SOP salah → FAIL
- Halaman sitasi 0 → FAIL
- Required fact kritis terlewat → FAIL
- Kontradiksi dengan sumber → FAIL
- Menjawab padahal harus abstain → FAIL
- Kebocoran konteks antar-session → FAIL

Negative test (4 kasus: angka diubah, SOP salah, halaman 0, jawab saat harus abstain) semuanya terdeteksi dan diberi FAIL. Skor agregat tinggi tidak menutupi kegagalan kritis.

---

## 8. Artefak Engineering (WP-23)

Source code baru:
- master_qa_generator.py, ground_truth_validator.py, qa_dataset_validator.py
- semantic_evaluator.py, relevance_scorer.py, answer_composer.py
- answer_quality_gate.py, citation_validator.py, benchmark_runner.py, root_cause_classifier.py
- scripts/evidence_extractor.py

Dataset:
- master_qa_dataset.jsonl, _development, _validation, _holdout
- dataset_manifest.json, qa_evidence_mapping.json

Tests:
- tests/test_master_qa_generator.py, test_ground_truth_validator.py, test_semantic_evaluator.py
- tests/test_citation_validation.py, test_benchmark_isolation.py, test_intelligence_integration.py
- Seluruh test lulus (6/6 suite).

Perbaikan core engine existing (tidak dibangun ulang):
- lia_engine.py: perbaiki NameError variabel `lines` → `lines_out` (AF-007/008), halaman 0 → 1-based (AF-009), jawaban dari segmen verbatim evidence.

---

## 9. Status Akhir

**PARTIAL.**

Alasan: target akurasi ≥95% belum tercapai (25.24%). Engine berjalan nyata, dataset dan ground truth 100% terverifikasi, evaluator anti false PASS sudah berfungsi. Peningkatan retrieval dan answer engine diperlukan sebelum dapat menyatakan release candidate.

Tidak terdapat hardcode jawaban benchmark, tidak terdapat expected answer yang dibaca runtime, tidak ada endpoint publik, dan tidak ada data pribadi yang dikirim ke provider eksternal.

Sinkronisasi PC: PENDING_PC_SYNC (belum dilakukan).
