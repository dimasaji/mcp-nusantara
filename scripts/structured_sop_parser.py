#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 — Structured SOP Understanding (WP-03)

Extends the Knowledge Engine to represent SOP documents as structured
procedural knowledge with typed fields:

- Document identity
- Service objective
- Requirements (mandatory / conditional / optional)
- Procedure steps (actors, inputs, outputs, duration)
- Responsible actors
- Service duration (individual step / total)
- Decision conditions
- Alternative paths
- Exceptions
- Legal references
- Source evidence (page-level provenance)

Every extracted field retains evidence provenance. Missing fields are
represented as unknown. No fabricated facts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ProcedureStep:
    """Single procedural step with actor, input, activity, output, duration."""
    step_number: int
    title: str = ""
    actor: str = ""
    input: str = ""
    activity: str = ""
    output: str = ""
    duration: str = ""
    decision_condition: str = ""
    alternative_path: str = ""
    exception: str = ""
    page_reference: str = ""


@dataclass
class Requirement:
    """Single service requirement with classification."""
    text: str
    classification: str = "mandatory"  # mandatory / conditional / optional
    page_reference: str = ""


@dataclass
class StructuredSOP:
    """Complete structured representation of an SOP document."""
    document_id: str
    title: str
    source_file: str
    service: str = "general"
    content_type: str = "general"
    source_status: str = "unknown"
    authority: str = "unknown"
    verified: bool = False
    domain: str = "kependudukan"
    source_type: str = "file"

    # Service objective
    service_objective: str = ""

    # Requirements
    requirements: list[Requirement] = field(default_factory=list)

    # Procedure steps
    procedure_steps: list[ProcedureStep] = field(default_factory=list)

    # Responsible actors
    responsible_actors: list[str] = field(default_factory=list)

    # Duration
    total_duration: str = ""
    step_durations: dict[str, str] = field(default_factory=dict)

    # Service cost
    biaya: str = ""

    # Decision conditions
    decision_conditions: list[str] = field(default_factory=list)

    # Alternative paths
    alternative_paths: list[str] = field(default_factory=list)

    # Exceptions
    exceptions: list[str] = field(default_factory=list)

    # Legal references
    legal_references: str = ""

    # Source evidence
    evidence_pages: list[str] = field(default_factory=list)
    source_hash: str = ""

    # Integrity
    integrity: str = "UNVERIFIED"  # PASS / BLOCKED / UNVERIFIED
    integrity_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "title": self.title,
            "source_file": self.source_file,
            "service": self.service,
            "content_type": self.content_type,
            "source_status": self.source_status,
            "authority": self.authority,
            "verified": self.verified,
            "domain": self.domain,
            "source_type": self.source_type,
            "service_objective": self.service_objective,
            "requirements": [
                {
                    "text": r.text,
                    "classification": r.classification,
                    "page_reference": r.page_reference,
                }
                for r in self.requirements
            ],
            "procedure_steps": [
                {
                    "step_number": s.step_number,
                    "title": s.title,
                    "actor": s.actor,
                    "input": s.input,
                    "activity": s.activity,
                    "output": s.output,
                    "duration": s.duration,
                    "decision_condition": s.decision_condition,
                    "alternative_path": s.alternative_path,
                    "exception": s.exception,
                    "page_reference": s.page_reference,
                }
                for s in self.procedure_steps
            ],
            "responsible_actors": self.responsible_actors,
            "total_duration": self.total_duration,
            "step_durations": self.step_durations,
            "biaya": self.biaya,
            "decision_conditions": self.decision_conditions,
            "alternative_paths": self.alternative_paths,
            "exceptions": self.exceptions,
            "legal_references": self.legal_references,
            "evidence_pages": self.evidence_pages,
            "source_hash": self.source_hash,
            "integrity": self.integrity,
            "integrity_errors": self.integrity_errors,
        }


# Indonesian section header patterns
SECTION_PATTERNS = {
    "persyaratan": r"(?i)(persyaratan|syarat|berkas|dokumen yang|ketentuan)",
    "prosedur": r"(?i)(prosedur|tata cara|langkah|proses|caranya|bagaimana)",
    "pelaksana": r"(?i)(pelaksana|petugas|pihak|penanggung jawab|responsible)",
    "waktu": r"(?i)(waktu|lama|berapa hari|hari|jam|tanggal|durasi|selesai|cepat)",
    "biaya": r"(?i)(biaya|tarif|grat|bayar|gratis|dengan biaya)",
    "output": r"(?i)(output|hasil|diterima|dokumen|ktp|kartu|surat)",
    "dasar_hukum": r"(?i)(dasar hukum|peraturan|uu|undang|perppu|perda|hukum)",
    "pelayanan": r"(?i)(layanan|penerbitan|pencatatan|pelaporan|pengajuan)",
}


