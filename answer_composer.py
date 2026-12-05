#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-13 — Natural Answer Composition.
Alur: Question Understanding -> Intent Resolution -> Evidence Selection ->
Required Fact Planning -> Answer Outline -> Natural Composition ->
Duplicate Removal -> Citation Attachment -> Final Verification.

Answer Behavior:
 - Sederhana: jawab langsung, tidak tambah informasi tidak diminta, sitasi relevan.
 - Prosedural: susun langkah sesuai urutan, pertahankan kondisi & pelaksana.
 - Analitis: jelaskan hubungan fakta, kesimpulan didukung evidence, bedakan fakta & kesimpulan.
 - Komplek: pecah menjadi bagian, jawab seluruh maksud, struktur mudah dipahami.
 - Di luar evidence: nyatakan batas pengetahuan, jangan mengarang, partial didukung sumber.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def remove_duplicates(text: str) -> str:
    """Hilangkan kalimat/paragraf berulang tanpa menghilangkan fakta berbeda
    yang memiliki kata-kata serupa."""
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    seen = set()
    out = []
    for s in sents:
        k = norm(s)
        if k in seen:
            continue
        seen.add(k)
        out.append(s)
    return " ".join(out)


@dataclass
class AnswerPlan:
    intent: str
    category: str
    service: str | None
    evidence: list[dict[str, Any]]
    structured: dict[str, str] = field(default_factory=dict)
    required_facts: list[str] = field(default_factory=list)
    behavior: str = "answer"  # answer/partial_answer/clarification/abstention/conditional_answer


class AnswerComposer:
    def __init__(self, engine=None):
        # engine: LiaEngine instance (KnowledgeStore, IntentEngine, ContextEngine, Verifier)
        self.engine = engine
        self._load_engine()

    def _load_engine(self):
        if self.engine is not None:
            return
        try:
            import lia_engine  # type: ignore
            self.engine = lia_engine.LiaEngine()
        except Exception:
            self.engine = None

    # ------------------------------------------------------------------
    # Question Understanding + Intent Resolution + Evidence Selection
    # ------------------------------------------------------------------
    def understand(self, question: str, session_id: str = "default") -> dict[str, Any]:
        intent = {"intent": "di luar knowledge", "confidence": 0.0, "service": None}
        evidence = []
        if self.engine:
            intent = self.engine.intent.classify(question)
            service = intent.get("service")
            evidence = self.engine.knowledge.search(question, service=service)
        return {"intent": intent, "evidence": evidence}

    # ------------------------------------------------------------------
    # Required Fact Planning + Answer Outline
    # ------------------------------------------------------------------
    def plan(
        self,
        question: str,
        intent: dict[str, Any],
        evidence: list[dict[str, Any]],
        structured: dict[str, str] | None = None,
    ) -> AnswerPlan:
        category = intent.get("intent", "di luar knowledge")
        service = intent.get("service")
        sop_ids = list({e.get("document_id") for e in evidence if e.get("document_id")})

        required_facts: list[str] = []
        if structured:
            required_facts = [v for v in structured.values() if v]
        elif evidence:
            required_facts = [e.get("text", "") for e in evidence[:3]]

        behavior = "answer"
        if category == "di luar knowledge" or not evidence:
            behavior = "abstention"

        return AnswerPlan(
            intent=category,
            category=category,
            service=service,
            evidence=evidence,
            structured=structured or {},
            required_facts=required_facts,
            behavior=behavior,
        )

    # ------------------------------------------------------------------
    # Natural Composition
    # ------------------------------------------------------------------
    def compose(self, plan: AnswerPlan, question: str) -> str:
        cat = plan.intent
        ev = plan.evidence
        top = ev[0] if ev else None

        if plan.behavior == "abstention":
            return (
                "Maaf, informasi yang Anda tanyakan tidak tersedia dalam SOP resmi "
                "yang menjadi rujukan Nusantara. Saya tidak dapat menjawab di luar evidence resmi."
            )

        if not top:
            return (
                "Maaf, saya belum menemukan informasi yang cukup dalam basis pengetahuan "
                "untuk menjawab pertanyaan ini."
            )

        lines: list[str] = []
        label_map = {
            "identitas_layanan": "Identitas Layanan",
            "persyaratan": "Persyaratan Layanan",
            "prosedur": "Prosedur Layanan",
            "waktu_penyelesaian": "Waktu Penyelesaian",
            "pelaksana": "Pelaksana Layanan",
            "output_layanan": "Output Layanan",
            "dasar_hukum": "Dasar Hukum",
        }

        label = label_map.get(cat, cat.replace("_", " ").title())
        if cat == "identitas_layanan" and top:
            lines.append(f"{top.get('title', 'Layanan')} — layanan resmi berdasarkan {top.get('source_file', 'dokumen SOP')}.")
            body = (plan.structured.get("identitas_layanan") or top.get("text", ""))
            if body:
                lines.append("")
                lines.append(body[:2000])
        elif cat == "prosedur" and plan.structured.get("prosedur"):
            lines.append(f"{label} (berdasarkan dokumen sumber):")
            lines.append(plan.structured["prosedur"][:2000])
        elif plan.structured.get(cat):
            lines.append(f"{label} (berdasarkan dokumen sumber):")
            lines.append(plan.structured[cat][:2000])
        else:
            lines.append(f"{label} (berdasarkan dokumen sumber):")
            lines.append((top.get("text", "") or "")[:2000])

        if top:
            lines.append("")
            lines.append(
                f"Sumber: {top.get('title')} ({top.get('source_file')}, halaman {top.get('page_no')})"
            )

        answer = "\n".join(lines)
        answer = remove_duplicates(answer)
        return answer

    # ------------------------------------------------------------------
    # Citation Attachment
    # ------------------------------------------------------------------
    def attach_citations(self, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
        cites = []
        seen = set()
        for e in evidence:
            key = (e.get("document_id"), e.get("page_no"))
            if key in seen:
                continue
            seen.add(key)
            cites.append({
                "sop_id": e.get("document_id"),
                "pdf_page": max(1, e.get("page_no") or 1),
                "section": e.get("content_type", ""),
                "title": e.get("title"),
                "source_file": e.get("source_file"),
            })
        return cites

    # ------------------------------------------------------------------
    # Final Verification (quality gate)
    # ------------------------------------------------------------------
    def verify(self, answer: str, plan: AnswerPlan, citations: list[dict[str, Any]]) -> dict[str, Any]:
        from answer_quality_gate import AnswerQualityGate
        gate = AnswerQualityGate()
        return gate.check(
            question="",  # diisi caller
            answer=answer,
            intent={"intent": plan.intent, "service": plan.service},
            evidence=plan.evidence,
            structured_facts=plan.structured,
            citations=citations,
            retry_count=0,
        )
