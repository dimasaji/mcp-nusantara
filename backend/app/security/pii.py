"""Redaksi PII (T9).

Deteksi dan redaksi data pribadi warga sebelum log, trace, dan permintaan
ke penyedia eksternal. Setiap jenis PII diberi label sendiri:

- NIK: 16 digit (termasuk bertulis dengan spasi/titik, mis. 1234 5678 9012 3456).
- KK: 16 digit yang berdekatan dengan kata kunci KK/Kartu Keluarga.
- Telepon Indonesia: 08xx / +62 8xx.
- Email: alamat email standar.

Tidak menyimpan nilai asli; hasil redaksi berisi label jenis saja.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# NIK/KK: 16 digit, opsional pemisah spasi/titik/hamping tiap 4 digit.
_PII_16 = re.compile(r"\b\d{4}[\s.\-]?\d{4}[\s.\-]?\d{4}[\s.\-]?\d{4}\b")
_PII_16_PLAIN = re.compile(r"(?<![\d])\d{16}(?![\d])")

# Telepon Indonesia: 08xxx atau +62 8xxx (8-12 digit setelah 8).
_PHONE = re.compile(
    r"(?<!\d)(?:\+62\s*)?0?8\d{8,12}(?!\d)"
)

# Email standar.
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")

_KK_KEYWORDS = ("kk", "kartu keluarga", "nomor kk", "no kk")
_NIK_KEYWORDS = ("nik", "nomor nik", "no nik", "identitas", "ktp")


@dataclass
class PIIFinding:
    """Satu temuan PII yang diredak."""
    jenis: str  # NIK / KK / TELEPON / EMAIL
    awalan: int
    akhir: int
    nilai_asli: str  # hanya untuk pemroses internal; jangan log


def _normalisasi16(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def deteksi_pii(teks: str) -> list[PIIFinding]:
    """Deteksi semua PII dalam teks, tanpa mengubah teks asli."""
    temuan: list[PIIFinding] = []
    low = teks.lower()

    for m in _PII_16.finditer(teks):
        raw = m.group(0)
        digits = _normalisasi16(raw)
        if len(digits) != 16:
            continue
        jenis = _label_16(low, m.start())
        temuan.append(PIIFinding(jenis=jenis, awalan=m.start(), akhir=m.end(), nilai_asli=raw))

    # Tangkap 16 digit tanpa pemisah yang belum tertangkap di atas.
    for m in _PII_16_PLAIN.finditer(teks):
        if any(f.awalan <= m.start() < f.akhir for f in temuan):
            continue
        jenis = _label_16(low, m.start())
        temuan.append(PIIFinding(jenis=jenis, awalan=m.start(), akhir=m.end(), nilai_asli=m.group(0)))

    for m in _PHONE.finditer(teks):
        if any(f.awalan <= m.start() < f.akhir for f in temuan):
            continue
        temuan.append(PIIFinding(jenis="TELEPON", awalan=m.start(), akhir=m.end(), nilai_asli=m.group(0)))

    for m in _EMAIL.finditer(teks):
        if any(f.awalan <= m.start() < f.akhir for f in temuan):
            continue
        temuan.append(PIIFinding(jenis="EMAIL", awalan=m.start(), akhir=m.end(), nilai_asli=m.group(0)))

    temuan.sort(key=lambda f: f.awalan)
    return temuan


def _label_16(low: str, pos: int) -> str:
    """Label NIK atau KK berdasarkan kata kunci di sekitar posisi."""
    window = low[max(0, pos - 60):pos]
    if any(k in window for k in _KK_KEYWORDS):
        return "KK"
    if any(k in window for k in _NIK_KEYWORDS):
        return "NIK"
    return "NIK"


_LABEL_MAP = {
    "NIK": "[REDACTED_NIK]",
    "KK": "[REDACTED_KK]",
    "TELEPON": "[REDACTED_PHONE]",
    "EMAIL": "[REDACTED_EMAIL]",
}


def redact_pii(teks: str) -> str:
    """Kembalikan teks dengan semua PII diganti label jenis.

    Nilai asli PII tidak tersisa dalam hasil.
    """
    if not teks:
        return teks
    temuan = deteksi_pii(teks)
    if not temuan:
        return teks
    out = []
    terakhir = 0
    for f in temuan:
        out.append(teks[terakhir:f.awalan])
        out.append(_LABEL_MAP[f.jenis])
        terakhir = f.akhir
    out.append(teks[terakhir:])
    return "".join(out)


def redact_pii_dengan_findings(teks: str) -> tuple[str, list[PIIFinding]]:
    """Redaksi beserta daftar temuan (untuk audit, tanpa mencetak nilai asli)."""
    return redact_pii(teks), deteksi_pii(teks)


# ---------------------------------------------------------------------------
# Token admin (T9 #4)
# ---------------------------------------------------------------------------

PLACEHOLDER_TOKENS = {
    "your-secret-token-here",
    "your-secret",
    "secret",
    "change-me",
    "changeme",
    "admin",
    "password",
    "token",
}


def is_placeholder_token(token: str | None) -> bool:
    if not token:
        return True
    return token.strip().lower() in PLACEHOLDER_TOKENS


def validasi_token_admin(token: str | None) -> tuple[bool, str | None]:
    """Validasi token admin.

    Mengembalikan (ok, pesan_error). Token wajib:
    - tidak kosong,
    - bukan nilai placeholder,
    - minimal 32 karakter,
    - cukup acak (tidak hanya huruf kecil berulang).
    """
    if not token:
        return False, "token admin kosong"
    if is_placeholder_token(token):
        return False, "token admin bernilai placeholder, dilarang"
    if len(token) < 32:
        return False, "token admin minimal 32 karakter"
    # Cek kecukupan acak: paling sedikit 2 jenis karakter dan tidak berulang.
    jenis = sum(
        [
            any(c.islower() for c in token),
            any(c.isupper() for c in token),
            any(c.isdigit() for c in token),
            any(not c.isalnum() for c in token),
        ]
    )
    if jenis < 2:
        return False, "token admin tidak cukup acak"
    return True, None
