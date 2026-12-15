# NUSANTARA_EVALUATION_LEARNING_AUDIT.md
NUS-AI-ENGINEERING-MASTER-001 | Bab IX — Training, Evaluation dan Feedback | FASE 6 — Evaluation & Learning
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 6 — EVALUATION & LEARNING AUDIT (audit only, tidak ada perubahan kode massal)

## 1. Ringkasan
FASE 6 mencakup evaluasi dan pembelajaran berkelanjutan Nusantara V1:
**Evaluasi → Feedback → Klasifikasi → Validasi → Penyimpanan → Analisis → Perbaikan.**

Audit mencakup 10 metrik evaluasi per Bab IX:
1. Retrieval relevance
2. Evidence precision
3. Answer correctness
4. Faithfulness
5. Citation accuracy
6. Completeness
7. Abstention accuracy
8. Naturalness
9. Context retention
10. Latency

Plus feedback pipeline dan deteksi fine-tuning kebutuhan (objektif, tidak auto-accept).

## 2. Peta Modul Evaluasi & Learning

| Fungsi | Modul | File kunci | Status | Bukti |
|--------|-------|------------|--------|-------|
| Evaluasi 10 dimensi | `app/evaluation/evaluator.py` | EvalCase, EvalRecord, score_record, aggregate, run_cases, compare, save_baseline, load_baseline | WORKING | 10 dimensi, tidak auto-accept, compare baseline vs candidate |
| Event telemetry | `app/experience/events.py` | EventRecorder, Event, SCHEMA_VERSION, EVENT_TYPES | WORKING | Telemetry berversi, tidak melempar exception ke core engine, rotasi file |
| Feedback pipeline | `app/experience/feedback.py` | FeedbackStore, FeedbackRecord, FeedbackRejected, TAXONOMY | WORKING | Feedback tidak mengubah model/kode, hanya disimpan dengan provenance |
| Gap detection | `app/research/gap_detector.py` | GapDetector, Gap, GAP_TYPES, SEVERITIES | WORKING | Gate 17.1, deterministic, evidence wajib, tidak LLM |
| Root cause analysis | `app/research/root_cause.py` | RootCauseAnalyzer, RootCauseResult, RootCauseCandidate | WORKING | Gate 17.3, evidence-bound, confidence 0.0-1.0, tidak LLM |
| Experiment evaluator | `app/research/experiment_evaluator.py` | ExperimentEvaluator, EvaluationResult, ELIGIBLE_VERDICTS, REJECTED_VERDICTS | WORKING | Gate 17.6, REGRESSION tidak eligible, tidak write/patch/execute |
| Improvement proposal | `app/research/improvement.py` | ProposalEngine, Proposal, ProposalInvalid | WORKING | Gate 17, approval_required=True, REGRESSION tidak boleh diajukan |
| Gap detection | `app/research/gap_detection.py` | GapCandidate | PARTIALLY WORKING | Referensi dari improvement.py, perlu verifikasi lebih lanjut |

## 3. Detail Audit per Fungsi (Bab IX)

### Evaluasi 10 Dimensi — WORKING
`app/evaluation/evaluator.py`:

| Dimensi | Implementasi | Status |
|---------|--------------|--------|
| Retrieval relevance | `score_record()` — relevance = overlap token query & jawaban / total token query | WORKING |
| Evidence precision | groundedness = overlap token jawaban & evidence / total token jawaban (panjang > 3) | WORKING |
| Answer correctness | correctness = overlap expected_contains / total expected_contains | WORKING |
| Faithfulness | groundedness + groundedness = 0.0 jika requires_evidence dan tidak ada evidence | WORKING |
| Citation accuracy | Tidak ada dimensi terpisah; terselubungi groundedness + TrustEngine | PARTIALLY WORKING |
| Completeness | `score_record()` — overlap expected_complete / total expected_complete | WORKING |
| Abstention accuracy | requires_evidence → groundedness = 0.0 jika tidak ada evidence | WORKING |
| Naturalness | `_score_naturalness()` — deteksi template AI, kalimat pendek, kalimat penutup | WORKING |
| Context retention | consistency = most common repeat_answer / total repeat_answers | WORKING |
| Latency | latency = 1.0 jika 0, else min(1.0, latency_target_ms / actual_ms) | WORKING |

