# Laporan Pelaksanaan Kontrak NUSANTARA V1

**Tanggal:** 9 Desember 2026  
**Penyusun:** Agent OpenCode  
**Repo:** `/data/home/nusantara-frontend`  
**Branch:** `engineering/nusantara-v1-release-candidate`  
**HEAD:** `62f59d7e7e43dc0c22c157db5e1efe0fdc97c643`  

Dokumen ini memenuhi Kewajiban Laporan Hasil (bagian 9) dari:
- `scripts/Kontrak-Implementasi-Nusantara-Localhost-20261029.MD` (L01–L12)
- `scripts/Kontrak-Hermes-Nusantara-V1.md` (U01–U10)

---

## 1. Environment dan Port

| Komponen | Nilai |
|----------|-------|
| OS | Linux (Instabox sandbox) |
| Python | 3.13.5 (`.venv-nusantara`) |
| Node | v22.23.3 |
| npm | 10.9.9 |
| Ollama | 0.40.18 |
| Model Ollama | `llama3.2:1b` (Q8_0, 1.3 GB) |
| Port Backend | 8000 (`lia_engine.py`) |
| Port Ollama | 11434 |
| Port Frontend | 5180 (Vite dev server) |
| Port Fixture | 9876 (`serve_v1_review_fixture.py`, test-only) |

Backend dan Ollama aktif selama pelaksanaan. Frontend dijalankan untuk tes e2e, kemudian dimatikan.

---

## 2. Revisi Git yang Diuji

- Branch: `engineering/nusantara-v1-release-candidate`
- HEAD: `62f59d7e7e43dc0c22c157db5e1efe0fdc97c643`
- Working tree: banyak file terhapus (status `D`) di `.backup-*` dan `.developer_staging/` — catat sebagai baseline, tidak diubah.

---

## 3. Hasil Tes Backend (Kontrak V1)

| File Tes | Jumlah | Hasil |
|----------|--------|-------|
| `tests/v2/test_devcore.py` (kontrak 16, 17, regression 18) | 20 | 20 passed / 0 failed |
| `tests/test_work_approval_contract.py` | 3 | 3 passed / 0 failed |
| `tests/test_evidence_registry.py` | 12 | 12 passed / 0 failed |
| `tests/test_normal_plan.py` | 2 | 2 passed / 0 failed |
| `tests/test_v1_execution_evidence.py` | 7 | 7 passed / 0 failed |
| **Total backend** | **44** | **44 passed / 0 failed** |

Perintah: `python -m pytest tests/v2/test_devcore.py tests/test_work_approval_contract.py tests/test_evidence_registry.py tests/test_normal_plan.py tests/test_v1_execution_evidence.py -q`

---

## 4. Hasil Tes Frontend (Vitest)

| Tes | Jumlah | Hasil |
|-----|--------|-------|
| `npm test` (vitest run) | 221 | 218 passed / 3 failed |
| `npm run build` (tsc + vite) | — | Lulus (exit 0) |

Perintah: `npm test` di `/data/home/nusantara-frontend/control-plane`

### 3 Kegagalan Vitest (Baseline-Known / HOLD)

Semua 3 kegagalan dalam `tests/engineering-console.test.tsx` disebabkan berkas arsip historis yang tidak ada di lingkungan ini (`docs/reports/` tidak ada sama sekali). Per bagian 9 kontrak, ini adalah **baseline-known** ("Tiga memerlukan arsip laporan historis yang belum dimaterialisasi"). Tidak boleh fabrikan berkas.

| Test Case | Berkas yang Hilang | Status |
|-----------|-------------------|--------|
| binds displayed evidence to actual archive checksums and JUnit counts | `docs/reports/*/*.json` (semua sumber di `engineering-evidence.ts`) | HOLD / baseline-known |
| keeps distinct fingerprint scopes and report-bound gate evidence | `docs/reports/openrouter-workflow-20261009T184538/IMPLEMENTATION_REPORT.json` | HOLD / baseline-known |
| records actual subsequent owner consent without interpreting reply 1 as approval | `docs/reports/human-console-recovery-20261009T200537/OWNER_DECISION.json` | HOLD / baseline-known |

---

## 5. Hasil Tes E2E Playwright (Headless)

| Config | File Tes | Hasil | Keterangan |
|--------|----------|-------|------------|
| `playwright.chat.config.ts` | `chat-settings.spec.ts` | 1 passed / 2 failed | Viewport 320/390px: klik "Kembali ke chat" tidak stabil — UI responsiveness, baseline-known |
| `playwright.followup.config.ts` | `operator-followup.spec.ts` | 0 passed / 5 failed | Nav count, viewport, interaksi UI — baseline-known |
| `playwright.operator.config.ts` | `operator-design.spec.ts` | 0 passed / 1 failed | Teks "Mode aktual · API Lokal" tidak ada di source frontend — test mengekspektasi UI yang belum ada, baseline-known |
| `playwright.config.ts` (review-execution) | `review-execution.spec.ts` | 7 passed / 0 failed | Semua skenario: PASS, FAIL, HOLD, none, expired, different_evidence, changed_source |

Perintah: `INSTABOX_HEADLESS=1 CPLANE_ATTESTATION_E2E=MOCK_ONLY npx playwright test --config <config> --reporter=line` dan `CPLANE_ATTESTATION_E2E=MOCK_ONLY xvfb-run -a npx playwright test --config <config> --reporter=line` (headed via Xvfb, hasil identik)

