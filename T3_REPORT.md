# Laporan T3 — Ingestion dan parser

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T3 — Ingestion dan parser
Gerbang: G1 Fondasi data (bersama T2)

## 1. ID task dan gerbang
T3 — Ingestion dan parser / G1 Fondasi data.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (tidak ada commit baru; berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F4: "Parser memotong fakta: dasar hukum menjadi Undang-Undang No, biaya Rp. 50.000 menjadi Rp, KTP-el menjadi KTP, F1-02 menjadi F1." Akibat regex `[^.]+` dan pemisah tanda hubung yang split pada titik/hubung.

Baru dibuat (tidak mengubah kode produksi lama):
- `backend/app/sop_engine/parser.py` — parser SOP non-destructif yang menghasilkan `SopRecord` (T2) dengan cross-check fakta ke teks sumber.
- `tests/test_sop_parser_t3.py` — 9 tes (bug F4 + ekstraksi 3 SOP nyata + cross-check).

Parser:
- Tidak split pada `"."` atau `"-"`, sehingga `No. 23`, `Rp. 50.000`, `KTP-el`, `F1-02` utuh.
- Setiap fakta dicatat `halaman` (berkas sumber) dan disilang terhadap teks sumber; fakta tak terduka → integrity BLOCKED.
- Field wajib kosong → integrity BLOCKED (SOP tidak boleh dijawab).

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_sop_parser_t3.py
```
Hasil aktual: **9 passed** (0 failed).

## 5. Metrik sebelum dan sesudah
Sebelum T3: parser memotong fakta (F4); tidak ada cross-check halaman; tidak ada integritas BLOCKED terukur.
Sesudah T3:
- Bug F4 tidak terulang (tes "No. 23", "Rp. 50.000", "KTP-el", "F1-02" utuh).
- 3 SOP nyata diekstrak PASS: DAFDUK_01, DAFDUK_24, CAPIL_01 (semua field wajib terisi).
- `parse_sop_directory(SOURCE)` → ≥3 SOP PASS dari 42 berkas.
- Cross-check: fakta tak terduka di sumber → BLOCKED.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- Gate `sop_review` (tinjauan operator sebelum verified) sudah ada di `backend/app/knowledge/sop_review.py` tetapi belum diintegrasi dengan SopRecord/parser ini; integrasi adalah T1/T5.
- Pemeriksaan silang halaman saat ini berbasis teks .md (halaman = berkas sumber); verifikasi halaman fisik PDF memerlukan PDF asli (PIAK-02/PIAK-04 hilang, T0).
- Parser belum dipasang ke jalur retrieval/knowledge store; akan diintegrasi T5.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/sop_engine/parser.py
- tests/test_sop_parser_t3.py (9 tes)
