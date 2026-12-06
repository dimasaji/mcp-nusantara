# Regression Report — DAFDUK-24 Single-SOP Closure (NUS-V1-DAFDUK24-SINGLE-SOP-003)

Commit uji: `ec05d651f981e95daf61ab2f3bb91b2b804517d1`
Cabang: `engineering/dafduk24-single-sop-v1`
Platform: Linux (instabox sandbox)
Port: backend 8000, frontend 5180, ollama 11434

## Hasil evaluasi (acceptance.jsonl)
18/18 skenario lulus (14 skenario wajib + 4 tambahan R1-R5):
- S-01 identitas DAFDUK-24: PASS
- S-02 identitas DAFDUK-23 (KIA): PASS (di luar cakupan → abstain/klarifikasi)
- S-03 persyaratan DAFDUK-24: PASS
- S-04 biaya DAFDUK-24: PASS
- S-05 durasi DAFDUK-24: PASS
- S-06 prosedur lengkap (12 langkah): PASS
- S-07 perbandingan DAFDUK-23 vs DAFDUK-24: PASS (KIA di luar cakupan → clarifikasi)
- S-08 pertanyaan lanjutan (konteks sesi): PASS
- S-09 layanan diluar cakupan (abstain): PASS
- S-10 bukti kurang/fakta tidak ada: PASS
- S-11 varian ambiguitas (WNA → klarifikasi): PASS
- S-12 regresi DAFDUK-01: PASS
- S-13 restart persistence: PASS
- S-ISO isolasi antar-sesi: PASS
- R1-KIA-murni: PASS (KIA di luar cakupan)
- R1-DAFDUK_240 (tidak cocok): PASS
- R1-WNI-ambigu: PASS
- R4-citasi-halaman: PASS

## Perubahan penyebab (fondasi bersama DAFDUK-24)
Berkas yang diubah: `lia_engine.py`
- R1: Resolver token-boundary (hanya DAFDUK_24 yang cocok; DAFDUK_23/KIA di luar cakupan;
  DAFDUK_240 tidak cocok). Konteks sesi aktif DAFDUK_24 dipertahankan untuk follow-up.
- R2: SOP_FACTS dimuat dari berkas JSON hasil ingest
  (data/knowledge/pilot/dafduk24_facts.json), bukan literal kode. Revisi data mengubah
  jawaban di API tanpa edit Python.
- R3: Satu fakta per versi dengan kondisi berlaku; durasi konsisten di semua jalur
  (identitas/durasi/perbandingan). Waktu DAFDUK_24 = "1 Hari Kerja (jika data KTP-el
  siap cetak)".
- R4: Citasi dari blok terverifikasi (physical_page + block_id + version +
  source_sha256), tidak ada fallback halaman 1. Grounded hanya ketika klaim lolos
  validasi.
- R5: Evidence tidak dimutasi (dihapus evidence[0]['text'] += biaya). Evidence teks
  stabil di panggilan berulang.

## Hasil sebelum vs sesudah (3 temuan audit baseline)
| Temuan | Sebelum (baseline) | Sesudah (target) |
|--------|--------------------|------------------|
| R1 Resolver | KIA/KTP-el baru WNI keduanya mengembalikan DAFDUK_24 dan DAFDUK_23; DAFDUK_240 cocok DAFDUK_24 | Hanya DAFDUK_24 cocok; KIA di luar cakupan; DAFDUK_240 tidak cocok |
| R2 Fakta ditanam di kode | Literal durasi/biaya dalam prosedur komposisi | Fakta dari berkas JSON hasil ingest (tidak ada literal) |
| R3 Durasi tanpa kondisi | "1 Hari Kerja" tanpa kondisi | "1 Hari Kerja (jika data KTP-el siap cetak)" konsisten semua jalur |
| R4 Sitasi halaman 1, block_ids kosong | fallback halaman 1, block_ids kosong | Citasi dari blok terverifikasi (page+block+versi+hash) |
| R5 evidence dimutasi | evidence[0]['text'] disisipkan biaya | Evidence tetap, tidak dimutasi |

## Regresi DAFDUK-01
tests/test_chat_contract.py: 3 lulus. Fakta DAFDUK-01 (biaya/durasi/persyaratan)
tetap grounded dan benar. Tidak ada kegagalan baru.

## Build
`npm run build` (frontend): EXIT 0, `dist/` dihasilkan.

## Bukti browser dan restart
- Restart: indeks tetap terbaca setelah restart (S-13 PASS).
- Browser E2E: NOT_RUN (tidak ada otomatisasi browser di sandbox ini).
- Konfirmasi petugas: BLOCKED_SOURCE (tidak ada akses petugas pemilik SOP).

## Kegagalan warisan yang dapat direproduksi di baseline
3 temuan audit (R1-R5) direproduksi pada baseline ec05d651 sebelum perubahan,
lalu diperbaiki.
