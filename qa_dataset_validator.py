#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-05 — Q&A Dataset Validator.
Memvalidasi setiap record Master Q&A terhadap data contract WP-05 dan
referensi evidence yang ada di qa_evidence_mapping.json.

Tidak mempercayai expected answer sebagai kebenaran; hanya memeriksa
struktur, referensi evidence, dan konsistensi internal record.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATASET_PATH = ROOT / "master_qa_dataset.jsonl"
EVIDENCE_PATH = ROOT / "qa_evidence_mapping.json"
REPORT_PATH = ROOT / "qa_dataset_validation_report.json"

ALLOWED_CATEGORY = {
    "factual", "semantic", "generative", "conversational",
    "analytical", "case_based", "multi_sop", "ambiguity_abstention",
}
ALLOWED_DIFFICULTY = {"basic", "intermediate", "advanced"}
ALLOWED_BEHAVIOR = {
    "answer", "partial_answer", "clarification", "abstention",
    "correction", "conditional_answer",
}
ALLOWED_STATUS = {"pending", "verified", "review_required", "rejected"}
ALLOWED_SPLIT = {"development", "validation", "holdout"}

REQUIRED_FIELDS = [
    "scenario_id", "dataset_version", "sop_ids", "category", "difficulty",
    "question", "expected_answer", "required_facts", "optional_facts",
    "forbidden_claims", "required_evidence_ids", "expected_citations",
    "expected_behavior", "validation_status", "dataset_split",
]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_evidence_ids() -> set[str]:
    if not EVIDENCE_PATH.exists():
        return set()
    data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    return {e["evidence_id"] for e in data.get("evidence", [])}


def validate_record(
    r: dict[str, Any], evidence_ids: set[str], all_ids: set[str]
) -> dict[str, Any]:
    errors: list[str] = []
    rid = r.get("scenario_id", "<unknown>")

    # 1. Required fields
    for f in REQUIRED_FIELDS:
        if f not in r:
            errors.append(f"Field wajib hilang: {f}")

    # 2. scenario_id
    sid = r.get("scenario_id", "")
    if not isinstance(sid, str) or not sid.startswith("QA-"):
        errors.append(f"scenario_id tidak valid: {sid}")
    if sid in all_ids:
        errors.append(f"scenario_id duplikat: {sid}")

    # 3. dataset_version
    if r.get("dataset_version") != "1.0.0":
        errors.append("dataset_version harus '1.0.0'")

    # 4. category
    if r.get("category") not in ALLOWED_CATEGORY:
        errors.append(f"category tidak valid: {r.get('category')}")

    # 5. difficulty
    if r.get("difficulty") not in ALLOWED_DIFFICULTY:
        errors.append(f"difficulty tidak valid: {r.get('difficulty')}")

    # 6. expected_behavior
    if r.get("expected_behavior") not in ALLOWED_BEHAVIOR:
        errors.append(f"expected_behavior tidak valid: {r.get('expected_behavior')}")

    # 7. validation_status
    if r.get("validation_status") not in ALLOWED_STATUS:
        errors.append(f"validation_status tidak valid: {r.get('validation_status')}")

    # 8. dataset_split
    if r.get("dataset_split") not in ALLOWED_SPLIT:
        errors.append(f"dataset_split tidak valid: {r.get('dataset_split')}")

    # 9. sop_ids
    sop_ids = r.get("sop_ids")
    if not isinstance(sop_ids, list) or len(sop_ids) == 0:
        errors.append("sop_ids harus berisi minimal satu SOP")

    # 10. question
    if not r.get("question") or not norm(r.get("question")):
        errors.append("question kosong")

    # 11. expected_answer (abstention boleh memiliki jawaban penolakan yang valid)
    ans = r.get("expected_answer", "")
    if not isinstance(ans, str) or not norm(ans):
        errors.append("expected_answer kosong")

    # 12. required_evidence_ids harus merujuk evidence yang ada
    eids = r.get("required_evidence_ids", [])
    if not isinstance(eids, list):
        errors.append("required_evidence_ids harus list")
    else:
        for eid in eids:
            if eid not in evidence_ids:
                errors.append(f"Evidence ID tidak dikenal: {eid}")

    # 13. expected_citations: pdf_page >= 1, sop_id ada
    cites = r.get("expected_citations", [])
    if not isinstance(cites, list):
        errors.append("expected_citations harus list")
    else:
        for c in cites:
            if not c.get("sop_id"):
                errors.append("Citation tanpa sop_id")
            if (c.get("pdf_page") or 0) < 1:
                errors.append(f"Citation pdf_page tidak boleh 0: {c.get('pdf_page')}")

    # 14. required_facts setiap entri non-kosong
    for f in r.get("required_facts", []):
        if not norm(f):
            errors.append("required_facts mengandung entri kosong")

    # 15. expected_intent harus diisi (kosong diperbolehkan tapi disarankan)
    # (diisi oleh generator; sini hanya cek tipe)
    if "expected_intent" not in r:
        errors.append("Field expected_intent hilang")

    # 16. Abstention harus tidak ada required_evidence_ids / citations
    if r.get("expected_behavior") == "abstention":
        if eids:
            errors.append("Abstention tidak boleh memiliki required_evidence_ids")
        if cites:
            errors.append("Abstention tidak boleh memiliki expected_citations")

    return {
        "scenario_id": sid,
        "category": r.get("category"),
        "valid": len(errors) == 0,
        "errors": errors,
    }


def main() -> None:
    if not DATASET_PATH.exists():
        print(f"File tidak ada: {DATASET_PATH}. Jalankan master_qa_generator.py dulu.")
        return

    records = load_jsonl(DATASET_PATH)
    evidence_ids = load_evidence_ids()
    all_ids: set[str] = set()

    results: list[dict[str, Any]] = []
    for r in records:
        res = validate_record(r, evidence_ids, all_ids)
        all_ids.add(r.get("scenario_id", ""))
        results.append(res)

    valid = sum(1 for r in results if r["valid"])
    invalid = len(results) - valid
    by_category: dict[str, dict[str, int]] = {}
    for r in results:
        cat = r["category"] or "unknown"
        by_category.setdefault(cat, {"valid": 0, "invalid": 0})
        if r["valid"]:
            by_category[cat]["valid"] += 1
        else:
            by_category[cat]["invalid"] += 1

    report = {
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_file": str(DATASET_PATH),
        "total_records": len(results),
        "valid": valid,
        "invalid": invalid,
        "evidence_ids_referenced": len(evidence_ids),
        "by_category": by_category,
        "records": results,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Validasi dataset: {valid}/{len(results)} valid, {invalid} invalid")
    print(f"Per kategori: {by_category}")
    print(f"Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
