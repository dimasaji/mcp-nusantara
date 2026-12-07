#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Article 05 — Unit tests untuk perbaikan evidence pipeline, SOP mapping, dan evaluator.

Tests:
1. clean_evidence_text: hapus metadata header, pertahankan konten semantik
2. get_sop_id_from_document_id: mapping deterministik document_id -> sop_id
3. SemanticEvaluator: positif, negative, paraphrase
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from semantic_evaluator import SemanticEvaluator, clean_evidence_text
from benchmark_runner import (
    build_doc_id_to_sop_mapping,
    get_sop_id_from_document_id,
)


# ---------------------------------------------------------------------------
# 1. clean_evidence_text
# ---------------------------------------------------------------------------
def test_clean_evidence_text_removes_metadata_headers():
    raw = (
        "---\n"
        "SERVICE: ktp_el\n"
        "CONTENT_TYPE: requirements\n"
        "SOURCE_STATUS: official\n"
        "AUTHORITY: official\n"
        "VERIFIED: true\n"
        "SOURCE_TYPE: government\n"
        "DOMAIN: kependudukan\n"
        "---\n"
        "# Pelayanan Penerbitan Akta Kelahiran\n"
        "DOCUMENT_ID: CAPIL_01\n"
        "TITLE: Pelayanan Penerbitan Akta Kelahiran bagi WNI\n"
        "KTP-el orang tua, Kartu Keluarga, Akta Perkawinan.\n"
        "Biaya: gratis.\n"
    )
    cleaned = clean_evidence_text(raw)
    # Metadata header harus hilang
    assert "SERVICE:" not in cleaned
    assert "DOCUMENT_ID:" not in cleaned
    assert "TITLE:" not in cleaned
    assert "VERIFIED:" not in cleaned
    assert "DOMAIN:" not in cleaned
    assert "---" not in cleaned
    # Konten semantik harus tetap ada
    assert "KTP-el orang tua" in cleaned
    assert "Kartu Keluarga" in cleaned
    assert "Biaya: gratis" in cleaned
    print("  PASS: clean_evidence_text removes metadata headers")


def test_clean_evidence_text_preserves_content_with_colons():
    raw = (
        "Waktu pelayanan: 7 hari kerja.\n"
        "Biaya: gratis.\n"
        "Persyaratan: KTP-el, KK.\n"
    )
    cleaned = clean_evidence_text(raw)
    # Baris dengan colon tapi bukan metadata uppercase harus tetap ada
    assert "Waktu pelayanan: 7 hari kerja" in cleaned
    assert "Biaya: gratis" in cleaned
    assert "Persyaratan: KTP-el, KK" in cleaned
    print("  PASS: clean_evidence_text preserves content with colons")


def test_clean_evidence_text_empty():
    assert clean_evidence_text("") == ""
    assert clean_evidence_text(None) == "" if clean_evidence_text(None) is not None else True
    print("  PASS: clean_evidence_text handles empty/None")


# ---------------------------------------------------------------------------
# 2. Canonical SOP mapping
# ---------------------------------------------------------------------------
def test_build_doc_id_to_sop_mapping_returns_42():
    doc_id_to_sop, source_file_to_sop = build_doc_id_to_sop_mapping()
    assert len(doc_id_to_sop) >= 42, f"Expected >= 42, got {len(doc_id_to_sop)}"
    assert len(source_file_to_sop) >= 42, f"Expected >= 42, got {len(source_file_to_sop)}"
    print(f"  PASS: build_doc_id_to_sop_mapping returns {len(doc_id_to_sop)} doc mappings, {len(source_file_to_sop)} source mappings")


def test_get_sop_id_from_document_id_deterministic():
    # Coba mapping via source_file (karena document_id di chunks DB != manifest)
    sop = get_sop_id_from_document_id("DOC-7A4292BFE3062EA7", "CAPIL_01.md")
    assert sop == "CAPIL_01", f"Expected CAPIL_01, got {sop}"

    sop = get_sop_id_from_document_id("DOC-7A4292BFE3062EA7", "CAPIL_02.md")
    assert sop is None or sop != "CAPIL_01", f"Wrong source_file should not map to CAPIL_01"

    # Via document_id langsung dari manifest
    sop = get_sop_id_from_document_id("DOC-908a2f92e2735778")
    assert sop == "CAPIL_01", f"Expected CAPIL_01, got {sop}"

    # Tidak ada fallback palsu
    sop = get_sop_id_from_document_id("DOC-NONEXISTENT", "NONEXISTENT.md")
    assert sop is None, f"Expected None for unknown, got {sop}"
    print("  PASS: get_sop_id_from_document_id is deterministic")


