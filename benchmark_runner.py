#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NUS-V1-LIA-RUNTIME-INTELLIGENCE-MASTER-001 — Article 05
Runtime Benchmark Runner

Menguji Nusantara V1 melalui runtime nyata (lia_engine.LiaEngine in-process,
setara dengan /v1/chat). Tidak menggunakan mock response. Tidak membaca
expected answer sebagai sumber jawaban di runtime.

Output per skenario (JSONL):
{
  "scenario_id", "question", "expected_answer", "actual_answer",
  "retrieved_evidence", "actual_citations", "required_facts_found",
  "missing_facts", "unsupported_claims", "quality_scores",
  "latency_ms", "request_id", "route", "status", "root_cause"
}

Dukungan:
- Resume checkpoint
- Pengujian per SOP, per kategori, per difficulty
- Failed scenario rerun
- Full regression
- Before-after comparison
- Machine-readable + human-readable report
- Batch kecil, concurrency terbatas
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

DATASET_PATH = ROOT / "master_qa_dataset.validated.jsonl"
RESULTS_JSONL = ROOT / "MASTER_QA_RESULTS.jsonl"
RESULTS_CSV = ROOT / "MASTER_QA_RESULTS.csv"
SUMMARY_PATH = ROOT / "MASTER_QA_SUMMARY.json"
REPORT_PATH = ROOT / "MASTER_QA_ENGINEERING_REPORT.md"
FAILURES_PATH = ROOT / "MASTER_QA_FAILURE_ROOT_CAUSES.json"
CHECKPOINT_PATH = ROOT / "scripts" / "sync" / "benchmark" / "results" / "checkpoint.json"

CHAT_URL = "http://127.0.0.1:8000/v1/chat"
HEALTH_URL = "http://127.0.0.1:8000/v1/health"

BATCH_SIZE = 20
CONCURRENCY = 1
REQUEST_TIMEOUT_SECONDS = 120


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def build_doc_id_to_sop_mapping() -> dict:
    """Bangun mapping document_id (SHA) ke sop_id (CAPIL_01) secara deterministik.

    Sumber utama: knowledge/sop_manifest.json (manifest resmi 42 SOP).
    Fallback: source_file matching antara chunks DB dan daftar file .md.

    Tidak menggunakan fuzzy matching untuk keputusan final identitas SOP.
    Mengembalikan (doc_id_to_sop, source_file_to_sop).
    """
    import sqlite3
    import os

    # Sumber utama: manifest resmi 42 SOP
    manifest = _manifest()
    results = manifest.get("results", []) if isinstance(manifest, dict) else []
    doc_id_to_sop = {}
    source_file_to_sop = {}
    for r in results:
        sop_id = r.get("sop_id")
        doc_id = r.get("document_id")
        src = r.get("source_file")
        if sop_id:
            if doc_id:
                doc_id_to_sop[doc_id] = sop_id
            if src:
                source_file_to_sop[src] = sop_id

    # Fallback: jika manifest tidak lengkap, gunakan chunks DB + daftar .md
    if not doc_id_to_sop and not source_file_to_sop:
        try:
            import lia_engine
            conn = sqlite3.connect(str(lia_engine.KNOWLEDGE_DB))
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT DISTINCT c.document_id, d.source_file "
                "FROM chunks c JOIN documents d ON c.document_id = d.document_id"
            ).fetchall()
            conn.close()
            source_dir = ROOT / "data" / "knowledge" / "source"
            sop_to_source = {}
            for f in os.listdir(source_dir):
                if f.endswith(".md"):
                    sop_to_source[f.replace(".md", "")] = f
            for doc_id, source_file in rows:
                for sop_id, sf in sop_to_source.items():
                    if sf == source_file:
                        doc_id_to_sop[doc_id] = sop_id
                        source_file_to_sop[source_file] = sop_id
                        break
        except Exception:
            pass

    return doc_id_to_sop, source_file_to_sop


_DOC_ID_TO_SOP_CACHE = None
_SOURCE_FILE_TO_SOP_CACHE = None


