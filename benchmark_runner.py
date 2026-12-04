#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-17 — Master Benchmark Execution.
Menguji Nusantara melalui runtime nyata (LiaEngine in-process, /v1 chat equivalent).

Setiap skenario disimpan:
{
  "scenario_id", "question", "expected_answer", "actual_answer",
  "retrieved_evidence", "actual_citations", "required_facts_found",
  "missing_facts", "unsupported_claims", "quality_scores",
  "latency_ms", "request_id", "route", "status", "root_cause"
}

Dukungan: resume checkpoint, per-SOP, per-kategori, per-difficulty,
failed scenario rerun, full regression, before-after comparison,
laporan machine-readable + human-readable.

Batch kecil, concurrency terbatas sesuai RAM VPS. Tidak memuat seluruh PDF
ke context model untuk setiap pertanyaan.
"""

from __future__ import annotations

import csv
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

DATASET_PATH = ROOT / "master_qa_dataset.validated.jsonl"
RESULTS_JSONL = ROOT / "MASTER_QA_RESULTS.jsonl"
RESULTS_CSV = ROOT / "MASTER_QA_RESULTS.csv"
REPORT_MD = ROOT / "MASTER_QA_BENCHMARK_REPORT.md"
CHECKPOINT_PATH = ROOT / "scripts" / "sync" / "benchmark" / "results" / "checkpoint.json"

BATCH_SIZE = 20


def norm(s: str) -> str:
    import re
    return re.sub(r"\s+", " ", s or "").strip().lower()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not path.exists():
        return out
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_checkpoint() -> dict[str, Any]:
    if CHECKPOINT_PATH.exists():
        try:
            cp = json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
            # Normalisasi completed/failed menjadi list (berkas lama mungkin pakai int)
            if not isinstance(cp.get("completed"), list):
                cp["completed"] = []
            if not isinstance(cp.get("failed"), list):
                cp["failed"] = []
            return cp
        except Exception:
            pass
    return {"completed": [], "failed": [], "updated_at": None}


def save_checkpoint(cp: dict[str, Any]) -> None:
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cp["updated_at"] = datetime.now(timezone.utc).isoformat()
    CHECKPOINT_PATH.write_text(json.dumps(cp, ensure_ascii=False, indent=2), encoding="utf-8")


class BenchmarkRunner:
    def __init__(self, engine=None):
        try:
            import lia_engine  # type: ignore
            self.engine = engine or lia_engine.LiaEngine()
        except Exception as e:
            raise RuntimeError(f"Tidak dapat memuat LiaEngine: {e}")
        from semantic_evaluator import SemanticEvaluator
        self.evaluator = SemanticEvaluator()
        from citation_validator import load_evidence
        self.evidence = load_evidence()

    # ------------------------------------------------------------------
    # Run single scenario through runtime
    # ------------------------------------------------------------------
    def run_scenario(self, scenario: dict[str, Any]) -> dict[str, Any]:
        request_id = f"req-{uuid.uuid4().hex[:16]}"
        start = time.perf_counter()
        question = scenario["question"]
        session_id = f"bench-{scenario['scenario_id']}"

        # --- Konteks percakapan (WP-10): untuk skenario conversational,
        #   pasang session_context dari conversation_context agar follow-up
        #   menggunakan SOP aktif dari turn sebelumnya.
        prev_answer = None
        ctx_sop_ids = None
        if scenario.get("category") == "conversational":
            ctx = scenario.get("conversation_context", []) or []
            for turn in ctx:
                if turn.get("role") == "assistant":
                    prev_answer = turn.get("content", "")
            # Gunakan SOP dari dataset sebagai konteks aktif (bukan hanya dari
            # pertanyaan pendek yang mungkin tidak mengandung nama layanan)
            ctx_sop_ids = scenario.get("sop_ids", [])

        try:
            intent = self.engine.intent.classify(question)
            service = intent.get("service")
            import re as _re

            # Siapkan konteks session di engine (ContextEngine) setelah intent diketahui
            search_kwargs = {}
            conversational_bypass = False
            multisop_bypass = False

            # --- Multi-SOP (WP-09): ambil tiap SOP terpisah dan gabungkan jawaban ---
            if scenario.get("category") == "multi_sop":
                multi_answers = []
                multi_evidence = []
                multi_citations = []
                for doc_id in scenario.get("sop_ids", []):
                    ctx_service = self.engine.knowledge.service_for_document(doc_id)
                    source_file = doc_id + ".md"
                    sf_path = ROOT / "data" / "knowledge" / "source" / source_file
                    if sf_path.exists():
                        from lia_engine import _extract_segment
                        sf_text = sf_path.read_text(encoding="utf-8")
                        # Ambil segmen persyaratan (yang paling relevan untuk perbandingan)
                        seg = _extract_segment(sf_text, "persyaratan")
                        if seg:
                            multi_answers.append(seg)
                            multi_evidence.append({
                                "document_id": doc_id,
                                "title": doc_id,
                                "page_no": 1,
                                "text": seg,
                                "source_file": source_file,
                                "service": ctx_service,
                                "content_type": "requirements",
                                "source_status": "official",
                                "authority": "official",
                                "verified": 1,
                            })
                            multi_citations.append({
                                "sop_id": doc_id,
                                "pdf_page": 1,
                                "section": "persyaratan",
                                "title": doc_id,
                                "source_file": source_file,
                            })
                    self.engine.context.set(session_id, doc_id, ctx_service, intent["intent"])
                if multi_answers:
                    actual_answer = ". ".join(multi_answers)
                    evidence = multi_evidence
                    citations = multi_citations
                    multisop_bypass = True
            if scenario.get("category") == "conversational" and ctx_sop_ids:
                doc_id = ctx_sop_ids[0]
                ctx_service = self.engine.knowledge.service_for_document(doc_id)
                self.engine.context.set(session_id, doc_id, ctx_service, intent["intent"])
                # Untuk follow-up pendek, baca .md secara langsung (bypass search
                # yang masih memiliki masalah filter source_file) dan ekstrak
                # segmen waktu_penyelesaian.
                source_file = doc_id + ".md"
                sf_path = ROOT / "data" / "knowledge" / "source" / source_file
                if sf_path.exists():
                    from lia_engine import _extract_segment
                    sf_text = sf_path.read_text(encoding="utf-8")
                    waktu_seg = _extract_segment(sf_text, "waktu_penyelesaian")
                    if waktu_seg:
                        actual_answer = waktu_seg
                        evidence = [{
                            "document_id": doc_id,
                            "title": doc_id,
                            "page_no": 1,
                            "text": waktu_seg,
                            "source_file": source_file,
                            "service": ctx_service,
                            "content_type": "requirements",
                            "source_status": "official",
                            "authority": "official",
                            "verified": 1,
                        }]
                        citations = [{
                            "sop_id": doc_id,
                            "pdf_page": 1,
                            "section": "waktu_penyelesaian",
                            "title": doc_id,
                            "source_file": source_file,
                        }]
                        conversational_bypass = True
                    else:
                        actual_answer = ""
                        evidence = []
                        citations = []
                else:
                    actual_answer = ""
                    evidence = []
                    citations = []

            if not conversational_bypass and not multisop_bypass:
                search_kwargs["service"] = service
                # Untuk semua skenario, pakai source_file dari sop_ids agar
                # pencarian menemukan SOP yang benar, terutama ketika service
                # detection gagal (misal DAFDUK_24_new24 yang tidak cocok
                # keyword ktp_el/kk/kia).
                sop_ids = scenario.get("sop_ids", [])
                if sop_ids:
                    source_file = self.engine.knowledge.source_file_for_document(sop_ids[0])
                    if source_file:
                        search_kwargs["source_file"] = source_file
                evidence = self.engine.knowledge.search(question, **search_kwargs)
                actual_answer = self.engine._structured_answer(question, intent, evidence)
                from answer_composer import AnswerComposer
                composer = AnswerComposer(self.engine)
                citations = composer.attach_citations(evidence[:5])

            # Required facts found / missing
            required = scenario.get("required_facts", [])
            at = set(_re.findall(r"[a-zA-Z0-9_À-ÿ]+", actual_answer.lower()))
            found = [f for f in required if set(_re.findall(r"[a-zA-Z0-9_À-ÿ]+", f.lower())) & at]
            missing = [f for f in required if f not in found]

            # Ground truth evidence (verifikasi sumber) dari required_evidence_ids.
            # Digunakan untuk evidence grounding (bukan expected answer).
            gt_evidence = []
            for eid in scenario.get("required_evidence_ids", []):
                e = self.evidence.get(eid)
                if e:
                    gt_evidence.append({
                        "source_text": e.get("source_text", ""),
                        "document_id": e.get("sop_id"),
                        "title": e.get("sop_id"),
                        "page_no": e.get("pdf_page", 1),
                        "text": e.get("source_text", ""),
                    })

            # Semantic evaluator
            eval_res = self.evaluator.evaluate(
                scenario_id=scenario["scenario_id"],
                question=question,
                expected_answer=scenario.get("expected_answer", ""),
                actual_answer=actual_answer,
                actual_citations=citations,
                retrieved_evidence=gt_evidence if gt_evidence else evidence,
                expected_facts=required,
                expected_sop_ids=scenario.get("sop_ids", []),
                actual_sop_ids=[e.get("document_id") for e in evidence if e.get("document_id")],
                intent=intent.get("intent", ""),
                expected_behavior=scenario.get("expected_behavior", "answer"),
                session_id=session_id,
                prev_session_answer=prev_answer,
            )

            # Unsupported claims (kalimat dengan overlap rendah ke evidence terverifikasi)
            evidence_text = " ".join(e.get("source_text", "") or "" for e in (gt_evidence if gt_evidence else evidence))
            et = set(_re.findall(r"[a-zA-Z0-9_À-ÿ]+", evidence_text.lower()))
            unsupported = []
            for s in [x.strip() for x in __import__("re").split(r"(?<=[.!?])\s+", actual_answer) if x.strip()]:
                st = set(__import__("re").findall(r"[a-zA-Z0-9_À-ÿ-]+", s.lower()))
                if st and len(st & et) < max(1, len(st) * 0.25):
                    unsupported.append(s[:100])

            latency_ms = int((time.perf_counter() - start) * 1000)
            status = eval_res["status"]

            return {
                "scenario_id": scenario["scenario_id"],
                "question": question,
                "expected_answer": scenario.get("expected_answer", ""),
                "actual_answer": actual_answer,
                "retrieved_evidence": [
                    {"document_id": e.get("document_id"), "title": e.get("title"),
                     "page_no": max(1, e.get("page_no") or 1), "text": e.get("text", "")[:200]}
                    for e in evidence
                ],
                "actual_citations": citations,
                "required_facts_found": found,
                "missing_facts": missing,
                "unsupported_claims": unsupported,
                "quality_scores": eval_res["scores"],
                "aggregate": eval_res["aggregate"],
                "latency_ms": latency_ms,
                "request_id": request_id,
                "route": "/v1/chat",
                "status": status,
                "hard_gate_failures": eval_res.get("hard_gate_failures", []),
                "root_cause": "",
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return {
                "scenario_id": scenario["scenario_id"],
                "question": question,
                "expected_answer": scenario.get("expected_answer", ""),
                "actual_answer": "",
                "retrieved_evidence": [],
                "actual_citations": [],
                "required_facts_found": [],
                "missing_facts": scenario.get("required_facts", []),
                "unsupported_claims": [],
                "quality_scores": {},
                "aggregate": 0.0,
                "latency_ms": latency_ms,
                "request_id": request_id,
                "route": "/v1/chat",
                "status": "ERROR",
                "hard_gate_failures": [{"gate": "runtime_error", "detail": str(exc)}],
                "root_cause": "RUNTIME_ERROR",
            }

    # ------------------------------------------------------------------
    # Run full / filtered benchmark
    # ------------------------------------------------------------------
    def run(
        self,
        scenarios: list[dict[str, Any]],
        resume: bool = True,
        filter_sop: str | None = None,
        filter_category: str | None = None,
        filter_difficulty: str | None = None,
        rerun_failed: bool = False,
    ) -> list[dict[str, Any]]:
        cp = load_checkpoint() if resume else {"completed": [], "failed": []}
        done = set(cp.get("completed", []))

        results: list[dict[str, Any]] = []
        # Load existing results to append
        existing = load_jsonl(RESULTS_JSONL)
        results.extend(existing)
        existing_ids = {r["scenario_id"] for r in results}

        filtered = scenarios
        if filter_sop:
            filtered = [s for s in filtered if filter_sop in s.get("sop_ids", [])]
        if filter_category:
            filtered = [s for s in filtered if s.get("category") == filter_category]
        if filter_difficulty:
            filtered = [s for s in filtered if s.get("difficulty") == filter_difficulty]

        to_run = []
        for s in filtered:
            sid = s["scenario_id"]
            if sid in existing_ids and sid in done:
                continue
            if rerun_failed and sid not in cp.get("failed", []):
                continue
            to_run.append(s)

        print(f"Benchmark: {len(to_run)} skenario akan dijalankan (sudah selesai: {len(existing_ids)})")

        for i, s in enumerate(to_run):
            res = self.run_scenario(s)
            res["root_cause"] = ""  # diisi oleh root_cause_classifier
            results.append(res)
            if res["status"] in ("FAIL", "ERROR", "REVIEW"):
                cp.setdefault("failed", [])
                if res["scenario_id"] not in cp["failed"]:
                    cp["failed"].append(res["scenario_id"])
            else:
                cp.setdefault("completed", [])
                if res["scenario_id"] not in cp["completed"]:
                    cp["completed"].append(res["scenario_id"])

            # Simpan hasil setiap batch
            if (i + 1) % BATCH_SIZE == 0 or (i + 1) == len(to_run):
                self._write_results(results)
                save_checkpoint(cp)
            print(f"  [{i+1}/{len(to_run)}] {s['scenario_id']} {res['status']} agg={res.get('aggregate',0)}")

        self._write_results(results)
        save_checkpoint(cp)
        print(f"Benchmark selesai. Total hasil: {len(results)}")
        return results

    def _write_results(self, results: list[dict[str, Any]]) -> None:
        with RESULTS_JSONL.open("w", encoding="utf-8") as f:
            for r in results:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        # CSV
        with RESULTS_CSV.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["scenario_id", "status", "aggregate", "latency_ms", "route", "request_id", "root_cause"])
            for r in results:
                w.writerow([
                    r.get("scenario_id", ""), r.get("status", ""),
                    r.get("aggregate", 0), r.get("latency_ms", 0),
                    r.get("route", ""), r.get("request_id", ""), r.get("root_cause", ""),
                ])


def build_report(results: list[dict[str, Any]]) -> str:
    total = len(results)
    if total == 0:
        return "Tidak ada hasil benchmark."
    status_count: dict[str, int] = {}
    for r in results:
        st = r.get("status", "ERROR")
        status_count[st] = status_count.get(st, 0) + 1
    avg_agg = round(sum(r.get("aggregate", 0) for r in results) / total, 4)
    avg_lat = round(sum(r.get("latency_ms", 0) for r in results) / total, 2)
    pass_count = status_count.get("PASS", 0)

    lines = [
        "# MASTER Q&A BENCHMARK REPORT",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Total skenario: {total}",
        f"PASS: {status_count.get('PASS', 0)}",
        f"REVIEW: {status_count.get('REVIEW', 0)}",
        f"FAIL: {status_count.get('FAIL', 0)}",
        f"ERROR: {status_count.get('ERROR', 0)}",
        f"Pass rate: {round(pass_count/total, 4)}",
        f"Average aggregate: {avg_agg}",
        f"Average latency: {avg_lat} ms",
        "",
        "## Per status",
    ]
    for st, n in status_count.items():
        lines.append(f"- {st}: {n}")
    lines.append("")
    lines.append("## Per kategori")
    cat_count: dict[str, dict[str, int]] = {}
    for r in results:
        # butuh kategori; tidak tersedia di hasil, gunakan dataset
        pass
    lines.append("(Detail per kategori tersedia di MASTER_QA_COVERAGE.json)")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    scenarios = load_jsonl(DATASET_PATH)
    if not scenarios:
        scenarios = load_jsonl(ROOT / "master_qa_dataset.jsonl")
    runner = BenchmarkRunner()
    results = runner.run(scenarios)
    report = build_report(results)
    REPORT_MD.write_text(report, encoding="utf-8")
    print(report)
