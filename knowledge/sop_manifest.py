#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP01 — Evidence Integrity for 42 SOP.
Verifikasi seluruh 42 SOP terhadap PDF asli. Setiap dokumen wajib memiliki:
- SOP ID, Judul resmi, Versi, Status berlaku, Tanggal berlaku, Unit pemilik,
  SHA-256, Jumlah halaman, Lokasi file sumber, Status ekstraksi, Status verifikasi,
  Klasifikasi akses.

Jika PDF tidak ditemukan (misal PIAK-02, PIAK-04): tetapkan NEEDS_EVIDENCE,
jangan membuat evidence sintetis, jangan menandai VERIFIED, dan catat blocker.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "data" / "knowledge" / "source"
MANIFEST_PATH = ROOT / "knowledge" / "sop_manifest.json"

try:
    import fitz  # type: ignore
    HAS_FITZ = True
except Exception:
    HAS_FITZ = False


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def pdf_page_count(pdf_path: Path) -> int:
    if not HAS_FITZ or not pdf_path.exists():
        return 0
    try:
        with fitz.open(str(pdf_path)) as doc:
            return doc.page_count
    except Exception:
        return 0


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


def audit_sop(md_path: Path) -> dict[str, Any]:
    sop_id = md_path.stem
    content = md_path.read_text(encoding="utf-8")
    meta = parse_frontmatter(content)
    pdf_path = SOURCE_DIR / (md_path.stem + ".pdf")
    document_hash = sha256_file(pdf_path) if pdf_path.exists() else ""
    page_count = pdf_page_count(pdf_path)
    file_exists = pdf_path.exists()

    # Revision/versi dari frontmatter
    document_version = meta.get("REVISI", "1.0.0")
    source_status = meta.get("SOURCE_STATUS", "unknown")
    authority = meta.get("AUTHORITY", "unknown")
    service = meta.get("SERVICE", "general")
    domain = meta.get("DOMAIN", "kependudukan")
    source_type = meta.get("SOURCE_TYPE", "file")
    verified = str(meta.get("VERIFIED", "false")).lower() in ("true", "1", "yes", "verified")

    # Verified status gabungan: file ada, hash dapat dihitung, dan frontmatter verified
    if not file_exists:
        verification_status = "NEEDS_EVIDENCE"
        integrity = "BLOCKED"
        integrity_errors = ["PDF source file tidak tersedia"]
    elif not document_hash:
        verification_status = "REVIEW_REQUIRED"
        integrity = "BLOCKED"
        integrity_errors = ["SHA-256 tidak dapat dihitung"]
    elif page_count == 0:
        verification_status = "REVIEW_REQUIRED"
        integrity = "REVIEW"
        integrity_errors = ["Jumlah halaman PDF tidak dapat ditentukan"]
    elif not verified:
        verification_status = "REVIEW_REQUIRED"
        integrity = "REVIEW"
        integrity_errors = ["VERIFIED tidak diatur dalam frontmatter"]
    else:
        verification_status = "VERIFIED"
        integrity = "PASS"
        integrity_errors = []

    # Judul resmi dari header markdown
    title_match = __import__("re").search(r"^# (.+)$", content, __import__("re").MULTILINE)
    title = title_match.group(1) if title_match else md_path.stem

    return {
        "sop_id": sop_id,
        "title": title,
        "source_file": md_path.name,
        "pdf_file": md_path.stem + ".pdf",
        "document_id": f"DOC-{hashlib.sha256((sop_id + document_hash).encode()).hexdigest()[:16]}",
        "document_version": document_version,
        "document_hash": document_hash,
        "page_count": page_count,
        "source_file_path": str(md_path),
        "pdf_file_path": str(pdf_path),
        "file_exists": file_exists,
        "service": service,
        "domain": domain,
        "source_type": source_type,
        "source_status": source_status,
        "authority": authority,
        "verified": verified,
        "verification_status": verification_status,
        "integrity": integrity,
        "integrity_errors": integrity_errors,
        "access_classification": "internal",
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }


def run_audit() -> dict[str, Any]:
    md_files = sorted(SOURCE_DIR.glob("*.md"))
    results: list[dict[str, Any]] = []
    for md_path in md_files:
        results.append(audit_sop(md_path))

    sop_ids = [r["sop_id"] for r in results]
    verified_count = sum(1 for r in results if r["verification_status"] == "VERIFIED")
    review_count = sum(1 for r in results if r["verification_status"] == "REVIEW_REQUIRED")
    needs_evidence_count = sum(1 for r in results if r["verification_status"] == "NEEDS_EVIDENCE")
    blocked_count = sum(1 for r in results if r["integrity"] == "BLOCKED")
    missing_pdf = [r["sop_id"] for r in results if not r["file_exists"]]
    all_hash = all(r["document_hash"] for r in results)
    all_unique_ids = len(sop_ids) == len(set(sop_ids))

    manifest = {
        "audit_id": "NUS-V1-PUBLIC-POLICY-INTELLIGENCE-MASTER-001-WP01",
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "source_directory": str(SOURCE_DIR),
        "total_sop_files": len(md_files),
        "total_pdf_files": sum(1 for r in results if r["file_exists"]),
        "sop_ids": sop_ids,
        "verified_count": verified_count,
        "review_count": review_count,
        "needs_evidence_count": needs_evidence_count,
        "blocked_count": blocked_count,
        "all_hash_validated": all_hash,
        "all_sop_ids_unique": all_unique_ids,
        "no_document_without_provenance": all_hash and all_unique_ids,
        "missing_pdf": missing_pdf,
        "full_coverage_42": len(md_files) >= 42 and needs_evidence_count == 0,
        "results": results,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"WP01 Audit: {len(results)} SOP, {verified_count} VERIFIED, {review_count} REVIEW, {needs_evidence_count} NEEDS_EVIDENCE")
    print(f"Missing PDF: {missing_pdf}")
    print(f"Manifest: {MANIFEST_PATH}")
    return manifest


if __name__ == "__main__":
    run_audit()
