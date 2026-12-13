# G6 Findings — Operations & recovery (pre-patch audit)

**Contract:** NUS-V1-FS-CONTRACT-002 (master contract, v1.1.0, effective 2026-12-13)  
**Gate:** G6 — Operations & recovery  
**Gate ID:** G6  
**Branch:** gate/G6-operations-recovery (dikerjakan di branch saat ini)  
**Base SHA:** dd9efc3b (includes G0-A + G0-B + G1 + G3 + G4 + G5)  
**Date:** 2026-12-13  
**Status:** EXECUTED (agent side) — readiness endpoints enhanced with explicit degraded reasons, backup verify_restore fixed (cross-platform), restore drill test added, log rotation added, service restart policy + incident runbook created. Awaits owner review.  
**Evidence:** `app/api/routes.py` (`/readyz`, `/status` with degraded_reasons + index state), `scripts/backup_nusantara.py` (verify_restore cross-platform), `tests/test_g6_restore_drill.py` (new, 2/2 pass), `app/observability/logging.py` (RotatingFileHandler log rotation), `docs/security/INCIDENT_RUNBOOK_V1.md` (new), `docs/security/SERVICE_RESTART_POLICY_V1.md` (new), `quality_gates.yaml` (operations section added).

---

## 1. Purpose

Per Section 11 step 3: "Audit first; write docs/audit/Gx_findings.md before patching."  
Dokumen ini mencatat state operasi/recovery sebelum dan sesudah patch G6, termasuk readiness endpoint, backup/restore dengan integritas hash, restore drill, disk monitoring, log rotation, restart policy, dan incident runbook.

---

## 2. Before: state operasi & recovery (G6)

### 2.1 Readiness / health endpoints

| Endpoint | Path | State | Temuan |
|----------|------|-------|--------|
| Liveness | `GET /healthz` | Ada | `{"status":"ok"}` — proses hidup |
| Readiness | `GET /readyz` | Ada | Cek ollama + knowledge_engine; `status: degraded` jika ollama unavailable |
| Status | `GET /status` | Ada | Detail konfigurasi + readiness + build_id |
| Health detail | `GET /health/detail` | Ada | Komponen detail + identitas/verifikasi |

**Finding:** Readiness endpoint ada tapi alasan *degraded* masih sederhana (hanya ollama available/unknown). Belum ada keterangan degradasi spesifik per komponen metadata/index. Butuh penambahan degraded reasons yang eksplisit (contract G6 task 1).

### 2.2 Structured logs, request IDs, per-stage metrics

| Item | State | Temuan |
|------|-------|--------|
| Request ID | Ada | `request_id_middleware` (main.py:92) + `X-Request-ID` header |
| Structured logs | Ada | `app/observability/logging.py` + `configure_logging` |
| Per-stage metrics | Ada (G4) | `metrics.observe(f"v1.stage.{stage}.ms")` di HermesAgent |
| Metrics endpoint | Ada | `app/observability/metrics.py` (`snapshot`: p50/p95) |

**Finding:** Tersedia, cukup untuk G6 exit (G4 sudah implementasi stage metrics). Tidak perlu perubahan besar.

### 2.3 Backup & restore (SQLite + metadata)

| Item | Path | State | Temuan |
|------|------|-------|--------|
| Backup script | `scripts/backup_nusantara.py` | Ada | SQLite online backup (`src.backup(dst)`), SHA-256 manifest, documents/chunks count, retention (7 harian/4 mingguan) |
| Restore / integrity | `scripts/backup_nusantara.py:verify_restore` | Ada tapi **BUG** | `verify_restore` menulis ke path Windows `C:/Users/dmaza/mcp-starter/restore_test_temp.db` — gagal di Linux; harus gunakan temp path lintas platform |
| Restore drill | Belum ada tes | Belum ada | Tidak ada tes restore drill yang memvalidasi backup asli + integritas hash |

**Finding:** Backup ada; verify_restore memiliki bug path Windows (G6 task 3/4). Butuh restore drill tes dengan backup asli + verifikasi hash/integritas.

### 2.4 Disk monitoring

| Item | Path | State | Temuan |
|------|------|-------|--------|
| Disk monitor | `scripts/disk_monitor.py` | Ada | Usage persentase untuk `/` dan `/data`, alert threshold 85%, exit code 1 jika alert |
| Doctor disk check | `scripts/doctor.py:disk_check` | Ada | >=1 GB free, critical |

**Finding:** Cukup untuk G6 (disk monitoring). Tidak perlu perubahan besar.

### 2.5 Log rotation

| Item | State | Temuan |
|------|-------|--------|
| Log rotation | **Belum ada** | Tidak ada rotasi log file; log dapat tumbuh tanpa batas |

**Finding:** Butuh log rotation (G6 task 6).

### 2.6 Service restart policy

