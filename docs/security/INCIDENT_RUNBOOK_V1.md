# Incident Runbook — Nusantara V1 (G6)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G6 — Operations & recovery  
**Date:** 2026-12-13  
**Status:** Actionable (draft untuk review operator)  
**Scope:** V1 runtime lokal (FastAPI + SQLite + Ollama IndoBERT), tidak ada paparan publik.

---

## 1. Cara menjalankan layanan (boot normal)

```bash
cd /data/workspace/mcp-nusantara
# 1. Pastikan .env tersedia (turunkan dari .env.example, jangan commit rahasia)
cp .env.example .env   # jika belum ada; isi NUSANTARA_ADMIN_TOKEN dan variabel lain
# 2. Pastikan venv terpasang dan aktif
.venv/bin/pip list | grep -q fastapi || .venv/bin/pip install -e .
# 3. Pastikan Ollama berjalan dengan model llama3.2:1b
ollama serve &          # jika belum berjalan
ollama pull llama3.2:1b # jika model belum ada
# 4. Jalankan aplikasi
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Port default: backend `127.0.0.1:8000`, Ollama `127.0.0.1:11434`, frontend `5180`.

---

## 2. Health / readiness (deteksi gangguan)

| Endpoint | Tujuan | Perintah |
|----------|--------|----------|
| Liveness | Proses hidup | `curl http://127.0.0.1:8000/healthz` |
| Readiness | Kesiapan dependensi (Ollama, DB, index) | `curl http://127.0.0.1:8000/v1/readyz` |
| Status detail | Konfigurasi + build + provider | `curl http://127.0.0.1:8000/v1/status` |
| Health detail | Komponen + identitas/verifikasi | `curl http://127.0.0.1:8000/v1/health/detail` |

`/readyz` mengembalikan `status: degraded` dengan `degraded_reasons` yang menjelaskan komponen mana yang tidak siap (misal `ollama_unavailable`, `index_degraded`).

---

## 3. Panduan insiden per gejala

### 3.1 Ollama tidak terjangkau / model hilang

**Gejala:** `/v1/readyz` mengembalikan `ollama: unavailable` dan `degraded_reasons` berisi `ollama_unavailable`.

**Penyebab umum:**
- Proses `ollama serve` tidak berjalan.
- Model `llama3.2:1b` belum di-pull.
- Port `11434` tidak LISTEN.

**Tindakan:**
```bash
# 1. Periksa proses dan port
ps aux | grep ollama
ss -tlnp | grep 11434

# 2. Jalankan ulang Ollama jika mati
ollama serve &

# 3. Pastikan model tersedia
ollama list
ollama pull llama3.2:1b

# 4. Verifikasi kembali
curl http://127.0.0.1:8000/v1/readyz
```

### 3.2 Knowledge DB / index tidak lengkap (index_degraded)

**Gejala:** `/v1/readyz` mengembalikan `index: degraded` dengan `index_degraded_reasons` (misal `source_sha256 hilang` atau `pipeline_status != READY`).

**Tindakan:**
```bash
# 1. Lihat dokumen dan status pipeline
curl http://127.0.0.1:8000/v1/status

# 2. Re-index dokumen yang gagal melalui pipeline ingest (operator)
#    atau restore dari backup terakhir (lihat §4).

# 3. Jika rusak parah, restore SQLite dari backup terbaru:
.venv/bin/python scripts/backup_nusantara.py verify
```

### 3.3 Disk penuh (usage >= 85%)

**Gejala:** `scripts/disk_monitor.py` mengembalikan `status: CRITICAL`, atau aplikasi gagal menulis log/backup.

**Tindakan:**
```bash
.venv/bin/python scripts/disk_monitor.py
# Hapus cadangan lama (retention sudah diatur 7 harian/4 mingguan),
# rotasi log (lihat §3.5), atau tambahkan penyimpanan.
```

### 3.4 Chat mengembalikan jawaban tidak terfundasi / abstensi berlebihan

**Gejala:** Respons chat sering `grounded: false` atau `grounded_abstention`.

**Tindakan:**
- Verifikasi SOP aktif di database (`pipeline_status == READY`).
- Verifikasi retrieval memilih SOP yang benar (cek `/v1/chat` evidence + citations).
- Jika bermasalah, restore dari backup terakhir dan re-index SOP yang bersangkutan.
- Jangan memaksa model menjawab di luar evidence (abstain adalah perilaku yang benar).

### 3.5 Log rotasi / file log besar

**Gejala:** File `logs/nusantara.log` sangat besar.

**Tindakan:** Rotasi sudah otomatis melalui `RotatingFileHandler` (maks 10 MB, 5 cadangan). Jika perlu memaksa rotasi, restart layanan atau hapus cadangan lama secara manual di `logs/`.

---

## 4. Backup & restore (prosedur)

Backup otomatis tersimpan di `backups/` dengan format:
- `nusantara_knowledge_<timestamp>.db` — cadangan SQLite (online backup)
- `manifest_<timestamp>.json` — SHA-256, jumlah dokumen/chunk, waktu

### 4.1 Buat backup manual
```bash
.venv/bin/python scripts/backup_nusantara.py
```

### 4.2 Verifikasi backup terakhir (restore drill)
```bash
.venv/bin/python scripts/backup_nusantara.py verify
```
Keluaran yang diharapkan: `RESULT: PASS` dengan `integrity: ok`.

### 4.3 Restore dari backup (saat DB rusak)
```bash
# 1. Matikan aplikasi
# 2. Salin backup terbaru ke tempat DB aktif
cp backups/nusantara_knowledge_<ts>.db data/knowledge/nusantara_knowledge.db
# 3. Verifikasi integritas
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('data/knowledge/nusantara_knowledge.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0])"
# 4. Nyalakan ulang aplikasi
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

---

## 5. Kebijakan restart layanan

- Aplikasi dijalankan sebagai proses uvicorn tunggal (tidak ada daemon manajemen proses dalam V1).
- Jika proses crash, restart manual: `.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
- Dalam produksi (VPS), layanan harus di-wrap oleh sistem manajemen proses (systemd/supervisor) dengan `Restart=on-failure` dan `RestartSec=5s`. File unit systemd belum disediakan dalam V1; operator menentukan target deployment (kontrak Section 6 G0-B/G6).
- Liveness probe `/healthz` dapat digunakan oleh reverse proxy / orchestrator untuk memantau kehatan proses.

---

## 6. Cadangan log

- Log terstruktur JSON di `logs/nusantara.log` dengan rotasi otomatis (maks 10 MB, 5 cadangan).
- Jangan mencatat kredensial, token, atau data warga (redaksi otomatis).
- Simpan cadangan log untuk audit sesuai kebijakan retensi organisasi.

---

## 7. Eskalasi

Jika insiden tidak terselesaikan dalam satu siklus troubleshooting di atas:
1. Catat waktu mulai, gejala, dan tindakan yang sudah dilakukan.
2. Kumpulkan output `/v1/status`, `scripts/disk_monitor.py`, dan `logs/nusantara.log`.
3. Escalate ke operator sistem / pemilik repositori dengan SHA commit saat ini (`git rev-parse HEAD`).
