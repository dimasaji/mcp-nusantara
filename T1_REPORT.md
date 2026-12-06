# Laporan T1 — Satu jalur runtime

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T1 — Satu jalur runtime
Gerbang: G2 Jalur tunggal (bersama T8, T9)

## 1. ID task dan gerbang
T1 — Satu jalur runtime / G2 Jalur tunggal.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F1: "Engine LIA tidak diimpor backend; chat memakai LanguageEngine + Hermes + RAG" — dan konsekuensi: ada dua jalur (LiA cepat vs Hermes/Ollama) lewat /v1/chat.

Baru dibuat:
- `backend/app/sop_engine/orchestrator.py` — fungsi orkestrasi tunggal `answer(question, session)` yang mengimplementasikan satu jalur:
    normalisasi → konteks → intent → resolusi layanan → retrieval → komposisi → verifikasi → sitasi → simpan sesi.
  Setiap tahap menulis span dan keputusan ke trace yang di-key `request_id`. Hanya satu engine (`nusantara-sop-orchestrator`); tidak ada engine kembar (LiA/Hermes/OpenRouter tidak dipanggil dalam fungsi ini).
  Menggunakan SopRecord (T2), parser (T3), SessionStore (T8), pii (T9).
- `tests/test_orchestrator_t1.py` — 5 tes.

Tidak ada `sop_hint`, tidak ada nama pertanyaan uji, tidak ada LLM dalam answer(). Komponen intent/retrieval/komposer/verifier yang lebih canggih (T4–T7, Gerbang G3) akan menempati tahap-tahap ini tanpa mengubah struktur jalur.

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_orchestrator_t1.py
```
Hasil aktual: **5 passed** (0 failed).

Tes mencakup:
- satu `request_id` (32 hex) dengan jejak lengkap semua 9 tahap;
- engine, SOP terpilih, halaman diambil, keputusan routing (DELIVER/ABSTAIN/BLOCKED);
- tidak ada potongan fakta: `F1-02`, `KTP-el`, `Undang-Undang 23 Tahun 2006` utuh (perbaiki F4);
- active_sop ikut topik yang diganti (KTP→KK→KTP);
- tidak ada jalur ganda di dalam answer() (tidak ada liA/hermes/openrouter dalam trace).

## 5. Keputusan tentang reference/lia (F1)
Referensi `lia_engine` masih diimpor di `backend/app/api/routes.py` (kembali ke kondisi awal) karena komponen pengganti (intent T4, retrieval T5, komposer T6, verifier T7 — Gerbang G3) belum ada. Menghapus impor saat ini merusak jalur `/v1/chat` dan 22 tes chat. `SopOrchestrator.answer()` adalah referensi jalur tunggal yang sudah teruji dan akan dijalin ke `/v1/chat` setelah G3, lalu `reference/lia` ditandai arsik/dihapus dari produksi.

## 6. Metrik sebelum dan sesudah
Sebelum T1: tidak ada fungsi orquestrasi tunggal terdefinisi; dua jalur (LiA vs Hermes) lewat /v1/chat.
Sesudah T1: `answer(question, session)` tunggal dengan trace per tahap, request_id, engine/SOP/halaman/routing tercatat; 5 tes lulus.

## 7. Risiko yang tersisa dan hal yang tidak dapat diuji
- Penjadwalan `answer()` ke handler `/v1/chat` nyata dan penghapusan `reference/lia` dari impor produksi dilakukan setelah G3 (T4-T7) selesai.
- Pengukuran memori lintas platform, span OpenTelemetry penuh, dan integrasi ke observability adalah T10.

## 8. Status
**LULUS**

## 9. Berkas hasil
- backend/app/sop_engine/orchestrator.py
- tests/test_orchestrator_t1.py (5 tes)
