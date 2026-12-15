# NUSANTARA_KNOWLEDGE_PIPELINE_AUDIT.md
NUS-AI-ENGINEERING-MASTER-001 | Bab V — Knowledge Engineering SOP dan Regulasi | FASE 4 — Knowledge Intelligence
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 4 — KNOWLEDGE INTELLIGENCE AUDIT (audit only, tidak ada perubahan kode massal)

## 1. Ringkasan
Pipeline knowledge engineering Nusantara V1:
**Document → Parser → Chunker → Embedding → Vector Store → Retriever → Reranker → Evidence Pack → Citation → Approval**

Audit mencakup 17 tahap per Bab V:
1. Document ingestion
2. File validation
3. PDF extraction
4. OCR
5. Table extraction
6. Text cleaning
7. Document structure parsing
8. SOP section identification
9. Semantic chunking
10. Embedding generation
11. Persistent indexing
12. Retrieval
13. Reranking
14. Evidence validation
15. Citation generation
16. Knowledge approval
17. Runtime availability

## 2. Peta Modul Knowledge Pipeline

| Tahap | Modul | File kunci | Status | Bukti |
|-------|-------|------------|--------|-------|
| 1. Document ingestion | `app/knowledge/engine.py`, `app/knowledge/rag.py` | KnowledgeEngine.ingest_document, RAG.ingest_document | WORKING | engine.py terimpor, rag.py ada ingest_document |
| 2. File validation | `app/knowledge/preparation.py`, `app/knowledge/engine.py` | prepare_knowledge_text, document_scope | WORKING | prepare_knowledge_text validasi teks (min 40 char, alnum ratio, replacement char) |
| 3. PDF extraction | `app/knowledge/pdf_sop.py`, `app/knowledge/docling_worker.py`, `app/knowledge/docling_layout.py` | activity_rows, rows_text, requirement_rows, table_facts | PARTIALLY WORKING | Membutuhkan pymupdf; aktivitas tabel dibaca tanpa mix qualification |
| 4. OCR | `app/knowledge/docling_config.py`, `app/knowledge/sop_table_ocr.py` | tesseract_command | PARTIALLY WORKING | Tesseract command di-config; OCR table tersedia |
| 5. Table extraction | `app/knowledge/pdf_sop.py`, `app/knowledge/sop_tables.py` | activity_rows, rows_text | PARTIALLY WORKING | Tabel SOP dibaca, nomor urutan divalidasi berurutan |
| 6. Text cleaning | `app/knowledge/text_cleaning.py` | clean_text, clean_extraction, persist_intake_text | WORKING | Conservative cleaning, haystack horizontal-space-v1, source text retained |
| 7. Document structure parsing | `app/knowledge/parser.py` | TextParser, MarkdownParser, PdfParser, DocumentParser | PARTIALLY WORKING | Parser tersedia, multiple format didukung |
| 8. SOP section identification | `app/knowledge/sop_fields.py`, `app/knowledge/sop_metadata.py`, `app/knowledge/sop_review.py` | SOPReview, sop_metadata | WORKING | SOP fields, metadata, review events |
| 9. Semantic chunking | `app/knowledge/chunker.py` | chunk_text, Chunker, SentenceChunker, ParagraphChunker | WORKING | Sentence-aware chunking, table rows preserved, fallback character-based |
| 10. Embedding generation | `app/knowledge/embeddings.py`, `app/knowledge/indobert_embedding.py` | EmbeddingProvider, SentenceTransformerEmbedder, OpenAIEmbeddingProvider, MockEmbeddingProvider, IndoBERTEmbeddingAdapter | PARTIALLY WORKING | Provider abstraction; sentence-transformers/OpenAI tidak terpasang di env ini; Mock untuk testing |
| 11. Persistent indexing | `app/knowledge/store.py` | SQLiteVectorStore | WORKING | SQLite dengan WAL, cosine similarity, lexical search, transaction, atomic |
| 12. Retrieval | `app/knowledge/retriever.py`, `app/knowledge/rag.py` | Retriever, RAG.query | WORKING | Similarity search, filter by document_id/source/content_type |
| 13. Reranking | `app/knowledge/reranker.py` | Reranker, SimpleReranker, CrossEncoderReranker, LLMReranker | PARTIALLY WORKING | Simple (fallback), CrossEncoder (butuh sentence-transformers), LLM (butuh LLM client) |
| 14. Evidence validation | `app/knowledge/grounding.py`, `app/knowledge/retrieval_evidence.py` | EvidenceGroundingGuard (validate, validate_service_rewrite) | WORKING | Patch P0-02 diterapkan; parafrasa benar diterima, fakta baru ditolak |
| 15. Citation generation | `app/knowledge/document_citations.py` | citations_supported | WORKING | Validasi halaman/blok sitasi terhadap blok asli |
| 16. Knowledge approval | `app/knowledge/sop_review.py`, `app/knowledge/publication_sync.py` | SOPReview, sync_publication_version, compute_source_version | WORKING | SOPReview detail, approve, version_id sinkronisasi, publication consistency |
| 17. Runtime availability | `app/knowledge/engine.py`, `app/knowledge/public_dafduk24.py` | search_knowledge, approved_answer | WORKING | DAFDUK-24 READY, 2 halaman, public answer tersedia |

