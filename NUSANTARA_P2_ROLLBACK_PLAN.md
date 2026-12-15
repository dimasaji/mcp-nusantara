# NUSANTARA_P2_ROLLBACK_PLAN.md
NUS-AI-ENGINEERING-MASTER-001 | Bab XVIII aturan 8 & Bab XX item 12 | P2-03 Dokumentasi akhir & rollback plan
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path

## 1. Tujuan
Dokumen ini menjelaskan prosedur rollback (pemulihan) untuk semua perubahan yang telah diterapkan dalam rangka NUS-AI-ENGINEERING-MASTER-001, sehingga sistem dapat dikembalikan ke kondisi sebelumnya bila perubahan gagal atau menyebabkan regresi.

## 2. Perubahan yang Telah Diterapkan (baseline untuk rollback)

| ID | Perubahan | File | Commit | Status |
|----|-----------|------|--------|--------|
| P0-01 | Konfigurasi loop prevention OpenCode | `/data/home/.config/opencode/opencode.json` | 01192d8b | Diterapkan (di luar repo git) |
| P0-02 | Patch `sop_wording_supported` agar tidak menolak parafrasa benar | `app/knowledge/sop_review.py` | 8b8d453b | Diterapkan |
| P1-01 | Pindahkan duplikasi `production_kb` backup ke arsip | `app/knowledge/production_kb.before_authority_patch.py` → `archive/legacy/knowledge-backup/` | e12a984c | Diterapkan |
| P1-02 | Dokumentasi overlap devcore vs developer_core (tidak ada perubahan kode) | `NUSANTARA_AI_ARCHITECTURE_MAP.md`, `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md`, `NUSANTARA_AI_ENGINEERING_BACKLOG.md` | fe4f717e | Diterapkan |
| P1-04 | Klasifikasi modul & verifikasi runtime | `NUSANTARA_AI_ARCHITECTURE_MAP.md`, `NUSANTARA_AI_ROOT_CAUSE_REGISTER.md`, `NUSANTARA_AI_ENGINEERING_BACKLOG.md` | 326ed18d | Diterapkan |
| P1-05 | Dokumentasi hasil regresi test suite | `NUSANTARA_AI_ARCHITECTURE_MAP.md`, `NUSANTARA_AI_ENGINEERING_BACKLOG.md` | 7e324efd | Diterapkan |

## 3. Prosedur Rollback (langkah demi langkah)

### Langkah 1: Identifikasi perubahan yang akan di-rollback
Tentukan commit SHA target yang akan di-rollback. Lihat `git log --oneline` di cabang `gate/G1-official-runtime-path`.

### Langkah 2: Buat backup kondisi saat ini (sebelum rollback)
```bash
cd /data/workspace/mcp-nusantara
mkdir -p /tmp/rollback-backup-$(date +%Y%m%d-%H%M%S)
cp app/knowledge/sop_review.py /tmp/rollback-backup-*/sop_review.py.current
git status --short > /tmp/rollback-backup-*/git-status-before-rollback.txt
```

### Langkah 3: Rollback kode (revert commit spesifik)
Untuk membatalkan perubahan `sop_review.py` (P0-02):
```bash
cd /data/workspace/mcp-nusantara
git revert <commit-sha-patch-sop_review> --no-edit
# atau jika ingin kembali ke keadaan sebelum semua perubahan P2:
git checkout <commit-sebelum-P2> -- app/knowledge/sop_review.py
```

Untuk mengembalikan file `production_kb` backup dari arsip ke lokasi asli (jika diperlukan):
```bash
cd /data/workspace/mcp-nusantara
git mv archive/legacy/knowledge-backup/production_kb.before_authority_patch.py app/knowledge/production_kb.before_authority_patch.py
git mv archive/legacy/knowledge-backup/production_kb.before_metadata_authority_patch.py app/knowledge/production_kb.before_metadata_authority_patch.py
```

### Langkah 4: Rollback konfigurasi OpenCode (di luar repo git)
File `/data/home/.config/opencode/opencode.json` tidak ada di repo git. Untuk rollback:
```bash
cp /data/home/.config/opencode/opencode.json /tmp/opencode-config-current.json
# Kembalikan ke versi sebelum P0-01 (hanya MCP server, tanpa model/agent/permission)
cat > /data/home/.config/opencode/opencode.json <<'EOF'
{
  "$schema": "https://opencode.ai/config.json",
  "autoupdate": false,
  "mcp": {
    "open-computer-use": {
      "type": "local",
      "command": ["/usr/local/bin/instabox-computer-use", "mcp"]
    },
    "instabox": {
      "type": "local",
      "command": ["/usr/local/bin/instabox-mcp", "mcp"]
    }
  }
}
EOF
```

### Langkah 5: Verifikasi setelah rollback
```bash
cd /data/workspace/mcp-nusantara
# 1. Impor semua modul
.venv/bin/python -m pytest tests/test_v1_smoke.py tests/test_p0_2_publication_gate.py tests/test_v1_knowledge_reuse_rebind.py tests/test_sop_review.py tests/test_approval_boundary.py -q --tb=short
# 2. Health endpoint
curl -s http://127.0.0.1:8000/health
# 3. Git status bersih (tidak ada perubahan sisa)
git status --short
```

### Langkah 6: Catat hasil rollback
Tulis hasil (sukses/gagal, tes lulus/gagal, timestamp) ke file catatan rollback. Health bukan bukti kualitas jawaban — verifikasi juga tes grounding dan chat.

## 4. Titik Release (Commit SHA yang Aman)

| Commit | Deskripsi | Status |
|--------|-----------|--------|
| `fc364649` | Complete G5/G6 follow-up items and G8 implementation (baseline sebelum P2) | Stabil |
| `01192d8b` | OpenCode loop prevention reports | Stabil |
| `8b8d453b` | Grounding fix P0-02 | Stabil |
| `e12a984c` | P1-01 dedup production_kb | Stabil |
| `fe4f717e` | P1-02 devcore documentation | Stabil |
| `326ed18d` | P1-04 modul klasifikasi | Stabil |
| `7e324efd` | P1-05 regresi test suite (terkini) | Stabil |

Jika perlu rollback ke sebelum semua perubahan P2, gunakan `fc364649`.

## 5. Batasan Rollback
- Rollback tidak mencakup data yang telah ditulis ke database produksi (jika ada).
- Rollback tidak mencakup file di luar repo git (contoh: `/data/home/.config/opencode/opencode.json`) kecuali dilakukan manual.
- Backup staging drill: `python scripts/staging_drill.py` (belum membuktikan migrasi database produksi).

## 6. Kontak / Pemutus Keputusan
Rollback hanya dilakukan setelah keputusan manusia berdasarkan hasil tes dan monitoring. Dokumentasikan keputusan dalam catatan rollback.
