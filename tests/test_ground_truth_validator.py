#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: ground_truth_validator (WP-06)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def main():
    rep = json.loads(Path(ROOT / "ground_truth_validation_report.json").read_text(encoding="utf-8"))
    assert rep["VERIFIED"] + rep["REVIEW_REQUIRED"] + rep["REJECTED"] == rep["total_records"]
    assert rep["total_records"] == 420, rep["total_records"]
    # Tidak boleh ada expected answer final dengan evidence belum terverifikasi (REJECTED=0 target)
    assert rep["REJECTED"] == 0, f"REJECTED harus 0, got {rep['REJECTED']}"
    print("test_ground_truth_validator: PASS (420 divalidasi, REJECTED=0)")

if __name__ == "__main__":
    main()
