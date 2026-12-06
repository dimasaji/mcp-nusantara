# Laporan T8 — Sesi dan multi-turn

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T8 — Sesi dan multi-turn
Gerbang: G2 Jalur tunggal (bersama T1, T9)

## 1. ID task dan gerbang
T8 — Sesi dan multi-turn / G2 Jalur tunggal.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`)
- SHA akhir: c1c6bec6 (berkas baru belum di-commit)
- Lingkungan: Python 3.13.5 (venv), sqlite3, pytest 9.2.0

## 3. Apa yang diubah (file) dan alasannya, tautan temuan F1–F14
F10: "Sesi: topik berganti tetapi active_sop tetap SOP lama; follow-up memakai semua chunk tanpa ranking."

Baru dibuat (tidak merusak SessionManager/ContextEngine yang sudah ada):
- `backend/app/context/session_store.py` — penyimpanan sesi durabel SQLite mode WAL.
- `tests/test_context_durable_t8.py` — 5 tes.

Perubahan pada file existing:
- `backend/app/context/schemas.py` — tambah field `active_sop: Optional[str] = None` pada `ContextState` (backward compatible, default None) untuk melacak SOP aktif pada tiap sesi dan memperbaiki perpindahan topik (F10).

`SessionStore` menyediakan:
- Satu penyimpanan sesi durabel SQLite mode WAL (bertahan restart server).
- Akses aman utas (threading.RLock).
- TTL session dan batas jumlah pesan per sesi (`max_messages`).
- `set_active_sop` / `get_active_sop` — active_sop selalu diikuti SOP yang benar-benar dipakai pada tiap turn (topik berganti tidak menumpuk SOP lama).
- Isolasi per session_id; default sesi tidak dibagikan antar pengguna.

## 4. Perintah yang dijalankan dan hasil aktual
```
venv/bin/python -m pytest -q --tb=short -p no:cacheprovider tests/test_context_durable_t8.py
```
Hasil aktual: **5 passed** (0 failed).

Regresi tes konteks yang ada:
`test_v1_chat_history.py`, `test_hermes_v1_context_persistence.py`,
`test_hermes_v1_contextual_followup.py`, `test_hermes_v1_context_preservation.py`
→ **27 passed** (0 failed).

## 5. Metrik sebelum dan sesudah
Sebelum T8: sesi in-memory dict (hilang saat restart), tidak ada active_sop, topik berganti tidak diperbaiki (F10).
Sesudah T8: SQLite WAL durabel (restart tidak menghapus sesi aktif), active_sop terlacak, isolasi per pengguna, TTL dan batas pesan.

## 6. Risiko yang tersisa dan hal yang tidak dapat diuji
- Integrasi SessionStore ke jalur chat utama (/v1/chat) adalah T1 (satu jalur runtime); belum dipasang pada path produksi.
- "Follow-up diperingkat, bukan mengambil seluruh chunk" adalah T5 (retrieval hibrid); SessionStore hanya menyimpan riwayat, ranking dilakukan retrieval.
- Tes restart mensimulasikan instance SessionStore baru pada DB yang sama (direstart secara logis), bukan restart proses OS sebenarnya.

## 7. Status
**LULUS**

## 8. Berkas hasil
- backend/app/context/session_store.py
- backend/app/context/schemas.py (field active_sop ditambahkan)
- tests/test_context_durable_t8.py (5 tes)
