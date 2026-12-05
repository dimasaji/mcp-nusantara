#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-12 — Relevance Scoring and Retrieval Optimization.
Memastikan evidence yang ditemukan benar-benar relevan terhadap pertanyaan.

Implementasi:
 - SOP identity matching
 - Intent-to-section matching
 - Semantic similarity (token overlap + stemming)
 - Keyword relevance
 - Evidence ranking
 - Condition matching
 - Context relevance
 - Duplicate evidence filtering

Hybrid retrieval existing (KnowledgeStore.search) digunakan sebagai dasar.
Tidak ditambahkan reranker berat tanpa pengujian performa.

Metrik diukur: Recall@K, Precision@K, Evidence coverage, Wrong-SOP retrieval rate,
Retrieval latency. Target awal evidence recall minimal 95% pada skenario yang
dapat dijawab.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


_AWALAN = {"me", "mem", "men", "meng", "memeng", "peng", "pen", "pe", "di", "ke",
           "ter", "ber", "be", "se"}
_AKHIRAN = {"kan", "an", "i", "nya", "lah", "kah", "tah", "pun"}


def stem(word: str) -> str:
    w = word.lower()
    if len(w) <= 3:
        return w
    for awalan in sorted(_AWALAN, key=len, reverse=True):
        if w.startswith(awalan) and len(w) - len(awalan) >= 3:
            w = w[len(awalan):]
            break
    for akhiran in sorted(_AKHIRAN, key=len, reverse=True):
        if w.endswith(akhiran) and len(w) - len(akhiran) >= 3:
            w = w[: -len(akhiran)]
            break
    return w


@dataclass
class ScoredEvidence:
    document_id: str
    title: str
    source_file: str
    page_no: int
    text: str
    service: str
    score: float
    match_reasons: list[str] = field(default_factory=list)


class RelevanceScorer:
    def __init__(self, knowledge_store=None, intent_engine=None):
        self.knowledge = knowledge_store
        self.intent = intent_engine

    def score_evidence(
        self,
        question: str,
        evidence: list[dict[str, Any]],
        intent: dict[str, Any] | None = None,
        session_context: dict[str, Any] | None = None,
    ) -> list[ScoredEvidence]:
        q_tokens = tokenize(question)
        q_stem = {stem(t) for t in q_tokens}
        intent_cat = (intent or {}).get("intent", "")
        intent_service = (intent or {}).get("service")
        active_sop = (session_context or {}).get("active_sop")

        scored: list[ScoredEvidence] = []
        seen_ids = set()
        for e in evidence:
            doc_id = e.get("document_id", "")
            if doc_id in seen_ids:
                continue
            seen_ids.add(doc_id)

            text = e.get("text", "") or ""
            et = tokenize(text)
            estem = {stem(t) for t in et}

            reasons: list[str] = []
            score = 0.0

            # Keyword relevance (term overlap)
            overlap = len(q_tokens & et)
            if overlap:
                score += 0.4 * (overlap / max(len(q_tokens), 1))
                reasons.append("keyword_overlap")

            # Semantic similarity (stemmed)
            stem_overlap = len(q_stem & estem)
            if stem_overlap:
                score += 0.2 * (stem_overlap / max(len(q_stem), 1))
                reasons.append("semantic_stem")

            # SOP identity matching (title / service)
            title = (e.get("title") or "").lower()
            title_tokens = tokenize(title)
            if q_tokens & title_tokens:
                score += 0.3
                reasons.append("sop_identity")
            if intent_service and str(e.get("service", "")).lower() == intent_service:
                score += 0.2
                reasons.append("service_match")

            # Intent-to-section matching (content_type)
            ct = (e.get("content_type") or "").lower()
            section_map = {
                "persyaratan": "persyaratan", "prosedur": "prosedur",
                "waktu_penyelesaian": "waktu", "pelaksana": "pelaksana",
                "output_layanan": "output", "dasar_hukum": "hukum",
            }
            if intent_cat in section_map and section_map[intent_cat] in ct:
                score += 0.15
                reasons.append("intent_section")

            # Condition matching (kondisi dalam pertanyaan)
            cond_words = {"jika", "apabila", "bila", "kalau", "kondisi", "saat"}
            if q_tokens & cond_words:
                # boost evidence yang membicarakan kondisi/kecualian
                if any(k in text.lower() for k in ["jika", "apabila", "bila", "kecualian", "kondisi"]):
                    score += 0.1
                    reasons.append("condition_match")

            # Context relevance (active SOP dari session)
            if active_sop and doc_id == active_sop:
                score += 0.1
                reasons.append("context_active_sop")

            # Base relevance from existing score field
            base_score = e.get("score", 0.0)
            if base_score:
                score += 0.1 * min(base_score, 1.0)

            if score <= 0:
                continue

            scored.append(ScoredEvidence(
                document_id=doc_id,
                title=e.get("title", ""),
                source_file=e.get("source_file", ""),
                page_no=max(1, e.get("page_no") or 1),
                text=text,
                service=e.get("service", ""),
                score=round(score, 4),
                match_reasons=reasons,
            ))

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored

    # ------------------------------------------------------------------
    # Metrik retrieval
    # ------------------------------------------------------------------
    def retrieval_metrics(
        self,
        question: str,
        retrieved: list[dict[str, Any]],
        expected_sop_ids: list[str],
        top_k: int = 5,
    ) -> dict[str, Any]:
        top = retrieved[:top_k]
        retrieved_sop_ids = [e.get("document_id") for e in top if e.get("document_id")]
        # Recall@K: proporsi expected SOP yang ter-retrieve
        recall = round(len(set(retrieved_sop_ids) & set(expected_sop_ids)) / max(len(expected_sop_ids), 1), 4)
        # Precision@K: proporsi retrieved yang adalah expected SOP
        precision = round(len(set(retrieved_sop_ids) & set(expected_sop_ids)) / max(len(retrieved_sop_ids), 1), 4)
        # Wrong-SOP retrieval rate
        wrong = [s for s in retrieved_sop_ids if s not in set(expected_sop_ids)]
        wrong_rate = round(len(wrong) / max(len(retrieved_sop_ids), 1), 4)
        # Evidence coverage: ada berapa expected SOP yang tercapai
        coverage = round(len(set(retrieved_sop_ids) & set(expected_sop_ids)) / max(len(set(expected_sop_ids)), 1), 4)

        return {
            "top_k": top_k,
            "retrieved_count": len(top),
            "recall_at_k": recall,
            "precision_at_k": precision,
            "wrong_sop_rate": wrong_rate,
            "evidence_coverage": coverage,
            "expected_sop_ids": expected_sop_ids,
            "retrieved_sop_ids": retrieved_sop_ids,
        }
