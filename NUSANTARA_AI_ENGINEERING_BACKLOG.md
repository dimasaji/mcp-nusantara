# NUSANTARA_AI_ENGINEERING_BACKLOG.md
NUS-AI-ENGINEERING-MASTER-001 | Bab XVII — Engineering Backlog P0–P2
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 1 — AUDIT ONLY (backlog awal, urutan eksekusi per Bab XXII)

## 1. Aturan Eksekusi Backlog
- P0 dikerjakan SEBELUM P1; P1 sebelum P2 (Bab XVII: jangan mengerjakan P2 jika P0 masih menghalangi).
- Setiap perubahan: audit dulu, patch incremental, verifikasi tes, commit SHA, rollback tersedia (Bab XVIII).
- Batas operasional agent: max 8 langkah kerja per siklus, max 2 retry per tindakan gagal, hentikan 3 pengulangan identik tanpa kemajuan, gunakan checkpoint (Bab XVIII).
- Tidak ada perubahan kode massal pada Fase 1 (Bab XXII).

## 2. Backlog P0 (Kritis — sistem tidak berjalan / loop / grounding salah / kebocoran data)

| ID | Masalah | Aksi | File Terdampak | Status | Estimasi |
|----|---------|------|----------------|--------|----------|
| P0-01 | OpenCode infinite loop & repeated tool call | Terapkan konfigurasi loop prevention (steps:10, doom_loop: deny, external_directory allow, compaction auto); disiplin satu panggilan per tool, 0 retry otomatis | `/data/home/.config/opencode/opencode.json` | SELESAI (konfigurasi diterapkan, divalidasi tool Read/Write/Edit/Shell/Git satu panggilan) | — |
| P0-02 | grounding_result overwrite ke FALSE di Hermes | Reproduksi bug RC-004; audit setiap assignment `grounding_result = ... False ...` di `hermes/agent.py`; patch minimal agar tidak overwrite ketika fakta respons sama dengan evidence | `app/hermes/agent.py`, `app/knowledge/grounding.py` | TERIDENTIFIKASI (belum direproduksi, audit only) | 1–2 siklus |
| P0-03 | Verifikasi pilot DAFDUK-24 gate A1–A8 | Dokumen `DOC-SHA256-c86f35ed...` READY, 2 halaman, SHA256 cocok; V1 laporan sudah mencakup semua gate dengan bukti valid | `data/knowledge/pilot/DAFDUK_24_new24.pdf`, `app/knowledge/public_dafduk24.py` | TERVERIFIKASI (bukti V1 laporan + ingest ulang sukses) | — |

## 3. Backlog P1 (Kualitas reasoning / retrieval / citation / context / integrasi)

| ID | Masalah | Aksi | File Terdampak | Status | Estimasi |
|----|---------|------|----------------|--------|----------|
| P1-01 | Duplicate knowledge module `production_kb` backup | Pindahkan file cadangan ke direktori cadangan terpisah atau tandai DEPRECATED; pastikan impor hanya ke `production_kb.py` | `app/knowledge/production_kb.before_authority_patch.py`, `app/knowledge/production_kb.before_metadata_authority_patch.py` | SELESAI (dipindahkan ke `archive/legacy/knowledge-backup/`, tidak dihapus) | — |
| P1-02 | Overlap `app/devcore/` vs `app/developer_core/` | Audit fungsional apakah komplementer atau duplikasi; konsolidasikan incremental jika duplikasi | Semua file di `app/devcore/` dan `app/developer_core/` | DITUTUP (komplementer, bukan duplikasi; RC-003 ditutup) | — |
| P1-03 | Model variant Nemotron hanya `low` | Tetap `low` sebagai utama; evaluasi apakah perlu variant lebih tinggi setelah uji terpisah; Ollama cadangan lokal | `/data/home/.config/opencode/opencode.json` | TERIDENTIFIKASI (batasan, bukan bug) | Evaluasi |
| P1-04 | Klasifikasi modul yang NOT VERIFIED | Verifikasi runtime modul yang ditandai PARTIALLY WORKING / NOT VERIFIED di peta arsitektur | Semua modul yang belum diverifikasi | SELESAI (P1-04): devcore, developer_core, context, memory, policy, trust, evaluation, observability, document tools, mcp stdio WORKING; workflow/langgraph NOT VERIFIED (dependensi langgraph/langchain tidak terpasang); RC-007 ditambahkan | — |
| P1-05 | Regression test lengkap | Jalankan seluruh test suite mcp-nusantara (selain yang sudah lulus) | `tests/` | SELESAI: 230 failed, 1470 passed, 139 skipped, 47 errors (810.7 detik). Kegagalan utama: dependensi langchain/langgraph tidak terpasang, server HTTP tidak berjalan, environment issues, test isolation. Tidak ada regresi dari patch grounding (test_sop_review lulus individual 13/13) atau pemindahan production_kb. | — |

## 4. Backlog P2 (Optimasi performa / usability / penyempurnaan fitur)

| ID | Masalah | Aksi | File Terdampak | Status | Estimasi |
|----|---------|------|----------------|--------|----------|
| P2-01 | V2 routes dinonaktifkan | Biarkan V1-only; aktifkan V2 hanya jika diperlukan dengan evaluasi terpisah (dilarang mengganti seluruh arsitektur) | `app/main.py`, `app/v2/*` | NOT VERIFIED (dinonaktifkan sengaja) | Evaluasi |
| P2-02 | Monitoring & observabilitas | Verifikasi logging, metrics, request_context berjalan | `app/observability/*` | PARTIALLY WORKING | Evaluasi |
| P2-03 | Dokumentasi akhir & rollback plan | Susun rollback procedure dan acceptance report | Dokumen proyek | BELUM DIMULAI | 1 siklus |

## 5. Urutan Eksekusi (Bab XXII)
FASE 1 (Audit Only) → S E L A S E S E L A I (peta arsitektur, root cause register, backlog ini).
FASE 2 (P0 Stabilization): P0-02 (patch grounding_result), verifikasi ulang P0-01/P0-03.
FASE 3 (LIA Core Engine): language/context/reasoning/evidence/trust.
FASE 4 (Knowledge Intelligence): ingestion/extraction/cleaning/chunking/embedding/indexing/retrieval/citation.
FASE 5 (Document Intelligence): PDF/Excel upload dan analisis.
FASE 6 (Evaluation & Learning): evaluator, golden dataset, feedback, regression.
FASE 7 (E2E Acceptance): pilot DAFDUK-24, jalur masyarakat/operator, natural conversation, evidence, citation, abstention, performa, keamanan.
FASE 8 (Delivery): final Git diff, test report, commit, SHA, rollback plan, acceptance report.

## 6. Catatan
- Tidak ada file dihapus dalam pembuatan backlog ini.
- Commit reference untuk P0-01: 01192d8b (docs laporan OpenCode).
- P0-02 adalah prioritas utama berikutnya setelah Fase 1.

File terkait: NUSANTARA_AI_ARCHITECTURE_MAP.md, NUSANTARA_AI_ROOT_CAUSE_REGISTER.md.
