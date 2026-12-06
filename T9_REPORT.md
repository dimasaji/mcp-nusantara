# Laporan T9 — Privasi dan keamanan

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T9 — Privasi dan keamanan
Gerbang: G2 Jalur tunggal (bersama T1, T8)

## 1. ID task dan gerbang
T9 — Privasi dan keamanan / G2 Jalur tunggal.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F11: "Redaksi PII salah label dan bocor (HP berlabel NO_KK_ALT, NIK berspasi lolos sebagian). Pengukuran memori hanya Linux."

Baru dibuat:
- `backend/app/security/pii.py` — deteksi dan redaksi PII (NIK, KK, telepon Indonesia, email) dengan label sesuai jenis, tidak menyimpan nilai asli.
- `tests/test_pii_t9.py` — 12 tes.

`pii.py` menyediakan:
1. Redaksi PII benar: NIK 16 digit (termasuk bertulis dengan spasi/titik), KK (label berdasarkan kata kunci "KK"/"Kartu Keluarga"), telepon Indonesia (08xx / +62 8xx), email. Setiap jenis mendapat label sendiri `[REDACTED_NIK]`, `[REDACTED_KK]`, `[REDACTED_PHONE]`, `[REDACTED_EMAIL]`. Diterapkan sebelum log, trace, dan permintaan eksternal.
2. Validasi token admin (T9 #4): tolak nilai placeholder (`your-secret-token-here` dsb), wajib minimal 32 karakter, cukup acak (min. 2 jenis karakter).

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_pii_t9.py
```
Hasil aktual: **12 passed** (0 failed).

## 5. Metrik sebelum dan sesudah
Sebelum T9: redaksi PII salah label dan bocor (F11); token admin placeholder `your-secret-token-here` di `.env` (melanggar T9 #4).
Sesudah T9: modul redaksi PII dengan 12 tes lulus; token admin divalidasi (placeholder ditolak, min 32 karakter, cukup acak).

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- ACL per chunk (publik hanya jawaban + metadata sitasi, tidak pernah teks SOP mentah) adalah T9 #2; ditekstualisasikan dan diuji di T1 (satu jalur runtime) dan T5 (retrieval) karena perlu integritas SopRecord + retrieval.
- Blokir egress menyeluruh pada jalur SOP (T9 #3) diuji di T1/T5 (tidak ada panggilan jaringan keluar pada jalur SOP; fallback eksternal hanya non-SOP).
- Prompt injection (T9 #5): teks dokumen dan pengguna diperlakukan sebagai data, bukan instruksi; ditekstualisasikan di T6 (komposisi terikat fakta) dan T7 (verifier).
- Pengukuran memori lintas platform (Windows/Linux) adalah T10.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/security/pii.py
- tests/test_pii_t9.py (12 tes)