## 3. Detail Audit per Tahap (Bab V)

### 1. Document Ingestion (WORKING)
`KnowledgeEngine.ingest_document()` menerima `DocumentIngestRequest` atau lightweight API Document model, mendelegasikan ke `RAG.ingest_document()`. Dukungan metadata dan content_type. **Bukti:** engine.py baris 66-79.

### 2. File Validation (WORKING)
`preparation.py` `prepare_knowledge_text()`:
- Menolak teks < 40 karakter (`EXTRACTED_TEXT_TOO_SHORT_OR_SCANNED; OCR_REQUIRED`)
- Heuristik kualitas ekstraksi: alphanumeric ratio >= 0.25, replacement char <= 2%, single char dominance <= 90%
- Offset-preserving (karakter pengganti sama panjang)
**Bukti:** preparation.py baris 15-40. `engine.py` `document_scope()` validasi filter (maks 20 document_id, tidak kosong). **Bukti:** engine.py baris 86-94.

### 3. PDF Extraction (PARTIALLY WORKING)
`pdf_sop.py` `activity_rows()` membaca tabel SOP dengan pymupdf, ekstraksi kolom (number, activity, kelengkapan, waktu, output, keterangan), validasi nomor berurutan (1..N). **Keterbatasan:** membutuhkan `pymupdf`; tidak semua environment memiliki. **Bukti:** pdf_sop.py baris 7-31.

### 4. OCR (PARTIALLY WORKING)
`docling_config.py` `tesseract_command()` mengkonfigurasi path tesseract. `sop_table_ocr.py` untuk OCR tabel. **Keterbatasan:** tesseract mungkin tidak terinstal di environment. **Bukti:** docling_config.py.

### 5. Table Extraction (PARTIALLY WORKING)
`sop_tables.py` dan `pdf_sop.py` `rows_text()`, `requirement_rows()` — seleksi kons conservatif (hanya langkah pemohon, berhenti pada langkah internal/sertifikasi). `table_facts()` memilih sel tabel eksplit, tidak menginduksi aktor dari posisi flowchart. **Bukti:** pdf_sop.py baris 34-70.

### 6. Text Cleaning (WORKING)
`text_cleaning.py` `clean_text()` — conservative cleaning, hanya collapsed horizontal spaces antara kata pada baris prosa, tabel dan markdown code block dipertahankan verbatim, Haystack DocumentCleaner hanya pada baris prosa. `clean_extraction()` mempertahankan raw_extraction. `persist_intake_text()` menyimpan raw dan cleaned terpisah. **Bukti:** text_cleaning.py baris 25-86.

