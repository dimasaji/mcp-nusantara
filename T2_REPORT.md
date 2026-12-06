# Laporan T2 — Kontrak data SOP

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T2 — Kontrak data SOP
Gerbang: G1 Fondasi data (bersama T3)

## 1. ID task dan gerbang
T2 — Kontrak data SOP / G1 Fondasi data.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (tidak ada commit baru; berkas baru T2/T3 belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pydantic 2.14.4, pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F12: "Dua kelas StructuredSOP dengan skema tidak kompatibel" — satu di `structured_sop.py` (root) dan satu di `scripts/structured_sop_parser.py`.

Baru dibuat (tidak mengubah kode produksi lama):
- `backend/app/sop_engine/__init__.py`
- `backend/app/sop_engine/sop_record.py` — model Pydantic tunggal `SopRecord` mengganti dua kelas StructuredSOP lama.
- `tests/test_sop_record.py` — 17 tes skema dan integrity.

`SopRecord` berisi: sop_id, versi, judul, layanan, status_sumber, source_hash, persyaratan[] (teks, kelas wajib/kondisional, halaman), langkah[] (nomor, aktor, aktivitas, output, durasi, halaman), durasi_total, biaya (nilai + satuan terstruktur), dasar_hukum[] (jenis, nomor, tahun, judul), output_layanan, provenance, integrity (PASS/BLOCKED/UNVERIFIED), integrity_errors.

Field wajib (sop_id, versi, judul, layanan, status_sumber, source_hash) dan minimal satu bidang konten (persyaratan/langkah/dasar_hukum) yang kosong → integrity = BLOCKED. SOP BLOCKED tidak boleh dijawab.

Migrasi dari data lama tersedia: `migrasi_dari_structured_sop_root()` dan `migrasi_dari_structured_sop_parser()` mengonversi kedua kelas lama ke SopRecord tanpa mengubah objek asal.

Helpers non-fabriks: `biaya_dari_teks()` dan `dasar_hukum_dari_teks()` mengembalikan None/daftar kosong bila pola tidak cocok (tidak menebak).

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_sop_record.py
```
Hasil aktual: **17 passed** (0 failed).

## 5. Metrik sebelum dan sesudah
Sebelum T2: dua kelas StructuredSOP skema tidak kompatibel (F12), tidak ada model tunggal, tidak ada integritas terukur.
Sesudah T2: satu model Pydantic `SopRecord`, 17 tes lulus, integritas BLOCKED terukur saat field wajib kosong, migrasi dari kedua kelas lama tersedia.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- Penolakan SOP BLOCKED oleh jalur retrieval (T2 syarat "SOP BLOCKED terbukti ditolak oleh retrieval") adalah integrasi T1/T5 (satu jalur runtime + retrieval hibrid), belum diuji pada tugas ini. Akan diverifikasi pada T1/T5.
- Dua kelas StructuredSOP lama masih ada di repo (belum dihapus) agar tidak merusak impor existing; akan di-arsipkan pada T15 setelah migrasi terintegrasi sepenuhnya.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/sop_engine/sop_record.py
- backend/app/sop_engine/__init__.py
- tests/test_sop_record.py (17 tes)
