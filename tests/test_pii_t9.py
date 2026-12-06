"""T9 — Privasi dan keamanan: redaksi PII dan token admin.

Tes tidak mencetak nilai PII asli ke luar; hanya memeriksa label redaksi
telah menggantikan nilai asli dan PII tidak muncul dalam log/redaksi.
"""

import pytest

from app.security.pii import (
    deteksi_pii,
    redact_pii,
    redact_pii_dengan_findings,
    is_placeholder_token,
    validasi_token_admin,
)


# ---------------- Redaksi PII ----------------

def test_redaksi_nik_16_digit_plain():
    out, find = redact_pii_dengan_findings("NIK 1234567890123456")
    assert "1234567890123456" not in out
    assert "[REDACTED_NIK]" in out
    assert len(find) == 1
    assert find[0].jenis == "NIK"


def test_redaksi_nik_dengan_spasi_dan_titik():
    for teks in ["NIK: 1234 5678 9012 3456", "NIK: 1234.5678.9012.3456"]:
        out, find = redact_pii_dengan_findings(teks)
        assert "1234" not in out.replace("[REDACTED_NIK]", ""), out
        assert "5678" not in out, out
        assert "9012" not in out, out
        assert "3456" not in out, out
        assert "[REDACTED_NIK]" in out
        assert len(find) == 1


def test_redaksi_kk_label_berbeda():
    teks = "KK 1234567890123456"
    out, find = redact_pii_dengan_findings(teks)
    assert "1234567890123456" not in out
    assert "[REDACTED_KK]" in out
    assert find[0].jenis == "KK"


def test_redaksi_telepon_indonesia():
    for teks in ["Hubungi 081234567890", "wa +62 81234567890"]:
        out, find = redact_pii_dengan_findings(teks)
        assert "081234567890" not in out
        assert "[REDACTED_PHONE]" in out
        assert any(f.jenis == "TELEPON" for f in find)


def test_redaksi_email():
    teks = "Email: warga@example.co.id"
    out, find = redact_pii_dengan_findings(teks)
    assert "warga@example.co.id" not in out
    assert "[REDACTED_EMAIL]" in out
    assert any(f.jenis == "EMAIL" for f in find)


def test_redaksi_berbagai_pii_dalam_satu_teks():
    teks = "NIK 1234 5678 9012 3456, telp 081234567890, email a@b.com"
    out = redact_pii(teks)
    assert "[REDACTED_NIK]" in out
    assert "[REDACTED_PHONE]" in out
    assert "[REDACTED_EMAIL]" in out
    assert "1234" not in out
    assert "081234567890" not in out
    assert "a@b.com" not in out


def test_redaksi_tidak_ada_pii_mengembalikan_asli():
    teks = "Syarat KTP-el: Kartu Keluarga dan Akta Kelahiran."
    assert redact_pii(teks) == teks


def test_redaksi_kosong():
    assert redact_pii("") == ""
    assert redact_pii(None) is None  # type: ignore[arg-type]


# ---------------- Token admin ----------------

def test_token_placeholder_ditolak():
    for t in ["your-secret-token-here", "secret", "admin", "password", None, ""]:
        ok, _ = validasi_token_admin(t)
        assert ok is False, t
    assert is_placeholder_token("your-secret-token-here") is True
    assert is_placeholder_token("") is True


def test_token_pendek_ditolak():
    ok, _ = validasi_token_admin("Abcdefghijklmnopqrstuvwx12")  # 28 char
    assert ok is False


def test_token_cukup_panjang_diterima():
    ok, _ = validasi_token_admin("xK9#mP2@vL7nQ4!wR8tY3uS6jH1fG5AbCd")
    assert ok is True


def test_token_hanya_huruf_berulang_ditolak():
    ok, _ = validasi_token_admin("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")  # 32 a
    assert ok is False
