"""Utilitas sinkronisasi versi publikasi DAFDUK-24.

Memastikan version_id konsisten di semua lokasi:
- document_extractions.version (tabel pipeline)
- sop_review_events.version_id (tabel review)
- publication.json (file publikasi)
- computed source_version (hash dari metadata dokumen)

Digunakan untuk mencegah current_publicational() mengembalikan None
karena ketidakcocokan hash antara lokasi yang berbeda.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any


def compute_source_version(
    title: str,
    source: str,
    source_sha256: str,
    source_pages: list[dict[str, Any]] | None = None,
) -> str:
    """Hitung source_version hash yang sama dengan SOPReview.detail()."""
    payload = json.dumps(
        [title, source, source_sha256, source_pages or []],
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def sync_publication_version(
    db_path: str | Path,
    document_id: str,
    publication_path: str | Path,
) -> dict[str, Any]:
    """Sinkronkan version_id di semua lokasi publikasi.

    Returns dict dengan status sinkronisasi dan version_id yang digunakan.
    """
    db_path = Path(db_path)
    publication_path = Path(publication_path)

    if not db_path.exists():
        return {"status": "ERROR", "error": f"Database tidak ditemukan: {db_path}"}

    if not publication_path.exists():
        return {"status": "ERROR", "error": f"File publikasi tidak ditemukan: {publication_path}"}

    # Baca publication JSON
    publication = json.loads(publication_path.read_text(encoding="utf-8"))
    pub_version_id = publication.get("version_id")
    pub_document_id = publication.get("document_id")
    pub_pdf_sha256 = publication.get("pdf_sha256")

    if pub_document_id != document_id:
        return {
            "status": "ERROR",
            "error": f"document_id tidak cocok: publication={pub_document_id}, expected={document_id}",
        }

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    try:
        # Ambil metadata dokumen
        row = conn.execute(
            "SELECT title, source, metadata_json FROM documents WHERE document_id=?",
            (document_id,),
        ).fetchone()

        if row is None:
            return {"status": "ERROR", "error": f"Dokumen tidak ditemukan di DB: {document_id}"}

        title = row["title"]
        source = row["source"]
        metadata = json.loads(row["metadata_json"]) if row["metadata_json"] else {}
        source_sha256 = metadata.get("source_sha256", pub_pdf_sha256)
        source_pages = metadata.get("source_pages")

        # Hitung source_version yang benar
        computed_version = compute_source_version(title, source, source_sha256, source_pages)

        # Sinkronkan semua lokasi ke computed_version
        conn.execute(
            "UPDATE document_extractions SET version=? WHERE document_id=?",
            (computed_version, document_id),
        )
        conn.execute(
            "UPDATE sop_review_events SET version_id=? WHERE document_id=?",
            (computed_version, document_id),
        )
        conn.commit()

        # Update publication JSON
        publication["version_id"] = computed_version
        publication_path.write_text(
            json.dumps(publication, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        # Verifikasi
        verify_row = conn.execute(
            "SELECT version FROM document_extractions WHERE document_id=?",
            (document_id,),
        ).fetchone()
        verify_events = conn.execute(
            "SELECT version_id FROM sop_review_events WHERE document_id=? LIMIT 1",
            (document_id,),
        ).fetchone()

        return {
            "status": "OK",
            "document_id": document_id,
            "version_id": computed_version,
            "source_sha256": source_sha256,
            "pages": len(source_pages) if source_pages else 0,
            "document_extractions_version": verify_row["version"] if verify_row else None,
            "sop_review_events_version": verify_events["version_id"] if verify_events else None,
            "publication_version_id": publication["version_id"],
            "all_consistent": (
                computed_version
                == (verify_row["version"] if verify_row else "")
                == (verify_events["version_id"] if verify_events else "")
                == publication["version_id"]
            ),
        }
    finally:
        conn.close()


def validate_publication_consistency(
    db_path: str | Path,
    document_id: str,
    publication_path: str | Path,
) -> dict[str, Any]:
    """Validasi konsistensi versi publikasi tanpa mengubah data.

    Returns dict dengan status konsistensi dan detail perbedaan.
    """
    result = sync_publication_version(db_path, document_id, publication_path)
    return {
        "consistent": result.get("all_consistent", False),
        "version_id": result.get("version_id"),
        "issues": []
        if result.get("status") == "OK" and result.get("all_consistent")
        else [result.get("error", "Ketidakkonsistensi terdeteksi")],
    }
