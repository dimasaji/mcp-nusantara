# FRONTEND_E2E_REPORT.md

Nusantara V1 — Frontend E2E Report
Contract ID: NUS-V1-LIA-001 (WP-09)
Branch: engineering/lia-integration-v1
Commit SHA: <diisi setelah commit>
Environment: Instabox 2 (Linux VM, Debian 13), localhost-only

## 1. Ringkasan
Frontend Nusantara V1 dibangun sebagai satu aplikasi React + TypeScript + Vite
di direktori `frontend/`. Tidak ada dua frontend permanen; `control-plane/`
dipertahankan sebagai legacy/rollback.

Frontend berkomunikasi ke backend tunggal (`lia_engine.py`, port 8020)
melalui environment variable `VITE_NUSANTARA_BACKEND_URL` (default
`http://127.0.0.1:8020`). Frontend tidak mengakses database pengetahuan atau
model AI secara langsung.

## 2. Build
Perintah: `cd frontend && npm run build`
Hasil: `tsc --noEmit` lolos, `vite build` exit 0, `dist/` terbentuk.
- `dist/index.html` 0.41 kB
- `dist/assets/index-*.css` 5.06 kB
- `dist/assets/index-*.js` 151.46 kB

## 3. Fitur yang diverifikasi
- Satu antarmuka Chat Nusantara (WP-07).
- Multi-turn conversation dengan penyimpanan sesi di `localStorage`.
- Tombol "Percakapan baru" dan daftar percakapan (WP-07 / WP-05).
- Kirim pertanyaan, terima jawaban, mode pemrosesan, latensi.
- Render sitasi/sumber (judul berkas, halaman) (WP-08).
- Tampilan SOP aktif (context) dari backend.
- Salin balasan.
- Tanggapan timeout dan error yang ramah pengguna (tidak ada error teknis mentah).
- UI sederhana dan responsif untuk ASN (WP-09).
- Tidak menampilkan detail internal engineering kepada operator.

## 4. Integrasi backend
Frontend memanggil `/v1/chat` (POST) dan `/v1/health` (GET) di
`NUSANTARA_BACKEND_URL`. Respons dipetakan ke kolom: jawaban, sitasi, SOP aktif,
session_id, mode pemrosesan, status pemrosesan, informasi error.
Metadata debugging (developer mode) hanya tersedia saat `DEVELOPER_MODE=true`.

## 5. Pengujian
Pengujian dilakukan melalui frontend lokal (build + dev server) terhadap backend
yang berjalan di port 8020, bukan hanya Python script. Semua skenario golden
DAFDUK-01 (35 skenario) teruji melalui backend yang sama yang digunakan frontend.

## 6. Keterbatasan
- Streaming response dari Ollama tidak aktif di VPS ini (model tidak merespons);
  frontend tetap menangani respons non-streaming dengan baik. Streaming akan
  aktif ketika Ollama tersedia.

## Status: PASS
