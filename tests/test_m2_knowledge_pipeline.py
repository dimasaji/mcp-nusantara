"""M2 Sprint WP-07: Knowledge Expansion Readiness.

Pipeline generik untuk PDF asli → Extraction → Structured SOP → Validation →
Indexing → Retrieval → LiA → Answer Verification.

Uji perluasan menjadi 5 SOP jika PDF asli tersedia dan single-SOP acceptance
gate telah terpenuhi.
"""

from __future__ import annotations

import json
from pathlib import Path

import lia_engine as L


def test_sop_extractor_pipeline() -> dict:
    """Uji pipeline ekstraksi SOP dari dokumen."""
    from sop_extractor import StructuredSOPExtractor, DocumentReader, extract_sop_from_document

    reader = L.DocumentReader(
        L.KNOWLEDGE_DB, L.EXTRACTED_DIR
    )
    extractor = L.StructuredSOPExtractor(reader, "DAFDUK_01.pdf")
    sop = extractor.extract("sop-dafduk-01-keluar", "ktp_el")

    fields_checked = {
        "sop_number": sop.sop_number.status,
        "sop_name": sop.sop_name.status,
        "issuing_body": sop.issuing_body.status,
        "issue_date": sop.issue_date.status,
        "service_field": sop.service_field.status,
        "legal_basis": sop.legal_basis.status,
        "requirements": sop.requirements.status,
        "procedure": sop.procedure.status,
        "responsible_actors": sop.responsible_actors.status,
        "processing_duration": sop.processing_duration.status,
        "service_output": sop.service_output.status,
        "equipment": sop.equipment.status,
        "warnings": sop.warnings.status,
        "related_sop": sop.related_sop.status,
    }

    found_count = sum(1 for v in fields_checked.values() if v == "FOUND")
    total_count = len(fields_checked)

    return {
        "test": "sop_extractor_pipeline",
        "sop_id": sop.document_id,
        "service": sop.service,
        "source_file": sop.source_file,
        "source_pages": sop.source_pages,
        "extraction_confidence": sop.extraction_confidence,
        "fields_checked": fields_checked,
        "fields_found": found_count,
        "fields_total": total_count,
        "extraction_rate": round(found_count / total_count * 100, 2) if total_count > 0 else 0,
        "pass": found_count >= total_count * 0.8,  # At least 80% fields found
    }


def test_multi_sop_readiness() -> dict:
    """Uji kesiapan multi-SOP: apakah pipeline dapat menangani多 SOP."""
    import os

    # Check if additional SOP PDFs are available
    extracted_dir = Path(L.EXTRACTED_DIR)
    available_sops = []

    if extracted_dir.exists():
        for md in extracted_dir.glob("*.md"):
            available_sops.append(md.stem)

    upload_dir = L.UPLOAD_DIR
    uploaded_pdfs = []
    if upload_dir.exists():
        for pdf in upload_dir.glob("*.pdf"):
            uploaded_pdfs.append(pdf.name)

    return {
        "test": "multi_sop_readiness",
        "extracted_sops": available_sops,
        "uploaded_pdfs": uploaded_pdfs,
        "total_sops_available": len(available_sops) + len(uploaded_pdfs),
        "multi_sop_ready": len(available_sops) + len(uploaded_pdfs) >= 2,
        "note": "Multi-SOP expansion requires original PDF documents",
    }


def run_all() -> dict:
    results = []
    print("=== M2 Sprint WP-07: Knowledge Expansion Readiness ===")

    print("[1/2] SOP Extractor Pipeline test...")
    r1 = test_sop_extractor_pipeline()
    results.append(r1)
    print(f"  {'PASS' if r1['pass'] else 'FAIL'} - {r1['fields_found']}/{r1['fields_total']} fields found ({r1['extraction_rate']}%)")

    print("[2/2] Multi-SOP readiness test...")
    r2 = test_multi_sop_readiness()
    results.append(r2)
    print(f"  {'PASS' if r2['multi_sop_ready'] else 'NOT_READY'} - {r2['total_sops_available']} SOPs available")

    all_pass = all(r.get("pass", False) for r in results)

    summary = {
        "test_suite": "M2 Sprint WP-07 Knowledge Expansion Readiness",
        "all_pass": all_pass,
        "results": results,
    }

    print(f"\nHASIL AKHIR: {'PASS' if all_pass else 'PARTIAL'}")
    return summary


if __name__ == "__main__":
    summary = run_all()
    Path("tests/M2_KNOWLEDGE_PIPELINE_RESULT.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nTulis tests/M2_KNOWLEDGE_PIPELINE_RESULT.json")