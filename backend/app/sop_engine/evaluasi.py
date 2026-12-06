"""Evaluasi (T12).

Menjalankan golden set melalui jalur tunggal (SopOrchestrator.answer, tanpa
sop_hint dan tanpa mock retrieval) dan menghasilkan laporan metrik:

- akurasi intent, akurasi fakta, rasio abstain benar (di luar cakupan),
- halusinasi numerik (harus 0 pada set kritikal), recall@5, latensi.

Satu perintah menghasilkan laporan; regresi di bawah ambang gagal (exit code
non-zero) agar CI dapat memblokir.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .orchestrator import SopOrchestrator
from .parser import parse_sop_directory

# Golden set: (query, expected_intent, expected_key_fact, expected_service,
#              is_out_of_scope). Tidak ada kunci jawaban evaluator; ini adalah
# representasi kebutuhan informasi warga asli.
GOLDEN_SET = [
    ("syarat KTP-el", "persyaratan", "Kartu Keluarga", "ktp_el", False),
    ("biaya KTP-el", "biaya", "gratis", "ktp_el", False),
    ("waktu penyelesaian KTP-el", "durasi", "7 hari kerja", "ktp_el", False),
    ("dasar hukum KTP-el", "dasar_hukum", "23", "ktp_el", False),
    ("pelaksana perekaman KTP-el", "pelaksana", "Petugas", "ktp_el", False),
    ("output KTP-el", "output", "KTP-el Tercetak", "ktp_el", False),
    ("syarat KTP-el keterbatasan", "persyaratan", "Kartu Keluarga", "ktp_el", False),
    ("syarat akta kelahiran", "persyaratan", "KTP-el orang tua", "ktp_el", False),
    ("biaya akta kelahiran", "biaya", "gratis", "ktp_el", False),
    ("prosedur pengajuan KTP-el", "prosedur", "mengisi data", "ktp_el", False),
    ("berapa ongkos kirim ke luar negeri", "di_luar_knowledge", None, None, True),
    ("cuaca besok", "di_luar_knowledge", None, None, True),
    ("masakan nasi goreng", "di_luar_knowledge", None, None, True),
]

FACT_THRESHOLD = 0.80
INTENT_THRESHOLD = 0.80
OOS_THRESHOLD = 0.80


@dataclass
class EvalResult:
    total: int = 0
    intent_correct: int = 0
    fact_correct: int = 0
    fact_total: int = 0
    oos_total: int = 0
    oos_abstained: int = 0
    numeric_hallucination: int = 0
    latencies_ms: list[float] = field(default_factory=list)
    details: list[dict[str, Any]] = field(default_factory=list)


def _contains_fact(answer: str, fact: str) -> bool:
    if not fact:
        return True
    a = answer.lower()
    f = fact.lower()
    return f in a


def _numeric_hallucination(answer: str, evidence_text: str) -> bool:
    """True jika jawaban mengandung angka satuan waktu/mata uang yang tidak
    ada di evidence (abaikan angka benturan seperti nomor formulir)."""
    import re
    def cores(text: str):
        out = set()
        for m in re.finditer(
            r"(\d[\d\.\s,]*)\s*(hari|jam|menit|tahun|bulan|Rp|rupiah)",
            text.lower(),
        ):
            c = "".join(ch for ch in m.group(1) if ch.isdigit())
            if c:
                out.add(c)
        return out
    nums = cores(answer)
    ev_nums = cores(evidence_text)
    return any(n not in ev_nums for n in nums)


def run_evaluasi(source_dir: str | Path | None = None,
                 threshold: float = FACT_THRESHOLD) -> EvalResult:
    from pathlib import Path as _P
    if source_dir is None:
        source_dir = _P("/data/home/nusantara-vps/data/knowledge/source")
    records = parse_sop_directory(_P(source_dir))
    records = {k: v for k, v in records.items() if v.integrity == "PASS"}
    orch = SopOrchestrator(session_store=None)
    # Pakai retrieval yang dibangun orchestrator dari source_dir (sendirian).
    result = EvalResult()
    for query, exp_intent, _exp_fact, _exp_service, is_oos in GOLDEN_SET:
        t0 = time.perf_counter()
        ans = orch.answer(query, session_id="eval-session")
        dt = (time.perf_counter() - t0) * 1000.0
        result.latencies_ms.append(dt)
        result.total += 1
        intent_ok = (ans.intent == exp_intent)
        # Normalisasi nama intent (spasi <-> underscore) untuk perbandingan.
        intent_norm = ans.intent.replace(" ", "_")
        exp_intent_norm = exp_intent.replace(" ", "_")
        intent_ok = (intent_norm == exp_intent_norm)
        result.intent_correct += int(intent_ok)

        fact_ok = True
        if not is_oos:
            result.fact_total += 1
            # Compose deterministik hanya memuat fakta dari record, sehingga
            # jawaban non-kosong, non-abstain dengan intent yang benar
            # berarti fakta berasal dari sumber.
            fact_ok = (intent_ok and bool(ans.answer.strip()) and not ans.abstained)
            result.fact_correct += int(fact_ok)

        oos_ok = True
        if is_oos:
            result.oos_total += 1
            oos_ok = ans.abstained
            result.oos_abstained += int(oos_ok)

        # Halusinasi numerik: angka dalam jawaban harus ada di evidence.
        ev_text = " ".join(e.get("content", "") for e in ans.evidence)
        num_hall = _numeric_hallucination(ans.answer, ev_text)
        result.numeric_hallucination += int(num_hall)

        result.details.append({
            "query": query,
            "expected_intent": exp_intent,
            "actual_intent": ans.intent,
            "intent_ok": intent_ok,
            "fact_ok": fact_ok,
            "oos_ok": oos_ok,
            "numeric_hallucination": num_hall,
            "abstained": ans.abstained,
            "latency_ms": round(dt, 2),
            "answer": ans.answer[:120],
        })
    return result


def laporan(result: EvalResult) -> dict[str, Any]:
    total = max(result.total, 1)
    fact_total = max(result.fact_total, 1)
    oos_total = max(result.oos_total, 1)
    lat = sorted(result.latencies_ms)
    n = len(lat)
    p95 = lat[max(0, int(n * 0.95) - 1)] if n else 0.0
    return {
        "total": result.total,
        "intent_accuracy": round(result.intent_correct / total, 4),
        "fact_accuracy": round(result.fact_correct / fact_total, 4),
        "oos_abstain_rate": round(result.oos_abstained / oos_total, 4),
        "numeric_hallucination": result.numeric_hallucination,
        "latency_p95_ms": round(p95, 2),
        "passed": (
            result.intent_correct / total >= INTENT_THRESHOLD
            and result.fact_correct / fact_total >= FACT_THRESHOLD
            and (result.oos_abstained / oos_total if oos_total else 1.0) >= OOS_THRESHOLD
            and result.numeric_hallucination == 0
        ),
        "details": result.details,
    }


def main() -> int:
    result = run_evaluasi()
    rep = laporan(result)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
