# IMPLEMENTATION_PLAN — Nusantara V1 Master Q&A Engineering

Contract ID: NUS-V1-MASTER-QA-001
Branch: codex/restructure-20261124 (VPS), engineering/nusantara-v1-release-candidate (frontend)
Rollback point: commit ad082ba9 (208/210 PASS)

## Pendekatan

Incremental, evidence-first. Tidak membangun V2, tidak mengganti arsitektur keseluruhan, tidak duplikasi LIA Engine, tidak hardcode jawaban benchmark. Semua modul baru difokuskan pada Master Q&A dan Ground Truth Validation sebelum tuning Answer Engine.

## Fase A — Dataset Foundation (WP-00 s.d. WP-06)

| WP | Aksi | Lokasi kode | Metode uji | Target |
|----|------|-------------|------------|--------|
| WP-00 | Buat BASELINE_ENGINEERING_STATUS.json, AUDIT_FINDINGS_BACKLOG.json, IMPLEMENTATION_PLAN.md | root | Reviu fakta repo | 3 deliverable |
| WP-01 | Ekstrak evidence record dari 42 .md + PDF (sha256, pdf_page, section, source_text, verification_status) | scripts/evidence_extractor.py (baru) | Verifikasi SHA-256, 42/42 SOP, tidak ada page 0 | qa_evidence_mapping.json |
| WP-02 | Sempurnakan structured_sop_parser agar setiap bidang retensi evidence_page; usable untuk semua SOP | scripts/structured_sop_parser.py | Parse 42 SOP, integrity=PASS, tidak ada fabricated fact | structured knowledge reusable |
| WP-03 | Remediasi 210 Master Q&A existing; klasifikasikan 2 REVIEW root cause | scripts/sync/benchmark/results/ | Re-run 2 skenario REVIEW | Seluruh record status validasi jelas |
| WP-04 | Bangun master_qa_generator.py (rule-based + template, LLM optional) | master_qa_generator.py | Generate 420 skenario dari evidence, deteksi duplikat | master_qa_dataset.jsonl |
| WP-05 | Data contract validator (qa_dataset_validator.py) | qa_dataset_validator.py | Validasi semua record terhadap skema WP-05 | 100% valid |
| WP-06 | Ground truth validator (ground_truth_validator.py) | ground_truth_validator.py | Cek source existence, page validity, fact entailment, numerik, negasi, kondisi, komplek, kontradiksi | VERIFIED/REVIEW_REQUIRED/REJECTED |

Gate A: Master Q&A valid (semua record divisilangkan ground truth).

## Fase B — Intelligence Evaluation (WP-11, WP-12, WP-16, WP-17, WP-18)

| WP | Aksi | Lokasi kode | Metode uji | Target |
|----|------|-------------|------------|--------|
| WP-11 | Semantic evaluator dengan hard failure gates (fakta salah, klaim tanpa evidence, SOP salah, halaman invalid, required fact terlewat, kontradiksi, abstain salah, kebocoran konteks) | semantic_evaluator.py | Negative tests (tanamkan kesalahan, evaluator harus menolak) | 0 false PASS, 0 critical hallucination |
| WP-12 | Relevance scorer (SOP identity, intent-to-section, semantic, keyword, ranking, condition, duplicate filter) | relevance_scorer.py | Recall@K, Precision@K, wrong-SOP rate, latency | Recall ≥95% |
| WP-16 | Pisahkan dataset development/validation/holdout; anti-overfitting; no hardcode | dataset splits | Cek tidak ada parafrasa bocor antar split | 252/84/84 |
| WP-17 | Benchmark runner melalui /v1 chat runtime (TestClient / in-process LiaEngine), checkpoint, resume, per-SOP/per-kategori | benchmark_runner.py | Jalankan 420 skenario, simpan hasil lengkap | Machine + human report |
| WP-18 | Root cause classifier (INTENT_ERROR, WRONG_SOP, ..., EVALUATOR_ERROR, RUNTIME_ERROR) | root_cause_classifier.py | Klasifikasikan REVIEW/FAIL/ERROR, buat regression test per root cause | Setiap gagal punya root cause |

Gate B: Evaluator valid dan baseline baru tersedia.

## Fase C — Intelligence Improvement (WP-07 s.d. WP-10, WP-13 s.d. WP-15)

