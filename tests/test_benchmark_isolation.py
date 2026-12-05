#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: benchmark isolation (WP-16)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def load(p):
    return [json.loads(l) for l in Path(p).open(encoding="utf-8")]

def main():
    dev = load(ROOT / "master_qa_development.jsonl")
    val = load(ROOT / "master_qa_validation.jsonl")
    hol = load(ROOT / "master_qa_holdout.jsonl")
    total = len(dev) + len(val) + len(hol)
    assert total == 420, total
    # Tidak ada scenario_id yang muncul di dua split
    all_ids = [r["scenario_id"] for r in dev + val + hol]
    assert len(all_ids) == len(set(all_ids)), "scenario_id bocor antar split"
    # Setiap split non-kosong
    assert dev and val and hol
    print("test_benchmark_isolation: PASS (420 terbagi, tidak ada bocor antar split)")

if __name__ == "__main__":
    main()