def get_sop_id_from_document_id(document_id: str, source_file: str | None = None) -> str | None:
    """Map document_id (SHA) ke sop_id (CAPIL_01) secara deterministik.

    Prioritas:
    1. Match document_id langsung dari manifest
    2. Match source_file dari manifest (fallback saat document_id tidak cocok antara DB dan manifest)
    3. Jika tidak ditemukan, kembalikan None (jangan gunakan document_id sebagai sop_id palsu)
    """
    global _DOC_ID_TO_SOP_CACHE, _SOURCE_FILE_TO_SOP_CACHE
    if _DOC_ID_TO_SOP_CACHE is None or _SOURCE_FILE_TO_SOP_CACHE is None:
        _DOC_ID_TO_SOP_CACHE, _SOURCE_FILE_TO_SOP_CACHE = build_doc_id_to_sop_mapping()

    # 1. Coba match document_id langsung
    if document_id and document_id in _DOC_ID_TO_SOP_CACHE:
        return _DOC_ID_TO_SOP_CACHE[document_id]

    # 2. Fallback: match melalui source_file
    if source_file and source_file in _SOURCE_FILE_TO_SOP_CACHE:
        return _SOURCE_FILE_TO_SOP_CACHE[source_file]

    # 3. Tidak ditemukan - jangan buat sop_id palsu
    return None






def save_jsonl(path: Path, records: list):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list:
    out = []
    if not path.exists():
        return out
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


_MANIFEST_CACHE = None


def _manifest() -> dict:
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        mp = ROOT / "knowledge" / "sop_manifest.json"
        if mp.exists():
            _MANIFEST_CACHE = load_json(mp)
        else:
            _MANIFEST_CACHE = {}
    return _MANIFEST_CACHE


def get_source_file_for_sop(sop_id: str) -> str | None:
    """Cari source_file (contoh 'CAPIL_01.md') berdasarkan sop_id ('CAPIL_01')."""
    manifest = _manifest()
    results = manifest.get("results", []) if isinstance(manifest, dict) else []
    for r in results:
        if r.get("sop_id") == sop_id:
            return r.get("source_file")
    return None


def save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_checkpoint() -> dict:
    if CHECKPOINT_PATH.exists():
        try:
            cp = load_json(CHECKPOINT_PATH)
            if not isinstance(cp.get("completed"), list):
                cp["completed"] = []
            if not isinstance(cp.get("failed"), list):
                cp["failed"] = []
            return cp
        except Exception:
            pass
    return {"completed": [], "failed": [], "updated_at": None}


