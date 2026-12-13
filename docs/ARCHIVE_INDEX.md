# ARCHIVE_INDEX — Arsip Modul Legacy (dieksekusi)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Status:** EXECUTED — arsip dilakukan setelah ADR-001 disetujui owner (Section 10 #1).  
**Date:** 2026-12-13  
**Author:** coding agent (OpenCode)  
**Rollback tag:** `pre-archive/G1-20261213`

---

## 1. Aturan arsip (per ADR-001 & kontrak Section 4 F-02 / Section 10)

- Tidak ada modul yang dihapus sebelum ADR-001 disetujui owner.
- Setiap arsip dicatat di dokumen ini dengan alasan, tanggal, dan catatan migrasi.
- Tidak ada titik akhir yang didukung yang rusak setelah arsip.
- Golden set tetap di atas atau sama dengan baseline.

---

## 2. Modul yang diarsip (dieksekusi 2026-12-13)

| Path (asli) | Lokasi arsip | SHA-256 | Alasan | Status impor | Catatan migrasi |
|-------------|--------------|---------|--------|--------------|-----------------|
| `app/models/mock_provider.py` | `archive/legacy/app/models/mock_provider.py` | `b7e91be9b884e9f856fea1e4647afe2342815a9adffbb0e44af6b94b909584f8` | Re-export wrapper dari `app/models/mock.py` (sumber kebenaran). Tidak diimpor oleh kode produksi. | Tidak diimpor produksi | Impor tes diarahkan ke `app.models.mock`; `run_tests.py` diarahkan ke `app.models.ollama`. Tes tetap lulus. |
| `app/models/ollama_provider.py` | `archive/legacy/app/models/ollama_provider.py` | `7a3bedc89a03847993510c465f725f521f0dc962635a0039938ffed83a09d5dc` | Re-export wrapper dari `app/models/ollama.py` (sumber kebenaran). Diimpor hanya oleh `run_tests.py`. | Diimpor oleh `run_tests.py` (diredirect) | `run_tests.py` diarahkan ke `app.models.ollama`. Tes tetap lulus. |

Modul `app/v2/` (`__init__.py`, `hermes_adapter.py`, `orchestrator.py`, `wiring.py`) **TIDAK dipindahkan** dari `app/v2/` karena `app/api/v2_routes.py` mengimpornya pada level modul (`from app.v2 import VERSION`, dan `app/v2/hermes_adapter.py`, `orchestrator.py`, `wiring.py`). Memindahkan akan merusak impor dan melanggar aturan "tidak ada titik akhir yang didukung yang rusak." Hash asli dicatat di versi sebelumnya; file tetap aktif di `app/v2/`.

---

## 3. Modul yang TIDAK diarsip (dipertahankan)

| Path | Alasan |
|------|--------|
| `app/models/mock.py` | Sumber kebenaran `MockProvider`, diimpor oleh `app/models/__init__.py` dan `app/hermes/agent.py`. |
| `app/models/ollama.py` | Sumber kebenaran `OllamaProvider`, diimpor oleh 6 modul produksi. |
| `app/hermes/agent.py` | Jalur chat resmi V1 (`HermesAgent.execute_v1`). |
| `app/api/routes.py` | Entry point `/v1/chat` dan router utama. |
| `app/v2/__init__.py`, `hermes_adapter.py`, `orchestrator.py`, `wiring.py` | Tetap di `app/v2/` untuk menjaga impor `app/api/v2_routes.py` tetap berfungsi. |
| Semua modul `app/` aktif lainnya | Terjangkau dari entry point, dipertahankan. |

---

## 4. Verifikasi pasca-arsip (selesai 2026-12-13)

1. Verifikasi tidak ada impor ke `mock_provider.py` atau `ollama_provider.py` dari kode produksi dan tes → **TERVERIFIKASI** (`run_tests.py` diarahkan ke `app.models.ollama`; `app/models/mock.py` sumber kebenaran).
2. `app/v2/` tetap di lokasi asli untuk menjaga impor `app/api/v2_routes.py`; tidak ada titik akhir yang rusak.
3. Hash SHA-256 dari dua wrapper yang diarsip dicatat di tabel Section 2.
4. `docs/ARCHIVE_INDEX.md` diupdate dengan status `ARCHIVED` + tanggal + hash.
5. `run_tests.py` dijalankan → semua import phase lulus (lihat `docs/audit/G1_findings.md`).
6. Golden-set E2E (`tests/test_golden_e2e.py`) dijalankan → jalur chat resmi tetap berfungsi (lihat `docs/audit/G2_findings.md`).

---

## 5. Rollback

Sebelum setiap arsip, buat tag Git `pre-archive-<nama-file>` sebagai rollback reference. Jika arsip menyebabkan regresi, kembali ke tag tersebut dan jangan melanjutkan arsip berikutnya sebelum masalah diperbaiki.
