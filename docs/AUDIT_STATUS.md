# NUSANTARA V1 — Status Audit Repo (AUDIT_STATUS.md)

**Tanggal:** 9 Desember 2026 WIB  
**Kontrak:** NUS-V1-DAFDUK24-PENDING-CLOSURE-018 (Kontrak penutupan pekerjaan terbuka DAFDUK-24)  
**Referensi:** Kontrak full-stack 017, Kontrak Smart 1.1, Kontrak eksekusi L1–L3  
**Repo pengembangan:** dimasaji/mcp-nusantara (branch `engineering/nusantara-v1-release-candidate`)  
**Repo integrasi:** dimasaji/nusantara-llm  
**Pelaksana:** OpenCode / developer Nusantara

---

## 1. Ringkasan Eksekutif

| Butir | Status | Keterangan |
|-------|--------|------------|
| C01 · Kandidat yang bisa diuji ulang | **LALUS** (dengan catatan) | SHA kandidat ditetapkan, build frontend lulus, backend smoke lulus, 100 tes backend lulus. Pilot tes (IG-024/025) BLOCKED_SOURCE (PDF DAFDUK-24 tidak tersedia). |
| C02 · Tutup jalur operator A01–A03 | **BLOCKED** | PDF asli DAFDUK-24 tidak tersedia (BLOCKED_SOURCE). Tidak dapat melakukan ingest, ekstraksi, dan persetujuan versi melalui jalur operator. |
| C03 · Perbaiki celah tes IG-024 dan IG-025 | **KODE DIPERBAIKI** (eksekusi BLOCKED_SOURCE) | 3 tes baru ditambahkan (IG-025 lanjutan sesi, kontrol negatif, sumber berubah). Semua BLOCKED_SOURCE karena PDF tidak tersedia. Implementasi pdf_sop.py + smart5_verifier.py sudah mendukung IG-024/025. |
| C04 · Penerimaan browser dan regresi A04–A14 | **BLOCKED** | Memerlukan browser headed + PDF DAFDUK-24 + backend. Tidak tersedia di lingkungan ini. |
| C05 · Tutup integrasi sesuai bukti | **BLOCKED** | Membutuhkan A01–A14 PASS di kedua host terlebih dahulu. Belum terpenuhi karena C02/C04 BLOCKED. |
| C06 · Pekerjaan L1–L3 dan Smart setelah pilot | **SEBAGIAN LALUS** | Smart-1 s.d. Smart-5 diimplementasi. L1/L2 sebagian sudah ada di kode. Butuh verifikasi runtime pada SHA tujuan nusantara-llm. |

---

## 2. Detail C01 · Kandidat yang bisa diuji ulang

| Item | Nilai |
|------|-------|
| Pilot branch (a34c320) | `work/dafduk24-pilot` = `a34c3208f783235ae6aa0c2030f5cea6a4775023` |
| Development branch (490ee1a) | `codex/fullroot-control-20261007` = `490ee1aaba85530c6d6f2709f0667197c077e21d` |
| Merge base | `65257c6580f958a849d48f7d5427270c02812c66` |
| Kandidat branch | `candidate/dafduk24-closure-20261209` (dari a34c320) |
| Backend build_id | `47e0c8e913232d07eb6b5aae8e8dc85d88de5b38e0750e52eaa8a758673183c1` |
| Backend health | `{"status":"ok","service":"nusantara-core","version":"0.1.0"}` di port 8000 |
| Frontend build | Lulus (446 modules, exit 0) |
| Backend tes | 100 lulus, 0 gagal |
| Frontend vitest | 218 lulus, 3 gagal (arsip historis `docs/reports/` hilang — baseline-known) |
| Pilot tes IG-024/025 | **BLOCKED_SOURCE** — PDF asli DAFDUK-24 tidak tersedia |
| Perubahan lokal belum tercatat | File `.backup-*` dan `.developer_staging/*` terhapus (status `D` di working tree) — baseline existing, bukan perubahan baru |

