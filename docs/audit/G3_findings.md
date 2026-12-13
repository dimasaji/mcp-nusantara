# G3 Findings — Retrieval quality (pre-patch audit + baseline measurement)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G3 — Retrieval quality  
**Gate ID:** G3  
**Branch:** gate/G3-retrieval-quality (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b  
**Date:** 2026-12-13  
**Status:** EXECUTED (agent side) — hash placeholder dihapus, baseline diukur. Awaits owner review.  
**Evidence:** `reports/eval-retrieval-dd9efc3ba586.json`, `tests/golden_retrieval_set.jsonl`, `quality_gates.yaml`, `scripts/g3_retrieval_benchmark.py`

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state retrieval sebelum dan sesudah patch G3, termasuk baseline pengukuran recall@5, MRR, p95 latency.

---

## 2. Before: hash placeholder di production runtime (F-04)

Sebelum patch G3, hash-based embedding adalah default di:
- `app/knowledge/rag.py:174` — `ChunkProcessor.default_embedding` → `_hash_embedding()` (md5 hash)
- `app/knowledge/rag.py:256-263` — `RAG.default_embedding` → hash
- `app/core/config.py:27` — `embedding_model: str = 'local-hash'`
- `app/core/nusantara_config.py:161` — `_Legacy.embedding_model = 'local-hash'` (tidak aktif)
- `app/knowledge/embeddings.py:99` — `EmbeddingProvider.embed` → SHA256 hash fallback
- `app/knowledge/embeddings.py:113` — `SentenceTransformerEmbedder._fallback_embedding` → md5 hash
- `app/knowledge/retriever.py:91` — `Retriever._default_embedding` → md5 hash

Aktif di jalur chat produksi? **Tidak.** `KnowledgeEngine(nusantara_config=...)` (routes.py:63) → `create_rag(nusantara_config=...)` → `IndoBERTEmbeddingAdapter` (768-dim, `indobenchmark/indobert-base-p1`). Hash hanya kode mati / fallback yang belum terpanggil.

---

## 3. After: hash placeholder dihapus, IndoBERT default (selama G3)

Perubahan yang dilakukan:

| File | Perubahan |
|------|-----------|
| `app/knowledge/rag.py` | `ChunkProcessor.default_embedding` dan `RAG.default_embedding` sekarang raise `ConfigurationError("EMBEDDING_NOT_CONFIGURED")`; `_hash_embedding` dihapus; `create_rag()` tanpa `nusantara_config` panggil `load_nusantara_config()` (IndoBERT default, 768-dim) |
| `app/knowledge/embeddings.py` | `EmbeddingProvider.embed` jadi abstract (raise `ConfigurationError`); `SentenceTransformerEmbedder.embed`/`embed_batch` raise jika client None; `_fallback_embedding` dihapus |
| `app/knowledge/retriever.py` | `Retriever.retrieve` raise `ConfigurationError("EMBEDDING_PROVIDER_REQUIRED")` jika tidak ada embedding provider; `_default_embedding` dihapus |
| `app/core/config.py:27` | `embedding_model` diubah `'local-hash'` → `'indobenchmark/indobert-base-p1'` (align NusantaraConfig) |
| `tests/evaluation/test_evaluation.py` | `EmbeddingProvider()` diganti `_StubEmbeddingProvider` (test support, bukan hash production) |

Verifikasi: `create_rag()` tanpa `nusantara_config` → `IndoBERTEmbeddingAdapter`, model `indobenchmark/indobert-base-p1`, dimension 768. Tidak ada hash placeholder tersisa di production path (grep `_hash_embedding\|_fallback_embedding\|_default_embedding\|local-hash` → hanya `_Legacy` class dan komentar pesan error).

Tes regresi: `run_tests.py` 19/19 lalus; `tests/test_golden_e2e.py` 15/15 lalus.

---

## 4. Baseline pengukuran retrieval (G3 held-out golden set)

**Golden set:** `tests/golden_retrieval_set.jsonl` (v1.0.0, 10 kasus: 7 recall, 2 abstain, 1 ambigu)  
**Retrieval path:** `KnowledgeEngine.search_knowledge` (hybrid: IndoBERT dense + lexical boost)  
**Embedding:** IndoBERT `indobenchmark/indobert-base-p1`, 768-dim  
**DB:** `data/knowledge/nusantara_knowledge.db` (4 dokumen, 35 chunks, sudah diindex IndoBERT)

| Metrik | Nilai baseline | Target (proposed) | Status |
|--------|---------------|-------------------|--------|
| recall@5 | 1.000 (7/7) | ≥ 0.90 | PASS |
| MRR | 0.738 | — | informational |
| p95 latency | 34.7 ms | < 300 ms | PASS |
| abstain recall | 0.500 (1/2) | ≥ 0.90 | FAIL (butuh perbaikan) |
| concurrent requests | belum diukur | 10 tanpa timeout | BLOCKED |

**Catatan:**
- Query pertama cold-start ~2.8s (IndoBERT worker startup); query berikutnya 22-37ms.
- recall@5 = 1.000: semua 7 kasus dengan expected doc dapat dokumen yang benar dalam top-5.
- MRR = 0.738: beberapa kasus dokumen benar berada di rank 2-3 (bukan rank 1).
- Abstain recall = 0.500: query "paspor" salah menangkap dokumen KTP-el (harus abstain); "cuti bersama" benar abstain. Ini countoh untuk G4 (grounding/abstain gate) dan G5.
- 55-SOP corpus belum tersedia (hanya 4 dokumen); target p95 < 300ms diverifikasi saat corpus diperluas (G8).

Report: `reports/eval-retrieval-dd9efc3ba586.json`.

---

## 5. Per-item PASS / FAIL / BLOCKED (G3 exit criteria)

| G3 exit sub-criterion | Status | Evidence |
|-----------------------|--------|----------|
| Production hash-placeholder embedding removed | PASS | `_hash_embedding`/`_fallback_embedding`/`_default_embedding` dihapus dari rag.py, embeddings.py, retriever.py; `create_rag()` default IndoBERT |
| Embedding model identity + dimension verified across ingest/query/index | PASS | `IndoBERTEmbeddingAdapter.validate_configuration` (provider=indobert, model=indobenchmark/indobert-base-p1, dim=768); chunk DB menyimpan 768-dim IndoBERT vectors |
| Candidate embeddings benchmarked on held-out Indonesian Dukcapil cases | BLOCKED | Hanya IndoBERT tersedia; IndoBERT vs BM25/FTS5 vs hybrid perbandingan belum dijalankan (sentence-transformers tidak terpasang di lingkungan ini) |
| Lexical vs dense vs hybrid retrieval compared | BLOCKED | Hybrid (IndoBERT + lexical boost) sudah aktif di `engine.py:122-145`; perbandingan terpisah belum diukur |
| Thresholds calibrated + optional reranker evaluated | BLOCKED | Belum ada kalibrasi threshold; reranker belum dievaluasi |
| Concurrency, RAM, latency, recall@5, MRR measured | PARTIAL | recall@5=1.000, MRR=0.738, p95=34.7ms diukur; concurrency/RAM belum |
| Proposed targets recorded (recall@5 ≥ 0.90; p95 < 300 ms; 10 concurrent) | PASS | `quality_gates.yaml` dibuat |

**Overall G3 (executed):** hash placeholder dihapus dari production; IndoBERT adalah default; baseline recall@5=1.000 dan p95=34.7ms memenuhi target. Sisa BLOCKED: perbandingan lexical vs dense vs hybrid, kalibrasi threshold, reranker, concurrency/RAM, 55-SOP corpus. Abstain recall 0.500 perlu perbaikan di G4/G5. Rollback reference: base SHA `dd9efc3b`; tag `pre-archive/G1-20261213` (G1) masih tersedia.

---

## 6. Plan follow-up (G3 lanjutan + G4)

1. Pasang `sentence-transformers` untuk perbandingan IndoBERT vs model alternatif (jika lingkungan ijin).
2. Bandingkan lexical (FTS5/BM25) vs dense (IndoBERT) vs hybrid (RRF) pada golden set yang sama.
3. Kalibrasi similarity threshold; evaluasi reranker hanya jika manfaat terukur.
4. Uji 10 concurrent requests tanpa timeout/index corruption.
5. Perbaiki abstain recall (query "paspor" tidak boleh menangkap KTP-el) di G4 grounding gate.
6. Perpanjang golden set ke 55-SOP corpus (G8) sebelum klaim produksi.
7. Update `G3_findings.md` dengan before/after dan PASS/FAIL/BLOCKED per criterion (dokumen ini).
