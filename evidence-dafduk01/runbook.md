# Runbook — Nusantara V1 Pilot DAFDUK-01 (Windows & Linux)

## 1. Prasyarat
- Backend 8000, Frontend 5180, Ollama 11434 (hanya loopback 127.0.0.1, tidak dibuka ke publik).
- Python venv di `backend/venv`, Ollama terpasang dengan model `llama3.2:1b`.
- Berkas PDF DAFDUK-01: `/data/home/DAFDUK_01.pdf` (SHA-256 `99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405`, 2 halaman, berskema scan).

## 2. Menyalakan layanan (satu entri untuk Windows dan Linux)
Masuk ke direktori repo `nusantara-vps`, pastikan `.env` ada (salin dari `.env.example` jika perlu), lalu:

### Linux
```bash
cd /data/home/nusantara-vps
./start-linux.sh
```
Backend: `http://127.0.0.1:8000` (via `uvicorn --app-dir backend app.main:app`)
Frontend: `http://127.0.0.1:5180` (proxy Vite ke backend 8000)
Ollama: `http://127.0.0.1:11434` / `llama3.2:1b`

### Windows
```bat
cd \path\to\nusantara-vps
start-windows.bat
```
Backend: `http://127.0.0.1:8000` (via `uvicorn --app-dir backend app.main:app`)
Frontend: `http://127.0.0.1:5180`

Kedua skrip menjalankan **sama** entri kanonik (`uvicorn --app-dir backend app.main:app`). Tidak ada server LiA paralel.

## 3. Verifikasi cepat (smoke)
```bash
curl -s http://127.0.0.1:8000/v1/health          # harus {"status":"ok"}
curl -s http://127.0.0.1:8000/v1/health/ready     # knowledge_database ok, provider ok
curl -s -X POST http://127.0.0.1:8000/v1/chat -H 'Content-Type: application/json' \
  -d '{"input":"Biaya pembuatan KTP-el baru?","session_id":"web-00000000-0000-0000-0000-000000000001"}'
# harus mengembalikan "gratis", grounded, citasi DAFDUK_01 halaman 1
```

## 4. Jalankan uji golden DAFDUK-01
```bash
cd /data/home/nusantara-vps
python3 /tmp/golden_run.py   # 20 skenario, tulis golden-dafduk01.jsonl
```
Hasil ditangkap di `evidence-dafduk01/golden-dafduk01.jsonl`.

## 5. Jalankan tes regresi
```bash
cd /data/home/nusantara-vps
python -m pytest -q tests/test_chat_contract.py tests/test_v1_sop_boundary.py
```
Catat exit code dan jumlah lulus/gagal.

## 6. Uji Ollama tidak tersedia
Matikan proses `ollama`, lalu periksa `/v1/health/ready` (provider melaporkan unavailable/degraded) dan kirim pertanyaan faktual DAFDUK-01 — jawaban tetap dihasilkan dari evidence (fast path tanpa model). Nyalakan kembali Ollama setelah selesai.

## 7. Port sudah terpakai
Jika port 8000 sudah digunakan, uvicorn akan gagal melampirkan dan mencetak kesalahan ke log tanpa mematikan proses lain. Gunakan proses lain atau port yang berbeda.

## 8. Lokasi bukti
Semua bukti disimpan di `evidence-dafduk01/`:
- `manifest.json` — commit, platform, port, model, hash PDF, versi indeks.
- `acceptance.json` — Gate A/B/C per platform.
- `golden-dafduk01.jsonl` — hasil per skenario.
- `regression_result.json` — hasil tes regresi.
- `startup_health_evidence.txt` — bukti startup/health.
- `restart_evidence.json` — bukti persistensi setelah restart.
- `runbook.md`, `rollback.md` — berkas ini dan prosedur rollback.

PDF internal, kredensial, log mentah dan basis data warga disimpan di lokasi yang diotorisasi (tidak termasuk dalam bukti yang diserangankan).
