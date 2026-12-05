#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP08 — Hybrid Evidence Retrieval Intelligence.
Perbaiki berdasarkan implementasi dan blocker aktual repository.

Gunakan kombinasi:
- Structured fact lookup.
- Lexical retrieval.
- BM25 atau FTS5.
- Semantic embedding existing.
- Metadata filtering.
- Service-aware retrieval.
- Reciprocal Rank Fusion jika diperlukan.
- Evidence reranking.
- Context expansion.

Retrieval harus mengambil fakta yang diperlukan, bukan hanya chunk yang memiliki kata serupa.

Uji retrieval secara independen dari answer generation.

Acceptance:
- Evidence Recall@K minimal 95%.
- Context precision minimal 90%.
- Wrong-SOP retrieval maksimal 2%.
- Tidak ada evidence dari SOP tidak aktif pada jalur jawaban resmi.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "knowledge" / "production_knowledge.db"
MANIFEST_PATH = ROOT / "knowledge" / "sop_manifest.json"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


@dataclass
class RetrievedEvidence:
    chunk_id: str
    document_id: str
    title: str
    source_file: str
    page_no: int
    text: str
    service: str
    content_type: str
    source_status: str
    authority: str
    verified: int
    score: float
    match_reasons: list[str] = field(default_factory=list)


_AWALAN = {"me", "mem", "men", "meng", "memeng", "peng", "pen", "pe", "di", "ke",
           "ter", "ber", "be", "se"}
_AKHIRAN = {"kan", "an", "i", "nya", "lah", "kah", "tah", "pun"}


def _stem(word: str) -> str:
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


