# Nusantara V1 · Kontrak audit dan eksekusi L1–L3

Tanggal 9 Desember 2026 WIB. Target pemeriksaan dan integrasi: dimasaji/nusantara-llm, branch main. Gunakan mcp-nusantara untuk pengembangan dan pengujian sebelum membawa perubahan stabil ke nusantara-llm. Pin SHA masing-masing repo pada awal pekerjaan. Spesifikasi produk mengikuti tiga kontrak L1–L3 yang diberikan pemilik.

## Status awal

| Lapisan | Terbukti dari pemeriksaan | Pekerjaan terbuka |
| --- | --- | --- |
| L1 | Kode memiliki /health, /readyz, /v1/health/ready, handler error, middleware X-Request-ID, metrik HTTP dengan admin token, CORS dan deklarasi /v1/documents/ingest. Chat memiliki transport NDJSON. | Config terstruktur opsional, kesesuaian readiness dan status, envelope seragam, API client runtime, CORS per origin, dan keputusan kompatibilitas /v2/dev yang saat ini tidak didaftarkan. |
| L2 | Terdapat metrik lama, rate limit chat, dan mekanisme idempotensi pada jalur chat dalam bukti audit dan integrasi. | Audit padanan setiap fitur L2. CI yang ditentukan di .github/workflows/ci.yml tidak ditemukan pada path tersebut. Paritas kontrak job, idempotensi ingest, cache, tracing, migrasi, pemulihan, frontend, keamanan dan handoff belum dibuktikan. |
| L3 | Jalur publik DAFDUK-24 memiliki persetujuan dan metadata sitasi. Dokumentasi mencatat verifikasi dengan fixture. Bukti IG-024 dalam laporan berasal dari pilot mcp-nusantara. | Verifikasi penerimaan runtime resmi dan inventaris kemampuan agent, tools, memory, RAG, routing, policy, handoff dan evaluasi. |

Status awal adalah audit kode dan dokumen GitHub. Pengujian ulang pada PC atau Instabox 2 masih diperlukan. Kontrak audit storage 016 berjalan terpisah. Jika kapasitas menghalangi pengujian VPS, cantumkan hambatan terukur dan lanjutkan pengujian yang bisa dilakukan di PC.

## P0 · Tetapkan baseline dan kompatibilitas

- Rekam SHA, daftar rute melalui OpenAPI dan route table, metode, auth, schema payload/respons, status HTTP, dan media type dari startup normal. Jalankan tes yang sudah ada. Simpan hasil aktual serta daftar baseline gagal.
- Uji POST /v1/documents/ingest dengan fixture dan payload yang dipakai klien lama. Rekam respons normal, validasi dan autentikasi sesuai baseline.
- Telusuri /v2/dev di riwayat kedua repo. Buktikan commit yang benar-benar mendaftarkan endpoint, bentuk respons blocking, auth dan dependensi. Laporkan apakah ada klien aktif. Jika kontrak lama dapat dipulihkan melalui adapter ke layanan V1, ajukan perubahan kecil dengan bukti paritas. Jika perlu mengaktifkan runtime V2 atau baseline lama tidak dapat dibuktikan, catat gate kompatibilitas TERTAHAN dengan temuan spesifik dan teruskan pekerjaan L1 yang independen.
- Pertahankan startup, port 8000/5180, pengaturan Docker, token admin, dan perilaku lama. Tambahkan tes regresi pada perilaku yang berubah atau belum tercakup.

## P1 · Tutup Layer 1

| Paket | Instruksi implementasi | Bukti penerimaan |
| --- | --- | --- |
| Runtime config | Perluas pemilik konfigurasi yang sudah ada. Pertahankan field lama dan fallback. Tetapkan urutan env, field baru, field lama, default. Gunakan sumber nilai yang sama untuk backend dan UI. | Config lama tetap boot. Config baru opsional. Konflik field dan override env diuji pada launcher dan aplikasi. |
| Health | Tambah /healthz dan /v1/status sesuai flag. Pertahankan bentuk /health. Karena /readyz sudah dipakai dengan status ready/degraded dan components, inventaris konsumen lalu sediakan representasi baru secara opt-in bila bentuk kontrak berubah. Ukur DB, Ollama dan IndoBERT dengan probe terbatas tanpa generasi token. | Proses hidup saat model offline. DB wajib gagal menghasilkan status down pada representasi baru. Probe model opsional offline menghasilkan degraded. Klien lama tetap membaca bentuk baseline. |
| Request ID dan error | Gunakan middleware dan handler yang ada. Korelasikan ID pada header, log dan envelope. Tambahkan envelope opt-in bila mengubah bentuk error lama. Tangani validasi, auth, dependency, rate limit, stream nonaktif dan error internal. | Tes request tanpa ID, dengan ID valid dan tidak valid, serta respons 422, 403, 429, 503 dan 500 menggunakan fixture. Body, header dan log berkorelasi sesuai kontrak yang dipilih klien. |
| Auth dan CORS | Reuse validasi admin. Tambah mode loopback dengan konfigurasi eksplisit serta uji klien lama dan deployment. Gunakan allowlist CORS dari config, origin Vite lama, origin Playwright, preflight dan expose X-Request-ID. Audit reverse proxy sebelum mengandalkan alamat klien. | Origin diizinkan, origin ditolak, preflight admin, token benar/salah, dan akses melalui kanal yang memang disetujui terdokumentasi. |
| Frontend | Inventaris API client yang tersedia dan konsolidasikan melalui jalur yang dipakai UI. Tambahkan pembacaan base URL runtime, banner readiness, error dengan request ID, timeout dan retry idempoten. | Browser menampilkan status normal dan degraded. Error menampilkan ID. Pembatalan stream bekerja dan admin token tidak tertanam dalam bundle atau log. |
| SSE lama | Kerjakan setelah baseline /v2/dev lulus P0. Stream via stream:true atau Accept sesuai kontrak, dengan flag runtime, event token/done, korelasi ID dan penutupan ketika klien membatalkan. Pertahankan blocking dan NDJSON chat yang aktif. | Tes blocking lama, SSE parser, stream flag off menghasilkan 400 streaming_disabled saat SSE diminta, dan cancel tanpa pencatatan hasil ganda. |

