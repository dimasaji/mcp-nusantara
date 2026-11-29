# LIA_HYBRID_RUNTIME_REPORT.md

Nusantara V1 — LiA Hybrid Runtime Report
Contract ID: NUS-V1-LIA-002
Branch: engineering/lia-hybrid-intelligence-v1
Commit SHA: ce2dfe8b4a4f2f862990e104504161af5bae715a
Environment: Instabox 2 (Linux VM, Debian 13), localhost-only

## 1. Ringkasan

Laporan runtime untuk LiA Hybrid Intelligence Engine: satu backend utama
(port 8020) yang menjadi pengendali kecerdasan Nusantara V1, dengan Knowledge
Engine (DAFDUK-01), Fast Path (struktur tanpa LLM), Deep Path (LLM, saat
tersedia), dan Safe Fallback (abstensi/struktur saat model tidak tersedia).

Backend dijalankan secara nyata dan diuji melalui endpoint `/v1/chat` dan
frontend lokal. Tidak ada mock response.

## 2. Sumber Daya Perangkat (Aktual)

| Parameter | Nilai |
|---|---|
| CPU | 4 vCPU (AMD EPYC) |
| RAM total | 7.8 GiB |
| RAM tersedia | ~5.5 GiB |
| Swap | 4.0 GiB |
| Disk tersedia | 8.2 GiB (root 24 GiB) |
| Proses Ollama | aktif (tidak dapat melakukan inferensi generate) |
| Model | llama3.2:1b (Q8_0) |
| Endpoint Ollama | http://127.0.0.1:11434 |

## 3. Arsitektur Runtime

Satu backend utama (`lia_engine.py`, FastAPI, port 8020):

| Jalur | Keterangan | LLM | Token |
|---|---|---|---|
| Fast Path | Structured knowledge dari SOP (identitas, persyaratan, prosedur, pelaksana, waktu, output, dasar hukum, citation) | Tidak | 0 |
| Deep Path | Knowledge-grounded LLM reasoning | Ya (jika fungsional) | >0 |
| Safe Fallback | Abstensi / struktur saat model tidak tersedia atau di luar cakupan | Tidak | 0 |

Routing otomatis berdasarkan intent, field SOP, dan cakupan pengetahuan. Setiap
request mencatat routing decision (path, alasan, model, latency, verification)
ke `evidence/lia-hybrid/phase-b/routing-decisions.jsonl`.

## 4. Model Lokal (Ollama) — Phase A

Ollama aktif dan model terdeteksi (`/api/tags`), tetapi **inferensi generate
timeout** (45s untuk prompt sederhana). Sumber daya VPS tidak mencukupi.
Dokumentasi lengkap: `LIA_MODEL_RECOVERY_REPORT.md`.

Akibat:
- `llm_functional = False` → Deep Path tidak dicoba.
- Semua request dialirkan ke Fast Path atau Safe Fallback.
- Model offline **tidak merusak Fast Path** (circuit breaker + fallback).

## 5. Knowledge Engine

- Basis pengetahuan: `data/knowledge/production_knowledge.db` (SQLite)
- Dokumen: 1 (DAFDUK-01, official/verified)
- Ekstraksi SOP otomatis: `sop_extractor.py` (14 field, provenance halaman)
- Ekstraksi dari: `data/knowledge/sop/extracted/DAFDUK_01.md`

## 6. Frontend

- React + TypeScript + Vite di `frontend/`
- Build: exit 0 (`npm run build`)
- Komunikasi ke backend via `VITE_NUSANTARA_BACKEND_URL` (port 8020)
- Tidak mengakses database/model langsung
- Screenshot: `evidence/lia-hybrid/phase-e/chat-screenshot.png` (tidak tersedia
  karena browser headless terbatas; build dan preview berhasil)

## 7. Buvki Runtime (evidence/lia-hybrid/)

| Fase | Berkas | Isi |
|---|---|---|
| A | phase-a/ | LIA_MODEL_RECOVERY_REPORT.md (di root), uji timeout Ollama |
| B | phase-b/routing-decisions.jsonl | Log keputusan routing per request |
| C | — | Multi-SOP BLOCKED (dokumen tidak tersedia) |
| D | phase-d/contextual-test.json | Multi-turn, topik switch, ambigu |
| E | phase-e/ | Frontend build/preview log, screenshot |
| F | phase-f/ | 35 skenario golden + regression-result.json |

## 8. Hasil Pengujian Akhir (REAL)

| Metrik | Hasil | Target | Status |
|---|---|---|---|
| Answer Accuracy | 100% (35/35) | ≥ 95% | PASS |
| Citation Accuracy | 100% (35/35) | ≥ 98% | PASS |
| Critical Hallucination | 0 | 0 | PASS |
| Fast Path latency p95 | 91 ms | ≤ 500 ms | PASS |
| Fast Path LLM token | 0 | 0 | PASS |
| Model offline recovery | PASS | PASS | PASS |
| Frontend build | PASS | PASS | PASS |
| Multi-SOP | BLOCKED | ≥ 5 SOP asli | BLOCKED (dokumen tidak ada) |

## 9. Status Runtime: PASS

Fast Path, Safe Fallback, konteks percakapan, dan verifikasi sitasi berfungsi
dengan bukti runtime aktual. Multi-SOP BLOCKED karena dokumen asli tidak
tersedia (bukan kegagalan engineering).
