# Runbook — DAFDUK-24 Single-SOP Pilot (Windows & Linux)

## 1. Prasyarat
- Backend 8000, Frontend 5180, Ollama 11434 (hanya loopback 127.0.0.1).
- Python venv di `backend/venv`, model Ollama `llama3.2:1b` terpasang.
- Berkas sumber: `data/knowledge/source/DAFDUK_24_new24.{md,pdf}`.
- Fakta terverifikasi: `data/knowledge/pilot/dafduk24_facts.json`.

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
# harus mengembalikan "gratis", grounded, citasi DAFDUK_24 halaman 1 blok biaya_1
```

## 4. Jalankan evaluasi 18 skenario (WP0 + R1-R5)
```bash
cd /data/home/nusantara-vps
python3 /tmp/wp0_replay.py      # 18/18 PASS, tulis evidence-dafduk24/single-sop/wp0_replay.jsonl
python -m pytest -q tests/test_r1_r5_closure.py   # 14 lulus
python -m pytest -q tests/test_chat_contract.py   # 3 lulus (DAFDUK-01 regresi)
```

## 5. Jalankan tes regresi
```bash
cd /data/home/nusantara-vps
python -m pytest -q tests/test_chat_contract.py tests/test_r1_r5_closure.py   # 17 lulus
```

## 6. Uji restart persistence
Matikan dan nyalakan kembali backend, lalu ulang pertanyaan fakta DAFDUK-24 — indeks
tetap terbaca, jawaban konsisten (S-13 PASS).

## 7. Rollback
```bash
cd /data/home/nusantara-vps
git stash                    # simpan perubahan kerja (opsional)
git checkout ec05d651f981e95daf61ab2f3bb91b2b804517d1   # baseline audit
# verifikasi, lalu kembali:
git checkout engineering/dafduk24-single-sop-v1
git stash pop                # jika perubahan disimpan
```

## 8. Lokasi bukti
`evidence-dafduk24/single-sop/`:
- manifest.json — commit, platform, port, model, hash PDF, versi indeks.
- acceptance.jsonl — hasil per skenario (scenario_id, expected, actual, route,
  request_id, sumber per klaim, hasil per gate, durasi, alasan gagal).
- wp0_replay.jsonl — hasil replay HTTP mentah.
- regression-report.md — perubahan penyebab, sebelum/sesudah, perintah dan exit code.
- runbook.md — berkas ini.

PDF internal, kredensial, log mentah dan basis data warga disimpan di lokasi yang diotorisasi.