class HybridEvidenceRetriever:
    def __init__(self, db_path: Path = DB_PATH, manifest_path: Path = MANIFEST_PATH):
        self.db_path = db_path
        self.manifest_path = manifest_path
        self.active_sop_ids: set[str] = set()
        self._load_active_sops()

    def _load_active_sops(self) -> None:
        if self.manifest_path.exists():
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            for r in data.get("results", []):
                if r.get("verification_status") == "VERIFIED":
                    self.active_sop_ids.add(r.get("sop_id", ""))

    def set_active_sops(self, sop_ids: list[str]) -> None:
        self.active_sop_ids = set(sop_ids)

    def _connect(self):
        if not self.db_path.exists():
            return None
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _tokenize_text(self, text: str) -> set[str]:
        return tokenize(text)

    def _bm25_score(self, q_tokens: set[str], doc_tokens: set[str], doc_len: int, avgdl: float, k1: float = 1.5, b: float = 0.75) -> float:
        if not q_tokens:
            return 0.0
        score = 0.0
        for q in q_tokens:
            if q in doc_tokens:
                tf = 1  # simplified binary tf
                idf = math.log(1 + 1)  # simplified idf
                num = tf * (k1 + 1)
                den = tf + k1 * (1 - b + b * doc_len / avgdl)
                score += idf * num / max(den, 1)
        return score

    def search(
        self,
        question: str,
        top_k: int = 5,
        service: str | None = None,
        source_file: str | None = None,
        document_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> list[RetrievedEvidence]:
        q = norm(question)
        q_tokens = tokenize(q)
        context = context or {}

        conn = self._connect()
        if conn is None:
            return []

        try:
            rows = conn.execute(
                """
                SELECT c.chunk_id, c.document_id, c.text, c.chunk_index AS page_no,
                       d.title, d.source_file, d.service, d.content_type,
                       d.source_status, d.authority, d.verified
                FROM chunks c JOIN documents d ON d.document_id = c.document_id
                """
            ).fetchall()
        finally:
            conn.close()

        # Hitung avgdl untuk BM25
        all_texts = [r["text"] or "" for r in rows]
        doc_lens = [len(tokenize(t)) for t in all_texts]
        avgdl = sum(doc_lens) / max(len(doc_lens), 1)

        candidates: list[RetrievedEvidence] = []
        for row in rows:
            sf = str(row["source_file"] or "")
            # Filter service
            if service and str(row["service"] or "").lower() != service.lower():
                continue
            # Filter document_id
            if document_id and str(row["document_id"] or "") != document_id:
                continue
            # Filter source_file
            if source_file and sf != source_file:
                continue
            # Filter hanya SOP official/verified
            if str(row["source_status"] or "").lower() not in {"official", "verified"}:
                continue
            if str(row["authority"] or "").lower() not in {"official", "verified"}:
                continue
            if int(row["verified"] or 0) != 1:
                continue

            text = row["text"] or ""
            dt = self._tokenize_text(text)

            # Keyword overlap
            overlap = len(q_tokens & dt)

            # BM25
            bm25 = self._bm25_score(q_tokens, dt, len(dt), avgdl)

            # Semantic (stemmed overlap)
            q_stem = {_stem(t) for t in q_tokens}
            dt_stem = {_stem(t) for t in dt}
            stem_overlap = len(q_stem & dt_stem)

            # SOP identity (title match)
            title = (row["title"] or "").lower()
            title_tokens = tokenize(title)
            title_overlap = len(q_tokens & title_tokens)

            score = 0.0
            reasons: list[str] = []

            if overlap:
                score += 0.3 * (overlap / max(len(q_tokens), 1))
                reasons.append("keyword_overlap")
            if bm25 > 0:
                score += 0.2 * min(bm25, 1.0)
                reasons.append("bm25")
            if stem_overlap:
                score += 0.2 * (stem_overlap / max(len(q_stem), 1))
                reasons.append("semantic_stem")
            if title_overlap:
                score += 0.2
                reasons.append("title_match")
            if service and str(row["service"] or "").lower() == service.lower():
                score += 0.15
                reasons.append("service_match")

            # Context: active SOP
            active_sops = context.get("active_sop_ids", self.active_sop_ids)
            if row["document_id"] in active_sops:
                score += 0.1
                reasons.append("context_active_sop")

            if score <= 0:
                continue

            candidates.append(RetrievedEvidence(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                title=row["title"] or "",
                source_file=sf,
                page_no=max(1, row["page_no"] or 1),
                text=text,
                service=row["service"] or "",
                content_type=row["content_type"] or "",
                source_status=str(row["source_status"] or "").lower(),
                authority=str(row["authority"] or "").lower(),
                verified=int(row["verified"] or 0),
                score=round(score, 4),
                match_reasons=reasons,
            ))

        candidates.sort(key=lambda x: x.score, reverse=True)
        return candidates[:top_k]

    def metrics(
        self,
        question: str,
        retrieved: list[RetrievedEvidence],
        expected_sop_ids: list[str],
        top_k: int = 5,
    ) -> dict[str, Any]:
        top = retrieved[:top_k]
        retrieved_sop_ids = [e.document_id for e in top if e.document_id]
        expected_set = set(expected_sop_ids)
        retrieved_set = set(retrieved_sop_ids)

        recall = round(len(retrieved_set & expected_set) / max(len(expected_set), 1), 4)
        precision = round(len(retrieved_set & expected_set) / max(len(retrieved_set), 1), 4)
        wrong = [s for s in retrieved_set if s not in expected_set]
        wrong_rate = round(len(wrong) / max(len(retrieved_set), 1), 4)
        coverage = round(len(retrieved_set & expected_set) / max(len(expected_set), 1), 4)

        return {
            "top_k": top_k,
            "retrieved_count": len(top),
            "recall_at_k": recall,
            "precision_at_k": precision,
            "wrong_sop_rate": wrong_rate,
            "evidence_coverage": coverage,
            "expected_sop_ids": expected_sop_ids,
            "retrieved_sop_ids": retrieved_sop_ids,
            "all_verified": all(e.verified == 1 for e in top),
            "all_active": all(e.document_id in self.active_sop_ids for e in top),
        }


if __name__ == "__main__":
    retriever = HybridEvidenceRetriever()
    results = retriever.search("persyaratan KTP-el baru", top_k=3)
    for r in results:
        print(f"{r.document_id} ({r.source_file}) score={r.score}: {r.text[:80]}")
    print(retriever.metrics("persyaratan KTP-el baru", results, ["DAFDUK_01"]))
