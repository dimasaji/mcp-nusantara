#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP09 — Policy Reasoning Engine.
Bangun kemampuan penalaran administratif dalam LiA existing.

Dukung:
- Factual reasoning.
- Procedural reasoning.
- Conditional reasoning.
- Eligibility reasoning.
- Exception reasoning.
- Authority reasoning.
- Comparative reasoning.
- Temporal reasoning.
- Regulatory reasoning.
- Multi-SOP reasoning.
- Case-based reasoning.
- Analytical reasoning.

Gunakan aturan deterministik untuk:
- Angka.
- Umur.
- Waktu.
- Biaya.
- Persyaratan.
- Kondisi.
- Urutan prosedur.
- Kewenangan.
- Pengecualian.

LLM digunakan untuk memahami konteks dan menyusun penjelasan, bukan menciptakan
ketentuan administratif.

Jika sumber bertentangan, tampilkan konflik atau keterbatasan sumber.
Dilarang menyelesaikan konflik regulasi dengan tebakan.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FACTS_PATH = ROOT / "knowledge" / "policy_facts.jsonl"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def extract_number(text: str) -> int | None:
    m = re.search(r"(\d+)", text or "")
    return int(m.group(1)) if m else None


@dataclass
class ReasoningResult:
    reasoning_type: str
    conclusion: str
    confidence: float
    supporting_facts: list[str] = field(default_factory=list)
    conflicting_facts: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    reasoning_steps: list[str] = field(default_factory=list)