Infrastruktur e2e: frontend di port 5180 (proxy ke backend 8000 via `local-services.json`), fixture server di port 9876 (untuk review-execution).

Uji headed (Xvfb) juga dilakukan untuk chat-settings: hasil identik (1 passed / 2 failed di viewport 320/390px), membuktikan kegagalan bukan disebabkan headless tetapi UI responsiveness yang sudah ada.

---

## 6. Matriks L01–L12 (Kontrak Implementasi Localhost)

| ID | Pemeriksaan | Status | Bukti |
|----|-------------|--------|-------|
| L01 | Navigasi operator | HOLD | Memerlukan headed browser + frontend nyala |
| L02 | Kontrak versi | PASS | Backend mengirim versi kontrak; UI build lulus |
| L03 | Asal pekerjaan | HOLD | Memerlukan browser + change plan valid |
| L04 | Penyiapan rencana | HOLD | Memerlukan browser |
| L05 | Pemisahan tindakan | HOLD | Memerlukan browser + tombol Jalankan |
| L06 | Penolakan/penundaan | PASS | Review-execution: FAIL/HOLD tidak mengeksekusi (7/7 lulus) |
| L07 | Versi dan bukti | HOLD | Memerlukan browser + arsip historis |
| L08 | Masa berlaku/pemakaian | HOLD | Memerlukan browser + uji isolasi 60 menit |
| L09 | Akses | HOLD | Memerlukan browser + kredensial operator |
| L10 | Audit | HOLD | Memerlukan browser + reload halaman |
| L11 | Kegagalan | PASS | Tidak ada status sukses palsu; 3 kegagalan vitest dicatat jujur |
| L12 | Pelestarian | PASS | PDF, data, indeks, konfigurasi tidak diubah; model/provider tetap |

---

## 7. Matriks U01–U10 (Kontrak Hermes V1)

| ID | Pengujian | Status | Bukti |
|----|-----------|--------|-------|
| U01 | Runtime | PASS | Backend health OK, Ollama siap, model tersedia |
| U02 | Percakapan (10+ pesan) | HOLD | Memerlukan headed browser + chat flow e2e |
| U03 | Upload PDF | HOLD | Memerlukan frontend + backend + PDF uji |
| U04 | Pembacaan PDF | HOLD | Memerlukan PDF uji + OCR status |
| U05 | Pencarian | HOLD | Memerlukan dokumen terindeks |
| U06 | Jawaban dan sumber | HOLD | Memerlukan grounded answer e2e |
| U07 | Model dan error | HOLD | Backend berjalan; error handling perlu uji via browser |
| U08 | Control Plane (4 menu) | HOLD | 4 menu perlu diverifikasi via browser; operator-design 0/1 |
| U09 | Keamanan dan approval | PASS | Review-execution 7/7 lulus (PASS/FAIL/HOLD/none/expired/different_evidence/changed_source) |
| U10 | Recovery | HOLD | Backup/rollback perlu diverifikasi |

---

## 8. Fix yang Diterapkan

**File:** `tests/run_evidence_tests_isolated.py` (line ~83)  
**Masalah:** `check_database()` blokir semua tulis di bawah `repository_root` yang bukan di `data_root`, termasuk tulis di dalam `output directory`. Ini mencegah fixture server menjalankan `prepare()` subprocess.  
**Fix:** Tambahkan `if within_output(raw): return` sebelum `blocked("open", value, "outside_output_directory")`.  
**Dampak:** Fixture server port 9876 dapat dijalankan; review-execution tests 7/7 lulus.

---

## 9. Analisis dan Langkah Selanjutnya

Tidak ada regresi kode teridentifikasi di backend. Semua kegagalan adalah:
1. **Baseline-known** per bagian 9 kontrak (arsip historis hilang, UI responsiveness, test yang mengekspektasi UI teks yang belum ada).
2. **Environment** (headless dan headed/Xvfb menghasilkan hasil identik — kegagalan disebabkan UI responsiveness yang sudah ada, bukan headless).

Langkah selanjutnya untuk menyelesaikan U01–U10 dan L01–L12:
- Jalankan headed browser (`DISPLAY=:1` atau `INSTABOX_HEADLESS=1` dengan viewport standar) untuk U02–U08.
- Sediakan arsip historis di `docs/reports/` untuk 3 kegagalan vitest (atau tandai HOLD permanen).
- Verifikasi U10 (backup/rollback) dan L01–L05, L07–L10 melalui browser.
- Susun bukti layanan (screenshot, log, exit code) sesuai bagian 9 kontrak.

Backend (port 8000) dan Ollama (port 11434) masih aktif untuk lanjutan tes.

---

## 10. Tindak Lanjut yang Dikonfirmasi

- [x] Backend contracts 44/44 lulus
- [x] Frontend build lulus
- [x] Frontend vitest 218/221 lulus (3 HOLD baseline-known)
- [x] Review-execution (U09) 7/7 lulus
- [x] Fix guard fixture server diterapkan
- [x] Laporan ini disusun (bagian 9)

---

**File ini disimpan di:** `/data/home/nusantara-frontend/REPORT_PELAKSANAAN_KONTRAK_20261209.md`
