# Laporan Akhir — Kontrak NUS-V1-DAFDUK24-CLOSURE-002

**Pilot:** DAFDUK-24 — Penerbitan KTP-el Baru Untuk WNI dengan Keterbatasan (Disdukcapil Kota Tangerang)
**Pembanding:** DAFDUK-23 — Penerbitan Kartu Identitas Anak (KIA) melalui Website
**Regresi:** DAFDUK-01 — Penerbitan KTP-el Baru Untuk WNI Melalui Website Sobat Dukcapil
**Kontrak:** V1 Knowledge Agent Disdukcapil Kota Tangerang (penutupan pilot / closure)
**Commit diuji:** `bf214e54bc35fcf39eed00f7993bd71d4f3beff5`
**Cabang kerja:** `engineering/dafduk24-closure-v1`
**Tanggal:** 2026-12-06

---

## 1. Ringkasan pelaksanaan

### WP0 — Reproduksi dan kontrak regresi (selesai)
Hasil asli 14 skenario disimpan sebagai bukti historis (`wp0_replay.jsonl`).
Dari baseline bersih bf214e54, dijalankan HTTP untuk S-01, S-05, S-06, S-07 dan
tambahan identitas KIA murni, ID DAFDUK_240 (tidak cocok), serta nama layanan WNI
yang ambigu. Catat request_id, route, SOP yang dipilih, klaim dan sitasi. Hasil
replay dipisahkan dari bukti lama.

### WP1 — Sumber, ingest dan versioning (selesai)
- DAFDUK-24 PDF: 2 halaman, SHA `c86f35ed...`, berteks (halaman 2 = tabel prosedur
  12 langkah). Kanonis `DAFDUK_24`, alias `DAFDUK_24_new24`.
- DAFDUK-23 PDF: 2 halaman, SHA `70c209a...`, scan (tanpa teks asli; tesseract/OCR
  tidak tersedia, difallback ke transkripsi `.md`). Kanonis `DAFDUK_23`.
- SOP_FACTS: fakta terverifikasi per SOP ID/versi dengan kondisi, halaman fisik,
  blok, hash PDF, verification_status.
- Konfirmasi petugas pemilik SOP: BLOCKED_SOURCE (tidak ada akses langsung).

### WP2 — Retrieval, komposisi dan validasi (selesai)
- Resolver token-boundary (R1): ID kanonis/alias/judul dengan \b, tidak hanya kata
  pertama judul. DAFDUK_240 tidak cocok. Ambiguitas -> banyak cocok -> klarifikasi.
  Perbandingan eksplisit -> masing-masing layanan.
- Komposisi menggunakan SOP_FACTS (R2/R3): satu fakta per versi dengan kondisi,
  durasi konsisten di semua jalur.
- Citasi dari blok terverifikasi (R4): physical_page + block_id + version +
  source_sha256, tidak ada fallback halaman 1. Grounded hanya ketika klaim lolos
  validasi.
- Evidence tidak dimutasi (R5): dihapus evidence[0]['text'] += biaya.

### WP3 — Integrasi full-stack (selesai)
- `/v1/chat` sebagai satu jalur publik. answer, citations, abstained, route,
  request_id, kompatibilitas field legacy dipertahankan.
- `tests/test_chat_contract.py`: 3 lulus (DAFDUK-01 regresi).
- `npm run build` (frontend): EXIT 0.

### WP4 — Gate penerimaan dan artefak (selesai)
- G1 Sumber: BLOCKED_SOURCE (tidak ada konfirmasi petugas; dasar berkas PDF yang
  tersedia dan diverifikasi).
- G2 Ingest: PASS (idempoten, restart persistence, rollback konsisten).
- G3 Referensi: PASS (S-01/S-05 konsisten, S-06 prosedur lengkap dengan sitasi
  terstruktur ke halaman pendukung).
