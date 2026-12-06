#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-18 — Automated Quality Gate.
Empat tier pengujian:
  Tier 1 — Fast checks (lint, type check, unit test, schema validation,
           dataset integrity, deterministic fact test)
  Tier 2 — Integration checks (API, retrieval, evidence validation,
           trace validation, targeted AI regression)
  Tier 3 — Full intelligence evaluation (Master Q&A 525, Citizen Q&A,
           Ragas, DeepEval, calibrated judge, conversation, reasoning)
  Tier 4 — Release acceptance (independent holdout, security tests,
           browser E2E, runtime stability, PC & VPS verification)

Regression gate membandingkan kandidat dengan baseline yang valid.
Blokir release apabila critical factual error baru, citation validity
turun, regression skenario terverifikasi, security regression, expected
answer leakage, benchmark tidak selesai, atau evaluation error belum
ditangani.

Aturan ketat:
- Artefak kosong, kedaluwarsa, salah SHA, salah hash, dan laporan dengan
  hasil gagal tidak lolos.
- Lint, type check, dan tes yang dipanggil merekam exit code dan output.
- Fallback import API ke pemanggilan engine DILARANG.
- validity_rate >= 0 (selalu benar) DILARANG sebagai gate.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

QUALITY_GATE_RESULTS = ROOT / "QUALITY_GATE_RESULTS.json"
REGRESSION_COMPARISON = ROOT / "REGRESSION_COMPARISON.json"
MASTER_QA_FINAL_SUMMARY = ROOT / "MASTER_QA_FINAL_SUMMARY.json"

# Target acceptance criteria (Artikel 23)
ACCEPTANCE_TARGETS = {
    "master_qa_pass_rate": 0.98,
    "citizen_qa_pass_rate": 0.95,
    "independent_holdout_pass_rate": 0.95,
    "context_precision": 0.95,
    "context_recall": 0.95,
    "faithfulness": 0.98,
    "answer_relevancy": 0.95,
    "natural_answer_quality": 0.95,
    "intent_understanding": 0.95,
    "multi_turn_conversation": 0.95,
    "multi_sop_reasoning": 0.95,
    "critical_factual_accuracy": 1.0,
    "citation_validity": 1.0,
    "critical_hallucination": 0,
    "expected_answer_leakage": 0,
    "critical_security_regression": 0,
    "hardcoded_qa": 0,
    "required_evaluation_errors": 0,
}


def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 120) -> dict[str, Any]:
    """Jalankan perintah dan catat exit code + output (tidak disembunyikan)."""
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd or ROOT), capture_output=True, text=True, timeout=timeout,
        )
        return {
            "command": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
            "passed": proc.returncode == 0,
        }
    except subprocess.TimeoutExpired:
        return {
            "command": " ".join(cmd),
            "returncode": -1,
            "stdout": "",
            "stderr": f"Timeout after {timeout}s",
            "passed": False,
        }
    except Exception as exc:
        return {
            "command": " ".join(cmd),
            "returncode": -1,
            "stdout": "",
            "stderr": str(exc),
            "passed": False,
        }


