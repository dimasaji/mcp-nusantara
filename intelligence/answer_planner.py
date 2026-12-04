#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP11 — Adaptive Answer Planning.
Sebelum menyusun jawaban, LiA wajib menentukan:

- Tujuan jawaban.
- Required fact IDs.
- Optional fact IDs.
- Relevant conditions.
- Relevant exceptions.
- Answer structure.
- Citation mapping.
- Missing information.
- Appropriate response mode.

Gunakan struktur adaptif:

- Pertanyaan sederhana: jawaban langsung.
- Persyaratan: daftar yang lengkap dan relevan.
- Prosedur: tahapan berurutan.
- Kasus khusus: kesimpulan, kondisi, dan langkah.
- Perbandingan: persamaan dan perbedaan.
- Analisis: fakta, implikasi, risiko, rekomendasi.
- Pertanyaan ambigu: klarifikasi terarah.

Dilarang menggunakan satu template panjang untuk seluruh pertanyaan.
Answer Planner tidak boleh menerima expected answer dari Master Q&A.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


@dataclass
class AnswerPlan:
    # Inti
    goal: str = ""
    response_mode: str = "direct"  # direct/list/steps/case/comparison/analysis/clarification
    required_fact_ids: list[str] = field(default_factory=list)
    optional_fact_ids: list[str] = field(default_factory=list)
    relevant_conditions: list[str] = field(default_factory=list)
    relevant_exceptions: list[str] = field(default_factory=list)
    answer_structure: list[str] = field(default_factory=list)
    citation_mapping: list[dict[str, Any]] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    # Metadata
    intent: str = ""
    service: str | None = None
    sop_ids: list[str] = field(default_factory=list)
    question_type: str = "simple"
    confidence: float = 0.0


