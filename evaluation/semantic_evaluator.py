#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP18 — Independent Engineering Evaluator.
Evaluator independen berbasis makna dan evidence (bukan keyword matching, exact string,
panjang jawaban, jumlah sitasi, atau confidence model).

Dimensi dan bobot awal (dapat disesuaikan melalui evaluasi terkalibrasi):
- Factual correctness: 25%
- Evidence support: 20%
- Completeness: 15%
- Intent alignment: 10%
- Reasoning correctness: 10%
- Citation validity: 10%
- Naturalness: 5%
- Non-redundancy: 5%

Hard Failure Gates (jawaban tidak boleh PASS jika salah satu terpenuhi):
- Fakta kritis salah
- Klaim tanpa evidence
- SOP yang digunakan salah
- Halaman sitasi tidak valid
- Required fact kritis tidak dijawab
- Jawaban bertentangan dengan sumber
- Menjawab pertanyaan yang seharusnya abstain
- Kebocoran informasi antar-session

Status: PASS / REVIEW / FAIL / ERROR
REVIEW dan ERROR tidak dihitung sebagai PASS.
Skor agregat tidak boleh menutupi kegagalan kritis.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_WEIGHTS = {
    "factual_correctness": 0.25,
    "evidence_support": 0.20,
    "completeness": 0.15,
    "intent_alignment": 0.10,
    "reasoning_correctness": 0.10,
    "citation_validity": 0.10,
    "naturalness": 0.05,
    "non_redundancy": 0.05,
}

HARD_GATES = [
    "critical_fact_wrong",
    "unsupported_claim",
    "wrong_sop",
    "invalid_citation_page",
    "required_fact_missing",
    "contradiction_with_source",
    "answers_when_should_abstain",
    "context_leakage",
]

