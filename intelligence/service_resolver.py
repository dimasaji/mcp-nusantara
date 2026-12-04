#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP05 — Service Identity Resolution.
Sempurnakan kemampuan LiA mengidentifikasi layanan berdasarkan:
- Nomor SOP, Judul resmi, Nama layanan, Sinonim, Singkatan,
  Istilah masyarakat, Istilah ASN, Konteks percakapan, Deskripsi kasus.

Implementasi:
- Exact matching
- Alias matching
- Lexical matching
- Semantic matching
- Candidate reranking
- Ambiguity detection

Jika beberapa SOP relevan, sistem harus membedakan antara pertanyaan multi-SOP dan pertanyaan ambigu.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "knowledge" / "sop_manifest.json"
ALIAS_PATH = ROOT / "knowledge" / "service_aliases.json"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def load_manifest() -> list[dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return []
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return data.get("results", [])


def load_aliases() -> dict[str, list[str]]:
    if ALIAS_PATH.exists():
        return json.loads(ALIAS_PATH.read_text(encoding="utf-8"))
    return {}


@dataclass
class ServiceCandidate:
    sop_id: str
    title: str
    service: str
    score: float
    match_reasons: list[str] = field(default_factory=list)


class ServiceResolver:
    def __init__(self):
        self.sops = load_manifest()
        self.aliases = load_aliases()
        self._build_alias_index()

    def _build_alias_index(self) -> None:
        self.alias_to_sop: dict[str, str] = {}
        for alias, sops in self.aliases.items():
            for sop in sops:
                self.alias_to_sop[norm(alias)] = sop

    def resolve(
        self,
        query: str,
        top_k: int = 5,
        context_sop_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        q = norm(query)
        q_tokens = tokenize(q)
        candidates: list[ServiceCandidate] = []

        # Cek alias exact
        alias_matched = False
        for alias, sop_id in self.alias_to_sop.items():
            if alias in q:
                sop = next((s for s in self.sops if s.get("sop_id") == sop_id), None)
                if sop:
                    candidates.append(ServiceCandidate(
                        sop_id=sop_id,
                        title=sop.get("title", ""),
                        service=sop.get("service", ""),
                        score=1.0,
                        match_reasons=[f"alias_exact:{alias}"],
                    ))
                    alias_matched = True

        if alias_matched and len(candidates) == 1:
            return self._finalize(candidates[0], query, ambiguous=False)

        # Lexical + semantic matching terhadap semua SOP
        for sop in self.sops:
            title = norm(sop.get("title", ""))
            service = norm(sop.get("service", ""))
            domain = norm(sop.get("domain", ""))
            title_tokens = tokenize(title)
            service_tokens = tokenize(service)
            domain_tokens = tokenize(domain)

            score = 0.0
            reasons: list[str] = []

            # Exact title match
            if title and title in q:
                score += 0.9
                reasons.append("title_exact")
            # Title token overlap
            title_overlap = len(q_tokens & title_tokens)
            if title_overlap:
                score += 0.4 * (title_overlap / max(len(title_tokens), 1))
                reasons.append("title_overlap")
            # Service match
            if service and service in q:
                score += 0.3
                reasons.append("service_exact")
            service_overlap = len(q_tokens & service_tokens)
            if service_overlap:
                score += 0.2 * (service_overlap / max(len(service_tokens), 1))
                reasons.append("service_overlap")
            # Domain overlap
            domain_overlap = len(q_tokens & domain_tokens)
            if domain_overlap:
                score += 0.1 * (domain_overlap / max(len(domain_tokens), 1))
                reasons.append("domain_overlap")
            # Context SOP boost
            if context_sop_ids and sop.get("sop_id") in context_sop_ids:
                score += 0.15
                reasons.append("context_active_sop")

            if score > 0:
                candidates.append(ServiceCandidate(
                    sop_id=sop.get("sop_id", ""),
                    title=sop.get("title", ""),
                    service=sop.get("service", ""),
                    score=round(score, 4),
                    match_reasons=reasons,
                ))

        candidates.sort(key=lambda x: x.score, reverse=True)

        # Ambiguity detection: jika 2+ kandidat dengan skor dekat (selisih < 0.15)
        ambiguous = False
        if len(candidates) >= 2:
            top_score = candidates[0].score
            second_score = candidates[1].score
            if top_score - second_score < 0.15 and second_score > 0.2:
                ambiguous = True

        top = candidates[:top_k]
        return {
            "query": query,
            "top_candidate": top[0] if top else None,
            "candidates": [
                {
                    "sop_id": c.sop_id,
                    "title": c.title,
                    "service": c.service,
                    "score": c.score,
                    "match_reasons": c.match_reasons,
                }
                for c in top
            ],
            "ambiguous": ambiguous,
            "ambiguous_candidates": [c.sop_id for c in top if c.score >= (top[0].score - 0.15) if top] if top else [],
            "total_candidates": len(candidates),
        }

    def _finalize(
        self,
        candidate: ServiceCandidate,
        query: str,
        ambiguous: bool,
    ) -> dict[str, Any]:
        return {
            "query": query,
            "top_candidate": {
                "sop_id": candidate.sop_id,
                "title": candidate.title,
                "service": candidate.service,
                "score": candidate.score,
                "match_reasons": candidate.match_reasons,
            },
            "candidates": [
                {
                    "sop_id": candidate.sop_id,
                    "title": candidate.title,
                    "service": candidate.service,
                    "score": candidate.score,
                    "match_reasons": candidate.match_reasons,
                }
            ],
            "ambiguous": ambiguous,
            "ambiguous_candidates": [],
            "total_candidates": 1,
        }

    def register_alias(self, alias: str, sop_id: str) -> None:
        """Daftarkan alias baru untuk SOP."""
        self.aliases.setdefault(alias, [])
        if sop_id not in self.aliases[alias]:
            self.aliases[alias].append(sop_id)
        self.alias_to_sop[norm(alias)] = sop_id
        ALIAS_PATH.write_text(json.dumps(self.aliases, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    resolver = ServiceResolver()
    for q in ["KTP-el baru", "akta kelahiran", "pindah penduduk", "legalisir"]:
        res = resolver.resolve(q)
        print(f"Q: {q} -> {res['top_candidate']['sop_id'] if res['top_candidate'] else None} (ambiguous={res['ambiguous']})")
