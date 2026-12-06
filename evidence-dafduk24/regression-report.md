# Regression Report — DAFDUK-24 (NUS-V1-DAFDUK24-FULLSTACK-001)

Commit diuji: `7391fa843f8f768e974fae473ea4abd848ab2015`
Cabang: `engineering/dafduk24-e2e-v1`
Platform: Linux (instabox sandbox)
Port: backend 8000, frontend 5180, ollama 11434

## Hasil evaluasi (acceptance.jsonl)
14/14 skenario lulus (13 skenario wajib + 1 isolasi):
- S-01 identitas DAFDUK-24: PASS
- S-02 identitas DAFDUK-23 (KIA): PASS
- S-03 persyaratan DAFDUK-24: PASS
- S-04 biaya DAFDUK-24: PASS
- S-05 durasi DAFDUK-24: PASS
- S-06 prosedur lengkap (12 langkah): PASS
- S-07 perbandingan DAFDUK-23 vs DAFDUK-24: PASS
- S-08 pertanyaan lanjutan (konteks sesi): PASS
- S-09 layanan diluar cakupan (abstain): PASS
- S-10 bukti kurang/fakta tidak ada: PASS
- S-11 varian ambigu (WNA -> klarifikasi): PASS
- S-12 regresi DAFDUK-01: PASS
- S-13 restart persistence: PASS
- S-ISO isolasi antar-sesi: PASS

## Perubahan penyebab (fondasi bersama DAFDUK-24 + DAFDUK-23)
Berkas yang diubah: `lia_engine.py`
- WP1: Registrasi SOP kanonis + alias map (DAFDUK_24 <-> DAFDUK_24_new24, DAFDUK_23) dan kunci kata bahasa warga (KIA, keterbatasan).
- WP1: Pemuat halaman fisik PDF (`load_sop_pdf_pages`) dan langkah prosedur kanonis DAFDUK_24 dari PDF halaman 2 (12 langkah, pelaksana/waktu/output/halaman).
- WP2: Resolusi SOP kanonis sebelum retrieval; filter retrieval ke berkas sumber SOP yang terdeteksi; dukungan perbandingan multi-SOP; normalisasi document_id ke kanonis (alias berkas tidak muncul di respons publik).
- WP3: Komposisi prosedur lengkap (tidak dipotong [:5]) dengan rujukan halaman; komposisi perbandingan per layanan dengan sitasi; identitas layanan menggunakan SOP kanonis (bukan varian CAPIL); waktu_penyelesaian DAFDUK_24 dari PDF (1 Hari Kerja) bukan .md (7 hari kerja).

## Hasil sebelum vs sesudah (3 temuan audit baseline)
| Temuan | Sebelum (baseline) | Sesudah (target) |
|--------|--------------------|------------------|
| QA-c07c00db941cc3e7 Tata cara | Hanya ringkasan requirements (parsial) | 12 langkah lengkap dari PDF halaman 2 |
| QA-bb905f6d98911b5b Perbandingan KIA/DAFDUK-24 | Hanya sisi KIA | Kedua layanan, masing-masing sitasi |
| QA-78658acd3cbc8598 Identitas DAFDUK-24 | Mengembalikan konten CAPIL (salah) | Identitas DAFDUK_24 benar |

## Regresi DAFDUK-01
`tests/test_chat_contract.py`: 3 lulus. Pertanyaan fakta DAFDUK-01 (biaya/durasi/persyaratan) tetap grounded dan benar. Tidak ada kegagalan baru.

## Build
`npm run build` (frontend): berhasil, `dist/` dihasilkan.

## Bukti browser dan restart
- Restart: indeks tetap terbaca setelah restart proses backend (S-13 PASS).
- Browser E2E: NOT_RUN (tidak ada otomatisasi browser di sandbox ini).

## Kegagalan warisan yang dapat direproduksi di baseline
3 temuan audit (di atas) direproduksi pada baseline 7391fa84 sebelum perubahan, lalu diperbaiki.
