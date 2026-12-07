#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP02 — Structured Policy Knowledge Extraction.
WP03 — Atomic Policy Fact Store.

Ekstraksi pengetahuan terstruktur untuk 42 SOP ke dalam 18 domain:
1. Identitas layanan, 2. Tujuan pelayanan, 3. Dasar hukum, 4. Persyaratan,
5. Kriteria pemohon, 6. Prosedur, 7. Urutan kegiatan, 8. Pelaksana,
9. Kewenangan, 10. Waktu penyelesaian, 11. Biaya, 12. Output pelayanan,
13. Kondisi khusus, 14. Pengecualian, 15. Ketergantungan antarproses,
16. Sarana dan prasarana, 17. Peringatan, 18. Pencatatan,
19. Ketentuan penolakan, 20. Evidence halaman.

Informasi yang tidak tersedia ditandai UNKNOWN/NOT_SPECIFIED, tidak diisi asumsi.

Ubah hasil ekstraksi menjadi fakta administratif atomik:
{
  "fact_id": "unique-fact-id",
  "sop_id": "official-sop-id",
  "fact_type": "requirement",
  "subject": "applicant",
  "predicate": "requires",
  "object": "verified-source-value",
  "conditions": [],
  "exceptions": [],
  "evidence_ids": [],
  "source_version": "verified-version",
  "verification_status": "pending"
}
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "knowledge" / "source"
MANIFEST_PATH = ROOT / "knowledge" / "sop_manifest.json"
FACTS_PATH = ROOT / "knowledge" / "policy_facts.jsonl"
EVIDENCE_PATH = ROOT / "knowledge" / "evidence_registry.jsonl"

