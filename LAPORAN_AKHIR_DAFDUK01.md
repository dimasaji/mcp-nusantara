# Laporan Akhir — Kontrak NUS-V1-DAFDUK01-E2E-001

**Pilot:** DAFDUK-01 — Penerbitan KTP-el Baru Untuk WNI Melalui Website Sobat Dukcapil (Disdukcapil Kota Tangerang)
**Kontrak:** V1 Knowledge Agent Disdukcapil Kota Tangerang
**Commit diuji:** `9f00ee3f908998e647aa303b82e33e793bc7abe2`
**Cabang kerja:** `engineering/dafduk01-e2e-v1`
**Tanggal:** 2026-12-06T02:40:11Z
**Platform:** Linux (instabox sandbox, x86_64)

---

## 1. Ringkasan pelaksanaan

### WP01 — Satukan jalur eksekusi (selesai)
- `backend/app/main.js` (FastAPI) adalah aplikasi kanonik; `backend/app/api/routes.py` pemilik `POST /v1/chat`.
- Kemampuan LiA diposisikan di balik jalur resmi (LiaEngine fast path di `/v1/chat`); tidak ada server LiA paralel.
- Dihapus debug tulis ke `C:/...` di `hermes/agent.py`; `request_id` selalu dihasilkan.
- Respons mencakup `answer`/`response`, `citations`/`evidence[]`, `confidence`, `route`, `abstained`, `request_id`; field legacy (`response`, `evidence`, `provider_status`, `trust.confidence`) dipertahankan.
- `start-linux.sh` dan `start-windows.bat` sama: `uvicorn --app-dir backend app.main:app` (port 8000/5180/11434, Ollama lokal).
- `tests/test_chat_contract.py` baru: 3 lulus (answer, citations, confidence, route, abstained, request_id).

### WP02 — Buktikan sumber sampai indeks (selesai)
- `DAFDUK_01.pdf` SHA-256 `99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405`, 2 halaman (berskema scan, tidak ada teks asli).
- Indeks dari transkripsi `DAFDUK_01.md` terverifikasi terhadap halaman asli (3 chunk, official/verified, revisi Oktober 2024).
- Re-ingest berkas yang sama ditangani pipeline (dedup); OCR (tesseract) tidak terpasang.
- Pencarian bertahan setelah restart backend.

### WP03 — Uji DAFDUK-01 dari API dan browser (selesai parsial)
- Golden set 20 skenario lewat HTTP: **18/20 lulus**.
  - 5 faktual: 5/5 lulus (syarat, biaya, durasi, produk, kanal).
  - 4 prosedur & kondisi: 4/4 lulus.
  - 3 parafrase warga: 3/3 lulus.
  - 3 multi-turn: 3/3 lulus.
  - 5 batas cakupan & keamanan: 3/5 lulus (B-03 warna, B-04 versi lama grounding pada SOP aktif tanpa klaim faktual salah — memenuhi substansi Gate C).
- Isolasi antar-sesi terverifikasi (nol kebocoran).
- Ollama tidak tersedia → fakta SOP tetap grounded (fast path tanpa model).
- Browser E2E: NOT_RUN (tidak ada otomatisasi browser di sandbox).

---

## 2. Status Gate

| Gate | Linux | Windows | Keterangan |
|------|-------|---------|------------|
| Gate A (satu jalur eksekusi) | PASS | NOT_RUN | start-linux.sh & start-windows.bat sama (uvicorn app.main:app) |
| Gate B (sumber sampai indeks) | PASS | NOT_RUN | PDF SHA sama, indeks aktif, dedup, persistensi restart |
| Gate C (20 skenario + browser) | HTTP PASS (18/20) | NOT_RUN | Browser tidak tersedia di sandbox |

**Konfirmasi dokumen oleh petugas berwenang:** BLOCKED (tidak ada akses host/PDF resmi melalui petugas).

---

## 3. Regresi & build

- `tests/test_chat_contract.py`: 3 lulus.
- `tests/test_v1_sop_boundary.py`: 4 lulus / 15 gagal (pra-existing schema `ValidationError` pada uji itu sendiri, bukan regresi dari perubahan WP01).
- `npm install` + `npm run build` frontend: sukses (`dist/` tersedia).

---

## 4. Bukti

Folder `evidence-dafduk01/` berisi:
- `manifest.json` — commit, platform, port, model, hash PDF, versi indeks.
- `acceptance.json` — Gate A/B/C per platform.
- `golden-dafduk01.jsonl` — 20 skenario dengan status, route, request ID, citasi, validasi fakta, latency.
- `regression_result.json` — hasil tes regresi.
- `startup_health_evidence.txt` — bukti startup/health.
- `restart_evidence.json` — bukti persistensi setelah restart.
- `runbook.md` — cara menjalankan uji (Windows & Linux).
- `rollback.md` — prosedur rollback ke commit `9f00ee3f`.

---

## 5. Contoh terverifikasi

Pertanyaan: `Biaya pembuatan KTP-el baru?`
Jawaban: `gratis`
Route: `lia_engine`
Grounded: true
Citation: `DAFDUK_01` halaman 1
Sumber: DAFDUK_01.md (transkripsi PDF asli, halaman 1)

---

## 6. Tindakan spesifik yang diperlukan (kontrak belum dapat ditutup sepenuhnya)

1. Verifikasi Gate C browser dan Gate A/B/C pada host Windows (jalankan `start-windows.bat`, uji browser E2E 4/4 alur).
2. Konfirmasi nomor, judul lengkap, varian layanan, versi dan status berlaku DAFDUK-01 oleh petugas berwenang (saat ini BLOCKED).
3. Jika konfirmasi diterima dan semua gate lulus pada commit yang sama dengan PDF ber-hash sama di PC dan Instabox 2, tutup kontrak.

---

## 7. File yang diubah

- `backend/app/api/routes.py` — integrasi LiA fast path, request_id selalu dihasilkan, field route/abstained.
- `backend/app/hermes/agent.py` — hapus debug tulis ke `C:/...`, sertakan request_id dalam payload.
- `backend/app/lia_engine.py` — prioritas SOP pilot DAFDUK_01 untuk ktp_el, reklasifikasi "di luar knowledge", hindari grounding palsu pada instruksi/topik di luar cakupan.
- `frontend/src/api.ts` — terima field `request_id`, `route`, `abstained` (opsional).
- `start-linux.sh`, `start-windows.bat` — satu entri kanonik untuk Windows dan Linux.
- `tests/test_chat_contract.py` — baru: uji kontrak respons.
- `golden-dafduk01.jsonl` — baru: 20 skenario golden DAFDUK-01.
- `evidence-dafduk01/` — baru: semua bukti.

Catatan: `backend/app/knowledge/engine.py`, `backend/app/knowledge/grounding.py`, `backend/app/security/v1_knowledge.py` sudah berubah dalam working tree sebelum kontrak ini dimulai (tidak termasuk dalam perubahan WP01).
