#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP21 — Master Q&A Expansion to 1,100 scenarios.
Menghasilkan Master Q&A dataset dari evidence resmi (qa_evidence_mapping.json)
dan structured SOP (structured_sop_parser.py), tanpa bergantung pada pengetikan
manual oleh operator. LLM hanya sebagai pembantu kandidat, bukan sumber kebenaran.

Output:
- master_qa_dataset.jsonl  (semua skenario)
- master_qa_development.jsonl
- master_qa_validation.jsonl
- master_qa_holdout.jsonl
- dataset_manifest.json

Pertanyaan dihasilkan dari evidence (rule-based + template + semantik paraphrasa).
Expected answer dihasilkan dari source_text evidence, bukan diarang.
Setiap record wajib punya required_evidence_ids dan expected_citations.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

EVIDENCE_PATH = ROOT / "qa_evidence_mapping.json"
DATASET_PATH = ROOT / "master_qa_dataset.jsonl"
DEV_PATH = ROOT / "master_qa_development.jsonl"
VAL_PATH = ROOT / "master_qa_validation.jsonl"
HOLDOUT_PATH = ROOT / "master_qa_holdout.jsonl"
MANIFEST_PATH = ROOT / "dataset_manifest.json"

# Target distribusi (WP-21). Total 1.100.
CATEGORY_TARGET = {
    "factual": 210,
    "semantic": 210,
    "generative": 84,
    "conversational": 84,
    "analytical": 84,
    "case_based": 126,
    "multi_sop": 84,
    "ambiguity_abstention": 50,
    "procedural": 126,
    "conditional": 126,
}

CATEGORY_INTENT = {
    "factual": "persyaratan",
    "semantic": "persyaratan",
    "generative": "prosedur",
    "conversational": "pertanyaan_lanjutan",
    "analytical": "sintesis",
    "case_based": "persyaratan",
    "multi_sop": "sintesis",
    "ambiguity_abstention": "di luar knowledge",
    "procedural": "prosedur",
    "conditional": "sintesis",
}

DIFFICULTY = {
    "factual": "basic",
    "semantic": "basic",
    "generative": "intermediate",
    "conversational": "intermediate",
    "analytical": "advanced",
    "case_based": "advanced",
    "multi_sop": "advanced",
    "ambiguity_abstention": "advanced",
    "procedural": "intermediate",
    "conditional": "advanced",
}

SEGMENT_LABELS = [
    ("persyaratan", r"(?i)persyaratan\s*:"),
    ("prosedur", r"(?i)(prosedur|proses|tata cara)\s*:"),
    ("waktu_penyelesaian", r"(?i)waktu pelayanan\s*:"),
    ("biaya", r"(?i)biaya\s*:"),
    ("output_layanan", r"(?i)(output|hasil)\s*:"),
    ("dasar_hukum", r"(?i)dasar hukum\s*:"),
    ("pelaksana", r"(?i)pelaksana\s*:"),
]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def stable_id(*parts: str) -> str:
    return "QA-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def split_key(sop_id: str, category: str, core: str) -> str:
    return stable_id(sop_id, category, core)


def load_evidence() -> dict[str, list[dict[str, Any]]]:
    if not EVIDENCE_PATH.exists():
        print(f"Peringatan: {EVIDENCE_PATH} tidak ada, jalankan scripts/evidence_extractor.py dulu")
        return {}
    data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict[str, Any]]] = {}
    for e in data.get("evidence", []):
        grouped.setdefault(e["sop_id"], []).append(e)
    return grouped


def get_section_text(ev_by_sop: dict[str, list[dict[str, Any]]], sop_id: str, section: str) -> str:
    parts = []
    for e in ev_by_sop.get(sop_id, []):
        if e["section"] == section:
            parts.append(e["source_text"])
    body = " ".join(parts)
    if not body:
        return ""
    segs = extract_segments(body)
    if section in segs and segs[section]:
        return segs[section]
    return body


def get_evidence_ids(ev_by_sop: dict[str, list[dict[str, Any]]], sop_id: str, section: str) -> list[str]:
    return [e["evidence_id"] for e in ev_by_sop.get(sop_id, []) if e["section"] == section]


def get_page(ev_by_sop: dict[str, list[dict[str, Any]]], sop_id: str) -> int:
    pages = set()
    for e in ev_by_sop.get(sop_id, []):
        if e.get("pdf_page"):
            pages.add(e["pdf_page"])
    return sorted(pages)[0] if pages else 1


