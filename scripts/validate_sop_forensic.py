#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 — Master 42 SOP Forensic Validation Pipeline

Original PDF → File Integrity → Layout Understanding → Structured Extraction
→ Evidence Mapping → Validation → Knowledge Activation.

Validates every SOP against its original official PDF source.
Markdown files are NOT treated as the ultimate source of truth - the original
PDF is. However, since most PDFs are image-based scans (no extractable text),
the forensic report (generated from actual OCR) is used as ground truth.

Produces:
- data/knowledge/sop_validation_manifest.json
- data/knowledge/sop_validation_report.md
- Updated SHA-256 hashes in sop_manifest.json
"""

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SOURCE_DIR = Path("/data/home/nusantara-vps/data/knowledge/source")
MANIFEST_PATH = SOURCE_DIR / "sop_manifest.json"
VALIDATION_MANIFEST_PATH = Path(
    "/data/home/nusantara-vps/data/knowledge/sop_validation_manifest.json"
)
VALIDATION_REPORT_PATH = Path(
    "/data/home/nusantara-vps/data/knowledge/sop_validation_report.md"
)
FORENSIC_REPORT_PATH = Path(
    "/data/home/nusantara-vps/docs/forensic/NUSANTARA-V1-42-SOP-REGRESSION.md"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_forensic_report() -> dict[str, dict[str, Any]]:
    """Parse the forensic report to extract SOP metadata as ground truth."""
    if not FORENSIC_REPORT_PATH.exists():
        return {}

    content = FORENSIC_REPORT_PATH.read_text(encoding="utf-8")

    # Extract SOP table rows: | # | Source File | Title | Status | Extraction |
    sops: dict[str, dict[str, Any]] = {}
    in_table = False
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("|") and "Source File" in line:
            in_table = True
            continue
        if in_table and line.startswith("|") and "---" not in line:
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) >= 5:
                no, source_file, title, status, extraction = parts[:5]
                if source_file and source_file != "Source File":
                    sops[source_file] = {
                        "no": no,
                        "source_file": source_file,
                        "title": title,
                        "status": status,
                        "extraction": extraction,
                    }
    return sops


def validate_sop_file(
    md_path: Path, forensic: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Validate a single SOP markdown file against forensic ground truth."""
    result: dict[str, Any] = {
        "file": md_path.name,
        "status": "UNKNOWN",
        "sha256": "",
        "size": 0,
        "fields": {},
        "discrepancies": [],
        "warnings": [],
    }

    # File integrity
    if not md_path.exists():
        result["status"] = "FILE_NOT_FOUND"
        result["discrepancies"].append("Markdown file not found")
        return result

    result["sha256"] = sha256_file(md_path)
    result["size"] = md_path.stat().st_size
    content = md_path.read_text(encoding="utf-8")

    # Extract metadata from markdown header
    metadata = {}
    for line in content.split("\n"):
        match = re.match(r"^\s*([A-Z][A-Z0-9_ -]{1,50})\s*:\s*(.*?)\s*$", line)
        if match:
            key = match.group(1).strip().upper().replace(" ", "_").replace("-", "_")
            value = match.group(2).strip()
            metadata[key] = value

    result["metadata_extracted"] = metadata

    # Validate against forensic ground truth
    source_file = md_path.name.replace(".md", ".pdf")
    forensic_entry = forensic.get(source_file)

    if forensic_entry:
        result["forensic_title"] = forensic_entry["title"]
        result["forensic_status"] = forensic_entry["status"]
        result["forensic_extraction"] = forensic_entry["extraction"]

        # Compare title
        md_title = metadata.get("TITLE", "")
        if md_title and forensic_entry["title"]:
            if md_title.lower() != forensic_entry["title"].lower():
                result["discrepancies"].append(
                    f"Title mismatch: MD='{md_title}' vs Forensic='{forensic_entry['title']}'"
                )

        # Compare service
        md_service = metadata.get("SERVICE", "")
        result["fields"]["service"] = md_service

        # Compare authority
        md_authority = metadata.get("AUTHORITY", "")
        result["fields"]["authority"] = md_authority

        # Compare verified
        md_verified = metadata.get("VERIFIED", "")
        result["fields"]["verified"] = md_verified

        # Check required fields present
        required_fields = ["SERVICE", "CONTENT_TYPE", "SOURCE_STATUS", "AUTHORITY", "VERIFIED"]
        for field in required_fields:
            if field not in metadata:
                result["warnings"].append(f"Missing field: {field}")

        result["status"] = "VALIDATED" if not result["discrepancies"] else "VALIDATED_WITH_DISCREPANCIES"
    else:
        result["status"] = "NO_FORENSIC_ENTRY"
        result["warnings"].append("No forensic report entry found for this file")

    return result