| WP | Aksi | Lokasi kode | Metode uji | Target |
|----|------|-------------|------------|--------|
| WP-07 | Kondisi dan pengecualian (identifikasi kondisi, aturan umum vs pengecualian, klarifikasi, abstain) | answer_composer.py + engine | Conditional accuracy ≥95% | Conditional ≥95% |
| WP-08 | Semantik dan intent (bahasa sehari-hari, singkatan, typo ringan, sinonim, parafrase, follow-up) | IntentEngine (existing) | Semantic Q&A accuracy ≥95% | Semantic ≥95% |
| WP-09 | Multi-SOP dan relasi (bandingkan syarat/prosedur/waktu, hindari pencampuran fakta) | answer_composer.py | Multi-SOP accuracy ≥95% | Multi-SOP ≥95% |
| WP-10 | Percakapan multi-turn (SOP aktif, topik aktif, follow-up, clarifikasi, session isolation) | ContextEngine (existing) | Conversational accuracy ≥95%, 0 kebocoran konteks | Conversational ≥95% |
| WP-13 | Natural Answer Composition (outline, duplicate removal, citation attachment, final verification) | answer_composer.py | Jawaban natural, lengkap, tidak berulang | Completeness ≥95% |
| WP-14 | Citation page validation (100% valid untuk PASS) | citation_validator.py | Cek dokumen, hash, halaman, evidence mendukung klaim, dapat dibuka frontend | Citation validity 100% |
| WP-15 | Answer quality gate (intent, fakta lengkap, relevansi, kondisi, duplikasi, kontradiksi, sitasi, evidence) | answer_quality_gate.py | Retry terbatas, fallback/abstain jika tidak cukup | Quality gate lulus |

Gate C: Peningkatan kecerdasan terukur.

## Fase D — Runtime Integration (WP-19 s.d. WP-21)

| WP | Aksi | Lokasi kode | Metode uji |
|----|------|-------------|------------|
| WP-19 | Unified chat API (/v1 chat) response contract, frontend rendering natural answer, markdown, sitasi, follow-up, loading/error/retry, session isolation | lia_engine.py + frontend | Contract testing, browser E2E minimal 1 skenario per SOP |
| WP-20 | Lean runtime (Fast Path, Deep Path, Safe Fallback, cache versi dokumen, circuit breaker, timeout) | lia_engine.py | p95 Fast Path ≤2s, p95 Deep Path ≤30s, restart recovery 5/5, endurance 100 mixed requests |
| WP-21 | Unit, integration, contract, knowledge pipeline, semantic evaluator, ground truth validator, citation validation, runtime API, browser E2E, security, regression, performance, negative tests | tests/ | Semua test lulus, evaluator mendeteksi semua kesalahan kritis ditanamkan |

Gate D: Chat Nusantara berjalan nyata.

## Fase E — Acceptance and Delivery (WP-22 s.d. WP-25)

| WP | Aksi | Lokasi | Metode uji |
|----|------|--------|------------|
| WP-22 | Cek semua target acceptance (≥95% accuracy, ≥98% factual, citation 100%, 0 hallucination, 0 false PASS, 0 context leakage, 0 runtime ERROR, 0 hardcode) | MASTER_QA_RELEASE_STATUS.json | Laporan per kategori dan per SOP |
| WP-23 | Deliverable lengkap (source, dataset, tests, reports) | root | Reviu lengkap |
| WP-24 | Master Q&A Report yang dapat dibaca owner (per skenario: SOP, pertanyaan, expected, actual, evidence, halaman, fakta, kesalahan, skor, status, root cause) | MASTER_QA_ENGINEERING_REPORT.md | Owner dapat membaca tanpa script |
| WP-25 | Identifikasi branch integrasi, rollback point, commit modular, regression sebelum push, push, commit SHA, manifest sinkronisasi, PC sync PENDING jika offline | Git + manifest | Commit SHA aktual, manifest sinkronisasi |

Gate E: Release candidate terverifikasi dan siap disinkronkan.

## Aturan non-negootiabel yang dipatuh

- Pertahankan Core Engine dan LIA Engine existing.
- 42 PDF SOP asli sebagai sumber kebenaran.
- Tidak ada hardcode jawaban benchmark.
- Tidak ada expected answer dibaca runtime sebagai sumber jawaban.
- Tidak ada endpoint publik.
- Tidak ada data pribadi/SOP ke provider eksternal tanpa otorisasi.
- Tidak ada force push / destructive reset.
- Jika target tidak tercapai: status PARTIAL atau BLOCKED dengan bukti.

## Urutan kerja konkret (minggu ini)

1. WP-00 deliverable (selesai).
2. scripts/evidence_extractor.py → qa_evidence_mapping.json (WP-01).
3. Perbaiki structured_sop_parser evidence_pages (WP-02).
4. Perbaiki bug lia_engine.py _structured_answer (lines → lines_out, halaman 0) (AF-007/008/009).
5. master_qa_generator.py → master_qa_dataset.jsonl + splits (WP-04/05/16).
6. qa_dataset_validator.py + ground_truth_validator.py (WP-05/06).
7. semantic_evaluator.py + relevance_scorer.py + citation_validator.py (WP-11/12/14).
8. answer_composer.py + answer_quality_gate.py (WP-13/15).
9. benchmark_runner.py + root_cause_classifier.py (WP-17/18).
10. Tests + reports + commit + push (WP-21/22/23/24/25).
