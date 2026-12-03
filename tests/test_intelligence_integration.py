#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: conditional, multi-SOP, conversational intelligence (WP-07/08/09/10)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
recs = [json.loads(l) for l in (ROOT / "master_qa_dataset.jsonl").open(encoding="utf-8")]

def main():
    bycat = {}
    for r in recs:
        bycat.setdefault(r["category"], []).append(r)
    # Conditional (case_based + analytical) ada dan grounded
    assert len(bycat.get("case_based", [])) == 42
    assert len(bycat.get("analytical", [])) == 42
    for r in bycat.get("case_based", []) + bycat.get("analytical", []):
        assert r["required_evidence_ids"], r["scenario_id"]
    # Multi-SOP: >1 sop_id, citations >1
    for r in bycat.get("multi_sop", []):
        assert len(r["sop_ids"]) == 2, r["scenario_id"]
        assert len(r["expected_citations"]) == 2, r["scenario_id"]
    # Conversational: punya conversation_context
    for r in bycat.get("conversational", []):
        assert r["conversation_context"], r["scenario_id"]
    # Ambiguity: abstention
    for r in bycat.get("ambiguity_abstention", []):
        assert r["expected_behavior"] == "abstention", r["scenario_id"]
    print("test_conditional_multi_sop_conversational: PASS")

if __name__ == "__main__":
    main()
