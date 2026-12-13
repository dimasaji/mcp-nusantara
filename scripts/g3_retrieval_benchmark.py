"""
G3 Retrieval Benchmark — baseline pengukuran recall@5, MRR, p95 latency.
Menggunakan KnowledgeEngine (hybrid retrieval: semantic IndoBERT + lexical boost)
dengan golden set held-out (tests/golden_retrieval_set.jsonl).
Hasil ditulis ke reports/eval-retrieval-<sha>.json.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.nusantara_config import load_nusantara_config
from app.knowledge.engine import KnowledgeEngine

GOLDEN_SET = Path("tests/golden_retrieval_set.jsonl")
REPORT_DIR = Path("reports")


def load_golden_cases(path: Path) -> list[dict]:
    cases = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            cases.append(json.loads(line))
    return cases


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()[:12]
    except Exception:
        return "unknown"


def main() -> int:
    REPORT_DIR.mkdir(exist_ok=True)
    sha = git_sha()
    cases = load_golden_cases(GOLDEN_SET)

    config = load_nusantara_config()
    engine = KnowledgeEngine(nusantara_config=config)

    results = []
    latencies = []
    recall_hits = 0
    n_recall_cases = 0
    mrr_sum = 0.0
    abstain_correct = 0
    abstain_total = 0

    for case in cases:
        query = case["query"]
        expected = set(case["expected_document_ids"])
        must_abstain = case["must_abstain"]

        t0 = time.perf_counter()
        try:
            evidences = engine.search_knowledge(query, top_k=5)
        except Exception as exc:
            evidences = []
            print(f"ERROR {case['case_id']}: {exc}", file=sys.stderr)
        t1 = time.perf_counter()
        latency_ms = (t1 - t0) * 1000.0
        latencies.append(latency_ms)

        retrieved_ids = [e.document_id for e in evidences]

        # recall@5: expected docs within top-5 (hanya kasus dengan expected non-kosong, non-abstain)
        recall_hit = False
        mrr = 0.0
        is_recall_case = bool(expected) and not must_abstain
        if is_recall_case:
            for rank, doc_id in enumerate(retrieved_ids, start=1):
                if doc_id in expected:
                    recall_hit = True
                    mrr = 1.0 / rank
                    break
            if recall_hit:
                recall_hits += 1
            mrr_sum += mrr
            n_recall_cases += 1

        # abstain correctness: must_abstain case should return empty
        abstain_ok = True
        if must_abstain:
            abstain_total += 1
            if len(evidences) == 0:
                abstain_correct += 1
            else:
                abstain_ok = False

        results.append({
            "case_id": case["case_id"],
            "query": query,
            "sop_id": case["sop_id"],
            "case_type": case["case_type"],
            "must_abstain": must_abstain,
            "retrieved_document_ids": retrieved_ids,
            "recall5_hit": recall_hit,
            "mrr": round(mrr, 4),
            "latency_ms": round(latency_ms, 2),
            "abstain_correct": abstain_ok,
        })
        print(f"{case['case_id']}: recall5={recall_hit} mrr={mrr:.3f} lat={latency_ms:.1f}ms abstain_ok={abstain_ok}")

    n_non_abstain = len([c for c in cases if not c["must_abstain"]])
    recall_at_5 = (recall_hits / n_recall_cases) if n_recall_cases else 0.0
    mrr = (mrr_sum / n_recall_cases) if n_recall_cases else 0.0
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95) - 1] if latencies else 0.0
    abstain_recall = (abstain_correct / abstain_total) if abstain_total else 0.0

    report = {
        "contract": "NUS-V1-FS-CONTRACT-002",
        "gate": "G3",
        "set_id": "retrieval-golden-v1",
        "set_version": "1.0.0",
        "git_sha": sha,
        "retrieval_path": "KnowledgeEngine.search_knowledge (hybrid: IndoBERT dense + lexical boost)",
        "embedding_model": config.embedding.model,
        "embedding_dimension": config.embedding.dimension,
        "num_cases": len(cases),
        "num_non_abstain": n_non_abstain,
        "num_recall_cases": n_recall_cases,
        "recall_at_5": round(recall_at_5, 4),
        "mrr": round(mrr, 4),
        "p95_latency_ms": round(p95_latency, 2),
        "abstain_recall": round(abstain_recall, 4),
        "proposed_targets": {
            "recall_at_5": ">= 0.90",
            "p95_latency_ms": "< 300",
        },
        "cases": results,
    }

    out = REPORT_DIR / f"eval-retrieval-{sha}.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("\n=== SUMMARY ===")
    print(f"recall@5 : {recall_at_5:.3f} (target >= 0.90)")
    print(f"MRR      : {mrr:.3f}")
    print(f"p95 lat  : {p95_latency:.1f} ms (target < 300 ms)")
    print(f"abstain  : {abstain_recall:.3f} ({abstain_correct}/{abstain_total})")
    print(f"report   : {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