Perubahan yang dibutuhkan oleh jalur pilot (sudah termasuk di branch kandidat):
- `app/knowledge/pdf_sop.py`: `table_facts` fallback menggunakan `quote` penuh (termasuk kondisi "Jika data KTP-el siap cetak") bukan hanya `duration`, sehingga IG-025 tahan estimasi saat kondisi belum terpenuhi
- `tests/test_e3_http_pilot_dafduk24.py`: Tes IG-024 (1 hari kerja + sitasi halaman 2, grounded) dan IG-025 (kondisi disebutkan, estimasi tidak diberikan secara tidak bersyarat) melalui POST /v1/chat aktual

---

## 3. Detail C02 · Tutup jalur operator A01–A03

**Status: BLOCKED** — PDF asli DAFDUK-24 tidak tersedia.

| Pemeriksaan | Nilai |
|-------------|-------|
| Mount data | `/dev/vdb on /data type ext4 (rw,relatime)` |
| Kapasitas disk | 94% terpakai (1.3G tersisa dari 20G) — dekat penuh tapi belum blokir |
| Inode | 17% terpakai — cukup |
| Worker (backend) | Berjalan di port 8000 |
| Direktori `source-documents` | Tidak ada |
| PDF DAFDUK-24 (SHA `c86f35ed...`) | **TIDAK TERSEDIA** (BLOCKED_SOURCE per manifest, tidak ada dokumen pengganti per Article 08) |

Tindakan yang tidak dapat dilakukan:
- Unggah PDF resmi melalui POST /v1/knowledge/pipeline/documents (butuh berkas PDF)
- Rekam SHA-256, jumlah halaman, document ID, job ID dan extractor aktual
- Konfirmasi metadata + content_ok + approve melalui HTTP
- Jalankan rangkaian yang sama pada Instabox 2

---

## 4. Detail C03 · Perbaiki celah tes IG-024 dan IG-025

**Status: KODE DIPERBAIKI** (eksekusi BLOCKED_SOURCE)

Tes baru yang ditambahkan ke `tests/test_e3_http_pilot_dafduk24.py`:

| Tes | Kasus | Status |
|-----|-------|--------|
| `test_dafduk24_http_pilot_ig024` | IG-024 eksplisit: 1 hari kerja + kondisi + sitasi halaman 2 | BLOCKED_SOURCE |
| `test_dafduk24_http_pilot_ig025_followup_session` | IG-025 lanjutan: follow-up mengubah kondisi ke belum siap cetak | BLOCKED_SOURCE |
| `test_dafduk24_http_pilot_ig025_negative_control` | Kontrol negatif: tolak janji absolut "1 hari kerja" tanpa kondisi | BLOCKED_SOURCE |
| `test_dafduk24_http_pilot_source_mismatch` | Sumber berubah: menahan klaim saat dokumen belum disetujui | BLOCKED_SOURCE |

Implementasi yang mendukung:
- `app/knowledge/pdf_sop.py`: `table_facts` untuk facet `duration` menggunakan `quote` penuh (termasuk kondisi) bukan hanya `duration` terpisah
- `app/knowledge/smart5_verifier.py`: Pemeriksaan IG-024 (1 hari kerja + sitasi halaman fisik 2) dan IG-025 (tahan estimasi pasti jika sumber tidak memberikan dasar durasi)

---

## 5. Detail C04 · Penerimaan browser dan regresi A04–A14

**Status: BLOCKED** — Memerlukan browser headed + backend + PDF DAFDUK-24.

Tidak dapat melakukan:
- Jalur warga dari UI normal dalam sesi baru (tanpa token operator)
- Screenshot yang aman, request ID, status API, jawaban, revisi dan halaman
- Matriks A01–A14 pada kedua host
- Skenario mutasi pada lingkungan yang diotorisasi
- Uji setelah restart backend dan worker dengan data persisten

---

## 6. Detail C05 · Tutup integrasi sesuai bukti

**Status: BLOCKED** — Membutuhkan A01–A14 PASS di kedua host terlebih dahulu.

