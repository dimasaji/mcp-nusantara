#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP06 — Semantic Question Understanding.
LiA wajib memahami pertanyaan tanpa bergantung pada exact keyword.

Klasifikasi intent minimal:
- Factual, Requirement, Procedural, Eligibility, Conditional, Legal basis,
  Authority, Comparative, Analytical, Case-based, Multi-SOP, Conversational,
  Clarification, Out-of-scope.

Ekstrak:
- User intent, Service entity, Requested information, Applicant conditions,
  Relevant constraints, Required facts, Expected answer scope.

Pertanyaan dengan makna sama tetapi susunan bahasa berbeda harus menghasilkan
substansi jawaban yang konsisten.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


INTENT_KEYWORDS = {
    "factual": (["apa", "apa itu", "adalah", "sebutan", "nama", "siapa", "berapa", "kapan", "dimana"], 0.8),
    "requirement": (["persyaratan", "syarat", "berkas", "dokumen", "ketentuan", "kebutuhan", "bawa", "siapkan"], 0.85),
    "procedural": (["prosedur", "tata cara", "langkah", "caranya", "bagaimana", "proses", "form", "pengajuan"], 0.85),
    "eligibility": (["boleh", "dapat", "memenuhi", "kriteria", "layak", "persyaratan pemohon"], 0.8),
    "conditional": (["jika", "apabila", "bila", "kalau", "kondisi", "saat", "kemudian", "setelah"], 0.8),
    "legal_basis": (["dasar hukum", "peraturan", "uu", "undang", "perppu", "perda", "hukum", "pasal"], 0.85),
    "authority": (["pelaksana", "petugas", "siapa", "penanggung jawab", "pihak", "kasi", "kepala", "verifikator"], 0.8),
    "comparative": (["perbandingan", "perbeda", "sama", "lebih", "rendah", "bandingkan"], 0.75),
    "analytical": (["menganalisis", "analisis", "kesimpulan", "implikasi", "risiko", "hubungan", "pengaruh"], 0.8),
    "case_based": (["kasus", "contoh", "situasi", "hal", "jika pemohon", "dalam hal"], 0.75),
    "multi_sop": (["dua", "beberapa", "berbagai", "dan", "serta", "gabung", "antara", "perpindahan"], 0.7),
    "conversational": (["lanjutkan", "selanjutnya", "tersebut", "ini", "itualah", "nya", "lagi"], 0.6),
    "clarification": (["jelaskan", "jelaskan", "arti", "maksud", "apa maksud", "dimaksud"], 0.7),
    "out_of_scope": (["harga", "beli", "jual", "politik", "berita", "cuaca", "olahraga"], 0.5),
}

FOLLOWUP_PRONOUNS = {"itu", "tersebut", "ini", "nya", "lagi", "selanjutnya", "dia", "mereka"}
CONDITIONAL_WORDS = {"jika", "apabila", "bila", "kalau", "kondisi", "saat", "kemudian", "setelah", "unless", "kecuali"}
CONTRAST_WORDS = {"perbedaan", "beda", "sama", "lebih", "rendah", "bandingkan", "versus", "vs"}
AMBIGUITY_WORDS = {"bagaimana", "gimana", "caranya", "apa", "dimana", "kapan", "siapa", "berapa"}


@dataclass
class QuestionUnderstanding:
    intent: str
    confidence: float
    service: str | None
    service_confidence: float
    requested_information: str | None
    applicant_conditions: list[str] = field(default_factory=list)
    relevant_constraints: list[str] = field(default_factory=list)
    required_facts: list[str] = field(default_factory=list)
    expected_answer_scope: str | None = None
    is_followup: bool = False
    is_conditional: bool = False
    is_comparative: bool = False
    is_case_based: bool = False
    is_multi_sop: bool = False
    is_ambiguous: bool = False
    matched_keywords: list[str] = field(default_factory=list)
    raw_question: str = ""


