# Rollback — Pilot DAFDUK-01 (NUS-V1-DAFDUK01-E2E-001)

## Titik rollback
SHA awal (sebelum perubahan ini): `9f00ee3f908998e647aa303b82e33e793bc7abe2`
(cabang kerja: `engineering/dafduk01-e2e-v1`, turunan `codex/restructure-20261124`)

## Cara melakukan rollback (checkout terpisah / lingkungan uji)
Jangan rollback di cabang kerja langsung kecuali diminta. Gunakan checkout terpisah:

```bash
cd /data/home/nusantara-vps
git stash                    # simpan perubahan kerja saat ini (opsional)
git checkout 9f00ee3f908998e647aa303b82e33e793bc7abe2   # kembali ke titik awal
# atau cabang pemulihan terpisah:
git checkout -b rollback-dafduk01 9f00ee3f908998e647aa303b82e33e793bc7abe2
```

## Mematikan layanan
```bash
pkill -f "uvicorn --app-dir backend app.main:app"   # backend
pkill -x ollama                                     # ollama (opsional)
```

## Verifikasi rollback
1. Pastikan tidak ada proses backend di port 8000.
2. Checkout titik awal berhasil (`git log --oneline -1` menunjukkan `9f00ee3f`).
3. (Opsional) Jalankan ulang tes regresi di checkout awal untuk membandingkan.
4. Setelah divalidasi, kembali ke cabang kerja: `git checkout engineering/dafduk01-e2e-v1` dan `git stash pop` (jika perubahan disimpan).

## File yang diubah dalam kontrak ini
- `backend/app/api/routes.py` — integrasi LiA fast path, request_id selalu dihasilkan, field route/abstained.
- `backend/app/hermes/agent.py` — hapus debug tulis ke `C:/...` (tidak aman di Linux), sertakan request_id dalam payload.
- `backend/app/lia_engine.py` — prioritas SOP pilot DAFDUK_01 untuk ktp_el, reklasifikasi "di luar knowledge" ke identitas layanan saat evidence tersedia, hindari grounding palsu pada instruksi/topik di luar cakupan.
- `frontend/src/api.ts` — terima field `request_id`, `route`, `abstained` (opsional) agar schema frontend tidak rusak.
- `start-linux.sh`, `start-windows.bat` — satu entri kanonik (`uvicorn --app-dir backend app.main:app`) untuk Windows dan Linux.
- `tests/test_chat_contract.py` — baru: uji kontrak respons.
- `golden-dafduk01.jsonl` — baru: 20 skenario golden DAFDUK-01.

Catatan: `backend/app/knowledge/engine.py`, `backend/app/knowledge/grounding.py`, `backend/app/security/v1_knowledge.py` sudah berubah dalam working tree sebelum kontrak ini dimulai (tidak diperubahan ini).
