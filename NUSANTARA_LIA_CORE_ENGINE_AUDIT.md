# NUSANTARA_LIA_CORE_ENGINE_AUDIT.md
NUS-AI-ENGINEERING-MASTER-001 | Bab IV — LIA Core Engine Audit
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 3 — LIA CORE ENGINE AUDIT (audit only, tidak ada perubahan kode massal)

## 1. Ringkasan
LIA (Lia Core Engine) adalah pusat kecerdasan Nusantara. Audit mencakup 7 kemampuan per Bab IV:
1. Language Understanding
2. Context Understanding
3. Reasoning Engine
4. Knowledge Intelligence
5. Natural Answer Composition
6. Evidence and Trust Intelligence
7. Continuous Improvement

Modul yang di-audit: `app/language/*`, `app/context/*`, `app/reasoning/*`, `app/trust/*`, `app/evaluation/*`, `app/hermes/agent.py`, `app/knowledge/grounding.py`.

## 2. Klasifikasi Modul (Bab IV)

| Kemampuan | Modul | File kunci | Status | Bukti |
|-----------|-------|------------|--------|-------|
| 4.1 Language Understanding | `app/language/` | engine.py, normalizer.py, intent.py, entity.py, schemas.py, semantic/ | WORKING | Pipeline normalize → detect → intent → entity → structured understanding. `verify_examples()` ada. Tes language tidak gagal dalam P1-05 subset. |
| 4.2 Context Understanding | `app/context/` | engine.py, context_builder.py, session.py, schemas.py | WORKING | Session management, history, pruning, deduplicate, privacy filter (NIK/HP/email/alamat), missing information check. Tes session_memory, document_context, mcp_stdio lulus. |
| 4.3 Reasoning Engine | `app/reasoning/` | engine.py, planner.py, evaluator.py, schemas.py | PARTIALLY WORKING | Evidence-first, MIN_EVIDENCE_SCORE=0.50, builds facts/inferences. Tidak ada deteksi kontradiksi yang kuat, tidak ada abstention based on contradiction. |
| 4.4 Knowledge Intelligence | `app/knowledge/` | engine.py, grounding.py, store.py, rag.py, retriever.py, publication_sync.py, public_dafduk24.py | PARTIALLY WORKING | SOP detection by intent (bukan hanya nama file). Diverifikasi P1-04. |
| 4.5 Natural Answer Composition | `app/hermes/` | agent.py (89 KB) | PARTIALLY WORKING | Bergantung pada LLM (Nemotron/Ollama). Patch P0-02 diterapkan (sop_wording_supported tidak menolak parafrasa benar). |
| 4.6 Evidence and Trust Intelligence | `app/trust/`, `app/knowledge/grounding.py` | engine.py (trust), grounding.py | WORKING | Trust assessment (supports_claim, confidence, risk_level, requires_human), EvidenceGroundingGuard (validate, validate_service_rewrite). |
| 4.7 Continuous Improvement | `app/evaluation/` | evaluator.py | WORKING | 10 dimensi evaluasi (correctness, relevance, groundedness, retrieval_quality, tool_accuracy, policy_compliance, latency, reliability, consistency, cost). Tidak auto-accept. |

## 3. Detail Audit per Kemampuan

### 4.1 Language Understanding (WORKING)
**Pipeline:** `raw text → normalization → language detection → intent classification → entity extraction → StructuredUnderstanding → PipelineResult`

| Sub-kemampuan | Implementasi | Status |
|---------------|--------------|--------|
| Bahasa Indonesia sehari-hari | `TextNormalizer` (normalizer.py) — kamus singkatan (gw→saya, gak→tidak, blm→belum, dll), typo fix (dokum→dokumen, ktp→KTP), reduce repeats, whitespace | WORKING |
| Bahasa administrasi | DOMAIN_TERMS (KTP, KK, NIK, KIA, AKTA, DUKCAPIL, dll) | WORKING |
| Istilah kependudukan | EntityExtractor (KTP, KTP-EL, KK, KIA, AKTA, SIM, STNK, NPWP, NIB, dll) | WORKING |
| Variasi kalimat | Rule-based intent (_INTENT_DEFINITIONS: ask_document_status, request_document_issuance, ask_document_requirements, report_technical_issue, dll) | WORKING |
| Pertanyaan singkat/panjang/tidak lengkap | IntentClassifier dengan confidence scoring, fallback ke "unknown" | WORKING |
| Pertanyaan lanjutan | `service_turn()` — resolve aspek layanan (requirements/procedure/duration/cost/who/channel) dari konteks sebelumnya | WORKING |
| Kesalahan penulisan | Normalizer typo fixes + intent classifier normalisasi internal | WORKING |
| IndoBERT semantic | Optional (`SemanticIntentEngine`, `IndoBERTClient`) — TIDAK terpasang di environment ini | NOT VERIFIED (dependensi hilang) |