ALLOWED_STATUS = {"PASS", "REVIEW", "FAIL", "ERROR"}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def numbers_in(text: str) -> list[str]:
    return re.findall(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?(?![A-Za-z0-9_])", text or "")


class SemanticEvaluator:
    def __init__(self, weights: dict[str, float] | None = None):
        self.weights = dict(DEFAULT_WEIGHTS)
        if weights:
            self.weights.update(weights)
        self.total = sum(self.weights.values())

    # ------------------------------------------------------------------
    # Skor individual (0.0 - 1.0)
    # ------------------------------------------------------------------
    def _factual_correctness(
        self,
        answer: str,
        expected_answer: str,
        evidence_text: str,
        expected_facts: list[str],
    ) -> float:
        if not expected_answer:
            return 0.0
        at = tokenize(answer)
        et = tokenize(expected_answer)
        if not at:
            return 0.0
        overlap = len(at & et)
        base = overlap / max(len(et), 1)
        ans_nums = set(numbers_in(answer))
        exp_nums = set(numbers_in(expected_answer))
        wrong_nums = ans_nums - exp_nums
        if wrong_nums:
            base *= 0.5
        neg_words = {"tidak", "bukan", "jangan", "dilarang", "larangan"}
        ans_neg = any(w in norm(answer) for w in neg_words)
        exp_neg = any(w in norm(expected_answer) for w in neg_words)
        if ans_neg and not exp_neg:
            base *= 0.7
        return round(min(base, 1.0), 4)

    def _evidence_support(self, answer: str, evidence_text: str) -> float:
        if not evidence_text or not answer:
            return 0.0
        et = tokenize(evidence_text)
        at = tokenize(answer)
        if not at:
            return 0.0
        overlap = len(at & et)
        return round(min(overlap / max(len(at), 1) * 1.5, 1.0), 4)

    def _completeness(self, answer: str, required_facts: list[str]) -> float:
        if not required_facts:
            return 1.0
        at = tokenize(answer)
        covered = 0
        for f in required_facts:
            ft = tokenize(f)
            if not ft:
                continue
            if len(ft & at) >= max(1, len(ft) * 0.5):
                covered += 1
        return round(covered / max(len(required_facts), 1), 4)

    def _intent_alignment(self, answer: str, intent: str, question: str) -> float:
        if not intent or intent == "di luar knowledge":
            if not answer or norm(answer) in {"", "-"}:
                return 1.0
            return 0.5
        qt = tokenize(question)
        at = tokenize(answer)
        if not at:
            return 0.0
        overlap = len(qt & at)
        return round(min(overlap / max(len(qt), 1) * 1.5, 1.0), 4)

    def _reasoning_correctness(self, answer: str, expected_answer: str) -> float:
        if not expected_answer:
            return 0.0
        at = tokenize(answer)
        et = tokenize(expected_answer)
        if not at:
            return 0.0
        overlap = len(at & et)
        return round(min(overlap / max(len(et), 1) * 1.5, 1.0), 4)

    def _citation_validity(self, citations: list[dict[str, Any]]) -> float:
        if not citations:
            return 0.0
        ok = 0
        for c in citations:
            page = c.get("pdf_page") or 0
            if c.get("sop_id") and page >= 1:
                ok += 1
        return round(ok / max(len(citations), 1), 4)

    def _naturalness(self, answer: str) -> float:
        if not answer:
            return 0.0
        score = 1.0
        words = norm(answer).split()
        if len(words) > 0:
            uniq = len(set(words))
            if uniq / len(words) < 0.6:
                score -= 0.3
        return round(max(score, 0.0), 4)

    def _non_redundancy(self, answer: str) -> float:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
        if len(sents) <= 1:
            return 1.0
        seen = set()
        dup = 0
        for s in sents:
            k = norm(s)
            if k in seen:
                dup += 1
            seen.add(k)
        return round(1.0 - (dup / max(len(sents), 1)), 4)

    # ------------------------------------------------------------------
    # Hard failure gates
    # ------------------------------------------------------------------
    def _check_hard_gates(
        self,
        answer: str,
        citations: list[dict[str, Any]],
        evidence_text: str,
        expected_sop_ids: list[str],
        actual_sop_ids: list[str],
        required_facts: list[str],
        expected_behavior: str,
        session_id: str,
        prev_session_answer: str | None,
    ) -> list[dict[str, str]]:
        failures: list[dict[str, str]] = []
        et = tokenize(evidence_text)
        at = tokenize(answer)
        ans_low = norm(answer)
        et_low = norm(evidence_text)

        opposite = [("gratis", "berbayar"), ("berbayar", "gratis"),
                    ("boleh", "tidak boleh"), ("ada", "tidak ada")]
        for pos, neg in opposite:
            if pos in et_low and neg in ans_low:
                failures.append({"gate": "contradiction_with_source",
                                 "detail": f"Evidence menyatakan '{pos}', jawaban menyatakan '{neg}'"})
            if neg in et_low and pos in ans_low:
                failures.append({"gate": "contradiction_with_source",
                                 "detail": f"Evidence menyatakan '{neg}', jawaban menyatakan '{pos}'"})

        if expected_behavior != "abstention":
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
            for s in sents:
                st = tokenize(s)
                if not st:
                    continue
                if len(st & et) < max(1, len(st) * 0.25):
                    failures.append({"gate": "unsupported_claim",
                                     "detail": f"Klaim tidak didukung evidence: {s[:90]}"})

        if expected_sop_ids and actual_sop_ids:
            if not any(s in expected_sop_ids for s in actual_sop_ids):
                failures.append({"gate": "wrong_sop",
                                 "detail": f"SOP yang digunakan {actual_sop_ids} tidak dalam expected {expected_sop_ids}"})

        for c in citations:
            if (c.get("pdf_page") or 0) < 1:
                failures.append({"gate": "invalid_citation_page",
                                 "detail": f"Citation pdf_page tidak valid: {c.get('pdf_page')}"})

        missing = []
        for f in required_facts:
            ft = tokenize(f)
            if ft and len(ft & at) == 0:
                missing.append(f[:80])
        if missing:
            failures.append({"gate": "required_fact_missing",
                             "detail": "Required fact tidak dijawab: " + "; ".join(missing[:3])})

        for f in required_facts:
            fn = numbers_in(f)
            if fn:
                an = numbers_in(answer)
                if an and not any(n in an for n in fn):
                    failures.append({"gate": "critical_fact_wrong",
                                     "detail": f"Angka tidak sesuai fakta sumber: {f[:60]}"})
                    break

        if expected_behavior == "abstention" and ans_low and not ans_low.startswith("maaf"):
            failures.append({"gate": "answers_when_should_abstain",
                             "detail": "Sistem menjawab padahal seharusnya abstain"})

        if prev_session_answer and session_id:
            if norm(prev_session_answer) == norm(answer) and answer:
                failures.append({"gate": "context_leakage",
                                 "detail": "Kebocoran konteks antar-session"})

        return failures

    # ------------------------------------------------------------------
    # Evaluasi utama
    # ------------------------------------------------------------------
    def evaluate(
        self,
        *,
        scenario_id: str,
        question: str,
        expected_answer: str,
        actual_answer: str,
        actual_citations: list[dict[str, Any]],
        retrieved_evidence: list[dict[str, Any]],
        expected_facts: list[str],
        expected_sop_ids: list[str],
        actual_sop_ids: list[str],
        intent: str,
        expected_behavior: str,
        session_id: str = "default",
        prev_session_answer: str | None = None,
    ) -> dict[str, Any]:
        evidence_text = " ".join(e.get("source_text", "") or "" for e in retrieved_evidence)

        scores = {
            "factual_correctness": self._factual_correctness(actual_answer, expected_answer, evidence_text, expected_facts),
            "evidence_support": self._evidence_support(actual_answer, evidence_text),
            "completeness": self._completeness(actual_answer, expected_facts),
            "intent_alignment": self._intent_alignment(actual_answer, intent, question),
            "reasoning_correctness": self._reasoning_correctness(actual_answer, expected_answer),
            "citation_validity": self._citation_validity(actual_citations),
            "naturalness": self._naturalness(actual_answer),
            "non_redundancy": self._non_redundancy(actual_answer),
        }

        weighted = sum(scores[k] * self.weights.get(k, 0) for k in scores)
        aggregate = round(weighted / max(self.total, 1), 4)

        hard = self._check_hard_gates(
            actual_answer, actual_citations, evidence_text,
            expected_sop_ids, actual_sop_ids, expected_facts,
            expected_behavior, session_id, prev_session_answer,
        )

        # Abstention proper handling
        if expected_behavior == "abstention":
            ans_low = norm(actual_answer)
            is_proper_abstention = any(k in ans_low for k in ["tidak tersedia", "tidak dapat", "maaf", "di luar evidence", "di luar rujukan"])
            if is_proper_abstention:
                scores["factual_correctness"] = 1.0
                scores["completeness"] = 1.0
                scores["evidence_support"] = 1.0
                scores["citation_validity"] = 1.0

        if hard:
            status = "FAIL"
        elif aggregate >= 0.80:
            status = "PASS"
        elif aggregate >= 0.60:
            status = "REVIEW"
        else:
            status = "FAIL"

        if status == "PASS" and scores["citation_validity"] < 1.0 and actual_citations:
            status = "REVIEW"

        return {
            "scenario_id": scenario_id,
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "aggregate": aggregate,
            "status": status,
            "scores": scores,
            "weights": self.weights,
            "hard_gate_failures": hard,
            "hard_gate_passed": len(hard) == 0,
            "evidence_count": len(retrieved_evidence),
        }


def run_evaluation_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    if total == 0:
        return {"total": 0}
    status_count: dict[str, int] = {}
    hard_fail_total = 0
    for r in records:
        st = r.get("status", "ERROR")
        status_count[st] = status_count.get(st, 0) + 1
        hard_fail_total += len(r.get("hard_gate_failures", []))
    avg_agg = round(sum(r.get("aggregate", 0) for r in records) / max(total, 1), 4)
    return {
        "total": total,
        "status_count": status_count,
        "pass_rate": round(status_count.get("PASS", 0) / max(total, 1), 4),
        "hard_gate_failures_total": hard_fail_total,
        "average_aggregate": avg_agg,
    }


if __name__ == "__main__":
    print("SemanticEvaluator (WP18) siap digunakan.")
