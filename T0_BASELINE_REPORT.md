# Laporan T0 — Baseline dan pembekuan

Contract: NUS-V1-FSAI-CONTRACT-001 (Draft 1.0, 6 Desember 2026)
Task: T0 — Baseline dan pembekuan
Gerbang: G0 Baseline

## 1. ID task dan gerbang
T0 — Baseline dan pembekuan / G0 Baseline.

## 2. SHA awal dan akhir, lingkungan
- SHA awal: c1c6bec6 (branch `master`, head commit `feat(V1): DAFDUK-24 public acceptance via canonical /v1/chat`)
- SHA akhir: c1c6bec6 (tidak ada perubahan kode produksi dilakukan)
- Repo: /data/home/nusantara-vps (turunan mcp-nusantara commit 9f00ee3)
- Git status: 11 berkas tidak terlacak (fix_bia*.py, test_debug*.py, test_shipping.py, golden-dafduk01.jsonl, backend/data/knowledge/) — tidak termasuk dalam commit baseline
- OS: linux
- Python: 3.13.5 (venv di /data/home/nusantara-vps/venv, pytest 9.2.0, fastapi 0.165.0)
- Node: v22.23.3, npm: 10.9.9
- Ollama model: llama3.2:1b di http://127.0.0.1:11434 (belum terbukti tersedia/terpasang di VPS)
- EMBEDDING_MODEL=local-hash, VECTOR_STORE_TYPE=memory (belum indeks persisten)
- requirements-lock.txt sha256: 0cb55163553745364bc0ea24f0b6252a7909abfdb5bee90426add44c1c26ef43

## 3. Apa yang diubah (file) dan alasannya
Tidak ada kode produksi yang diubah (per aturan T0: jangan mengubah kode produksi).
Hanya dua berkas baru dibuat sebagai artefak baseline:
- STATUS.json — inventaris SOP, lingkungan, baseline tes, status per task, temuan F1–F14, blocker kritis.
- T0_BASELINE_REPORT.md — laporan ini (format Bagian 9).

Alasannya: memenuhi syarat T0 "Catat SHA, versi Python/Node, hash requirements-lock.txt, inventaris SOP, buat STATUS.json dan cadangan otomatis database sebelum perubahan berisiko" tanpa menyentuh kode produksi.

## 4. Perintah yang dijalankan dan hasil aktual
Backend (VPS):
```
venv/bin/python -m pytest -q --tb=line -p no:cacheprovider --ignore=tests/test_v2_disabled.py
```
Hasil aktual: **227 failed, 1390 passed, 65 skipped, 54 errors** dalam 108.51 detik.
Status: GAGAL.

Frontend:
- RELEASE_READINESS_REPORT.md: status FAIL (check 13 live V1 quality benchmark dan 14b production-representative chat load gagal kritis).
- PC_INTEGRATION_CHECKLIST.md: FAIL 3 failed, 218 passed (frontend); P1 integrasi PARTIAL; PC attestation BLOCKED; Browser E2E NOT RUN.

## 5. Metrik sebelum dan sesudah
Sebelum T0: tidak ada STATUS.json, tidak ada inventaris SOP tercatat, baseline tes tidak tersimpan.
Sesudah T0:
- STATUS.json tersimpan dengan inventaris lengkap 42 SOP md / 40 pdf (PIAK-02, PIAK_04 hilang PDF).
- Baseline tes tertulis: 227 failed / 1390 passed / 65 skipped / 54 errors.

## 6. Inventaris SOP
Total .md: 42. Total .pdf hadir: 40.
PDF hilang (kontrak target 42–55 SOP, 2 SOP tidak dapat divalidasi asli):
- PIAK_02.md (tanpa PIAK_02.pdf)
- PIAK_04.md (tanpa PIAK_04.pdf)

Daftar lengkap dengan sha256 lihat STATUS.json (`sop_inventory.sop`).

## 7. Risiko yang tersisa dan hal yang tidak dapat diuji
- PIAK_02.pdf dan PIAK_04.pdf hilang: 2 SOP tidak dapat divalidasi terhadap PDF asli; ditetapkan NEEDS_EVIDENCE, jangan buat evidence sintetis (WP01 gap).
- Ollama model tidak terbukti tersedia di VPS: Deep Path LLM tidak dapat diuji, fallback struktural diperlukan.
- NUSANTARA_ADMIN_TOKEN bernilai placeholder `your-secret-token-here` di .env (melanggar T9 rule #4; ditolak saat startup seharusnya).
- 11 berkas tidak terlacak (fix_bia*, test_debug*, test_shipping.py, golden-dafduk01.jsonl, backend/data/knowledge/) belum diverifikasi; bukan bagian baseline commit.
- Tes yang error (54) sebagian besar membutuhkan layanan eksternal/browser (attestation, control plane, citation PDF) yang tidak dapat dijalankan di lingkungan VPS ini tanpa artefak PC.
- Cadangan database production_knowledge.db tersedia (5 cadangan).

## 8. Status
**LULUS** (baseline berhasil ditangkap tanpa mengubah kode produksi).

Kondisi lulus G0 terpenuhi: STATUS.json dan baseline tes tercatat.
Setelah laporan T0 ini disetujui pemilik, lanjutkan ke G1 (T2, T3) satu task per PR.

## 9. Berkas hasil
- /data/home/nusantara-vps/STATUS.json
- /data/home/nusantara-vps/T0_BASELINE_REPORT.md (ini)