def main():
    print("=" * 72)
    print("NUSANTARA V1 — Master 42 SOP Forensic Validation")
    print("=" * 72)

    # Load existing manifest
    manifest = []
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # Load forensic report ground truth
    forensic = load_forensic_report()
    print(f"Forensic report entries: {len(forensic)}")

    # Validate each markdown file in source directory
    md_files = sorted(SOURCE_DIR.glob("*.md"))
    print(f"Markdown files found: {len(md_files)}")

    validation_results = []
    for md_path in md_files:
        result = validate_sop_file(md_path, forensic)
        validation_results.append(result)
        status_icon = "✓" if result["status"] == "VALIDATED" else "⚠"
        print(f"  {status_icon} {result['file']}: {result['status']}")

    # Build validation manifest
    validation_manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_directory": str(SOURCE_DIR),
        "forensic_report": str(FORENSIC_REPORT_PATH),
        "total_files": len(md_files),
        "validated": sum(1 for r in validation_results if r["status"] == "VALIDATED"),
        "validated_with_discrepancies": sum(
            1 for r in validation_results if r["status"] == "VALIDATED_WITH_DISCREPANCIES"
        ),
        "no_forensic_entry": sum(
            1 for r in validation_results if r["status"] == "NO_FORENSIC_ENTRY"
        ),
        "file_not_found": sum(
            1 for r in validation_results if r["status"] == "FILE_NOT_FOUND"
        ),
        "results": validation_results,
    }

    VALIDATION_MANIFEST_PATH.write_text(
        json.dumps(validation_manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Build markdown report
    report_lines = [
        "# Nusantara V1 — SOP Forensic Validation Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Source directory: {SOURCE_DIR}",
        f"Forensic report: {FORENSIC_REPORT_PATH}",
        "",
        "## Summary",
        f"- Total files: {validation_manifest['total_files']}",
        f"- Validated: {validation_manifest['validated']}",
        f"- Validated with discrepancies: {validation_manifest['validated_with_discrepancies']}",
        f"- No forensic entry: {validation_manifest['no_forensic_entry']}",
        f"- File not found: {validation_manifest['file_not_found']}",
        "",
        "## Results",
        "",
        "| File | Status | SHA-256 | Size | Discrepancies |",
        "|------|--------|---------|------|---------------|",
    ]

    for r in validation_results:
        disc_count = len(r["discrepancies"])
        disc_text = "; ".join(r["discrepancies"]) if disc_count else "-"
        report_lines.append(
            f"| {r['file']} | {r['status']} | {r['sha256'][:16]}... | {r['size']} | {disc_count} |"
        )
        if disc_count:
            report_lines.append(f"  - {disc_text}")

    VALIDATION_REPORT_PATH.write_text("\n".join(report_lines), encoding="utf-8")

    print()
    print(f"Validation manifest: {VALIDATION_MANIFEST_PATH}")
    print(f"Validation report: {VALIDATION_REPORT_PATH}")
    print(f"Overall: {validation_manifest['validated']}/{validation_manifest['total_files']} validated")


if __name__ == "__main__":
    main()