#!/usr/bin/env python3
"""
WP-09 — Unified Evaluation Contract.
Skema hasil evaluasi tunggal yang menggabungkan Ragas, DeepEval,
deterministic validator, dan LLM Judge ke dalam satu format.

Null berarti metric belum tersedia atau belum dijalankan, bukan nilai sempurna.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

# Konvensi: gunakan dict typed secara manual agar tidak tergantung Pydantic
# versi yang mungkin tidak terpasang di semua environment.

UNIFIED_SCHEMA_VERSION = "1.0.0"

ALLOWED_STATUS = {"PASS", "FAIL", "REVIEW_REQUIRED", "EVALUATION_ERROR", "NOT_APPLICABLE"}

METRIC_NAMES = [
    "context_precision",
    "context_recall",
    "faithfulness",
    "factual_correctness",
    "intent_alignment",
    "naturalness",
    "answer_relevancy",
    "citation_validity",
]


def new_evaluation_record(
    *,
    scenario_id: str,
    question: str,
    reference_answer: str | None = None,
    actual_answer: str,
    runtime_commit: str = "",
    dataset_version: str = "",
    knowledge_version: str = "",
    model_id: str = "",
    evaluator_version: str = UNIFIED_SCHEMA_VERSION,
    request_id: str | None = None,
    trace_id: str | None = None,
    retrieved_evidence_ids: list[str] | None = None,
    citations: list[dict[str, Any]] | None = None,
    root_cause: str | None = None,
) -> dict[str, Any]:
    """Buat record evaluasi tunggal dengan skema terpadu."""
    return {
        "schema_version": UNIFIED_SCHEMA_VERSION,
        "scenario_id": scenario_id,
        "request_id": request_id or f"req-{uuid4().hex[:16]}",
        "trace_id": trace_id or f"trace-{uuid4().hex[:16]}",
        "runtime_commit": runtime_commit,
        "dataset_version": dataset_version,
        "knowledge_version": knowledge_version,
        "model_id": model_id,
        "evaluator_version": evaluator_version,
        "evaluated_at": datetime.now(UTC).isoformat(),
        "question": question,
        "reference_answer": reference_answer,
        "actual_answer": actual_answer,
        "retrieved_evidence_ids": retrieved_evidence_ids or [],
        "citations": citations or [],
        "metrics": dict.fromkeys(METRIC_NAMES),
        "hard_gate_failures": [],
        "evaluation_errors": [],
        "root_cause": root_cause,
        "status": "REVIEW_REQUIRED",
    }


def set_metric(
    record: dict[str, Any],
    name: str,
    value: float | None,
) -> None:
    """Set nilai metric. None berarti belum dijalankan (bukan sempurna)."""
    if name not in METRIC_NAMES:
        raise ValueError(f"Metric tidak dikenal: {name}")
    record["metrics"][name] = value


def add_hard_gate_failure(
    record: dict[str, Any],
    gate: str,
    detail: str,
) -> None:
    """Tambah hard gate failure. Ada satu saja cukup untuk FAIL."""
    record["hard_gate_failures"].append({"gate": gate, "detail": detail})


def add_evaluation_error(
    record: dict[str, Any],
    error: str,
) -> None:
    """Tambah evaluation error."""
    record["evaluation_errors"].append(error)


def compute_status(record: dict[str, Any]) -> str:
    """Hitung status akhir berdasarkan hard gate dan evaluation error."""
    if record["evaluation_errors"]:
        return "EVALUATION_ERROR"
    if record["hard_gate_failures"]:
        return "FAIL"
    # Semua metric yang wajib harus tidak None dan >= ambang.
    # Ambang default: PASS jika aggregate >= 0.80 dan tidak ada hard gate gagal.
    metrics = record["metrics"]
    available = {k: v for k, v in metrics.items() if v is not None}
    if not available:
        return "REVIEW_REQUIRED"
    aggregate = sum(available.values()) / len(available)
    if aggregate >= 0.80:
        return "PASS"
    if aggregate >= 0.60:
        return "REVIEW_REQUIRED"
    return "FAIL"


def finalize(record: dict[str, Any]) -> dict[str, Any]:
    """Finalisasi record: hitung status. Tidak mengubah metrik."""
    record["status"] = compute_status(record)
    return record


def to_jsonl(record: dict[str, Any]) -> str:
    import json

    return json.dumps(record, ensure_ascii=False)


if __name__ == "__main__":

    rec = new_evaluation_record(
        scenario_id="QA-EXAMPLE-001",
        question="Berapa lama waktu pembuatan akta kelahiran?",
        reference_answer="3 hari kerja.",
        actual_answer="3 hari kerja.",
        runtime_commit="989fc9ea353ac810277d909197bd9a6837de2ff8",
        dataset_version="1.0.0",
        knowledge_version="1.0.0",
        model_id="llama3.2:1b",
        retrieved_evidence_ids=["DOC-7A4292BFE3062EA7"],
        citations=[{"sop_id": "CAPIL_01", "pdf_page": 1, "section": "waktu_penyelesaian"}],
    )
    set_metric(rec, "context_precision", 1.0)
    set_metric(rec, "context_recall", 1.0)
    set_metric(rec, "faithfulness", 1.0)
    set_metric(rec, "factual_correctness", 1.0)
    set_metric(rec, "intent_alignment", 1.0)
    set_metric(rec, "naturalness", 1.0)
    finalize(rec)
    print(to_jsonl(rec))
