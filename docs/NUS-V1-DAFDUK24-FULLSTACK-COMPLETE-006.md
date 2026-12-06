# NUS-V1-DAFDUK24-FULLSTACK-COMPLETE-006

Kontrak eksekusi dan penerimaan OpenCode · Nusantara V1 · Disdukcapil Kota Tangerang

## Mandat

Buktikan satu alur lengkap untuk DAFDUK-24, dari PDF resmi dan aktivasi versi hingga jawaban publik bersitasi di browser. Implementasikan, uji, perbaiki kegagalan, dan publikasikan commit beserta bukti ke GitHub. SOP lain dan Hermes berada di tahap berikutnya. Kontrak ini memperinci gate penutupan E2E-005.

## Baseline GitHub dan masalah yang harus direproduksi

Ambil branch engineering/dafduk24-public-acceptance-v1 dari dimasaji/mcp-nusantara. Baseline audit adalah c1c6bec6098a9a92c4831a3682a2b87afeaf377e dan mencakup perbaikan boundary b522c7b. Baca AGENTS.md dan catat status worktree. Buat branch kerja dari HEAD yang telah diperiksa. Jika HEAD bergerak, periksa diff dan ancestry sebelum memilih baseline. Pertahankan data, pekerjaan lokal, dan konfigurasi port tiap host.

| ID | Ketidaksesuaian | Kondisi penutupan |
|---|---|---|
| F1 | SA-04 meminta prosedur lengkap, menerima durasi saja, lalu tercatat PASS. | Tes menolak respons lama. Prosedur lengkap diperiksa langkah demi langkah. Pertanyaan durasi menjadi giliran kedua dengan session_id yang sama. |
| F2 | Artefak sitasi mencatat sop_id null serta nama file, blok dan hash internal. | Identitas SOP, versi dan halaman publik sah, serta hanya field yang diizinkan muncul dalam respons aktual. Rujukan blok/hash tetap internal. |
| F3 | Belum ada manifest dan penerimaan browser untuk commit target pada kedua host. Persetujuan sumber tertunda. | Commit bersih, sumber resmi disetujui dan hash sama, uji HTTP/browser per host serta setelah restart terdokumentasi. |

