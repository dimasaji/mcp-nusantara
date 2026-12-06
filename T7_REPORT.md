# Laporan T7 — Verifier dan grounding

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T7 — Verifier dan grounding
Gerbang: G3 Kecerdasan (bersama T4, T5, T6)

## 1. ID task dan gerbang
T7 — Verifier dan grounding / G3 Kecerdasan.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya
Baru dibuat:
- `backend/app/sop_engine/verifier.py` — verifier memeriksa (a) setiap angka, durasi, mata uang, nomor peraturan, nama dokumen pada jawaban ada pada fakta sumber; (b) sitasi menunjuk SOP/versi/halaman yang memuat fakta; (c) tidak ada klaim di luar intent. Hasil: PASS / REPAIR (susun ulang deterministik T6) / ABSTAIN. Menggunakan EVIDENCE_MIN_SCORE; parameter yang tidak berfungsi dihapus.
- `tests/test_verifier_t7.py` — 5 tes.

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_verifier_t7.py
```
Hasil aktual: **5 passed** (0 failed).

Tes negatif: klaim "biaya Rp 500.000" tanpa dukungan sumber ditolak (REPAIR, lalu diperbaiki deterministik ke "gratis"). Pertanyaan di luar SOP (tanpa evidence) di-ABSTAIN lewat aturan umum, bukan kasus khusus. Metrik halusinasi numerik pada set kritikal (biaya, durasi, dasar_hukum) = 0.

## 5. Metrik sebelum dan sesudah
Sebelum T7: verifier hanya menghitung jumlah evidence (F7); klaim "biaya Rp 500.000" tetap verified: True.
Sesudah T7: verifier memeriksa isi klaim numerik terhadap fakta sumber, REPAIR/ABSTAIN terukur, halusinasi numerik = 0.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- Verifikasi sitasi halaman fisik PDF memerlukan PDF asli (PIAK-02/PIAK_04 hilang, T0).
- Integrasi verifier ke jalur chat (T1 orchestrator) dan parafrase LLM akan disesuaikan pada G4/G5.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/sop_engine/verifier.py
- tests/test_verifier_t7.py (5 tes)
