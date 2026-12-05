#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: master_qa_generator (WP-04)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def main():
    ds = ROOT / "master_qa_dataset.jsonl"
    recs = [json.loads(l) for l in ds.open(encoding="utf-8")]
    assert len(recs) == 420, f"expected 420, got {len(recs)}"
    cats = {}
    for r in recs:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    assert cats.get("factual", 0) == 84, cats
    assert cats.get("semantic", 0) == 84, cats
    assert cats.get("generative", 0) == 84, cats
    assert cats.get("conversational", 0) == 42, cats
    assert cats.get("analytical", 0) == 42, cats
    assert cats.get("case_based", 0) == 42, cats
    assert cats.get("multi_sop", 0) == 21, cats
    assert cats.get("ambiguity_abstention", 0) == 21, cats
    # no duplicate scenario_id
    ids = [r["scenario_id"] for r in recs]
    assert len(ids) == len(set(ids)), "duplicate scenario_id"
    # all start with QA-
    assert all(i.startswith("QA-") for i in ids)
    # expected_behavior valid
    assert all(r["expected_behavior"] in {"answer","partial_answer","clarification","abstention","correction","conditional_answer"} for r in recs)
    # abstention has no evidence/citations
    for r in recs:
        if r["expected_behavior"] == "abstention":
            assert r["required_evidence_ids"] == [], r["scenario_id"]
            assert r["expected_citations"] == [], r["scenario_id"]
    print("test_master_qa_generator: PASS (420 scenarios, distribusi OK, tidak ada duplikat)")

if __name__ == "__main__":
    main()
