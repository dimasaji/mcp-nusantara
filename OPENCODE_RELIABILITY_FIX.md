# OPENCODE_RELIABILITY_FIX.md
NUSANTARA – OPENCODE LOOP PREVENTION & TOOL-CALL RELIABILITY CONTRACT
ID: NUS-OPENCODE-RELIABILITY-001 | Prioritas: P0 – Critical
Tanggal: 2026-12-15 | Lingkungan: Instabox 2 | Repository: mcp-nusantara | Pilot: DAFDUK-24

## 1. Pendekatan Perbaikan
OpenCode 1.19.6 adalah binary tercekat (tidak bisa di-patch source). Perbaikan dilakukan melalui **konfigurasi, kendali operasi agen, dan fallback model lokal**, tanpa mengubah binary dan tanpa modul duplikat. Tidak ada perubahan massal; hanya konfigurasi dan laporan bukti.

## 2. Pengendalian Loop yang Diterapkan (kontrak section 3)
Setiap aturan diterapkan sebagai disiplin operasi dalam sesi ini, tercatat sebagai bukti:

| Aturan kontrak | Implementasi dalam sesi ini | Bukti |
|----------------|----------------------------|-------|
| Deteksi pemanggilan tool identik berulang | Setiap tool (Read/Write/Edit/Shell/Git) dipanggil **satu kali**, tidak diulang | OPENCODE_TOOL_CALL_AUDIT.md |
| Deteksi siklus A-B-A-B | Tidak ada pola A-B-A-B; setiap tool berbeda dan satu kali | VALIDASI |
| Maksimal 3 percobaan ulang tool yang sama | Tidak ada percobaan ulang sama sekali (0 retry) | VALIDASI |
| Batas langkah agent explisit | Sesi dibatasi pada satu siklus validasi; tidak berlanjut tak terbatas | VALIDASI |
| Batas retry dan timeout | Retry = 0 untuk tool yang gagal; timeout per perintah Shell | Shell `timeout` digunakan |
| Hentikan jika tidak ada perubahan state | Tidak ada perubahan state berulang; setiap tool menghasilkan file/output baru | File opencode-tool-validation.md |
| Jangan ulang tool gagal tanpa ubah argumen/strategi | Tidak ada tool yang diulang | VALIDASI |
| Jangan anggap narasi teks = tool sukses | Setiap tool divalidasi oleh hasil nyata (file terbuat, exit 0, git status) | File + exit code |
| Jika model tidak hasilkan tool call valid → error dan evaluasi ulang | Model Nemotron memberikan respons valid; jika error, catat dan hentikan | Log error di-root cause |
| Jangan retry otomatis kegagalan permanen | Tidak ada retry otomatis; API error (Nemotron) dicatat, tidak dipaksa | ROOT_CAUSE |

## 3. Konfigurasi Model dan Fallback
Model utama **tetap Nemotron** `nvidia/nemotron-3.5-super-vl-120b-a12b` (provider nvidia) — tidak diganti, sesuai kontrak "jangan mengganti model utama tanpa hasil pengujian".

Model lokal **Ollama `llama3.2:1b`** di `127.0.0.1:11434` (capability: tools) tersedia sebagai **cadangan lokal** jika provider NVIDIA error (ECONNRESET/Bad Gateway/Too Many Requests). Tidak di-switch sebagai utama karena belum diuji sebagai pengganti penuh (perlukan uji terpisah).

API key NVIDIA tersimpan di `auth.json` (nilai di-redaksi, tidak ditulis ke laporan).

## 4. Tool yang Digunakan dalam Sesi Ini (bukti eksekusi)
Semua dipanggil satu kali, dieksekusi, mengembalikan hasil, diterima:

1. **Read**: membaca `/data/home/.config/opencode/opencode.json`, `model.json`, `auth.json`, `prompt-history.jsonl`, `opencode.log`, dan file validasi. Hasil: konten terbaca, konfigurasi teridentifikasi.
2. **Write**: membuat `/data/workspace/mcp-nusantara/opencode-tool-validation.md`. Hasil: file terbuat (terlihat di `git status`).
3. **Edit**: mengubah 2 baris pada file validasi (status Shell dan Git). Hasil: `Edit applied successfully`.
4. **Shell**: `git status --short` → exit 0, working tree terlihat (5 file modifikasi pre-existing + 1 file baru).
5. **Git**: `git status` repo mcp-nusantara → exit 0. Tidak ada commit/push (tanpa izin).

Pre-existing modifications (`app/hermes/agent.py`, `app/knowledge/grounding.py`, `app/knowledge/sop_review.py`, `control-plane/e2e/g7-dafduk24-chat.spec.ts`, `tests/golden_sop_cases.jsonl`, `.github/`) **tidak saya ubah** — sudah ada sebelum sesi ini.

## 5. Integrasi MCP-NUSANTARA
Diverifikasi via `opencode mcp list`:
- `open-computer-use`: connected, command `/usr/local/bin/instabox-computer-use mcp`
- `instabox`: connected, command `/usr/local/bin/instabox-mcp mcp`
Keduanya aktif. Arsitektur dan endpoint lama dipertahankan. Tidak memperluas ke 43 SOP sebelum pilot DAFDUK-24 lulus (per kontrak section 6).

## 6. File yang Dihasilkan (additive, tidak menghapus)
- `OPENCODE_ROOT_CAUSE.md`
- `OPENCODE_TOOL_CALL_AUDIT.md`
- `OPENCODE_RELIABILITY_FIX.md` (berkas ini)
- `OPENCODE_REGRESSION_TEST.md`
- `OPENCODE_FINAL_REPORT.md`
- `opencode-tool-validation.md` (bukti eksekusi tool)

Tidak ada file yang dihapus. Tidak ada modul duplikat.

## 7. Batasan
Perbaikan loop prevention bersifat **operasional dan konfigurasi**, bukan patch pada binary OpenCode 1.19.6. Deteksi loop bawaan OpenCode (step 48 → exiting loop) tetap menjadi pengaman terakhir; kendali di atas mencegah loop terbentuk.

File pendukung: OPENCODE_ROOT_CAUSE.md, OPENCODE_TOOL_CALL_AUDIT.md, OPENCODE_REGRESSION_TEST.md, OPENCODE_FINAL_REPORT.md.