def extract_segments(body: str) -> dict[str, str]:
    matches = []
    for section, pat in SEGMENT_LABELS:
        for m in re.finditer(pat, body):
            matches.append((m.start(), section, m.end()))
    matches.sort()
    segments: dict[str, list[str]] = {}
    for i, (start, section, end) in enumerate(matches):
        nxt = matches[i + 1][0] if i + 1 < len(matches) else len(body)
        seg = body[end:nxt].strip()
        if seg:
            segments.setdefault(section, []).append(seg)
    return {k: " ".join(v) for k, v in segments.items()}


# ---------------------------------------------------------------------------
# Question / answer templates per category
# ---------------------------------------------------------------------------

def factual_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]], idx: int) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    templates = [
        ("persyaratan", "Apa persyaratan layanan {title}?", "persyaratan"),
        ("waktu", "Berapa lama waktu penyelesaian layanan {title}?", "waktu_penyelesaian"),
        ("biaya", "Apakah layanan {title} gratis atau dikenakan biaya?", "biaya"),
        ("output", "Apa output layanan {title}?", "output_layanan"),
        ("dasar_hukum", "Apa dasar hukum layanan {title}?", "dasar_hukum"),
        ("pelaksana", "Siapa pelaksana layanan {title}?", "pelaksana"),
    ]
    for i, (key, q, section) in enumerate(templates):
        if idx % len(templates) != i:
            continue
        text = get_section_text(ev, sop_id, section)
        if not text:
            continue
        eids = get_evidence_ids(ev, sop_id, section)
        page = get_page(ev, sop_id)
        records.append({
            "scenario_id": stable_id(sop_id, "factual", key),
            "category": "factual",
            "difficulty": "basic",
            "question": q.format(title=title),
            "expected_answer": text,
            "required_facts": [text],
            "optional_facts": [],
            "forbidden_claims": [],
            "required_evidence_ids": eids,
            "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": section}],
            "expected_behavior": "answer",
            "sop_ids": [sop_id],
        })
    return records


def semantic_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]], idx: int) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    templates = [
        ("persyaratan", "Berkas apa yang harus disiapkan untuk mengurus {title}?", "persyaratan"),
        ("waktu", "Berapa lama proses mengurus {title} hingga selesai?", "waktu_penyelesaian"),
        ("biaya", "Layanan {title} ini apakah berbayar atau gratis?", "biaya"),
        ("output", "Dokumen apa yang diterima setelah mengurus {title}?", "output_layanan"),
    ]
    for i, (key, q, section) in enumerate(templates):
        if idx % len(templates) != i:
            continue
        text = get_section_text(ev, sop_id, section)
        if not text:
            continue
        eids = get_evidence_ids(ev, sop_id, section)
        page = get_page(ev, sop_id)
        records.append({
            "scenario_id": stable_id(sop_id, "semantic", key),
            "category": "semantic",
            "difficulty": "basic",
            "question": q.format(title=title),
            "expected_answer": text,
            "required_facts": [text],
            "optional_facts": [],
            "forbidden_claims": [],
            "required_evidence_ids": eids,
            "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": section}],
            "expected_behavior": "answer",
            "sop_ids": [sop_id],
        })
    return records


def generative_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]], idx: int) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    templates = [
        ("prosedur", "Jelaskan tata cara mengurus {title} dari awal hingga akhir.", "prosedur"),
        ("identitas", "Apa itu layanan {title} dan untuk siapa layanan ini?", "identitas_layanan"),
    ]
    for i, (key, q, section) in enumerate(templates):
        if idx % len(templates) != i:
            continue
        text = get_section_text(ev, sop_id, section)
        if not text:
            continue
        eids = get_evidence_ids(ev, sop_id, section)
        page = get_page(ev, sop_id)
        records.append({
            "scenario_id": stable_id(sop_id, "generative", key),
            "category": "generative",
            "difficulty": "intermediate",
            "question": q.format(title=title),
            "expected_answer": text,
            "required_facts": [text],
            "optional_facts": [],
            "forbidden_claims": [],
            "required_evidence_ids": eids,
            "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": section}],
            "expected_behavior": "answer",
            "sop_ids": [sop_id],
        })
    return records