**Gap:** Tidak ada fine-tuning model bahasa; rule-based saja. Tidak ada uji kesalahan penulisan berat secara sistematis.

### 4.2 Context Understanding (WORKING)
| Sub-kemampuan | Implementasi | Status |
|---------------|--------------|--------|
| Mengingat konteks dalam session | `ContextEngine` + `SessionManager` — create/get/update/delete session | WORKING |
| Referensi pertanyaan sebelumnya | `ContextBuilder.build_context_for_generation()` — history + known facts + entities | WORKING |
| Pertanyaan lanjutan | `service_turn()` dengan `previous_topic`, `uses_context` flag | WORKING |
| Hindari kehilangan konteks | `prune_history()`, `deduplicate_history()`, `context_window_size` | WORKING |
| Membedakan konteks antar pengguna | Session isolation (session_id terpisah) | WORKING |
| Hindari konteks lama tidak relevan | `privacy_filter()` + prune window | WORKING |

**Gap:** Tidak ada uji konteks lintas sesi yang sangat panjang (>window). Tidak ada semantic memory (hanya lexical).

### 4.3 Reasoning Engine (PARTIALLY WORKING)
| Sub-kemampuan | Implementasi | Status |
|---------------|--------------|--------|
| Memecah pertanyaan menjadi kebutuhan informasi | `ReasoningEngine.analyze()` — evidence-first | WORKING |
| Mengidentifikasi jenis layanan | Intent classifier (4.1) | WORKING |
| Mengidentifikasi informasi yang diperlukan | `service_turn()` facet detection | WORKING |
| Memilih evidence relevan | `ReasoningEngine._build_facts()` — filter score >= MIN_EVIDENCE_SCORE (0.50) | WORKING |
| Menghubungkan fakta yang tersedia | Inference `answer_from_evidence` | WORKING |
| Mengidentifikasi kontradiksi | **Tidak ada** — tidak ada contradiction detection | GAP |
| Menyusun kesimpulan | `ReasoningResult.status="grounded"` / `"insufficient_evidence"` | WORKING |
| Memeriksa dukungan evidence | TrustEngine.evaluate() + EvidenceGroundingGuard | WORKING |
| Memutuskan apakah dapat menjawab | `analyze()` returns status | WORKING |
| Abstention apabila sumber tidak mencukupi | `status="insufficient_evidence"`, `blocked_reason="no_evidence"` | WORKING |

**Gap:** Tidak ada deteksi kontradiksi antar evidence. Tidak ada reasoning multi-hop yang kompleks (hanya evidence_first sederhana). `user_input` di-`del` di `analyze()` — reasoning tidak mempertahankan teks asli pengguna untuk analisis kontradiksi.

### 4.4 Knowledge Intelligence (PARTIALLY WORKING)
Lihat `NUSANTARA_AI_ARCHITECTURE_MAP.md` dan `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md`. SOP detection by intent (bukan hanya nama file). Diverifikasi P1-04.

### 4.5 Natural Answer Composition (PARTIALLY WORKING)
Ditangani oleh Hermes agent (`app/hermes/agent.py`) + LLM (Nemotron/Ollama). Patch P0-02 diterapkan:
- `sop_wording_supported` tidak lagi menolak parafrasa benar (kata umum tidak dianggap fakta baru)
- Hanya tolak fakta baru (angka/waktu/biaya/syarat baru yang tidak ada di source)
- `citations_supported` memvalidasi sitasi halaman/blok

**Gap:** Bergantung pada kualitas model LLM (Nemotron variant `low` — reasoning rendah). Tidak ada template answer composition yang terpisah dari LLM.

