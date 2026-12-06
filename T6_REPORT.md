# Laporan T6 — Komposisi jawaban

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T6 — Komposisi jawaban
Gerbang: G3 Kecerdasan (bersama T4, T5, T7)

## 1. ID task dan gerbang
T6 — Komposisi jawaban / G3 Kecerdasan.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya
Baru dibuat:
- `backend/app/sop_engine/composer.py` — komposer deterministik per intent dengan templat Indonesia baku, hanya menyusun fakta dari SopRecord/evidence, tidak menambahkan fakta di luar evidence, tidak ada templat dibuat untuk cocok evaluator.
- `tests/test_composer_t6.py` — 11 tes.

Templat per intent: identitas, persyaratan, prosedur, durasi, biaya, pelaksana, output, dasar_hukum, pengganti_hilang_rusak, tindak_lanjut, sintesis, di_luar_knowledge.

`PARAPHRASE_HOOK` disediakan untuk LLM lokal (T7): masukan = fakta terpilih, keluaran diverifikasi; gagal verifikasi → kembali ke teks deterministik.

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_composer_t6.py
```
Hasil aktual: **11 passed** (0 failed).

Setiap intent faktual (persyaratan, prosedur, durasi, biaya, pelaksana, output, dasar_hukum) diuji menampilkan fakta yang benar dari record dan tidak mengandung angka palsu (mis. "Rp 500.000", "100 hari").

## 5. Metrik sebelum dan sesudah
Sebelum T6: tidak ada komponen komposisi deterministik terpisah; jawaban bercampur dengan LLM.
Sesudah T6: komposer deterministik per intent, 11 tes lulus, siap untuk verifikasi T7 dan parafrase LLM terikat fakta.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- Parafrase LLM dan verifikasi ulang setelah parafrase adalah T7 (sudah difasang sebagai hook; verifikasi lengkap diuji T7).
- Streaming yang menunda token sebelum grounding akhir lolos adalah T1/T10 integrasi.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/sop_engine/composer.py
- tests/test_composer_t6.py (11 tes)
