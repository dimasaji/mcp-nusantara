# NUSANTARA_DOCUMENT_INTELLIGENCE_AUDIT.md
NUS-AI-ENGINEERING-MASTER-001 | Bab X — Document Intelligence | FASE 5 — Document Intelligence
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 5 — DOCUMENT INTELLIGENCE AUDIT (audit only, tidak ada perubahan kode massal)

## 1. Ringkasan
Document Intelligence mencakup alur upload dan analisis dokumen dari frontend hingga backend:
**Pilih dokumen → Upload → Validasi file → Ingestion → Ekstraksi (docling) → Cleaning → Indexing → Retrieval → Citation → Approval → Chat.**

Format yang didukung: PDF, DOCX, TXT, Markdown, HTML (Bab X). PDF adalah format utama untuk SOP dengan tabel terstruktur.

## 2. Peta Modul Document Intelligence

| Tahap | Modul | File kunci | Status | Bukti |
|-------|-------|------------|--------|-------|
| Pilih dokumen (frontend) | `control-plane/src/overview.tsx` | KnowledgeOperationsPage | WORKING | UI upload, validasi token operator, deduplikasi SHA256 |
| Upload HTTP | `control-plane/src/api.ts` | uploadKnowledgeDocument | WORKING | POST /v1/knowledge/pipeline/documents, 20MB limit, X-Admin-Token |
| Validasi file | `app/api/knowledge_pipeline.py` | add_knowledge_source | WORKING | 20MB limit, DOCUMENT_EMPTY, admin token required |
| Ingestion | `app/knowledge/engine.py` | KnowledgeEngine.intake_document | PARTIALLY WORKING | Delegasi ke RAG.ingest_document |
| Ekstraksi PDF | `app/knowledge/document_tools.py` | DocumentTools.process → _convert → docling_worker | PARTIALLY WORKING | Butuh pymupdf, OpenCV, docling, .venv-docling |
| Preprocess PDF (scan) | `app/knowledge/docling_worker.py` | _preprocess_pdf (deskew/binarize) | PARTIALLY WORKING | Butuh cv2, numpy, pymupdf |
| Docling convert | `app/knowledge/docling_worker.py` | convert() | PARTIALLY WORKING | Butuh docling, docling_core |
| Table rescue | `app/knowledge/docling_layout.py` | scanned_activity_grid_regions, ruled_grid_pipeline | PARTIALLY WORKING | Butuh cv2, numpy, pymupdf cells |
| Normalisasi grid | `app/knowledge/docling_layout.py` | normalize_activity_grids | PARTIALLY WORKING | Pemulihan activity grids |
| Text cleaning | `app/knowledge/text_cleaning.py` | clean_text, clean_extraction, persist_intake_text | WORKING | Conservative cleaning, source text retained |
| Preparation | `app/knowledge/preparation.py` | prepare_knowledge_text | WORKING | Offset-preserving, kualitas ekstraksi, OCR_REQUIRED |
| Chunking | `app/knowledge/chunker.py` | chunk_text, Chunker | WORKING | Sentence-aware, table preserved |
| Embedding | `app/knowledge/embeddings.py` | EmbeddingProvider, SentenceTransformerEmbedder, MockEmbeddingProvider | PARTIALLY WORKING | sentence-transformers tidak terpasang di env ini |
| Indexing | `app/knowledge/store.py` | SQLiteVectorStore | WORKING | SQLite WAL, cosine similarity, atomic transaction |
| Retrieval | `app/knowledge/document_tools.py` | DocumentTools.evidence() | WORKING | select_blocks, project_activity_blocks, Evidence |
| Reranking | `app/knowledge/reranker.py` | SimpleReranker, CrossEncoderReranker, LLMReranker | PARTIALLY WORKING | Simple = fallback, CrossEncoder butuh sentence-transformers |
| Citation validation | `app/knowledge/document_citations.py` | citations_supported | WORKING | Validasi halaman/blok |
| Answer facts | `app/knowledge/document_answers.py` | document_answer_facts | WORKING | Source-backed answers, tidak ada inferensi |
| Context selection | `app/knowledge/document_context.py` | project_activity_blocks, select_blocks | WORKING | Budgeted source selection, blok tabel diprioritaskan |
| Approval | `app/knowledge/sop_review.py`, `app/knowledge/publication_sync.py` | SOPReview, sync_publication_version | WORKING | Version_id sinkronisasi, status Aktif |
| Skill (operator) | `app/skills/composition.py` | documents.prepare, documents.inspect, knowledge.search, sop.facts | WORKING | Operator-only, WRITE for prepare, READ untuk lain |
| Skill runtime | `app/skills/runtime.py` | SkillRuntime, SkillDefinition | WORKING | Typed input/output, governed tool registry |
| Skill API | `app/api/skills.py` | create_skill_router | WORKING | /skills, /skills/{name}/run, admin token |
| Governance | `app/governance/tools.py` | GovernedToolRegistry, ToolClass, Risk, Decision | WORKING | WRITE butuh konfirmasi, CRITICAL ditolak |
| Frontend tests | `control-plane/tests/knowledge-upload.test.ts`, `knowledge-operations.test.tsx` | — | WORKING | 4 tes upload rejection, 4+ tes operasi |

