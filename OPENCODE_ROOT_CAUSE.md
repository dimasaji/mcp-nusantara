# OPENCODE_ROOT_CAUSE.md
NUSANTARA – OPENCODE LOOP PREVENTION & TOOL-CALL RELIABILITY CONTRACT
ID: NUS-OPENCODE-RELIABILITY-001 | Prioritas: P0 – Critical
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: mcp-nusantara | Pilot: DAFDUK-24

## 1. Ringkasan
OpenCode mengalami infinite loop, repeated tool calls, dan kegagalan eksekusi tool. Akar masalah bukan satu gejala, namun kombinasi ketidakstabilan provider model, perilaku retry model, dan tidak adanya batas langkah/state-change yang explisit. Semua temuan di bawah dibuktikan dengan log, database, dan riwayat session yang tersedia di mesin.

## 2. Versi dan Runtime (bukti)
| Item | Nilai | Sumber |
|------|-------|--------|
| OpenCode versi | 1.19.6 | `opencode --version` |
| Binary | `/data/home/.opencode/bin/opencode` (ELF 64-bit, not stripped) | `file` |
| Config | `/data/home/.config/opencode/opencode.json` | baca file |
| LLM runtime | `ai-sdk` | log opencode |
| Provider model utama | `nvidia` | log opencode |
| Model | `nvidia/nemotron-3.5-super-vl-120b-a12b` | log + model.json |
| Variant model | `low` | model.json |
| API key | Terkonfigurasi di `/data/home/.local/share/opencode/auth.json` (nilai di-redaksi) | baca file |
| DB session | `/data/home/.local/share/opencode/opencode.db` (486 MB) | ls |
| Log | `/data/home/.local/share/opencode/log/opencode.log` | baca file |
| Riwayat prompt | `/data/home/.local/state/opencode/prompt-history.jsonl` | baca file |
| Ollama | `127.0.0.1:11434`, model `llama3.2:1b`, capability `tools` | `curl /api/tags` |

Config `opencode.json` hanya mendaftarkan MCP server (`open-computer-use`, `instabox`); **tidak ada model/default provider di config** — model dipilih dari `model.json` (recent: nvidia/nemotron).

## 3. Bukti Infinite Loop (log)
OpenCode memiliki deteksi loop bawaan, tetapi deteksi itu **terlambat** (baris ke-48 baru keluar loop) dan loop kembali berulang di session yang sama.

Contoh log `message=loop` (terdapat puluhan session):
```
timestamp=... level=INFO run=1a1771ce message=loop session.id=ses_de5bafbf5ffeGuQXxeSrsr4rWM step=0
...
message=loop session.id=ses_de5bafbf5ffeGuQXxeSrsr4rWM step=48
message="exiting loop" session.id=ses_de5bafbf5ffeGuQXxeSrsr4rWM
```
Session `ses_de5bafbf5ffeGuQXxeSrsr4rWM` looping step 0 → 48 sebelum "exiting loop".

Session lain mengalami "exiting loop" berulang kali dalam satu hari (contoh `ses_d91cb479bffePUpo1IrgpezKNS`, `ses_d9309adc5ffeLMpYOjB2E84NXX`, `ses_da75dd31bffee656lWySctD33b` dengan puluhan baris "exiting loop" spanning 12–14 Desember 2026). Ini membuktikan loop **deteksi ada tapi tidak mencegah ulang**.

Jumlah message per session menunjukkan looping berat:
- `ses_dc3f4daafffecJDgGsxCAi3iLJ`: 2674 message
- `ses_dca9fe5ffffeMKTY41ngjWIDXt`: 1697 message
- `ses_dbb56c0abffe3VYk42al2p1Iin`: 1626 message
- `ses_dddd90cecffeJqf9u7cyhgZOk3`: 1294 message
- `ses_d9c577198ffe0QlxySFD31V9T1`: 1251 message

## 4. Bukti Kegagalan Provider / Model (Nemotron)
Log menunjukkan error berulang pada model utama Nemotron:
- `AI_APICallError: Cannot connect to API: ECONNRESET` (ses_de26768b0ffepwLDPxp0Eh1C7p)
- `AI_APICallError: Bad Gateway` (ses_dddd90cecffeJqf9u7cyhgZOk3)
- `AI_APICallError: Too Many Requests` — **10 kali berturut-turut** dalam satu session (ses_dca9fe5ffffeMKTY41ngjWIDXt)

Model cadangan `opencode/big-pickle` (free) juga gagal:
- `AI_APICallError: Free usage limit reached...`
- `AI_RetryError: Failed after 3 attempts. Last error: Free usage limit reached`

Ini membuktikan kegagalan tool disebabkan provider (jaringan/rate limit), bukan kode aplikasi mcp-nusantara.

## 5. Bukti Riwayat Session yang Looping (prompt-history.jsonl)
User berulang kali meminta penghentian dan perbaikan, menandakan agen tidak berhenti dan tidak menghasilkan progres:
- `lanjutkan` (×banyak)
- `berhenti` / `stop` (×banyak)
- `kenapa looping?` / `kenapa looping lagi perbaiki`
- `perbaiki tanpa looping`
- `lakukan comit dan push`
- `apakah looping? untuk tstnya`
- `tidak ada progresya agar manusia melihat`

## 6. Akar Masalah (Teknis)
1. **Provider Nemotron tidak stabil** (ECONNRESET, Bad Gateway, Too Many Requests) → panggilan tool gagal → agen mencoba ulang panggilan yang sama.
2. **OpenCode retry gagal hingga 3 kali** tanpa mengubah argumen/strategi (terlihat pada big-pickle `Failed after 3 attempts`).
3. **Tidak ada batas langkah agent explisit** sesuai versi OpenCode → loop dapat berjalan hingga step 48 baru terdeteksi.
4. **Tidak ada deteksi state change** → agen terus memanggil tool meski tidak ada perubahan state.
5. **Variant model `low`** (reasoning rendah) → keputusan pemanggilan tool kurang tepat.
6. **Tidak ada fallback otomatis** ke model lokal (Ollama tersedia tetapi tidak dikonfigurasi sebagai cadangan).

## 7. Kesimpulan
Loop tidak disebabkan oleh satu bug kode, tetapi oleh interaksi: provider error → retry panggilan identik → model tidak mengeluarkan tool call valid → agen terus melanjutkan (narasi teks dianggap sukses) → loop terbentuk hingga deteksi bawaan keluar di step 48, lalu user meminta `lanjutkan` dan loop mulai lagi.

File pendukung: OPENCODE_TOOL_CALL_AUDIT.md, OPENCODE_RELIABILITY_FIX.md, OPENCODE_REGRESSION_TEST.md, OPENCODE_FINAL_REPORT.md.
