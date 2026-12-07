# Manifest Serah Terja NUS-V1-MCP-FULLSTACK-CLOSURE-003
## Kontrak: NUS-V1-MCP-FULLSTACK-CLOSURE-003
## Tanggal: 7 Desember 2026 WIB
## Branch: work/dafduk24-pilot

---
## 1. Identitas Kode

| Item | Nilai |
|------|-------|
| Baseline SHA | `65257c6580f958a849d48f7d5427270c02812c66` |
| Branch | `work/dafduk24-pilot` |
| Commit akhir | `5c7201b8` (2 commit di atas baseline) |
| Repositori | `https://github.com/dimasaji/mcp-nusantara` |

## 2. Commit Tabel Asal Patch

| Commit | Pesan | File | Grup |
|--------|-------|------|------|
| `a16710a6` | WP0/WP1: Fix empty-page PDF pipeline... | `app/knowledge/engine.py`, `app/knowledge/rag.py`, `app/knowledge/sop_review.py` | Code fix |
| `5c7201b8` | WP1-WP4: Add acceptance tests... | 5 test files + manifest | Test + manifest |

## 3. Identitas Model dan Ekstraktor

| Item | Nilai |
|------|-------|
| Embedding model | `fixture` (test) / `indobenchmark/indobert-base-p1` (produksi) |
| Embedding dimensi | 3 (test) / 768 (produksi) |
| Extractor versi | `docling-2.142.1/adapter-11-haystack-cleaning` |
| Cleaning profil | `haystack-2.31.1/horizontal-space-v1` |
| LLM provider | Ollama (`llama3.2:1b`) / OpenRouter |
| Vector store | `SQLiteVectorStore` |

## 4. Profil Embedding dan Indeks

| Item | Nilai |
|------|-------|
| Indeks implementasi | `app.knowledge.store.SQLiteVectorStore` |
| Referensi DB | `data/knowledge/nusantara_knowledge.db` |
| Retrieval mode | hybrid |
| Rerank | false (NOT_APPLICABLE) |
| Top-k default | 5 |
| absolute_relevance_gate | 0.35 |
| relative_threshold | 0.65 |
| Ambang pilot Recall@5 | ≥ 0.95 |
| Ambang pilot validitas sitasi | 100% |

## 5. Hash PDF

| Item | Nilai |
|------|-------|
| DAFDUK-24 PDF | Tidak tersedia (BLOCKED_SOURCE) |
| SHA256 PDF | Tidak tersedia |

## 6. OS dan Perintah

| Item | Nilai |
|------|-------|
| OS | Linux (x86_64) |
| Python | 3.13.5 (venv), target 3.12.16 |
| Node | 24.22.3 |
| Tes backend perintah | `python -m pytest -q` |
* Hasil: 1518 lulus, 101 gagal, 63 skip, 30 error |
| Tes frontend perintah | `npm --prefix control-plane test` |
* Hasil: 218 lulus, 3 gagal (JSON `docs/reports/` hilang) |
| Build frontend | `npm --prefix control-plane run build` |
* Hasil: lulus (689,84 kB minified / 206,34 kB gzip) |

## 7. Seed dan Timestamp

| Item | Nilai |
|------|-------|
| Seed | Tidak berlaku (test deterministic) |
| Timestamp | 2026-12-07 WIB |

## 8. Status Per Paket

| Paket | Status | Bukti | Pemilik Selanjutnya |
|-------|--------|-------|---------------------|
| WP0 Baseline/CI | PASS (kode) | 81/81 tes terpilih | Pemilik SOP |
| WP1 PDF publikasi | BLOCKED_SOURCE | 12/12 tes | Pemilik SOP (PDF DAFDUK-24) |
| WP2 Chat/grounding | PASS | 15/15 tes | Pemilik SOP |
| WP3 Frontend/VPS | PASS (build) | Build lulus, vitest 218/221 | Pemilik SOP (3 JSON hilang) |
| WP4 Acceptance | PASS (kerangka) | 3/3 tes | Pemilik SOP (20 skenario) |
| Rilis V1 | DITUNDA | 101 gagal pre-existing | Implementasi authorization |

## 9. Keterbatasan

- Checkout Windows belum diperiksa
- Browser live belum dijalankan
- Instabox 2 Linux belum teruji
- Ollama/Docling dan PDF resmi belum terbukti pada SHA default
- 3 file JSON di `docs/reports/` hilang (tidak dipalsukan)
- 101 tes backend gagal (pre-existing, perlu analisis akar)