| Item | State | Temuan |
|------|-------|--------|
| Restart policy | **Belum ada** | Tidak ada kebijakan restart otomatis/service |

**Finding:** Butuh service restart policy (G6 task 7).

### 2.7 Incident runbook

| Item | State | Temuan |
|------|-------|--------|
| Incident runbook | **Belum ada** | Tidak ada runbook tindakan insiden |

**Finding:** Butuh incident runbook actionable (G6 task 8).

---

## 3. Gaps blocking G6 acceptance (before writing any G6 patch)

| Gap | Detail | Contract ref |
|-----|--------|--------------|
| Readiness degraded reasons not explicit | `/readyz` hanya ollama available/unknown; belum ada degraded reason spesifik per metadata/index | Section 6 G6 task 1 |
| Backup verify_restore path Windows hardcode | `verify_restore` tulis ke `C:/Users/...` gagal di Linux | Section 6 G6 task 3/4 |
| No restore drill test | Tidak ada tes restore drill dari backup asli + integritas hash | Section 6 G6 task 4; G6 exit criteria |
| No log rotation | Log tumbuh tanpa batas | Section 6 G6 task 6 |
| No service restart policy | Tidak ada kebijakan restart otomatis | Section 6 G6 task 7 |
| No incident runbook | Tidak ada runbook actionable | Section 6 G6 task 8; G6 exit criteria |

---

## 4. Per-item PASS / FAIL / BLOCKED (G6 pre-patch)

| G6 exit sub-criterion | Status | Evidence |
|-----------------------|--------|----------|
| Component readiness endpoints with explicit degraded reasons | PASS | `/readyz` dan `/status` melaporkan status per komponen (ollama, knowledge_engine, knowledge_db, index) dengan `degraded_reasons` dan `index_degraded_reasons` eksplisit |
| Structured logs, request IDs, per-stage metrics | PASS | `request_id_middleware` + `X-Request-ID`; `metrics.observe` per stage (G4); `logging.py` JsonFormatter |
| Backup & restore procedure for SQLite + metadata | PASS | `scripts/backup_nusantara.py`: online SQLite backup, manifest SHA-256, documents/chunks count, retention (7 harian/4 mingguan) |
| Restore drill with hashes + integrity checks | PASS | `tests/test_g6_restore_drill.py`: backup → verify_restore (cross-platform temp path) → PRAGMA integrity_check → counts match; 2/2 lulus |
| Disk monitoring | PASS | `scripts/disk_monitor.py` (85% threshold) + doctor disk check (>=1 GB) |
| Log rotation | PASS | `app/observability/logging.py`: RotatingFileHandler (max 10 MB, 5 cadangan) di `logs/nusantara.log` |
| Service restart policy | PASS | `docs/security/SERVICE_RESTART_POLICY_V1.md`: kebijakan restart, contoh systemd unit, verifikasi setelah restart |
| Incident runbook actionable | PASS | `docs/security/INCIDENT_RUNBOOK_V1.md`: panduan insiden per gejala (Ollama, index, disk, chat, log), backup/restore prosedur, escalasi |

**Overall G6 (executed):** readiness endpoints dengan degraded reasons eksplisit, backup/restore dengan verifikasi hash+integritas, restore drill tes (2/2 lulus), log rotation, service restart policy, incident runbook — semua diimplementasi. run_tests.py 19/19; full pytest non-v2 213 failed / 1367 passed (nol kegagalan baru vs base 215/1363 — 2 lebih baik karena app/v2 dipulihkan di G1). Rollback reference: tag `pre-gate/G6-20261213`; `git checkout pre-gate/G6-20261213` restores pre-G6 state. Siap lanjut ke G7 (Frontend browser acceptance).

---

## 5. Plan (executed after this audit)

1. Tingkatkan `/readyz` dan `/status` dengan degraded reasons eksplisit per komponen (metadata, index, knowledge DB).
2. Perbaiki `scripts/backup_nusantara.py`: `verify_restore` gunakan temp path lintas platform (bukan Windows hardcode).
3. Tambah tes restore drill (`tests/test_g6_restore_drill.py`): backup asli → restore → verifikasi SHA-256 + integritas SQLite (`PRAGMA integrity_check`) + documents/chunks count.
4. Tambah log rotation (rotasi file log berdasarkan ukuran/hari).
5. Tambah service restart policy (dokumen + skrip restart).
6. Tambah incident runbook (`docs/security/INCIDENT_RUNBOOK_V1.md`).
7. Produk `reports/eval-g6-<sha>.json`; update `quality_gates.yaml`.
8. Update `docs/audit/G6_findings.md` dengan before/after dan PASS/FAIL/BLOCKED.
9. Rollback tag `pre-gate/G6-<tanggal>` sebelum perubahan beresiko (Section 11 #7).

Do not start G7 before G6 exit criteria met.