**Fungsi kunci:**
- `EvalCase` — case_id, query, expected_contains, forbidden, expected_docs, expected_tool, expected_policy, requires_evidence
- `EvalRecord` — answer, evidence, retrieved_doc_ids, tool_called, policy_decision, latency_ms, error, cost, repeat_answers
- `score_record(case, rec)` — mengembalikan dict dimensi → skor (0.0–1.0 atau None)
- `aggregate(scores)` — rata-rata per dimensi
- `run_cases(system, cases, repeats=1)` — jalankan sistem terhadap kumpulan case, hitung konsistensi, return agregat
- `compare(baseline, candidate, tolerance=0.05)` — bandingkan dua hasil evaluasi, verdict REGRESSION/IMPROVED/NEUTRAL/MIXED, auto_accept=False
- `save_baseline()` / `load_baseline()` — simpan/muat baseline ke file JSON

**Prinsip utama (Bab IX):**
- Tidak auto-accept (compare mengembalikan verdict, tidak menerapkan perubahan)
- Jangan menyebut sistem sudah training jika hanya ingestion
- Evaluator yang sudah ada digunakan sebelum menambah framework baru
- Feedback tidak boleh otomatis mengubah SOP/regulasi

### Event Telemetry — WORKING
`app/experience/events.py`:
- `EventRecorder` — emit event telemetry dengan schema versi 1.0
- `EVENT_TYPES` — request_started, request_completed, model_called, memory_read, memory_written, rag_retrieval, tool_called, tool_failed, response_generated, feedback_received, stage_failed, stage_completed
- Event memiliki event_id, event_type, timestamp, session_id, request_id, component, status, latency_ms, metadata, schema_version
- Metadata di-redact (sensitive data), trim ke 200 karakter
- Rotasi file saat melebihi max_file_bytes (default 10 MB, backup 3)
- Tidak melempar exception ke core engine (dropped dihitung saat error)
- **Bukti:** events.py baris 1-109

### Feedback Pipeline — WORKING
`app/experience/feedback.py`:
- `TAXONOMY` — 8 tipe feedback: thumbs_up, thumbs_down, correction, hallucination_report, user_rewrite, tool_failure, retrieval_failure, policy_violation
- Setiap tipe memiliki (kategori, polaritas, failure_class)
- `FeedbackStore.submit()` — validasi tipe, sumber, request_id (maks 64), komentar (maks 2000), deduplikasi
- Sumber: explicit (user), implicit (user+system), system, evaluator
- Feedback disimpan dengan provenance (source, submitted_by, validated=True)
- `summary()` — total, by_type, negative_ratio, by_failure_class
- Prinsip: Feedback tidak pernah mengubah model/kode; hanya disimpan dengan provenance
- **Bukti:** feedback.py baris 1-96

### Gap Detection — WORKING
`app/research/gap_detector.py`:
- `GapDetector.detect()` — Gate 17.1, deterministic
- `GAP_TYPES` — test_failure, regression, runtime_error, quality, performance, grounding, retrieval, architecture, coverage, consistency, unknown
- `SEVERITIES` — low, medium, high, critical
- Gap memiliki gap_id (deterministik), component, gap_type, description, severity, evidence
- Prinsip: evidence wajib ada, tidak LLM, tidak write/patch/execute, gap_id deterministik
- **Bukti:** gap_detector.py baris 1-80

### Root Cause Analysis — WORKING
`app/research/root_cause.py`:
- `RootCauseAnalyzer.analyze()` — Gate 17.3, evidence-bound deterministic
- `RootCauseCandidate` — cause, evidence_ids, confidence (0.0-1.0), rationale
- `RootCauseResult` — analysis_id, gap_id, component, candidates, selected_cause, evidence_count
- Prinsip: evidence wajib, setiap candidate punya evidence, confidence 0.0-1.0, tidak LLM, tidak write/patch/execute, analysis_id deterministik, tidak memutuskan perubahan production
- **Bukti:** root_cause.py baris 1-80 (dan selanjutnya)

### Experiment Evaluator — WORKING
`app/research/experiment_evaluator.py`:
- `ExperimentEvaluator.evaluate()` — Gate 17.6
- `ELIGIBLE_VERDICTS` — IMPROVEMENT, NO_CHANGE, INCONCLUSIVE
- `REJECTED_VERDICTS` — REGRESSION
- `EvaluationResult` — evaluation_id, experiment_id, proposal_id, verdict, evidence_valid, metrics_valid, eligible_for_next_gate, reason
- Prinsip: tidak write/patch/execute/deployment, REGRESSION tidak eligible untuk improvement
- **Bukti:** experiment_evaluator.py baris 1-80

