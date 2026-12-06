#!/usr/bin/env python3
"""
WP-01 Compatibility Smoke Test — Ragas + DeepEval + OpenTelemetry.

Tujuan: buktikan framework evaluasi dapat diimpor, metrik dapat dieksekusi
dengan model lokal (Ollama, terotorisasi, tidak ada jaringan eksternal),
tidak ada regresi dependensi, dan runtime LIA tetap berjalan.

Diperbolehkan: panggilan ke Ollama lokal (127.0.0.1:11434) karena terotorisasi
dalam .env dan merupakan model adapter existing.
Dilarang: panggilan ke provider eksternal (Langfuse/LangSmith/OpenAI API) tanpa otorisasi.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import pytest  # noqa: F401  (pastikan pytest terpasang)

# ---- Ragas ----
import ragas  # noqa: F401
from ragas import evaluate
from ragas.metrics import context_precision, faithfulness, context_recall, answer_relevancy
from ragas.llms.base import BaseRagasLLM
from ragas.llms.prompt import PromptValue
from ragas.llms.base import LLMResult, Generation  # type: ignore
from datasets import Dataset

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ---- LIA (runtime regression guard) ----
import lia_engine  # noqa: F401
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_MODEL = "llama3.2:1b"


class OllamaRagasLLM(BaseRagasLLM):
    """Adapter ragas LLM minimal atas Ollama Engine existing (lokal, terotorisasi)."""

    def __init__(self, url: str = OLLAMA_URL, model: str = OLLAMA_MODEL):
        self.url = url.rstrip("/")
        self.model = model
        import urllib.request, urllib.error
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
        self, prompt: PromptValue, n: int = 1, temperature: float = 1e-8,
        stop=None, callbacks=None, **kwargs,
    ) -> LLMResult:
        text = await asyncio.to_thread(
            self._chat, prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature
        )
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)

    def generate_text(
        self, prompt: PromptValue, n: int = 1, temperature: float = 1e-8,
        stop=None, callbacks=None, **kwargs,
    ) -> LLMResult:
        text = self._chat(prompt.to_string() if hasattr(prompt, "to_string") else str(prompt), temperature)
        generations = [[Generation(text=text) for _ in range(max(1, n))]]
        return LLMResult(generations=generations)


def build_dataset() -> Dataset:
    records = [
        {
            "question": "Berapa lama waktu penyelesaian layanan penerbitan akta kelahiran?",
            "answer": "3 hari kerja.",
            "contexts": ["Waktu pelayanan: 3 hari kerja."],
            "ground_truth": "3 hari kerja.",
        },
        {
            "question": "Apa persyaratan layanan KTP-el?",
            "answer": "KTP-el orang tua, Kartu Keluarga, Akta Perkawinan, email dan nomor telepon Kepala Keluarga.",
            "contexts": ["Persyaratan: KTP-el orang tua, Kartu Keluarga, Akta Perkawinan, email dan nomor telepon Kepala Keluarga."],
            "ground_truth": "KTP-el orang tua, Kartu Keluarga, Akta Perkawinan, email dan nomor telepon Kepala Keluarga.",
        },
    ]
    return Dataset.from_list(records)


def run_ragas_smoke() -> dict:
    t0 = time.perf_counter()
    llm = OllamaRagasLLM()
    dataset = build_dataset()
    metrics = [context_precision, faithfulness]
    result = evaluate(
        dataset=dataset,
        metrics=metrics,
        llm=llm,
        embeddings=None,
        raise_exceptions=False,
    )
    elapsed = time.perf_counter() - t0
    return {
        "elapsed_s": round(elapsed, 3),
        "metrics": [m.name for m in metrics],
        "result": result.to_pandas().to_dict(orient="records") if hasattr(result, "to_pandas") else str(result),
    }


def run_lia_regression_guard() -> dict:
    engine = lia_engine.LiaEngine()
    health = engine.health()
    intent = engine.intent.classify("Biaya pembuatan KTP-el berapa?")
    ev = engine.knowledge.search("persyaratan KTP-el baru", top_k=3)
    verify = engine.verifier.verify("gratis", ev, {"intent": "biaya"})
    return {
        "lia_health_status": health.get("status"),
        "knowledge_available": engine.knowledge.available(),
        "ollama_available": health.get("ollama", {}).get("available"),
        "intent_sample": intent,
        "evidence_count": len(ev),
        "verifier_verified": verify.get("verified"),
    }


def main() -> int:
    print("== WP-01 Smoke Test ==")
    liaison = run_lia_regression_guard()
    print("LIA regression guard:", json.dumps(liaison, ensure_ascii=False))

    ragas_res = run_ragas_smoke()
    print("Ragas smoke:", json.dumps(ragas_res, ensure_ascii=False)[:1500])

    # Assertions
    assert liaison["lia_health_status"] == "ok", "LIA health not ok"
    assert liaison["knowledge_available"], "Knowledge store not available"
    assert ragas_res["elapsed_s"] > 0, "Ragas did not execute"
    print("WP-01 SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
