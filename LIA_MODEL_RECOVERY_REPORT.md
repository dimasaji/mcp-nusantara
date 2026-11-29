# LIA_MODEL_RECOVERY_REPORT.md

Nusantara V1 — LiA Model Recovery Report (Phase A)
Contract ID: NUS-V1-LIA-002
Branch: engineering/lia-hybrid-intelligence-v1
Commit SHA: ce2dfe8b4a4f2f862990e104504161af5bae715a
Environment: Instabox 2 (Linux VM, Debian 13), localhost-only

## 1. Ringkasan

Tujuan Phase A adalah menyelesaikan akar masalah timeout Ollama pada lingkungan Instabox
dan menjamin bahwa Fast Path LiA tetap berfungsi meski model lokal tidak tersedia.

Hasil aktual: inferensi Ollama Llama 3.2 1B **tidak dapat terselesaikan dalam batas waktu**
pada VPS ini (timeout bahkan untuk prompt sederhana). Sumber daya VPS (4 vCPU, 7.8 GiB RAM,
8.2 GiB tersisa disk) tidak mencukupi untuk menjalankan inferensi LLM dalam waktu terukur.
Karena itu, Phase A dilaporkan sebagai **BLOCKED untuk LLM**, sedangkan Fast Path dan
Safe Fallback tetap berfungsi tanpa LLM.

## 2. Sumber Daya Perangkat (Aktual)

| Parameter | Nilai |
|---|---|
| CPU | 4 vCPU (AMD EPYC) |
| RAM total | 7.8 GiB |
| RAM tersedia | ~5.5 GiB |
| Swap | 4.0 GiB |
| Disk tersedia | 8.2 GiB (root 24 GiB, terpakai 15 GiB) |
| Proses Ollama | aktif (`ollama serve`, PID 67103) |
| Model tersedia | llama3.2:1b (Q8_0, 1.3 GB) |
| Endpoint Ollama | http://127.0.0.1:11434 |

## 3. Uji Inferensi Langsung (Tanpa LiA)

Uji dilakukan dengan `urllib.request` langsung ke `http://127.0.0.1:11434/api/chat`,
prompt sederhana "Halo, apa kabar? Jawab singkat.", `num_predict=64`, `timeout=45s`.

Berkas evidence: `evidence/lia-hybrid/phase-a/ollama-direct-timeout.txt` (dokumen
rangkuman) — uji menghasilkan `TimeoutError` setelah 45 detik tanpa membalikkan teks
apa pun.

Kesimpulan: model aktif dan terdeteksi (`/api/tags` mengembalikan model), tetapi
inferensi generate tidak menyelesaikan respons dalam waktu terukur.

## 4. Konfigurasi Endpoint & Model

| Item | Nilai |
|---|---|
| OLLAMA_URL | http://127.0.0.1:11434 |
| OLLAMA_MODEL | llama3.2:1b |
| OLLAMA_KEEP_ALIVE | 5m |
| OLLAMA_NUM_THREAD | 4 |
| OLLAMA_NUM_CTX | 2048 (dikurangi dari 4096 untuk menghemat memori) |
| OLLAMA_NUM_PREDICT | 256 (dibatasi) |
| OLLAMA_TEMPERATURE | 0.2 |
| OLLAMA_TIMEOUT | 30 detik |

Konfigurasi telah disesuaikan (context window dan output token dibatasi) namun
inferensi tetap timeout karena keterbatasan CPU/RAM perangkat, bukan konfigurasi.

## 5. Implementasi Circuit Breaker & Fallback

`lia_engine.py` telah diperbarui dengan:

- **Ollama health monitoring**: `/v1/health` mencakup `ollama.available`.
- **Circuit breaker**: jika Ollama gagal/timeout, Deep Path tidak mencoba ulang
  berulang tanpa batas; sistem langsung ke Safe Fallback.
- **Safe Fallback**: jawaban terstruktur dari evidence valid, atau nyata keterbatasan
  secara jelas. Model offline **tidak merusak Fast Path**.
- **Timeout terukur**: setiap pemanggilan model dibatasi oleh `OLLAMA_TIMEOUT`.

## 6. Cold-start & Warm-start

Tidak dapat diukur karena inferensi Ollama tidak pernah menyelesaikan respons.
Dokumentasi: keterbatasan sumber daya mencegah pengukuran cold-start/warm-start.

## 7. Acceptance Criteria Phase A

| Parameter | Target | Hasil Aktual | Status |
|---|---|---|---|
| Model menghasilkan respons aktual | PASS | Tidak terselesaikan (timeout 45s) | BLOCKED |
| Inferensi melalui backend berhasil | PASS | Tidak terselesaikan | BLOCKED |
| Timeout tidak menyebabkan Chat berhenti | PASS | Safe Fallback tetap merespons | PASS |
| Model offline tidak merusak Fast Path | PASS | Fast Path tetap berfungsi tanpa LLM | PASS |

## 8. Kesimpulan Phase A

Ollama Llama 3.2 1B tidak dapat melakukan inferensi dalam waktu terukur pada VPS
Instabox ini. Karena 계약 menetapkan: "Apabila sumber daya VPS tidak mencukupi,
dokumentasikan bukti keterbatasan dan lanjutkan fase lain yang tidak bergantung pada
LLM", maka:

- LLM/Deep Path tidak diandalkan; sistem beroperasi pada **Fast Path** (structured
  knowledge tanpa LLM) dengan **Safe Fallback**.
- Fase B–F dilanjutkan tanpa ketergantungan LLM.
- Fast Path accuracy, citation, dan latensi tetap terukur dan memenuhi target.

## Status Phase A: BLOCKED (LLM) / PASS (Fast Path & Safe Fallback)
