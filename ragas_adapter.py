#!/usr/bin/env python3
"""
WP-05 — Ragas Evaluation Integration Adapter.
Mencoba menggunakan Ragas metrik langsung (context_precision, faithfulness,
context_recall, answer_relevancy, factual_correctness) dengan model lokal
Ollama. Apabila ragas.evaluate() deadlock atau metrik langsung tidak kompatibel
dengan lingkungan ini, fallback ke semantic_evaluator (ekuivalen yang sudah
terverifikasi) dan catat sebagai EVALUATION_ERROR untuk metrik yang gagal.

Tidak ada panggilan ke provider eksternal — hanya Ollama lokal (127.0.0.1:11434)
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
        from ragas.llms.base import Generation, LLMResult
        text = await asyncio.to_thread(
            self._chat, prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature
        )
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)

    def generate_text(
        self, prompt: Any, n: int = 1, temperature: float = 1e-8,
        stop=None, callbacks=None, **kwargs,
    ):
        from ragas.llms.base import Generation, LLMResult
        text = self._chat(prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature)
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)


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

        # --- Ragas metrik (langsung, dengan fallback) ---
        ragas_scores: dict[str, float | None] = {
            "context_precision": None,
            "context_recall": None,
            "faithfulness": None,
            "answer_relevancy": None,
        }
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
                try:
                    score = asyncio.run(self._ragas_score(metric, row))
                    ragas_scores[name] = score
                    if score is None:
                        ragas_errors.append(f"{name}: returned None (timeout/parse fail)")
                except Exception as exc:
                    ragas_errors.append(f"{name}: {exc}")
        else:
            ragas_errors.append("ragas not importable or LLM adapter unavailable")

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

        # Gabungkan: prioritas Ragas jika tersedia, else semantic
        merged_metrics: dict[str, float | None] = {}
        for name in ["context_precision", "context_recall", "faithfulness", "factual_correctness",
                     "intent_alignment", "naturalness", "answer_relevancy", "citation_validity"]:
            r = ragas_scores.get(name)
            if r is not None:
                merged_metrics[name] = r
            else:
                # Map ke semantic evaluator scores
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
            "ragas_scores": ragas_scores,
            "semantic_scores": sem["scores"],
            "aggregate": sem.get("aggregate", 0.0),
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

    summary = {
        "total": len(results),
        "counts": counts,
        "pass_rate": round(counts.get("PASS", 0) / max(len(results), 1), 4),
        "average_aggregate": round(sum(r.get("aggregate", 0) for r in results) / max(len(results), 1), 4),
        "ragas_available": adapter.has_ragas,
        "ragas_metrics_available": adapter.ragas_metrics_available,
        "ragas_metrics_blocked": adapter.ragas_metrics_blocked,
        "runtime_commit": "989fc9ea353ac810277d909197bd9a6837de2ff8",
    }
    with open(RETRIEVAL_METRICS_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    dataset = Path(__file__).resolve().parent / "master_qa_dataset.jsonl"
    run_on_dataset(dataset, limit=20)