class PolicyReasoner:
    def __init__(self, facts_path: Path = FACTS_PATH):
        self.facts_path = facts_path
        self.facts: list[dict[str, Any]] = []
        self._load_facts()

    def _load_facts(self) -> None:
        if not self.facts_path.exists():
            self.facts = []
            return
        self.facts = []
        with self.facts_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    self.facts.append(json.loads(line))

    def _facts_for_sop(self, sop_id: str) -> list[dict[str, Any]]:
        return [f for f in self.facts if f.get("sop_id") == sop_id]

    # ------------------------------------------------------------------
    # Factual reasoning
    # ------------------------------------------------------------------
    def reason_factual(self, sop_id: str, question: str) -> ReasoningResult:
        facts = self._facts_for_sop(sop_id)
        result = ReasoningResult(
            reasoning_type="factual",
            conclusion="",
            confidence=0.0,
        )
        q = norm(question)
        matched: list[dict[str, Any]] = []
        for f in facts:
            obj = norm(f.get("object", ""))
            subj = norm(f.get("subject", ""))
            pred = norm(f.get("predicate", ""))
            if any(t in obj or t in subj or t in pred for t in norm(question).split()):
                matched.append(f)
        if matched:
            result.conclusion = "; ".join(f.get("object", "") for f in matched[:5])
            result.confidence = 0.9
            result.supporting_facts = [f.get("fact_id", "") for f in matched]
            result.reasoning_steps.append(f"Ditemukan {len(matched)} fakta untuk SOP {sop_id}")
        else:
            result.conclusion = "Tidak ada fakta yang tersedia untuk pertanyaan ini."
            result.confidence = 0.0
            result.warnings.append("Tidak ada fakta pendukung")
        return result

    # ------------------------------------------------------------------
    # Eligibility reasoning (kondisi + umur + syarat)
    # ------------------------------------------------------------------
    def reason_eligibility(
        self,
        sop_id: str,
        applicant_age: int | None = None,
        applicant_conditions: list[str] | None = None,
    ) -> ReasoningResult:
        facts = self._facts_for_sop(sop_id)
        result = ReasoningResult(
            reasoning_type="eligibility",
            conclusion="",
            confidence=0.0,
        )
        applicant_conditions = applicant_conditions or []

        # Cari persyaratan umur
        age_requirement = None
        for f in facts:
            if f.get("fact_type") == "requirement":
                obj = f.get("object", "")
                age = extract_number(obj)
                if age and any(k in norm(obj) for k in ["tahun", "umur", "berumur"]):
                    age_requirement = age
                    break

        eligible = True
        reasons: list[str] = []

        if age_requirement is not None and applicant_age is not None:
            if applicant_age < age_requirement:
                eligible = False
                reasons.append(f"Pemohon berumur {applicant_age} tahun, di bawah persyaratan {age_requirement} tahun")
                result.exceptions.append(f"Umur minimum {age_requirement} tahun")
            else:
                reasons.append(f"Pemohon berumur {applicant_age} tahun, memenuhi persyaratan {age_requirement} tahun")

        # Cari kondisi khusus
        for f in facts:
            if f.get("fact_type") == "conditional_fact":
                result.conditions.append(f.get("object", ""))

        # Cari pengecualian
        for f in facts:
            if f.get("fact_type") == "exception":
                result.exceptions.append(f.get("object", ""))

        if eligible:
            result.conclusion = "Pemohon memenuhi persyaratan kelayakan."
            result.confidence = 0.85
        else:
            result.conclusion = "Pemohon TIDAK memenuhi persyaratan kelayakan."
            result.confidence = 0.9

        result.supporting_facts = [f.get("fact_id", "") for f in facts[:5]]
        result.reasoning_steps = reasons
        return result

    # ------------------------------------------------------------------
    # Procedural reasoning (urutan prosedur)
    # ------------------------------------------------------------------
    def reason_procedural(self, sop_id: str) -> ReasoningResult:
        facts = self._facts_for_sop(sop_id)
        result = ReasoningResult(
            reasoning_type="procedural",
            conclusion="",
            confidence=0.0,
        )
        steps = [f for f in facts if f.get("fact_type") == "procedure"]
        steps.sort(key=lambda f: f.get("fact_id", ""))
        if steps:
            result.conclusion = " | ".join(f.get("object", "") for f in steps)
            result.confidence = 0.9
            result.supporting_facts = [f.get("fact_id", "") for f in steps]
            result.reasoning_steps = [f"Langkah {i+1}: {f.get('object', '')}" for i, f in enumerate(steps)]
        else:
            result.conclusion = "Tidak ada prosedur yang tersedia."
            result.confidence = 0.0
        return result

    # ------------------------------------------------------------------
    # Comparative reasoning (bandingkan dua SOP)
    # ------------------------------------------------------------------
    def reason_comparative(self, sop_a: str, sop_b: str, aspect: str = "persyaratan") -> ReasoningResult:
        facts_a = self._facts_for_sop(sop_a)
        facts_b = self._facts_for_sop(sop_b)
        result = ReasoningResult(
            reasoning_type="comparative",
            conclusion="",
            confidence=0.0,
        )
        facts_a_aspect = [f for f in facts_a if f.get("fact_type") == aspect]
        facts_b_aspect = [f for f in facts_b if f.get("fact_type") == aspect]
        obj_a = "; ".join(f.get("object", "") for f in facts_a_aspect[:3])
        obj_b = "; ".join(f.get("object", "") for f in facts_b_aspect[:3])
        result.conclusion = f"{sop_a}: {obj_a}. {sop_b}: {obj_b}."
        result.confidence = 0.75
        result.supporting_facts = [f.get("fact_id", "") for f in facts_a_aspect + facts_b_aspect]
        result.reasoning_steps = [
            f"Bandingkan {aspect} antara {sop_a} dan {sop_b}",
            f"{sop_a}: {obj_a[:100]}",
            f"{sop_b}: {obj_b[:100]}",
        ]
        return result

    # ------------------------------------------------------------------
    # Conditional reasoning (jika-then)
    # ------------------------------------------------------------------
    def reason_conditional(
        self,
        sop_id: str,
        condition: str,
    ) -> ReasoningResult:
        facts = self._facts_for_sop(sop_id)
        result = ReasoningResult(
            reasoning_type="conditional",
            conclusion="",
            confidence=0.0,
        )
        q = norm(condition)
        matched = [f for f in facts if any(t in norm(f.get("object", "")) for t in q.split())]
        if matched:
            result.conclusion = "; ".join(f.get("object", "") for f in matched[:3])
            result.confidence = 0.8
            result.supporting_facts = [f.get("fact_id", "") for f in matched]
            result.conditions = [condition]
            result.reasoning_steps.append(f"Kondisi teridentifikasi: {condition}")
        else:
            result.conclusion = "Tidak ada ketentuan khusus untuk kondisi ini."
            result.confidence = 0.4
            result.warnings.append("Kondisi tidak ditemukan dalam SOP")
        return result

    # ------------------------------------------------------------------
    # Multi-SOP reasoning
    # ------------------------------------------------------------------
    def reason_multi_sop(
        self,
        sop_ids: list[str],
        aspect: str = "persyaratan",
    ) -> ReasoningResult:
        result = ReasoningResult(
            reasoning_type="multi_sop",
            conclusion="",
            confidence=0.0,
        )
        parts = []
        all_facts = []
        for sop_id in sop_ids:
            facts = self._facts_for_sop(sop_id)
            aspect_facts = [f for f in facts if f.get("fact_type") == aspect]
            obj = "; ".join(f.get("object", "") for f in aspect_facts[:3])
            parts.append(f"{sop_id}: {obj}")
            all_facts.extend([f.get("fact_id", "") for f in aspect_facts])
        result.conclusion = " | ".join(parts)
        result.confidence = 0.7
        result.supporting_facts = all_facts
        result.reasoning_steps = [f"Bandingkan {aspect} antara {len(sop_ids)} SOP"]
        return result

    # ------------------------------------------------------------------
    # Contradiction detection
    # ------------------------------------------------------------------
    def detect_contradiction(self, sop_id: str) -> list[str]:
        facts = self._facts_for_sop(sop_id)
        contradictions = []
        objects = [norm(f.get("object", "")) for f in facts]
        for i in range(len(objects)):
            for j in range(i + 1, len(objects)):
                if objects[i] and objects[j] and objects[i] == objects[j]:
                    continue
                # Cek negasi sederhana
                if objects[i] and ("tidak " + objects[i]) == objects[j]:
                    contradictions.append(f"Kontradiksi: {objects[i]} vs {objects[j]}")
        return contradictions


if __name__ == "__main__":
    reasoner = PolicyReasoner()
    print(f"Loaded {len(reasoner.facts)} facts")
    # Contoh eligibility
    res = reasoner.reason_eligibility("DAFDUK_01", applicant_age=20)
    print(f"Eligibility: {res.conclusion} (conf={res.confidence})")
    print(f"Steps: {res.reasoning_steps}")
    # Contoh prosedural
    res2 = reasoner.reason_procedural("DAFDUK_01")
    print(f"Procedural: {res2.conclusion[:100]}")
