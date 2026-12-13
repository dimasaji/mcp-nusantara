# Service Restart Policy — Nusantara V1 (G6)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G6 — Operations & recovery  
**Date:** 2026-12-13  
**Status:** Draft (untuk review operator sebelum paparan publik)

---

## 1. Pola manajemen proses V1

Aplikasi Nusantara V1 dijalankan sebagai proses uvicorn tunggal:

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dalam lingkungan pengembangan/lokal, proses ini dijalankan manual oleh operator. Dalam produksi (VPS/PC target), layanan harus di-envelop oleh sistem manajemen proses agar tampil otomatis setelah reboot dan dapat dipulihkan saat crash.

---

## 2. Kebijakan restart

| Situasi | Aksi restart | Keterangan |
|---------|-------------|------------|
| Proses crash / berhenti tiba-tiba | Restart otomatis (jika ter-wrap oleh manajemen proses) | Gunakan `Restart=on-failure`, `RestartSec=5s` (systemd) atau setara. |
| Deploy kode baru / perubahan konfigurasi | Restart terencana | Matikan proses lama, nyalakan baru; verifikasi `/v1/readyz` kembali `ok`. |
| Perubahan model Ollama / konfigurasi LLM | Restart aplikasi | Pastikan model baru tersedia di Ollama sebelum restart. |
| Pembaruan dependensi / library | Restart terencana | Instal ulang dependensi, lalu restart aplikasi. |
| Reboot host | Start otomatis setelah boot | Manajemen proses harus diaktifkan saat boot (`enabled`). |

---

## 3. Implementasi sistem manajemen proses (contoh systemd)

Berikut adalah contoh file unit systemd (belum disertakan dalam V1; operator menyesuaikan path dan user):

```ini
[Unit]
Description=Nusantara V1 Core + Hermes API
After=network.target ollama.service
Requires=ollama.service

[Service]
Type=simple
WorkingDirectory=/data/workspace/mcp-nusantara
Environment=NUSANTARA_CONTROL_PLANE_READ_ONLY=
ExecStart=/data/workspace/mcp-nusantara/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=5s
User=nusantara
Group=nusantara

[Install]
WantedBy=multi-user.target
```

Catatan:
- `EnvironmentFile=-/data/workspace/mcp-nusantara/.env` dapat ditambahkan untuk memuat variabel lingkungan.
- Jangan menyimpan rahasia (token, kredensial operator) dalam file unit; gunakan variabel lingkungan atau secret manager.

---

## 4. Verifikasi setelah restart

Setiap restart harus divalidasi dengan:

```bash
# 1. Liveness
curl -s http://127.0.0.1:8000/healthz

# 2. Readiness (semua komponen harus ok)
curl -s http://127.0.0.1:8000/v1/readyz

# 3. Status detail
curl -s http://127.0.0.1:8000/v1/status

# 4. Doctor preflight
.venv/bin/python scripts/doctor.py
```

`/v1/readyz` harus mengembalikan `status: ok` dengan semua komponen `ok`. Jika `degraded`, periksa `degraded_reasons` dan lanjutkan ke Incident Runbook (`docs/security/INCIDENT_RUNBOOK_V1.md`).

---

## 5. Larangan

- Jangan memaksa restart terus-menerus (restart loop) tanpa menyelidiki penyebab crash; periksa `logs/nusantara.log` terlebih dahulu.
- Jangan restart sambil backup/restore berjalan (hindari korupsi SQLite).
- Jangan mengubah file `.env` atau konfigurasi saat proses berjalan tanpa restart terencana (perubahan tidak akan diterima hingga restart).