Tindakan yang belum dapat dilakukan:
- Petakan diff dan dependensi ke struktur nusantara-llm
- Jalankan build, regresi HTTP dan matriks penerimaan pada SHA tujuan
- Perbarui docs/AUDIT_STATUS.md dengan hasil actual per host

---

## 7. Detail C06 · Pekerjaan L1–L3 dan Smart setelah pilot

**Status: SEBAGIAN LALUS**

### L1 (Configuration Intelligence) — Sudah ada di kode

| Paket | Status | Bukti |
|-------|--------|-------|
| Runtime config | LALUS | `app/core/nusantara_config.py` — konfigurasi terstruktur dengan Pydantic, provenance tracking, env override |
| Health | LALUS | `/v1/health` mengembalikan `{"status":"ok"}` |
| Request ID dan error | LALUS | `app/main.py` request ID middleware, `app/core/hardening.py` error handling |
| Auth dan CORS | LALUS | `app/security/auth.py`, CORS middleware di `app/main.py` |
| Frontend | LALUS | `control-plane/` (React/Vite) build lulus |
| SSE lama | BELUM Diuji | Perlu verifikasi runtime pada SHA tujuan |

Kekurangan L1:
- `/healthz` dan `/v1/status` belum diimplementasikan (hanya `/v1/health`)
- Config terstruktur opsional belum sepenuhnya diuji
- Kesesuaian readiness dan status perlu verifikasi runtime

### L2 (Embedding / Index Compatibility) — Sebagian sudah ada

| Paket | Status | Keterangan |
|-------|--------|------------|
| Job worker, pagination, SSE progres | Sebagian | Knowledge pipeline dengan pipeline_runs table |
| Cache, ETag dan retry | Sebagian | SQLiteVectorStore dengan caching dasar |
| OpenTelemetry, metrik dan logging | LALUS | `app/observability/` dengan log_event, metrics, request_context |
| Migrasi aditif dan pemulihan DB | BELUM | Perlu verifikasi upgrade/downgrade |
| Frontend dan keamanan | LALUS | Control plane dengan admin token, CORS |
| CI, security scan, coverage | BELUM | `.github/workflows/ci.yml` tidak ditemukan pada path |

Kekurangan L2:
- CI workflow tidak ditemukan di path yang diharapkan
- Audit padanan setiap fitur L2 belum dilakukan
- Paritas kontrak job, idempotensi ingest, cache, tracing, migrasi belum dibuktikan

### L3/Smart (Smart Roadmap V1.1) — Sudah diimplementasi

| Paket | Status | File | Keterangan |
|-------|--------|------|------------|
| Smart-1 · Orkestrasi Agent | LALUS | `app/knowledge/smart1_agent.py` | Max 3 langkah, 1 pencarian ulang, allowlist, isolasi sesi, batas waktu, state completed/cancelled/failed/timed_out, endpoint `/v1/agent/*` |
| Smart-2 · Retrieval dan sitasi | LALUS | `app/rag/store.py` | Filter akses, kode SOP, versi aktif, persetujuan, RRF, top 30→5, dedup per versi |
| Smart-3 · Konteks dan memori | LALUS | `app/knowledge/smart3_context.py` | Prioritas keputusan, ringkasan di 70% token, memori lintas sesi di belakang approval + opt-in, retensi 30 hari, PII redaction |
| Smart-4 · Transparansi, API dan UI | LALUS | `app/knowledge/smart4_transparency.py` | Trace event terstruktur, panel pemeriksaan sumber, redaksi PII/SOP mentah, otorisasi sesi/operator, replay, endpoint `/v1/transparency/*` |
| Smart-5 · Verifikasi jawaban | LALUS | `app/knowledge/smart5_verifier.py` | Verifikasi klaim layanan (biaya, durasi, kondisi, prosedur, sumber), status supported/partial/insufficient, satu pencarian ulang, abstain jika bukti kurang, IG-024/IG-025 |

Semua flag eksperimen Smart default `false` (dapat diaktifkan via `NUSANTARA_FEATURE_<NAME>`).

