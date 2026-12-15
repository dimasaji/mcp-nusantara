# STORAGE_RETENTION_POLICY.md — WP04 Kebijakan Retensi

**Contract:** NUS-INFRA-STORAGE-002
**Tanggal:** 2026-12-15

---

## 1. Cache Retention (Allowlist)

| Cache | Retensi Maksimum | Aksi saat melebihi batas |
|-------|-----------------|--------------------------|
| npm cache (`~/.npm/_cacache`) | 300M | Hapus isi cache (`npm cache clean --force`) |
| pip cache (`~/.cache/pip`) | 500M | `pip cache purge` |
| uv cache (`~/.cache/uv`) | 500M | Hapus isi cache |
| HuggingFace hub | 2G (model aktif lindungi) | Hapus model yang tidak digunakan >30 hari |
| ms-playwright | 2G | Hapus browser versi yang tidak digunakan |
| opencode cache | 100M | Hapus isi cache |

---

## 2. Log Retention

| Log | Retensi | Aksi |
|-----|---------|------|
| opencode.log | 7 hari | Rotasi, hapus >7 hari |
| backend.log | 7 hari | Rotasi, hapus >7 hari |
| nusantara.log | 7 hari | Rotasi, hapus >7 hari |
| npm debug logs | 7 hari | Hapus >7 hari |
| XET logs (huggingface) | 7 hari | Hapus >7 hari |

---

## 3. Temporary File Retention

| Jenis | Retensi | Aksi |
|-------|---------|------|
| `*.tmp` | 1 hari | Hapus setelah 1 hari |
| Build artifacts (`.vite-temp`, `.build-temp-*`) | 1 hari | Hapus setelah build selesai |
| `__pycache__`, `.pyc` | Saat build selesai | Hapus saat tidak diperlukan |

---

## 4. DILARANG DENGAN KETAT (Tanpa Penghapusan Otomatis)

Berikut tidak akan pernah dihapus oleh cleanup otomatis tanpa persetujuan tertulis:
- Semua repository `.git/*`
- Semua virtual environment `.venv*` / `venv/`
- `nusantara-models/*` (model AI aktif)
- Dataset SOP dan knowledge base
- Source code (`*.py`, `*.ts`, `*.tsx`, `*.js`, `*.json` konfigurasi)
- File database (`*.db`, `*.sqlite`, `*.sql`)

---

## 5. Batas Ukuran Cache

| Cache | Batas Maksimum |
|-------|---------------|
| Total `.cache` | 3G |
| npm cache | 300M |
| pip cache | 500M |
| uv cache | 500M |
| Logs total | 200M |

Jika total `.cache` melebihi 3G, trigger cleanup otomatis mulai dari cache tertua (LRU).

---

## 6. Penyaluran Kebijakan

Kebijakan ini dijalankan oleh `STORAGE_CLEANUP_SCRIPT.sh` setiap 15 menit melalui cron, serta secara manual saat disk usage >80%.
