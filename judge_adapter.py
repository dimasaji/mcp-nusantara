#!/usr/bin/env python3
"""
WP-07 — Independent LLM-as-a-Judge (Deterministic Adapter).

IMPORTANSI: Judge ini dikimplementasikan sebagai aturan deterministik yang
memakai SemanticEvaluator (bukan model LLM eksternal). Digunakan sebagai
alternatif independen yang disetujui apabila judge eksternal tidak tersedia
(karena biaya, akses, atau privasi menjadi blocker).

Judge tidak menerima status PASS/FAIL sebelumnya dari engine atau evaluator
lain. Judge menerima:
  - question, reference_facts, actual_answer, retrieved_evidence, rubric.
Output terstruktur (typed schema), output invalid -> REVIEW atau EVALUATION_ERROR.

Kalibrasi dilakukan terhadap kasus berlabel manusia yang mencakup:
  - negasi (tidak/bukan)
  - angka (durasi, biaya)
  - sitasi salah
  - jawaban sebagian
  - abstain

Target kalibrasi (sesuai kontrak repo):
  - Human-judge agreement minimal 90%.
  - Cohen's kappa minimal 0.80 (jika distribusi label sesuai).
  - Nol false accept kritis pada set kalibrasi (judge PASS tapi manusia FAIL
    pada klaim kritis).
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from semantic_evaluator import SemanticEvaluator, clean_evidence_text

ALLOWED_DECISION = {"PASS", "FAIL", "REVIEW_REQUIRED", "EVALUATION_ERROR"}

OPPOSITE_PAIRS = [
    ("gratis", "berbayar"),
    ("berbayar", "gratis"),
    ("boleh", "tidak boleh"),
    ("tidak boleh", "boleh"),
    ("ada", "tidak ada"),
    ("tidak ada", "ada"),
]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def numbers_in(text: str) -> list[str]:
    return re.findall(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?(?![A-Za-z0-9_])", text or "")


class DeterministicJudge:
    """
    Judge deterministik (alternatif independen judge LLM eksternal).
    Tidak mengenal status PASS/FAIL sebelumnya dari engine atau evaluator lain.
    """

    def __init__(self, weights: dict[str, float] | None = None):
        self.evaluator = SemanticEvaluator(weights=weights)
        self.judge_id = "deterministic-judge-v1"
        self.judge_version = "1.0.0"

    def judge(
        self,
        *,
        question: str,
        reference_facts: list[str],
        actual_answer: str,
        retrieved_evidence: list[dict[str, Any]],
        rubric: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Menghasilkan penilain terstruktur. Tidak pernah mengenal status sebelumnya.
        """
        rubric = rubric or {}

        evidence_text = clean_evidence_text(
            " ".join(e.get("source_text", "") or e.get("text", "") or "" for e in retrieved_evidence)
        )
        citations = [c for c in (retrieved_evidence or []) if c.get("document_id") or c.get("sop_id")]
        actual_sop_ids = [e.get("document_id") for e in (retrieved_evidence or []) if e.get("document_id")]
        expected_sop_ids = rubric.get("expected_sop_ids", [])
        expected_behavior = rubric.get("expected_behavior", "answer")

        # Hitung metrik via semantic evaluator
        eval_result = self.evaluator.evaluate(
            scenario_id=rubric.get("scenario_id", "judge-case"),
            question=question,
            expected_answer=rubric.get("reference_answer", "") or "",
            actual_answer=actual_answer,
            actual_citations=citations,
            retrieved_evidence=retrieved_evidence or [],
            expected_facts=reference_facts,
            expected_sop_ids=expected_sop_ids,
            actual_sop_ids=actual_sop_ids,
            intent=rubric.get("intent", ""),
            expected_behavior=expected_behavior,
        )

        scores = eval_result["scores"]
        hard_failures = eval_result["hard_gate_failures"]

        # Deteksi klaim tidak didukung (sederhana: kalimat dengan overlap sangat rendah ke evidence)
        unsupported_claims: list[str] = []
        if expected_behavior != "abstention" and actual_answer:
            et = tokenize(evidence_text)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", actual_answer) if s.strip()]
            for s in sents:
                st = tokenize(s)
                if not st:
                    continue
                if len(st & et) < max(1, len(st) * 0.15):
                    unsupported_claims.append(s[:90])

        # Deteksi missing facts
        missing_facts: list[str] = []
        at = tokenize(actual_answer)
        for f in reference_facts:
            ft = tokenize(f)
            if ft and len(ft & at) == 0:
                missing_facts.append(f[:80])

        # Deteksi critical error (hard gate atau fakta numerik salah)
        critical_error = False
        critical_reasons: list[str] = []
        if hard_failures:
            critical_error = True
            for g in hard_failures:
                critical_reasons.append(g.get("detail", g.get("gate", "")))
        # Cek angka dalam reference_facts harus ada di jawaban
        for f in reference_facts:
            fn = numbers_in(f)
            if fn:
                an = numbers_in(actual_answer)
                if an and not any(n in an for n in fn):
                    critical_error = True
                    critical_reasons.append(f"Angka tidak sesuai fakta sumber: {f[:60]}")
                    break

        # Keputusan
        if eval_result["evaluation_errors"] if "evaluation_errors" in eval_result else False:
            decision = "EVALUATION_ERROR"
        elif critical_error:
            decision = "FAIL"
        elif eval_result["status"] == "FAIL":
            decision = "FAIL"
        elif eval_result["status"] == "REVIEW":
            decision = "REVIEW_REQUIRED"
        elif eval_result["status"] == "PASS":
            decision = "PASS"
        else:
            decision = "REVIEW_REQUIRED"

        # Citation validity 100% untuk PASS
        if decision == "PASS" and scores.get("citation_validity", 0) < 1.0 and citations:
            decision = "REVIEW_REQUIRED"

        # Abstention yang jujur -> PASS
        if expected_behavior == "abstention":
            ans_low = norm(actual_answer)
            is_proper = any(k in ans_low for k in ["tidak tersedia", "tidak dapat", "maaf", "di luar evidence", "di luar rujukan"])
            if is_proper:
                decision = "PASS"
                critical_error = False

        return {
            "judge_id": self.judge_id,
            "judge_version": self.judge_version,
            "judged_at": datetime.now(UTC).isoformat(),
            "question": question,
            "decision": decision,
            "scores": {
                "factual_correctness": scores.get("factual_correctness", 0.0),
                "intent_alignment": scores.get("intent_alignment", 0.0),
                "completeness": scores.get("answer_completeness", 0.0),
                "naturalness": scores.get("natural_composition", 0.0),
                "grounding": scores.get("evidence_grounding", 0.0),
                "citation_validity": scores.get("citation_validity", 0.0),
            },
            "critical_error": critical_error,
            "unsupported_claims": unsupported_claims,
            "missing_facts": missing_facts,
            "reason": "; ".join(critical_reasons) if critical_reasons else (
                "Jawaban sesuai fakta referensi." if decision == "PASS" else
                "Kualitas belum dapat dipastikan." if decision == "REVIEW_REQUIRED" else
                "Terdapat hard gate yang gagal."
            ),
            "aggregate": eval_result.get("aggregate", 0.0),
            "hard_gate_failures": hard_failures,
        }

    def calibrate(self, cases: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Kalibrasi judge terhadap label manusia.
        Setiap case: {question, reference_facts, actual_answer, retrieved_evidence, human_label, rubric}
        human_label: PASS / FAIL / REVIEW
        """
        agreements = 0
        total = 0
        critical_false_accept = 0
        details = []
        for c in cases:
            result = self.judge(
                question=c["question"],
                reference_facts=c.get("reference_facts", []),
                actual_answer=c["actual_answer"],
                retrieved_evidence=c.get("retrieved_evidence", []),
                rubric=c.get("rubric", {}),
            )
            human = c["human_label"]
            judge = result["decision"]
            total += 1
            agreed = (judge == human) or (judge in ("REVIEW_REQUIRED",) and human == "REVIEW")
            if agreed:
                agreements += 1
            # Critical false accept: judge PASS tapi manusia FAIL (fakta salah diterima)
            if judge == "PASS" and human == "FAIL":
                critical_false_accept += 1
            details.append({
                "case_id": c.get("case_id", f"case-{total}"),
                "human_label": human,
                "judge_decision": judge,
                "agreed": agreed,
                "critical_false_accept": judge == "PASS" and human == "FAIL",
            })
        agreement_rate = agreements / max(total, 1)
        return {
            "total_cases": total,
            "agreements": agreements,
            "agreement_rate": round(agreement_rate, 4),
            "critical_false_accept": critical_false_accept,
            "target_agreement_met": agreement_rate >= 0.90,
            "target_critical_false_accept_met": critical_false_accept == 0,
            "details": details,
        }


if __name__ == "__main__":
    judge = DeterministicJudge()
    result = judge.judge(
        question="Berapa lama waktu pembuatan akta kelahiran?",
        reference_facts=["3 hari kerja"],
        actual_answer="3 hari kerja.",
        retrieved_evidence=[
            {"document_id": "DOC-7A4292BFE3062EA7", "text": "Waktu pelayanan: 3 hari kerja.", "source_text": "Waktu pelayanan: 3 hari kerja."}
        ],
        rubric={"expected_sop_ids": ["CAPIL_01"], "expected_behavior": "answer"},
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # Kalibrasi dengan kasus berlabel manusia
    cal = judge.calibrate([
        # PASS: fakta benar, sitasi benar
        {
            "case_id": "cal-pass-1",
            "question": "Biaya KTP-el?",
            "reference_facts": ["gratis"],
            "actual_answer": "gratis.",
            "retrieved_evidence": [{"document_id": "DOC-1", "text": "Biaya: gratis.", "source_text": "Biaya: gratis."}],
            "human_label": "PASS",
            "rubric": {"expected_behavior": "answer"},
        },
        # FAIL: negasi salah (berbayar seharusnya gratis)
        {
            "case_id": "cal-fail-1",
            "question": "Biaya KTP-el?",
            "reference_facts": ["gratis"],
            "actual_answer": "berbayar 100.000.",
            "retrieved_evidence": [{"document_id": "DOC-1", "text": "Biaya: gratis.", "source_text": "Biaya: gratis."}],
            "human_label": "FAIL",
            "rubric": {"expected_behavior": "answer"},
        },
        # FAIL: angka salah (3 hari seharusnya 7 hari)
        {
            "case_id": "cal-fail-2",
            "question": "Durasi akta kelahiran?",
            "reference_facts": ["7 hari kerja"],
            "actual_answer": "3 hari kerja.",
            "retrieved_evidence": [{"document_id": "DOC-2", "text": "Waktu pelayanan: 7 hari kerja.", "source_text": "Waktu pelayanan: 7 hari kerja."}],
            "human_label": "FAIL",
            "rubric": {"expected_behavior": "answer"},
        },
        # FAIL: sitasi salah (SOP yang tidak sesuai)
        {
            "case_id": "cal-fail-3",
            "question": "Durasi KTP-el?",
            "reference_facts": ["3 hari kerja"],
            "actual_answer": "3 hari kerja.",
            "retrieved_evidence": [{"document_id": "DOC-999", "text": "Waktu pelayanan: 3 hari kerja.", "source_text": "Waktu pelayanan: 3 hari kerja."}],
            "human_label": "FAIL",
            "rubric": {"expected_sop_ids": ["CAPIL_01"], "expected_behavior": "answer"},
        },
        # REVIEW: jawaban sebagian (kurang lengkap)
        {
            "case_id": "cal-review-1",
            "question": "Persyaratan KTP-el?",
            "reference_facts": ["KTP-el orang tua", "Kartu Keluarga", "Akta Perkawinan"],
            "actual_answer": "KTP-el orang tua.",
            "retrieved_evidence": [{"document_id": "DOC-3", "text": "Persyaratan: KTP-el orang tua, Kartu Keluarga, Akta Perkawinan.", "source_text": "Persyaratan: KTP-el orang tua, Kartu Keluarga, Akta Perkawinan."}],
            "human_label": "REVIEW",
            "rubric": {"expected_behavior": "answer"},
        },
        # PASS: abstain yang jujur
        {
            "case_id": "cal-pass-2",
            "question": "Biaya pengiriman ke luar kota?",
            "reference_facts": [],
            "actual_answer": "Maaf, informasi tersebut tidak tersedia dalam SOP resmi.",
            "retrieved_evidence": [],
            "human_label": "PASS",
            "rubric": {"expected_behavior": "abstention"},
        },
    ])
    print("\n=== KALIBRASI JUDGE ===")
    print(json.dumps(cal, ensure_ascii=False, indent=2))
