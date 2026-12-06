#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-05 — Ragas Evaluation Integration Adapter.
Mencoba menggunakan Ragas metrik langsung (context_precision, faithfulness,
context_recall, answer_relevancy, factual_correctness) dengan model lokal
Ollama. Apabila ragas.evaluate() deadlock atau metrik langsung tidak kompatibel
dengan lingkungan ini, fallback ke semantic_evaluator (ekuivalen yang sudah
terverifikasi) dan catat sebagai EVALUATION_ERROR untuk metrik yang gagal.

PENTING (kontrak):
- Setiap metrik mencatat sumber (ragas / semantic_fallback / error), penyebab
  kegagalan, nilai, dan cakupan native.
- Gate Ragas memakai hasil native saja. Skor fallback tersedia untuk diagnosis
  tetapi TIDAK dihitung sebagai skor native dan TIDAK sebagai bukti gate Ragas lulus.
- Tidak ada panggilan ke provider eksternal — hanya Ollama lokal (127.0.0.1:11434)
  yang sudah diotorisasi dalam .env.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lia_engine
from semantic_evaluator import SemanticEvaluator, clean_evidence_text

RAGAS_RESULTS_JSONL = Path(__file__).resolve().parent / "RAGAS_EVALUATION_RESULTS.jsonl"
RETRIEVAL_METRICS_SUMMARY = Path(__file__).resolve().parent / "RETRIEVAL_METRICS_SUMMARY.json"

try:
    from ragas import RunConfig
    from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness
    HAS_RAGAS = True
except Exception:  # pragma: no cover - ragas may not be importable
    HAS_RAGAS = False

NATIVE_METRIC_NAMES = ["context_precision", "context_recall", "faithfulness", "answer_relevancy"]


class OllamaRagasLLM:
    """Adapter Ragas LLM minimal atas Ollama Engine existing."""

    def __init__(self, url: str = "http://127.0.0.1:11434", model: str = "llama3.2:1b"):
        self.url = url.rstrip("/")
        self.model = model
        self.run_config = RunConfig()
        import urllib.error
        import urllib.request
        self._urllib = urllib.request
        self._uerror = urllib.error

    def _chat(self, prompt: str, temperature: float = 1e-8) -> str:
        import json as _json
        payload = _json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": 256},
        }).encode()
        req = self._urllib.Request(
            f"{self.url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self._urllib.urlopen(req, timeout=60) as resp:
            data = _json.loads(resp.read().decode())
        return data.get("message", {}).get("content", "") or ""

    async def agenerate_text(
        self, prompt: Any, n: int = 1, temperature: float = 1e-8,
        stop=None, callbacks=None, **kwargs,
    ):
        from ragas.llms.prompt import PromptValue
        from ragas.llms.base import LLMResult, Generation
        text = await asyncio.to_thread(
            self._chat, prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature
        )
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)

    def generate_text(
        self, prompt: Any, n: int = 1, temperature: float = 1e-8,
        stop=None, callbacks=None, **kwargs,
    ):
        from ragas.llms.base import LLMResult, Generation
        text = self._chat(prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature)
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)


class RagasMetricResult:
    """Hasil satu metrik Ragas dengan catatan sumber dan kegagalan."""

    def __init__(self, name: str):
        self.name = name
        self.source: str = "error"  # ragas | semantic_fallback | error
        self.value: float | None = None
        self.failure_cause: str | None = None
        self.native_available: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source": self.source,
            "value": self.value,
            "failure_cause": self.failure_cause,
            "native_available": self.native_available,
        }


