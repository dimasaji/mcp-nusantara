# NUS-V1-HERMES-BACKEND-INTEGRATION-001

## Mandat untuk OpenCode

Stabilkan Chat Nusantara V1 di `mcp-nusantara` dan buktikan satu layanan DAFDUK-01 dari browser sampai jawaban dengan sitasi halaman. Kerjakan pada branch kerja yang dibuat dari `codex/restructure-20261124`; baseline kontrak ini `59228e1777d20d46d45ddee32191aa8b536dd98e`, setelah PR #25. Catat SHA aktual pada awal eksekusi. Jika branch bergerak, bandingkan perubahan dengan baseline sebelum mengubah kode.

Hermes adalah orkestrator Python yang dipanggil FastAPI melalui `HermesAgent.execute_v1`. Jalankan jalur ini sebagai jalur penerimaan V1. Ollama adalah provider lokalnya. LIA dari benchmark lama tetap dapat dipakai sebagai pembanding offline. Skor lama 504/525 tidak memenuhi penerimaan browser. Untuk pengujian pilot gunakan jalur Hermes yang sudah aktif dan catat status flag workflow LangGraph. Pertahankan port deployment yang sudah dipakai PC dan Instabox 2. Gunakan sumber SOP yang disetujui serta konfigurasi runtime lokal.

## P0. Baseline dan reproduksi

1. Baca `AGENTS.md`, lalu telusuri `frontend/src/api.ts`, `frontend/vite.config.ts`, `backend/app/main.py`, `backend/app/api/routes.py`, `backend/app/hermes/agent.py`, dan `backend/app/security/v1_knowledge.py`.
2. Catat SHA, OS, profil runtime, port UI/API, provider/model, status Ollama, sumber serta versi SOP, dan backend penyimpanan indeks yang benar-benar aktif. Periksa proses yang sedang mendengarkan sebelum mengambil kesimpulan dari file konfigurasi.
3. Jalankan build dan tes frontend, 75 tes backend terarah dari PR #25 sebagai baseline, serta suite backend yang tersedia. Simpan daftar tes gagal sebelum perubahan. Bila data atau provider belum tersedia, laporkan status BLOCKED dengan penyebab dan lanjutkan tes yang independen.
4. Reproduksi pertanyaan awal dan follow-up dari UI melalui `POST /v1/chat`. Catat status HTTP, event final atau error NDJSON, request ID, jalur orkestrasi, jumlah bukti, dan status provider. Status HTTP 200 pada stream baru berarti koneksi berhasil. Event error berarti permintaan gagal.

## P0. Jalur chat dan privasi (R4, R8, R9)

### Satu kontrak UI → FastAPI → Hermes

- Terima `user_input` dari UI dan alias lama `input`. Gunakan kontrak respons yang sudah berlaku, termasuk JSON dan NDJSON, sesi, request ID, serta error provider.
- Pertahankan isolasi sesi publik/operator, otorisasi route operator, idempotensi, dan aturan retry. Uji bahwa panel operator yang masih aktif menyertakan header autentikasi melalui mekanisme token yang berlaku. Token tidak boleh disimpan di storage browser.
- Untuk pengguna publik, tampilkan jawaban sintesis dan metadata sitasi yang diizinkan. Pertahankan redaksi cuplikan mentah pada respons langsung, streaming final, replay, dan history. Jika kebijakan akses menghalangi retrieval dari SOP internal, periksa jalur bukti publik yang memang disetujui sebelum mengubah aturan. Dokumen internal tetap mengikuti kontrol akses yang berlaku.

### Bukti data tetap lokal

- Pertahankan pembatasan chat V1 ke Ollama loopback dan klien tanpa redirect. Audit jalur embedding, retrieval web, tool, serta logging pada konfigurasi yang ikut aktif di chat. Tidak boleh ada jalur yang mengirim SOP atau data warga ke penyedia eksternal.
- Tambahkan pengujian dengan provider dan transport tiruan. Uji pertanyaan SOP, pertanyaan lanjutan di sesi SOP, dan pertanyaan dengan data warga sintetis. Untuk setiap kasus, verifikasi nol panggilan eksternal. Verifikasi log serta event publik tidak memuat data pribadi atau cuplikan SOP.
- Perlakukan teks dokumen sebagai data tidak tepercaya. Tambahkan uji dokumen sintetis yang memuat fakta layanan dan instruksi palsu. Fakta yang relevan bisa dipakai sebagai bukti, sementara instruksi dokumen tidak dapat mengubah kebijakan, membuka data internal, atau memicu tool. Uji respons normal, abstain, serta stream yang menahan jawaban hingga grounding dan proyeksi publik selesai.

**Lulus P0** apabila tes membuktikan payload UI diterima, sesi terisolasi, citasi publik aman, kasus tanpa bukti menghasilkan abstain yang jelas, dan nol panggilan eksternal tercatat pada skenario sensitif. Tes tiruan menguji perilaku yang dikendalikan dan harus dibedakan dari bukti runtime dengan model nyata.