class QuestionUnderstander:
    def __init__(self, service_resolver=None):
        self.service_resolver = service_resolver

    def understand(
        self,
        question: str,
        context: dict[str, Any] | None = None,
    ) -> QuestionUnderstanding:
        q = norm(question)
        q_tokens = tokenize(q)
        context = context or {}

        # Deteksi follow-up: pertanyaan pendek dengan pronouns
        is_followup = (
            len(q_tokens) <= 6
            and bool(q_tokens & FOLLOWUP_PRONOUNS)
        )

        # Deteksi kondisional
        is_conditional = bool(q_tokens & CONDITIONAL_WORDS)

        # Deteksi komparatif
        is_comparative = bool(q_tokens & CONTRAST_WORDS)

        # Deteksi case-based
        is_case_based = any(k in q for k in ["kasus", "contoh", "situasi", "hal", "jika pemohon", "dalam hal"])

        # Deteksi multi-SOP
        is_multi_sop = any(k in q for k in ["dua", "beberapa", "berbagai", "dan", "serta", "gabung", "antara", "perpindahan"]) and len(q_tokens) > 4

        # Deteksi ambigu
        is_ambiguous = bool(q_tokens & AMBIGUITY_WORDS) and len(q_tokens) <= 8 and not is_conditional

        # Klasifikasi intent berdasarkan bobot
        best_intent = "out_of_scope"
        best_score = 0.0
        best_matched: list[str] = []

        # Prioritasi intent spesifik
        if is_conditional:
            best_intent = "conditional"
            best_score = 0.85
            best_matched = list(q_tokens & CONDITIONAL_WORDS)
        elif is_comparative:
            best_intent = "comparative"
            best_score = 0.8
            best_matched = list(q_tokens & CONTRAST_WORDS)
        elif is_case_based:
            best_intent = "case_based"
            best_score = 0.75
            best_matched = ["kasus"]
        elif is_multi_sop:
            best_intent = "multi_sop"
            best_score = 0.7
            best_matched = ["beberapa"]
        elif is_followup:
            best_intent = "conversational"
            best_score = 0.7
            best_matched = list(q_tokens & FOLLOWUP_PRONOUNS)

        for intent, (keywords, weight) in INTENT_KEYWORDS.items():
            matched = []
            for kw in keywords:
                if " " in kw:
                    if kw in q:
                        matched.append(kw)
                else:
                    if kw in q_tokens:
                        matched.append(kw)
            if not matched:
                continue
            score = min(len(matched) * weight, 1.0)
            # Jika sudah ada intent spesifik dengan skor lebih tinggi, jangan overwrite
            if score > best_score and intent not in {"conditional", "comparative", "case_based", "multi_sop", "conversational"}:
                best_score = score
                best_intent = intent
                best_matched = matched

        # Service resolution
        service = None
        service_confidence = 0.0
        if self.service_resolver:
            res = self.service_resolver.resolve(
                question,
                top_k=1,
                context_sop_ids=context.get("active_sop_ids", []),
            )
            if res["top_candidate"]:
                tc = res["top_candidate"]
                service = tc.sop_id
                service_confidence = tc.score

        # Ekstrak requested information dari kata tanya
        requested_info = None
        if "apa" in q_tokens or "siapa" in q_tokens:
            requested_info = "identity_or_definition"
        elif "berapa" in q_tokens:
            requested_info = "quantity_or_duration"
        elif "bagaimana" in q_tokens or "caranya" in q:
            requested_info = "procedure_or_method"
        elif "kapan" in q_tokens:
            requested_info = "time_or_schedule"
        elif "dimana" in q_tokens or "di mana" in q:
            requested_info = "location"

        # Ekstrak kondisi pemohon
        applicant_conditions = []
        for kw in ["umur", "tahun", "menikah", "belum menikah", "warga", "pelapor", "pemohon"]:
            if kw in q:
                applicant_conditions.append(kw)

        return QuestionUnderstanding(
            intent=best_intent,
            confidence=round(best_score, 4),
            service=service,
            service_confidence=round(service_confidence, 4),
            requested_information=requested_info,
            applicant_conditions=applicant_conditions,
            relevant_constraints=[],
            required_facts=[],
            expected_answer_scope=requested_info,
            is_followup=is_followup,
            is_conditional=is_conditional,
            is_comparative=is_comparative,
            is_case_based=is_case_based,
            is_multi_sop=is_multi_sop,
            is_ambiguous=is_ambiguous,
            matched_keywords=best_matched,
            raw_question=question,
        )

    def to_dict(self, understanding: QuestionUnderstanding) -> dict[str, Any]:
        return {
            "intent": understanding.intent,
            "confidence": understanding.confidence,
            "service": understanding.service,
            "service_confidence": understanding.service_confidence,
            "requested_information": understanding.requested_information,
            "applicant_conditions": understanding.applicant_conditions,
            "relevant_constraints": understanding.relevant_constraints,
            "required_facts": understanding.required_facts,
            "expected_answer_scope": understanding.expected_answer_scope,
            "is_followup": understanding.is_followup,
            "is_conditional": understanding.is_conditional,
            "is_comparative": understanding.is_comparative,
            "is_case_based": understanding.is_case_based,
            "is_multi_sop": understanding.is_multi_sop,
            "is_ambiguous": understanding.is_ambiguous,
            "matched_keywords": understanding.matched_keywords,
            "raw_question": understanding.raw_question,
        }


if __name__ == "__main__":
    from intelligence.service_resolver import ServiceResolver
    resolver = ServiceResolver()
    understander = QuestionUnderstander(resolver)
    for q in ["Apa persyaratan KTP-el baru?", "Berapa lama prosesnya?", "Kalau pemohon belum menikah, bagaimana?", "Perbedaan KTP-el dan KIA?"]:
        u = understander.understand(q)
        print(f"Q: {q} -> intent={u.intent}, conf={u.confidence}, svc={u.service}, cond={u.is_conditional}, followup={u.is_followup}")