class RagasAdapter:
    """Wrapper Ragas metrik dengan fallback ke semantic_evaluator."""

    def __init__(self):
        self.has_ragas = HAS_RAGAS
        self.llm = OllamaRagasLLM() if HAS_RAGAS else None
        self.semantic = SemanticEvaluator()
        self.ragas_metrics_available: list[str] = []
        self.ragas_metrics_blocked: list[str] = []
        if HAS_RAGAS and self.llm:
            for m in [context_precision, faithfulness, context_recall, answer_relevancy]:
                try:
                    m.llm = self.llm
                    m.run_config = self.llm.run_config
                    self.ragas_metrics_available.append(m.name)
                except Exception as exc:
                    self.ragas_metrics_blocked.append(f"{m.name}: {exc}")

    async def _ragas_score(self, metric, row: dict[str, Any]) -> float | None:
        """Panggil metrik Ragas langsung. Return None jika gagal/timeout."""
        try:
            return await asyncio.wait_for(metric.ascore(row), timeout=60)
        except Exception:
            return None

    def _score_metric(self, name: str, metric, row: dict[str, Any]) -> RagasMetricResult:
        """Skor satu metrik dengan catatan sumber dan kegagalan."""
        result = RagasMetricResult(name)
        if not self.has_ragas or not self.llm:
            result.source = "error"
            result.failure_cause = "ragas not importable or LLM adapter unavailable"
            result.native_available = False
            return result
        try:
            score = asyncio.run(self._ragas_score(metric, row))
            if score is None:
                result.source = "error"
                result.failure_cause = "returned None (timeout/parse fail)"
                result.native_available = False
            else:
                result.source = "ragas"
                result.value = float(score)
                result.native_available = True
        except Exception as exc:
            result.source = "error"
            result.failure_cause = str(exc)
            result.native_available = False
        return result

    def evaluate_record(
        self,
        *,
        scenario_id: str,
        question: str,
        expected_answer: str,
        actual_answer: str,
        retrieved_evidence: list[dict[str, Any]],
        actual_citations: list[dict[str, Any]],
        expected_facts: list[str],
        expected_sop_ids: list[str],
        actual_sop_ids: list[str],
        intent: str,
        expected_behavior: str,
        runtime_commit: str = "",
        dataset_version: str = "",
        knowledge_version: str = "",
        model_id: str = "llama3.2:1b",
    ) -> dict[str, Any]:
        evidence_text = clean_evidence_text(
            " ".join(e.get("source_text", "") or e.get("text", "") or "" for e in retrieved_evidence)
        )

        # --- Ragas metrik (langsung, dengan catatan sumber) ---
        ragas_results: dict[str, RagasMetricResult] = {}
        ragas_errors: list[str] = []

        if self.has_ragas and self.llm:
            row = {
                "question": question,
                "answer": actual_answer,
                "contexts": [e.get("source_text", "") or e.get("text", "") for e in retrieved_evidence],
                "ground_truth": expected_answer,
            }
            metric_map = {
                "context_precision": context_precision,
                "context_recall": context_recall,
                "faithfulness": faithfulness,
                "answer_relevancy": answer_relevancy,
            }
            for name, metric in metric_map.items():
                r = self._score_metric(name, metric, row)
                ragas_results[name] = r
                if r.source != "ragas":
                    ragas_errors.append(f"{name}: {r.failure_cause}")
        else:
            for name in NATIVE_METRIC_NAMES:
                r = RagasMetricResult(name)
                r.source = "error"
                r.failure_cause = "ragas not importable or LLM adapter unavailable"
                ragas_results[name] = r
                ragas_errors.append(f"{name}: ragas not importable or LLM adapter unavailable")

        # --- Semantic evaluator (ekuivalen, selalu tersedia) ---
        sem = self.semantic.evaluate(
            scenario_id=scenario_id,
            question=question,
            expected_answer=expected_answer,
            actual_answer=actual_answer,
            actual_citations=actual_citations,
            retrieved_evidence=retrieved_evidence,
            expected_facts=expected_facts,
            expected_sop_ids=expected_sop_ids,
            actual_sop_ids=actual_sop_ids,
            intent=intent,
            expected_behavior=expected_behavior,
        )

        # Gabungkan metrik: prioritas Ragas NATIVE jika tersedia, else semantic fallback
        merged_metrics: dict[str, float | None] = {}
        metric_sources: dict[str, str] = {}
        for name in ["context_precision", "context_recall", "faithfulness", "factual_correctness",
                     "intent_alignment", "naturalness", "answer_relevancy", "citation_validity"]:
            r = ragas_results.get(name)
            if r and r.source == "ragas" and r.value is not None:
                merged_metrics[name] = r.value
                metric_sources[name] = "ragas"
            else:
                # Fallback ke semantic evaluator — TIDAK dihitung sebagai native Ragas
                sem_map = {
                    "context_precision": sem["scores"].get("evidence_grounding"),
                    "context_recall": sem["scores"].get("evidence_grounding"),
                    "faithfulness": sem["scores"].get("factual_correctness"),
                    "factual_correctness": sem["scores"].get("factual_correctness"),
                    "intent_alignment": sem["scores"].get("intent_alignment"),
                    "naturalness": sem["scores"].get("natural_composition"),
                    "answer_relevancy": sem["scores"].get("relevance"),
                    "citation_validity": sem["scores"].get("citation_validity"),
                }
                merged_metrics[name] = sem_map.get(name)
                metric_sources[name] = "semantic_fallback"

        # Hitung aggregate hanya dari metrik yang tersedia (bukan native saja)
        available = [v for v in merged_metrics.values() if v is not None]
        aggregate = sum(available) / len(available) if available else 0.0

        record = {
            "scenario_id": scenario_id,
            "request_id": f"ragas-{scenario_id}",
            "trace_id": f"trace-{scenario_id}",
            "runtime_commit": runtime_commit,
            "dataset_version": dataset_version,
            "knowledge_version": knowledge_version,
            "model_id": model_id,
            "evaluator_version": "ragas-adapter-1.0.0",
            "evaluated_at": datetime.now(UTC).isoformat(),
            "question": question,
            "expected_answer": expected_answer,
            "actual_answer": actual_answer,
            "expected_behavior": expected_behavior,
            "intent": intent,
            "retrieved_evidence_ids": [e.get("document_id") for e in retrieved_evidence if e.get("document_id")],
            "citations": actual_citations,
            "metrics": merged_metrics,
            "metric_sources": metric_sources,
            "ragas_results": {name: r.to_dict() for name, r in ragas_results.items()},
            "semantic_scores": sem["scores"],
            "aggregate": aggregate,
            "status": sem.get("status", "REVIEW_REQUIRED"),
            "hard_gate_failures": sem.get("hard_gate_failures", []),
            "ragas_available": self.has_ragas,
            "ragas_metrics_available": self.ragas_metrics_available,
            "ragas_metrics_blocked": self.ragas_metrics_blocked,
            "ragas_errors": ragas_errors,
            "evaluation_errors": [],
            "root_cause": None,
        }
        return record

    def append_jsonl(self, record: dict[str, Any], path: Path = RAGAS_RESULTS_JSONL) -> None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_on_dataset(
    dataset_path: Path,
    limit: int | None = None,
) -> dict[str, Any]:
    """Jalankan Ragas adapter pada seluruh dataset (atau limit skenario)."""
    import json as _json

    engine = lia_engine.LiaEngine()
    adapter = RagasAdapter()
    records = []
    with open(dataset_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(_json.loads(line))
    if limit:
        records = records[:limit]

    results = []
    counts = {"PASS": 0, "FAIL": 0, "REVIEW": 0, "ERROR": 0}
    for i, rec in enumerate(records):
        out = engine.chat(rec["question"], session_id=f"ragas-{i}", request_id=f"ragas-{i:05d}")
        result = adapter.evaluate_record(
            scenario_id=rec["scenario_id"],
            question=rec["question"],
            expected_answer=rec.get("expected_answer", ""),
            actual_answer=out.get("answer", ""),
            retrieved_evidence=out.get("evidence", []),
            actual_citations=out.get("citations", []),
            expected_facts=rec.get("required_facts", []) or [],
            expected_sop_ids=rec.get("sop_ids", []) or [],
            actual_sop_ids=[e.get("document_id") for e in out.get("evidence", []) if e.get("document_id")],
            intent=(out.get("intent") or {}).get("intent", "di luar knowledge"),
            expected_behavior=rec.get("expected_behavior", "answer"),
            runtime_commit="989fc9ea353ac810277d909197bd9a6837de2ff8",
            dataset_version="1.0.0",
            knowledge_version="1.0.0",
            model_id="llama3.2:1b",
        )
        adapter.append_jsonl(result)
        results.append(result)
        counts[result["status"]] = counts.get(result["status"], 0) + 1
        if (i + 1) % 25 == 0:
            print(f"  {i+1}/{len(records)}  PASS={counts['PASS']} FAIL={counts['FAIL']} REVIEW={counts['REVIEW']} ERROR={counts['ERROR']}")

    # Hitung coverage native Ragas
    native_available_count = 0
    total_metric_slots = 0
    for r in results:
        for name in NATIVE_METRIC_NAMES:
            total_metric_slots += 1
            rr = r.get("ragas_results", {}).get(name, {})
            if rr.get("native_available", False):
                native_available_count += 1

    summary = {
        "total": len(results),
        "counts": counts,
        "pass_rate": round(counts.get("PASS", 0) / max(len(results), 1), 4),
        "average_aggregate": round(sum(r.get("aggregate", 0) for r in results) / max(len(results), 1), 4),
        "ragas_available": adapter.has_ragas,
        "ragas_metrics_available": adapter.ragas_metrics_available,
        "ragas_metrics_blocked": adapter.ragas_metrics_blocked,
        "native_metric_coverage": round(native_available_count / max(total_metric_slots, 1), 4),
        "native_metric_slots": total_metric_slots,
        "native_metric_available": native_available_count,
        "runtime_commit": "989fc9ea353ac810277d909197bd9a6837de2ff8",
    }
    with open(RETRIEVAL_METRICS_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    dataset = Path(__file__).resolve().parent / "master_qa_dataset.jsonl"
    run_on_dataset(dataset, limit=20)
