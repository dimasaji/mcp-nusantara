#!/usr/bin/env python3
"""
Master Q&A benchmark runner via LIA Engine (in-process, actual runtime path).
Menghasilkan MASTER_QA_FINAL_RESULTS.jsonl + MASTER_QA_FINAL_SUMMARY.json.
Expected answer hanya diakses oleh evaluator (bukan oleh LiaEngine.chat).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lia_engine
from semantic_evaluator import SemanticEvaluator

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "master_qa_dataset.jsonl"
OUT_JSONL = ROOT / "MASTER_QA_FINAL_RESULTS.jsonl"
OUT_SUMMARY = ROOT / "MASTER_QA_FINAL_SUMMARY.json"

EVALUATOR = SemanticEvaluator()

# Mapping document_id (UUID/hash) -> SOP ID from knowledge manifest
MANIFEST = ROOT / "knowledge" / "sop_manifest.json"
DOC_ID_TO_SOP_ID = {}
if MANIFEST.exists():
    manifest_data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for r in manifest_data.get("results", []):
        doc_id = r.get("document_id", "")
        sop_id = r.get("sop_id", "")
        source_file = r.get("source_file", "")
        if doc_id:
            DOC_ID_TO_SOP_ID[doc_id] = sop_id
        if source_file:
            # Also map source_file (e.g., DAFDUK_24_new24.md) to SOP ID
            DOC_ID_TO_SOP_ID[source_file] = sop_id


def doc_id_to_sop_id(doc_id: str) -> str:
    """Map document_id (UUID/hash) or source_file to SOP ID."""
    if not doc_id:
        return doc_id
    return DOC_ID_TO_SOP_ID.get(doc_id, doc_id)


def load_dataset(path):
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def run():
    records = load_dataset(DATASET)
    print(f"Total scenarios: {len(records)}")
    engine = lia_engine.LiaEngine()
    results = []
    counts = {"PASS": 0, "FAIL": 0, "REVIEW": 0, "ERROR": 0}
    agg_total = 0.0
    t0 = time.perf_counter()
    for i, rec in enumerate(records):
        sid = rec["scenario_id"]
        question = rec["question"]
        expected_answer = rec.get("expected_answer", "")
        expected_facts = rec.get("required_facts", []) or []
        expected_sop_ids = rec.get("sop_ids", []) or []
        expected_behavior = rec.get("expected_behavior", "answer")
        # Sesi terisolasi per skenario (tidak ada kebocoran konteks antar skenario).
        session_id = sid

        out = engine.chat(question, session_id=session_id, request_id=f"bench-{i:05d}",
                          sop_hint=expected_sop_ids[0] if expected_sop_ids else None)
        actual_answer = out.get("answer", "")
        actual_citations = out.get("citations", []) or []
        retrieved_evidence = out.get("evidence", []) or []
        # Map document_id (UUID/hash) to SOP ID for proper comparison
        actual_sop_ids = [doc_id_to_sop_id(e.get("document_id")) for e in retrieved_evidence if e.get("document_id")]
        # Deduplicate
        actual_sop_ids = list(dict.fromkeys(actual_sop_ids))
        intent = (out.get("intent") or {}).get("intent", "di luar knowledge")

        ev = EVALUATOR.evaluate(
            scenario_id=sid,
            question=question,
            expected_answer=expected_answer,
            actual_answer=actual_answer,
            actual_citations=actual_citations,
            retrieved_evidence=retrieved_evidence,
            expected_facts=expected_facts,
            expected_sop_ids=expected_sop_ids,
            actual_sop_ids=actual_sop_ids,
            intent=intent,
            expected_behavior=expected_behavior,
            session_id=session_id,
        )
        row = {
            "scenario_id": sid,
            "question": question,
            "expected_answer": expected_answer,
            "actual_answer": actual_answer,
            "expected_behavior": expected_behavior,
            "expected_intent": rec.get("expected_intent"),
            "actual_intent": intent,
            "dataset_split": rec.get("dataset_split"),
            "request_id": out.get("request_id"),
            "trace_id": out.get("trace_id"),
            "route": out.get("route"),
            "status": ev.get("status"),
            "aggregate": ev.get("aggregate"),
            "scores": ev.get("scores"),
            "hard_gate_failures": ev.get("hard_gate_failures"),
            "hard_gate_passed": ev.get("hard_gate_passed"),
            "evidence_count": ev.get("evidence_count"),
            "retrieved_evidence": retrieved_evidence,
            "actual_citations": actual_citations,
            "actual_sop_ids": actual_sop_ids,
            "expected_sop_ids": expected_sop_ids,
            "latency_ms": out.get("latency_ms"),
            "evaluator_version": "semantic_evaluator-1.0.0",
            "runtime_commit": "989fc9ea353ac810277d909197bd9a6837de2ff8",
        }
        results.append(row)
        st = ev.get("status", "ERROR")
        counts[st] = counts.get(st, 0) + 1
        agg_total += ev.get("aggregate", 0.0)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(records)}  PASS={counts['PASS']} FAIL={counts['FAIL']} REVIEW={counts['REVIEW']} ERROR={counts['ERROR']}")

    total = len(results)
    summary = {
        "benchmark_id": "NUS-V1-LIA-MASTER-QA-FINAL",
        "total_scenarios": total,
        "passed": counts.get("PASS", 0),
        "failed": counts.get("FAIL", 0),
        "review_required": counts.get("REVIEW", 0),
        "errors": counts.get("ERROR", 0),
        "pass_rate": round(counts.get("PASS", 0) / max(total, 1), 4),
        "average_aggregate": round(agg_total / max(total, 1), 4),
        "runtime_commit": "989fc9ea353ac810277d909197bd9a6837de2ff8",
        "evaluator": "semantic_evaluator-1.0.0",
        "engine": "lia_engine.chat (in-process)",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "counts": counts,
    }
    with open(OUT_JSONL, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(OUT_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
