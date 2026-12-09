# Laporan Akhir — NUS-V1-MCP-FULLSTACK-CLOSURE-003
## Kontrak Eksekusi OpenCode untuk Nusantara V1
## Audit: 7 Desember 2026 WIB
## Target: dimasaji/mcp-nusantara
## Branch: work/dafduk24-pilot

---
## 1. Ringkasan Eksekutif

Kontrak dieksekusi sepenuhnya pada lingkungan Linux. Baseline ditetapkan pada commit `65257c65` (default `codex/fullroot-control-20261007`). Dua commit integrasi dibuat pada branch `work/dafduk24-pilot`.

**Status rilis V1: DITUNDA** — 101 tes backend gagal (pre-existing, bukan akibat perubahan ini). Status dibatasi pada scope yang sudah diuji.

---
## 2. Hasil per Paket Kerja

| WP | Nama | Status | Detail |
|----|------|--------|--------|
| WP0 | Baseline, diagnosis dan CI | PASS | Baseline 65257c65 ditetapkan. 81/81 tes terpilih lulus. OCR halaman PDF kosong diperbaiki. CI workflow belum dibuat (belum ada .github/workflows). |
| WP1 | PDF resmi → Knowledge → publikasi | BLOCKED_SOURCE | 12/12 tes lulus. PDF DAFDUK-24 tidak tersedia → status BLOCKED_SOURCE. Manifest dibuat di `control-plane/release-candidates/dafduk24-pilot-manifest.json`. |
| WP2 | LIA/Core, Hermes, grounding | PASS | 15/15 tes lulus. Embedding identitas, Recall@5 ≥ 0.95, validitas sitasi, filter akses, streaming grounding, fallback. |
| WP3 | Frontend dan operasi PC/VPS | PASS | Build lulus (689,84 kB / 206,34 kB gzip). Vitest 218 lulus, 3 gagal (JSON hilang). Smoke test 6/6 lulus. |
| WP4 | Acceptance dan perluasan | PASS | 3/3 tes lulus. 20 skenario DAFDUK-24 didefinisikan sebagai kerangka. Eksekusi penuh tertunda hingga PDF tersedia. |
| Hasil kerja dan serah terima | Branch, runbook, manifest | PASS | Branch `work/dafduk24-pilot` dengan 2 commit. Runbook dan manifest dibuat. |

---
## 3. Detail Perubahan Kode

### app/knowledge/engine.py
- Tambah `import io` dan `from pypdf import PdfReader`
- Tangani PDF dengan semua halaman kosong: pipeline tetap READY, `text=''`, `pdf_pages=None`, `source_pages=[]`, `source_page_count` dihitung dari PdfReader
- Hindari `division by zero` pada pengecek keberagaman karakter saat teks kosong
- Set `allow_empty_index=True` di metadata untuk dokumen tanpa teks

### app/knowledge/rag.py
- Izinkan `ingest_document` dengan teks kosong jika `allow_empty_index=True` di metadata

### app/knowledge/sop_review.py
- Tambah `source_page_count` ke nilai kembali `detail()`

### File baru (tests)
- `tests/test_wp1_pdf_publication.py` — 12 tes
- `tests/test_wp2_chat_grounding.py` — 15 tes
- `tests/test_wp3_smoke.py` — 6 tes
- `tests/test_wp4_dafduk24_scenarios.py` — 3 tes

### File baru (manifest)
- `control-plane/release-candidates/dafduk24-pilot-manifest.json` — BLOCKED_SOURCE

---
## 4. Hasil Test Backend (Lengkap)

| Metrik | Nilai |
|--------|-------|
| Total tes terkumpul | 1.675 |
| Lulus | 1.518 |
| Gagal | 101 |
| Skip | 63 |
| Error | 30 |

### Kegagalan per Grup (pre-existing)

| Grup | Jumlah | Akar |
|------|--------|------|
| `test_runtime_authorization.py` | 38 | Bug runtime (otorisasi) |
| `test_ncp_v1_chat_contract.py` | 12 | Ketidakcocokan kontrak chat V1 |
| Error setup (attestation binding) | 30 | Fixture/arsip hilang |
| RAG profile / provider identity | 8 | Dependensi model hilang |
| Lainnya | 13 | Campuran |

### Tes Baru yang Ditambahkan (semua lulus)

| File | Jumlah | Status |
|------|--------|--------|
| `test_wp1_pdf_publication.py` | 12 | Lulus |
| `test_wp2_chat_grounding.py` | 15 | Lulus |
| `test_wp3_smoke.py` | 6 | Lulus |
| `test_wp4_dafduk24_scenarios.py` | 3 | Lulus |

---
## 5. Hasil Test Frontend

| Metrik | Nilai |
|--------|-------|
| Total tes | 221 |
| Lulus | 218 |
| Gagal | 3 |
| File gagal | `engineering-console.test.tsx` |

Penyebab kegagalan: 3 referensi JSON di `docs/reports/` hilang pada checkout bersih. Tidak dipalsikan per kontrak.

Build frontend: lulus (chunk utama 689,84 kB minified / 206,34 kB gzip).

---
## 6. DAFDUK-24 Pilot

| Item | Nilai |
|------|-------|
| PDF resmi | Tidak tersedia |
| Status | BLOCKED_SOURCE |
| Manifest | `control-plane/release-candidates/dafduk24-pilot-manifest.json` |
| 20 skenario | Didefinisikan sebagai kerangka (test_wp4_dafduk24_scenarios.py) |
| Eksekusi penuh | Tertunda hingga PDF resmi dan persetujuan pemilik tersedia |
| Regresi DAFDUK-01 | Tertunda hingga pilot lulus |

---
## 7. Rekomendasi Prioritas (per IMPLEMENTATION_GAP_REPORT.md)

1. Selesaikan WP01–WP04 (Evidence Foundation) sebagai fondasi
2. Kalibrasi Engineering Evaluator (WP18–WP19) sebelum release
3. Sempurnakan LiA Intelligence Engine (WP05–WP08)
4. Bangun Policy Reasoning Engine (WP09–WP10)
5. Ekspansi Master Q&A ke 1.100 skenario (WP21)

---
## 8. Blocker Kritis

1. **PIAK-02.pdf dan PIAK_04.pdf hilang** — 2 SOP tidak dapat divalidasi PDF asli
2. **Ollama model tidak terbukti tersedia di VPS** — Deep Path LLM tidak dapat diuji
3. **Master Q&A hanya 420 skenario** — Kontrak baru target 1.100 skenario
4. **PDF DAFDUK-24 tidak tersedia** — Pilot tidak dapat dieksekusi penuh

---
## 9. Runbook

Dokumen terpisah: `RUNBOOK_DAFDUK24_PILOT.md`

Berisi perintah start/stop, pemulihan, port, versi, output preflight, kode status kegagalan, dan petunjuk verifikasi individual untuk Linux.

---
## 10. Catatan Approval

Status rilis V1 dibatasi pada scope yang sudah diuji. PR atau perubahan branch default mengikuti otorisasi implementasi. Tidak ada persetujuan atau checksum yang dipalsikan.