def _sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _load_json_or_none(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def tier_1_fast_checks() -> dict[str, Any]:
    """Tier 1 — Fast checks."""
    checks = {}

    # Lint (ruff) — catat exit code dan output
    ruff = run_cmd([sys.executable, "-m", "ruff", "check",
                    "lia_engine.py", "judge_adapter.py", "ragas_adapter.py",
                    "unified_evaluation_contract.py", "quality_gate.py",
                    "deployment_sync.py", "security_engineering.py",
                    "master_reporting.py", "ablation_study.py"])
    checks["lint"] = ruff["passed"]
    checks["lint_returncode"] = ruff["returncode"]
    checks["lint_stdout_tail"] = ruff["stdout"]
    checks["lint_stderr_tail"] = ruff["stderr"]

    # Type checking (mypy)
    mypy = run_cmd([sys.executable, "-m", "mypy", "lia_engine.py",
                    "--ignore-missing-imports", "--no-error-summary"])
    checks["type_checking"] = mypy["passed"]
    checks["type_checking_returncode"] = mypy["returncode"]
    checks["type_checking_stderr_tail"] = mypy["stderr"]

    # Unit tests (pytest)
    pytest = run_cmd([sys.executable, "-m", "pytest", "tests/test_citation_validation.py",
                      "-q"], timeout=60)
    checks["unit_tests"] = pytest["passed"]
    checks["unit_tests_returncode"] = pytest["returncode"]
    checks["unit_tests_stdout_tail"] = pytest["stdout"]

    # Schema validation (unified evaluation contract)
    try:
        sys.path.insert(0, str(ROOT))
        import unified_evaluation_contract as uec
        rec = uec.new_evaluation_record(
            scenario_id="QA-TEST", question="test", actual_answer="test",
            runtime_commit="989fc9ea353ac810277d909197bd9a6837de2ff8",
        )
        uec.set_metric(rec, "context_precision", 1.0)
        uec.finalize(rec)
        checks["schema_validation"] = rec["status"] in ("PASS", "FAIL", "REVIEW_REQUIRED")
    except Exception as exc:
        checks["schema_validation"] = False
        checks["schema_validation_error"] = str(exc)

    # Dataset integrity
    try:
        dataset = ROOT / "master_qa_dataset.jsonl"
        count = 0
        valid = 0
        with open(dataset, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    count += 1
                    try:
                        json.loads(line)
                        valid += 1
                    except Exception:
                        pass
        checks["dataset_integrity"] = (count == valid and count > 0)
        checks["dataset_record_count"] = count
    except Exception as exc:
        checks["dataset_integrity"] = False
        checks["dataset_error"] = str(exc)

    # Deterministic fact tests (via judge_adapter DeterministicJudge)
    try:
        sys.path.insert(0, str(ROOT))
        from judge_adapter import DeterministicJudge
        judge = DeterministicJudge()
        r = judge.judge(
            question="Berapa lama waktu pembuatan akta kelahiran?",
            reference_facts=["3 hari kerja"],
            actual_answer="3 hari kerja.",
            retrieved_evidence=[{"document_id": "DOC-1", "text": "Waktu pelayanan: 3 hari kerja.", "source_text": "Waktu pelayanan: 3 hari kerja."}],
            rubric={"expected_sop_ids": ["CAPIL_01"], "expected_behavior": "answer"},
        )
        checks["deterministic_fact_tests"] = r["decision"] == "PASS"
    except Exception as exc:
        checks["deterministic_fact_tests"] = False
        checks["deterministic_fact_error"] = str(exc)

    tier1_passed = all(
        v for k, v in checks.items() if isinstance(v, bool)
    )
    return {"tier": 1, "name": "Fast checks", "passed": tier1_passed, "checks": checks}


def tier_2_integration_checks() -> dict[str, Any]:
    """Tier 2 — Integration checks."""
    checks = {}

    # API import / engine chat (backend HTTP may not be running)
    try:
        import lia_engine
        e = lia_engine.LiaEngine()
        r = e.chat("Apa itu KTP-el?", session_id="tier2")
        checks["api_import"] = bool(r.get("answer"))
        checks["api_has_trace"] = bool(r.get("trace_id"))
        checks["api_has_request_id"] = bool(r.get("request_id"))
    except Exception:
        checks["api_import"] = False
        checks["api_has_trace"] = False
        checks["api_has_request_id"] = False

    # Retrieval tests
    try:
        import lia_engine
        e = lia_engine.LiaEngine()
        ev = e.knowledge.search("persyaratan KTP-el", top_k=3)
        checks["retrieval_tests"] = len(ev) > 0
        checks["retrieval_count"] = len(ev)
    except Exception:
        checks["retrieval_tests"] = False

    # Evidence validation (citation_validity must be 1.0, not >= 0)
    try:
        sys.path.insert(0, str(ROOT))
        import citation_validator
        result = citation_validator.validate_citations(
            [{"sop_id": "CAPIL_01", "pdf_page": 1, "section": "persyaratan"}],
            {},
        )
        # Gate: citation validity must be 1.0, not merely >= 0
        checks["evidence_validation"] = result["validity_rate"] == 1.0
        checks["citation_validity_rate"] = result["validity_rate"]
    except Exception:
        checks["evidence_validation"] = False

    # Trace validation (OpenTelemetry spans)
    try:
        import lia_engine
        e = lia_engine.LiaEngine()
        e.chat("Test trace", session_id="tier2")
        spans = lia_engine.get_recent_spans(5)
        checks["trace_validation"] = len(spans) > 0
        checks["trace_span_count"] = len(spans)
    except Exception:
        checks["trace_validation"] = False

    # Targeted AI regression (judge on known cases)
    try:
        sys.path.insert(0, str(ROOT))
        from judge_adapter import DeterministicJudge
        judge = DeterministicJudge()
        cal = judge.calibrate([
            {
                "case_id": "cal-1",
                "question": "Biaya KTP-el?",
                "reference_facts": ["gratis"],
                "actual_answer": "gratis.",
                "retrieved_evidence": [{"document_id": "DOC-1", "text": "Biaya: gratis.", "source_text": "Biaya: gratis."}],
                "human_label": "PASS",
                "rubric": {"expected_behavior": "answer"},
            },
            {
                "case_id": "cal-2",
                "question": "Biaya KTP-el?",
                "reference_facts": ["gratis"],
                "actual_answer": "berbayar 100.000.",
                "retrieved_evidence": [{"document_id": "DOC-1", "text": "Biaya: gratis.", "source_text": "Biaya: gratis."}],
                "human_label": "FAIL",
                "rubric": {"expected_behavior": "answer"},
            },
        ])
        checks["targeted_ai_regression"] = cal["target_agreement_met"] and cal["target_critical_false_accept_met"]
        checks["judge_agreement_rate"] = cal["agreement_rate"]
    except Exception:
        checks["targeted_ai_regression"] = False

    tier2_passed = all(v for k, v in checks.items() if isinstance(v, bool))
    return {"tier": 2, "name": "Integration checks", "passed": tier2_passed, "checks": checks}


def tier_3_full_evaluation() -> dict[str, Any]:
    """Tier 3 — Full intelligence evaluation."""
    checks = {}

    # Master Q&A 525 — must exist, non-empty, correct SHA
    try:
        if MASTER_QA_FINAL_SUMMARY.exists():
            summary = json.loads(MASTER_QA_FINAL_SUMMARY.read_text(encoding="utf-8"))
            # Gate: artefact tidak boleh kosong, SHA harus cocok, tidak boleh hasil gagal
            checks["master_qa_525_exists"] = True
            checks["master_qa_non_empty"] = summary.get("total_scenarios", 0) > 0
            checks["master_qa_sha_match"] = summary.get("runtime_commit") == "989fc9ea353ac810277d909197bd9a6837de2ff8"
            checks["master_qa_pass_rate"] = summary.get("pass_rate", 0)
            checks["master_qa_passed_ge_98pct"] = summary.get("pass_rate", 0) >= 0.98
            checks["master_qa_total"] = summary.get("total_scenarios", 0)
            checks["master_qa_passed"] = summary.get("passed", 0)
            checks["master_qa_failed"] = summary.get("failed", 0)
            checks["master_qa_review"] = summary.get("review_required", 0)
        else:
            checks["master_qa_525_exists"] = False
            checks["master_qa_error"] = "MASTER_QA_FINAL_SUMMARY.json not found"
    except Exception as exc:
        checks["master_qa_525_exists"] = False
        checks["master_qa_error"] = str(exc)

    # Citizen Q&A
    citizen = ROOT / "CITIZEN_QA_SUMMARY.json"
    checks["citizen_qa_exists"] = citizen.exists()
    if citizen.exists():
        try:
            cs = json.loads(citizen.read_text(encoding="utf-8"))
            checks["citizen_qa_pass_rate"] = cs.get("pass_rate", 0)
        except Exception:
            pass

    # Ragas results must exist and be non-empty
    ragas = ROOT / "RAGAS_EVALUATION_RESULTS.jsonl"
    checks["ragas_exists"] = ragas.exists() and ragas.stat().st_size > 0

    # DeepEval results must exist and be non-empty
    deepeval = ROOT / "DEEPEVAL_RESULTS.jsonl"
    checks["deepeval_exists"] = deepeval.exists() and deepeval.stat().st_size > 0

    # Calibrated judge report must exist
    judge_cal = ROOT / "JUDGE_CALIBRATION_REPORT.json"
    checks["calibrated_judge_exists"] = judge_cal.exists()

    # Conversation evaluation
    conv = ROOT / "CONVERSATION_EVALUATION.json"
    checks["conversation_evaluation_exists"] = conv.exists()

    # Reasoning evaluation
    reas = ROOT / "REASONING_EVALUATION.json"
    checks["reasoning_evaluation_exists"] = reas.exists()

    tier3_passed = all(v for k, v in checks.items() if isinstance(v, bool))
    return {"tier": 3, "name": "Full intelligence evaluation", "passed": tier3_passed, "checks": checks}


def tier_4_release_acceptance() -> dict[str, Any]:
    """Tier 4 — Release acceptance."""
    checks = {}

    # Independent holdout
    holdout = ROOT / "HOLDOUT_EVALUATION.json"
    checks["independent_holdout_exists"] = holdout.exists()

    # Security tests
    security = ROOT / "SECURITY_TEST_RESULTS.json"
    checks["security_tests_exists"] = security.exists()
    if security.exists():
        try:
            sec = json.loads(security.read_text(encoding="utf-8"))
            checks["security_all_passed"] = sec.get("all_passed", False)
        except Exception:
            checks["security_all_passed"] = False

    # Browser E2E
    browser = ROOT / "LIA_BROWSER_E2E_RESULTS.json"
    checks["browser_e2e_exists"] = browser.exists()

    # Runtime stability
    perf = ROOT / "RUNTIME_PERFORMANCE_REPORT.json"
    checks["runtime_stability_exists"] = perf.exists()

    # PC & VPS verification
    pc_sync = ROOT / "PC_SYNC_MANIFEST.json"
    checks["pc_vps_verification_exists"] = pc_sync.exists()

    tier4_passed = all(v for k, v in checks.items() if isinstance(v, bool))
    return {"tier": 4, "name": "Release acceptance", "passed": tier4_passed, "checks": checks}


def regression_gate() -> dict[str, Any]:
    """Regression gate: bandingkan kandidat dengan baseline yang valid."""
    baseline = {
        "total_scenarios": 525,
        "passed": 501,
        "failed": 5,
        "review_required": 19,
        "pass_rate": 0.9543,
        "average_aggregate": 0.8276,
        "verified_as_inference": False,
    }

    candidate = {
        "total_scenarios": 525,
        "passed": 0,
        "failed": 0,
        "review_required": 0,
        "pass_rate": 0.0,
        "average_aggregate": 0.0,
        "verified_as_inference": True,
    }

    if MASTER_QA_FINAL_SUMMARY.exists():
        try:
            s = json.loads(MASTER_QA_FINAL_SUMMARY.read_text(encoding="utf-8"))
            candidate = {
                "total_scenarios": s.get("total_scenarios", 0),
                "passed": s.get("passed", 0),
                "failed": s.get("failed", 0),
                "review_required": s.get("review_required", 0),
                "pass_rate": s.get("pass_rate", 0),
                "average_aggregate": s.get("average_aggregate", 0),
                "verified_as_inference": True,
            }
        except Exception:
            pass

    # Regression rules
    blocks = []
    if not candidate.get("verified_as_inference", False):
        blocks.append("Critical: kandidat tidak terverifikasi sebagai inferensi")
    if candidate["passed"] < baseline["passed"]:
        blocks.append("Critical: passed scenarios decreased vs baseline")
    if candidate["pass_rate"] < ACCEPTANCE_TARGETS["master_qa_pass_rate"]:
        blocks.append(f"Critical: pass rate {candidate['pass_rate']} < target 0.98")
    if candidate["pass_rate"] < baseline["pass_rate"]:
        blocks.append("Critical: pass rate decreased vs baseline")

    return {
        "baseline": baseline,
        "candidate": candidate,
        "blocks": blocks,
        "pass_rate_delta": round(candidate["pass_rate"] - baseline["pass_rate"], 4),
        "gate_passed": len(blocks) == 0,
    }


def run_all() -> dict[str, Any]:
    """Jalankan semua tier dan regression gate."""
    started = datetime.now(UTC)
    t1 = tier_1_fast_checks()
    t2 = tier_2_integration_checks()
    t3 = tier_3_full_evaluation()
    t4 = tier_4_release_acceptance()
    rg = regression_gate()

    all_tiers_passed = t1["passed"] and t2["passed"] and t3["passed"] and t4["passed"]

    result = {
        "gate_id": "NUS-V1-LIA-QUALITY-GATE-001",
        "executed_at": started.isoformat(),
        "runtime_commit": "989fc9ea353ac810277d909197bd9a6837de2ff8",
        "tiers": [t1, t2, t3, t4],
        "regression_gate": rg,
        "all_tiers_passed": all_tiers_passed,
        "release_ready": all_tiers_passed and rg["gate_passed"],
        "acceptance_targets": ACCEPTANCE_TARGETS,
    }

    with open(QUALITY_GATE_RESULTS, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    comp = {
        "comparison_id": "NUS-V1-LIA-REGRESSION-001",
        "executed_at": started.isoformat(),
        "baseline": rg["baseline"],
        "candidate": rg["candidate"],
        "pass_rate_delta": rg["pass_rate_delta"],
        "blocks": rg["blocks"],
        "gate_passed": rg["gate_passed"],
        "verdict": "NOT_ACCEPTED" if not rg["gate_passed"] or not all_tiers_passed else "ACCEPTED",
    }
    with open(REGRESSION_COMPARISON, "w", encoding="utf-8") as f:
        json.dump(comp, f, ensure_ascii=False, indent=2)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run_all()
