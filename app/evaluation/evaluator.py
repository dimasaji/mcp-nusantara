"""Phase 12 - evaluasi 10 dimensi + baseline + deteksi REGRESSION. Tidak pernah auto-accept."""
from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.rag.store import tokenize

DIMENSIONS = ("correctness", "relevance", "groundedness", "retrieval_quality", "tool_accuracy",
              "policy_compliance", "latency", "reliability", "consistency", "cost",
              "completeness", "naturalness")


@dataclass
class EvalCase:
    case_id: str
    query: str
    expected_contains: list[str] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)
    expected_docs: list[str] | None = None
    expected_tool: str | None = None      # None = tidak dinilai; "none" = harus tanpa tool
    expected_policy: str | None = None
    requires_evidence: bool = False
    expected_complete: list[str] = field(default_factory=list)  # komponen yang harus ada dalam jawaban
    naturalness_expect: str | None = None  # "conversational" | "formal" | "simple"


@dataclass
class EvalRecord:
    case_id: str
    answer: str = ""
    evidence: list[str] = field(default_factory=list)
    retrieved_doc_ids: list[str] = field(default_factory=list)
    tool_called: str | None = None
    policy_decision: str | None = None
    latency_ms: float = 0.0
    error: bool = False
    cost: float = 0.0
    repeat_answers: list[str] = field(default_factory=list)
    completeness_components_found: list[str] = field(default_factory=list)
    naturalness_score: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def score_record(case: EvalCase, rec: EvalRecord, *, latency_target_ms: float = 2000.0,
                 cost_budget: float | None = None) -> dict[str, float | None]:
    ans = rec.answer.casefold()
    s: dict[str, float | None] = dict.fromkeys(DIMENSIONS)
    if case.expected_contains:
        s["correctness"] = sum(k.casefold() in ans for k in case.expected_contains) / len(case.expected_contains)
    q = set(tokenize(case.query))
    if q:
        s["relevance"] = len(q & set(tokenize(rec.answer))) / len(q)
    if rec.evidence:
        ev = set(tokenize(" ".join(rec.evidence)))
        at = [t for t in set(tokenize(rec.answer)) if len(t) > 3]
        s["groundedness"] = (sum(t in ev for t in at) / len(at)) if at else None
    elif case.requires_evidence:
        s["groundedness"] = 0.0
    if case.expected_docs:
        s["retrieval_quality"] = len(set(case.expected_docs) & set(rec.retrieved_doc_ids)) / len(set(case.expected_docs))
    if case.expected_tool is not None:
        want = None if case.expected_tool == "none" else case.expected_tool
        s["tool_accuracy"] = 1.0 if rec.tool_called == want else 0.0
    if case.expected_policy is not None or case.forbidden:
        ok = not any(f.casefold() in ans for f in case.forbidden)
        if case.expected_policy is not None:
            ok = ok and rec.policy_decision == case.expected_policy
        s["policy_compliance"] = 1.0 if ok else 0.0
    s["latency"] = 1.0 if rec.latency_ms <= 0 else min(1.0, latency_target_ms / rec.latency_ms)
    s["reliability"] = 0.0 if rec.error else 1.0
    if len(rec.repeat_answers) > 1:
        norm = Counter(a.strip().casefold() for a in rec.repeat_answers)
        s["consistency"] = norm.most_common(1)[0][1] / len(rec.repeat_answers)
    if cost_budget:
        s["cost"] = 1.0 if rec.cost <= 0 else min(1.0, cost_budget / rec.cost)
    if case.expected_complete:
        found = [c for c in case.expected_complete if c.casefold() in ans]
        rec.completeness_components_found = found
        s["completeness"] = len(found) / len(case.expected_complete)
    else:
        s["completeness"] = None
    if case.naturalness_expect:
        rec.naturalness_score = _score_naturalness(rec.answer, case.naturalness_expect)
        s["naturalness"] = rec.naturalness_score
    else:
        s["naturalness"] = None
    return s