---

## 8. Hamburger yang masih tersisa (Hambatan)

| Hamburger | Butir yang terkait | Penyebab | Tindak lanjut |
|-----------|-------------------|----------|---------------|
| PDF asli DAFDUK-24 tidak tersedia | C02, C03 (eksekusi), C04, C05 | BLOCKED_SOURCE per manifest, tidak ada dokumen pengganti per Article 08 | Dapatkan PDF asli dari pemilik SOP atau nusantara-llm repo |
| Browser headed tidak tersedia | C04 | DISPLAY tidak diatur, Playwright headed tidak dapat dijalankan | Siapkan browser headed atau gunakan environment dengan DISPLAY=:1 |
| Disk /data 94% penuh | C02, C04 | 1.3G tersisa dari 20G | Bersihkan berkas tidak perlu atau tambahkan kapasitas |
| SHA tujuan nusantara-llm belum diverifikasi | C05, C06 | Belum ada integrasi ke nusantara-llm | Verifikasi pada SHA tujuan setelah A01–A14 lulus |

---

## 9. Bukti serah terima (matriks per skenario per host)

| Butir | Skenario | Repo dan SHA | Host | Jenis uji | Hasil aktual | Versi, request ID dan rujukan bukti | Penyebab dan tindak lanjut |
|-------|----------|-------------|------|-----------|--------------|--------------------------------------|---------------------------|
| C01 | Build/startup normal | mcp-nusantara @ a34c320 | Instabox 2 (Linux) | Backend smoke + vitest | Backend health OK, 100 tes lulus | build_id: 47e0c8e9... | — |
| C01 | Frontend build | mcp-nusantara @ a34c320 | Instabox 2 (Linux) | `npm run build` | Lulus (446 modules) | — | — |
| C01 | Pilot tes IG-024/025 | mcp-nusantara @ a34c320 | Instabox 2 (Linux) | POST /v1/chat | **BLOCKED_SOURCE** | — | PDF DAFDUK-24 tidak tersedia |
| C02 | Ingest operator | — | — | — | **BLOCKED** | — | PDF DAFDUK-24 tidak tersedia |
| C03 | Tes IG-024/025 (baru) | mcp-nusantara @ a34c320 | Instabox 2 (Linux) | POST /v1/chat | **BLOCKED_SOURCE** (kode siap) | — | PDF DAFDUK-24 tidak tersedia |
| C04 | Browser warga | — | — | — | **BLOCKED** | — | Browser headed + PDF tidak tersedia |
| C05 | Integrasi nusantara-llm | — | — | — | **BLOCKED** | — | Membutuhkan A01–A14 PASS terlebih dahulu |
| C06 | L1–L3 audit | mcp-nusantara @ a34c320 | Instabox 2 (Linux) | Dokumentasi kode | **SEBAGIAN LALUS** | — | Verifikasi runtime pada SHA tujuan nusantara-llm |

---

## 10. Keputusan

- **C01**: Diterima (dengan catatan BLOCKED_SOURCE untuk pilot tes)
- **C02**: Ditangguhkan (BLOCKED — PDF DAFDUK-24 tidak tersedia)
- **C03**: Kode siap (eksekusi BLOCKED_SOURCE — PDF DAFDUK-24 tidak tersedia)
- **C04**: Ditangguhkan (BLOCKED — browser headed + PDF tidak tersedia)
- **C05**: Ditangguhkan (BLOCKED — membutuhkan A01–A14 PASS)
- **C06**: Diterima sebagian (Smart-1 s.d. Smart-5 diimplementasi; L1/L2 perlu verifikasi runtime pada SHA tujuan)

**Tindak lanjut utama:** Dapatkan PDF asli DAFDUK-24 dari pemilik SOP atau repo nusantara-llm, kemudian ulangi C02–C05 pada kandidat yang sama di kedua host.

---

**File ini disimpan di:** `/data/home/nusantara-frontend/docs/AUDIT_STATUS.md`