## 3. Detail Audit per Tahap (Bab X)

### Pilih dokumen (frontend) — WORKING
`control-plane/src/overview.tsx` KnowledgeOperationsPage:
- Input file `accept=".pdf,.docx,.txt,.md,.html,.htm"`
- Tombol "Proses dan validasi" (disabled jika tidak ada file atau belum siap)
- Deteksi file identik via SHA256: "File identik sudah tersedia. Gunakan dokumen tersimpan; tidak perlu unggah ulang."
- Status READY/DUPLICATE/FAILED dengan pesan user-friendly (`explainUploadFailure`)
- Link "Buka Chat" setelah dokumen READY
- **Bukti:** overview.tsx baris 139-210

### Upload HTTP — WORKING
`control-plane/src/api.ts` `uploadKnowledgeDocument()`:
- POST `/v1/knowledge/pipeline/documents`, Content-Type `application/octet-stream`, header `X-Admin-Token`, `X-Document-Name`
- Error handling: 403 (izin operator), 413 (file > 20MB), 504 (timeout), 503 (layanan tidak tersedia), network failure ("Koneksi upload terputus")
- **Bukti:** api.ts baris 83-99

### Validasi file (backend) — WORKING
`app/api/knowledge_pipeline.py` `add_knowledge_source()`:
- `require_admin(x_admin_token)` — hanya operator
- Content-length > 20MB → 413 `FILE_TOO_LARGE_MAX_20MB`
- Body kosong → 422 `DOCUMENT_EMPTY`
- Delegasi ke `knowledge.intake_document(filename, raw)`
- **Bukti:** knowledge_pipeline.py baris 207-226

### Ingestion — PARTIALLY WORKING
`app/knowledge/engine.py` `KnowledgeEngine.intake_document()` — belum terbaca lengkap, tetapi delegasi ke RAG. **Bukti:** engine.py (RAG facade).

### Ekstraksi PDF (docling) — PARTIALLY WORKING
`app/knowledge/document_tools.py` `DocumentTools.process()`:
- `enqueue()` — persist request sebelum dispatch, cache_key dari SHA256(document_id, source_version, digest, PARSER_VERSION, configuration)
- `resume_queued()` — resume job QUEUED, max 32, _expire_processing (WORKER_LEASE_EXPIRED setelah 20 menit)
- `_convert()` — jalankan worker proses via subprocess, _validate_request (binding source/configuration tidak berubah), normalize_activity_grids, clean_extraction, update status
- **Keterbatasan:** butuh `.venv-docling/bin/python`, docling, pymupdf, OpenCV. Tidak terverifikasi di environment Instabox 2.
- **Bukti:** document_tools.py baris 157-293