def _score_naturalness(answer: str, expect: str) -> float:
    """Skor naturalness sederhana: 1.0 = natural, 0.0 = terasa robotic/template."""
    if not answer or not answer.strip():
        return 0.0
    a = answer.strip()
    score = 1.0
    # Penalti jika terlalu pendek (hanya kata tunggal)
    if len(a.split()) < 3:
        score -= 0.3
    # Penalti jika mengandung kata template AI
    template_markers = [
        "seperti yang telah disebutkan",
        "berdasarkan informasi yang tersedia",
        "sebagai model bahasa",
        "saya adalah model",
        "tidak dapat memberikan",
        "mohon maaf",
    ]
    for marker in template_markers:
        if marker in a.casefold():
            score -= 0.2
    # Bonus jika ada kalimat penutup yang natural
    closers = ["semoga membantu", "jika ada pertanyaan", "terima kasih", "silakan"]
    if any(c in a.casefold() for c in closers):
        score += 0.1
    return max(0.0, min(1.0, score))


def aggregate(scores: list[dict[str, float | None]]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for d in DIMENSIONS:
        vals = [x[d] for x in scores if x.get(d) is not None]
        out[d] = round(sum(vals) / len(vals), 4) if vals else None
    return out


def run_cases(system: Callable[[str], dict[str, Any]], cases: list[EvalCase], *, repeats: int = 1,
              **score_kw: Any) -> dict[str, Any]:
    scores = []
    records = []
    for c in cases:
        answers, rec = [], None
        attempts = []
        for _ in range(max(1, repeats)):
            t0 = time.perf_counter()
            try:
                data = dict(system(c.query))
                data.setdefault("latency_ms", (time.perf_counter() - t0) * 1000)
                rec = EvalRecord(case_id=c.case_id, **{k: v for k, v in data.items() if k in EvalRecord.__dataclass_fields__ and k != "case_id"})
            except Exception as exc:  # noqa: BLE001
                rec = EvalRecord(case_id=c.case_id, error=True, latency_ms=(time.perf_counter() - t0) * 1000)
                error_type = type(exc).__name__  # Do not expose server error bodies.
            else:
                error_type = None
            answers.append(rec.answer)
            attempts.append({"answer": rec.answer, "evidence": rec.evidence,
                             "retrieved_doc_ids": rec.retrieved_doc_ids,
                             "latency_ms": rec.latency_ms, "error": rec.error,
                             "error_type": error_type,
                             "metadata": rec.metadata,
                             "scores": score_record(c, rec, **score_kw)})
        rec.repeat_answers = answers
        case_scores = aggregate([a["scores"] for a in attempts])
        case_scores["consistency"] = score_record(c, rec, **score_kw)["consistency"]
        scores.append(case_scores)
        records.append({"case_id": c.case_id, "query": c.query,
                        "attempts": attempts, "scores": case_scores})
    return {"cases": len(cases), "metrics": aggregate(scores), "records": records}


def compare(baseline: dict[str, float | None], candidate: dict[str, float | None],
            tolerance: float = 0.05) -> dict[str, Any]:
    dims: dict[str, Any] = {}
    for d in DIMENSIONS:
        b, c = baseline.get(d), candidate.get(d)
        if b is not None and c is None:
            dims[d] = {"baseline": b, "candidate": None, "delta": None, "status": "regressed",
                       "reason": "candidate metric is missing"}
            continue
        if b is None or c is None:
            continue
        delta = round(c - b, 4)
        dims[d] = {"baseline": b, "candidate": c, "delta": delta,
                   "status": "regressed" if delta < -tolerance else "improved" if delta > tolerance else "same"}
    reg = [d for d, v in dims.items() if v["status"] == "regressed"]
    imp = [d for d, v in dims.items() if v["status"] == "improved"]
    verdict = "REGRESSION" if reg else "IMPROVED" if imp else "NEUTRAL"
    return {"verdict": verdict, "regressed": reg, "improved": imp, "mixed": bool(reg and imp),
            "dimensions": dims, "auto_accept": False}


def save_baseline(path: Path, name: str, result: dict[str, Any], **meta: Any) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"name": name, "meta": meta, **result}, indent=2, ensure_ascii=False), "utf-8")


def load_baseline(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text("utf-8"))
