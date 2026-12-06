# Runbook — DAFDUK-24 Fullstack Pilot (Windows & Linux)

## 1. Prasyarat
- Backend 8000, Frontend 5180, Ollama 11434 (hanya loopback 127.0.0.1).
- Python venv di `backend/venv`, model Ollama `llama3.2:1b` terpasang.
- Berkas sumber: `data/knowledge/source/DAFDUK_24_new24.{md,pdf}` dan `DAFDUK_23.{md,pdf}`.

## 2. Menyalakan layanan (satu entri untuk Windows dan Linux)
Masuk ke direktori repo `nusantara-vps`, pastikan `.env` ada, lalu:

### Linux
```bash
cd /data/home/nusantara-vps
./start-linux.sh
```
Backend: `http://127.0.0.1:8000` (via `uvicorn --app-dir backend app.main:app`)

### Windows
```bat
cd \path\to\nusantara-vps
start-windows.bat
```
Backend: `http://127.0.0.1:8000` (via `uvicorn --app-dir backend app.main:app`)

## 3. Smoke test
```bash
curl -s http://127.0.0.1:8000/v1/health                      # {"status":"ok"}
curl -s http://127.0.0.1:8000/v1/health/ready                # knowledge_database ok, provider ok
curl -s -X POST http://127.0.0.1:8000/v1/chat -H 'Content-Type: application/json' \
  -d '{"input":"Biaya KTP-el baru WNI dengan keterbatasan?","session_id":"web-00000000-0000-0000-0000-000000000001"}'
# harus mengembalikan "gratis", grounded, citasi DAFDUK_24
```

## 4. Jalankan evaluasi 13 skenario (WP5)
```bash
cd /data/home/nusantara-vps
python3 /tmp/wp5_eval.py      # tulis evidence-dafduk24/acceptance.jsonl
# harapan: 14/14 PASS
```

## 5. Jalankan tes regresi
```bash
cd /data/home/nusantara-vps
python -m pytest -q tests/test_chat_contract.py   # 3 lulus
```

## 6. Uji restart persistence
Matikan dan nyalakan kembali backend, lalu ulang pertanyaan fakta DAFDUK-24 — indeks tetap terbaca, jawaban konsisten.

## 7. Rollback
```bash
cd /data/home/nusantara-vps
git stash
git checkout 7391fa843f8f768e974fae473ea4abd848ab2015   # baseline audit
# verifikasi, lalu kembali:
git checkout engineering/dafduk24-e2e-v1
git stash pop
```

## 8. Lokasi bukti
`evidence-dafduk24/`: manifest.json, acceptance.jsonl, wp0_baseline_repro.jsonl, regression-report.md, runbook.md.

PDF internal, kredensial, log mentah dan basis data warga disimpan di lokasi yang diotorisasi.
