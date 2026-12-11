"""Repositori database untuk Katalog Induk SOP.

Semua operasi baca bersifat read-only (tidak mengubah database).
Operasi mutasi menggunakan transaksi dan mencatat audit trail.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from .migration import MIGRATION_SQL, ROLLBACK_SQL
from .schemas import (
    CatalogDocumentResponse,
    CategoryEnum,
    ConfidenceEnum,
    IdentityStatusEnum,
    ReadinessStatusEnum,
    SourceFileResponse,
    VerificationEventResponse,
    VerificationMethodEnum,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    import uuid

    return str(uuid.uuid4())


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


class CatalogRepository:
    """Akses database untuk tabel katalog."""

    def __init__(self, db_path: Path):
        self.db_path = db_path

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------
    def apply_migration(self) -> None:
        """Terapkan migrasi skema katalog ke database.

        Hanya dijalankan setelah persetujuan pemilik proyek.
        """
        with _connect(self.db_path) as conn:
            conn.executescript(MIGRATION_SQL)
            conn.commit()

    def rollback_migration(self) -> None:
        """Rollback: hapus tabel katalog (urutan terbalik FK).

        Hanya digunakan sebagai rencana rollback yang disetujui.
        """
        with _connect(self.db_path) as conn:
            conn.executescript(ROLLBACK_SQL)
            conn.commit()

    # ------------------------------------------------------------------
    # Contents
    # ------------------------------------------------------------------
    def upsert_content(
        self,
        content_id: str,
        sha256: str,
        file_size: int,
        page_count: int,
        extracted_text_status: str,
    ) -> None:
        with _connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO catalog_contents
                    (content_id, sha256, file_size, page_count,
                     extracted_text_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(sha256) DO UPDATE SET
                    file_size=excluded.file_size,
                    page_count=excluded.page_count,
                    extracted_text_status=excluded.extracted_text_status
                """,
                (
                    content_id,
                    sha256,
                    file_size,
                    page_count,
                    extracted_text_status,
                    _now_iso(),
                ),
            )
            conn.commit()

    def get_content_by_sha256(self, sha256: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM catalog_contents WHERE sha256 = ?", (sha256,)
            ).fetchone()
            return dict(row) if row else None

    def get_content_by_id(self, content_id: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM catalog_contents WHERE content_id = ?",
                (content_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_contents(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM catalog_contents
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Source files
    # ------------------------------------------------------------------
    def add_source_file(
        self,
        source_id: str,
        content_id: str,
        source_filename: str,
        archive_path: str,
        source_sha256: str,
        file_size: int,
    ) -> None:
        with _connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO catalog_source_files
                    (source_id, content_id, source_filename, archive_path,
                     source_sha256, file_size, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id,
                    content_id,
                    source_filename,
                    archive_path,
                    source_sha256,
                    file_size,
                    _now_iso(),
                ),
            )
            conn.commit()

    def get_sources_by_content(self, content_id: str) -> list[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM catalog_source_files
                WHERE content_id = ?
                ORDER BY source_filename
                """,
                (content_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_source_by_filename(self, source_filename: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT * FROM catalog_source_files
                WHERE source_filename = ?
                """,
                (source_filename,),
            ).fetchone()
            return dict(row) if row else None

    def list_all_sources(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM catalog_source_files
                ORDER BY source_filename
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Documents
    # ------------------------------------------------------------------
    def upsert_document(
        self,
        document_id: str,
        content_id: str,
        official_sop_number: Optional[str],
        official_title: Optional[str],
        category: str,
        issue_date: Optional[str],
        revision: Optional[str],
        identity_status: str,
        verification_method: Optional[str],
        verification_notes: Optional[str],
    ) -> None:
        with _connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO catalog_documents
                    (document_id, content_id, official_sop_number,
                     official_title, category, issue_date, revision,
                     identity_status, verification_method,
                     verification_notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(content_id) DO UPDATE SET
                    official_sop_number=excluded.official_sop_number,
                    official_title=excluded.official_title,
                    category=excluded.category,
                    issue_date=excluded.issue_date,
                    revision=excluded.revision,
                    identity_status=excluded.identity_status,
                    verification_method=excluded.verification_method,
                    verification_notes=excluded.verification_notes,
                    updated_at=excluded.updated_at
                """,
                (
                    document_id,
                    content_id,
                    official_sop_number,
                    official_title,
                    category,
                    issue_date,
                    revision,
                    identity_status,
                    verification_method,
                    verification_notes,
                    _now_iso(),
                ),
            )
            conn.commit()

    def get_document_by_id(self, document_id: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM catalog_documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_document_by_content(self, content_id: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM catalog_documents WHERE content_id = ?",
                (content_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_documents(
        self,
        limit: int = 50,
        offset: int = 0,
        category: Optional[str] = None,
        identity_status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            query = "SELECT * FROM catalog_documents WHERE 1=1"
            params: list[Any] = []
            if category:
                query += " AND category = ?"
                params.append(category)
            if identity_status:
                query += " AND identity_status = ?"
                params.append(identity_status)
            if search:
                like = f"%{search}%"
                query += (
                    " AND (official_sop_number LIKE ? OR official_title LIKE ?)"
                )
                params.extend([like, like])
            query += " ORDER BY updated_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def count_documents(
        self,
        category: Optional[str] = None,
        identity_status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> int:
        with _connect(self.db_path) as conn:
            query = "SELECT COUNT(*) FROM catalog_documents WHERE 1=1"
            params: list[Any] = []
            if category:
                query += " AND category = ?"
                params.append(category)
            if identity_status:
                query += " AND identity_status = ?"
                params.append(identity_status)
            if search:
                like = f"%{search}%"
                query += (
                    " AND (official_sop_number LIKE ? OR official_title LIKE ?)"
                )
                params.extend([like, like])
            row = conn.execute(query, params).fetchone()
            return int(row[0]) if row else 0

    # ------------------------------------------------------------------
    # Verification events
    # ------------------------------------------------------------------
    def add_verification_event(
        self,
        event_id: str,
        document_id: str,
        previous_status: Optional[str],
        new_status: str,
        verification_method: Optional[str],
        evidence_reference: Optional[str],
        actor: str,
        notes: Optional[str],
    ) -> None:
        with _connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO catalog_verification_events
                    (event_id, document_id, previous_status, new_status,
                     verification_method, evidence_reference, actor,
                     timestamp, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    document_id,
                    previous_status,
                    new_status,
                    verification_method,
                    evidence_reference,
                    actor,
                    _now_iso(),
                    notes,
                ),
            )
            conn.commit()

    def get_verification_history(self, document_id: str) -> list[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM catalog_verification_events
                WHERE document_id = ?
                ORDER BY timestamp DESC
                """,
                (document_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Ingestion status
    # ------------------------------------------------------------------
    def upsert_ingestion_status(
        self,
        document_id: str,
        content_id: str,
        readiness_status: str,
        ingestion_version: Optional[str] = None,
        ingestion_timestamp: Optional[str] = None,
        error_details: Optional[str] = None,
    ) -> None:
        with _connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO catalog_ingestion_status
                    (document_id, content_id, readiness_status,
                     ingestion_version, ingestion_timestamp, error_details)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    content_id=excluded.content_id,
                    readiness_status=excluded.readiness_status,
                    ingestion_version=excluded.ingestion_version,
                    ingestion_timestamp=excluded.ingestion_timestamp,
                    error_details=excluded.error_details
                """,
                (
                    document_id,
                    content_id,
                    readiness_status,
                    ingestion_version,
                    ingestion_timestamp,
                    error_details,
                ),
            )
            conn.commit()

    def get_ingestion_status(self, document_id: str) -> Optional[dict[str, Any]]:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT * FROM catalog_ingestion_status
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    def get_summary(self) -> dict[str, Any]:
        with _connect(self.db_path) as conn:
            total_sources = conn.execute(
                "SELECT COUNT(*) FROM catalog_source_files"
            ).fetchone()[0]
            total_content = conn.execute(
                "SELECT COUNT(*) FROM catalog_contents"
            ).fetchone()[0]
            total_docs = conn.execute(
                "SELECT COUNT(*) FROM catalog_documents"
            ).fetchone()[0]

            # Duplicate groups: content with more than 1 source file
            dup_groups = conn.execute(
                """
                SELECT content_id, COUNT(*) as cnt
                FROM catalog_source_files
                GROUP BY content_id
                HAVING cnt > 1
                """
            ).fetchall()
            total_dup = len(dup_groups)

            # By category
            by_category: dict[str, int] = {}
            for row in conn.execute(
                "SELECT category, COUNT(*) FROM catalog_documents GROUP BY category"
            ):
                by_category[row[0]] = row[1]

            # By identity status
            by_status: dict[str, int] = {}
            for row in conn.execute(
                "SELECT identity_status, COUNT(*) FROM catalog_documents "
                "GROUP BY identity_status"
            ):
                by_status[row[0]] = row[1]

            # By readiness
            by_readiness: dict[str, int] = {}
            for row in conn.execute(
                "SELECT readiness_status, COUNT(*) FROM catalog_ingestion_status "
                "GROUP BY readiness_status"
            ):
                by_readiness[row[0]] = row[1]

            return {
                "total_source_files": total_sources,
                "total_unique_content": total_content,
                "total_documents": total_docs,
                "total_duplicate_groups": total_dup,
                "by_category": by_category,
                "by_identity_status": by_status,
                "by_readiness": by_readiness,
            }
