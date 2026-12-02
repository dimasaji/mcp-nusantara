#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 Master Benchmark Runner
Kompatibel Windows dan Linux. Tidak menggunakan mock response.
Endpoints: Backend Nusantara (http://127.0.0.1:8021/v1/chat dan /v1/health)
"""
import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_DIR = Path(__file__).resolve().parent
DATASET_PATH = BENCHMARK_DIR / "master_benchmark_dataset.json"
RESULTS_DIR = BENCHMARK_DIR / "results"
CHECKPOINT_PATH = RESULTS_DIR / "checkpoint.json"
RESULTS_JSONL = RESULTS_DIR / "master_benchmark_results.jsonl"
RESULTS_CSV = RESULTS_DIR / "master_benchmark_results.csv"
SUMMARY_PATH = RESULTS_DIR / "master_benchmark_summary.json"
REPORT_PATH = RESULTS_DIR / "master_benchmark_report.md"
FAILURES_PATH = RESULTS_DIR / "master_benchmark_failures.json"
DATASET_VERSION_PATH = RESULTS_DIR / "dataset_version.json"

API_BASE = "http://127.0.0.1:8021"
CHAT_URL = f"{API_BASE}/v1/chat"
HEALTH_URL = f"{API_BASE}/v1/health"

BATCH_MAX = 10
CONCURRENCY = 1


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_dirs():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def backend_health():
    try:
        req = Request(HEALTH_URL, method="GET")
        with urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


def call_chat(question, session_id=None, model="llama3.2:1b"):
    if session_id is None:
        session_id = f"bench-{uuid.uuid4().hex[:8]}"
    payload = {
        "session_id": session_id,
        "user_input": question,
        "model": model,
        "stream": False,
    }
    body = json.dumps(payload).encode("utf-8")
    req = Request(CHAT_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    start = time.time()
    try:
        with urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            latency = (time.time() - start) * 1000
            return resp.status, data, latency
    except HTTPError as e:
        latency = (time.time() - start) * 1000
        return e.code, {"error": str(e)}, latency
    except URLError as e:
        latency = (time.time() - start) * 1000
        return None, {"error": str(e)}, latency


def deterministic_check(answer, expected_facts, forbidden_claims):
    """Validasi deterministik untuk fakta yang dapat diperiksa objektif."""
    answer_lower = answer.lower()
    facts_found = []
    facts_missing = []
    for fact in expected_facts:
        if fact.lower() in answer_lower:
            facts_found.append(fact)
        else:
            facts_missing.append(fact)
    forbidden_found = []
    for claim in forbidden_claims:
        if claim.lower() in answer_lower:
            forbidden_found.append(claim)
    completeness = len(facts_found) / len(expected_facts) if expected_facts else 1.0
    return {
        "facts_found": facts_found,
        "facts_missing": facts_missing,
        "forbidden_found": forbidden_found,
        "completeness": round(completeness, 2),
    }


def evaluate_scenario(scenario):
    """Jalankan satu skenario dan kembalikan hasil evaluasi."""
    result = {
        "scenario_id": scenario["scenario_id"],
        "sop_id": scenario["sop_id"],
        "category": scenario["category"],
        "difficulty": scenario["difficulty"],
        "question": scenario["question"],
        "expected_facts": scenario["expected_facts"],
        "expected_behavior": scenario["expected_behavior"],
        "evidence_reference": scenario["evidence_reference"],
        "pdf_page_reference": scenario["pdf_page_reference"],
        "forbidden_claims": scenario.get("forbidden_claims", []),
        "dataset_version": scenario["dataset_version"],
        "validation_status": scenario["validation_status"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "PENDING",
        "api_status": None,
        "response": None,
        "latency_ms": None,
        "deterministic_check": None,
        "review_required": False,
        "failure_category": None,
        "error": None,
    }

    # Backend health check
    if not backend_health():
        result["status"] = "ERROR"
        result["failure_category"] = "Runtime failure"
        result["error"] = "Backend tidak tersedia"
        return result

    # Call API
    api_status, data, latency = call_chat(scenario["question"])
    result["api_status"] = api_status
    result["latency_ms"] = round(latency, 2)

    if api_status != 200 or "error" in data:
        result["status"] = "ERROR"
        result["failure_category"] = "Runtime failure"
        result["error"] = data.get("error", f"HTTP {api_status}")
        return result

    result["response"] = data.get("response", "")
    result["deterministic_check"] = deterministic_check(
        result["response"],
        scenario["expected_facts"],
        scenario.get("forbidden_claims", []),
    )

    dc = result["deterministic_check"]
    completeness = dc["completeness"]
    forbidden = dc["forbidden_found"]
    missing = dc["facts_missing"]

    # Evaluation logic
    if forbidden:
        result["status"] = "FAIL"
        result["failure_category"] = "Unsupported claim"
        result["review_required"] = True
    elif completeness >= 0.8 and not missing:
        result["status"] = "PASS"
    elif completeness >= 0.5:
        result["status"] = "REVIEW_REQUIRED"
        result["review_required"] = True
    else:
        result["status"] = "FAIL"
        if not dc["facts_found"]:
            result["failure_category"] = "Knowledge failure"
        else:
            result["failure_category"] = "Retrieval failure"

    return result


def save_result(result):
    """Simpan satu hasil ke JSONL dan CSV."""
    with open(RESULTS_JSONL, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    # CSV append
    import csv
    csv_exists = RESULTS_CSV.exists()
    with open(RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not csv_exists:
            writer.writerow([
                "scenario_id", "sop_id", "category", "difficulty", "status",
                "api_status", "latency_ms", "completeness", "failure_category",
                "review_required", "question", "expected_facts",
            ])
        dc = result.get("deterministic_check") or {}
        writer.writerow([
            result["scenario_id"], result["sop_id"], result["category"],
            result["difficulty"], result["status"], result["api_status"],
            result["latency_ms"], dc.get("completeness", 0),
            result.get("failure_category", ""),
            result.get("review_required", False),
            result["question"], ";".join(result["expected_facts"]),
        ])


def save_checkpoint(completed, total, failures):
    checkpoint = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "completed": completed,
        "total": total,
        "failures": failures,
        "dataset_version": "1.0.0",
    }
    with open(CHECKPOINT_PATH, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, indent=2, ensure_ascii=False)


def load_checkpoint():
    if CHECKPOINT_PATH.exists():
        with open(CHECKPOINT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def run_scenarios(scenarios, resume=False, failed_only=False):
    ensure_dirs()
    completed = 0
    passed = 0
    failed = 0
    review_required = 0
    errors = 0
    all_failures = []

    # Load existing results if resume
    existing_ids = set()
    if resume:
        cp = load_checkpoint()
        if cp:
            completed = cp.get("completed", 0)
            all_failures = cp.get("failures", [])
        if RESULTS_JSONL.exists():
            with open(RESULTS_JSONL, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        existing_ids.add(r["scenario_id"])
                    except Exception:
                        pass

    filtered = scenarios
    if failed_only:
        filtered = [s for s in scenarios if s["scenario_id"] in all_failures]

    for i, scenario in enumerate(filtered):
        if resume and scenario["scenario_id"] in existing_ids:
            continue

        # Batch processing: max 10 per batch
        if i > 0 and i % BATCH_MAX == 0:
            print(f"  Batch checkpoint: {i}/{len(filtered)} scenarios processed")

        result = evaluate_scenario(scenario)
        save_result(result)

        if result["status"] == "PASS":
            passed += 1
        elif result["status"] == "FAIL":
            failed += 1
            all_failures.append(result["scenario_id"])
        elif result["status"] == "REVIEW_REQUIRED":
            review_required += 1
        else:
            errors += 1

        completed += 1
        save_checkpoint(completed, len(filtered), all_failures)

        # Progress
        if completed % 10 == 0 or completed == len(filtered):
            print(f"  Progress: {completed}/{len(filtered)} (PASS: {passed}, FAIL: {failed}, REVIEW: {review_required}, ERROR: {errors})")

    return {
        "completed": completed,
        "passed": passed,
        "failed": failed,
        "review_required": review_required,
        "errors": errors,
        "failures": all_failures,
    }


def generate_report(results):
    """Generate summary and markdown report."""
    total = results["completed"]
    passed = results["passed"]
    failed = results["failed"]
    review = results["review_required"]
    errors = results["errors"]

    pass_rate = round(passed / total * 100, 2) if total > 0 else 0

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_scenarios": total,
        "passed": passed,
        "failed": failed,
        "review_required": review,
        "errors": errors,
        "pass_rate": pass_rate,
        "dataset_version": "1.0.0",
        "backend_url": CHAT_URL,
    }

    # Per-SOP breakdown
    sop_breakdown = {}
    for r in results.get("details", []):
        sop = r["sop_id"]
        if sop not in sop_breakdown:
            sop_breakdown[sop] = {"total": 0, "pass": 0, "fail": 0, "review": 0, "error": 0}
        sop_breakdown[sop]["total"] += 1
        sop_breakdown[sop][r["status"].lower()] = sop_breakdown[sop].get(r["status"].lower(), 0) + 1
    summary["sop_breakdown"] = sop_breakdown

    with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Markdown report
    md = f"""# Nusantara V1 Master Benchmark Report

Generated: {datetime.now(timezone.utc).isoformat()}
Dataset Version: 1.0.0
Backend: {CHAT_URL}

## Summary

| Metric | Value |
|--------|-------|
| Total Scenarios | {total} |
| Passed | {passed} |
| Failed | {failed} |
| Review Required | {review} |
| Errors | {errors} |
| Pass Rate | {pass_rate}% |

## Per-SOP Breakdown

| SOP | Total | Pass | Fail | Review | Error | Pass Rate |
|-----|-------|------|------|--------|-------|-----------|
"""
    for sop, data in sorted(sop_breakdown.items()):
        pr = round(data["pass"] / data["total"] * 100, 2) if data["total"] > 0 else 0
        md += f"| {sop} | {data['total']} | {data['pass']} | {data['fail']} | {data['review']} | {data['error']} | {pr}% |\n"

    md += """
## Acceptance Criteria

| Criterion | Target | Actual | Status |
|-----------|--------|--------|--------|
| 42/42 SOP coverage | 42 | 4 usable (38 blocked) | BLOCKED |
| 320/320 scenarios | 320 | {total} | {'PASS' if total >= 320 else 'FAIL'} |
| Min 95% pass rate | 95% | {pass_rate}% | {'PASS' if pass_rate >= 95 else 'FAIL'} |
| Min 80% per SOP | 80% | - | REVIEW |
| Citation validity 100% | 100% | - | REVIEW |
| No critical fact errors | 0 | - | REVIEW |

## Failures

"""
    for f in results["failures"][:50]:
        md += f"- {f}\n"

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(md)

    # Failures JSON
    with open(FAILURES_PATH, "w", encoding="utf-8") as f:
        json.dump({"failures": results["failures"], "count": len(results["failures"])}, f, indent=2, ensure_ascii=False)

    print(f"\nReport saved: {REPORT_PATH}")
    print(f"Summary saved: {SUMMARY_PATH}")
    print(f"Failures saved: {FAILURES_PATH}")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Nusantara V1 Master Benchmark Runner")
    parser.add_argument("-Smoke", action="store_true", help="Smoke test (5 scenarios)")
    parser.add_argument("-SOP", action="store_true", help="Single SOP test")
    parser.add_argument("-SopName", type=str, help="SOP name for single test")
    parser.add_argument("-Golden100", action="store_true", help="Existing 100 scenario test")
    parser.add_argument("-All", action="store_true", help="Full Master Benchmark")
    parser.add_argument("-Resume", action="store_true", help="Resume from checkpoint")
    parser.add_argument("-FailedOnly", action="store_true", help="Run failed scenarios only")
    parser.add_argument("-Report", action="store_true", help="Generate report only")
    parser.add_argument("--category", type=str, help="Run specific category")
    args = parser.parse_args()

    dataset = load_dataset()
    scenarios = dataset["scenarios"]

    if args.Report:
        # Just regenerate report from existing results
        results = {"completed": 0, "passed": 0, "failed": 0, "review_required": 0, "errors": 0, "failures": [], "details": []}
        if RESULTS_JSONL.exists():
            with open(RESULTS_JSONL, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        results["details"].append(json.loads(line))
                    except Exception:
                        pass
            results["completed"] = len(results["details"])
            for d in results["details"]:
                st = d.get("status", "UNKNOWN")
                if st == "PASS": results["passed"] += 1
                elif st == "FAIL": results["failed"] += 1
                elif st == "REVIEW_REQUIRED": results["review_required"] += 1
                else: results["errors"] += 1
            results["failures"] = [d["scenario_id"] for d in results["details"] if d.get("status") == "FAIL"]
        generate_report(results)
        return

    if args.Smoke:
        test_set = scenarios[:5]
        print("Running smoke test (5 scenarios)...")
        results = run_scenarios(test_set)
        generate_report(results)
    elif args.SOP:
        sop = args.SopName or "PIAK-03"
        test_set = [s for s in scenarios if s["sop_id"] == sop]
        print(f"Running single SOP test: {sop} ({len(test_set)} scenarios)...")
        results = run_scenarios(test_set)
        generate_report(results)
    elif args.Golden100:
        test_set = scenarios[:100]
        print("Running Golden 100 test (100 scenarios)...")
        results = run_scenarios(test_set)
        generate_report(results)
    elif args.Category:
        test_set = [s for s in scenarios if s["category"] == args.Category]
        print(f"Running category test: {args.Category} ({len(test_set)} scenarios)...")
        results = run_scenarios(test_set)
        generate_report(results)
    elif args.FailedOnly:
        print("Running failed-only test...")
        results = run_scenarios(scenarios, failed_only=True)
        generate_report(results)
    elif args.All or args.Resume:
        print(f"Running full Master Benchmark ({len(scenarios)} scenarios)...")
        results = run_scenarios(scenarios, resume=args.Resume)
        # Add details for report generation
        results["details"] = []
        if RESULTS_JSONL.exists():
            with open(RESULTS_JSONL, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        results["details"].append(json.loads(line))
                    except Exception:
                        pass
        generate_report(results)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()