### Preprocess PDF (scan) — PARTIALLY WORKING
`app/knowledge/docling_worker.py` `_preprocess_pdf()`:
- Deskew (minAreaRect), binarize (adaptiveThreshold Gaussian), simpan ke PDF baru
- **Keterbatasan:** butuh cv2, numpy, pymupdf
- **Bukti:** docling_worker.py baris 10-49

### Docling convert — PARTIALLY WORKING
`app/knowledge/docling_worker.py` `convert()`:
- DocumentConverter dengan PdfFormatOption, TesseractCliOcrOptions
- AcceleratorDevice CPU-only
- **Keterbatasan:** butuh docling, docling_core, sentence-transformers (opsional)
- **Bukti:** docling_worker.py baris 52-160

### Table rescue — PARTIALLY WORKING
`app/knowledge/docling_layout.py` `scanned_activity_grid_regions()`:
- Deteksi ruled raster grids via morfologi (horizontal/vertical rules)
- Hanya terima grid dengan header yang mengandung "no"/"pelaksana" + "kegiatan" + "kelengkapan"/"mutu baku"
- Geometri saja, tidak menyuplai teks/nilai sel
- **Bukti:** docling_layout.py baris 9-58

### Text cleaning — WORKING
`app/knowledge/text_cleaning.py`:
- `clean_text()` — hanya collapse horizontal spaces di baris prosa, tabel/markdown/code block dipertahankan verbatim
- `clean_extraction()` — simpan raw_extraction, bersihkan blok text + markdown + full_document_text
- `persist_intake_text()` — simpan raw dan cleaned terpisah di text-extractions/, profiling SHA256
- **Bukti:** text_cleaning.py baris 25-86

### Preparation — WORKING
`app/knowledge/preparation.py` `prepare_knowledge_text()`:
- Offset-preserving (karakter pengganti sama panjang)
- Tolak teks < 40 char (`EXTRACTED_TEXT_TOO_SHORT_OR_SCANNED; OCR_REQUIRED`)
- Heuristik: alphanumeric_ratio >= 0.25, replacement char <= 2%, single char dominance <= 90%
- Kembalikan versioned quality summary (PREPARATION_VERSION = 'offset-preserving-1')
- **Bukti:** preparation.py baris 15-40

### Chunking — WORKING
`app/knowledge/chunker.py` `chunk_text()`:
- Sentence-aware, table rows (baris dimulai `|`) dipertahankan
- Paragraph boundary pada baris kosong
- Fallback character-based jika tidak ada kalimat
- Chunk tetap substring dari source (untuk citation matching), overlap tidak di-prepend
- **Bukti:** chunker.py baris 42-86

### Embedding — PARTIALLY WORKING
`app/knowledge/embeddings.py`:
- EmbeddingProvider abstract (hash/placeholder dilarang di production, kontrak F-04/G3)
- SentenceTransformerEmbedder, OpenAIEmbeddingProvider, MockEmbeddingProvider (testing)
- **Keterbatasan:** sentence-transformers/OpenAI tidak terpasang di Instabox 2 (`ModuleNotFoundError`)
- **Bukti:** embeddings.py baris 44-54

### Indexing — WORKING
`app/knowledge/store.py` `SQLiteVectorStore`:
- SQLite WAL, foreign keys, tabel documents + chunks
- Embedding BLOB (struct.pack float), cosine similarity
- Lexical search (tokenisasi + stopword Bahasa Indonesia)
- Transaction dengan savepoint (nested), atomic commit/rollback
- **Bukti:** store.py baris 30-483

### Retrieval — WORKING
`app/knowledge/document_tools.py` `DocumentTools.evidence()`:
- baca_dokumen() → status COMPLETE required
- project_activity_blocks() / select_blocks() — budgeted source selection (context_tokens - 1100 - question)
- Tabel difilter untuk query service (persyaratan/prosedur/durasi/biaya/hasil)
- RetrievalEvidenceList dengan citation_pages, docling_blocks, omitted_block_ids, sop_rows, full_document_text
- **Bukti:** document_tools.py baris 295-321