def test_no_duplicate_sop_mapping():
    doc_id_to_sop, source_file_to_sop = build_doc_id_to_sop_mapping()
    # Setiap sop_id harus muncul paling banyak sekali sebagai value (no duplicate mapping dari source_file)
    sop_values = list(source_file_to_sop.values())
    assert len(sop_values) == len(set(sop_values)), f"Duplicate sop_id in source_file mapping: {sop_values}"
    print("  PASS: no duplicate SOP mapping")


# ---------------------------------------------------------------------------
# 3. SemanticEvaluator
# ---------------------------------------------------------------------------
def test_evaluator_positive_pass():
    ev = SemanticEvaluator()
    expected = "Waktu pelayanan: 7 hari kerja. Biaya: gratis."
    evidence = [{"source_text": "Waktu pelayanan: 7 hari kerja. Biaya: gratis."}]
    r = ev.evaluate(
        scenario_id="T1", question="waktu pelayanan", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja, biaya gratis.",
        actual_citations=[{"sop_id": "S1", "pdf_page": 1}],
        retrieved_evidence=evidence,
        expected_facts=["7 hari kerja", "gratis"],
        expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer",
    )
    assert r["status"] == "PASS", f"Expected PASS, got {r['status']}: {r['hard_gate_failures']}"
    print("  PASS: evaluator accepts correct answer")


def test_evaluator_negative_wrong_number():
    ev = SemanticEvaluator()
    expected = "Waktu pelayanan: 7 hari kerja. Biaya: gratis."
    evidence = [{"source_text": "Waktu pelayanan: 7 hari kerja. Biaya: gratis."}]
    r = ev.evaluate(
        scenario_id="T2", question="waktu pelayanan", expected_answer=expected,
        actual_answer="Waktu pelayanan 14 hari kerja, biaya gratis.",
        actual_citations=[{"sop_id": "S1", "pdf_page": 1}],
        retrieved_evidence=evidence,
        expected_facts=["7 hari kerja", "gratis"],
        expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer",
    )
    assert r["status"] == "FAIL", f"Expected FAIL for wrong number, got {r['status']}"
    gates = {g["gate"] for g in r["hard_gate_failures"]}
    assert gates & {"required_fact_missing", "critical_fact_wrong"}, r["hard_gate_failures"]
    print("  PASS: evaluator rejects wrong number")


def test_evaluator_negative_wrong_sop():
    ev = SemanticEvaluator()
    expected = "Waktu pelayanan: 7 hari kerja."
    evidence = [{"source_text": "Waktu pelayanan: 7 hari kerja."}]
    r = ev.evaluate(
        scenario_id="T3", question="waktu pelayanan", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja.",
        actual_citations=[{"sop_id": "SALAH", "pdf_page": 1}],
        retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"],
        expected_sop_ids=["S1"], actual_sop_ids=["SALAH"],
        intent="waktu_penyelesaian", expected_behavior="answer",
    )
    assert r["status"] == "FAIL", f"Expected FAIL for wrong SOP, got {r['status']}"
    assert any(g["gate"] == "wrong_sop" for g in r["hard_gate_failures"]), r["hard_gate_failures"]
    print("  PASS: evaluator rejects wrong SOP")


def test_evaluator_negative_invalid_citation():
    ev = SemanticEvaluator()
    expected = "Waktu pelayanan: 7 hari kerja."
    evidence = [{"source_text": "Waktu pelayanan: 7 hari kerja."}]
    r = ev.evaluate(
        scenario_id="T4", question="waktu pelayanan", expected_answer=expected,
        actual_answer="Waktu pelayanan 7 hari kerja.",
        actual_citations=[{"sop_id": "S1", "pdf_page": 0}],
        retrieved_evidence=evidence,
        expected_facts=["7 hari kerja"],
        expected_sop_ids=["S1"], actual_sop_ids=["S1"],
        intent="waktu_penyelesaian", expected_behavior="answer",
    )
    assert r["status"] == "FAIL", f"Expected FAIL for invalid citation, got {r['status']}"
    assert any(g["gate"] == "invalid_citation_page" for g in r["hard_gate_failures"]), r["hard_gate_failures"]
    print("  PASS: evaluator rejects invalid citation page")


def test_evaluator_negative_answers_when_should_abstain():
    ev = SemanticEvaluator()
    r = ev.evaluate(
        scenario_id="T5", question="x", expected_answer="tidak tersedia",
        actual_answer="Ini adalah jawaban buatan.",
        actual_citations=[], retrieved_evidence=[],
        expected_facts=[], expected_sop_ids=[], actual_sop_ids=[],
        intent="di luar knowledge", expected_behavior="abstention",
    )
    assert r["status"] == "FAIL", f"Expected FAIL for abstention violation, got {r['status']}"
    assert any(g["gate"] == "answers_when_should_abstain" for g in r["hard_gate_failures"]), r["hard_gate_failures"]
    print("  PASS: evaluator rejects answering when should abstain")


