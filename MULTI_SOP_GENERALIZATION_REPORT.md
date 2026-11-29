# MULTI_SOP_GENERALIZATION_REPORT.md

Nusantara V1 — Multi-SOP Generalization Report
Contract ID: NUS-V1-LIA-001 (WP-07)
Branch: engineering/lia-integration-v1
Commit SHA: <diisi setelah commit>
Environment: Instabox 2 (Linux VM, Debian 13)

## 1. Ringkasan
DAFDUK-01 digunakan sebagai baseline SOP tunggal. Dokumen SOP asli lain (PIAK-03,
CAPIL-01, DAFDUK-24) **tidak tersedia** di VPS ini. Oleh karena itu pengujian
multi-SOP (WP-07 / WP-11) tidak dapat dilaksanakan sepenuhnya dan ditandai
BLOCKED untuk dokumen yang hilang, sementara engineering inti tetap dilanjutkan.

## 2. SOP yang tersedia
| SOP | Status | Keterangan |
|---|---|---|
| DAFDUK-01 (Penerbitan KTP-el Baru) | TERSEDIA | PDF asli + ekstraksi Docling OCR + basis pengetahuan terverifikasi. |
| PIAK-03 | TIDAK TERSEDIA | PDF asli tidak ada di VPS. |
| CAPIL-01 | TIDAK TERSEDIA | PDF asli tidak ada di VPS. |
| DAFDUK-24 | TIDAK TERSEDIA | PDF asli tidak ada di VPS. |

## 3. Pengujian yang terlaksana (hanya DAFDUK-01)
- Automatic ingestion: tidak tersedia pipeline ingest dokumen baru di VPS;
  ekstraksi dilakukan dari `data/knowledge/sop/extracted/DAFDUK_01.md` +
  `production_knowledge.db` (chunks dengan page_no).
- Automatic SOP identification: teruji via `sop_extractor.py` — semua 14 field
  SOP DAFDUK-01 diekstraksi otomatis dari isi dokumen (provenance halaman).
- Structured extraction: 100% field ditemukan (confidence 1.0).
- Retrieval: teruji via golden dataset.
- Factual QA: 100% akurasi (35/35 skenario).
- Multi-turn conversation: teruji (konteks SOP aktif bertahan).
- Citation: 100% valid.
- Cross-SOP isolation: tidak dapat diuji (hanya satu SOP).
- Unknown question: teruji (kuliner Tangerang → abstensi).
- Ambiguous question: tidak dapat diuji (hanya satu SOP).

## 4. Pengujian yang BLOCKED (dokumen hilang)
- Automatic ingestion SOP lain (PIAK-03, CAPIL-01, DAFDUK-24): BLOCKED.
- Multi-SOP retrieval / cross-SOP isolation: BLOCKED.
- Multi-SOP factual QA: BLOCKED.

## 5. Penggantian yang didokumentasikan
Karena PIAK-03, CAPIL-01, DAFDUK-24 tidak tersedia, tidak ada dokumen pengganti
yang di-ingest. Engineer menggunakan DAFDUK-01 sebagai satu-satunya SOP. Ketika
PC Nusantara kembali tersedia dan PDF asli lain tersedia, pipeline `sop_extractor.py`
dapat digunakan ulang untuk SOP lain (struktur umum, reusable).

## 6. Status
- DAFDUK-01 single-SOP: PASS.
- Multi-SOP (PIAK-03 / CAPIL-01 / DAFDUK-24): BLOCKED (dokumen asli tidak tersedia).

## Status akhir: PARTIAL (multi-SOP BLOCKED karena dokumen asli tidak tersedia)