Catat konfigurasi dalam contoh env dan uji flag off. Jika mengambil keputusan perubahan bentuk HTTP yang konsumennya tidak diketahui, gunakan opt-in dan dokumentasikan negosiasinya. Gunakan log JSON dari logger yang ada dan simpan request_id, route, waktu, latency dan status dependensi tanpa payload warga, token atau isi SOP.

## P2 · Layer 2 setelah L1 lulus

Audit setiap butir terhadap komponen yang sudah ada sebelum menulis modul. Eksekusi dan serah terima per paket.

1. Job worker, pagination dan SSE progres. Uji ownership akses, status queued/running/done/failed, resume setelah restart, dan klaim oleh worker bersamaan. Untuk ingest dan jobs, scope Idempotency-Key per identitas dan operasi, simpan fingerprint payload, gunakan transaksi, replay payload sama dan kembalikan 409 untuk payload berbeda selama 24 jam.
2. Cache, ETag dan retry. Uji invalidasi ketika SOP berubah atau persetujuan dicabut. Cache jawaban berdasarkan ruang akses dan versi evidence. Jangan ulangi operasi tulis tanpa idempotensi.
3. OpenTelemetry, metrik dan logging. Bukti korelasi trace dan request ID, pengukuran latensi, deteksi antrean, dan redaksi data sensitif. Uji kill-switch supaya layanan berjalan ketika exporter mati.
4. Migrasi aditif dan pemulihan DB. Uji salinan DB lama, upgrade, restart dan restore di salinan terpisah. Pastikan downgrade memiliki hasil yang terdokumentasi dan periksa data setelah pemulihan.
5. Frontend dan keamanan. Uji status/job, cancel, sesi opt-in, akses operator, sandbox tools, handoff, keyboard dan aria-live. Gunakan UI dan state yang ada sejauh memenuhi kontrak.
6. CI, security scan, coverage, load dan chaos. Publikasikan bukti per SHA. Catat konfigurasi hardware, dataset, concurrency dan p95. Ukur target L2 pada lingkungan yang disebutkan. Uji Ollama offline dan DB lambat serta kondisi flag mati.

## P3 · Layer 3 setelah L2 lulus

1. Tool registry dan agent step, lalu loop terbatas, durable state, trace dan SSE. Uji batas langkah, timeout, cancel, resume, isolasi sesi, izin tool dan persetujuan untuk side effect. Kembalikan ringkasan tindakan yang bisa diaudit melalui trace.
2. Memori episodik/semantik dan pemangkasan konteks. Uji retensi, hapus, isolasi sesi, kapasitas konteks dan prioritas sumber resmi terhadap memori.
3. Hybrid retrieval, rerank dan sitasi. Ukur baseline dan perubahan dengan pertanyaan serta halaman rujukan. UI warga menampilkan identitas SOP, revisi dan halaman. Uji sumber salah, SOP dicabut, instruksi di dokumen dan bukti tidak cukup. Simpan snippet internal sesuai hak akses operator.
4. Routing model, output terstruktur, guardrails, policy/trust dan handoff. Uji fallback lokal, validasi schema, deny/allow/require_approval, serta takeover dan resolve dengan peran yang berwenang. Terapkan flag pada fitur baru sambil menjaga pembatas akses yang sudah aktif.
5. Jalankan evaluasi golden set, RAG dan agent. Catat recall@k, MRR, faithfulness, citation accuracy, keberhasilan, tool call salah, latensi dan biaya jika relevan. Definisikan pembanding serta aturan regresi sebelum CI dipakai sebagai gate.

## Penerimaan dan serah terima

- Jalankan smoke normal dan dependency offline, tes lama, contract tests, build frontend dan browser. Laporkan PASS, FAIL, TERTAHAN, atau BELUM DIUJI per butir beserta SHA, lingkungan, perintah, payload contoh yang aman, hasil, dan tautan bukti.
- Pada PC Windows dan Instabox 2, verifikasi satu SOP resmi DAFDUK-24 melalui ingest, pemeriksaan, persetujuan, jawaban warga bersitasi, jalur operator dan abstain ketika bukti tidak cukup. Simpan hash PDF, halaman, versi, request ID dan hasil setelah restart. Pisahkan hasil fixture dari penerimaan resmi.
- Perbarui status audit repo dengan ringkasan hasil serta daftar hambatan yang tersisa. Jauhkan data warga, token, database, teks SOP mentah, dan artefak runtime dari commit. Setiap tahap selesai setelah bukti penerimaannya terpenuhi.

## Sumber repo

- [Kode FastAPI](https://github.com/dimasaji/nusantara-llm/blob/main/backend/app/main.py)
- [Rute API](https://github.com/dimasaji/nusantara-llm/blob/main/backend/app/api/routes.py)
- [Konfigurasi runtime](https://github.com/dimasaji/nusantara-llm/blob/main/config/local-services.json)
- [Status audit](https://github.com/dimasaji/nusantara-llm/blob/main/docs/AUDIT_STATUS.md)
- [Integrasi dan bukti fixture](https://github.com/dimasaji/nusantara-llm/blob/main/docs/MCP_NUSANTARA_V1_INTEGRATION.md)