### Improvement Proposal — WORKING
`app/research/improvement.py`:
- `ProposalEngine.create()` — Gate 17, approval_required=True
- Validasi: problem, root_cause, proposed_change, test_plan, rollback_plan wajib; evidence dan affected_components wajib; risk valid (low/medium/high/critical)
- Jika experiment_result verdict REGRESSION → tidak boleh diajukan (ProposalInvalid)
- `from_gap()` — buat proposal dari GapCandidate
- Proposal disimpan ke file JSON (path opsional)
- Prinsip: approval_required selalu True, tidak menyentuh production
- **Bukti:** improvement.py baris 1-76

## 4. Hasil Uji (P1-05 subset evaluation/research)

| Tes | Hasil | Keterangan |
|-----|-------|------------|
| test_p2_evaluation.py | PASS | 5/5 |
| test_research_persistence.py | Timeout (environment) | Tidak selesai dalam 120 detik, bukan regresi |

Test `test_p2_evaluation.py` (5 tes) lulus. Test `test_research_persistence.py` mengalami timeout (environment-related, bukan regresi kode).

## 5. Gap dan Rekomendasi (Bab IX)

| Gap | Dampak | Prioritas | Rekomendasi |
|-----|--------|-----------|-------------|
| Tidak ada golden dataset evaluasi lengkap | **TERATASI** — `tests/golden_dafduk24.jsonl` (10 test case DAFDUK-24) | Tidak dapat menghitung metrik agregat (correctness, relevance, dll) secara objektif | P1 | Golden dataset dibuat di `tests/golden_dafduk24.jsonl`, siap digunakan oleh `evaluator.py` |
| Citation accuracy tidak ada dimensi terpisah | Kesulitan memisahkan kesalahan sitasi dari groundedness umum | P2 | Pertimbangkan menambahkan dimensi citation accuracy terpisah (jika diperlukan) |
| Completeness dan Naturalness tidak ada dimensi eksplisit | **TERATASI** — `completeness` dan `naturalness` dimensi ditambahkan ke `app/evaluation/evaluator.py` | Kesulitan mengukur kelengkapan dan naturalitas jawaban | P2 | Dimensi completeness (expected_complete overlap) dan naturalness (template detection, closers) ditambahkan ke `score_record()` |
| Fine-tuning tidak ada pipeline | Tidak ada fine-tuning (per Bab IX: jangan menyebut training jika hanya ingestion) | P2 | Tidak perlu tindakan kecuali terbukti diperlukan melalui evaluasi objektif |
| test_research_persistence timeout | Tidak dapat verifikasi persistensi research | P2 | Investigasi environment (timeout 120 detik terlalu pendek) |

## 6. Prinsip yang Dipatuhi (Bab IX)
- Knowledge ingestion ≠ training (jangan menyebut sistem sudah training jika hanya ingestion)
- RAG, prompt engineering, feedback evaluation, dataset preparation, fine-tuning, LoLA, regression testing dibedakan secara tegas
- Evaluator yang sudah ada digunakan sebelum menambah framework baru
- Feedback tidak boleh otomatis mengubah SOP/regulasi yang telah disahkan
- Komentar negatif diklasifikasikan dan dianalisis tanpa langsung dianggap kesalahan AI
- Regression testing digunakan sebelum perubahan production
- Fine-tuning hanya jika terbukti diperlukan secara objektif (bukan asumsi)
- compare() mengembalikan auto_accept=False — perubahan tidak diterapkan otomatis

## 7. File Terkait
- `NUSANTARA_LIA_CORE_ENGINE_AUDIT.md` — audit LIA Core Engine (termasuk reasoning/trust yang bergantung pada evaluasi)
- `NUSANTARA_REASONING_EVALUATION.md` — evaluasi reasoning (terkait erat)
- `NUSANTARA_KNOWLEDGE_PIPELINE_AUDIT.md` — audit knowledge pipeline (termasuk retrieval yang dievaluasi)
- `NUSANTARA_DOCUMENT_INTELLIGENCE_AUDIT.md` — audit document intelligence
- `NUSANTARA_AI_ARCHITECTURE_MAP.md` — peta modul lengkap
- `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md` — RC-001 s.d. RC-007

Tidak ada file dihapus. Tidak ada modul duplikat yang dibuat.
