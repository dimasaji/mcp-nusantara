# NUSANTARA_AI_ROOT_CAUSE_REGISTER.md
NUS-AI-ENGINEERING-MASTER-001 | Bab XVII — Root Cause Register dan Backlog
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: dimasaji/mcp-nusantara | Cabang: gate/G1-official-runtime-path
Status: FASE 1 — AUDIT ONLY (register awal, tidak ada perubahan kode massal)

## 1. Format
Setiap masalah: Issue ID, Modul, Deskripsi, Root Cause, Evidence, Dampak, Prioritas, Solusi, File Terdampak, Dependency, Test Case, Status, Commit Reference.

Prioritas: P0 (sistem tidak berjalan / loop / grounding salah / kebocoran data / kegagalan kritis), P1 (kualitas reasoning / retrieval / citation / context / integrasi), P2 (optimasi performa / usability / penyempurnaan fitur).

## 2. Register Masalah

### RC-001 — OpenCode infinite loop & repeated tool call
- **Modul:** Agent runtime / OpenCode konfigurasi
- **Deskripsi:** OpenCode mengalami infinite loop, repeated tool calls, dan kegagalan eksekusi tool. User berulang meminta `lanjutkan`/`berhenti` tanpa progres nyata.
- **Root Cause:** (a) Provider Nemotron tidak stabil (ECONNRESET, Bad Gateway, Too Many Requests ×10 dalam satu session); (b) OpenCode retry panggilan tool yang sama hingga 3 kali tanpa ubah strategi; (c) tidak ada batas langkah agent explisit; (d) loop detection bawaan aktif baru di step 48; (e) narasi teks dianggap sebagai tool sukses.
- **Evidence:** `/data/home/.local/share/opencode/log/opencode.log` (`message=loop ... step=0..48 → exiting loop` di puluhan session); `prompt-history.jsonl` (`lanjutkan`/`berhenti`/`kenapa looping`); error `ECONNRESET`, `Bad Gateway`, `Too Many Requests` pada `providerID=nvidia modelID=nvidia/nemotron-3.5-super-vl-120b-a12b`; session hingga 2674 message.
- **Dampak:** Agen tidak berhenti, tool dipanggil berulang, waktu dan token terbuang.
- **Prioritas:** P0
- **Solusi:** Konfigurasi OpenCode `agent.build.steps: 10`, `doom_loop: deny`, `permission.external_directory: allow`, compaction auto, model tetap Nemotron + Ollama cadangan lokal. Disiplin operasi: satu panggilan per tool, 0 retry otomatis, validasi hasil nyata.
- **File Terdampak:** `/data/home/.config/opencode/opencode.json`, `app/hermes/agent.py`
- **Dependency:** OpenCode 1.19.6, provider nvidia, Ollama 127.0.0.1:11434
- **Test Case:** Validasi tool Read/Write/Edit/Shell/Git satu panggilan masing-masing (opencode-tool-validation.md); pytest 43 tes lulus.
- **Status:** DITANGANI (konfigurasi diterapkan, belum ada patch binary OpenCode)
- **Commit Reference:** 01192d8b (docs laporan OpenCode)

### RC-002 — Duplicate knowledge module (production_kb backup)
- **Modul:** `app/knowledge/`
- **Deskripsi:** File cadangan duplikat tetap berada di paket aktif, risiko impor salah versi.
- **Root Cause:** `production_kb.before_authority_patch.py` dan `production_kb.before_metadata_authority_patch.py` identik (diff -q exit 0) dan tetap berada bersama `production_kb.py`.
- **Evidence:** `diff -q production_kb.before_authority_patch.py production_kb.before_metadata_authority_patch.py` → identik (26.297 bytes).
- **Dampak:** Kepadatan kode, risiko penggunan versi lama sebagai sumber otoritatif.
- **Prioritas:** P1
- **Solusi:** JANGAN dihapus (Bab XVIII aturan 5). Pindahkan ke direktori cadangan terpisah atau tandai sebagai DEPRECATED dalam peta arsitektur; pastikan impor hanya ke `production_kb.py`.
- **File Terdampak:** `app/knowledge/production_kb.before_authority_patch.py`, `app/knowledge/production_kb.before_metadata_authority_patch.py`
- **Dependency:** `app/knowledge/production_kb.py`
- **Test Case:** Tes impor `app.knowledge.production_kb` lulus (run_tests.py Phase 1-15).
- **Status:** TERIDENTIFIKASI (belum ditindaklanjuti, audit only)
- **Commit Reference:** —