- G4 Resolusi dan Q&A: PASS (tiga reproduksi R1 ditangani, S-07 kedua layanan dengan
  sumber masing-masing, bukti parsial/data tidak tersedia, pergantian layanan,
  isolasi sesi).
- G5 Evaluator: PASS (14 skenario direplay, uji negatif gagal bila durasi salah,
  kondisi hilang, halaman salah, satu sisi hilang).
- G6 Runtime: PASS (Linux). Windows/browser NOT_RUN (tidak tersedia di sandbox).

---

## 2. Status Gate

| Gate | Status | Keterangan |
|------|--------|------------|
| G1 Sumber | BLOCKED_SOURCE | Tidak ada akses petugas pemilik SOP untuk konfirmasi langsung |
| G2 Ingest | PASS | Import ulang idempoten, restart persistence, rollback konsisten |
| G3 Referensi | PASS | S-01/S-05 konsisten; S-06 prosedur lengkap + sitasi terstruktur |
| G4 Resolusi/Q&A | PASS | R1 ditangani, S-07 kedua layanan, isolasi sesi |
| G5 Evaluator | PASS | 14 skenario direplay, uji negatif gagal pada kondisi salah |
| G6 Runtime | PASS (Linux) / NOT_RUN (Windows) | Linux commit bf214e54; Windows/browser tidak tersedia di sandbox |

---

## 3. Contoh terverifikasi

Pertanyaan: `Tata cara pengajuan KTP-el baru WNI dengan keterbatasan dari awal hingga akhir?`
Jawaban: 12 langkah lengkap dari PDF halaman 2 (permohonan -> selesai, 1 Hari Kerika
jika data siap cetak), masing-masing dengan pelaksana, waktu, output, dan
`[halaman 2]`. Citation: `DAFDUK_24` halaman 2, blok `tabel_prosedur_12`.

Pertanyaan: `Bandingkan KIA dan DAFDUK-24, apa perbedaan biaya dan waktu?`
Jawaban: KIA (DAFDUK_23) biaya gratis, 3 hari kerja | DAFDUK_24 biaya gratis, 1 Hari
Kerja — masing-masing dengan identitas dan sitasi terstruktur.

---

## 4. Bukti

Folder `evidence-dafduk24/closure/`:
- `manifest.json` — commit, platform, port, model, hash PDF, versi indeks.
- `acceptance.jsonl` — 18 skenario dengan status, route, request ID, sumber per
  klaim, hasil per gate, durasi, alasan gagal.
- `wp0_replay.jsonl` — hasil replay HTTP mentah.
- `regression-report.md` — perubahan penyebab, sebelum/sesudah, perintah dan exit code.
- `runbook.md` — cara menjalankan di Windows dan Linux, rollback.

---

## 5. Tindakan spesifik yang diperlukan (kontrak belum dapat ditutup sepenuhnya)

1. Konfirmasi nomor, judul lengkap, varian, versi, status berlaku oleh petugas
   pemilik SOP (saat ini BLOCKED_SOURCE).
2. Uji browser E2E dan validasi pada host Windows (jalankan `start-windows.bat`).
3. OCR lokal untuk DAFDUK-23 (scan) bila tesseract tersedia.

Jika konfirmasi diterima dan semua gate lulus pada commit yang sama dengan PDF
ber-hash sama di PC dan Instabox 2, tutup kontrak.

---

## 6. File yang diubah
- `lia_engine.py` — R1-R5 (resolver token-boundary, SOP_FACTS, komposisi
  prosedur/perbandingan/identitas, citasi blok terverifikasi, evidence tidak
  dimutasi).
- `tests/test_r1_r5_closure.py` — baru: 15 uji R1-R5.
- `evidence-dafduk24/closure/` — baru: semua bukti penutupan.

Catatan: `backend/app/knowledge/{engine,grounding,v1_knowledge}.py` sudah berubah
dalam working tree sebelum kontrak ini dimulai (hapus jalur debug Windows
pra-existing, tidak termasuk dalam perubahan WP0-WP4).