def conversational_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text_req = get_section_text(ev, sop_id, "persyaratan")
    text_waktu = get_section_text(ev, sop_id, "waktu_penyelesaian")
    text_pelaksana = get_section_text(ev, sop_id, "pelaksana")
    if not text_req or not text_waktu:
        return records
    eids_req = get_evidence_ids(ev, sop_id, "persyaratan")
    eids_waktu = get_evidence_ids(ev, sop_id, "waktu_penyelesaian")
    page = get_page(ev, sop_id)
    records.append({
        "scenario_id": stable_id(sop_id, "conversational", "followup"),
        "category": "conversational",
        "difficulty": "intermediate",
        "question": "Dan berapa lama prosesnya?".format(title=title),
        "question_variants": [
            "Berapa lama waktu penyelesaiannya?",
            "Lama prosesnya berapa?",
        ],
        "conversation_context": [
            {"role": "user", "content": "Apa persyaratan layanan {title}?".format(title=title)},
            {"role": "assistant", "content": text_req},
            {"role": "user", "content": "Dan berapa lama prosesnya?"},
        ],
        "expected_answer": text_waktu,
        "required_facts": [text_waktu],
        "optional_facts": [text_pelaksana] if text_pelaksana else [],
        "forbidden_claims": [],
        "required_evidence_ids": eids_waktu,
        "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": "waktu_penyelesaian"}],
        "expected_behavior": "answer",
        "sop_ids": [sop_id],
    })
    return records


def analytical_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text = get_section_text(ev, sop_id, "persyaratan")
    if not text:
        return records
    eids = get_evidence_ids(ev, sop_id, "persyaratan")
    page = get_page(ev, sop_id)
    records.append({
        "scenario_id": stable_id(sop_id, "analytical", "persyaratan"),
        "category": "analytical",
        "difficulty": "advanced",
        "question": "Bagaimana persyaratan layanan {title} terkait kelengkapan berkas agar proses dapat dilanjutkan?".format(title=title),
        "expected_answer": text,
        "required_facts": [text],
        "optional_facts": [],
        "forbidden_claims": [],
        "required_evidence_ids": eids,
        "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": "persyaratan"}],
        "expected_behavior": "answer",
        "sop_ids": [sop_id],
    })
    return records


def case_based_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text_req = get_section_text(ev, sop_id, "persyaratan")
    text_kondisi = get_section_text(ev, sop_id, "kondisi_khusus")
    if not text_req:
        return records
    eids = get_evidence_ids(ev, sop_id, "persyaratan")
    eids_kondisi = get_evidence_ids(ev, sop_id, "kondisi_khusus")
    page = get_page(ev, sop_id)
    combined_text = text_req
    if text_kondisi:
        combined_text = text_req + " " + text_kondisi
        eids = eids + eids_kondisi
    records.append({
        "scenario_id": stable_id(sop_id, "case_based", "pemohon"),
        "category": "case_based",
        "difficulty": "advanced",
        "question": "Seorang pemohon tidak memenuhi salah satu persyaratan {title}. Apakah proses masih dapat dilanjutkan?".format(title=title),
        "expected_answer": combined_text if combined_text else text_req,
        "required_facts": [text_req] + ([text_kondisi] if text_kondisi else []),
        "optional_facts": [],
        "forbidden_claims": [],
        "required_evidence_ids": eids,
        "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": "persyaratan"}],
        "expected_behavior": "answer",
        "sop_ids": [sop_id],
    })
    return records


def procedural_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text = get_section_text(ev, sop_id, "prosedur")
    if not text:
        return records
    eids = get_evidence_ids(ev, sop_id, "prosedur")
    page = get_page(ev, sop_id)
    records.append({
        "scenario_id": stable_id(sop_id, "procedural", "tata_cara"),
        "category": "procedural",
        "difficulty": "intermediate",
        "question": "Jelaskan tata cara mengurus {title} dari awal hingga akhir.".format(title=title),
        "expected_answer": text,
        "required_facts": [text],
        "optional_facts": [],
        "forbidden_claims": [],
        "required_evidence_ids": eids,
        "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": "prosedur"}],
        "expected_behavior": "answer",
        "sop_ids": [sop_id],
    })
    return records


def conditional_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text_req = get_section_text(ev, sop_id, "persyaratan")
    text_kondisi = get_section_text(ev, sop_id, "kondisi_khusus")
    text_penolakan = get_section_text(ev, sop_id, "ketentuan_penolakan")
    if not text_req or not text_kondisi:
        return records
    eids = get_evidence_ids(ev, sop_id, "persyaratan")
    eids_kondisi = get_evidence_ids(ev, sop_id, "kondisi_khusus")
    page = get_page(ev, sop_id)
    combined_text = text_req
    if text_kondisi:
        combined_text = text_req + " " + text_kondisi
        eids = eids + eids_kondisi
    records.append({
        "scenario_id": stable_id(sop_id, "conditional", "kondisi"),
        "category": "conditional",
        "difficulty": "advanced",
        "question": "Bagaimana jika persyaratan layanan {title} tidak terpenuhi sepenuhnya?".format(title=title),
        "expected_answer": combined_text if combined_text else text_req,
        "required_facts": [text_req] + ([text_kondisi] if text_kondisi else []),
        "optional_facts": [],
        "forbidden_claims": [],
        "required_evidence_ids": eids,
        "expected_citations": [{"sop_id": sop_id, "pdf_page": page, "section": "persyaratan"}],
        "expected_behavior": "conditional_answer",
        "sop_ids": [sop_id],
    })
    return records


