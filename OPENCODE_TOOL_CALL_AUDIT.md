# OPENCODE_TOOL_CALL_AUDIT.md
NUSANTARA – OPENCODE LOOP PREVENTION & TOOL-CALL RELIABILITY CONTRACT
ID: NUS-OPENCODE-RELIABILITY-001 | Prioritas: P0 – Critical
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: mcp-nusantara | Pilot: DAFDUK-24

## 1. Cakupan Audit
Periksa format tool_calls dan arguments, streaming/parsing respons model, eksekusi tool dan pengembalian tool result, konfigurasi agen/system prompt, limit konteks/token/compaction, penggunaan Write/Edit/Read/Shell, dan riwayat looping.

## 2. Konfigurasi Model dan Provider
| Item | Nilai | Sumber |
|------|-------|--------|
| Model utama | nvidia/nemotron-3.5-super-vl-120b-a12b | model.json + log |
| Provider | nvidia (OpenAI-kompatibel tool-calling) | log `providerID=nvidia` |
| Runtime LLM | ai-sdk | log `llm.runtime=ai-sdk` |
| Reasoning variant | low | model.json |
| API key | Tersimpan auth.json (di-redaksi) | auth.json |
| Model lokal cadangan | Ollama llama3.2:1b @ 127.0.0.1:11434, capability: tools | curl /api/tags |
| MCP server 1 | open-computer-use (connected) | `opencode mcp list` |
| MCP server 2 | instabox (connected) | `opencode mcp list` |

Provider API menggunakan format OpenAI tool-calling (`tool_calls` dengan `id`, `type:function`, `function.name`, `function.arguments`). Model Nemotron mendukung native dan streaming tool calling melalui ai-sdk.

## 3. Format tool_calls dan Argument (bukti)
Respon model yang valid berupa:
```
{ "id": "...", "type": "function", "function": { "name": "<tool>", "arguments": "{...}" } }
```
Argument dikirim sebagai JSON. Model tidak selalu menghasilkan JSON valid — terputuh/kosong saat API error (ECONNRESET/Bad Gateway/Too Many Requests).

## 4. Streaming dan Parsing Respons Model
Log menunjukkan proses stream per session:
```
message=stream providerID=nvidia modelID=nvidia/nemotron-3.5-super-vl-120b-a12b session.id=... agent=build mode=primary
message="llm runtime selected" llm.runtime=ai-sdk llm.provider=nvidia llm.model=...
```
Saat stream error, parsing gagal dan tool result tidak dikembalikan:
- ECONNRESET: socket tertutup tiba-tiba
- Bad Gateway: gateway upstream gagal
- Too Many Requests: rate limit (10 kali berturut-turut, satu session)

## 5. Eksekusi Tool dan Pengembalian Tool Result
Setiap panggilan tool dievaluasi oleh sistem permission OpenCode (contoh log):
```
message=evaluated permission=bash pattern="..." action.permission=* action.action=allow
message="touching file" file=...
```
Tool result dikembalikan ke model. Namun saat model error, tool tidak dieksekusi dan tidak ada tool result yang diterima model → agen tetap menunggu atau mengulang.

## 6. Konfigurasi Agen dan System Prompt
Agen berjalan dalam mode `build`, `agent=build`, `mode=primary`. System prompt menginstruksikan agen sebagai engineer full-stack. Tidak ada override system prompt yang menonaktifkan loop detection. Config `opencode.json` tidak mendefinisikan `model`, `maxSteps`, `temperature`, atau `systemPrompt`.

## 7. Limit Konteks, Output Token, dan Compaction
DB session memiliki kolom `time_compacting`, menunjukkan compaction ada. Namun tidak ada batas langkah (max steps) atau output token limit yang dikonfigurasi eksplisit di config. Session bisa mencapai ribuan message (2674) sebelum compaction/loop detection aktif.

## 8. Penggunaan Write/Edit/Read/Shell (validasi satu kali per tool)
Dilakukan dalam sesi ini, setiap tool dipanggil SATU KALI:

| Tool | Uji | Status | Bukti |
|------|-----|--------|-------|
| Write | Membuat `opencode-tool-validation.md` | PASS | File terbuat |
| Read | Membaca file yang sama | PASS | Konten cocok (22 baris) |
| Edit | Mengubah 2 baris status Shell/Git | PASS | Edit applied |
| Shell | `git status --short` | PASS | exit 0 |
| Git | `git status` repo mcp-nusantara | PASS | exit 0, working tree terlihat |

Tidak ada pemanggilan berulang. Tidak ada narasi teks yang dianggap sebagai pemanggilan tool berhasil.

## 9. Riwayat Session yang Looping (bukti)
prompt-history.jsonl (50 entri) menunjukkan pola user memaksa lanjut/berhenti berulang:
- `lanjutkan`, `berhenti`, `stop`, `kenapa looping`, `perbaiki tanpa looping`, `lakukan comit dan push`
Log opencode.log menampilkan `message=loop ... step=0..48 → exiting loop` di puluhan session, termasuk session yang experiencing "exiting loop" puluhan kali dalam satu hari.

## 10. Temuan Audit
1. Format tool_calls sudah OpenAI-kompatibel (via ai-sdk + nvidia).
2. Streaming bekerja saat API sehat; parsing gagal saat ECONNRESET/Bad Gateway/Too Many Requests.
3. Tool execution bergantung pada respons model yang valid; API error → tidak ada tool result.
4. Tidak ada batas langkah agent explisit di config OpenCode 1.19.6.
5. Loop detection bawaan aktif tetapi terlambat (step 48) dan tidak mencegah loop baru.
6. Model utama Nemotron terkena rate limit dan koneksi reset → pemicu utama repeated tool call.

File pendukung: OPENCODE_ROOT_CAUSE.md, OPENCODE_RELIABILITY_FIX.md, OPENCODE_REGRESSION_TEST.md, OPENCODE_FINAL_REPORT.md.
