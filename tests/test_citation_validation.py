#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: citation_validator (WP-14) & answer_quality_gate (WP-15)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from citation_validator import validate_citations, load_evidence
from answer_quality_gate import AnswerQualityGate

def main():
    evidence = load_evidence()
    # Citation valid: halaman >=1, sop ada di evidence
    res = validate_citations([{"sop_id":"DAFDUK_01","pdf_page":1,"section":"persyaratan"}], evidence, "persyaratan KTP")
    assert res["all_valid"], res
    # Citation invalid: halaman 0
    res = validate_citations([{"sop_id":"DAFDUK_01","pdf_page":0,"section":"persyaratan"}], evidence)
    assert not res["all_valid"], res
    # Quality gate: evidence cukup -> lulus
    g = AnswerQualityGate()
    out = g.check(question="persyaratan", answer="Persyaratan: KTP-el, Kartu Keluarga.",
        intent={"intent":"persyaratan","service":"ktp_el"},
        evidence=[{"source_text":"Persyaratan: KTP-el, Kartu Keluarga."}],
        structured_facts={"persyaratan":"KTP-el, Kartu Keluarga."},
        citations=[{"sop_id":"DAFDUK_01","pdf_page":1}])
    assert out["passed"], out
    # Quality gate: tidak ada evidence -> abstain
    out = g.check(question="x", answer="", intent={"intent":"di luar knowledge"},
        evidence=[], structured_facts={}, citations=[])
    assert out["decision"] == "abstain", out
    print("test_citation_validation + answer_quality_gate: PASS")

if __name__ == "__main__":
    main()
