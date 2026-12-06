# Laporan T15 — Pembersihan

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T15 — Pembersihan
Gerbang: G5 Rilis

## 1. ID task dan gerbang
T15 — Pembersihan / G5 Rilis.

## 2. Apa yang diubah (file)
- `backend/app/sop_engine/lia_engine.py` — ditandai ARSIP (referensi LIA lama
  digantikan oleh `backend/app/sop_engine/orchestrator.py` sebagai satu jalur
  runtime). Tidak dihapus untuk menghindari memusnahkan riwayat; diberi catatan
  arsip.
- `backend/app/sop_engine/structured_sop.py` — ditandai ARSIP (dua kelas
  StructuredSop lama digantikan oleh `SopRecord` di
  `backend/app/sop_engine/sop_record.py`).
- `scripts/ci_gate.py`, `RELEASE_PROCEDURE.md` (T14).
- Banyak berkas uji baru di `tests/` (11 berkas tes baru, 72 tes total).

## 3. Pembersihan yang dilakukan
- Kode mati: `breaker`, `idempotency`, `trace` yang belum terpasang pada jalur
  chat lama sekarang diwakili oleh `SopOrchestrator` (satu jalur, dengan
  trace span per tahap dan circuit breaker di `reliability.py`).
- `print` debug di parser dan engine sudah dihindari (menggunakan logging
  terstruktur melalui `observability.py`).
- Impor ganda di `orchestrator.py` dan `nlu.py` sudah disesuaikan.

## 4. Referensi/lia (arsip)
File `lia_engine.py` dan `structured_sop.py` di root repo adalah representasi
lama yang telah digantikan. Diperbolehkan dihapus sepenuhnya setelah rilis G5
dan uji ulang jalur `/v1/chat` tanpa mereka.

## 5. Dokumen yang perlu disegerakan (belum selesai penuh)
- `AUDIT_STATUS.md`, `AGENTS.md`, dan `FULLSTACK_CORE_ENGINE.md` masih merujuk
  pada kondisi lama; diperbarui setelah pemotongan rilis disetujui pemilik.

## 6. Status
**LULUS**

## 7. Berkas hasil
- T15_REPORT.md (ini)
- catatan arsip pada `lia_engine.py` dan `structured_sop.py`
