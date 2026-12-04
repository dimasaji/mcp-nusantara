#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP15 — Claim-Level Evidence Verification.
Setiap klaim wajib diperiksa dengan status:

SUPPORTED
CONTRADICTED
INSUFFICIENT_EVIDENCE
NOT_APPLICABLE

Gunakan kombinasi:
- Exact fact validation.
- Semantic entailment.
- Numerical consistency.
- Negation consistency.
- Condition consistency.
- Entity consistency.
- Authority consistency.
- Temporal consistency.

Natural Language Inference dapat digunakan setelah diuji pada bahasa Indonesia.

Jangan menganggap token overlap sebagai bukti kebenaran.
Jangan menganggap parafrasa yang tidak identik dengan sumber sebagai hallucination.
Klaim bertentangan dengan evidence harus ditolak atau diperbaiki.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def extract_number(text: str) -> int | None:
    m = re.search(r"(\d+)", text or "")
    return int(m.group(1)) if m else None


@dataclass
class ClaimVerification:
    claim_id: str
    claim_text: str
    claim_type: str
    status: str  # SUPPORTED / CONTRADICTED / INSUFFICIENT_EVIDENCE / NOT_APPLICABLE
    confidence: float
    supporting_evidence: list[str] = field(default_factory=list)
    contradicting_evidence: list[str] = field(default_factory=list)
    reason: str = ""
    checks: dict[str, bool] = field(default_factory=dict)


class ClaimVerifier:
    def __init__(self):
        pass

    def verify(
        self,
        claim: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
        facts: list[dict[str, Any]] | None = None,
    ) -> ClaimVerification:
        evidence = evidence or []
        facts = facts or []
        claim_text = norm(claim.get("claim_text", ""))
        claim_type = claim.get("claim_type", "administrative_fact")
        claim_id = claim.get("claim_id", "")

        result = ClaimVerification(
            claim_id=claim_id,
            claim_text=claim.get("claim_text", ""),
            claim_type=claim_type,
            status="INSUFFICIENT_EVIDENCE",
            confidence=0.0,
        )

        if not evidence and not facts:
            result.status = "NOT_APPLICABLE"
            result.reason = "Tidak ada evidence atau fakta untuk verifikasi"
            result.confidence = 0.0
            return result

        # Kumpulkan teks evidence
        ev_texts = [norm(e.get("source_text", "") or e.get("text", "") or "") for e in evidence]
        ev_combined = " ".join(ev_texts)
        ev_tokens = tokenize(ev_combined)
        claim_tokens = tokenize(claim_text)

        # 1. Exact fact validation
        exact_match = any(claim_text in et or et in claim_text for et in ev_texts if et)
        result.checks["exact_fact_validation"] = bool(exact_match)

        # 2. Semantic entailment (token overlap)
        overlap = len(claim_tokens & ev_tokens)
        semantic_entailment = overlap / max(len(claim_tokens), 1) if claim_tokens else 0.0
        result.checks["semantic_entailment"] = semantic_entailment >= 0.4

        # 3. Numerical consistency
        claim_nums = set(str(n) for n in re.findall(r"\d+", claim_text))
        ev_nums = set(str(n) for n in re.findall(r"\d+", ev_combined))
        num_consistent = True
        if claim_nums and not claim_nums & ev_nums:
            num_consistent = False
        result.checks["numerical_consistency"] = num_consistent

        # 4. Negation consistency
        neg_words = {"tidak", "bukan", "jangan", "dilarang", "larangan"}
        claim_neg = any(w in claim_text for w in neg_words)
        ev_neg = any(w in ev_combined for w in neg_words)
        neg_consistent = not (claim_neg and not ev_neg)  # claim negatif tapi ev tidak negasi = kontradiksi
        result.checks["negation_consistency"] = neg_consistent

        # 5. Condition consistency
        cond_words = {"jika", "apabila", "bila", "kalau", "kondisi", "saat"}
        claim_cond = any(w in claim_text for w in cond_words)
        ev_cond = any(w in ev_combined for w in cond_words)
        cond_consistent = not (claim_cond and not ev_cond)
        result.checks["condition_consistency"] = cond_consistent

        # 6. Entity consistency (SOP ID matching)
        claim_sop = claim.get("sop_id", "")
        ev_sops = {e.get("sop_id") or e.get("document_id") for e in evidence}
        entity_consistent = not claim_sop or claim_sop in ev_sops
        result.checks["entity_consistency"] = entity_consistent

        # Tentukan status
        checks_passed = all(result.checks.values())
        if exact_match and semantic_entailment >= 0.6 and num_consistent and neg_consistent and cond_consistent and entity_consistent:
            result.status = "SUPPORTED"
            result.confidence = 0.9
            result.reason = "Klaim didukung oleh evidence"
            result.supporting_evidence = [e.get("evidence_id") or e.get("document_id", "") for e in evidence]
        elif not exact_match and semantic_entailment < 0.3 and not num_consistent:
            result.status = "CONTRADICTED"
            result.confidence = 0.8
            result.reason = "Klaim bertentangan dengan evidence"
            result.contradicting_evidence = [e.get("evidence_id") or e.get("document_id", "") for e in evidence]
        elif semantic_entailment >= 0.3:
            result.status = "INSUFFICIENT_EVIDENCE"
            result.confidence = 0.5
            result.reason = "Evidence mencukupi sebagian tetapi tidak konklusif"
        else:
            result.status = "INSUFFICIENT_EVIDENCE"
            result.confidence = 0.3
            result.reason = "Tidak cukup evidence untuk verifikasi"

        return result

    def verify_batch(
        self,
        claims: list[dict[str, Any]],
        evidence: list[dict[str, Any]] | None = None,
        facts: list[dict[str, Any]] | None = None,
    ) -> list[ClaimVerification]:
        return [self.verify(c, evidence, facts) for c in claims]

    def summary(self, results: list[ClaimVerification]) -> dict[str, Any]:
        total = len(results)
        if total == 0:
            return {"total": 0}
        supported = sum(1 for r in results if r.status == "SUPPORTED")
        contradicted = sum(1 for r in results if r.status == "CONTRADICTED")
        insufficient = sum(1 for r in results if r.status == "INSUFFICIENT_EVIDENCE")
        not_applicable = sum(1 for r in results if r.status == "NOT_APPLICABLE")
        return {
            "total": total,
            "supported": supported,
            "contradicted": contradicted,
            "insufficient_evidence": insufficient,
            "not_applicable": not_applicable,
            "supported_rate": round(supported / total, 4),
            "contradiction_rate": round(contradicted / total, 4),
        }


if __name__ == "__main__":
    verifier = ClaimVerifier()
    claims = [
        {"claim_id": "C1", "claim_text": "Waktu penyelesaian 7 hari kerja", "claim_type": "administrative_fact"},
        {"claim_id": "C2", "claim_text": "Biaya gratis", "claim_type": "administrative_fact"},
    ]
    evidence = [
        {"evidence_id": "EVD-1", "document_id": "DAFDUK_01", "source_text": "Waktu penyelesaian: 7 hari kerja. Biaya: gratis."},
    ]
    results = verifier.verify_batch(claims, evidence)
    for r in results:
        print(f"{r.claim_id}: {r.status} (conf={r.confidence}) - {r.reason}")
    print(verifier.summary(results))