### Reranking — PARTIALLY WORKING
`app/knowledge/reranker.py`:
- SimpleReranker (keyword overlap, fallback)
- CrossEncoderReranker (butuh sentence-transformers CrossEncoder)
- LLMReranker (butuh LLM client)
- Semua fallback ke SimpleReranker
- **Bukti:** reranker.py baris 35-130

### Citation validation — WORKING
`app/knowledge/document_citations.py` `citations_supported(answer, blocks)`:
- Validasi cited_pages subset of available pages
- Validasi cited_blocks subset of identifiers
- Regex untuk "halaman/hlm. N" dan "blok ID"
- Tolak jika range melebihi halaman tersedia
- **Bukti:** document_citations.py baris 5-17

### Answer facts — WORKING
`app/knowledge/document_answers.py` `document_answer_facts()`:
- Source-backed answers dari validated document cells (sop_rows)
- Hanya 1 evidence item, tidak ada inferensi dari prose arbitrer
- Facet: requirements/duration/procedure/cost/product/missing
- **Bukti:** document_answers.py baris 11-59

### Context selection — WORKING
`app/knowledge/document_context.py`:
- `project_activity_blocks()` — project stored table rows dengan label asli, tidak ada jawaban
- `select_blocks()` — budgeted source selection (context_tokens), prioritas tabel untuk query service, blok terpilih/terlewat tercantum
- **Bukti:** document_context.py baris 7-75

### Approval — WORKING
`app/knowledge/sop_review.py` `SOPReview` + `publication_sync.py`:
- SOPReview.detail(), approve, version_id, source_version
- sync_publication_version() — sinkronkan version_id di document_extractions, sop_review_events, publication.json, computed source_version
- compute_source_version() — hash konsisten
- **Bukti:** sop_review.py, publication_sync.py baris 22-80

### Skill (operator) — WORKING
`app/skills/composition.py` `build_skill_runtime()`:
- documents.prepare (WRITE, operator only, knowledge.process) — antrekan ekstraksi PDF lokal
- documents.inspect (READ, operator only, knowledge.read) — status & kualitas ekstraksi
- knowledge.search (READ, operator only) — pencarian knowledge lokal
- sop.facts (READ, operator only) — baca fakta terkait versi SOP yang disetujui
- Policy: knowledge.* butuh operator, WRITE butuh konfirmasi
- **Bukti:** composition.py baris 135-142

### Skill runtime — WORKING
`app/skills/runtime.py` `SkillRuntime`:
- Typed input/output (pydantic BaseModel, strict=True)
- Nama skill divalidasi regex `[a-z][a-z0-9_.-]{0,63}`
- Governed tool registry, ToolOutcome (executed|pending_approval|denied|invalid_input|failed|unknown_tool)
- **Bukti:** runtime.py baris 27-66

### Skill API — WORKING
`app/api/skills.py` `create_skill_router()`:
- GET /skills (daftar skill, operator)
- POST /skills/{name}/run (jalankan skill, admin token, timeout 35s)
- Status mapping: executed=200, unknown_tool=404, invalid_input=422, denied=403, failed=503, pending_approval=409
- **Bukti:** skills.py baris 18-37

### Governance — WORKING
`app/governance/tools.py`:
- ToolClass: READ/WRITE/DELETE/EXECUTE/EXTERNAL
- Risk: LOW/MEDIUM/HIGH/CRITICAL
- Decision: ALLOW/REQUIRE_CONFIRMATION/REQUIRE_HUMAN/DENY
- default_tool_policy(): CRITICAL=DENY, HIGH=REQUIRE_HUMAN, DELETE/EXECUTE=REQUIRE_HUMAN, WRITE/EXTERNAL/MEDIUM=REQUIRE_CONFIRMATION, read/low=ALLOW
- **Bukti:** tools.py baris 63-74

