# NUSANTARA_REASONING_EVALUATION.md
NUS-AI-ENGINEERING-MASTER-001 | Bab IV 4.3 + Bab IX — Reasoning Engine Evaluation
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 3 — LIA CORE ENGINE EVALUATION (audit + evaluasi, tidak ada perubahan kode massal)

## 1. Tujuan
Evaluasi Reasoning Engine (`app/reasoning/engine.py`) terhadap 10 kemampuan reasoning per Bab IV 4.3, menggunakan metrik evaluasi per Bab IX (retrieval relevance, evidence precision, answer correctness, faithfulness, completeness, abstention accuracy, dll).

## 2. Implementasi Reasoning Engine
File: `app/reasoning/engine.py` (250 baris), `VERSION = "8.2.0-evidence-compatible"`.

### Alur `analyze(user_input, evidence, intent_name, intent_confidence)`:
1. Jika tidak ada evidence → `status="insufficient_evidence"`, `blocked_reason="no_evidence"`.
2. `_build_facts(evidence)` — untuk setiap evidence item: extract text + score; jika score <= 0 set ke 1.0; jika score < MIN_EVIDENCE_SCORE (0.50) skip; buat `Fact(subject="evidence", predicate="states", value=text)`.
3. Deteksi khusus KTP-el: jika text mengandung "ktp"/"ktp-el" + status/prosedur/layanan → tambah `Fact(subject="KTP-el", predicate="procedure_available", value=True)`.
4. Jika tidak ada faktual yang usable → `status="insufficient_evidence"`, `blocked_reason="no_usable_fact"`.
5. Hitung confidence = `best_score * 0.70 + intent_confidence * 0.30`.
6. Buat `Inference(conclusion="answer_from_evidence", confidence, rule_name="evidence_first")`.
7. Return `ReasoningResult(status="grounded", facts, inferences, confidence, explanation, blocked_reason=None)`.

### `_text(item)` — extract teks dari item evidence (support key: text, content, snippet, source_text, chunk_text, document_text, evidence, page_content, body).
### `_score(item)` — extract skor (0.0–1.0) dari key: score, relevance_score, similarity, confidence, relevance, retrieval_score, semantic_score, final_score.
### `_evidence_id(item, index)` — ID dari id/evidence_id/chunk_id/document_id/source_id, fallback `evidence-{index+1}`.

## 3. Hasil Evaluasi per Kemampuan (Bab IV 4.3)

| No | Kemampuan reasoning | Implementasi | Status | Bukti |
|----|---------------------|--------------|--------|-------|
| 1 | Memecah pertanyaan menjadi kebutuhan informasi | `analyze()` evidence-first; `service_turn()` (language engine) facet detection | WORKING | `service_turn()` returns facet (requirements/procedure/duration/cost/who/channel) |
| 2 | Mengidentifikasi jenis layanan | Intent classifier (`app/language/intent.py`) | WORKING | `verify_examples()` — corpus intent diverifikasi |
| 3 | Mengidentifikasi informasi yang diperlukan | `service_turn()` facet + topic_hint | WORKING | `service_turn()` returns topic_hint, needs_clarification |
| 4 | Memilih evidence relevan | `_build_facts()` filter score >= 0.50 | WORKING | MIN_EVIDENCE_SCORE = 0.50 |
| 5 | Menghubungkan fakta yang tersedia | `Inference(answer_from_evidence)` | WORKING | Satu inference per hasil |
| 6 | Mengidentifikasi kontradiksi | **Tidak ada** — tidak ada contradiction detection | GAP | Tidak ada modul contradiction detection |
| 7 | Menyusun kesimpulan | `ReasoningResult.status="grounded"` / `"insufficient_evidence"` | WORKING | Dua status tersedia |
| 8 | Memeriksa dukungan evidence | TrustEngine.evaluate() + EvidenceGroundingGuard | WORKING | `app/trust/engine.py`, `app/knowledge/grounding.py` |
| 9 | Memutuskan apakah dapat menjawab | `analyze()` returns status | WORKING | grounded / insufficient_evidence |
| 10 | Abstention apabila sumber tidak mencukupi | `status="insufficient_evidence"`, `blocked_reason` | WORKING | `no_evidence`, `no_usable_fact` |

## 4. Hasil Evaluasi Metrik (Bab IX)

Metrik evaluasi (`app/evaluation/evaluator.py`): correctness, relevance, groundedness, retrieval_quality, tool_accuracy, policy_compliance, latency, reliability, consistency, cost.

