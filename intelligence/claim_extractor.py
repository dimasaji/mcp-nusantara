#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP14 — Atomic Claim Extraction.
Pecah jawaban menjadi klaim faktual atomik.

Skema minimal:
{
  "claim_id": "claim-id",
  "claim_text": "generated-claim",
  "claim_type": "administrative_fact",
  "criticality": "high",
  "fact_ids": [],
  "evidence_ids": [],
  "verification_status": "pending"
}

Klasifikasi klaim:
- Administrative fact.
- Legal fact.
- Procedural fact.
- Conditional fact.
- Analytical inference.
- Recommendation.

Klaim faktual harus dapat diverifikasi terhadap sumber.
Analisis dan rekomendasi harus memiliki premis yang jelas.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def stable_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


@dataclass
class Claim:
    claim_id: str
    claim_text: str
    claim_type: str = "administrative_fact"
    criticality: str = "high"
    fact_ids: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    verification_status: str = "pending"


class ClaimExtractor:
    def __init__(self):
        pass

    def extract(
        self,
        answer: str,
        facts: list[dict[str, Any]] | None = None,
        evidence: list[dict[str, Any]] | None = None,
    ) -> list[Claim]:
        facts = facts or []
        evidence = evidence or []
        claims: list[Claim] = []

        # Pecah jawaban menjadi kalimat
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]

        for i, sent in enumerate(sentences):
            claim_id = f"C-{hashlib.sha256(sent.encode()).hexdigest()[:8]}"
            claim_type = self._classify_claim(sent)
            criticality = self._assess_criticality(sent, claim_type)
            fact_ids = self._match_facts(sent, facts)
            evidence_ids = [e.get("evidence_id") or e.get("document_id") or "" for e in evidence]

            claims.append(
                Claim(
                    claim_id=claim_id,
                    claim_text=sent,
                    claim_type=claim_type,
                    criticality=criticality,
                    fact_ids=fact_ids,
                    evidence_ids=[eid for eid in evidence_ids if eid],
                    verification_status="pending",
                )
            )

        return claims

    def _classify_claim(self, text: str) -> str:
        t = norm(text)
        if any(k in t for k in ["hukum", "peraturan", "uu", "undang", "pasal"]):
            return "legal_fact"
        if any(k in t for k in ["prosedur", "tata cara", "langkah", "proses"]):
            return "procedural_fact"
        if any(k in t for k in ["jika", "apabila", "bila", "kalau", "kondisi", "saat"]):
            return "conditional_fact"
        if any(k in t for k in ["analisis", "implikasi", "risiko", "rekomendasi", "saran"]):
            return "analytical_inference"
        if any(k in t for k in ["rekomendasi", "saran", "usulan"]):
            return "recommendation"
        return "administrative_fact"

    def _assess_criticality(self, text: str, claim_type: str) -> str:
        t = norm(text)
        if claim_type in {"legal_fact", "administrative_fact"}:
            return "high"
        if claim_type in {"procedural_fact", "conditional_fact"}:
            return "medium"
        return "low"

    def _match_facts(self, text: str, facts: list[dict[str, Any]]) -> list[str]:
        matched = []
        nt = norm(text)
        for f in facts:
            obj = norm(f.get("object", ""))
            if obj and obj in nt:
                matched.append(f.get("fact_id", ""))
        return matched

    def to_dicts(self, claims: list[Claim]) -> list[dict[str, Any]]:
        return [
            {
                "claim_id": c.claim_id,
                "claim_text": c.claim_text,
                "claim_type": c.claim_type,
                "criticality": c.criticality,
                "fact_ids": c.fact_ids,
                "evidence_ids": c.evidence_ids,
                "verification_status": c.verification_status,
            }
            for c in claims
        ]


if __name__ == "__main__":
    extractor = ClaimExtractor()
    claims = extractor.extract(
        answer="KTP-el dapat diterbitkan dalam 7 hari kerja. Biaya gratis. Jika berkas tidak lengkap, proses ditunda.",
        facts=[
            {"fact_id": "F1", "object": "7 hari kerja"},
            {"fact_id": "F2", "object": "gratis"},
            {"fact_id": "F3", "object": "berkas tidak lengkap"},
        ],
        evidence=[{"evidence_id": "EVD-1", "document_id": "DAFDUK_01"}],
    )
    for c in extractor.to_dicts(claims):
        print(c)