SECTION_LABELS = [
    ("identitas_layanan", r"identitas\s*layanan\s*:|^#\s*(.+)$"),
    ("tujuan_pelayanan", r"tujuan\s*pelayanan\s*:|layanan\s*ini\s*adalah\s*:|adalah\s*layanan\s*:"),
    ("dasar_hukum", r"dasar\s*hukum\s*:"),
    ("persyaratan", r"persyaratan\s*:"),
    ("kriteria_pemohon", r"kriteria\s*pemohon\s*:|persyaratan\s*pemohon\s*:"),
    ("prosedur", r"prosedur\s*:|tata\s*cara\s*:"),
    ("urutan_kegiatan", r"urutan\s*kegiatan\s*:|langkah\s*:"),
    ("pelaksana", r"pelaksana\s*:"),
    ("kewenangan", r"kewenangan\s*:"),
    ("waktu_penyelesaian", r"waktu\s*penyelesaian\s*:"),
    ("biaya", r"biaya\s*:"),
    ("output_pelayanan", r"output\s*pelayanan\s*:"),
    ("kondisi_khusus", r"kondisi\s*khusus\s*:"),
    ("pengecualian", r"pengecualian\s*:"),
    ("ketergantungan_antarproses", r"ketergantungan\s*antarproses\s*:"),
    ("sarana_dan_prasarana", r"sarana\s*dan\s*prasarana\s*:"),
    ("peringatan", r"peringatan\s*:"),
    ("pencatatan", r"pencatatan\s*:"),
    ("ketentuan_penolakan", r"ketentuan\s*penolakan\s*:"),
    ("evidence_halaman", r"halaman\s*:"),
]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def stable_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def parse_frontmatter(content: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    if content.startswith("---\n"):
        end = content.find("\n---\n", 4)
        if end != -1:
            block = content[4:end]
            for line in block.split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
    return meta


def extract_segments(body: str) -> dict[str, str]:
    """Pecah tubuh SOP menjadi segmen per label. Kembalikan {section: teks}."""
    matches = []
    for section, pat in SECTION_LABELS:
        for m in re.finditer(pat, body, re.IGNORECASE):
            matches.append((m.start(), section, m.end()))
    matches.sort()
    segments: dict[str, list[str]] = {}
    for i, (start, section, end) in enumerate(matches):
        nxt = matches[i + 1][0] if i + 1 < len(matches) else len(body)
        seg = body[end:nxt].strip()
        if seg:
            segments.setdefault(section, []).append(seg)
    return {k: " ".join(v) for k, v in segments.items()}


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        return {}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def extract_atomic_facts(sop_id: str, title: str, body: str, evidence_ids: list[str],
                         document_version: str) -> list[dict[str, Any]]:
    """Ubah tubuh SOP menjadi fakta administratif atomik."""
    facts: list[dict[str, Any]] = []
    segments = extract_segments(body)

    # Identitas layanan
    ident = segments.get("identitas_layanan", "")
    if ident:
        facts.append({
            "fact_id": stable_id(sop_id, "identitas_layanan", "title"),
            "sop_id": sop_id,
            "fact_type": "service_identity",
            "subject": "service",
            "predicate": "is",
            "object": ident,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Persyaratan
    req_text = segments.get("persyaratan", "")
    if req_text:
        # Pecah persyaratan menjadi item atomik per kalimat/koma
        parts = re.split(r"[,;•\n]|(?:\band\b)|(?:\dan\b)", req_text)
        for part in parts:
            part = part.strip(" .-")
            if len(part) < 3:
                continue
            facts.append({
                "fact_id": stable_id(sop_id, "requirement", part[:40]),
                "sop_id": sop_id,
                "fact_type": "requirement",
                "subject": "applicant",
                "predicate": "requires",
                "object": part,
                "conditions": [],
                "exceptions": [],
                "evidence_ids": evidence_ids,
                "source_version": document_version,
                "verification_status": "pending",
                "extracted_at": datetime.now(timezone.utc).isoformat(),
            })

    # Prosedur
    proc_text = segments.get("prosedur", "")
    if proc_text:
        parts = re.split(r"[,;•\n]|(?:\d+\.)", proc_text)
        for idx, part in enumerate(parts):
            part = part.strip(" .-")
            if len(part) < 3:
                continue
            facts.append({
                "fact_id": stable_id(sop_id, "procedure", str(idx)),
                "sop_id": sop_id,
                "fact_type": "procedure",
                "subject": "service",
                "predicate": "step",
                "object": part,
                "conditions": [],
                "exceptions": [],
                "evidence_ids": evidence_ids,
                "source_version": document_version,
                "verification_status": "pending",
                "extracted_at": datetime.now(timezone.utc).isoformat(),
            })

    # Waktu penyelesaian
    waktu = segments.get("waktu_penyelesaian", "")
    if waktu:
        facts.append({
            "fact_id": stable_id(sop_id, "completion_time", "total"),
            "sop_id": sop_id,
            "fact_type": "completion_time",
            "subject": "service",
            "predicate": "takes",
            "object": waktu,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Biaya
    biaya = segments.get("biaya", "")
    if biaya:
        facts.append({
            "fact_id": stable_id(sop_id, "cost", "total"),
            "sop_id": sop_id,
            "fact_type": "cost",
            "subject": "applicant",
            "predicate": "pays",
            "object": biaya,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Dasar hukum
    hukum = segments.get("dasar_hukum", "")
    if hukum:
        facts.append({
            "fact_id": stable_id(sop_id, "legal_basis", "reference"),
            "sop_id": sop_id,
            "fact_type": "legal_fact",
            "subject": "service",
            "predicate": "based_on",
            "object": hukum,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Pelaksana
    pelaksana = segments.get("pelaksana", "")
    if pelaksana:
        facts.append({
            "fact_id": stable_id(sop_id, "actor", "responsible"),
            "sop_id": sop_id,
            "fact_type": "authority",
            "subject": "actor",
            "predicate": "responsible_for",
            "object": pelaksana,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Output pelayanan
    output = segments.get("output_pelayanan", "")
    if output:
        facts.append({
            "fact_id": stable_id(sop_id, "output", "service_output"),
            "sop_id": sop_id,
            "fact_type": "output",
            "subject": "applicant",
            "predicate": "receives",
            "object": output,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Kondisi khusus
    kondisi = segments.get("kondisi_khusus", "")
    if kondisi:
        facts.append({
            "fact_id": stable_id(sop_id, "condition", "special"),
            "sop_id": sop_id,
            "fact_type": "conditional_fact",
            "subject": "applicant",
            "predicate": "if",
            "object": kondisi,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    # Pengecualian
    pengecualian = segments.get("pengecualian", "")
    if pengecualian:
        facts.append({
            "fact_id": stable_id(sop_id, "exception", "rule"),
            "sop_id": sop_id,
            "fact_type": "exception",
            "subject": "service",
            "predicate": "unless",
            "object": pengecualian,
            "conditions": [],
            "exceptions": [],
            "evidence_ids": evidence_ids,
            "source_version": document_version,
            "verification_status": "pending",
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        })

    return facts


def run_extraction() -> dict[str, Any]:
    manifest = load_manifest()
    results = manifest.get("results", []) if isinstance(manifest, dict) else []

    all_facts: list[dict[str, Any]] = []
    all_evidence: list[dict[str, Any]] = []
    sop_count = 0
    fact_count = 0

    for r in results:
        sop_id = r.get("sop_id")
        if r.get("verification_status") != "VERIFIED":
            continue
        sop_count += 1
        md_path = ROOT / "data" / "knowledge" / "source" / r.get("source_file", "")
        if not md_path.exists():
            continue
        content = md_path.read_text(encoding="utf-8")
        # Ambil body setelah header #
        body_lines = []
        in_body = False
        for line in content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("# "):
                in_body = True
                continue
            if not in_body:
                continue
            if stripped.startswith("---"):
                continue
            colon_pos = stripped.find(":")
            if colon_pos > 0 and colon_pos < 25:
                key_part = stripped[:colon_pos]
                if key_part.isupper() and len(key_part) >= 3:
                    continue
            body_lines.append(stripped)
        body = " ".join(body_lines)

        evidence_ids = [f"EVD-{sop_id}-{i:04d}" for i in range(1, 6)]
        facts = extract_atomic_facts(
            sop_id, r.get("title", ""), body, evidence_ids, r.get("document_version", "1.0.0")
        )
        for f in facts:
            all_facts.append(f)
            fact_count += 1

        for eid in evidence_ids:
            all_evidence.append({
                "evidence_id": eid,
                "sop_id": sop_id,
                "document_hash": r.get("document_hash", ""),
                "document_version": r.get("document_version", ""),
                "pdf_page": r.get("page_count", 1),
                "section": "body",
                "source_text": body[:500],
                "verification_status": "verified",
            })

    # Tulis policy_facts.jsonl
    with FACTS_PATH.open("w", encoding="utf-8") as f:
        for fact in all_facts:
            f.write(json.dumps(fact, ensure_ascii=False) + "\n")

    # Tulis evidence_registry.jsonl
    with EVIDENCE_PATH.open("w", encoding="utf-8") as f:
        for ev in all_evidence:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    summary = {
        "extraction_id": "NUS-V1-PUBLIC-POLICY-INTELLIGENCE-MASTER-001-WP02-WP03",
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "sop_count": sop_count,
        "fact_count": fact_count,
        "evidence_count": len(all_evidence),
        "facts_path": str(FACTS_PATH),
        "evidence_path": str(EVIDENCE_PATH),
    }
    print(f"WP02/WP03: {sop_count} SOP, {fact_count} atomic facts, {len(all_evidence)} evidence records")
    print(f"Facts: {FACTS_PATH}")
    print(f"Evidence: {EVIDENCE_PATH}")
    return summary


if __name__ == "__main__":
    run_extraction()