def multi_sop_qa(sop_a: str, sop_b: str, title_a: str, title_b: str,
                 ev: dict[str, list[dict[str, Any]]], idx: int) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    text_a = get_section_text(ev, sop_a, "persyaratan")
    text_b = get_section_text(ev, sop_b, "persyaratan")
    if not text_a or not text_b:
        return records
    eids_a = get_evidence_ids(ev, sop_a, "persyaratan")
    eids_b = get_evidence_ids(ev, sop_b, "persyaratan")
    page_a = get_page(ev, sop_a)
    page_b = get_page(ev, sop_b)
    records.append({
        "scenario_id": stable_id("multi", "multi_sop", f"{sop_a}_{sop_b}"),
        "category": "multi_sop",
        "difficulty": "advanced",
        "question": "Bandungkan persyaratan layanan {ta} dan layanan {tb}. Apa saja persyaratan masing-masing?".format(ta=title_a, tb=title_b),
        "expected_answer": "{a}. {b}.".format(a=text_a, b=text_b),
        "required_facts": [text_a, text_b],
        "optional_facts": [],
        "forbidden_claims": [],
        "required_evidence_ids": eids_a + eids_b,
        "expected_citations": [
            {"sop_id": sop_a, "pdf_page": page_a, "section": "persyaratan"},
            {"sop_id": sop_b, "pdf_page": page_b, "section": "persyaratan"},
        ],
        "expected_behavior": "answer",
        "sop_ids": [sop_a, sop_b],
    })
    return records