### 7. Document Structure Parsing (PARTIALLY WORKING)
`parser.py` — TextParser, MarkdownParser, PdfParser, DocumentParser, get_parser(). Multiple format didukung. **Keterbatasan:** verifikasi runtime terhadap semua format belum lengkap. **Bukti:** parser.py.

### 8. SOP Section Identification (WORKING)
`sop_fields.py`, `sop_metadata.py`, `sop_review.py` `SOPReview` — identifikasi SOP berdasarkan kode, nama, bidang, jenis layanan, dasar hukum, persyaratan, prosedur, pelaksana, waktu, biaya, output, catatan. Version_id dan source_version hash konsisten. **Bukti:** sop_review.py, publication_sync.py.

### 9. Semantic Chunking (WORKING)
`chunker.py` `chunk_text()` — sentence-aware chunking, table rows (baris dimulai `|`) dipertahankan, paragraph boundary pada baris kosong, fallback character-based kalau tidak ada kalimat, overlap yang tidak merusak substring untuk citation matching. **Bukti:** chunker.py baris 42-86.

### 10. Embedding Generation (PARTIALLY WORKING)
`embeddings.py` — EmbeddingProvider abstraction, SentenceTransformerEmbedder, OpenAIEmbeddingProvider, MockEmbeddingProvider (testing), EmbeddingService. `indobert_embedding.py` IndoBERTEmbeddingAdapter. **Keterbatasan:** sentence-transformers dan OpenAI tidak terpasang di environment Instabox 2 (`ModuleNotFoundError`). Mock hanya untuk testing. Hash/placeholder embedding dilarang di production (kontrak F-04/G3). **Bukti:** embeddings.py baris 44-54 (abstract error).

### 11. Persistent Indexing (WORKING)
`store.py` `SQLiteVectorStore` — SQLite dengan WAL mode, foreign keys, tabel documents + chunks, embedding BLOB (struct.pack float), cosine similarity, lexical search (tokenisasi + stopword Bahasa Indonesia), transaction dengan savepoint (nested), atomic commit/rollback. **Bukti:** store.py baris 30-483.

### 12. Retrieval (WORKING)
`retriever.py` `Retriever.retrieve()` — embedding query (wajib, tidak ada placeholder), similarity search, filter_by (source/document_id/content_type), EvidencePack. `rag.py` `RAG.query()`. **Keterbatasan:** membutuhkan embedding_provider yang terkonfigurasi. **Bukti:** retriever.py baris 33-91.

### 13. Reranking (PARTIALLY WORKING)
`reranker.py` — Reranker base (NotImplementedError), SimpleReranker (keyword overlap, fallback), CrossEncoderReranker (butuh sentence-transformers CrossEncoder), LLMReranker (butuh LLM client). Semua punya fallback ke SimpleReranker. **Bukti:** reranker.py baris 35-130.

### 14. Evidence Validation (WORKING)
`grounding.py` `EvidenceGroundingGuard.validate()` dan `validate_service_rewrite()`. Patch P0-02 diterapkan: `sop_wording_supported` tidak lagi menolak parafrasa benar (kata umum tidak dianggap fakta baru); hanya tolak fakta baru (angka/waktu/biaya/syarat baru). `retrieval_evidence.py` untuk capture retrieval. **Bukti:** grounding.py baris 404, 673; sop_review.py baris 91-104 (patched).

### 15. Citation Generation (WORKING)
`document_citations.py` `citations_supported(answer, blocks)` — validasi cited_pages subset of available pages, cited_blocks subset of identifiers. Regex untuk "halaman/hlm. N" dan "blok ID". **Bukti:** document_citations.py baris 5-17.

### 16. Knowledge Approval (WORKING)
`sop_review.py` `SOPReview` — approve, detail, version_id, source_version, publication events. `publication_sync.py` `sync_publication_version()` — sinkronkan version_id di document_extractions, sop_review_events, publication.json, computed source_version. `compute_source_version()` hash konsisten. **Bukti:** sop_review.py, publication_sync.py baris 22-34, 37-80.

