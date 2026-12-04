#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP13 — Semantic Duplicate Removal.
Implementasikan deduplikasi pada:

- Evidence.
- Fakta.
- Kalimat.
- Paragraf.
- Kesimpulan.
- Sitasi.

Gunakan semantic similarity dan pemeriksaan struktur fakta.

Jangan menghapus dua fakta berbeda hanya karena menggunakan kata yang mirip.

Acceptance:
- Tidak ada pengulangan substansi yang tidak diperlukan.
- Tidak ada kehilangan fakta wajib akibat deduplikasi.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def semantic_similarity(a: str, b: str) -> float:
    ta = tokenize(a)
    tb = tokenize(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta | tb), 1)


@dataclass
class DedupResult:
    kept: list[Any] = field(default_factory=list)
    removed: list[Any] = field(default_factory=list)
    removed_reasons: dict[str, str] = field(default_factory=dict)
    duplicate_groups: list[list[str]] = field(default_factory=list)


class SemanticDeduplicator:
    def __init__(self, similarity_threshold: float = 0.85):
        self.similarity_threshold = similarity_threshold

    def deduplicate_evidence(
        self,
        evidence: list[dict[str, Any]],
    ) -> DedupResult:
        """Duplikasi evidence berdasarkan document_id + page_no + teks serupa."""
        result = DedupResult()
        seen: dict[str, dict[str, Any]] = {}
        for ev in evidence:
            key = f"{ev.get('document_id','')}:{ev.get('page_no','')}"
            text = ev.get("source_text", "") or ""
            if key in seen:
                prev = seen[key]
                prev_text = prev.get("source_text", "") or ""
                sim = semantic_similarity(text, prev_text)
                if sim >= self.similarity_threshold:
                    result.removed.append(ev)
                    result.removed_reasons[ev.get("evidence_id", ev.get("chunk_id", ""))] = (
                        f"Duplicate of {prev.get('evidence_id', prev.get('chunk_id', ''))} (sim={sim:.2f})"
                    )
                    continue
            seen[key] = ev
            result.kept.append(ev)
        return result

    def deduplicate_facts(
        self,
        facts: list[dict[str, Any]],
    ) -> DedupResult:
        """Duplikasi fakta berdasarkan object teks serupa."""
        result = DedupResult()
        seen_objects: list[tuple[str, str]] = []  # (fact_id, norm_object)
        for f in facts:
            fid = f.get("fact_id", "")
            obj = norm(f.get("object", ""))
            is_dup = False
            for prev_fid, prev_obj in seen_objects:
                sim = semantic_similarity(obj, prev_obj)
                if sim >= self.similarity_threshold:
                    result.removed.append(f)
                    result.removed_reasons[fid] = f"Duplicate of {prev_fid} (sim={sim:.2f})"
                    is_dup = True
                    break
            if not is_dup:
                seen_objects.append((fid, obj))
                result.kept.append(f)
        return result

    def deduplicate_sentences(
        self,
        text: str,
    ) -> DedupResult:
        """Duplikasi kalimat dalam teks."""
        result = DedupResult()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        seen: list[str] = []
        for s in sents:
            ns = norm(s)
            is_dup = False
            for prev in seen:
                if semantic_similarity(ns, prev) >= self.similarity_threshold:
                    result.removed.append(s)
                    result.removed_reasons[s] = f"Duplicate of: {prev}"
                    is_dup = True
                    break
            if not is_dup:
                seen.append(ns)
                result.kept.append(s)
        return result

    def deduplicate_citations(
        self,
        citations: list[dict[str, Any]],
    ) -> DedupResult:
        """Duplikasi sitasi berdasarkan sop_id + pdf_page."""
        result = DedupResult()
        seen: set[str] = set()
        for c in citations:
            key = f"{c.get('sop_id','')}:{c.get('pdf_page','')}"
            if key in seen:
                result.removed.append(c)
                result.removed_reasons[c.get("sop_id", "")] = f"Duplicate citation page {c.get('pdf_page')}"
                continue
            seen.add(key)
            result.kept.append(c)
        return result

    def deduplicate_answers(
        self,
        answers: list[str],
    ) -> DedupResult:
        """Duplikasi jawaban berdasarkan teks serupa."""
        result = DedupResult()
        seen: list[str] = []
        for a in answers:
            na = norm(a)
            is_dup = False
            for prev in seen:
                if semantic_similarity(na, prev) >= self.similarity_threshold:
                    result.removed.append(a)
                    result.removed_reasons[a[:50]] = f"Duplicate answer (sim>={self.similarity_threshold})"
                    is_dup = True
                    break
            if not is_dup:
                seen.append(na)
                result.kept.append(a)
        return result


if __name__ == "__main__":
    dedup = SemanticDeduplicator()
    facts = [
        {"fact_id": "F1", "object": "Kartu Keluarga"},
        {"fact_id": "F2", "object": "Kartu Keluarga"},  # duplicate
        {"fact_id": "F3", "object": "Akta Kelahiran"},  # different
    ]
    res = dedup.deduplicate_facts(facts)
    print(f"Kept: {len(res.kept)}, Removed: {len(res.removed)}")
