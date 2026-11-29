# LIA_MULTI_SOP_REPORT.md

Nusantara V1 — Multi-SOP Intelligence Report (Phase C)
Contract ID: NUS-V1-LIA-002 (WP-07)
Branch: engineering/lia-hybrid-intelligence-v1
Commit SHA: ce2dfe8b4a4f2f862990e104504161af5bae715a
Environment: Instabox 2 (Linux VM, Debian 13), localhost-only

## 1. Ringkasan

Phase C mengevaluasi generalisasi Nusantara dari satu SOP (DAFDUK-01) menjadi
minimal lima SOP asli yang tersedia dan terverifikasi (PIAK-03, CAPIL-01,
DAFDUK-24, atau SOP asli lain).

Hasil aktual: **hanya satu SOP asli (DAFDUK-01) tersedia di VPS ini**. Dokumen
PIAK-03, CAPIL-01, dan DAFDUK-24 tidak tersedia. Tidak ada berkas PDF/DOCX SOP
asli lain di luar DAFDUK_01.pdf (berkas PDF lain di repo adalah uji fixture
otomatis di `.vite-temp`, bukan SOP asli).

Per contract: "Jangan membuat PDF sintetis untuk menggantikan dokumen asli yang
tidak tersedia." Oleh karena itu, multi-SOP runtime (5 SOP asli) **tidak dapat
dilaksanakan** dan ditandai **BLOCKED** karena sumber dokumen asli tidak tersedia,
bukan karena kegagalan engineering.

## 2. SOP yang Tersedia

| SOP | Status | Keterangan |
|---|---|---|
| DAFDUK-01 (Penerbitan KTP-el Baru Untuk WNI via Sobat Dukcapil) | TERSEDIA | PDF asli + ekstraksi Docling OCR + basis pengetahuan terverifikasi (1 dokumen, 1 chunk resmi terverifikasi) |
| PIAK-03 | TIDAK TERSEDIA | PDF asli tidak ada di VPS |
| CAPIL-01 | TIDAK TERSEDIA | PDF asli tidak ada di VPS |
| DAFDUK-24 | TIDAK TERSEDIA | PDF asli tidak ada di VPS |
| SOP asli lain | TIDAK TERSEDIA | Tidak ditemukan berkas SOP asli lain |

## 3. Arsitektur Multi-Sop Siap Digunakan

Meskipun hanya satu SOP tersedia, arsitektur multi-SOP telah diimplementasikan
dan siap digunakan saat dokumen asli tersedia:

- `sop_extractor.py` — `StructuredSOPExtractor` diekstraksi dari isi dokumen
  (bukan nama berkas), reusable untuk SOP lain dengan mengganti `source_file`,
  `document_id`, `service`.
- `DocumentReader` — membaca chunks basis pengetahuan + berkas ekstraksi,
  dengan provenance halaman.
- `StructuredSOP` — 14 field (sop_number, sop_name, issuing_body, issue_date,
  service_field, legal_basis, requirements, prosedur, pelaksana,
  waktu_penyelesaian, output_layanan, equipment, warnings, related_sop),
  masing-masing dengan provenance dan confidence.
- `lia_engine.py` — `structured_sop_for(service)` memilih SOP berdasarkan layanan,
  deteksi perpindahan topik, isolasi konteks antar-SOP.

## 4. Pengujian yang Tidak Terlaksana (BLOCKED)

Karena hanya satu SOP tersedia, berikut ini **tidak dapat diuji** dan ditandai
BLOCKED:

| Pengujian | Status | Alasan |
|---|---|---|
| Automatic ingestion SOP lain (PIAK-03, CAPIL-01, DAFDUK-24) | BLOCKED | PDF asli tidak tersedia |
| Automatic SOP identification (multi-SOP) | BLOCKED | Hanya satu SOP |
| Semantic service matching (lintas SOP) | BLOCKED | Hanya satu SOP |
| Hybrid retrieval (multi-SOP) | BLOCKED | Hanya satu SOP |
| Multi-SOP factual QA | BLOCKED | Hanya satu SOP |
| Multi-turn conversation lintas SOP | BLOCKED | Hanya satu SOP |
| Cross-SOP isolation | BLOCKED | Hanya satu SOP |
| Ambiguity resolution (pilihan SOP) | BLOCKED | Hanya satu SOP |
| Unknown question | PASS | Diuji dengan DAFDUK-01 (kuliner Tangerang, akta kematian) |

## 5. Pengujian yang Terlaksana (DAFDUK-01 tunggal)

Semua pengujian bawah dilakukan pada SOP tunggal DAFDUK-01 dan berhasil:

- Automatic SOP identification: 14/14 field diekstraksi otomatis dari isi
  dokumen (confidence 1.0), provenance halaman 1–2.
- Structured extraction: semua field FOUND.
- Retrieval: diuji melalui golden dataset (35 skenario).
- Factual QA: 100% akurasi (35/35).
- Citation: 100% valid.
- Unknown question / out-of-scope: 100% ditolak dengan benar.

## 6. Rencana Ketika Dokumen Tersedia

Ketika PC Nusantara kembali dan PDF asli (PIAK-03, CAPIL-01, DAFDUK-24 atau
SOP asli lain) tersedia, jalankan:

```
python3 -c "
from pathlib import Path
from sop_extractor import extract_sop_from_document
sop = extract_sop_from_document(
    Path('data/knowledge/production_knowledge.db'),
    Path('data/knowledge/sop/extracted'),
    source_file='NAMA_FILE.pdf',
    document_id='sop-<id>',
    service='<layanan>',
)"
```

Lalu daftarkan layanan baru di `IntentEngine.SERVICE_KEYWORDS` dan ulangikan
pengujian golden dataset.

## 7. Status Phase C: BLOCKED

Multi-SOP (minimal 5 SOP asli) **BLOCKED** — sumber dokumen asli tidak tersedia
di VPS. Fast Path pada satu SOP (DAFDUK-01) tetap berfungsi dengan 100% akurasi.
Tidak ada PDF sintetis yang dibuat.