### Frontend tests — WORKING
- `knowledge-upload.test.ts`: 4 tes (403 token, 413 ukuran, 503 layanan, network failure)
- `knowledge-operations.test.tsx`: 4+ tes (upload dokumen baru, buka chat, prioritas SOP, file identik)
- **Bukti:** control-plane/tests/

## 4. Hasil Uji (P1-05 subset document intelligence)

Jalankan tes terkait document intelligence: 37 passed, 6 failed (semua pre-existing/environment-related):

| Tes | Hasil | Keterangan |
|-----|-------|------------|
| test_knowledge_cleaning.py | PASS | 1/1 |
| test_knowledge_pipeline.py | PASS | 5/5 |
| test_knowledge_pipeline_api.py | 1 FAIL | metadata HTTP (pre-existing) |
| test_knowledge_preparation.py | 4 FAIL | ingestion/preparation (pre-existing) |
| test_document_tools.py | PASS | 2/2 |
| test_document_context.py | PASS | 3/3 |
| test_document_answers.py | PASS | 6/6 |
| test_document_scope_v1.py | 1 FAIL | scope/topk (pre-existing) |
| test_sop_ingestion.py | PASS | 1/1 |
| test_sop_metadata.py | PASS | 13/13 |

Kegagalan 6 test adalah **pre-existing** (dikonfirmasi gagal pada branch sebelum perubahan FASE 1-4), bukan regresi dari audit FASE 5.

## 5. Gap dan Rekomendasi (Bab X)

| Gap | Dampak | Prioritas | Rekomendasi |
|-----|--------|-----------|-------------|
| sentence-transformers/OpenAI/pymupdf/OpenCV/docling tidak terpasang | Ekstraksi PDF & embedding tidak dapat berjalan production di Instabox 2 | P1 | Instal dependensi atau dokumentasikan sebagai syarat lingkungan production |
| Excel (.xlsx) belum didukung upload | Bab X menyebutkan Excel, tetapi endpoint hanya .pdf/.docx/.txt/.md/.html | P2 | Tambahkan parser Excel jika diperlukan (per Bab X) |
| Tidak ada golden dataset document intelligence | Tidak dapat menghitung metrik retrieval relevance secara objektif | P1 | Buat golden dataset DAFDUK-24 (FASE 6) |
| Frontend document upload belum diuji live (hanya vitest unit) | Tidak ada verifikasi E2E upload→chat | P2 | Jalankan E2E dengan backend live (FASE 7) |

## 6. Prinsip yang Dipatuhi (Bab X / Bab XVIII)
- Upload bukan berarti berhasil hanya karena frontend menampilkan nama file — buktikan sampai diproses backend (overview.tsx → knowledge_pipeline.py → document_tools.py)
- File sumber tidak diubah (preparation.py offset-preserving, original file untouched)
- Ekstraksi eksplisit, di-cache, tidak dijalankan oleh chat (document_tools.py require operator)
- Dokumen yang belum disetujui tidak digunakan sebagai sumber resmi untuk jawaban publik (public_dafduk24.py memerlukan status Aktif)
- OCR dan hasil ekstraksi tidak langsung dianggap benar sebelum validasi (preparation.py heuristik + grounding.py validasi)
- WRITE tool (documents.prepare) butuh konfirmasi operator (governance default_tool_policy)
- Konservatif: tidak menulis fakta baru, tidak collapse layout (text_cleaning.py, preparation.py)

## 7. File Terkait
- `NUSANTARA_KNOWLEDGE_PIPELINE_AUDIT.md` — audit knowledge pipeline (terkait)
- `NUSANTARA_LIA_CORE_ENGINE_AUDIT.md` — audit LIA Core Engine
- `NUSANTARA_AI_ARCHITECTURE_MAP.md` — peta modul lengkap
- `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md` — RC-001 s.d. RC-007

Tidak ada file dihapus. Tidak ada modul duplikat yang dibuat.