### RC-003 — Overlap devcore vs developer_core (DITUTUP: komplementer, bukan duplikasi)
- **Modul:** `app/devcore/`, `app/developer_core/`
- **Deskripsi:** Dua package dengan konsep overlap (approval, execution, core, grounding, router, tools). Kemungkinan duplikasi fungsional.
- **Root Cause:** Evolusi kode tanpa konsolidasi paket — ternyata **bukan duplikasi**, melainkan komplementer.
- **Evidence:** `app/devcore/` = DevCore (file ops/inspection, ringan), `app/developer_core/` = DeveloperCoreEngine (approval/execution/runtime, berat). Tidak ada bentrokan symbol. Kedua-duanya aktif diimpor modul berbeda.
- **Dampak:** Tidak ada duplikasi konsumsi sumber daya; tidak perlu konsolidasi.
- **Prioritas:** P1 (ditutup)
- **Solusi:** Tidak ada tindakan. Dokumentasikan sebagai komplementer di peta arsitektur.
- **File Terdampak:** Semua file di `app/devcore/` dan `app/developer_core/`
- **Dependency:** `app/main.py` (tidak langsung), `app/api/routes.py` (developer_core), `app/api/inspection_preview.py` (devcore)
- **Test Case:** run_tests.py Phase 1-15 impor lulus.
- **Status:** DITUTUP (komplementer, bukan duplikasi)
- **Commit Reference:** —

### RC-004 — grounding_result overwrite ke FALSE (Hermes)
- **Modul:** `app/hermes/agent.py`
- **Deskripsi:** `grounding_result` di-assign ke `GroundingResult(..., False, ...)` di beberapa titik (baris 1101, 1178, 1210, 1562, 1566), risiko respons yang sama dengan evidence ditandai NOT GROUNDED.
- **Root Cause:** Beberapa path validasi overwrite grounding_result tanpa memeriksa apakah fakta respons sama dengan evidence.
- **Evidence:** 40+ referensi `grounding_result` di `hermes/agent.py`; assignment ke `False` pada baris 1101 (`no_evidence`), 1178 (`no_evidence`), 1210 (`no_evidence`), 1562 (`sop_wording_not_supported`), 1566 (`document_citation_not_supplied`).
- **Dampak:** Jawaban yang benar ditolak sebagai tidak tergrounding, atau sebaliknya.
- **Prioritas:** P0 (grounding salah = kritikal per Bab I/Bab XVII)
- **Solusi:** Audit setiap assignment `grounding_result = ... False ...`, pastikan tidak overwrite ketika fakta respons sama dengan evidence (Bab VII aturan: jangan mengubah FALSE menjadi TRUE hanya untuk lulus, dan sebaliknya). Patch minimal setelah reproduksi bug.
- **File Terdampak:** `app/hermes/agent.py`, `app/knowledge/grounding.py`
- **Dependency:** `app.knowledge.grounding.EvidenceGroundingGuard`
- **Test Case:** test_chat_contract.py, test_sop_review.py (43 tes lulus, belum termasuk uji grounding spesifik RC-004)
- **Status:** TERIDENTIFIKASI (belum direproduksi, audit only)
- **Commit Reference:** —

