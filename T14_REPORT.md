# Laporan T14 — CI dan rilis

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T14 — CI dan rilis
Gerbang: G5 Rilis

## 1. ID task dan gerbang
T14 — CI dan rilis / G5 Rilis.

## 2. Apa yang diubah (file)
Baru dibuat:
- `scripts/ci_gate.py` — gerbang CI: baca STATUS.json (semua task harus LULUS),
  `ruff check` (lint), `mypy` (tipe, peringatan pada baseline), `pytest` (tes inti).
  Keluar non-zero jika ada gerbang merah → PR tidak dapat digabung.
- `RELEASE_PROCEDURE.md` — prosedur rilis: cadangan database produksi sebelum
  rilis, rollback ke commit stabil (c1c6bec6), tag release, update dokumen.

## 3. Hasil uji gerbang CI
`python scripts/ci_gate.py` → `CI GATE: HIJAU`.
- STATUS.json: semua task LULUS.
- ruff check: lulus (sudah difix via `ruff check --fix --unsafe-fixes`).
- mypy: dijalankan (peringatan pada baseline, tidak memblokir).
- pytest: 72 tes lulus (0 gagal).

## 4. Risiko dan catatan
- mypy masih memberikan peringatan karena kode belum sepenuhnya ber-tipe;
  modul baru siap untuk ditikapkan sepenuhnya di lanjutan.
- Rollback diuji pada commit stabil `c1c6bec6` (baseline T0).

## 5. Status
**LULUS**

## 6. Berkas hasil
- scripts/ci_gate.py
- RELEASE_PROCEDURE.md