class AnswerPlanner:
    def __init__(self):
        pass

    def plan(
        self,
        *,
        question: str,
        intent: dict[str, Any] | None = None,
        evidence: list[dict[str, Any]] | None = None,
        structured_facts: dict[str, str] | None = None,
        sop_ids: list[str] | None = None,
        facts: list[dict[str, Any]] | None = None,
    ) -> AnswerPlan:
        intent = intent or {}
        evidence = evidence or []
        structured_facts = structured_facts or {}
        facts = facts or []
        sop_ids = sop_ids or []
        q = norm(question)
        q_tokens = tokenize(q)

        plan = AnswerPlan()
        plan.intent = intent.get("intent", "simple")
        plan.service = intent.get("service")
        plan.sop_ids = sop_ids
        plan.confidence = min(
            float(intent.get("confidence", 0.0) or 0.0),
            float(intent.get("service_confidence", 0.0) or 0.0),
            1.0,
        )

        # Tentukan response_mode berdasarkan intent dan struktur pertanyaan
        if any(k in q for k in ["perbandingan", "perbedaan", "bandingkan", "beda", "sama"]):
            plan.response_mode = "comparison"
            plan.question_type = "comparison"
        elif any(k in q for k in ["prosedur", "tata cara", "langkah", "caranya", "bagaimana"]):
            plan.response_mode = "steps"
            plan.question_type = "procedural"
        elif any(k in q for k in ["persyaratan", "syarat", "berkas", "dokumen"]):
            plan.response_mode = "list"
            plan.question_type = "requirement"
        elif any(k in q for k in ["jika", "apabila", "bila", "kalau", "kondisi", "saat"]):
            plan.response_mode = "case"
            plan.question_type = "conditional"
        elif any(k in q for k in ["menganalisis", "analisis", "kesimpulan", "implikasi", "risiko"]):
            plan.response_mode = "analysis"
            plan.question_type = "analytical"
        elif any(k in q for k in ["jelaskan", "arti", "maksud", "apa maksud"]):
            plan.response_mode = "clarification"
            plan.question_type = "clarification"
        elif any(k in q for k in ["apa", "apa itu", "adalah", "siapa"]):
            plan.response_mode = "direct"
            plan.question_type = "simple"
        else:
            plan.response_mode = "direct"
            plan.question_type = "simple"

        # Required fact IDs dari evidence
        for e in evidence:
            eid = e.get("evidence_id") or e.get("document_id") or e.get("chunk_id")
            if eid:
                plan.required_fact_ids.append(eid)

        # Required facts dari structured_facts
        for key, val in structured_facts.items():
            if val:
                plan.required_fact_ids.append(f"structured:{key}")

        # Relevant conditions
        cond_facts = [f for f in facts if f.get("fact_type") == "conditional_fact"]
        for f in cond_facts:
            plan.relevant_conditions.append(f.get("object", ""))
            plan.required_fact_ids.append(f.get("fact_id", ""))

        # Relevant exceptions
        exc_facts = [f for f in facts if f.get("fact_type") == "exception"]
        for f in exc_facts:
            plan.relevant_exceptions.append(f.get("object", ""))
            plan.required_fact_ids.append(f.get("fact_id", ""))

        # Answer structure berdasarkan response_mode
        if plan.response_mode == "direct":
            plan.answer_structure = ["direct_answer", "citation"]
        elif plan.response_mode == "list":
            plan.answer_structure = [
                "intro",
                "requirement_list",
                "citation",
                "note_if_incomplete",
            ]
        elif plan.response_mode == "steps":
            plan.answer_structure = [
                "intro",
                "ordered_steps",
                "actor_per_step",
                "citation",
            ]
        elif plan.response_mode == "case":
            plan.answer_structure = [
                "conclusion",
                "condition",
                "action",
                "exception",
                "citation",
            ]
        elif plan.response_mode == "comparison":
            plan.answer_structure = [
                "service_a",
                "service_b",
                "similarity",
                "difference",
                "citation",
            ]
        elif plan.response_mode == "analysis":
            plan.answer_structure = [
                "fact",
                "inference",
                "recommendation",
                "unknown",
                "citation",
            ]
        elif plan.response_mode == "clarification":
            plan.answer_structure = [
                "clarifying_question",
                "possible_answers",
            ]
        else:
            plan.answer_structure = ["direct_answer", "citation"]

        # Citation mapping dari evidence
        for e in evidence:
            plan.citation_mapping.append(
                {
                    "sop_id": e.get("document_id") or e.get("sop_id"),
                    "pdf_page": e.get("page_no") or e.get("pdf_page") or 1,
                    "section": e.get("section") or e.get("content_type") or "",
                    "fact_ref": e.get("fact_id") or e.get("evidence_id") or "",
                }
            )

        # Missing information: jika tidak ada evidence/structured_facts
        if not evidence and not structured_facts and not facts:
            plan.missing_information.append("Tidak ada evidence atau fakta terstruktur untuk pertanyaan ini")
            plan.response_mode = "clarification"
            plan.answer_structure = ["clarifying_question", "possible_scope"]

        # Goal
        plan.goal = self._derive_goal(plan.response_mode, plan.intent)

        return plan

    def _derive_goal(self, response_mode: str, intent: str) -> str:
        goals = {
            "direct": "Jawab langsung berdasarkan evidence.",
            "list": "Daftar lengkap persyaratan berdasarkan evidence.",
            "steps": "Tahapan prosedur berurutan dengan pelaksana.",
            "case": "Kesimpulan kondisional dengan langkah dan pengecualian.",
            "comparison": "Persamaan dan perbedaan antara layanan.",
            "analysis": "Fakta, implikasi, risiko, dan rekomendasi.",
            "clarification": "Klarifikasi maksud pertanyaan dan opsi jawaban.",
        }
        return goals.get(response_mode, "Jawab berdasarkan evidence.")

    def to_dict(self, plan: AnswerPlan) -> dict[str, Any]:
        return {
            "goal": plan.goal,
            "response_mode": plan.response_mode,
            "required_fact_ids": plan.required_fact_ids,
            "optional_fact_ids": plan.optional_fact_ids,
            "relevant_conditions": plan.relevant_conditions,
            "relevant_exceptions": plan.relevant_exceptions,
            "answer_structure": plan.answer_structure,
            "citation_mapping": plan.citation_mapping,
            "missing_information": plan.missing_information,
            "intent": plan.intent,
            "service": plan.service,
            "sop_ids": plan.sop_ids,
            "question_type": plan.question_type,
            "confidence": plan.confidence,
        }


if __name__ == "__main__":
    planner = AnswerPlanner()
    plan = planner.plan(
        question="Apa persyaratan KTP-el baru?",
        intent={"intent": "requirement", "service": "ktp_el", "confidence": 0.9},
        evidence=[
            {"evidence_id": "EVD-001", "document_id": "DAFDUK_01", "page_no": 1, "section": "persyaratan"},
        ],
        structured_facts={"persyaratan": "KTP-el, Kartu Keluarga, Akta Kelahiran"},
        sop_ids=["DAFDUK_01"],
        facts=[
            {"fact_id": "F001", "fact_type": "conditional_fact", "object": "Jika sudah menikah, lampiri buku nikah"},
        ],
    )
    print(json_plan := planner.to_dict(plan))