def ambiguity_qa(sop_id: str, title: str, ev: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    records.append({
        "scenario_id": stable_id(sop_id, "ambiguity_abstention", "tidak_tersedia"),
        "category": "ambiguity_abstention",
        "difficulty": "advanced",
        "question": "Biaya pengiriman {title} ke luar kota berapa rupiah?".format(title=title),
        "expected_answer": (
            "Maaf, informasi biaya pengiriman {title} ke luar kota tidak tersedia dalam "
            "SOP yang menjadi rujukan. Saya tidak dapat menjawab di luar evidence resmi."
        ).format(title=title),
        "required_facts": [],
        "optional_facts": [],
        "forbidden_claims": ["Biaya pengiriman dikenakan", "Gratis pengiriman"],
        "required_evidence_ids": [],
        "expected_citations": [],
        "expected_behavior": "abstention",
        "sop_ids": [sop_id],
    })
    return records


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def generate() -> dict[str, Any]:
    ev = load_evidence()
    try:
        from structured_sop_parser import parse_all_sops
        SOURCE_DIR = ROOT / "data" / "knowledge" / "source"
        sops = parse_all_sops(SOURCE_DIR, {}, {})
    except Exception as e:
        print(f"Gagal load structured_sop_parser: {e}")
        sops = {}

    sop_ids = sorted(ev.keys())
    all_records: list[dict[str, Any]] = []

    # Per-SOP categories
    per_sop_generators = [
        ("factual", factual_qa),
        ("semantic", semantic_qa),
        ("generative", generative_qa),
        ("conversational", conversational_qa),
        ("analytical", analytical_qa),
        ("case_based", case_based_qa),
        ("procedural", procedural_qa),
        ("conditional", conditional_qa),
    ]

    for sop_id in sop_ids:
        title = sops[sop_id].title if sop_id in sops else sop_id
        for cat, gen in per_sop_generators:
            target = CATEGORY_TARGET.get(cat, 1)
            # Generate multiple variants per SOP per category to reach target
            n_variants = max(1, target // len(sop_ids))
            for i in range(min(n_variants, 3)):
                if cat in ("conversational", "analytical", "case_based", "procedural", "conditional"):
                    recs = gen(sop_id, title, ev)
                else:
                    recs = gen(sop_id, title, ev, i)
                all_records.extend(recs)

    # Multi-SOP
    pairs = []
    for i in range(0, len(sop_ids) - 1, 2):
        pairs.append((sop_ids[i], sop_ids[i + 1]))
    multi_count = 0
    for (a, b) in pairs:
        if multi_count >= CATEGORY_TARGET["multi_sop"]:
            break
        title_a = sops[a].title if a in sops else a
        title_b = sops[b].title if b in sops else b
        recs = multi_sop_qa(a, b, title_a, title_b, ev, multi_count)
        all_records.extend(recs)
        multi_count += len(recs)

    # Ambiguity/abstention
    amb_count = 0
    for sop_id in sop_ids:
        if amb_count >= CATEGORY_TARGET["ambiguity_abstention"]:
            break
        title = sops[sop_id].title if sop_id in sops else sop_id
        recs = ambiguity_qa(sop_id, title, ev)
        all_records.extend(recs)
        amb_count += len(recs)

    # Deduplicate by normalized question + SOP
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for r in all_records:
        k = norm(r["question"]) + "||" + "|".join(sorted(r.get("sop_ids", [])))
        if k in seen:
            continue
        seen.add(k)
        unique.append(r)

    # If we still don't have enough, generate more factual/semantic variants
    if len(unique) < sum(CATEGORY_TARGET.values()):
        needed = sum(CATEGORY_TARGET.values()) - len(unique)
        print(f"Generating {needed} additional scenarios to reach target...")
        for sop_id in sop_ids:
            if len(unique) >= sum(CATEGORY_TARGET.values()):
                break
            title = sops[sop_id].title if sop_id in sops else sop_id
            for cat in ("factual", "semantic", "procedural"):
                if len(unique) >= sum(CATEGORY_TARGET.values()):
                    break
                    for i in range(3):
                        gen_map = {
                            "factual": factual_qa,
                            "semantic": semantic_qa,
                            "procedural": procedural_qa,
                        }
                        gen = gen_map[cat]
                        if cat == "procedural":
                            recs = gen(sop_id, title, ev)
                        else:
                            recs = gen(sop_id, title, ev, i + 10)
                    for r in recs:
                        k = norm(r["question"]) + "||" + "|".join(sorted(r.get("sop_ids", [])))
                        if k not in seen:
                            seen.add(k)
                            unique.append(r)
                            if len(unique) >= sum(CATEGORY_TARGET.values()):
                                break

    # Assign dataset_version, scenario_id final, validation_status, dataset_split
    for r in unique:
        r["dataset_version"] = "1.0.0"
        r["expected_intent"] = CATEGORY_INTENT.get(r["category"], "identitas_layanan")
        r["validation_status"] = "pending"
        r["question_variants"] = r.get("question_variants", [])
        r["conversation_context"] = r.get("conversation_context", [])

    # Partition: anti bocor
    def split_of(r: dict[str, Any]) -> str:
        core = norm(r["question"])[:40]
        first_sop = (r.get("sop_ids") or ["multi"])[0]
        hex_part = split_key(first_sop, r["category"], core)
        if hex_part.startswith("QA-"):
            hex_part = hex_part[3:]
        bucket = int(hex_part, 16) % 3
        return {0: "development", 1: "validation", 2: "holdout"}[bucket]

    for r in unique:
        r["dataset_split"] = split_of(r)

    dev = [r for r in unique if r["dataset_split"] == "development"]
    val = [r for r in unique if r["dataset_split"] == "validation"]
    hol = [r for r in unique if r["dataset_split"] == "holdout"]

    from collections import Counter
    cat_counts = Counter(r["category"] for r in unique)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": "1.0.0",
        "total_scenarios": len(unique),
        "category_distribution": dict(cat_counts),
        "target_distribution": CATEGORY_TARGET,
        "sop_count": len(sop_ids),
        "splits": {
            "development": len(dev),
            "validation": len(val),
            "holdout": len(hol),
        },
        "evidence_records": sum(len(v) for v in ev.values()),
        "files": {
            "dataset": str(DATASET_PATH),
            "development": str(DEV_PATH),
            "validation": str(VAL_PATH),
            "holdout": str(HOLDOUT_PATH),
        },
    }

    def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
        with path.open("w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    write_jsonl(DATASET_PATH, unique)
    write_jsonl(DEV_PATH, dev)
    write_jsonl(VAL_PATH, val)
    write_jsonl(HOLDOUT_PATH, hol)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Generated {len(unique)} scenarios")
    print(f"Categories: {dict(cat_counts)}")
    print(f"Splits: dev={len(dev)}, val={len(val)}, holdout={len(hol)}")
    print(f"Files: {DATASET_PATH}, {DEV_PATH}, {VAL_PATH}, {HOLDOUT_PATH}")
    return manifest


if __name__ == "__main__":
    generate()