### 4.6 Evidence and Trust Intelligence (WORKING)
| Sub-kemampuan | Implementasi | Status |
|---------------|--------------|--------|
| Factual support | TrustEngine.evaluate() — avg relevance + coverage | WORKING |
| Citation accuracy | `citations_supported()` (document_citations.py) — validasi halaman/blok | WORKING |
| Evidence relevance | TrustEngine — coverage >= 0.3, avg_relevance >= 0.3 | WORKING |
| Evidence completeness | `identify_unsupported_claims()` | WORKING |
| Contradiction detection | **Tidak ada** — tidak ada contradiction detection di TrustEngine | GAP |
| Abstention decision | `supports_claim=False`, `requires_human=True` saat tidak grounded | WORKING |
| Final trust assessment | `TrustAssessment` (supports_claim, confidence, risk_level, requires_human, issues) | WORKING |

**Gap:** Tidak ada contradiction detection. Trust Engine tidak memvalidasi konten evidence (boundary Phase 4) — validasi semantik adalah tanggung jawab Grounding Guard.

### 4.7 Continuous Improvement (WORKING)
| Sub-kemampuan | Implementasi | Status |
|---------------|--------------|--------|
| Evaluasi jawaban | `app/evaluation/evaluator.py` — 10 dimensi, `score_record()`, `aggregate()`, `run_cases()` | WORKING |
| Feedback pengguna | `app/experience/` (events.py, feedback.py) | PARTIALLY WORKING |
| Koreksi knowledge | Knowledge pipeline (ingestion, cleaning, indexing) | PARTIALLY WORKING |
| Perbaikan prompt | Tidak ada prompt management terpisah | GAP |
| Regression testing | `tests/` — pytest, 1470 passed (P1-05) | WORKING |
| Dataset evaluasi | `EXAMPLES_MINIMUM` di intent.py | WORKING |
| Fine-tuning | **Tidak ada** — tidak ada fine-tuning pipeline | GAP (per Bab IX: jangan menyebut training jika hanya ingestion) |

## 4. Gap dan Rekomendasi (Bab IV)

| Gap | Dampak | Prioritas | Rekomendasi |
|-----|--------|-----------|-------------|
| Tidak ada contradiction detection (Reasoning + Trust) | Jawaban dengan fakta bertentang tidak terdeteksi | P1 | Tambahkan contradiction detection di `app/reasoning/` dan `app/trust/` |
| user_input di-`del` di ReasoningEngine.analyze() | Reasoning tidak melihat teks asli pengguna | P1 | Pertahankan user_input untuk analisis kontradiksi (tidak untuk output) |
| Tidak ada prompt management terpisah | Kesulitan iterasi prompt tanpa ubah kode | P2 | Tambahkan prompt registry (opsional, tidak wajib) |
| Tidak ada fine-tuning pipeline | Tidak ada peningkatan model secara berkelanjutan | P2 | Per Bab IX: jangan menyebut training jika hanya ingestion; fine-tuning hanya jika terbukti diperlukan |
| IndoBERT tidak terpasang | Semantic intent fallback ke rule-based saja | P1 | Instal IndoBERT jika semantic intent diperlukan (opsional) |

## 5. Bukti Verifikasi
- `tests/test_sop_review.py`: 13/13 lulus (individual)
- `tests/test_chat_contract.py`, `tests/test_v1_knowledge_reuse_rebind.py`, `tests/test_p0_2_publication_gate.py`, `tests/test_v1_smoke.py`: lulus
- `tests/test_phase3_observability.py`: 10/10 lulus
- P1-05 suite lengkap: 1470 passed (tidak ada regresi dari patch grounding)

## 6. File Terkait
- `NUSANTARA_REASONING_EVALUATION.md` — evaluasi reasoning (berkas ini adalah audit; evaluasi terpisah)
- `NUSANTARA_AI_ARCHITECTURE_MAP.md` — peta modul lengkap
- `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md` — RC-004 (grounding_result overwrite), RC-007 (langgraph dependensi)

Tidak ada file dihapus. Tidak ada modul duplikat yang dibuat. Perubahan hanya pada `app/knowledge/sop_review.py` (P0-02, sudah divalidasi).
