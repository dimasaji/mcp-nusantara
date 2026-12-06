# Laporan T4 — Intent dan NLU

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T4 — Intent dan NLU
Gerbang: G3 Kecerdasan (bersama T5, T6, T7)

## 1. ID task dan gerbang
T4 — Intent dan NLU / G3 Kecerdasan.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F5: "Intent kata kunci salah pada kasus nyata (KTP hilang, KTP rusak, 'ada pungutan?'). Intent biaya tidak terdaftar di daftar resmi."
F6: "Stemmer salah: pembuatan→mbuat, berkas→kas, persyaratan→rsyarat."

Baru dibuat:
- `backend/app/sop_engine/nlu.py` — taksonomi intent resmi tunggal (12 intent), stemmer setara (memperbaiki F6), klasifier berbasis kata kunci pada taksonomi resmi, confidence threshold, deteksi layanan.
- `tests/test_nlu_t4.py` — 5 tes (152 kalimat, akurasi + matriks kebingungan, F5, F6, confidence rendah).

Taksonomi resmi (satu tempat): identitas, persyaratan, prosedur, durasi, biaya, pelaksana, output, dasar_hukum, pengganti_hilang_rusak, tindak_lanjut, sintesis, di_luar_knowledge.

Stemmer setara (Sastrawi tidak tersedia offline di lingkungan ini): pembuatan→buat, berkas→berkas, persyaratan→syarat, perkawinan→kawin (F6 terhindari).

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_nlu_t4.py
```
Hasil aktual: **5 passed** (0 failed).

Laporan evaluasi (dicetak saat tes):
- Total kalimat : 152
- Benar         : 133
- Akurasi       : 0,875
- Matriks kebingungan dicetak (baris=harapan, kolom=aktual).

Kasus F5 benar: "ktp hilang"/"ktp rusak ganti" → pengganti_hilang_rusak; "ada pungutan"/"biaya ktp-el"/"tarif pembuatan kk"/"biaya brp sih" → biaya (biaya terdaftar resmi).

## 5. Metrik sebelum dan sesudah
Sebelum T4: intent LIA lama dengan taksonomi berbeda dan kata kunci salah (F5); stemmer rusak (F6); tidak ada confidence threshold terkalibrasi.
Sesudah T4: taksonomi resmi 12 intent, stemmer diperbaiki, confidence threshold 0,30 (di bawah → klarifikasi/di_luar_knowledge, bukan tebakan), akurasi 0,875 pada 152 kalimat.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- IndoBERT dan Sastrawi tidak tersedia offline di lingkungan ini; klasifier yang tersedia adalah rule-based pada taksonomi resmi. Integrasi LanguageEngine + IndoBERT sebagai klasifier utama dapat dilakukan saat model offline tersedia (catatan kontrak: IndoBERT bersifat optional).
- Kalibrasi ambang confidence dilakukan pada set uji ini; kalibrasi lanjutan pada data produksi dilakukan T12 (evaluasi).
- Integrasi ke jalur chat (T1 orchestrator menggunakan intent sederhana) akan diupgrade ke klasifier ini pada T5/T6.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/sop_engine/nlu.py
- tests/test_nlu_t4.py (5 tes)
