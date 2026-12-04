#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP10 — Public Policy Analysis Intelligence.
LiA harus mampu memberikan analisis kebijakan publik berbasis SOP.

Dukung:
- Analisis alur pelayanan.
- Analisis titik hambatan.
- Analisis risiko administratif.
- Analisis pembagian kewenangan.
- Analisis ketergantungan proses.
- Analisis kepatuhan prosedural.
- Analisis potensi efisiensi.
- Perbandingan pelayanan.

Pisahkan secara eksplisit:
FACT
INFERENCE
RECOMMENDATION
UNKNOWN

Contoh:
Fakta: SOP menetapkan tahapan verifikasi.
Analisis: Tahapan verifikasi dapat menjadi titik ketergantungan proses.
Rekomendasi: Evaluasi waktu tunggu pada tahapan tersebut menggunakan data operasional.

Jangan mengklaim hambatan nyata tanpa data operasional.
Jangan menyimpulkan kepatuhan hukum hanya berdasarkan SOP jika regulasi terkait belum tersedia.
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


@dataclass
class AnalysisResult:
    analysis_type: str
    facts: list[str] = field(default_factory=list)
    inferences: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    confidence: float = 0.0


class PolicyAnalyzer:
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

    def analyze_service_flow(self, sop_id: str) -> AnalysisResult:
        """Analisis alur pelayanan (tahapan prosedur)."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="service_flow")
        procedure_facts = [f for f in facts if f.get("fact_type") == "procedure"]
        if procedure_facts:
            result.facts = [f.get("object", "") for f in procedure_facts]
            result.inferences.append(
                "Tahapan prosedur terdiri dari " + str(len(procedure_facts)) + " langkah"
            )
            result.recommendations.append(
                "Evaluasi waktu tunggu pada setiap tahapan menggunakan data operasional"
            )
            result.confidence = 0.8
        else:
            result.unknowns.append("Tidak ada informasi prosedur untuk SOP ini")
            result.confidence = 0.0
        return result

    def analyze_bottleneck(self, sop_id: str) -> AnalysisResult:
        """Analisis titik hambatan (hanya inferensi, tidak klaim nyata)."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="bottleneck")
        procedure_facts = [f for f in facts if f.get("fact_type") == "procedure"]
        if procedure_facts:
            result.facts = [f.get("object", "") for f in procedure_facts]
            result.inferences.append(
                "Setiap tahapan verifikasi dan pencatatan dapat menjadi titik ketergantungan proses"
            )
            result.recommendations.append(
                "Perlu data operasional waktu tunggu nyata untuk mengonfirmasi hambatan"
            )
            result.unknowns.append("Waktu tunggu nyata per tahapan belum tersedia dalam SOP")
            result.confidence = 0.6
        else:
            result.unknowns.append("Tidak ada informasi prosedur untuk analisis hambatan")
            result.confidence = 0.0
        return result

    def analyze_authority(self, sop_id: str) -> AnalysisResult:
        """Analisis pembagian kewenangan."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="authority")
        actor_facts = [f for f in facts if f.get("fact_type") == "authority"]
        if actor_facts:
            result.facts = [f.get("object", "") for f in actor_facts]
            result.inferences.append(
                "Pembagian kewenangan terdapat pada pelaksana yang berbeda-beda"
            )
            result.recommendations.append(
                "Pastikan SOP menentukan batas kewenangan setiap pelaksana secara jelas"
            )
            result.confidence = 0.75
        else:
            result.unknowns.append("Informasi pelaksana/kewenangan tidak tersedia")
            result.confidence = 0.0
        return result

    def analyze_dependency(self, sop_id: str) -> AnalysisResult:
        """Analisis ketergantungan proses."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="dependency")
        cond_facts = [f for f in facts if f.get("fact_type") == "conditional_fact"]
        exc_facts = [f for f in facts if f.get("fact_type") == "exception"]
        if cond_facts or exc_facts:
            result.facts = [f.get("object", "") for f in cond_facts + exc_facts]
            result.inferences.append(
                "Proses memiliki ketergantungan pada kondisi khusus dan pengecualian"
            )
            result.recommendations.append(
                "Dokumentasikan alur alternatif untuk setiap kondisi khusus"
            )
            result.confidence = 0.7
        else:
            result.unknowns.append("Informasi kondisi khusus dan pengecualian tidak tersedia")
            result.confidence = 0.0
        return result

    def analyze_compliance(self, sop_id: str) -> AnalysisResult:
        """Analisis kepatuhan prosedural."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="compliance")
        legal_facts = [f for f in facts if f.get("fact_type") == "legal_fact"]
        req_facts = [f for f in facts if f.get("fact_type") == "requirement"]
        if legal_facts:
            result.facts = [f.get("object", "") for f in legal_facts]
            result.inferences.append(
                "SOP memiliki dasar hukum yang dapat digunakan untuk kepatuhan prosedural"
            )
            result.recommendations.append(
                "Verifikasi kepatuhan secara berkala terhadap peraturan terkini"
            )
            result.confidence = 0.8
        else:
            result.unknowns.append("Dasar hukum tidak tersedia dalam SOP")
            result.confidence = 0.0
        if req_facts:
            result.inferences.append(
                "Persyaratan pemohon dapat digunakan sebagai acuan kepatuhan administrasi"
            )
        return result

    def analyze_efficiency(self, sop_id: str) -> AnalysisResult:
        """Analisis potensi efisiensi (hanya inferensi)."""
        facts = self._facts_for_sop(sop_id)
        result = AnalysisResult(analysis_type="efficiency")
        waktu_facts = [f for f in facts if f.get("fact_type") == "completion_time"]
        if waktu_facts:
            result.facts = [f.get("object", "") for f in waktu_facts]
            result.inferences.append(
                "Waktu penyelesaian dapat menjadi indikator efisiensi pelayanan"
            )
            result.recommendations.append(
                "Bandingkan waktu target dengan waktu nyata melalui data operasional"
            )
            result.unknowns.append("Data operasional waktu nyata belum tersedia dalam SOP")
            result.confidence = 0.6
        else:
            result.unknowns.append("Informasi waktu penyelesaian tidak tersedia")
            result.confidence = 0.0
        return result

    def compare_services(self, sop_a: str, sop_b: str) -> AnalysisResult:
        """Perbandingan pelayanan antara dua SOP."""
        facts_a = self._facts_for_sop(sop_a)
        facts_b = self._facts_for_sop(sop_b)
        result = AnalysisResult(analysis_type="comparison")
        req_a = [f.get("object", "") for f in facts_a if f.get("fact_type") == "requirement"]
        req_b = [f.get("object", "") for f in facts_b if f.get("fact_type") == "requirement"]
        result.facts = req_a + req_b
        result.inferences.append(
            f"{sop_a} dan {sop_b} memiliki persyaratan yang dapat dibandingkan"
        )
        result.recommendations.append(
            "Identifikasi persyaratan yang dapat disederhanakan atau disatukan"
        )
        result.confidence = 0.7
        return result

    def fact_inference_recommendation(self, sop_id: str) -> dict[str, Any]:
        """Kembalikan FACT / INFERENCE / RECOMMENDATION / UNKNOWN secara terpisah."""
        flow = self.analyze_service_flow(sop_id)
        bottleneck = self.analyze_bottleneck(sop_id)
        authority = self.analyze_authority(sop_id)
        return {
            "sop_id": sop_id,
            "FACT": flow.facts,
            "INFERENCE": flow.inferences + bottleneck.inferences + authority.inferences,
            "RECOMMENDATION": flow.recommendations + bottleneck.recommendations + authority.recommendations,
            "UNKNOWN": flow.unknowns + bottleneck.unknowns + authority.unknowns,
        }


if __name__ == "__main__":
    analyzer = PolicyAnalyzer()
    res = analyzer.fact_inference_recommendation("DAFDUK_01")
    print(json.dumps(res, ensure_ascii=False, indent=2)[:1000])
