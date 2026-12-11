# Environment Variables — Nusantara V1 DAFDUK-24 Pilot

## Wajib (Runtime)

| Variabel | Contoh Nilai | Deskripsi |
|----------|--------------|-----------|
| `NUSANTARA_ADMIN_TOKEN` | `f9Sw7IkmyAU1TDCB7k6X2QSVh36kgjZCXuNA34f_s3M` | Token akses operator/admin |
| `NUS_DAFDUK24_PUBLICATION_FILE` | `/tmp/dafduk24-publication-final.json` | Path file publikasi DAFDUK-24 (JSON) |
| `LLM_PROVIDER` | `ollama` | Provider LLM (ollama/openrouter) |
| `LLM_BASE_URL` | `http://127.0.0.1:11434` | URL provider LLM |
| `LLM_MODEL` | `llama3.2:1b` | Model LLM |

## IndoBERT Worker

| Variabel | Contoh Nilai | Deskripsi |
|----------|--------------|-----------|
| `NUSANTARA_INDOBERT_PYTHON` | `/data/workspace/mcp-nusantara/nusantara-models/.venv/bin/python` | Python executable untuk worker IndoBERT |
| `NUSANTARA_INDOBERT_WORKER` | `/data/workspace/mcp-nusantara/nusantara-models/indobert_worker.py` | Path skrip worker IndoBERT |

## Kontrol Publikasi

| Variabel | Contoh Nilai | Deskripsi |
|----------|--------------|-----------|
| `NUSANTARA_CONTROL_PLANE_READ_ONLY` | `1` | Mode read-only (hanya bukti, tidak ada runtime penuh) |
| `NUSANTARA_SERVE_BUNDLE` | `1` | Serve frontend bundle dari dist |
| `NUSANTARA_FRONTEND_DIST` | `/path/to/frontend/dist` | Path frontend dist untuk production preview |

## Port & Host

| Variabel | Default | Deskripsi |
|----------|---------|-----------|
| `PORT` / `BACKEND_PORT` | `8000` | Port backend FastAPI |
| `FRONTEND_PORT` | `5180` | Port frontend development |
| `OLLAMA_PORT` | `11434` | Port Ollama lokal |

## Catatan

- `NUS_DAFDUK24_PUBLICATION_FILE` harus diatur sebelum backend di-start untuk mengaktifkan jalur publikasi DAFDUK-24.
- Tanpa variabel ini, `public_dafduk24.configured()` mengembalikan `False` dan chat publik akan mengembalikan "Informasi belum tersedia."
- File publikasi harus berisi `document_id`, `version_id`, `pdf_sha256`, `public_revision`, `procedure`, dan `duration` dengan `page` dan `block_id` yang valid terhadap halaman fisik PDF.