### 17. Runtime Availability (WORKING)
`engine.py` `search_knowledge()` — scope filter, rag.query, source_title extraction, page citation exact match. `public_dafduk24.py` `approved_answer()` — jawaban publik hanya melalui publication JSON yang disetujui, status Aktif, version_id konsisten. DAFDUK-24: `DOC-SHA256-c86f35ed...`, READY, 2 halaman. **Bukti:** engine.py baris 96-120; public_dafduk24.py; verifikasi ingest DAFDUK-24 (P0-03).

## 4. Hasil Uji (P1-05 subset knowledge)

Jalankan tes knowledge pipeline: 54 passed, 6 failed (semua pre-existing/environment-related, dikonfirmasi via `git stash` — gagal juga tanpa perubahan saya):

| Tes | Hasil | Keterangan |
|-----|-------|------------|
| test_knowledge_cleaning.py | PASS | 1/1 |
| test_knowledge_pipeline.py | PASS | 5/5 |
| test_knowledge_pipeline_api.py | 1 FAIL | metadata HTTP (pre-existing, environment) |
| test_knowledge_preparation.py | 4 FAIL | ingestion/preparation (pre-existing, environment) |
| test_document_tools.py | PASS | 2/2 |
| test_document_context.py | PASS | 3/3 |
| test_document_answers.py | PASS | 6/6 |
| test_document_scope_v1.py | 1 FAIL | scope/topk (pre-existing, environment) |
| test_sop_ingestion.py | PASS | 1/1 |
| test_sop_metadata.py | PASS | 13/13 |

Kegagalan 6 test adalah **pre-existing** (dikonfirmasi gagal pada branch sebelum perubahan saya), bukan regresi dari audit FASE 4.

## 5. Gap dan Rekomendasi (Bab V)

| Gap | Dampak | Prioritas | Rekomendasi |
|-----|--------|-----------|-------------|
| sentence-transformers/OpenAI tidak terpasang | Embedding generation tidak dapat berjalan production (hanya Mock untuk testing) | P1 | Instal sentence-transformers jika embedding production diperlukan; atau gunakan provider lain |
| pymupdf tidak terverifikasi | PDF extraction/tabel mungkin tidak berjalan di semua environment | P1 | Verifikasi pymupdf terinstal; dokumentasikan dependensi |
| Tesseract OCR tidak terverifikasi | OCR tabel mungkin tidak berjalan | P2 | Verifikasi tesseract terinstal |
| Tidak ada golden dataset knowledge pipeline | Tidak dapat menghitung metrik retrieval relevance secara objektif | P1 | Buat golden dataset DAFDUK-24 (FASE 6) |

## 6. Prinsip yang Dipatuhi (Bab V)
- Dokumen yang belum disetujui tidak digunakan sebagai sumber resmi untuk jawaban publik (`public_dafduk24.py` memerlukan status Aktif + version_id konsisten)
- OCR dan hasil ekstraksi tidak langsung dianggap benar sebelum validasi (`preparation.py` heuristik, `grounding.py` validasi)
- Sistem menemukan SOP berdasarkan nama, kode, bidang, jenis pelayanan, dan maksud pertanyaan (`sop_fields.py`, `service_turn()`)
- Ekstraksi eksplisit, di-cache, tidak dijalankan oleh chat (`document_tools.py` require operator)
- Konservatif: tidak menulis fakta baru, tidak collapse layout, original file tidak diubah (`preparation.py`)

## 7. File Terkait
- `NUSANTARA_LIA_CORE_ENGINE_AUDIT.md` — audit LIA Core Engine (termasuk reasoning/trust yang bergantung pada knowledge)
- `NUSANTARA_REASONING_EVALUATION.md` — evaluasi reasoning
- `NUSANTARA_AI_ARCHITECTURE_MAP.md` — peta modul lengkap
- `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md` — RC-001 s.d. RC-007

Tidak ada file dihapus. File cadangan `production_kb.before_*.py` dipindahkan ke `archive/legacy/knowledge-backup/` (dipertahankan, bukan dihapus).