Rujukan [commit audit](https://github.com/dimasaji/mcp-nusantara/commit/c1c6bec6098a9a92c4831a3682a2b87afeaf377e), [hasil lama](https://github.com/dimasaji/mcp-nusantara/blob/c1c6bec/evidence-dafduk24/public-acceptance/acceptance_results.json), [manifest lama](https://github.com/dimasaji/mcp-nusantara/blob/c1c6bec/evidence-dafduk24/public-acceptance/manifest.json), [kontrak 005](https://github.com/dimasaji/mcp-nusantara/blob/e39fc5b/docs/NUS-V1-DAFDUK24-GITHUB-E2E-005.md).

## WP1 — Tetapkan sumber dan buat uji yang gagal dulu

1. Pakai lingkungan pilot dengan database/indeks yang hanya mengaktifkan DAFDUK-24. Verifikasi hasil pengamatan runtime, termasuk batas retrieval saat fallback. Isolasi fixture dan data penerimaan resmi.
2. Minta pemilik SOP mengonfirmasi ID, judul, revisi berlaku, SHA-256 PDF, dan metadata publik yang boleh ditampilkan. Catat siapa atau mekanisme yang menyetujui serta kapan persetujuan berlaku. Jika input atau izin belum ada, lanjutkan fixture dan catat BLOCKED_SOURCE atau BLOCKED_PUBLIC_APPROVAL untuk penerimaan resmi.
3. Buat fixture DAFDUK-24 yang memiliki daftar langkah berurutan, durasi bersyarat dan rujukan fisik. Tulis ekspektasi berdasarkan fixture atau PDF yang diperiksa secara independen dari engine. Simpan bukti tes merah untuk respons lama SA-04 dan sitasi tanpa ID. Uji lewat POST /v1/chat. Tes helper digunakan untuk diagnosis tambahan.
4. Catat versi parser/encoder yang sungguh dipakai jika relevan. Pertahankan entry point serta kontrak yang digunakan klien. Jika dependensi atau model belum tersedia, dokumentasikan perintah yang gagal dan lanjutkan tes independen yang dapat dijalankan.

## WP2 — Ingest dan snapshot versi

- Reuse alur ingest resmi. Ekstrak fakta/prosedur dari halaman fisik dengan urutan, kondisi dan blok pendukung. Setiap fakta mengacu pada ID kanonis, versi, hash PDF, halaman dan blok. Konflik data wajib diselesaikan melalui sumber yang disetujui. Bagian yang belum diverifikasi diberi status yang sesuai.
- Publikasikan fakta dan indeks sebagai satu snapshot aktif setelah validasi. Pembaca pada satu request hanya melihat satu versi. Impor ulang file yang sama idempoten. Uji kegagalan ingest dan restart dengan penyimpanan yang dipakai dalam pilot. Snapshot yang sah dan disetujui tetap dapat dibaca. Uji rollback terkontrol pada fixture.
- Buktikan perubahan fakta melalui ingest, aktivasi dan permintaan HTTP. Aktifkan fixture v2 DAFDUK-24 dengan perubahan durasi/kondisi dan referensi. Nilai dan sitasi berubah tanpa perubahan Python. Saat versi berpindah, respons yang sedang diproses harus memakai snapshot yang konsisten dan memenuhi kebijakan versi saat disajikan.

## WP3 — LIA, validasi API dan replay

- Tetapkan intent prosedur dan durasi secara terpisah. Pertanyaan pertama memilih DAFDUK-24 dari nama layanan atau alias yang cocok. Pertanyaan kedua memakai konteks sesi dari API. Jika pengguna menyebut layanan di luar cakupan, tampilkan batas pilot dan hentikan retrieval layanan lain.
- Untuk prosedur, susun seluruh langkah yang diwajibkan oleh pertanyaan dan didukung sumber, beserta urutan/cabang relevan. Untuk durasi, gunakan nilai, satuan dan kondisi sebagai satu fakta. Gunakan status parsial dengan batas informasi yang jelas jika bukti hanya mendukung sebagian.
- Validasi metadata dan hubungan klaim dengan blok sumber sebelum respons sukses. ID SOP dan versi harus cocok dengan persetujuan snapshot aktif. Halaman fisik harus dalam rentang PDF dan benar-benar menunjuk blok yang mendukung. Jangan mengisi halaman bawaan atau mengganti bukti hilang dengan fakta pertama yang tersedia.
- Terapkan jalur publik sempit berdasarkan persetujuan server. Pertahankan otorisasi operator dan jalur pembatasan RAG. Publik menerima jawaban dan daftar field metadata yang disetujui. Lakukan sanitasi pada respons langsung, streaming jika jalur itu tersedia, fallback dan replay. Teks mentah, hash sumber, ID blok internal dan nama/path berkas disimpan di backend.
- Simpan pengikatan versi untuk replay/idempotency. Validasi ulang saat jawaban lama hendak disajikan setelah pergantian versi atau pencabutan izin. Kegagalan validasi menghasilkan hasil parsial yang sah, abstention, atau status layanan yang sesuai. Jalur fallback tetap berada dalam cakupan pilot dan mengikuti kebijakan yang sama.

## WP4 — Frontend, evaluator dan penerimaan

Gunakan frontend yang tersedia untuk mengirim request melalui /v1/chat. Periksa bahwa UI menerima prosedur, mempertahankan identitas sesi, menampilkan durasi berikut kondisi dan menampilkan sitasi yang sesuai payload. Build dan type-check mengikuti script repo. Gunakan browser yang terhubung ke backend nyata untuk penerimaan tiap host.

| ID | Uji yang harus dijalankan | Assertions minimum |
|---|---|---|
| A01 | Prosedur lengkap di HTTP dan browser | Jumlah, urutan, dan fakta wajib cocok dengan daftar rujukan terpisah. Nomor SOP, versi dan halaman sah. Durasi saja menghasilkan FAIL. |
| A02 | Tanya durasi pada sesi A01 | Nilai, satuan dan kondisi lengkap. Sumber menunjuk versi yang sama jika versi aktif belum berubah. |
| A03 | Halaman salah, blok salah, sitasi kosong, dan ID null | Klaim terkait ditahan. Evaluator memberi FAIL bila kesalahan muncul pada respons yang dinilai berhasil. |
| A04 | Pertanyaan luar cakupan dan ID mirip | Respons batas cakupan tanpa retrieval SOP lain. Trace membuktikan batas sebelum pencarian. |
| A05 | Fixture v1 ke v2, restart, dan rollback | Fakta berubah lewat ingest. Setelah restart, versi yang aktif dapat ditelusuri. Rollback memakai snapshot uji yang disetujui. |
| A06 | Replay setelah persetujuan dicabut atau versi diganti | Jawaban lama hanya disajikan jika masih sah pada saat dibaca. Uji jalur HTTP dan penyimpanan yang benar-benar dipakai. |
| A07 | Pemeriksaan payload publik dan operator | Publik hanya mendapat field yang diizinkan dan outcome yang sesuai. Jalur operator tetap mengikuti kebijakan akses dan versi. |
| A08 | Ingest ulang, ingest gagal dan request bersamaan dengan aktivasi | Data tidak ganda. Request tidak mencampur fakta dan sitasi dari dua snapshot. |

Gunakan expected value yang eksplisit per kasus. Skor global dihitung dari assertions per skenario. Simpan respons aktual yang disanitasi, jumlah langkah yang cocok, hasil setiap assertion dan alasan kegagalan. Uji evaluator dengan respons lama yang salah serta versi yang sengaja diubah. Tes atas fixture dan penerimaan PDF resmi dilaporkan masing-masing.

## Bukti, GitHub, dan definisi selesai

- Publikasikan kode, tes, dan bukti terpilih pada branch kerja GitHub untuk review. Jalankan penerimaan dari checkout bersih commit kode yang dipublikasikan. Jika menambah commit khusus bukti sesudahnya, manifest tetap menunjuk commit kode yang sungguh dijalankan.
- Kumpulkan manifest dan hasil HTTP/browser per host di evidence-dafduk24/e2e-final/. Rekam SHA kode, status worktree, host dan platform, SHA-256 PDF, versi SOP/indeks/parser yang dipakai, daftar SOP aktif, perintah, exit code, request_id, route, waktu dan status tiap gate. Jangan menyimpan PDF internal, basis data warga atau log mentah pada repo publik.
- Laporkan PASS, FAIL, BLOCKED atau NOT_RUN per skenario dan host. Bila gagal, perbaiki penyebab, jalankan ulang skenario dan tes terkait. Untuk prasyarat yang hanya bisa dipenuhi pemilik SOP atau pemilik akses host, catat informasi spesifik yang diperlukan.
- **Complete** hanya setelah sumber resmi disetujui, seluruh skenario wajib terbukti, dan PC Windows serta Instabox 2 memakai commit kode bersih dan hash PDF yang sama dengan bukti HTTP, browser dan restart. Berikan tautan commit, bukti per host dan ringkasan perubahan. Jika bukti belum lengkap, tuliskan status aktual dan blocker.