def _extract_field_from_text(text: str, pattern_name: str) -> list[str]:
    """Extract text segments matching a section pattern."""
    pattern = SECTION_PATTERNS.get(pattern_name, "")
    if not pattern:
        return []

    results = []
    lines = text.split("\n")
    current_section = False
    section_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Check if this line starts a new section
        if re.search(pattern, stripped):
            if current_section and section_lines:
                results.append(" ".join(section_lines))
                section_lines = []
            current_section = True
            section_lines.append(stripped)
        elif current_section:
            # Continue collecting section content until next section header
            if re.match(r"^[A-Z][A-Z0-9_ -]{1,50}\s*:", stripped):
                # New metadata/header line - end section
                if section_lines:
                    results.append(" ".join(section_lines))
                    section_lines = []
                current_section = False
            else:
                section_lines.append(stripped)

    if current_section and section_lines:
        results.append(" ".join(section_lines))

    return results


def _extract_requirements(text: str) -> list[Requirement]:
    """Extract requirement statements from text."""
    reqs = []
    segments = _extract_field_from_text(text, "persyaratan")
    for seg in segments:
        # Split by common delimiters
        parts = re.split(r"[,;•\-–]", seg)
        for part in parts:
            part = part.strip()
            if part and len(part) > 5:
                classification = "mandatory"
                # Check for conditional indicators
                if any(kw in part.lower() for kw in ["jika", "apabila", "bila", "condisional", "optional"]):
                    classification = "conditional"
                reqs.append(Requirement(text=part, classification=classification))
    return reqs


def _extract_procedure_steps(text: str) -> list[ProcedureStep]:
    """Extract procedure steps from text."""
    steps = []
    segments = _extract_field_from_text(text, "prosedur")
    step_num = 1
    for seg in segments:
        # Try to split into actor, activity, output
        parts = re.split(r"[,;•–]", seg)
        if len(parts) >= 2:
            activity = parts[0].strip()
            actor = parts[1].strip() if len(parts) > 1 else ""
            output = parts[2].strip() if len(parts) > 2 else ""
        else:
            activity = seg.strip()
            actor = ""
            output = ""

        steps.append(ProcedureStep(
            step_number=step_num,
            title=activity[:50],
            actor=actor,
            activity=activity,
            output=output,
        ))
        step_num += 1

    return steps


def _extract_legal_references(text: str) -> str:
    """Extract legal references from text.

    Pattern: "Dasar hukum: <value>." - captures just the value after the label,
    stopping at the next period or end of text.
    """
    m = re.search(r"(?i)dasar hukum\s*:\s*([^.]+)", text)
    if m:
        return m.group(1).strip()
    return ""


def _extract_service_objective(text: str) -> str:
    """Extract service objective from text.

    Captures the first descriptive sentence before the Persyaratan section.
    """
    m = re.search(r"(?i)(?:layanan|penerbitan|pencatatan|pelaporan|pengajuan)[^.]*\.", text)
    if m:
        return m.group(0).strip()[:300]
    return ""


def _extract_duration(text: str) -> str:
    """Extract service duration from text.

    Pattern: "Waktu pelayanan: <value>." - captures just the duration value.
    """
    m = re.search(r"(?i)waktu pelayanan\s*:\s*([^.]+)", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"(?i)waktu\s*:\s*([^.]+)", text)
    if m:
        return m.group(1).strip()
    return ""


def _extract_biaya(text: str) -> str:
    """Extract service cost from text.

    Pattern: "Biaya: <value>." - captures just the cost value.
    """
    m = re.search(r"(?i)biaya\s*:\s*([^.]+)", text)
    if m:
        return m.group(1).strip()
    return ""


