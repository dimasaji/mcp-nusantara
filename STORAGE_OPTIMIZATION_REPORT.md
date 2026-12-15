# STORAGE_OPTIMIZATION_REPORT.md — WP02 Safe Cleanup Plan

**Contract:** NUS-INFRA-STORAGE-002
**Tanggal:** 2026-12-15
**Status:** Proposal (menunggu persetujuan untuk tindakan berisiko)

---

## 1. Estimasi Penghematan

| Aksi | Estimasi | Persetujuan |
|------|----------|-------------|
| Bersihkan npm cache + debug logs | ~300M | Tidak perlu |
| Rotasi log aplikasi (opencode, backend, nusantara) | ~50–100M | Tidak perlu |
| Hapus file temp (`*.tmp`, log XET lama) | ~20M | Tidak perlu |
| Hapus `__pycache__`, `.ruff_cache`, `.mypy_cache` | ~70M | Tidak perlu |
| Bersihkan uv cache | ~239M | Tidak perlu |
| Evaluasi `.cache/huggingface` (1.6G) | 0–1.6G | **PERLU** |
| Evaluasi `.cache/ms-playwright` (1.4G) | 0–1.4G | **PERLU** |
| Evaluasi `.venv-nusantara` (6.4G) | 0–6.4G | **PERLU** |
| **Total aman (tanpa persetujuan)** | **~600–700M** | |
| **Total dengan evaluasi berisiko** | **~2.5G+** | |

---

## 2. Rencana Penghapusan — AMAN (tanpa persetujuan)

### A. NPM Cache & Debug Logs
- `/data/home/.npm/_cacache/*` — cache npm, dapat dibangun ulang.
- `/data/home/.npm/_logs/*.log` — debug log lama.

### B. Log Rotation
- `/data/home/.local/share/opencode/log/opencode.log`
- `/data/home/nusantara-vps/backend.log`
- `/data/workspace/mcp-nusantara/logs/nusantara.log`
- `/data/home/.cache/huggingface/xet/logs/*.log`

### C. Temporary Files
- `/data/home/nusantara-vps/lia_engine.py.tmp`
- Semua `*.tmp` pada `/data/home/nusantara-vps/`
- Semua `lint.log` di bawah `node_modules/nwsapi/dist/`

### D. Python Build Cache
- Semua `__pycache__` di bawah `/data/home/` dan `/data/workspace/`
- `/data/workspace/mcp-nusantara/.ruff_cache/`
- `/data/workspace/mcp-nusantara/.mypy_cache/`
- `/data/home/nusantara-vps/.mypy_cache/`

### E. uv Cache
- `/data/home/.cache/uv/archive-v0/`
- `/data/home/.cache/uv/simple-v25/`

---

## 3. Rencana Penghapusan — BERISIKO (PERLU PERSATUJAN)

| Target | Ukuran | Alasan Berisiko | Keputusan |
|--------|--------|-----------------|-----------|
| `/data/home/.cache/huggingface/hub` | 1.6G | Model AI mungkin aktif digunakan oleh Knowledge Engine | **Tunda** — butuh konfirmasi |
| `/data/home/.cache/ms-playwright/*` | 1.4G | Browser diperlukan untuk E2E testing | **Tunda** — butuh konfirmasi |
| `/data/home/nusantara-frontend/.venv-nusantara` | 6.4G | Python runtime frontend | **Tunda** — review apakah masih dipakai |
| `/data/home/nusantara-vps/nusantara-models` | 1.1G | Model AI aktif — **dilarang hapus tanpa persetujuan** | **DILINDUNGI** |

---

## 4. Allowlist Cleanup (Script)

Cleanup script hanya boleh menghapus項目 dalam allowlist berikut:
- `*.log` lebih tua dari 7 hari pada path log tertentu
- `*.tmp` pada `/data/home/nusantara-vps/`
- `__pycache__`, `.pyc`
- `.npm/_cacache/*`, `.npm/_logs/*`
- `.cache/uv/*`
- `.cache/huggingface/xet/logs/*`
- `.ruff_cache`, `.mypy_cache`

**DILARANG DENGAN KETAT:**
- Repository `.git/*`
- Semua `.venv*` / `venv/`
- `nusantara-models/*`
- Dataset SOP / knowledge base
- Source code (`*.py`, `*.ts`, `*.tsx`, `*.js`, `*.json` config)

---

## 5. Pengujian Setelah Cleanup (WP05)

1. OpenCode CLI — `opencode --version` atau jalankan perintah dasar.
2. FastAPI backend — health check endpoint.
3. Frontend Nusantara — build atau dev server.
4. Knowledge retrieval — query basis pengetahuan.
5. Dataset DAFDUK-24 — verifikasi dataset utuh.

---

## 6. Bukti Sebelum & Sesudah

Disimpan sebagai tangkapan layar / output `df -h` dan `du -sh` sebelum dan sesudah cleanup.
