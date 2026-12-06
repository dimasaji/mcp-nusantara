# NUS-V1-DAFDUK24-GITHUB-E2E-005

Kontrak penutupan untuk OpenCode. Kerjakan satu SOP, DAFDUK-24. SOP lain dan Hermes masuk tahap berikutnya.

## 1. Ambil kode dari GitHub

Repo: https://github.com/dimasaji/mcp-nusantara
Branch sumber: fix/dafduk24-knowledge-boundary
Baseline kode: b522c7ba5544965867758221887de9a2da4c6970

Di clone Nusantara yang sudah ada, periksa remote dan status worktree. Simpan pekerjaan lokal sebelum membuat branch kerja.

```bash
git remote -v
git status --short
git fetch origin fix/dafduk24-knowledge-boundary
git log -3 --oneline FETCH_HEAD
git merge-base --is-ancestor b522c7ba5544965867758221887de9a2da4c6970 FETCH_HEAD
git switch -c engineering/dafduk24-e2e-final FETCH_HEAD
```

Jika pemeriksaan ancestry gagal, periksa riwayat sebelum melanjutkan. Jika nama branch kerja sudah ada, gunakan worktree atau branch baru tanpa menimpa kerja sebelumnya. Baseline memulihkan pembatasan pencarian/validasi sumber. Bukti yang ada baru mencakup pemeriksaan langsung pada boundary dan belum mencakup browser end-to-end.

## 2. Mulai dari satu tes HTTP positif

Tambahkan pengujian melalui POST /v1/chat untuk pengguna publik. Pakai fixture DAFDUK-24 yang jelas berlabel data uji, dengan versi aktif, fakta terstruktur dan izin publik fixture. Pertanyaan pertama meminta prosedur lengkap. Ekspektasi mencakup semua langkah wajib, nomor SOP yang benar, versi, dan halaman yang mendukung. Lanjutkan dengan “Berapa lama prosesnya?” pada sesi yang sama dan periksa durasi beserta kondisi dari fixture.

Reproduksi masalah sebelum mengubah implementasi. Tes prosedur harus FAIL jika jawaban hanya mengulang durasi, seperti kasus SA-04 pada artefak lama. Pertahankan tes proteksi boundary yang sudah ada.

## 3. Selesaikan jalur publik yang terotorisasi

- Isolasi indeks pilot ke DAFDUK-24 dan filter sebelum retrieval. Permintaan di luar cakupan mendapat respons batas cakupan.
- Kaitkan persetujuan resmi dengan ID SOP, versi aktif dan hash PDF. Untuk kelulusan resmi, catat konfirmasi pemilik SOP dan metadata yang boleh tampil. Jika konfirmasi tertunda, status BLOCKED_SOURCE atau BLOCKED_PUBLIC_APPROVAL, sementara tes fixture tetap bisa dijalankan.
- Periksa tiap klaim terhadap fakta hasil ingest dan halaman/blok pendukung dari snapshot versi yang sama. Gunakan fakta durasi bersama kondisi yang menyertainya. Versi kedaluwarsa, halaman salah, bukti kosong atau izin dicabut wajib menahan klaim.
- Buat jalur validasi keluaran publik yang eksplisit di backend dan pertahankan pemeriksaan operator yang ada. UI hanya menerima sintesis serta metadata yang disetujui, misalnya nomor/judul SOP, versi dan halaman. Teks sumber mentah, blok dan hash tetap digunakan internal. Terapkan batas yang sama pada fallback dan replay sesi. Saat akses atau versi berubah, periksa ulang sebelum menyajikan jawaban tersimpan.
- Uji skenario positif dan negatif melalui rute yang sama dengan browser. Gunakan test runner repo. Simpan request_id, route, versi sumber, hasil per pemeriksaan dan exit code.

## 4. Kriteria penutupan

| Gate | Bukti wajib |
|---|---|
| Sumber | PDF DAFDUK-24 resmi disetujui, versi aktif dan SHA-256 dicatat. |
| Prosedur dan durasi | Prosedur lengkap sesuai PDF. Pertanyaan lanjutan menyertakan nilai, satuan, kondisi dan sitasi yang valid. |
| Uji negatif | Sitasi salah/kosong, versi kedaluwarsa, pencabutan izin dan pertanyaan luar cakupan tidak menghasilkan klaim tanpa bukti. |
| Perubahan versi | Revisi fixture untuk SOP yang sama mengubah jawaban/sitasi tanpa edit Python. Replay dan restart tetap konsisten dengan versi aktif. |
| Uji host | HTTP dan browser lulus di PC Windows dan Instabox 2 dengan commit bersih dan hash PDF resmi yang sama. |

Kumpulkan hasil di evidence-dafduk24/e2e-final/ dengan manifest per host, skenario per request dan bukti browser yang sudah disanitasi. Laporkan PASS, FAIL, BLOCKED, atau NOT_RUN per gate dan host. Publikasikan perubahan dan tes ke branch kerja GitHub untuk review. Nyatakan DAFDUK-24 lulus hanya setelah seluruh gate wajib terbukti.