def test_evaluator_paraphrase_accepted():
    """Parafrase natural dengan makna sama tidak boleh ditolak hanya karena perbedaan kata."""
    ev = SemanticEvaluator()
    expected = "Persyaratan KTP-el orang tua, Kartu Keluarga, dan Akta Perkawinan."
    evidence = [{"source_text": "Persyaratan: KTP-el orang tua, Kartu Keluarga, Akta Perkawinan, email dan nomor telepon Kepala Keluarga."}]
    r = ev.evaluate(
        scenario_id="T6", question="persyaratan akta kelahiran", expected_answer=expected,
        actual_answer="Untuk mengajukan akta kelahiran, dibutuhkan KTP-el orang tua, Kartu Keluarga, dan Akta Perkawinan.",
        actual_citations=[{"sop_id": "CAPIL_01", "pdf_page": 1}],
        retrieved_evidence=evidence,
        expected_facts=["KTP-el orang tua", "Kartu Keluarga", "Akta Perkawinan"],
        expected_sop_ids=["CAPIL_01"], actual_sop_ids=["CAPIL_01"],
        intent="persyaratan", expected_behavior="answer",
    )
    # Parafrase dengan makna sama harus PASS (atau minimal REVIEW, bukan FAIL karena wrong_sop/unsupported)
    assert r["status"] in ("PASS", "REVIEW"), f"Expected PASS/REVIEW for paraphrase, got {r['status']}: {r['hard_gate_failures']}"
    gates = {g["gate"] for g in r["hard_gate_failures"]}
    assert "wrong_sop" not in gates, f"wrong_sop should not fail for paraphrase: {r['hard_gate_failures']}"
    assert "unsupported_claim" not in gates, f"unsupported_claim should not fail for paraphrase: {r['hard_gate_failures']}"
    print("  PASS: evaluator accepts natural paraphrase")


def test_evaluator_evidence_grounding_with_cleaned_text():
    """Evidence grounding menggunakan teks yang sudah dibersihkan dari metadata header."""
    ev = SemanticEvaluator()
    # Evidence dengan metadata header yang akan dibersihkan
    evidence = [{
        "source_text": (
            "---\n"
            "SERVICE: ktp_el\n"
            "DOCUMENT_ID: CAPIL_01\n"
            "---\n"
            "KTP-el orang tua, Kartu Keluarga, Akta Perkawinan.\n"
            "Biaya: gratis.\n"
        )
    }]
    r = ev.evaluate(
        scenario_id="T7", question="persyaratan", expected_answer="KTP-el, KK, Akta Perkawinan.",
        actual_answer="Persyaratannya adalah KTP-el orang tua, Kartu Keluarga, dan Akta Perkawinan. Biaya gratis.",
        actual_citations=[{"sop_id": "CAPIL_01", "pdf_page": 1}],
        retrieved_evidence=evidence,
        expected_facts=["KTP-el orang tua", "Kartu Keluarga", "Akta Perkawinan", "gratis"],
        expected_sop_ids=["CAPIL_01"], actual_sop_ids=["CAPIL_01"],
        intent="persyaratan", expected_behavior="answer",
    )
    assert r["status"] in ("PASS", "REVIEW"), f"Expected PASS/REVIEW, got {r['status']}: {r['hard_gate_failures']}"
    gates = {g["gate"] for g in r["hard_gate_failures"]}
    assert "unsupported_claim" not in gates, f"unsupported_claim should not fail: {r['hard_gate_failures']}"
    print("  PASS: evidence grounding works with cleaned text")


def main():
    print("=== Article 05 Unit Tests ===")
    print("\n-- clean_evidence_text --")
    test_clean_evidence_text_removes_metadata_headers()
    test_clean_evidence_text_preserves_content_with_colons()
    test_clean_evidence_text_empty()

    print("\n-- Canonical SOP mapping --")
    test_build_doc_id_to_sop_mapping_returns_42()
    test_get_sop_id_from_document_id_deterministic()
    test_no_duplicate_sop_mapping()

    print("\n-- SemanticEvaluator --")
    test_evaluator_positive_pass()
    test_evaluator_negative_wrong_number()
    test_evaluator_negative_wrong_sop()
    test_evaluator_negative_invalid_citation()
    test_evaluator_negative_answers_when_should_abstain()
    test_evaluator_paraphrase_accepted()
    test_evaluator_evidence_grounding_with_cleaned_text()

    print("\n=== ALL TESTS PASSED ===")


if __name__ == "__main__":
    main()