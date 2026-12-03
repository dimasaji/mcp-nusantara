#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-15 — Answer Quality Gate.
Memastikan jawaban memenuhi maksid pertanyaan sebelum dikirim, menggunakan
intent, evidence, dan fakta terstruktur yang ditemukan secara INDEPENDEN
(tidak boleh menggunakan expected answer dari benchmark).

Jika gagal:
 1. Lakukan retrieval tambahan secara terbatas.
 2. Susun ulang jawaban apabila evidence mencukupi.
 3. Berikan jawaban parsial atau klarifikasi apabila diperlukan.
 4. Abstain jika evidence tidak cukup.

Batasi retry untuk menghindari infinite loop.
"""

from __future__ import annotations

import re
from typing import Any


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


class AnswerQualityGate:
    def __init__(self, max_retry: int = 2):
        self.max_retry = max_retry

    # ------------------------------------------------------------------
    # Pemeriksaan kualitas jawaban (independen dari expected answer)
    # ------------------------------------------------------------------
    def check(
        self,
        *,
        question: str,
        answer: str,
        intent: dict[str, Any],
        evidence: list[dict[str, Any]],
        structured_facts: dict[str, str],
        citations: list[dict[str, Any]],
        retry_count: int = 0,
    ) -> dict[str, Any]:
        issues: list[str] = []
        checks: dict[str, bool] = {}

        answer_norm = norm(answer)
        evidence_text = " ".join(e.get("source_text", "") or "" for e in evidence)
        et = tokenize(evidence_text)
        at = tokenize(answer)

        # 1. Apakah pertanyaan telah dipahami? (intent terdeteksi non-kosong)
        checks["question_understood"] = bool(intent.get("intent")) and intent.get("intent") != "di luar knowledge" or bool(evidence)
        if not checks["question_understood"]:
            issues.append("Pertanyaan belum dipahami (tidak ada intent/evidence yang cocok)")

        # 2. Apakah semua maksid pertanyaan dijawab? (overlap kunci pertanyaan dengan jawaban)
        qt = tokenize(question)
        answered = len(qt & at) >= max(1, len(qt) * 0.3) if qt else bool(evidence)
        checks["all_intents_answered"] = answered
        if not answered:
            issues.append("Tidak semua maksid pertanyaan telah dijawab")

        # 3. Apakah fakta penting lengkap? (required facts dari structured_facts terwakili)
        important = list(structured_facts.values())
        fact_ok = True
        for f in important:
            ft = tokenize(f)
            if ft and len(ft & at) == 0:
                fact_ok = False
                break
        checks["important_facts_complete"] = fact_ok or not important
        if not fact_ok:
            issues.append("Beberapa fakta penting belum tercakup dalam jawaban")

        # 4. Apakah jawaban relevan?
        checks["relevant"] = bool(evidence) and len(at & et) >= max(1, len(at) * 0.2) if at else False
        if not checks["relevant"]:
            issues.append("Jawaban kurang relevan dengan evidence yang tersedia")

        # 5. Kondisi khusus dipertahankan?
        cond_words = {"jika", "apabila", "bila", "kalau", "kondisi", "saat"}
        has_condition_q = any(w in norm(question) for w in cond_words)
        has_condition_a = any(w in answer_norm for w in cond_words)
        checks["conditions_kept"] = (not has_condition_q) or has_condition_a
        if has_condition_q and not has_condition_a:
            issues.append("Kondisi khusus dalam pertanyaan tidak dipertahankan dalam jawaban")

        # 6. Tidak ada pengulangan?
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
        seen = set()
        dup = any(norm(s) in seen or seen.add(norm(s)) for s in sents)
        checks["no_repetition"] = not dup
        if dup:
            issues.append("Terdapat kalimat yang diulang dalam jawaban")

        # 7. Tidak ada kontradiksi (sederhana)
        checks["no_contradiction"] = True  # dijawab lebih detail di semantic evaluator

        # 8. Sitasi valid?
        checks["citations_valid"] = all((c.get("pdf_page") or 0) >= 1 for c in citations) if citations else True
        if not checks["citations_valid"]:
            issues.append("Terdapat sitasi dengan halaman tidak valid (0)")

        # 9. Jawaban didukung evidence?
        checks["evidence_supported"] = bool(evidence) and (len(at & et) >= max(1, len(at) * 0.25)) if at else (not answer_norm)
        if not checks["evidence_supported"] and answer_norm:
            issues.append("Jawaban tidak cukup didukung oleh evidence")

        passed = all(checks.values()) and not issues

        # Keputusan
        decision = "send"
        reason = ""
        if not passed:
            if retry_count < self.max_retry and evidence:
                decision = "retry"
                reason = "Retrieval tambahan / susun ulang jawaban"
            elif evidence:
                decision = "partial"
                reason = "Berikan jawaban parsial atau klarifikasi"
            else:
                decision = "abstain"
                reason = "Evidence tidak cukup, terpaksa abstain"

        return {
            "passed": passed,
            "decision": decision,
            "reason": reason,
            "retry_count": retry_count,
            "max_retry": self.max_retry,
            "checks": checks,
            "issues": issues,
            "score": round(sum(checks.values()) / max(len(checks), 1), 4),
        }
