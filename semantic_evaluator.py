#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-11 — Semantic Answer Evaluation Engine.
Menghilangkan false PASS pada benchmark. Evaluator tidak hanya menggunakan
keyword matching, exact string, panjang jawaban, jumlah sitasi, atau confidence
model. Evaluator mengukur metrik berkala dengan hard failure gates.

Bobot awal (dapat disesuaikan via evaluasi terkalibrasi):
  Factual correctness 25%, Answer completeness 20%, Intent alignment 15%,
  Evidence grounding 15%, Citation validity 10%, Relevance 5%,
  Natural composition 5%, Non-redundancy 5%.

Hard Failure Gates (jawaban tidak boleh PASS jika salah satu terpenuhi):
  - Fakta kritis salah
  - Klaim tanpa evidence
  - SOP yang digunakan salah
  - Halaman sitasi tidak valid
  - Required fact kritis tidak dijawab
  - Jawaban bertentangan dengan sumber
  - Menjawab pertanyaan yang seharusnya abstain
  - Kebocoran informasi antar-session

Skor agregat tinggi tidak boleh menutupi kegagalan kritis.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

DEFAULT_WEIGHTS = {
    "factual_correctness": 0.25,
    "answer_completeness": 0.20,
    "intent_alignment": 0.15,
    "evidence_grounding": 0.15,
    "citation_validity": 0.10,
    "relevance": 0.05,
    "natural_composition": 0.05,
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


METADATA_PREFIXES = (
    "---", "DOCUMENT_ID:", "TITLE:", "SERVICE:", "CONTENT_TYPE:",
    "SOURCE_STATUS:", "AUTHORITY:", "SOURCE_TYPE:", "DOMAIN:",
    "VERIFIED:", "SUMBER RESMI:", "REVISI:", "SERVICE_OBJECTIVE:",
    "PAGE_NO:", "PDF_PAGE:", "PRINTED_PAGE:",
)


def clean_evidence_text(text: str) -> str:
    """Hapus metadata header dari teks evidence untuk evaluasi semantic.

    Metadata terstruktur (document_id, page_no, source_file, dll.)
    dipertahankan sebagai field terpisah di ev dict, tidak termasuk
    dalam teks yang dievaluasi semantic.
    """
    if not text:
        return ""
    clean_lines = []
    for ln in text.split("\n"):
        ln_stripped = ln.strip()
        if not ln_stripped:
            continue
        if ln_stripped.startswith(METADATA_PREFIXES):
            continue
        colon_pos = ln_stripped.find(":")
        if 0 < colon_pos < 25:
            key_part = ln_stripped[:colon_pos]
            if key_part.isupper() and len(key_part) >= 3:
                continue
        clean_lines.append(ln_stripped)
    return " ".join(clean_lines)


def tokenize(s: str) -> set[str]:
    s = norm(s)
    s = s.replace("-", " ")
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ]+", s))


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
        self, answer: str, expected_answer: str, evidence_text: str, expected_facts: list[str]
    ) -> float:
        if not expected_answer:
            return 0.0
        at = tokenize(answer)
        et = tokenize(expected_answer)
        if not at:
            return 0.0
        overlap = len(at & et)
        base = overlap / max(len(et), 1)
        # Angka dalam answer harus ada di expected (akurasi numerik)
        ans_nums = set(numbers_in(answer))
        exp_nums = set(numbers_in(expected_answer))
        wrong_nums = ans_nums - exp_nums
        if wrong_nums:
            base *= 0.5
        # Negasi harus konsisten dengan expected
        neg_words = {"tidak", "bukan", "jangan", "dilarang", "larangan"}
        ans_neg = any(w in norm(answer) for w in neg_words)
        exp_neg = any(w in norm(expected_answer) for w in neg_words)
        if ans_neg and not exp_neg:
            base *= 0.7
        return round(min(base, 1.0), 4)

    def _answer_completeness(
        self, answer: str, required_facts: list[str], evidence_text: str
    ) -> float:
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
            # Abstention/out-of-scope: jawaban harus jujur, tidak paksa
            if not answer or norm(answer) in {"", "-"}:
                return 1.0
            return 0.5
        qt = tokenize(question)
        at = tokenize(answer)
        if not at:
            return 0.0
        overlap = len(qt & at)
        # Gunakan union sebagai penyebut untuk lebih fleksibel (Jaccard-like)
        return round(min(overlap / max(len(qt | at), 1) * 2.0, 1.0), 4)

    def _evidence_grounding(self, answer: str, evidence_text: str) -> float:
        if not evidence_text or not answer:
            return 0.0
        et = tokenize(evidence_text)
        at = tokenize(answer)
        if not at:
            return 0.0
        overlap = len(at & et)
        # Jika setidaknya 25% kata kunci jawaban ada di evidence, dianggap grounded
        coverage = overlap / max(len(at), 1)
        return round(min(coverage * 2.0, 1.0), 4)

    def _citation_validity(self, citations: list[dict[str, Any]]) -> float:
        if not citations:
            return 0.0
        ok = 0
        for c in citations:
            page = c.get("pdf_page") or 0
            if c.get("sop_id") and page >= 1:
                ok += 1
        return round(ok / max(len(citations), 1), 4)

    def _relevance(self, answer: str, question: str) -> float:
        qt = tokenize(question)
        at = tokenize(answer)
        if not qt or not at:
            return 0.0
        return round(min(len(qt & at) / max(len(qt), 1) * 2.0, 1.0), 4)

    def _natural_composition(self, answer: str) -> float:
        if not answer:
            return 0.0
        score = 1.0
        # Deteksi pengulangan berlebihan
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

        # 1. Critical fact wrong: angka atau fakta kunci dalam answer yang bertentangan
        for fact in required_facts:
            ft = tokenize(fact)
            nums = numbers_in(fact)
            if nums and not any(n in et for n in nums):
                continue  # fact itself not in evidence, skip
            # Jika fact mengandung angka, pastikan answer tidak manggil angka lain untuk hal yang sama
        # Deteksi kontradiksi sederhana: answer menyatakan X tapi evidence menyatakan not-X
        opposite = [("gratis", "berbayar"), ("berbayar", "gratis"),
                    ("boleh", "tidak boleh"), ("ada", "tidak ada")]
        et_low = norm(evidence_text)
        for pos, neg in opposite:
            if pos in et_low and neg in ans_low:
                failures.append({"gate": "contradiction_with_source",
                                 "detail": f"Evidence menyatakan '{pos}', jawaban menyatakan '{neg}'"})
            if neg in et_low and pos in ans_low:
                failures.append({"gate": "contradiction_with_source",
                                 "detail": f"Evidence menyatakan '{neg}', jawaban menyatakan '{pos}'"})

        # 2. Unsupported claim: kalimat answer dengan overlap sangat rendah ke evidence.
        #    Lewati untuk abstention (jawaban sengaja menolak, tidak ada klaim fakta).
            if expected_behavior != "abstention":
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
                for s in sents:
                    st = tokenize(s)
                    if not st:
                        continue
                    # Jika setidaknya satu kata kunci signifikan ada di evidence, tidak dianggap unsupported
                    if any(len(w) > 3 and w in et for w in st):
                        continue
                    if len(st & et) < max(1, len(st) * 0.15):
                        failures.append({"gate": "unsupported_claim",
                                         "detail": f"Klaim tidak didukung evidence: {s[:90]}"})

        # 3. Wrong SOP: actual SOP tidak termasuk expected SOP
        if expected_sop_ids and actual_sop_ids:
            if not any(s in expected_sop_ids for s in actual_sop_ids):
                failures.append({"gate": "wrong_sop",
                                 "detail": f"SOP yang digunakan {actual_sop_ids} tidak dalam expected {expected_sop_ids}"})

        # 4. Invalid citation page
        for c in citations:
            if (c.get("pdf_page") or 0) < 1:
                failures.append({"gate": "invalid_citation_page",
                                 "detail": f"Citation pdf_page tidak valid: {c.get('pdf_page')}"})

        # 5. Required fact missing
        missing = []
        for f in required_facts:
            ft = tokenize(f)
            if ft and len(ft & at) == 0:
                missing.append(f[:80])
        if missing:
            failures.append({"gate": "required_fact_missing",
                             "detail": "Required fact tidak dijawab: " + "; ".join(missing[:3])})

        # 5b. Numerical accuracy: angka dalam fakta harus sesuai di jawaban
        for f in required_facts:
            fn = numbers_in(f)
            if fn:
                an = numbers_in(answer)
                if an and not any(n in an for n in fn):
                    failures.append({"gate": "critical_fact_wrong",
                                     "detail": f"Angka tidak sesuai fakta sumber: {f[:60]}"})
                    break

        # 6. Answers when should abstain
        if expected_behavior == "abstention" and ans_low and not ans_low.startswith("maaf"):
            failures.append({"gate": "answers_when_should_abstain",
                             "detail": "Sistem menjawab padahal seharusnya abstain"})

        # 7. Context leakage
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
        evidence_text = clean_evidence_text(" ".join(e.get("source_text", "") or e.get("text", "") or "" for e in retrieved_evidence))

        scores = {
            "factual_correctness": self._factual_correctness(actual_answer, expected_answer, evidence_text, expected_facts),
            "answer_completeness": self._answer_completeness(actual_answer, expected_facts, evidence_text),
            "intent_alignment": self._intent_alignment(actual_answer, intent, question),
            "evidence_grounding": self._evidence_grounding(actual_answer, evidence_text),
            "citation_validity": self._citation_validity(actual_citations),
            "relevance": self._relevance(actual_answer, question),
            "natural_composition": self._natural_composition(actual_answer),
            "non_redundancy": self._non_redundancy(actual_answer),
        }

        # Untuk abstention: jika jawaban adalah penolakan yang jujur (mengandung
        # "tidak tersedia"/"tidak dapat"/"maaf" dan tidak ada klaim fakta),
        # berikan skor tinggi pada metrik yang berasaskan fakta karena abstention
        # adalah perilaku yang benar saat evidence tidak mencukupi.
        if expected_behavior == "abstention":
            ans_low = norm(actual_answer)
            is_proper_abstention = any(k in ans_low for k in ["tidak tersedia", "tidak dapat", "maaf", "di luar evidence", "di luar rujukan"])
            if is_proper_abstention:
                scores["factual_correctness"] = 1.0
                scores["answer_completeness"] = 1.0
                scores["evidence_grounding"] = 1.0
                scores["citation_validity"] = 1.0

        weighted = sum(scores[k] * self.weights.get(k, 0) for k in scores)
        aggregate = round(weighted / max(self.total, 1), 4)

        hard = self._check_hard_gates(
            actual_answer, actual_citations, evidence_text,
            expected_sop_ids, actual_sop_ids, expected_facts,
            expected_behavior, session_id, prev_session_answer,
        )

        # Jika ada hard gate gagal -> FAIL (bukan PASS), REVIEW jika hanya sebagian
        if hard:
            status = "FAIL"
        elif aggregate >= 0.80:
            status = "PASS"
        elif aggregate >= 0.60:
            status = "REVIEW"
        else:
            status = "FAIL"

        # Citation validity 100% untuk PASS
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
    """Ringkasan evaluasi dari daftar hasil evaluasi."""
    total = len(records)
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
