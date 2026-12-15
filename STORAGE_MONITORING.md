# STORAGE_MONITORING.md — WP03 Storage Monitoring

**Contract:** NUS-INFRA-STORAGE-002
**Tanggal:** 2026-12-15

---

## 1. Monitoring Schedule

| Tipe | Frekuensi | Alat |
|------|-----------|------|
| Disk usage | Setiap 15 menit | `df -h /data` |
| Inode usage | Setiap 15 menit | `df -i /data` |
| Large file detection | Setiap 15 menit | `find /data -xdev -type f -size +500M` |
| Cache growth | Setiap 15 menit | `du -sh /data/home/.cache` |
| Laporan harian | Setiap jam 08:00 WIB | Ringkasan penggunaan disk |

---

## 2. Ambang Alert

| Treshold | Aksi | Severity |
|----------|------|----------|
| 70% | Peringatan awal, periksa cache tertinggi | Info |
| 80% | Trigger cleanup otomatis (allowlist only) | Warning |
| 90% | Blok operasi non-esensial, notifikasi kritis | Critical |
| 95% | Darurat, hanya operasi vital | Emergency |

---

## 3. Deteksi Pertumbuhan Cache

Cache yang dipantau:
- `/data/home/.cache/huggingface`
- `/data/home/.cache/ms-playwright`
- `/data/home/.cache/uv`
- `/data/home/.npm`
- `/data/home/.cache/opencode`

Jika pertumbuhan >100M per 1 jam, generate peringatan.

---

## 4. Inode Monitoring

Ambang inode: 70%. Jika terlewati, periksa file kecil berjumlah besar (log, cache file).

---

## 5. Implementasi

Monitoring dijalankan melalui `STORAGE_HEALTH_CHECK.sh` setiap 15 menit via cron:

```
*/15 * * * * /data/workspace/mcp-nusantara/STORAGE_HEALTH_CHECK.sh >> /data/workspace/mcp-nusantara/logs/storage-monitor.log 2>&1
```

Laporan harian disimpan di `/data/workspace/mcp-nusantara/reports/storage-daily-$(date +%Y%m%d).log`.