### RC-005 — V2 routes dinonaktifkan
- **Modul:** `app/v2/`, `app/api/v2_routes.py`
- **Deskripsi:** Kode V2 ada tetapi dinonaktifkan di `app/main.py` (V1-only runtime).
- **Root Case:** Keputusan arsitektur mempertahankan V1; V2 di-archive in place.
- **Evidence:** `app/main.py` — `V1-only runtime: keep V2 code archived in place without importing its model/index services or registering any /v2 endpoints.`
- **Dampak:** Fitur V2 tidak tersedia; tidak ada duplikasi endpoint aktif.
- **Prioritas:** P2
- **Solusi:** Biarkan seperti sekarang (Bab XIX dilarang mengganti seluruh arsitektur). Aktifkan V2 hanya jika diperlukan dengan evaluasi terpisah.
- **File Terdampak:** `app/main.py`, `app/api/v2_routes.py`, `app/v2/*`
- **Dependency:** —
- **Test Case:** —
- **Status:** NOT VERIFIED (dinonaktifkan sengaja)
- **Commit Reference:** —

### RC-006 — Model variant Nemotron hanya `low`
- **Modul:** Model konfigurasi
- **Deskripsi:** Nemotron 3.5 Super VL 120B A12B catalog menunjukkan `variants: none`; hanya variant `low` tersedia, tidak ada medium/high untuk diuji.
- **Root Cause:** Pembatasan catalog model penyedia.
- **Evidence:** `/data/home/.cache/opencode/models.json` — `nvidia/nemotron-3.5-super-vl-120b-a12b` variants: none; `model.json` variant: low.
- **Dampak:** Reasoning rendah dapat memengaruhi keputusan pemanggilan tool.
- **Prioritas:** P1
- **Solusi:** Tetap gunakan `low` sebagai utama (belum ada alternatif teruji); Ollama `llama3.2:1b` sebagai cadangan lokal.
- **File Terdampak:** `/data/home/.config/opencode/opencode.json`, `/data/home/.local/state/opencode/model.json`
- **Dependency:** provider nvidia
- **Test Case:** Uji multi-step tool (Write→Read→Edit→Shell→Shell) 5/5 sukses.
- **Status:** TERIDENTIFIKASI (batasan, bukan bug)
- **Commit Reference:** —

### RC-007 — Workflow/langgraph NOT VERIFIED (dependensi hilang)
- **Modul:** `app/workflow/v1_langgraph.py`
- **Deskripsi:** Modul workflow langgraph tidak dapat diverifikasi karena dependensi `langgraph` dan `langchain` tidak terpasang di environment Instabox 2.
- **Root Cause:** Dependensi paket Python `langgraph` dan `langchain` tidak terinstal (`ModuleNotFoundError`).
- **Evidence:** `.venv/bin/python -c "import langgraph"` → `ModuleNotFoundError: No module named 'langgraph'`; `test_langgraph_workflow.py` gagal dengan `assert None is not None` dan `AttributeError: 'NoneType' object has no attribute 'invoke'`.
- **Dampak:** Workflow orchestration via langgraph tidak dapat diuji di environment ini; risiko jika fitur workflow dipakai di produksi tanpa dependensi.
- **Prioritas:** P1
- **Solusi:** Instal `langgraph` dan `langchain` jika fitur workflow diperlukan, atau tandai workflow/langgraph sebagai optional. Verifikasi ulang setelah dependensi tersedia.
- **File Terdampak:** `app/workflow/v1_langgraph.py`, `tests/test_langgraph_workflow.py`
- **Dependency:** langgraph, langchain
- **Test Case:** test_langgraph_workflow.py (gagal karena dependensi hilang)
- **Status:** NOT VERIFIED (dependensi hilang, bukan bug kode)
- **Commit Reference:** —

## 3. Catatan
- Semua file cadangan/backup dipertahankan (Bab XVIII aturan 5).
- Tidak ada file dihapus dalam audit ini.
- Hasil verifikasi P1-04: 48 tes lulus (devcore, developer_core, context, memory, policy, trust, evaluation, observability, document tools, mcp stdio), 2 tes gagal karena environment (tidak ada knowledge base / dependensi), bukan regresi kode.

File terkait: NUSANTARA_AI_ARCHITECTURE_MAP.md, NUSANTARA_AI_ENGINEERING_BACKLOG.md.
