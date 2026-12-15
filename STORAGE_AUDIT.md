# STORAGE_AUDIT.md — WP01 Storage Audit

**Contract:** NUS-INFRA-STORAGE-002
**Target:** Instabox VPS – MCP Nusantara
**Tanggal:** 2026-12-15
**Status:** Draft

---

## 1. Ringkasan Mount Point

| Mount | Type | Size | Used | Avail | Use% | Status |
|-------|------|------|------|-------|------|--------|
| /dev/root | ext4 | 24G | 15G | 7.9G | 65% | Aman |
| /dev/vdb (/data) | ext4 | 20G | 20G | 457M | **98%** | **KRITIS** |
| /tmp | tmpfs | 2.0G | 116K | 2.0G | 1% | Aman |

**Inode /data:** 19% terpakai (237.565 / 1.310.720) — aman.

**Masalah utama:** Partisi /data penuh 98%, tersisa hanya 457M. Perlu tindakan segera.

---

## 2. Direktori Terbesar pada /data

| Path | Ukuran | Keterangan |
|------|--------|------------|
| /data/home/nusantara-frontend | 6.9G | React frontend + venv + node_modules |
| /data/home/.cache | 3.2G | HuggingFace, Playwright, uv, opencode |
| /data/home/nusantara-vps | 2.2G | VPS deployment (models 1.1G — **jangan hapus**) |
| /data/home/.local | 823M | |
| /data/home/.npm | 305M | npm cache + debug logs |
| /data/home/.opencode | 269M | OpenCode state |

---

## 3. Detail Cache yang Dapat Dibangun Ulang

| Cache | Ukuran | Dapat Dibangun Ulang? | Risiko |
|-------|--------|----------------------|--------|
| /data/home/.cache/huggingface | 1.6G | Ya (model diunduh ulang) | Tinggi jika model aktif digunakan |
| /data/home/.cache/ms-playwright | 1.4G | Ya (browser diunduh ulang) | Sedang |
| /data/home/.cache/uv | 239M | Ya | Rendah |
| /data/home/.npm | 305M | Ya | Rendah |
| /data/home/.cache/opencode | 12M | Ya | Rendah |
| /data/home/.cache/pip | (via ~/.cache/pip) | Ya | Rendah |

---

## 4. node_modules & Build Artifacts

| Path | Ukuran | Catatan |
|------|--------|---------|
| /data/home/nusantara-frontend/control-plane/node_modules | 458M | React build dependencies |
| /data/workspace/nusantara-llm/frontend/node_modules | 153M | |
| /data/workspace/mcp-nusantara/control-plane/node_modules | 161M | |
| /data/home/nusantara-vps/frontend/node_modules | 161M | |
| *.venv* (banyak lokasi) | 1–6.4G | Python runtime — **jangan hapus tanpa review** |

---

## 5. File Temporary & Log

| Path | Ukuran | Tindakan |
|------|--------|----------|
| /data/home/.npm/_logs/*.log | ~50M | Debug log npm — aman dihapus |
| /data/home/.cache/huggingface/xet/logs/*.log | ~10M | Log XET — aman dihapus |
| /data/home/.local/share/opencode/log/opencode.log | — | Log OpenCode — rotate |
| /data/home/nusantara-vps/backend.log | — | Log backend — rotate |
| /data/workspace/mcp-nusantara/logs/nusantara.log | — | Log aplikasi — rotate |
| /data/home/nusantara-vps/lia_engine.py.tmp | — | File temp — aman dihapus |
| __pycache__ / .ruff_cache / .mypy_cache | beragam | Build cache — aman dihapus |

---

## 6. File Besar (>500M)

| Path | Ukuran |
|------|--------|
| /data/swapfile | 4G |

Hanya satu file >500M (swapfile, sistem — jangan sentuh).

---

## 7. Penyimpanan pada /data/workspace (bukan mount /data)

| Path | Ukuran |
|------|--------|
| /data/workspace/mcp-nusantara | 857M |
| /data/workspace/nusantara-llm | 678M |

---

## 8. Risiko Tinggi (Jangan Hapus Tanpa Persetujuan)

- `/data/home/nusantara-vps/nusantara-models` — 1.1G, model AI aktif.
- Semua `.venv` — runtime Python, menghapus akan merusak backend/FastAPI.
- Semua repository `.git` — source code dan sejarah.
- Dataset SOP dan knowledge base.

---

## 9. Rekomendasi Awal

1. Bersihkan npm cache + debug logs (305M) — aman.
2. Rotasi log opencode/backend/nusantara.
3. Hapus file temp (`*.tmp`, log XET lama).
4. Evaluasi `.cache/huggingface` dan `.cache/ms-playwright` — butuh konfirmasi apakah model/browser sedang digunakan.
5. Evaluasi `.venv-nusantara` (6.4G) — apakah masih diperlukan atau ada duplikasi.
