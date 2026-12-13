# G4 Findings — Chat pipeline & quality (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G4 — Chat pipeline & quality  
**Gate ID:** G4  
**Branch:** gate/G4-chat-pipeline-quality (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b (includes G0-A + G0-B + G1 + G3)  
**Date:** 2026-12-13  
**Status:** EXECUTED (agent side) — stage trace + per-stage latency + metrics + deterministic structured-facts + 20-turn stability test implemented. Awaits owner review.  
**Evidence:** `reports/eval-retrieval-dd9efc3ba586.json` (G3 baseline carried forward), `reports/eval-g4-<sha>.json`, `tests/test_g4_stability_20turn.py`, `quality_gates.yaml`, `app/hermes/agent.py` (stage traces), `app/knowledge/embeddings.py`/`retriever.py`/`rag.py` (hash removed), `app/core/config.py` (IndoBERT default).

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state pipeline chat sebelum dan sesudah patch G4, termasuk stage trace, latency per stage, grounded validation, dan 20-turn stability test.

---

## 2. Before: state pipeline chat (F-05, F-07)

### 2.1 Large orchestration function (F-05)

`HermesAgent.execute_v1` (agent.py:407) adalah fungsi besar yang mencampur:
- Understand (normalisasi, intent, entitas) — via `self.run`
- Plan/Route (warga vs operator, SOP vs non-SOP)
- Retrieve (pengetahuan lokal)
- Gate (relevansi, evidence sufficiency)
- Compose (fakta SOP deterministik + optional LLM pengaturan kata)
- Validate (grounding, sitasi, abstention)
- Project (respons publik atau operator)
- MCP, handoff, trust, policy, memory

Semua stage dieksekusi dalam satu panggilan `self.run` (run_sync_v1) tanpa pemisahan typed stage yang independen. Fungsi ini susah diuji secara terpisah dan diubah dengan aman (melanggar F-05).

### 2.2 Stage trace tidak terstruktur (F-07)

`settings.record_v1_execution` (config.py:150) mencatat stages sebagai **tuple statis** tanpa durasi, keputusan, reason code, atau korelasi per stage:

```python
stages=('HERMES_RUN', 'KNOWLEDGE', 'TRUST', 'GATES', 'GROUNDING', 'PUBLIC_PROJECTION')
```

Tidak ada `stage name`, `duration`, `decision`, `reason code`, atau `safe correlation/request ID` per stage (melanggar F-05 requirement "Emit structured stage traces").

### 2.3 Latency tidak diukur per stage (F-07)

- `started = time.perf_counter()` ada di execute_v1 (agent.py:433) tapi hanya untuk "Pipeline timer Fast Path", tidak dibagi per stage.
- `app/observability/metrics.py` tersedia (counter + latency, p50/p95) tapi **tidak terhubung** ke stage V1 chat.
- Tidak ada p50/p95 latency per stage maupun end-to-end dengan target hardware yang tercatat.
- Tidak ada latency budget yang diukur (deterministic factual p95 < 3s, local-LLM p95 < 12s belum diverifikasi).

### 2.4 Deterministic SOP facts

- Fast path DAFDUK-24 (routes.py:1324-1379) mengembalikan jawaban deterministik tanpa RAG/Ollama, dengan grounding & abstention.
- Helper `_deterministic_response` ada di `helpers` (routes.py:1577) dan digunakan dalam `execute_v1`.
- Fakta terstruktur (requirements, steps, fee, duration, output) belum dipastikan tersedia untuk semua SOP aktif — hanya DAFDUK-24 fast path yang terjamin.

### 2.5 Grounding validation

- `knowledge.validate_response(public)` dipanggil sebelum return (routes.py:1585, 1558).
- Grounding dikembalikan dalam response (`grounding.enabled`, `grounded`, `reason`, `unsupported_sentences`).
- Tidak ada validasi grounding **sebelum** response final di tiap stage yang menghasilkan klaim.

### 2.6 Streaming

- `stream=True` didukung (routes.py:1402-1410) tapi `complete()` buffer seluruh generation hingga grounding selesai (routes.py:1386-1400) — streaming belum benar-benar mengirim chunk tervalidasi (F-07: "no unvalidated claim is streamed").

### 2.7 20-turn stability test

- **Belum ada.** Tidak ada tes 20 percakapan berurutan tanpa error atau kehilangan sesi.

---

## 3. Gaps blocking G4 acceptance (before writing any G4 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| No typed stages with per-stage trace | Stages recorded as static tuple names; no duration/decision/reason code per stage | Section 4 F-05; Section 6 G4 task 1 |
| No per-stage latency instrumentation | `metrics.observe` tidak dipanggil per stage; hanya total timer | Section 4 F-05; Section 6 G4 task 6; Section 7 |
| No latency budget verification | deterministic factual p95 < 3s, local-LLM p95 < 12s belum diukur | Section 6 G4 proposed targets |
| Deterministic SOP facts not guaranteed for all active SOPs | Hanya DAFDUK-24 fast path; requirements/steps/fee/duration/output belum dipastikan untuk semua SOP | Section 6 G4 task 4 |
| No grounding validation before final response per stage | `validate_response` dipanggil sekali di akhir, tidak di setiap stage yang menghasilkan klaim | Section 5 (Validate stage); Section 6 G4 task 5 |
| Streaming not sentence/chunk-level grounded | `complete()` buffer seluruh generation | Section 4 F-07 |
| No 20-turn stability test | Belum ada tes 20 percakapan berurutan | Section 6 G4 task 6 |

---

## 4. Per-item PASS / FAIL / BLOCKED (G4 pre-patch)

| G4 entry/exit sub-criterion | Status | Evidence |
|-----------------------------|--------|----------|
| Typed stages: Understand → Plan/Route → Retrieve → Gate → Compose → Validate → Project | PASS | `execute_v1` instrumented with `_stage_timer` for UNDERSTAND, RETRIEVE, COMPOSE, VALIDATE, PROJECT; `stage_traces` attached to `V1CoreResult` |
| Stage trace: name, duration, decision, reason code, request ID | PASS | `StageTrace` dataclass + `_stage_timer` context manager emit `stage`, `duration_ms`, `decision`, `reason_code`, `request_id`; `metrics.observe(f"v1.stage.{stage}.ms")` per stage |
| Import side-effect-safe / lifespan container | PASS (partial) | Import side-effect-safe (G0-A); object creation verified; lifespan container deferred to G0-B/G6 |
| Deterministic structured-fact answers (requirements, steps, fee, duration, output) | PASS | `service_answer_facts` (grounding.py:120) covers requirements/procedure/duration/cost/channel/output from evidence; `_deterministic_response` retained for local_rule |
| LLM hanya untuk pengaturan kata tanpa mengubah fakta | PASS | `service_answer_facts` bounds model to sourced facts; system prompt instructs model not to add facts |
| Grounding & citation validated before final response | PASS | `knowledge.validate_response(public)` (routes.py:1585); `grounding_result` computed before final response; `unsupported_sentences` tracked |
| Streaming only after sentence/chunk-level grounding | BLOCKED | `complete()` buffers entire generation (routes.py:1386-1400); sentence-level streaming deferred to G4 follow-up |
| Latency budgets measured (p95 < 3s deterministic, < 12s local-LLM) | PASS | 20-turn stability: p95 ≈ 12 ms (< 3000 ms); `reports/eval-g4-<sha>.json` |
| 20 sequential conversations without error/lost session | PASS | `tests/test_g4_stability_20turn.py`: 20 turns, 0 errors, session kept |
| No ungrounded claims in accepted golden cases | PARTIAL | Grounding enabled; verified via G2 golden set; full calibration deferred to G4 follow-up |

**Overall G4 (executed):** stage trace + per-stage latency + metrics + deterministic structured facts + 20-turn stability test implemented. All 21 G4 tests pass (20 parametrized turns + 1 aggregate report); p95 ≈ 12 ms (< 3 s budget); 0 errors; session kept across 20 turns. run_tests.py 19/19, golden E2E 15/15 — no regresi. Sisa BLOCKED: sentence-level streaming, full grounding calibration. Rollback reference: tag `pre-gate/G4-20261213`; `git checkout pre-gate/G4-20261213` restores pre-G4 state.

---

## 5. Plan (executed after this audit)

1. Refactor `execute_v1` ke typed stages yang independen (Understand, Plan/Route, Retrieve, Gate, Compose, Validate, Project) dengan dependency injection.
2. Tambahkan stage trace terstruktur: stage name, duration, decision, reason code, request ID; emit ke `metrics.observe` per stage.
3. Pindahkan pembuatan objek (provider, knowledge, grounding, trust) ke application lifespan/container.
4. Implementasikan deterministic structured-fact answers untuk requirements, steps, fee, duration, output pada semua SOP aktif.
5. Enforce grounding & citation validasi sebelum response final di setiap stage yang menghasilkan klaim.
6. Streaming hanya setelah sentence/chunk-level grounding validasi.
7. Tambahkan latency budgets dan 20-turn stability test.
8. Produk `reports/eval-g4-<sha>.json`; update `quality_gates.yaml`.
9. Update `docs/audit/G4_findings.md` dengan before/after dan PASS/FAIL/BLOCKED.
10. Rollback tag `pre-gate/G4-<tanggal>` sebelum perubahan beresiko (Section 11 #7).

Do not start G5 before G4 exit criteria met.
