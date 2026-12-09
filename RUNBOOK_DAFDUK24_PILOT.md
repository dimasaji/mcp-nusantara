# Runbook Nusantara V1 — DAFDUK-24 Pilot (Integrasi)
## Kontrak: NUS-V1-MCP-FULLSTACK-CLOSURE-003
## Tanggal: 7 Desember 2026 WIB
## Branch: work/dafduk24-pilot (baseline 65257c65)

---
## 1. Prasyarat

| Komponen | Versi | Catatan |
|----------|-------|---------|
| Python | 3.12.16 | Venv di `.venv/` |
| Node | 24.22.3 | di `control-plane/` |
| Ollama | llama3.2:1b | port 11434, CPU-only |
| Backend port | 8000 | FastAPI |
| Frontend port | 5180 | Vite dev / build |
| Ollama port | 11434 | Lokal model provider |

## 2. Instalasi (Linux)

```bash
# 1. Checkout baseline terverifikasi
git fetch --prune origin
git checkout 65257c6580f958a849d48f7d5427270c02812c66
git checkout -b work/dafduk24-pilot

# 2. Install Python deps
python -m pip install -e '.[dev,sop]'

# 3. Kompilasi
python -m compileall -q app

# 4. Install Node deps + build frontend
npm --prefix control-plane ci
npm --prefix control-plane run build

# 5. Jalankan tes terpilih (WP0)
python -m pytest -q tests/test_v1_sop_boundary.py tests/test_sop_review.py \
  tests/test_knowledge_pipeline_api.py tests/test_sop_source_pages.py \
  tests/test_retrieval_evidence_persistence.py tests/test_v1_response_projection.py \
  tests/test_v1_stream_transport.py tests/test_v1_knowledge_reuse_rebind.py

# 6. Jalankan tes WP1-WP4
python -m pytest -q tests/test_wp1_pdf_publication.py tests/test_wp2_chat_grounding.py \
  tests/test_wp3_smoke.py tests/test_wp4_dafduk24_scenarios.py

# 7. Frontend tes
npm --prefix control-plane test
```

## 3. Start / Stop Backend

```bash
# Start
python -m uvicorn app.api.routes:router --host 127.0.0.1 --port 8000

# Stop
# Ctrl+C atau kill proses uvicorn

# Health check
curl http://127.0.0.1:8000/health
```

## 4. Start / Stop Frontend

```bash
# Dev mode
npm --prefix control-plane run dev

# Production preview
npm --prefix control-plane run build
npm --prefix control-plane run preview  # port 5180
```

## 5. Smoke Test (sebelum dan sesudah restart)

```bash
python -m pytest -q tests/test_wp3_smoke.py
```

Kode status kegagalan:
- `EXIT=0`: semua lulus
- `EXIT!=0`: ada kegagalan, periksa output tes

## 6. Verifikasi Individual

| Tes | Perintah | Harapan |
|-----|----------|---------|
| WP0 selected | `python -m pytest -q tests/test_v1_sop_boundary.py ...` | 81/81 lulus |
| WP1 PDF pub | `python -m pytest -q tests/test_wp1_pdf_publication.py` | 12/12 lulus |
| WP2 chat | `python -m pytest -q tests/test_wp2_chat_grounding.py` | 15/15 lulus |
| WP3 smoke | `python -m pytest -q tests/test_wp3_smoke.py` | 6/6 lulus |
| WP4 scenarios | `python -m pytest -q tests/test_wp4_dafduk24_scenarios.py` | 3/3 lulus (kerangka) |
| Frontend | `npm --prefix control-plane test` | 218 lulus, 3 gagal (JSON hilang) |

## 7. DAFDUK-24 Pilot Status

| Item | Nilai |
|------|-------|
| PDF resmi | Tidak tersedia (BLOCKED_SOURCE) |
| Manifest | `control-plane/release-candidates/dafduk24-pilot-manifest.json` |
| Status pilot | Tidak dapat dieksekusi penuh tanpa PDF |
| Regresi DAFDUK-01 | Tertunda hingga pilot lulus |

## 8. Rollback

```bash
git checkout 65257c6580f958a849d48f7d5427270c02812c66
# Atau rollback ke commit b81bfd52 (lihat IMPLEMENTATION_GAP_REPORT.md)
```

## 9. Catatan

- Browser live, Ollama/Docling, dan PDF resmi belum dibuktikan pada SHA default (Linux only)
- Checkout Windows belum diperiksa
- 3 tes vitest gagal karena file JSON di `docs/reports/` hilang (jangan palsukan bukti)
- 101 tes backend gagal (pre-existing: autorisasi 38, kontrak chat 12, arsip hilang 30 error, model hilang 8, lainnya 13)
