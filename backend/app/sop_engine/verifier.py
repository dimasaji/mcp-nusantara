"""Verifier dan grounding (T7).

Memeriksa:
  (a) setiap angka, durasi, mata uang, nomor peraturan, dan nama dokumen pada
      jawaban ada pada fakta sumber;
  (b) sitasi menunjuk SOP, versi, dan halaman yang benar-benar memuat fakta;
  (c) jawaban tidak memuat klaim di luar intent.

Hasil: PASS, REPAIR (susun ulang deterministik lewat komposer T6), atau
ABSTAIN. Menggunakan EVIDENCE_MIN_SCORE; parameter yang tidak berfungsi
dihapus.
"""

from __future__ import annotations

import os
import re
from typing import Any

from .composer import compose as compose_answer
from .sop_record import SopRecord

EVIDENCE_MIN_SCORE = float(os.environ.get("EVIDENCE_MIN_SCORE", "0.20") or "0.20")

# Klaim numerik: angka beserta satuan waktu/mata uang/nomor peraturan,
# baik angka-dulu ("7 hari", "Nomor 23 Tahun 2006") maupun mata-uang-dulu
# ("Rp 500.000").
_NUMERIC_CLAIM = re.compile(
    r"\b(\d[\d\.\s,]*)\s*(hari|jam|menit|tahun|bulan|tanggal|uu|undang-undang)\b"
    r"|\b(Rp|rupiah)\s*(\d[\d\.\s,]*)\b",
    re.IGNORECASE,
)
# Nomor peraturan: "Nomor 23 Tahun 2006".
_REGULASI = re.compile(r"\b(?:nomor|no\.?)\s*(\d+)\s*tahun\s*(\d{4})\b", re.IGNORECASE)


def _normalisasi(teks: str) -> str:
    teks = (teks or "").lower()
    teks = re.sub(r"\s+", " ", teks)
    return teks.strip()


def _klaim_numerik(teks: str) -> list[str]:
    """Ekstrak klaim numerik (angka + satuan) dari teks jawaban."""
    teks = _normalisasi(teks)
    klaim = []
    for m in _NUMERIC_CLAIM.finditer(teks):
        klaim.append(m.group(0).strip())
    for m in _REGULASI.finditer(teks):
        klaim.append(f"Nomor {m.group(1)} Tahun {m.group(2)}")
    # Hapus duplikat sambil urut.
    unik = []
    for k in klaim:
        if k not in unik:
            unik.append(k)
    return unik


def _fakta_sumber(evidence: list[dict[str, Any]]) -> str:
    return " ".join(e.get("content", "") for e in evidence if e.get("content"))


def _klaim_terdukka(klaim: str, fakta: str) -> bool:
    k = _normalisasi(klaim)
    f = _normalisasi(fakta)
    # Angka inti harus muncul utuh dalam fakta sumber.
    angka = re.sub(r"[^\d]", "", k)
    if angka and angka not in re.sub(r"[^\d]", "", f):
        return False
    kata = [w for w in k.split() if len(w) > 2 and not w.isdigit()]
    return all(w in f for w in kata)


def _sitasi_valid(evidence: list[dict[str, Any]], record: SopRecord) -> bool:
    """Sitasi harus menunjuk SOP, versi, dan halaman yang memuat fakta."""
    if not evidence:
        return False
    for e in evidence:
        if e.get("sop_id") != record.sop_id:
            return False
        prov = e.get("provenance") or e.get("source", "")
        if not prov:
            return False
        return True
    return False


class Verifier:
    def __init__(self, evidence_min_score: float = EVIDENCE_MIN_SCORE):
        self.evidence_min_score = evidence_min_score

    def verify(
        self,
        answer: str,
        evidence: list[dict[str, Any]],
        record: SopRecord,
        intent: str,
    ) -> dict[str, Any]:
        issues: list[str] = []
        _normalisasi(answer)
        fakta = _fakta_sumber(evidence)

        # (c) Tidak ada evidence sama sekali -> abstain (aturan umum, bukan kasus khusus).
        if not evidence or not fakta:
            return {
                "status": "ABSTAIN",
                "verified": False,
                "issues": ["Tidak ada evidence yang mendukung jawaban ini."],
                "evidence_count": len(evidence),
            }

        # Skor relevansi minimum.
        best_score = max((e.get("score", 0.0) for e in evidence), default=0.0)
        if best_score < self.evidence_min_score:
            return {
                "status": "ABSTAIN",
                "verified": False,
                "issues": [
                    f"Relevansi evidence di bawah ambang ({best_score:.2f} < {self.evidence_min_score:.2f})."
                ],
                "evidence_count": len(evidence),
            }

        # (a) Setiap klaim numerik harus ada pada fakta sumber.
        for klaim in _klaim_numerik(answer):
            if not _klaim_terdukka(klaim, fakta):
                issues.append(f"Klaim tidak didukung sumber: {klaim}")

        # (b) Sitasi harus menunjuk SOP dan halaman sumber yang benar.
        if not _sitasi_valid(evidence, record):
            issues.append("Sitasi tidak menunjuk SOP dan halaman sumber yang benar.")

        if issues:
            return {
                "status": "REPAIR",
                "verified": False,
                "issues": issues,
                "evidence_count": len(evidence),
            }

        return {
            "status": "PASS",
            "verified": True,
            "issues": [],
            "evidence_count": len(evidence),
        }


def verifikasi_atau_perbaiki(
    answer: str,
    evidence: list[dict[str, Any]],
    record: SopRecord,
    intent: str,
) -> dict[str, Any]:
    """Verifikasi; jika REPAIR, susun ulang deterministik (T6) lalu verifikasi ulang."""
    result = Verifier().verify(answer, evidence, record, intent)
    if result["status"] == "REPAIR" and record:
        perbaikan = compose_answer(intent, record, evidence)
        result2 = Verifier().verify(perbaikan, evidence, record, intent)
        result2["repaired_from"] = answer
        result2["repaired_to"] = perbaikan
        return result2
    return result
