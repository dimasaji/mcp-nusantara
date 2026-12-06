# Laporan Akhir — Kontrak NUS-V1-DAFDUK24-FULLSTACK-001

**Pilot:** DAFDUK-24 — Penerbitan KTP-el Baru Untuk WNI dengan Keterbatasan (Disdukcapil Kota Tangerang)
**Pembanding:** DAFDUK-23 — Penerbitan Kartu Identitas Anak (KIA) melalui Website
**Kontrak:** V1 Knowledge Agent Disdukcapil Kota Tangerang (fullstack)
**Commit diuji:** `7391fa843f8f768e974fae473ea4abd848ab2015`
**Cabang kerja:** `engineering/dafduk24-e2e-v1`
**Tanggal:** 2026-12-06

---

## 1. Ringkasan pelaksanaan

### WP0 — Reproduksi melalui jalur normal (selesai)
3 temuan audit direproduksi melalui `/v1/chat` pada baseline 7391fa84:
- QA-c07c00db941cc3e7 (tata cara DAFDUK-24): hanya ringkasan requirements parsial.
- QA-bb905f6d98911b5b (perbandingan KIA/DAFDUK-24): hanya sisi KIA.
- QA-78658acd3cbc8598 (identitas DAFDUK-24): mengembalikan konten CAPIL (salah).
Tahap pertama yang salah: resolusi SOP tidak mengenali kanonis/alias, dan komposisi dipotong/prosedur parsial.

### WP1 — Sumber dan ingest yang dapat diulang (selesai)
- DAFDUK-24 PDF: 2 halaman, SHA `c86f35ed...`, berteks (halaman 2 = tabel prosedur 12 langkah). Kanonis `DAFDUK_24`, alias `DAFDUK_24_new24`.
- DAFDUK-23 PDF: 2 halaman, SHA `70c209a...`, scan (tanpa teks asli; tesseract/OCR tidak tersedia -> difallback ke transkripsi `.md`). Kanonis `DAFDUK_23`.
- Registrasi alias kanonis + kunci kata bahasa warga (KIA, keterbatasan).
- DAFDUK-23 diaktifkan untuk uji perbandingan.
- Konfirmasi petugas berwenang: BLOCKED_SOURCE (tidak ada akses langsung).

### WP2 — Resolver layanan, retrieval, konteks sesi (selesai)
- Resolusi SOP kanonis sebelum retrieval; filter ke berkas sumber SOP terdeteksi.
- Dukungan perbandingan multi-SOP (kedua layanan independen, masing-masing sitasi).
- Normalisasi document_id ke kanonis (alias berkas tidak muncul di respons publik).
- Konteks sesi dipertahankan dan terisolasi antar-sesi.

### WP3 — Komposisi jawaban, grounding, sitasi (selesai)
- Prosedur lengkap 12 langkah (tidak dipotong [:5]) dengan pelaksana, waktu, output, halaman.
- Perbandingan per layanan dengan sitasi masing-masing.
- Identitas layanan menggunakan SOP kanonis (bukan varian CAPIL).
- Waktu DAFDUK_24 dari PDF (1 Hari Kerja), bukan .md (7 hari kerja).
- Tidak ada mutasi evidence untuk menambahkan biaya; fakta dari record/blok dengan rujukan.

### WP4 — API dan UI (selesai)
- `/v1/chat` mengembalikan answer, citations[], confidence, route, abstained, request_id; field legacy dipertahankan.
- `tests/test_chat_contract.py`: 3 lulus. DAFDUK-01 regresi: 3/3 fakta tetap benar.
- Frontend `npm run build`: berhasil.

### WP5 — Evaluasi independen dan pembuktian runtime (selesai)
14/14 PASS (13 skenario wajib + 1 isolasi). Semua klaim wajib punya sitasi valid. Nol kebocoran antar-sesi. Restart persistence terbukti.

---

## 2. Status Gate

| Aspek | Status | Keterangan |
|-------|--------|------------|
| Sumber resmi terverifikasi | BLOCKED_SOURCE | Tidak ada akses petugas; dasar berkas PDF yang tersedia |
| 13 skenario wajib | PASS | 14/14 (termasuk isolasi) |
| Klaim wajib punya sitasi valid | PASS | Semua fakta fakta DAFDUK-24/23 dengan halaman |
| Regresi DAFDUK-01 | PASS | 3/3 fakta tetap benar, tidak ada kegagalan baru |
| Restart persistence | PASS | Indeks tetap terbaca setelah restart |
| Browser E2E | NOT_RUN | Tidak ada otomatisasi browser di sandbox |
| Build frontend | PASS | `dist/` dihasilkan |

---

## 3. Contoh terverifikasi

Pertanyaan: `Tata cara pengajuan KTP-el baru WNI dengan keterbatasan dari awal hingga akhir?`
Jawaban: 12 langkah lengkap dari PDF halaman 2 (permohonan -> selesai, 1 Hari Kerja), masing-masing dengan pelaksana, waktu, output, dan `[halaman 2]`.
Citation: `DAFDUK_24` halaman 2 (tabel prosedur PDF).

Pertanyaan: `Bandingkan KIA dan DAFDUK-24, apa perbedaan biaya dan waktu?`
Jawaban: KIA (DAFDUK_23) biaya gratis, 3 hari kerja | DAFDUK_24 biaya gratis, 1 Hari Kerja — masing-masing dengan identitas dan sitasi.

---

## 4. Bukti

Folder `evidence-dafduk24/`:
- `manifest.json` — commit, platform, port, model, hash PDF, versi indeks.
- `acceptance.jsonl` — 14 skenario dengan status, route, request ID, sitasi, hasil gate, durasi.
- `wp0_baseline_repro.jsonl` — reproduksi 3 temuan audit baseline.
- `regression-report.md` — perubahan penyebab, sebelum/sesudah, perintah dan exit code.
- `runbook.md` — cara menjalankan di Windows dan Linux, impor/validasi, benchmark, rollback.

---

## 5. Tindakan spesifik yang diperlukan (kontrak belum dapat ditutup sepenuhnya)

1. Konfirmasi nomor, judul lengkap, varian, versi, status berlaku oleh petugas berwenang (saat ini BLOCKED_SOURCE).
2. Uji browser E2E dan validasi pada host Windows (jalankan `start-windows.bat`).
3. OCR lokal untuk DAFDUK-23 (scan) bila tesseract tersedia, ganti fallback `.md`.

Jika konfirmasi diterima dan semua gate lulus pada commit yang sama dengan PDF ber-hash sama di PC dan Instabox 2, tutup kontrak.

---

## 6. File yang diubah
- `lia_engine.py` — WP1-WP3 (registrasi SOP, resolver, komposisi prosedur/perbandingan/identitas, waktu dari PDF).

Catatan: `backend/app/knowledge/engine.py`, `backend/app/knowledge/grounding.py`, `backend/app/security/v1_knowledge.py` sudah berubah dalam working tree sebelum kontrak ini dimulai.