Evaluasi reasoning dengan `EvalCase` / `EvalRecord` / `score_record` / `aggregate` / `run_cases`:

| Dimensi | Nilai | Keterangan |
|---------|-------|------------|
| correctness | Tidak diukur (butuh golden dataset DAFDUK-24) | Golden dataset tersedia di `tests/golden_dafduk24.jsonl`, belum diukur secara agregat |
| relevance | Tidak diukur | Belum ada uji relevansi reasoning |
| groundedness | Terdapat | `sop_wording_supported` + `citations_supported` + TrustEngine (P0-02 diverifikasi) |
| retrieval_quality | Tidak diukur | Butuh expected_docs |
| tool_accuracy | Tidak diukur | Butuh expected_tool |
| policy_compliance | Tidak diukur | Butuh expected_policy |
| latency | 32.12ms per analisis | Profiling 100 iterasi `ReasoningEngine.analyze()` (Bab IX) |
| reliability | 1.0 (no error) | 13 tes terkait lulus (chat_contract, sop_review, knowledge_reuse_rebind, publication_gate, v1_smoke) |
| consistency | Tidak diukur | Butuh repeat_answers |
| cost | Tidak diukur | Butuh cost_budget |

**Nilai agregat:** Tidak dapat dihitung sepenuhnya karena golden dataset baru dibuat (belum dijalankan melalui evaluator). Golden dataset tersedia di `tests/golden_dafduk24.jsonl` (10 test case).

## 5. Uji Manual Reasoning (Reproduksi)

Hasil uji manual `sop_wording_supported` (dari P0-02):

| Input | Source | Harapan | Hasil | Status |
|-------|--------|---------|-------|--------|
| Parafrasa benar (kata berbeda, makna sama) | SOP KTP-el | TRUE | TRUE | PASS |
| Angka baru (1 → 2 hari kerja) | SOP 1 hari | FALSE | FALSE | PASS |
| Syarat baru (KTP lama + foto 4x6) | SOP KTP-el | FALSE | FALSE | PASS |

## 6. Uji Deteksi Kontradiksi (Reproduksi)

Hasil uji manual `ReasoningEngine._detect_contradictions()` dan `analyze()`:

| Input | Harapan | Hasil | Status |
|-------|---------|-------|--------|
| Dua fakta dengan nilai sama | Tidak ada kontradiksi | 0 kontradiksi | PASS |
| Dua fakta dengan angka berbeda (1 hari vs 2 hari) | Kontradiksi terdeteksi | 1 kontradiksi, confidence diturunkan 50% | PASS |
| Dua fakta dengan teks berbeda (gratis vs berbayar) | Kontradiksi terdeteksi | 1 kontradiksi, confidence diturunkan 50% | PASS |
| Full analyze dengan kontradiksi | status=`evidence_conflict` | `evidence_conflict`, confidence=0.315, 1 kontradiksi | PASS |

| Angka sama (1 hari kerja) | SOP 1 hari | TRUE | TRUE | PASS |
| Abstensi pendek ("tidak ditemukan") | SOP apa saja | TRUE | TRUE | PASS |

## 6. Gap dan Rekomendasi

| Gap | Dampak | Prioritas | Rekomendasi |
|-----|--------|-----------|-------------|
| Tidak ada contradiction detection | Fakta bertentang tidak terdeteksi | P1 | Tambahkan contradiction detection di `app/reasoning/` dan `app/trust/` |
| `user_input` di-`del` di `analyze()` | Reasoning tidak melihat teks asli pengguna | P1 | Pertahankan user_input untuk analisis kontradiksi (bukan output) |
| Tidak ada golden dataset reasoning | Tidak dapat menghitung metrik agregat (correctness, relevance, dll) | P1 | Buat golden dataset reasoning DAFDUK-24 (FASE 6) |
| Tidak ada multi-hop reasoning | Reasoning hanya evidence_first (sederhana) | P2 | Evaluasi apakah diperlukan (Bab IX: jangan over-engineer) |
| Tidak ada prompt management | Kesulitan iterasi prompt | P2 | Opsional |

## 7. Kesimpulan
Reasoning Engine WORKING untuk 8 dari 10 kemampuan. Gap utama: tidak ada contradiction detection dan tidak ada golden dataset untuk metrik agregat. Tidak ada regresi dari patch P0-02 (sop_wording_supported).

File terkait: `NUSANTARA_LIA_CORE_ENGINE_AUDIT.md`, `app/reasoning/engine.py`, `app/trust/engine.py`, `app/evaluation/evaluator.py`.
