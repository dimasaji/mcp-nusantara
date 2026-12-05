#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-21 — Test: semantic_evaluator (WP-11) dengan negative tests."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from semantic_evaluator import SemanticEvaluator

def main():
    ev = SemanticEvaluator()
    expected = "Waktu pelayanan: 7 hari kerja. Biaya: gratis."
    evidence = [{"source_text": "Waktu pelayanan: 7 hari kerja. Biaya: gratis."}]

    # Benar -> PASS
    r = ev.evaluate(scenario_id="T1", question="waktu", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja, biaya gratis.",
        actual_citations=[{"sop_id":"S1","pdf_page":1}], retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"], expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer")
    assert r["status"] == "PASS", r

    # Negative 1: fakta kritis salah (angka diubah) -> FAIL
    r = ev.evaluate(scenario_id="T2", question="waktu", expected_answer=expected,
        actual_answer="Waktu pelayanan 14 hari kerja, biaya gratis.",
        actual_citations=[{"sop_id":"S1","pdf_page":1}], retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"], expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer")
    assert r["status"] == "FAIL", r
    gates = {g["gate"] for g in r["hard_gate_failures"]}
    assert gates & {"required_fact_missing","critical_fact_wrong"}, r["hard_gate_failures"]

    # Negative 2: SOP salah -> FAIL
    r = ev.evaluate(scenario_id="T3", question="waktu", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja.",
        actual_citations=[{"sop_id":"SALAH","pdf_page":1}], retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"], expected_sop_ids=["S1"], actual_sop_ids=["SALAH"],
        intent="waktu_penyelesaian", expected_behavior="answer")
    assert r["status"] == "FAIL", r
    assert any(g["gate"]=="wrong_sop" for g in r["hard_gate_failures"]), r["hard_gate_failures"]

    # Negative 3: halaman sitasi 0 -> FAIL
    r = ev.evaluate(scenario_id="T4", question="waktu", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja.",
        actual_citations=[{"sop_id":"S1","pdf_page":0}], retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"], expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer")
    assert r["status"] == "FAIL", r
    assert any(g["gate"]=="invalid_citation_page" for g in r["hard_gate_failures"]), r["hard_gate_failures"]

    # Negative 4: jawab padahal harus abstain -> FAIL
    r = ev.evaluate(scenario_id="T5", question="x", expected_answer="tidak tersedia",
        actual_answer="Ini adalah jawaban buatan.",
        actual_citations=[], retrieved_evidence=[],
        expected_facts=[], expected_sop_ids=[], actual_sop_ids=[],
        intent="di luar knowledge", expected_behavior="abstention")
    assert r["status"] == "FAIL", r
    assert any(g["gate"]=="answers_when_should_abstain" for g in r["hard_gate_failures"]), r["hard_gate_failures"]

    print("test_semantic_evaluator: PASS (positif + 4 negative test terdeteksi)")

if __name__ == "__main__":
    main()
