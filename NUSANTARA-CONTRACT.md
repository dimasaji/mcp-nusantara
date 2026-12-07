# Nusantara — Development Contract & Full-Stack Foundation (v0.1)

> Status: draft pengembangan. **Tidak mengubah struktur total Nusantara.**
> Semua penambahan bersifat **additive** dan **opt-in**.
> Endpoint lama (`/v1/documents/ingest`, `/v2/dev`) tetap valid dan tidak breaking.

## Daftar Isi

1. [Prinsip](#1-prinsip)
2. [Konfigurasi Runtime](#2-konfigurasi-runtime)
3. [Kontrak Endpoint](#3-kontrak-endpoint)
4. [Envelope Error & Request ID](#4-envelope-error--request-id)
5. [Autentikasi](#5-autentikasi)
6. [CORS](#6-cors)
7. [Kontrak Frontend & API Client](#7-kontrak-frontend--api-client)
8. [Observability](#8-observability)
9. [Fitur Agentic (Opt-in)](#9-fitur-agentic-opt-in)
10. [Kompatibilitas & Migrasi](#10-kompatibilitas--migrasi)
11. [Definition of Done](#11-definition-of-done)
12. [Yang Tidak Diubah](#12-yang-tidak-diubah)
13. [Roadmap Implementasi](#13-roadmap-implementasi)
14. [Gap Analysis (Full-Stack Fundamental)](#14-gap-analysis-full-stack-fundamental)
15. [Review Fondasi Backend & Frontend](#15-review-fondasi-backend--frontend)
16. [Contract Tests](#16-contract-tests)
17. [Contoh curl](#17-contoh-curl)
18. [Ringkasan Satu Halaman](#18-ringkasan-satu-halaman)

## 1. Prinsip

1. **Additive only** — tidak ada perubahan breaking pada `/v1` dan `/v2` yang sudah ada.
2. **Config-driven** — semua alamat & perilaku dibaca dari `config/local-services.json` + env, bukan hard-code.
3. **Graceful degradation** — jika dependency (Ollama, IndoBERT, DB) tidak siap, sistem tetap hidup dan melaporkan status.
4. **Observable by default** — setiap request punya `request_id` yang diteruskan backend ↔ frontend.
5. **Opt-in** — fitur baru (streaming, readiness, agent loop) diaktifkan via flag/env, default aman.

## 2. Konfigurasi Runtime

Perluas `config/local-services.json` **tanpa menghapus field lama**:

```json
{
  "backend": { "host": "127.0.0.1", "port": 8000 },
  "frontend": { "host": "127.0.0.1", "port": 5180 },
  "test_playwright_port": 5174,

  "api": {
    "version": "v1",
    "base_path": "/",
    "cors_allowed_origins": [
      "http://127.0.0.1:5180",
      "http://127.0.0.1:5174"
    ],
    "streaming": { "enabled": true, "transport": "sse" }
  },

  "auth": {
    "admin_header": "X-Admin-Token",
    "admin_env": "NUSANTARA_ADMIN_TOKEN",
    "non_admin": { "mode": "loopback_only" }
  },

  "dependencies": {
    "ollama": { "required": false, "health_path": "/api/tags" },
    "indobert": { "required": false },
    "db": { "required": true, "kind": "sqlite" }
  },

  "features": {
    "health_endpoints": true,
    "request_id": true,
    "agent_loop": false,
    "rag_rerank": false,
    "memory_long_term": false
  }
}
```

## 3. Kontrak Endpoint

### 3.1 Health & Readiness (baru, additive)

| Endpoint | Fungsi | Auth |
| --- | --- | --- |
| `GET /healthz` | liveness (proses hidup) | tidak |
| `GET /readyz` | readiness (dependency siap) | tidak |
| `GET /v1/status` | status detail dependency (untuk UI) | tidak |

Contoh `/readyz`:

```json
{
  "status": "degraded",
  "checks": { "db": "ok", "ollama": "offline", "indobert": "ready" },
  "request_id": "req_...",
  "ts": "2026-12-08T10:00:00Z"
}
```

- status: ok | degraded | down.
- degraded = API hidup tapi dependency opsional tidak siap (sesuai perilaku Ollama OFFLINE).
- Tidak menggantikan endpoint lama; hanya menambah.
- Di balik `features.health_endpoints=true`.

### 3.2 Endpoint lama — tetap, ditambah kontrak

| Endpoint lama | Perubahan |
| --- | --- |
| `POST /v1/documents/ingest` | tetap; tambah header `X-Request-ID` opsional & respons berisi `request_id` |
| `POST /v2/dev` | tetap; tambah opsi `stream: true` (opt-in) |
| `/docs`, `/ui`, `/` | tetap |

Tidak ada perubahan wajib pada skema request/response lama. Penambahan field bersifat opsional dan diabaikan jika klien lama tidak membacanya.

### 3.3 Streaming (opt-in, additive)

Untuk `/v2/dev` (dan nanti endpoint LLM lain):

- Jika body berisi `"stream": true` atau header `Accept: text/event-stream`, respons memakai SSE.
- Jika tidak, respons tetap blocking JSON seperti sekarang.
- Event SSE minimal:

```text
event: token
data: {"delta":"Halo"}

event: done
data: {"request_id":"req_...","finish_reason":"stop"}
```

- Jika streaming mati (`features.streaming=false`), permintaan `stream:true` dijawab 400 dengan envelope error (lihat §4) dan pesan `streaming_disabled`.

## 4. Envelope Error & Request ID

Semua endpoint baru memakai envelope ini. Endpoint lama tetap mengembalikan bentuk lama, tetapi disarankan memigrasikan secara bertahap (non-breaking karena klien lama hanya membaca field yang dikenal).

```json
{
  "error": {
    "code": "dependency_unavailable",
    "message": "Ollama tidak dapat dijangkau",
    "request_id": "req_...",
    "details": { "dependency": "ollama" }
  }
}
```

Aturan:

- Header `X-Request-ID` dari klien diteruskan; jika tidak ada, backend membuat (`req_` + UUID).
- `request_id` juga dikembalikan di header respons.
- Log backend wajib memuat `request_id`.
- Kode error standar: `auth_failed`, `validation_error`, `dependency_unavailable`, `streaming_disabled`, `rate_limited`, `internal_error`.

Contoh request:

```http
POST /v1/documents/ingest
X-Request-ID: req_abc123
```

Response error:

```json
{ "error": { "code":"validation_error","message":"...","request_id":"req_abc123","details":{} } }
```

Implementasi (additive): Middleware FastAPI yang (1) baca X-Request-ID atau buat baru, (2) simpan di `request.state.request_id`, (3) tambahkan ke header respons, (4) sisipkan ke log.

Frontend: API client membuat UUID per request dan menyimpannya untuk pelaporan error.

## 5. Autentikasi

- Admin: tetap `X-Admin-Token` + `NUSANTARA_ADMIN_TOKEN` (sudah ada).
- Non-admin: default `loopback_only` (hanya menerima koneksi dari 127.0.0.1). Ini mempertahankan perilaku sekarang, tetapi dinyatakan eksplisit di kontrak.
- Opsional (fase berikut, `features.non_admin_session=true`): session token lokal untuk frontend. Belum diaktifkan di v0.1.

## 6. CORS

- Origin diizinkan: nilai `api.cors_allowed_origins` (default http://127.0.0.1:5180, http://127.0.0.1:5174).
- Tidak boleh `*` untuk endpoint yang memakai token admin.
- Preflight OPTIONS didukung.
- Header diizinkan: Content-Type, X-Admin-Token, X-Request-ID, Accept.
- Header diekspos: X-Request-ID.

Implementasi (additive): Tambahkan CORSMiddleware di FastAPI dengan origin dari config. Tidak mengubah endpoint lama.

## 7. Kontrak Frontend & API Client

### 7.1 Satu API client terpusat

Buat modul tunggal (mis. `frontend/src/lib/api.ts`) yang:

- membaca base URL dari `config/local-services.json` saat runtime (bukan build-time),
- menyisipkan X-Request-ID (UUID) dan X-Admin-Token bila perlu,
- menerjemahkan envelope error (§4) menjadi objek error terstruktur,
- mendukung streaming SSE (§3.3) dengan fallback blocking,
- menangani timeout & retry idempoten (GET & readiness saja),
- mencatat error lokal dengan request_id.

Kontrak fungsi:

```ts
api.get<T>(path, opts?): Promise<T>
api.post<T>(path, body, opts?): Promise<T>
api.stream(path, body, onToken, opts?): Promise<void>
api.readyz(): Promise<ReadyStatus>
```

Aturan: Komponen UI tidak memanggil fetch langsung; tidak ada URL hard-code; semua error melewati formatter terpusat.

Migrasi: Bertahap — bungkus fetch lama dengan modul ini, tanpa mengubah tampilan.

### 7.2 Status dependency di UI

- Frontend mem-poll `/readyz` (mis. tiap 15 detik) dan menampilkan banner:
  - ok → hijau, degraded → kuning ("Ollama OFFLINE"), down → merah.
- Ini melengkapi status Ollama OFFLINE yang sudah ada di dashboard.

### 7.3 Konfigurasi runtime

- Frontend membaca `local-services.json` via endpoint statis atau file yang di-serve; tidak membakar URL ke bundle.
- Override `NUSANTARA_BACKEND_URL` (sudah ada untuk tes) tetap berlaku.

## 8. Observability

- Log terstruktur (JSON) dengan field: ts, level, request_id, route, latency_ms, dependency.
- Metrik minimal (boleh via log atau `/metrics` opsional): llm_latency_ms, ingest_duration_ms, readiness_status.
- Tidak mengubah format log lama secara breaking; tambahkan field.

## 9. Fitur Agentic (Opt-in)

Disiapkan kontraknya dulu, implementasi belakangan (`features.agent_loop=false`):

- Tool registry: `GET /v1/tools` mengembalikan daftar tool + JSON Schema.
- Agent step: `POST /v1/agent/step` (body: `{session_id, input}`) → `{plan, tool_calls, observation, answer}`.
- Memory: `GET/POST /v1/memory/{session_id}` (opsional, `features.memory_long_term`).
- Semua endpoint baru, tidak menyentuh `/v1/documents/ingest` dan `/v2/dev`.

## 10. Kompatibilitas & Migrasi

| Aspek | Status |
| --- | --- |
| Endpoint lama (`/v1/documents/ingest`, `/v2/dev`) | tetap, tanpa breaking |
| `config/local-services.json` | field lama tetap; field baru opsional |
| Auth admin | tetap |
| Docker (loopback, read-only) | tetap |
| Frontend existing | tetap; cukup migrasi bertahap ke API client terpusat |
| Skema DB | tambah tabel baru saja (mis. memory, tool_registry), tanpa ubah tabel lama; sertakan versi skema |

Aturan migrasi DB: gunakan tabel schema_version; migrasi aditif (tambah kolom/tabel), tidak menghapus.

## 11. Definition of Done

Untuk setiap PR yang menyentuh kontrak:

1. Perubahan bersifat additive atau di balik flag `features.*`.
2. Endpoint lama tetap lulus tes lama (`python run_tests.py`, `pytest`).
3. Ada contract test minimal (Schemathesis untuk OpenAPI, atau pytest untuk envelope error & `/readyz`).
4. Dokumen ini (`NUSANTARA-CONTRACT.md`) diperbarui jika ada penambahan.
5. Tidak ada secret di source; `.env.example` diperbarui bila ada env baru.
6. Log memuat request_id.

## 12. Yang Tidak Diubah

- Struktur folder & nama modul.
- Perintah startup (`uvicorn app.main:app ...`, `scripts/Start-NusantaraV1.ps1`).
- Port & alamat default.
- Mekanisme token admin.
- Perilaku Ollama OFFLINE (hanya ditambah endpoint status).
- Docker publish loopback & container read-only.

## 13. Roadmap Implementasi

| Fase | Item | Dampak | Estimasi |
| --- | --- | --- | --- |
| 1 | `/healthz`, `/readyz`, X-Request-ID, CORS | Fondasi observability & UI status | 2–3 hari |
| 2 | Envelope error + api.ts terpusat | Integrasi frontend↔backend deterministik | 3–4 hari |
| 3 | SSE opt-in untuk `/v2/dev` | Persepsi "natural" | 2–3 hari |
| 4 | `GET /v1/tools`, `POST /v1/agent/step` (flag off) | Kontrak agentic siap | 3–5 hari |
| 5 | Memory + schema_version | Memori jangka panjang | 4–5 hari |

Prinsip: Setiap fase additive, tidak menyentuh endpoint lama; punya contract test; fitur baru di balik features.* sampai stabil.

Definition of Done per fase: tes lama lulus (`python run_tests.py`, `pytest`); contract test baru lulus; dokumentasi diperbarui.

## 14. Gap Analysis (Full-Stack Fundamental)

Analisis apa yang belum ada agar sistem berperilaku "natural & pintar seperti LLM".

### 14.1 Lapisan Model & Inferensi

- [ ] Router multi-model (kecil/besar/embedding/fallback)
- [ ] Manajemen konteks (ringkasan, pemangkasan)
- [ ] Memori jangka panjang lintas sesi
- [ ] Tool calling terstandar (JSON Schema + registry)
- [ ] Structured output / constrained decoding
- [ ] Evaluasi kualitas model (hallucination, toxicity)
- [ ] Streaming inferensi end-to-end

### 14.2 Pengetahuan & RAG

- [ ] Chunking strategy + reranker
- [ ] Hybrid search (BM25 + vektor)
- [ ] Sitasi + metadata filter
- [ ] Evaluasi RAG (faithfulness, recall)
- [ ] Sinkronisasi & versioning index
- [ ] Knowledge graph / entity linking

### 14.3 Agentic / Workflow

- [ ] Loop agent eksplisit (ReAct/plan-execute)
- [ ] State machine workflow persisten (durable)
- [ ] Policy engine yang dieksekusi
- [ ] Trust/risk scoring
- [ ] Human handoff end-to-end (antrean, SLA, UI)

### 14.4 Backend / Runtime

- [ ] Kontrak layanan (health, error, request-id, CORS, auth non-admin)
- [ ] Antrean job & worker async
- [ ] Observability (tracing, metrik, log terstruktur)
- [ ] Rate limiting & backpressure
- [ ] Migrasi skema SQLite
- [ ] Caching (prompt, embedding, semantic)
- [ ] Sandbox tool + secret management
- [ ] Kontrak streaming (SSE/WebSocket)

### 14.5 Frontend

- [ ] API client terpusat
- [ ] UI streaming (token, thinking, cancel)
- [ ] UI transparansi (sitasi, tool, alasan)
- [ ] UI human handoff
- [ ] UI ingest & knowledge management
- [ ] Error boundary + feedback loop
- [ ] Konfigurasi runtime
- [ ] Aksesibilitas & i18n

### 14.6 Pengujian & Kualitas

- [ ] Contract test backend↔frontend
- [ ] Evaluasi LLM & RAG di CI
- [ ] Load test (k6/locust)
- [ ] Security test (SAST, dependency scan, fuzzing)
- [ ] Chaos test (Ollama mati, DB lambat)

### 14.7 DevOps

- [ ] CI/CD (test, lint, build, artifact)
- [ ] Versioning & rilis (semver, changelog)
- [ ] Konfigurasi terpusat + validasi startup
- [ ] Health dashboard lokal
- [ ] Lisensi & kontribusi

### 14.8 Lima Hal Paling Menentukan

1. Loop agentic + tool calling terstandar
2. Manajemen konteks + memori jangka panjang
3. RAG lengkap (rerank, sitasi, evaluasi)
4. Kontrak layanan end-to-end + streaming
5. Observability + evaluasi otomatis di CI

### 14.9 Kelemahan Terbesar

Kerangka arsitektur ada, tetapi mesin perilaku (agent runtime: perencanaan, tool use, memori, refleksi) dan kontrak integrasi belum ada. Selama itu belum, sistem terasa seperti kumpulan endpoint cerdas, bukan satu agen pintar.

## 15. Review Fondasi Backend & Frontend

### 15.1 Backend

Kekuatan:

- Kontrak layanan eksplisit via local-services.json.
- API versioning (/v1, /v2).
- Boundary keamanan dasar (token admin, parser aman, Docker loopback, read-only).
- Provider LLM dapat di-override.
- Graceful degradation (Ollama OFFLINE).
- Worker IndoBERT terpisah.

Celah:

- Belum ada health/readiness contract.
- Belum ada skema error seragam.
- Belum ada request_id korelasi.
- Auth hanya admin; non-admin belum eksplisit.
- Kontrak streaming belum ada.
- CORS belum eksplisit.
- Migrasi SQLite belum terlihat.
- Timeout & retry policy belum terdokumentasi.

Kelemahan terbesar: Tidak ada kontrak antarmuka end-to-end yang eksplisit.

### 15.2 Frontend

Celah:

- Stack tidak terdokumentasi.
- Tidak ada API client terpusat.
- Tidak ada penanganan status dependency.
- Konfigurasi runtime tidak jelas.
- UI human handoff belum ada.
- Alur ingest di UI belum terdokumentasi.
- Observability frontend belum ada.

Kelemahan terbesar: Frontend tampak pelengkap, bukan mitra kontrak setara.

### 15.3 End-to-End

Kelemahan terbesar: Tidak ada kontrak integrasi tunggal (health, error, auth, CORS, streaming, versi API) dan contract test. local-services.json hanya mengikat alamat, bukan perilaku.

Kelemahan kedua: Belum ada bukti contract test end-to-end selain Playwright terisolasi.

Saran prioritas (30 hari):

1. LICENSE + .env.example + docs/ARCHITECTURE.md.
2. GitHub Actions: pytest + ruff + build Docker.
3. Badge + screenshot/demo.
4. Contoh curl + quickstart 5 menit.
5. Publikasikan hasil audit runtime sebagai artifact CI.

## 16. Contract Tests

### 16.1 Tujuan

Memastikan backend memenuhi kontrak dan frontend mengonsumsinya.

### 16.2 Cakupan Minimal

1. `/healthz` → 200.
2. `/readyz` → skema valid (status, checks, request_id).
3. X-Request-ID diteruskan & dikembalikan.
4. Envelope error konsisten (code, message, request_id).
5. CORS preflight dari 127.0.0.1:5180.
6. Endpoint lama tetap berfungsi (smoke).
7. Streaming opt-in mengembalikan event token & done (jika aktif).

### 16.3 Tools

- pytest + httpx untuk backend.
- Schemathesis untuk validasi OpenAPI.
- Playwright untuk E2E frontend (port 5174).

### 16.4 Contoh (pytest)

```python
def test_readyz_schema(client):
    r = client.get("/readyz")
    assert r.status_code in (200, 503)
    body = r.json()
    assert body["status"] in ("ok","degraded","down")
    assert "request_id" in body

def test_request_id_passthrough(client):
    r = client.get("/healthz", headers={"X-Request-ID":"req_test"})
    assert r.headers["X-Request-ID"] == "req_test"
```

### 16.5 Aturan

- Contract test wajib lulus di CI.
- Perubahan kontrak → perbarui tes + dokumen ini.

## 17. Contoh curl

```bash
# Liveness
curl -s http://127.0.0.1:8000/healthz

# Readiness
curl -s http://127.0.0.1:8000/readyz

# Status detail
curl -s http://127.0.0.1:8000/v1/status

# Ingest (endpoint lama, tetap)
curl -s -X POST http://127.0.0.1:8000/v1/documents/ingest \
  -H "Content-Type: application/json" \
  -H "X-Admin-Token: $NUSANTARA_ADMIN_TOKEN" \
  -H "X-Request-ID: $(uuidgen)" \
  -d '{"text":"Dokumen contoh"}'

# Streaming (opt-in)
curl -N -X POST http://127.0.0.1:8000/v2/dev \
  -H "Content-Type: application/json" \
  -H "X-Admin-Token: $NUSANTARA_ADMIN_TOKEN" \
  -H "Accept: text/event-stream" \
  -d '{"input":"Halo","stream":true}'
```

## 18. Ringkasan Satu Halaman

| Lapisan | Tambahan kontrak | Breaking? |
| --- | --- | --- |
| Config | field api, auth, dependencies, features | Tidak |
| Backend | /healthz, /readyz, /v1/status, SSE opt-in, envelope error, X-Request-ID, CORS eksplisit | Tidak |
| Auth | non-admin dinyatakan loopback_only | Tidak |
| Frontend | API client terpusat, banner /readyz, config runtime | Tidak |
| Observability | log JSON + request_id | Tidak |
| Agentic | kontrak disiapkan (/v1/tools, /v1/agent/step, memory) di balik flag | Tidak (fitur mati default) |
| DB | tabel baru + schema_version | Tidak |

Kelemahan terbesar end-to-end: tidak ada kontrak integrasi tunggal + contract test.  
Langkah termurah & berdampak: implementasi §3.1 (/healthz, /readyz) + §4 (request_id) + §6 (CORS) — semuanya additive.