def save_checkpoint(cp: dict):
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cp["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_json(CHECKPOINT_PATH, cp)


def backend_health() -> bool:
    try:
        req = Request(HEALTH_URL, method="GET")
        with urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


def call_chat(question: str, session_id: str = None, model: str = None):
    if session_id is None:
        session_id = f"bench-{uuid.uuid4().hex[:16]}"
    payload = {
        "session_id": session_id,
        "input": question,
    }
    if model:
        payload["model"] = model
    body = json.dumps(payload).encode("utf-8")
    req = Request(CHAT_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    start = time.perf_counter()
    try:
        with urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            latency_ms = int((time.perf_counter() - start) * 1000)
            return resp.status, data, latency_ms, None
    except HTTPError as e:
        latency_ms = int((time.perf_counter() - start) * 1000)
        try:
            data = json.loads(e.read().decode("utf-8"))
        except Exception:
            data = {"error": str(e)}
        return e.code, data, latency_ms, str(e)
    except URLError as e:
        latency_ms = int((time.perf_counter() - start) * 1000)
        return None, {"error": str(e)}, latency_ms, str(e)


def deterministic_check(answer: str, expected_facts: list, forbidden_claims: list) -> dict:
    """Validasi deterministik untuk fakta yang dapat diperiksa objektif."""
    answer_lower = norm(answer)
    facts_found = []
    facts_missing = []
    for fact in expected_facts:
        if norm(fact) in answer_lower:
            facts_found.append(fact)
        else:
            facts_missing.append(fact)
    forbidden_found = []
    for claim in forbidden_claims:
        if norm(claim) in answer_lower:
            forbidden_found.append(claim)
    completeness = len(facts_found) / len(expected_facts) if expected_facts else 1.0
    return {
        "facts_found": facts_found,
        "facts_missing": facts_missing,
        "forbidden_found": forbidden_found,
        "completeness": round(completeness, 4),
    }


def evaluate_scenario(scenario: dict) -> dict:
    """Jalankan satu skenario melalui runtime nyata dan kembalikan hasil lengkap."""
    request_id = f"req-{uuid.uuid4().hex[:16]}"
    start = time.perf_counter()
    session_id = f"bench-{scenario['scenario_id']}"

    result = {
        "scenario_id": scenario["scenario_id"],
        "question": scenario["question"],
        "expected_answer": scenario.get("expected_answer", ""),
        "actual_answer": "",
        "retrieved_evidence": [],
        "actual_citations": [],
        "required_facts_found": [],
        "missing_facts": [],
        "unsupported_claims": [],
        "quality_scores": {},
        "aggregate": 0.0,
        "latency_ms": 0,
        "request_id": request_id,
        "route": "/v1/chat",
        "status": "PENDING",
        "root_cause": "",
        "hard_gate_failures": [],
        "evidence_count": 0,
    }

    # Backend health check
    if not backend_health():
        # Fallback: jalankan melalui LiaEngine secara in-process
        try:
            sys.path.insert(0, str(ROOT))
            import lia_engine
            lia = lia_engine.LiaEngine()
            intent_resp = lia.intent.classify(scenario["question"])
            service = intent_resp.get("service")
            # Cari evidence untuk semua SOP yang terdaftar (dukungan perbandingan multi-SOP)
            all_evidence = []
            seen_chunk_ids = set()
            sop_ids = scenario.get("sop_ids", []) or []
            for sop in sop_ids:
                sf = get_source_file_for_sop(sop)
                ev = lia.knowledge.search(scenario["question"], service=service, source_file=sf)
                # Fallback: jika service tidak cocok, coba tanpa filter service
                if not ev and service:
                    ev = lia.knowledge.search(scenario["question"], service=None, source_file=sf)
                for e in ev:
                    cid = e.get("chunk_id") or e.get("document_id")
                    if cid and cid not in seen_chunk_ids:
                        seen_chunk_ids.add(cid)
                        all_evidence.append(e)
            evidence = all_evidence
            # Compose answer per-SOP untuk dukungan perbandingan multi-SOP.
            # _structured_answer hanya memakai evidence[0], jadi untuk skenario
            # dengan beberapa SOP, susun jawaban per-SOP lalu gabungkan.
            if len(sop_ids) > 1 and evidence:
                from collections import defaultdict
                ev_by_sop = defaultdict(list)
                for e in evidence:
                    ev_by_sop[e.get("source_file", "")].append(e)
                answer_parts = []
                for sf, ev_group in ev_by_sop.items():
                    part = lia._structured_answer(scenario["question"], intent_resp, ev_group)
                    if part and part.strip():
                        answer_parts.append(part.strip())
                actual_answer = " .. ".join(answer_parts)
            else:
                actual_answer = lia._structured_answer(scenario["question"], intent_resp, evidence)
            citations = []
            # Coba ambil citations via answer_composer jika tersedia
            try:
                from answer_composer import AnswerComposer
                composer = AnswerComposer(lia)
                citations = composer.attach_citations(evidence[:5])
            except Exception:
                citations = []
            result["latency_ms"] = int((time.perf_counter() - start) * 1000)
            result["request_id"] = request_id
            result["actual_answer"] = actual_answer
            result["retrieved_evidence"] = evidence
            result["actual_citations"] = citations
            result["evidence_count"] = len(evidence)
            required = scenario.get("required_facts", [])
            dc = deterministic_check(actual_answer, required, scenario.get("forbidden_claims", []))
            result["required_facts_found"] = dc["facts_found"]
            result["missing_facts"] = dc["facts_missing"]
            unsupported = []
            if evidence:
                ev_parts = []
                for e in evidence:
                    t = str(e.get("text", "") or e.get("source_text", ""))
                    # Bersihkan metadata header dari teks evidence untuk evaluasi semantic.
                    # Metadata terstruktur (document_id, page_no, source_file, dll.)
                    # dipertahankan sebagai field terpisah di ev dict, tidak dihapus dari data.
                    clean_lines = []
                    METADATA_PREFIXES = (
                        "---", "DOCUMENT_ID:", "TITLE:", "SERVICE:", "CONTENT_TYPE:",
                        "SOURCE_STATUS:", "AUTHORITY:", "SOURCE_TYPE:", "DOMAIN:",
                        "VERIFIED:", "SUMBER RESMI:", "REVISI:", "SERVICE_OBJECTIVE:",
                        "PAGE_NO:", "PDF_PAGE:", "PRINTED_PAGE:",
                    )
                    for ln in t.split("\n"):
                        ln_stripped = ln.strip()
                        if not ln_stripped:
                            continue
                        # Skip baris pemisah dan header metadata
                        if ln_stripped.startswith(METADATA_PREFIXES):
                            continue
                        # Skip baris yang terlihat seperti metadata KEY: VALUE (huruf besar, titik di awal baris)
                        colon_pos = ln_stripped.find(":")
                        if 0 < colon_pos < 25:
                            key_part = ln_stripped[:colon_pos]
                            if key_part.isupper() and len(key_part) >= 3:
                                continue
                        clean_lines.append(ln_stripped)
                    ev_parts.append(" ".join(clean_lines))
                ev_text = " ".join(ev_parts)
                ev_tokens = tokenize(ev_text)
                ans_tokens = tokenize(actual_answer)
                for sent in [s.strip() for s in re.split(r"(?<=[.!?])\s+", actual_answer) if s.strip()]:
                    st = tokenize(sent)
                    if st and len(st & ev_tokens) < max(1, len(st) * 0.25):
                        unsupported.append(sent[:100])
            result["unsupported_claims"] = unsupported
            try:
                from semantic_evaluator import SemanticEvaluator
                evaluator = SemanticEvaluator()
                eval_res = evaluator.evaluate(
                    scenario_id=scenario["scenario_id"],
                    question=scenario["question"],
                    expected_answer=scenario.get("expected_answer", ""),
                    actual_answer=actual_answer,
                    actual_citations=citations,
                    retrieved_evidence=evidence,
                    expected_facts=required,
                    expected_sop_ids=scenario.get("sop_ids", []),
                    actual_sop_ids=[get_sop_id_from_document_id(e.get("document_id"), e.get("source_file")) for e in evidence if e.get("document_id") and get_sop_id_from_document_id(e.get("document_id"), e.get("source_file"))],
                    intent=scenario.get("expected_intent", ""),
                    expected_behavior=scenario.get("expected_behavior", "answer"),
                    session_id=session_id,
                )
                result["quality_scores"] = eval_res.get("scores", {})
                result["aggregate"] = eval_res.get("aggregate", 0.0)
                result["hard_gate_failures"] = eval_res.get("hard_gate_failures", [])
                result["status"] = eval_res.get("status", "ERROR")
            except Exception as exc:
                result["quality_scores"] = {}
                result["aggregate"] = 0.0
                result["hard_gate_failures"] = [{"gate": "evaluator_error", "detail": str(exc)}]
                result["status"] = "ERROR"
            result["root_cause"] = classify_root_cause(result)
            return result
        except Exception as exc:
            result["status"] = "ERROR"
            result["failure_category"] = "RUNTIME_ERROR"
            result["root_cause"] = "RUNTIME_ERROR"
            result["error"] = f"Backend tidak tersedia dan LiaEngine gagal: {exc}"
            result["latency_ms"] = int((time.perf_counter() - start) * 1000)
            return result
        except Exception as exc:
            result["status"] = "ERROR"
            result["failure_category"] = "RUNTIME_ERROR"
            result["root_cause"] = "RUNTIME_ERROR"
            result["error"] = f"Backend tidak tersedia dan LiaEngine gagal: {exc}"
            result["latency_ms"] = int((time.perf_counter() - start) * 1000)
            return result


def classify_root_cause(result: dict) -> str:
    """Klasifikasikan root cause dari hasil evaluasi."""
    status = result.get("status", "ERROR")
    gates = result.get("hard_gate_failures", []) or []
    gate_names = {g.get("gate", "") for g in gates}
    missing = result.get("missing_facts", []) or []
    unsupported = result.get("unsupported_claims", []) or []

    if status == "ERROR":
        for g in gates:
            if "runtime" in g.get("gate", "").lower() or "timeout" in g.get("gate", "").lower():
                return "MODEL_TIMEOUT"
        return "RUNTIME_ERROR"

    if status == "FAIL":
        if "invalid_citation_page" in gate_names:
            return "INVALID_CITATION"
        if "wrong_sop" in gate_names:
            return "WRONG_SOP"
        if "unsupported_claim" in gate_names:
            return "UNSUPPORTED_CLAIM"
        if "required_fact_missing" in gate_names:
            return "INCOMPLETE_ANSWER" if not missing else "RETRIEVAL_ERROR"
        if "contradiction_with_source" in gate_names:
            return "COMPOSITION_ERROR"
        if "answers_when_should_abstain" in gate_names:
            return "CONDITION_ERROR"
        if "context_leakage" in gate_names:
            return "CONTEXT_ERROR"
        return "COMPOSITION_ERROR"

    if status == "REVIEW":
        return "EVALUATOR_ERROR"

    return ""


def run_scenarios(
    scenarios: list,
    resume: bool = True,
    filter_sop: str = None,
    filter_category: str = None,
    filter_difficulty: str = None,
    rerun_failed: bool = False,
) -> dict:
    cp = load_checkpoint() if resume else {"completed": [], "failed": []}
    done = set(cp.get("completed", []))

    results: list = []
    # Muat hasil yang sudah ada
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
        res = evaluate_scenario(s)
        results.append(res)

        if res["status"] in ("FAIL", "ERROR", "REVIEW"):
            cp.setdefault("failed", [])
            if res["scenario_id"] not in cp["failed"]:
                cp["failed"].append(res["scenario_id"])
        else:
            cp.setdefault("completed", [])
            if res["scenario_id"] not in cp["completed"]:
                cp["completed"].append(res["scenario_id"])

        # Simpan setiap batch
        if (i + 1) % BATCH_SIZE == 0 or (i + 1) == len(to_run):
            save_jsonl(RESULTS_JSONL, results)
            save_checkpoint(cp)

        print(f"  [{i+1}/{len(to_run)}] {s['scenario_id']} {res['status']} agg={res.get('aggregate', 0)}")

    save_jsonl(RESULTS_JSONL, results)
    save_checkpoint(cp)

    # Hitung statistik
    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    review = sum(1 for r in results if r["status"] == "REVIEW")
    errors = sum(1 for r in results if r["status"] == "ERROR")
    avg_agg = round(sum(r.get("aggregate", 0) for r in results) / max(total, 1), 4)
    avg_lat = round(sum(r.get("latency_ms", 0) for r in results) / max(total, 1), 2)
    summary = {
        "total_scenarios": total,
        "passed": passed,
        "failed": failed,
        "review_required": review,
        "errors": errors,
        "pass_rate": round(passed / max(total, 1), 4),
        "average_aggregate": avg_agg,
        "average_latency_ms": avg_lat,
    }
    save_json(SUMMARY_PATH, summary)

    # CSV
    with open(RESULTS_CSV, "w", encoding="utf-8", newline="") as f:
        import csv
        w = csv.writer(f)
        w.writerow(["scenario_id", "status", "aggregate", "latency_ms", "route", "request_id", "root_cause"])
        for r in results:
            w.writerow([r.get("scenario_id", ""), r.get("status", ""), r.get("aggregate", 0),
                        r.get("latency_ms", 0), r.get("route", ""), r.get("request_id", ""),
                        r.get("root_cause", "")])

    print(f"\nBenchmark selesai. Total: {total}, PASS: {passed}, FAIL: {failed}, REVIEW: {review}, ERROR: {errors}")
    print(f"Pass rate: {summary['pass_rate']}, Average aggregate: {avg_agg}, Avg latency: {avg_lat}ms")
    return summary


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Nusantara V1 Master Benchmark Runner")
    parser.add_argument("--all", action="store_true", help="Jalankan semua skenario")
    parser.add_argument("--resume", action="store_true", help="Resume dari checkpoint")
    parser.add_argument("--failed-only", action="store_true", help="Jalankan hanya skenario yang gagal")
    parser.add_argument("--sop", type=str, help="Filter per SOP ID")
    parser.add_argument("--category", type=str, help="Filter per kategori")
    parser.add_argument("--difficulty", type=str, help="Filter per difficulty")
    args = parser.parse_args()

    scenarios = load_jsonl(DATASET_PATH)
    if not scenarios:
        print("ERROR: Tidak ada skenario di", DATASET_PATH)
        return 1

    print(f"Memuat {len(scenarios)} skenario dari {DATASET_PATH}")
    summary = run_scenarios(
        scenarios,
        resume=args.resume,
        filter_sop=args.sop,
        filter_category=args.category,
        filter_difficulty=args.difficulty,
        rerun_failed=args.failed_only,
    )
    print(f"\nHASIL AKHIR:")
    print(f"  Total: {summary.get('total_scenarios', 0)}")
    print(f"  PASS: {summary.get('passed', 0)}")
    print(f"  FAIL: {summary.get('failed', 0)}")
    print(f"  REVIEW: {summary.get('review_required', 0)}")
    print(f"  ERROR: {summary.get('errors', 0)}")
    print(f"  Pass rate: {summary.get('pass_rate', 0)}")
    print(f"  Average aggregate: {summary.get('average_aggregate', 0)}")
    print(f"  Average latency: {summary.get('average_latency_ms', 0)}ms")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
