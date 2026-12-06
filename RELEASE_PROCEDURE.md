# Prosedur Rilis Nusantara V1 (T14)

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)

## 1. Gerbang CI (sebelum merge PR)

Setiap PR harus melewati `scripts/ci_gate.py`:

- `STATUS.json`: setiap task berstatus `LULUS`.
- `ruff check` pada modul baru (lint).
- `mypy` pada modul baru (tipe, peringatan pada baseline).
- `pytest` pada tes inti (72 tes lulus).

Jalankan secara lokal sebelum push:

```
python scripts/ci_gate.py
```

Jika ada gerbang merah, PR tidak dapat digabung.

## 2. Cadangan database sebelum rilis

Sebelum setiap rilis, cadangkan database pengetahuan produksi:

```
cp data/knowledge/production_knowledge.db \
   data/knowledge/production_knowledge_backup_$(date +%Y%m%d_%H%M%S).db
```

Cadangan disimpan di `data/knowledge/` dan tidak boleh di-commit ke repo.

## 3. Rollback

Rollback ke titik stabil terakhir:

```
git checkout <commit-stabil>
cp data/knowledge/production_knowledge_backup_<tanggal>.db \
   data/knowledge/production_knowledge.db
```

Titik rollback saat ini (baseline T0): commit `c1c6bec6`. Setiap perubahan baru dilakukan incremental dengan commit modular.

## 4. Release

1. Pastikan semua task STATUS.json berstatus `LULUS`.
2. Jalankan `scripts/ci_gate.py` → harus `CI GATE: HIJAU`.
3. Cadangkan database (langkah 2).
4. Tag release, mis. `v1.0.0`.
5. Push tag dan cabang rilis.
6. Setelah rilis, update `STATUS.json`, `AUDIT_STATUS.md`, dan `AGENTS.md`.

## 5. Gerbang HOLD

Fitur V2, Hermes Core di runtime, Developer Agent, self-learning, sub-agent
runtime, WhatsApp/n8n, pentest, dan akses remote tetap HOLD sampai Gerbang G5
lulus dan pemotongan rilis disetujui pemilik.