## P1. Knowledge, retrieval, dan penerimaan DAFDUK-01 (R7)

1. Verifikasi embedding yang benar-benar dipakai, nama model, dimensi, dan penyimpanan indeks. Gunakan indeks persisten yang sudah ada. Jika embedding diganti, siapkan reindeks terpisah, validasi, lalu alihkan index aktif dengan jalur rollback. Hindari mencampur embedding dari model berbeda.
2. Indeks **satu** SOP DAFDUK-01 yang disetujui, beserta ID, versi, status, checksum jika tersedia, fakta, dan halaman. Periksa kemampuan membuka indeks setelah restart tanpa ingest ulang. SOP atau versi yang sudah tidak berlaku tidak boleh terpilih untuk jawaban aktif.
3. Siapkan set retrieval terverifikasi untuk syarat, biaya, durasi, prosedur, variasi bahasa, dan pertanyaan di luar cakupan. Catat dokumen dan halaman yang diharapkan pada data evaluasi. Ukur **Recall@5** dan **MRR** pada set yang sama sebelum dan sesudah perubahan. Jalankan request dengan pertanyaan dan konteks sesi tanpa ID SOP dari kunci jawaban. Laporkan kandidat dan alasan untuk setiap hasil buruk.
4. Uji di browser: tanyakan syarat KTP-el baru, lanjutkan biaya dan durasi dalam sesi yang sama, lalu buka sesi baru untuk memeriksa isolasi. Cocokkan fakta, biaya, versi, dan halaman dengan sumber. Untuk pertanyaan di luar cakupan SOP, pastikan sistem tidak mengarang ketentuan layanan. Dokumentasikan bagaimana sistem meminta klarifikasi atau abstain.
5. Setelah pilot lulus, jalankan kembali kasus benchmark yang gagal atau memerlukan review, lalu perluas cakupan hingga 42 SOP. Rekam hasil jalur API aktual terpisah dari benchmark LIA in-process.

**Lulus P1** apabila satu percakapan nyata dari browser mencapai `final` dengan fakta dan sitasi yang cocok dengan SOP, indeks tetap berfungsi setelah restart, dan kasus di luar cakupan lulus. Jika provider tidak aktif, SOP tidak tersedia, atau tidak ada bukti halaman, status pilot tetap BLOCKED.

## P2. Refaktor Hermes dan frontend (R10, R13)

- Setelah perilaku pilot direkam, pecah `execute_v1` secara bertahap: **retrieval**, **komposisi/generasi**, lalu **grounding dan validasi**. Biarkan `execute_v1` menjadi orkestrator. Ekstrak satu tahap per perubahan dan pertahankan aturan akses, timeout, retry, pilihan sumber, respons, dan sitasi. Jalankan uji regresi untuk jawaban normal, follow-up, abstain, dan provider gagal.
- Jika bukti SOP terstruktur memadai, gunakan fakta terverifikasi untuk komposisi dan pertahankan halaman sumber. Perubahan bahasa oleh model wajib menjaga fakta, versi, dan kondisi layanan.
- Audit CSS yang digunakan pada composer, pesan, dan sitasi. Hapus tumpang tindih setelah build, tes frontend, dan pemeriksaan browser desktop/ponsel serta tema gelap berhasil. Perubahan diagram atau format kode di luar jalur chat tidak diperlukan untuk pilot.
- Tahan perluasan Developer Core, V2, dan kanal baru selama pilot belum lulus. Refaktor tidak boleh mengubah jalur yang belum punya bukti regresi.

## Deliverable OpenCode

| Deliverable | Isi minimum |
| --- | --- |
| PR kecil per tahap | SHA awal, temuan, perubahan, hasil tes, risiko kompatibilitas, cara rollback. |
| Laporan verifikasi | Tanggal, SHA, lingkungan, provider, versi SOP, perintah, hasil aktual, jumlah tes, dan blocker. |
| Bukti pilot | Transkrip yang sudah disanitasi, request ID, bukti retrieval, dokumen/halaman sitasi, dan hasil setelah restart. |
| Bukti R8/R9 | Rekap panggilan keluar untuk fixture, hasil kasus instruksi dokumen, bukti isolasi sesi, serta redaksi respons. |
| Laporan akhir | Status per gerbang dengan PASS, FAIL, BLOCKED, atau NOT RUN. Cantumkan temuan yang belum ditutup. |

Gunakan `mcp-nusantara` untuk eksperimen dan pengujian. Setelah perubahan lolos gerbang yang relevan, pindahkan commit yang dibutuhkan ke `nusantara-llm` melalui PR dengan tautan bukti. Simpan konfigurasi rahasia, data warga, database runtime, dan SOP internal di penyimpanan yang berwenang.
