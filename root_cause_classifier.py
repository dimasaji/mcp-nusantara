#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-18 — Automated Root Cause Analysis.
Setiap REVIEW, FAIL dan ERROR diklasifikasikan ke dalam kategori:

INTENT_ERROR, WRONG_SOP, RETRIEVAL_ERROR, EVIDENCE_MISSING,
OCR_FRAGMENTATION, CONDITION_ERROR, CONTEXT_ERROR, COMPOSITION_ERROR,
INCOMPLETE_ANSWER, DUPLICATE_CONTENT, INVALID_CITATION, UNSUPPORTED_CLAIM,
DATASET_ERROR, EVALUATOR_ERROR, MODEL_TIMEOUT, RUNTIME_ERROR.

Siklus engineering:
Reproduce -> Diagnose -> Locate Root Cause -> Write Regression Test ->
Implement Minimal Fix -> Targeted Test -> Full Regression -> Record Evidence.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RESULTS_PATH = ROOT / "MASTER_QA_RESULTS.jsonl"
REPORT_PATH = ROOT / "MASTER_QA_FAILURE_ANALYSIS.md"

CATEGORIES = [
    "INTENT_ERROR", "WRONG_SOP", "RETRIEVAL_ERROR", "EVIDENCE_MISSING",
    "OCR_FRAGMENTATION", "CONDITION_ERROR", "CONTEXT_ERROR", "COMPOSITION_ERROR",
    "INCOMPLETE_ANSWER", "DUPLICATE_CONTENT", "INVALID_CITATION",
    "UNSUPPORTED_CLAIM", "DATASET_ERROR", "EVALUATOR_ERROR",
    "MODEL_TIMEOUT", "RUNTIME_ERROR",
]


def classify(result: dict[str, Any]) -> dict[str, Any]:
    """Klasifikasikan satu hasil benchmark ke root cause."""
    status = result.get("status", "ERROR")
    gates = result.get("hard_gate_failures", []) or []
    gate_names = {g.get("gate", "") for g in gates}
    missing = result.get("missing_facts", []) or []
    unsupported = result.get("unsupported_claims", []) or []
    citations = result.get("actual_citations", []) or []
    evidence = result.get("retrieved_evidence", []) or []
    question = result.get("question", "")

    reasons: list[str] = []

    if status == "ERROR":
        for g in gates:
            if "runtime" in g.get("gate", "").lower() or "timeout" in g.get("gate", "").lower():
                return {"root_cause": "MODEL_TIMEOUT", "confidence": 0.9, "reasons": ["runtime error/timeout"]}
        return {"root_cause": "RUNTIME_ERROR", "confidence": 0.9, "reasons": [g.get("detail", "") for g in gates]}

    if status == "FAIL":
        # Prioritaskan gate yang paling spesifik
        if "invalid_citation_page" in gate_names:
            return {"root_cause": "INVALID_CITATION", "confidence": 0.9,
                    "reasons": ["Citation halaman tidak valid"]}
        if "wrong_sop" in gate_names:
            return {"root_cause": "WRONG_SOP", "confidence": 0.9,
                    "reasons": ["SOP yang digunakan tidak sesuai expected"]}
        if "unsupported_claim" in gate_names:
            return {"root_cause": "UNSUPPORTED_CLAIM", "confidence": 0.85,
                    "reasons": ["Terdapat klaim tanpa evidence"]}
        if "required_fact_missing" in gate_names:
            return {"root_cause": "INCOMPLETE_ANSWER", "confidence": 0.85,
                    "reasons": ["Required fact kritis tidak dijawab"]}
        if "contradiction_with_source" in gate_names:
            return {"root_cause": "COMPOSITION_ERROR", "confidence": 0.8,
                    "reasons": ["Jawaban bertentangan dengan sumber"]}
        if "answers_when_should_abstain" in gate_names:
            return {"root_cause": "CONDITION_ERROR", "confidence": 0.8,
                    "reasons": ["Menjawab padahal seharusnya abstain"]}
        if "context_leakage" in gate_names:
            return {"root_cause": "CONTEXT_ERROR", "confidence": 0.9,
                    "reasons": ["Kebocoran konteks antar-session"]}

    # Turunan dari missing / unsupported / citations
    if missing:
        if not evidence:
            return {"root_cause": "EVIDENCE_MISSING", "confidence": 0.8,
                    "reasons": ["Tidak ada evidence yang di-retrieve"]}
        return {"root_cause": "RETRIEVAL_ERROR", "confidence": 0.7,
                "reasons": ["Required fact tidak ditemukan dalam evidence yang di-retrieve"]}
    if unsupported:
        return {"root_cause": "UNSUPPORTED_CLAIM", "confidence": 0.75,
                "reasons": ["Klaim dalam jawaban tidak didukung evidence"]}
    if citations and any((c.get("pdf_page") or 0) < 1 for c in citations):
        return {"root_cause": "INVALID_CITATION", "confidence": 0.8,
                "reasons": ["Citation pdf_page 0"]}

    if status == "REVIEW":
        return {"root_cause": "EVALUATOR_ERROR", "confidence": 0.5,
                "reasons": ["Kualitas belum dapat dipastikan (REVIEW)"]}

    return {"root_cause": "COMPOSITION_ERROR", "confidence": 0.5,
            "reasons": ["Tidak dapat ditentukan secara pasti"]}


def classify_all(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in results:
        rc = classify(r)
        r2 = dict(r)
        r2["root_cause"] = rc["root_cause"]
        r2["root_cause_confidence"] = rc["confidence"]
        r2["root_cause_reasons"] = rc["reasons"]
        out.append(r2)
    return out


def build_report(results: list[dict[str, Any]]) -> str:
    total = len(results)
    if total == 0:
        return "Tidak ada hasil untuk dianalisis."
    rc_count: dict[str, int] = {}
    for r in results:
        rc = r.get("root_cause", "UNKNOWN")
        rc_count[rc] = rc_count.get(rc, 0) + 1
    lines = [
        "# MASTER Q&A FAILURE ANALYSIS",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Total hasil dianalisis: {total}",
        "",
        "## Distribusi Root Cause",
    ]
    for rc, n in sorted(rc_count.items(), key=lambda x: -x[1]):
        lines.append(f"- {rc}: {n}")
    lines.append("")
    lines.append("## Detail gagal per skenario")
    for r in results:
        if r.get("status") in ("FAIL", "ERROR", "REVIEW"):
            lines.append(
                f"- {r.get('scenario_id')} | {r.get('status')} | "
                f"{r.get('root_cause')} | {r.get('question','')[:80]}"
            )
    return "\n".join(lines)


if __name__ == "__main__":
    results: list[dict[str, Any]] = []
    if RESULTS_PATH.exists():
        with RESULTS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    results.append(json.loads(line))
    results = classify_all(results)
    # Tulis kembali hasil dengan root_cause
    with RESULTS_PATH.open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    REPORT_PATH.write_text(build_report(results), encoding="utf-8")
    print(build_report(results))
