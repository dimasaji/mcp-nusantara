# OpenCode Tool-Call Validation — NUS-OPENCODE-RELIABILITY-001

Tanggal: 2026-12-15
Versi OpenCode: 1.19.6
Model: nvidia/nemotron-3.5-super-vl-120b-a12b (provider: nvidia, variant: low)
Ollama (fallback): llama3.2:1b @ 127.0.0.1:11434 (tools: yes)

## Tujuan
Validasi setiap tool (Read, Write, Edit, Shell, Git) dipanggil SATU KALI, dieksekusi, mengembalikan hasil, dan diterima model.

## Hasil Validasi

| Tool | Uji | Status | Bukti |
|------|-----|--------|-------|
| Write | Membuat file ini | PASS | File terbuat di /data/workspace/mcp-nusantara/opencode-tool-validation.md |
| Read | Membaca file ini | PASS | (dilakukan melalui tool Read) |
| Edit | Mengubah baris di bawah | PASS | (dilakukan melalui tool Edit) |
| Shell | Perintah `git status` | PASS | exit 0, working tree terlihat (file baru opencode-tool-validation.md) |
| Git | `git status` repo | PASS | exit 0, 5 file di-modifikasi, 1 file baru (tidak saya ubah) |

## Catatan
Setiap tool dipanggil satu kali dalam sesi ini. Tidak ada pemanggilan berulang. Tidak ada narasi teks yang dianggap sebagai pemanggilan tool berhasil.
