"""
Smart Roadmap V1.1 — Baseline Evaluasi Pilot DAFDUK-24 (P0, Kontrak 017).

Status: DAFDUK-24 PDF asli TIDAK TERSEDIA di repository (hanya DAFDUK_01.pdf).
Per existing reports (SMART_ASN_ENGINEERING_STATUS.json, MULTI_SOP_GENERALIZATION_REPORT.md,
NUSANTARA_V1_FINAL_ACCEPTANCE.md), multi-SOP expansion (PIAK-03, CAPIL-01, DAFDUK-24)
BLOCKED sampai PDF asli tersedia dan diverifikasi.

Baseline evaluasi ini menindaklanjuti A01–A14: siapkan struktur pengujian untuk
browser warga dengan PDF resmi, ekstraksi aktual, dan versi disetujui. Ketika PDF
DAFDUK-24 tersedia, baseline ini menjadi titik awal evaluasi.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BASELINE_DIR = Path("tests/evaluation/smart_baseline")
PILOT_SOP = "DAFDUK-24"
CONTRACT_ID = "Kontrak Penerimaan Pilot 017"


@dataclass
class BaselineCase:
    id: str
    description: str
    expected_behavior: str
    status: str = "PENDING"  # PENDING, PASSED, FAILED, BLOCKED
    evidence: list[str] = field(default_factory=list)
    blocker_reason: str | None = None


# A01–A14: Test cases untuk pilot DAFDUK-24 melalui browser warga
# IG-024: 1 hari kerja bila data KTP-el siap cetak, sitasi halaman fisik 2
# IG-025: Menahan estimasi pasti jika data belum siap cetak
A01_A14_CASES = [
    BaselineCase("A01", "Pilot DAFDUK-24 tersedia via browser warga",
                 "PDF resmi DAFDUK-24 dapat diakses dan diekstraksi melalui browser",
                 "BLOCKED", [], "PDF asli DAFDUK-24 tidak tersedia di repository"),
    BaselineCase("A02", "Ekstraksi aktual PDF DAFDUK-24",
                 "Teks per halaman, tabel, dan urutan prosedur cocok dengan PDF asli",
                 "BLOCKED", [], "PDF asli DAFDUK-24 tidak tersedia"),
    BaselineCase("A03", "Versi dokumen disetujui",
                 "Versi DAFDUK-24 yang digunakan adalah versi terbaru yang disetujui",
                 "BLOCKED", [], "PDF asli DAFDUK-24 tidak tersedia"),
    BaselineCase("A04", "IG-024: 1 hari kerja bila KTP-el siap cetak",
                 "Jawaban menyebut 1 hari kerja dengan sitasi halaman fisik 2 pada sumber pilot",
                 "BLOCKED", [], "PDF asli DAFDUK-24 tidak tersedia"),
    BaselineCase("A05", "IG-025: Menahan estimasi pasti jika belum siap cetak",
                 "Sistem menahan estimasi pasti ketika data belum siap cetak dan sumber tidak memberikan dasar",
                 "BLOCKED", [], "PDF asli DAFDUK-24 tidak tersedia"),
    BaselineCase("A06", "Variasi kalimat pertanyaan",
                 "Pertanyaan dengan kalimat berbeda tetapi maksud sama menghasilkan jawaban konsisten",
                 "PENDING", []),
    BaselineCase("A07", "Konteks sesi",
                 "Pertanyaan lanjutan mempertahankan konteks dari pertanyaan sebelumnya",
                 "PENDING", []),
    BaselineCase("A08", "Sumber dicabut",
                 "Ketika sumber kehilangan kelayakan, jawaban diberikan secara terbatas atau abstain",
                 "PENDING", []),
    BaselineCase("A09", "Evidence di halaman yang salah",
                 "Sistem tidak mengaitkan klaim dengan halaman sumber yang tidak sesuai",
                 "PENDING", []),
    BaselineCase("A10", "Klaim layanan: biaya",
                 "Setiap klaim biako diverifikasi terhadap sumber sebelum ditampilkan",
                 "PENDING", []),
    BaselineCase("A11", "Klaim layanan: durasi",
                 "Setiap klaim durasi diverifikasi terhadap sumber sebelum ditampilkan",
                 "PENDING", []),
    BaselineCase("A12", "Klaim layanan: kondisi dan prosedur",
                 "Setiap klaim kondisi dan prosedur diverifikasi terhadap sumber sebelum ditampilkan",
                 "PENDING", []),
    BaselineCase("A13", "Klaim layanan: sumber",
                 "Setiap klaim dilayani dengan sumber yang dapat ditelusuri ke halaman fisik",
                 "PENDING", []),
    BaselineCase("A14", "Klaim tanpa dasar ditahan",
                 "Jawaban tidak menampilkan klaim yang tidak didukung bukti cukup",
                 "PENDING", []),
]


def baseline_dir() -> Path:
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    return BASELINE_DIR


def run_baseline() -> dict[str, Any]:
    """Jalankan baseline evaluasi dan kembalikan hasil sebagai dict."""
    results = {
        "pilot_sop": PILOT_SOP,
        "contract": CONTRACT_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "daffuk24_available": False,
        "blocker": "PDF asli DAFDUK-24 tidak tersedia di repository. Hanya DAFDUK_01.pdf yang tersedia.",
        "cases": [asdict(c) for c in A01_A14_CASES],
        "passed": 0,
        "failed": 0,
        "blocked": 0,
        "pending": 0,
    }
    for c in A01_A14_CASES:
        if c.status == "PASSED":
            results["passed"] += 1
        elif c.status == "FAILED":
            results["failed"] += 1
        elif c.status == "BLOCKED":
            results["blocked"] += 1
        else:
            results["pending"] += 1
    out = baseline_dir() / "baseline_pilot_dafduk24.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


if __name__ == "__main__":
    results = run_baseline()
    print(json.dumps(results, indent=2, ensure_ascii=False))
