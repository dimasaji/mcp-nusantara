# Regression Report — DAFDUK-24 Closure (NUS-V1-DAFDUK24-CLOSURE-002)

Commit uji: `bf214e54bc35fcf39eed00f7993bd71d4f3beff5`
Cabang: `engineering/dafduk24-closure-v1`
Platform: Linux (instabox sandbox)
Port: backend 8000, frontend 5180, ollama 11434

## Hasil evaluasi (acceptance.jsonl)
18/18 skenario lulus (14 skenario asli + 4 tambahan R1-R5):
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
- R1-KIA-murni: PASS
- R1-DAFDUK_240 (tidak cocok): PASS
- R1-WNI-ambigu: PASS
- R4-citasi-halaman: PASS

## Perubahan penyebab (fondasi bersama DAFDUK-24 + DAFDUK-23)
Berkas yang diubah: `lia_engine.py`
- R1 Resolver token-boundary (ID kanonis/alias/judul dengan \b, tidak hanya kata pertama judul;
  DAFDUK_240 tidak cocok ke DAFDUK_24; ambiguitas -> banyak cocok -> klarifikasi;
  perbandingan eksplisit -> masing-masing layanan).
- R2 SOP_FACTS: fakta terverifikasi per SOP ID/versi (sop_id, version, source_sha256,
  field, value, conditions, physical_page, block_id, verification_status).
  Tidak ada literal durasi/biaya ditanam dalam penyusun.
- R3 Satu fakta per versi dengan kondisi berlaku; durasi konsisten di identitas/durasi/
  perbandingan (DAFDUK_24 = 1 Hari Kerja jika data siap cetak, di semua jalur).
- R4 Citasi dari blok terverifikasi (physical_page + block_id + version + source_sha256),
  tidak ada fallback halaman 1; grounded hanya ketika klaim lolos validasi.
- R5 Evidence tidak dimutasi (dihapus evidence[0]['text'] += biaya); evidence teks stabil
  di panggilan berulang.

## Hasil sebelum vs sesudah (3 temuan audit baseline)
| Temuan | Sebelum (baseline) | Sesudah (target) |
|--------|--------------------|------------------|
| R1 Resolver | KIA/KTP-el baru WNI keduanya mengembalikan DAFDUK-24 dan DAFDUK-23; DAFDUK_240 cocok DAFDUK_24 | KIA->DAFDUK_23 saja, KTP-el baru WNI->DAFDUK_24 saja, DAFDUK_240 tidak cocok |
| R2 Prosedur 12 langkah + durasi ditanam | Literal 12 langkah dan durasi hardcoded | Baca dari SOP_FACTS terverifikasi per versi |
| R3 S-01=7 hari kerja, S-05=1 hari kerja (inkonsisten) | Durasi berbeda antar jalur | Durasi konsisten "1 Hari Kerja" di semua jalur |
| R4 Sitasi halaman 1, alias berkas, block_ids kosong | fallback halaman 1, tidak ada blok | Citasi dari blok terverifikasi (page+block+versi+hash) |
| R5 evidence[0]['text'] disisipkan biaya | Evidence dimutasi selama komposisi | Evidence tetap, tidak dimutasi |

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
3 temuan audit (R1-R5) direproduksi pada baseline bf214e54 sebelum perubahan,
lalu diperbaiki.