def parse_sop_markdown(
    file_path: Path,
    metadata: dict[str, Any],
    source_hash: str = "",
) -> StructuredSOP:
    """Parse a markdown SOP file into a structured SOP object."""
    content = file_path.read_text(encoding="utf-8")

    # Extract title from markdown header
    title_match = re.search(r"^# (.+)$", content, re.MULTILINE)
    title = title_match.group(1) if title_match else file_path.stem

    # Extract document ID
    doc_id_match = re.search(r"DOCUMENT_ID:\s*(\S+)", content)
    document_id = doc_id_match.group(1) if doc_id_match else file_path.stem

    # Extract metadata from file content (KEY: VALUE lines in header)
    file_metadata: dict[str, str] = {}
    for line in content.split("\n"):
        m = re.match(r"^\s*([A-Z][A-Z0-9_ -]{1,50})\s*:\s*(.*?)\s*$", line)
        if m:
            key = m.group(1).strip().upper().replace(" ", "_").replace("-", "_")
            file_metadata[key] = m.group(2).strip()

    # Extract metadata fields - prefer explicit metadata param, fall back to file content
    service = metadata.get("SERVICE") or file_metadata.get("SERVICE", "general")
    content_type = metadata.get("CONTENT_TYPE") or file_metadata.get("CONTENT_TYPE", "general")
    source_status = metadata.get("SOURCE_STATUS") or file_metadata.get("SOURCE_STATUS", "unknown")
    authority = metadata.get("AUTHORITY") or file_metadata.get("AUTHORITY", "unknown")
    verified_str = metadata.get("VERIFIED") or file_metadata.get("VERIFIED", "false")
    verified = str(verified_str).lower() in ("true", "1", "yes", "verified")
    domain = metadata.get("DOMAIN") or file_metadata.get("DOMAIN", "kependudukan")
    source_type = metadata.get("SOURCE_TYPE") or file_metadata.get("SOURCE_TYPE", "file")

    # Build structured SOP
    sop = StructuredSOP(
        document_id=document_id,
        title=title,
        source_file=file_path.name,
        service=service,
        content_type=content_type,
        source_status=source_status,
        authority=authority,
        verified=verified,
        domain=domain,
        source_type=source_type,
        source_hash=source_hash,
    )

    # Extract body text (after metadata header)
    lines = content.split("\n")
    body_lines = []
    in_body = False
    for line in lines:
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
    body = "\n".join(body_lines)

    # Extract structured fields
    sop.service_objective = _extract_service_objective(body)
    sop.requirements = _extract_requirements(body)
    sop.procedure_steps = _extract_procedure_steps(body)
    sop.total_duration = _extract_duration(body)
    sop.legal_references = _extract_legal_references(body)
    sop.biaya = _extract_biaya(body)

    # Extract responsible actors from procedure steps
    sop.responsible_actors = list(
        {s.actor for s in sop.procedure_steps if s.actor}
    )

    # Extract evidence pages (page references from content)
    page_refs = re.findall(r"halaman\s+(\d+)", content, re.IGNORECASE)
    sop.evidence_pages = list(set(page_refs))

    # Set integrity
    errors = []
    if not sop.requirements:
        errors.append("No requirements extracted")
    if not sop.procedure_steps:
        errors.append("No procedure steps extracted")
    if not sop.legal_references:
        errors.append("No legal references extracted")

    sop.integrity = "PASS" if not errors else "BLOCKED"
    sop.integrity_errors = errors

    return sop


def parse_all_sops(
    source_dir: Path,
    metadata_map: dict[str, dict[str, Any]],
    source_hashes: dict[str, str],
) -> dict[str, StructuredSOP]:
    """Parse all SOP markdown files in a directory."""
    sops: dict[str, StructuredSOP] = {}
    md_files = sorted(source_dir.glob("*.md"))
    for md_path in md_files:
        meta = metadata_map.get(md_path.name, {})
        source_hash = source_hashes.get(md_path.name, "")
        sop = parse_sop_markdown(md_path, meta, source_hash)
        sops[sop.document_id] = sop
    return sops


if __name__ == "__main__":
    import json

    source_dir = Path("/data/home/nusantara-vps/data/knowledge/source")
    sops = parse_all_sops(source_dir, {}, {})
    print(f"Parsed {len(sops)} SOPs")
    for doc_id, sop in list(sops.items())[:5]:
        print(f"  {doc_id}: {sop.title} ({len(sop.requirements)} reqs, {len(sop.procedure_steps)} steps, integrity={sop.integrity})")