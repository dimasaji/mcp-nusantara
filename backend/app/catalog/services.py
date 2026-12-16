"""Layanan katalog SOP (Tahap 3).

Enam layanan terpisah secara modular:
  - SourceInventoryService
  - DocumentIdentityService
  - DocumentMetadataService
  - DuplicateDetectionService
  - CatalogAuditService
  - CatalogExportService

Semua operasi baca tidak mengubah database. Operasi melibatkan
validasi dan mencatat audit trail.
"""

from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pymupdf

from .migration import MIGRATION_SQL
from .repository import CatalogRepository, _connect, _new_id, _now_iso
from .schemas import (
    CategoryEnum,
    ConfidenceEnum,
    IdentityStatusEnum,
    VerificationMethodEnum,
)


# ---------------------------------------------------------------------------
# Utilitas hash dan PDF
# ---------------------------------------------------------------------------


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_pdf_metadata(data: bytes) -> dict[str, Any]:
    """Baca metadata PDF dari bytes. Tidak menulis file ke disk."""
    result: dict[str, Any] = {
        "page_count": 0,
        "readable": False,
        "text_extracted": False,
        "extraction_error": None,
    }
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        result["page_count"] = doc.page_count
        result["readable"] = True
        total_text = ""
        for page in doc:
            total_text += page.get_text()
        doc.close()
        result["text_extracted"] = len(total_text.strip()) > 0
    except Exception as exc:  # noqa: BLE001
        result["extraction_error"] = f"{type(exc).__name__}: {exc}"
    return result


# ---------------------------------------------------------------------------
# 1. SourceInventoryService
# ---------------------------------------------------------------------------


class SourceInventoryService:
    """Inventarisasi sumber dokumen dari ZIP tanpa mengekstrak arsip."""

    def __init__(self, repo: CatalogRepository, zip_path: Path):
        self.repo = repo
        self.zip_path = zip_path

    def inventory(self) -> list[dict[str, Any]]:
        """Baca ZIP dan kembalikan daftar record file sumber.

        Tidak mengekstrak atau mengubah ZIP sumber.
        """
        records: list[dict[str, Any]] = []
        with zipfile.ZipFile(self.zip_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = Path(info.filename).name
                if not name.lower().endswith(".pdf"):
                    continue
                with zf.open(info) as fh:
                    data = fh.read()
                sha = compute_sha256(data)
                meta = read_pdf_metadata(data)
                records.append(
                    {
                        "source_filename": name,
                        "archive_path": info.filename,
                        "file_size": len(data),
                        "content_sha256": sha,
                        "page_count": meta["page_count"],
                        "readable": meta["readable"],
                        "text_extracted": meta["text_extracted"],
                        "extraction_error": meta["extraction_error"],
                    }
                )
        records.sort(key=lambda r: r["source_filename"])
        return records

    def persist_inventory(self, records: list[dict[str, Any]]) -> None:
        """Simpan hasil inventaris ke database (contents + source files).

        Diperbolehkan hanya setelah migrasi skema disetujui.
        """
        # Track (content_id, source_filename) untuk menghindari duplikasi
        # saat beberapa record memiliki SHA-256 dan nama file yang sama.
        added_source_pairs: set[tuple[str, str]] = set()

        for rec in records:
            content = self.repo.get_content_by_sha256(rec["content_sha256"])
            if content is None:
                content_id = _new_id()
                self.repo.upsert_content(
                    content_id=content_id,
                    sha256=rec["content_sha256"],
                    file_size=rec["file_size"],
                    page_count=rec["page_count"],
                    extracted_text_status=(
                        "extracted" if rec["text_extracted"] else "pending"
                    ),
                )
                content = self.repo.get_content_by_sha256(rec["content_sha256"])
            assert content is not None
            content_id = content["content_id"]

            # Hanya tambah source file jika kombinasi (content_id, source_filename)
            # belum ada — mencegah duplikasi saat inventory mengembalikan
            # beberapa record dengan SHA-256 dan nama file yang sama.
            pair = (content_id, rec["source_filename"])
            if pair in added_source_pairs:
                continue
            added_source_pairs.add(pair)

            source_id = _new_id()
            self.repo.add_source_file(
                source_id=source_id,
                content_id=content_id,
                source_filename=rec["source_filename"],
                archive_path=rec["archive_path"],
                source_sha256=rec["content_sha256"],
                file_size=rec["file_size"],
            )

            # Buat dokumen kosong (belum diidentifikasi)
            existing = self.repo.get_document_by_content(content_id)
            if existing is None:
                doc_id = _new_id()
                self.repo.upsert_document(
                    document_id=doc_id,
                    content_id=content_id,
                    official_sop_number=None,
                    official_title=None,
                    category="UNKNOWN",
                    issue_date=None,
                    revision=None,
                    identity_status="UNREVIEWED",
                    verification_method=None,
                    verification_notes=None,
                )

    def export_json(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "generated_at": _now_iso(),
            "source_zip": str(self.zip_path),
            "total_pdf": len(records),
            "unique_content": len({r["content_sha256"] for r in records}),
            "files": records,
        }

    def export_csv(self, records: list[dict[str, Any]]) -> str:
        output = []
        fieldnames = [
            "source_filename",
            "archive_path",
            "file_size",
            "content_sha256",
            "page_count",
            "readable",
            "text_extracted",
            "extraction_error",
        ]
        output.append(",".join(fieldnames))
        for rec in records:
            row = []
            for fn in fieldnames:
                v = rec.get(fn)
                if v is None:
                    v = ""
                s = str(v)
                if "," in s or '"' in s or "\n" in s:
                    s = '"' + s.replace('"', '""') + '"'
                row.append(s)
            output.append(",".join(row))
        return "\n".join(output)


# ---------------------------------------------------------------------------
# 2. DocumentIdentityService
# ---------------------------------------------------------------------------


class DocumentIdentityService:
    """Identifikasi metadata dokumen SOP dari isi dokumen, bukan nama file."""

    def __init__(self, repo: CatalogRepository):
        self.repo = repo

    def suggest_category(self, sop_number: Optional[str]) -> str:
        if not sop_number:
            return "UNKNOWN"
        upper = sop_number.upper()
        if upper.startswith("CAPIL"):
            return CategoryEnum.CAPIL
        if upper.startswith("DAFDUK"):
            return CategoryEnum.DAFDUK
        if upper.startswith("PIAK"):
            return CategoryEnum.PIAK
        return CategoryEnum.UNKNOWN

    def validate_transition(
        self,
        previous_status: Optional[str],
        new_status: IdentityStatusEnum,
    ) -> None:
        """Validasi aturan transisi status identitas.

        Aturan:
        - UNREVIEWED → OCR_CANDIDATE, VISUALLY_VERIFIED,
          AUTHORITATIVELY_VERIFIED, IDENTITY_CONFLICT
        - OCR_CANDIDATE → VISUALLY_VERIFIED, AUTHORITATIVELY_VERIFIED,
          IDENTITY_CONFLICT, UNREVIEWED (jika hasil OCR salah)
        - VISUALLY_VERIFIED → AUTHORITATIVELY_VERIFIED, IDENTITY_CONFLICT
        - AUTHORITATIVELY_VERIFIED → IDENTITY_CONFLICT
        - IDENTITY_CONFLICT → UNREVIEWED, OCR_CANDIDATE,
          VISUALLY_VERIFIED, AUTHORITATIVELY_VERIFIED
        """
        valid_transitions: dict[str, set[str]] = {
            None: {
                IdentityStatusEnum.UNREVIEWED,
                IdentityStatusEnum.OCR_CANDIDATE,
                IdentityStatusEnum.VISUALLY_VERIFIED,
                IdentityStatusEnum.AUTHORITATIVELY_VERIFIED,
                IdentityStatusEnum.IDENTITY_CONFLICT,
            },
            IdentityStatusEnum.UNREVIEWED: {
                IdentityStatusEnum.OCR_CANDIDATE,
                IdentityStatusEnum.VISUALLY_VERIFIED,
                IdentityStatusEnum.AUTHORITATIVELY_VERIFIED,
                IdentityStatusEnum.IDENTITY_CONFLICT,
            },
            IdentityStatusEnum.OCR_CANDIDATE: {
                IdentityStatusEnum.VISUALLY_VERIFIED,
                IdentityStatusEnum.AUTHORITATIVELY_VERIFIED,
                IdentityStatusEnum.IDENTITY_CONFLICT,
                IdentityStatusEnum.UNREVIEWED,
            },
            IdentityStatusEnum.VISUALLY_VERIFIED: {
                IdentityStatusEnum.AUTHORITATIVELY_VERIFIED,
                IdentityStatusEnum.IDENTITY_CONFLICT,
            },
            IdentityStatusEnum.AUTHORITATIVELY_VERIFIED: {
                IdentityStatusEnum.IDENTITY_CONFLICT,
            },
            IdentityStatusEnum.IDENTITY_CONFLICT: {
                IdentityStatusEnum.UNREVIEWED,
                IdentityStatusEnum.OCR_CANDIDATE,
                IdentityStatusEnum.VISUALLY_VERIFIED,
                IdentityStatusEnum.AUTHORITATIVELY_VERIFIED,
            },
        }

        prev_key = previous_status
        allowed = valid_transitions.get(prev_key, set())
        if new_status not in allowed:
            raise ValueError(
                f"Transisi identitas tidak diizinkan: "
                f"{prev_key} → {new_status.value}"
            )

    def create_or_update_identity(
        self,
        content_id: str,
        official_sop_number: Optional[str],
        official_title: Optional[str],
        category: Optional[str],
        issue_date: Optional[date],
        revision: Optional[str],
        identity_status: IdentityStatusEnum,
        verification_method: Optional[VerificationMethodEnum],
        verification_notes: Optional[str],
        actor: str,
    ) -> str:
        """Buat atau perbarui identitas dokumen dan catat event verifikasi.

        Mengembalikan document_id.
        """
        doc = self.repo.get_document_by_content(content_id)
        previous_status = None
        if doc is not None:
            previous_status = doc.get("identity_status")
            document_id = doc["document_id"]
        else:
            document_id = _new_id()

        # Validasi aturan transisi sebelum mengubah status
        self.validate_transition(previous_status, identity_status)

        cat = category or CategoryEnum.UNKNOWN
        issue_str = issue_date.isoformat() if issue_date else None

        self.repo.upsert_document(
            document_id=document_id,
            content_id=content_id,
            official_sop_number=official_sop_number,
            official_title=official_title,
            category=cat,
            issue_date=issue_str,
            revision=revision,
            identity_status=identity_status,
            verification_method=(
                verification_method.value
                if isinstance(verification_method, VerificationMethodEnum)
                else verification_method
            ),
            verification_notes=verification_notes,
        )

        # Catat event verifikasi (audit trail)
        event_id = _new_id()
        self.repo.add_verification_event(
            event_id=event_id,
            document_id=document_id,
            previous_status=previous_status,
            new_status=identity_status,
            verification_method=(
                verification_method.value
                if isinstance(verification_method, VerificationMethodEnum)
                else verification_method
            ),
            evidence_reference=None,
            actor=actor,
            notes=verification_notes,
        )

        # Ingestion status default: NOT_READY
        self.repo.upsert_ingestion_status(
            document_id=document_id,
            content_id=content_id,
            readiness_status="NOT_READY",
        )

        return document_id

    def get_identity(self, document_id: str) -> Optional[dict[str, Any]]:
        return self.repo.get_document_by_id(document_id)


# ---------------------------------------------------------------------------
# 3. DocumentMetadataService
# ---------------------------------------------------------------------------


class DocumentMetadataService:
    """Kelola metadata dokumen dengan validasi dan otorisasi."""

    def __init__(self, repo: CatalogRepository):
        self.repo = repo

    def update_metadata(
        self,
        document_id: str,
        updates: dict[str, Any],
        actor: str,
    ) -> dict[str, Any]:
        """Perbarui metadata dokumen. Tidak mengubah status verifikasi.

        Field yang dikirim sebagai None akan diabaikan (tidak ditimpa).
        """
        doc = self.repo.get_document_by_id(document_id)
        if doc is None:
            raise ValueError(f"Dokumen tidak ditemukan: {document_id}")

        # Hanya field yang diizinkan untuk diupdate
        allowed = {
            "official_sop_number",
            "official_title",
            "category",
            "issue_date",
            "revision",
            "verification_notes",
        }

        new_values = dict(doc)
        for key, value in updates.items():
            if key not in allowed:
                raise ValueError(f"Field tidak boleh diupdate: {key}")
            if value is None:
                continue
            new_values[key] = value

        # Validasi category
        if "category" in new_values:
            cat = new_values["category"]
            if cat not in {c.value for c in CategoryEnum}:
                raise ValueError(f"Kategori tidak valid: {cat}")

        # Validasi issue_date
        if "issue_date" in new_values and new_values["issue_date"] is not None:
            val = new_values["issue_date"]
            if isinstance(val, date):
                new_values["issue_date"] = val.isoformat()

        self.repo.upsert_document(
            document_id=document_id,
            content_id=new_values["content_id"],
            official_sop_number=new_values.get("official_sop_number"),
            official_title=new_values.get("official_title"),
            category=new_values.get("category", "UNKNOWN"),
            issue_date=new_values.get("issue_date"),
            revision=new_values.get("revision"),
            identity_status=new_values.get("identity_status", "UNREVIEWED"),
            verification_method=new_values.get("verification_method"),
            verification_notes=new_values.get("verification_notes"),
        )

        return self.repo.get_document_by_id(document_id)

    def validate_no_guessed_metadata(
        self,
        official_sop_number: Optional[str],
        official_title: Optional[str],
        issue_date: Optional[date],
    ) -> list[str]:
        """Validasi bahwa metadata yang tidak diketahui adalah NULL.

        Mengembalikan daftar pesan peringatan jika ada indikasi tebakan.
        """
        warnings: list[str] = []
        if official_sop_number and not any(
            ch.isalnum() for ch in official_sop_number
        ):
            warnings.append("Nomor SOP tampak kosong atau hanya simbol.")
        if official_title and len(official_title.strip()) < 3:
            warnings.append("Judul terlalu pendek, kemungkinan hasil tebakan.")
        return warnings


# ---------------------------------------------------------------------------
# 4. DuplicateDetectionService
# ---------------------------------------------------------------------------


class DuplicateDetectionService:
    """Deteksi duplikasi berdasarkan SHA-256 dan manajemen alias."""

    def __init__(self, repo: CatalogRepository):
        self.repo = repo

    def find_duplicate_groups(self) -> list[dict[str, Any]]:
        """Kembalikan kelompok konten yang memiliki lebih dari 1 source file."""
        with _connect(self.repo.db_path) as conn:
            rows = conn.execute(
                """
                SELECT c.content_id, c.sha256, c.file_size, c.page_count,
                       COUNT(s.source_id) as alias_count
                FROM catalog_contents c
                JOIN catalog_source_files s ON s.content_id = c.content_id
                GROUP BY c.content_id
                HAVING alias_count > 1
                ORDER BY c.sha256
                """
            ).fetchall()
            groups = []
            for row in rows:
                content_id = row["content_id"]
                sources = self.repo.get_sources_by_content(content_id)
                groups.append(
                    {
                        "content_sha256": row["sha256"],
                        "file_size": row["file_size"],
                        "page_count": row["page_count"],
                        "source_files": [s["source_filename"] for s in sources],
                        "alias_count": row["alias_count"],
                    }
                )
            return groups

    def get_aliases_for_content(self, content_id: str) -> list[dict[str, Any]]:
        return self.repo.get_sources_by_content(content_id)

    def is_duplicate(self, sha256: str) -> bool:
        content = self.repo.get_content_by_sha256(sha256)
        if content is None:
            return False
        sources = self.repo.get_sources_by_content(content["content_id"])
        return len(sources) > 1


# ---------------------------------------------------------------------------
# 5. CatalogAuditService
# ---------------------------------------------------------------------------


class CatalogAuditService:
    """Audit trail atas setiap perubahan metadata katalog."""

    def __init__(self, repo: CatalogRepository):
        self.repo = repo

    def get_verification_history(self, document_id: str) -> list[dict[str, Any]]:
        return self.repo.get_verification_history(document_id)

    def get_all_events(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        with _connect(self.repo.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM catalog_verification_events
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    def log_metadata_change(
        self,
        document_id: str,
        previous_status: Optional[str],
        new_status: str,
        method: Optional[str],
        actor: str,
        notes: Optional[str] = None,
        evidence_reference: Optional[str] = None,
    ) -> str:
        event_id = _new_id()
        self.repo.add_verification_event(
            event_id=event_id,
            document_id=document_id,
            previous_status=previous_status,
            new_status=new_status,
            verification_method=method,
            evidence_reference=evidence_reference,
            actor=actor,
            notes=notes,
        )
        return event_id


# ---------------------------------------------------------------------------
# 6. CatalogExportService
# ---------------------------------------------------------------------------


class CatalogExportService:
    """Ekspor katalog dalam format JSON, CSV, dan XLSX."""

    def __init__(self, repo: CatalogRepository):
        self.repo = repo

    def export_json(self) -> dict[str, Any]:
        summary = self.repo.get_summary()
        documents = self.repo.list_documents(limit=10000, offset=0)
        enriched = []
        for doc in documents:
            sources = self.repo.get_sources_by_content(doc["content_id"])
            history = self.repo.get_verification_history(doc["document_id"])
            ingestion = self.repo.get_ingestion_status(doc["document_id"])
            enriched.append(
                {
                    **doc,
                    "sources": sources,
                    "verification_history": history,
                    "ingestion_status": ingestion,
                }
            )
        return {
            "generated_at": _now_iso(),
            "summary": summary,
            "documents": enriched,
        }

    def export_csv(self) -> str:
        documents = self.repo.list_documents(limit=10000, offset=0)
        lines = [
            "document_id,content_id,official_sop_number,official_title,"
            "category,issue_date,revision,identity_status,"
            "verification_method,verification_notes,updated_at,"
            "source_count,source_filenames"
        ]
        for doc in documents:
            sources = self.repo.get_sources_by_content(doc["content_id"])
            filenames = ";".join(s["source_filename"] for s in sources)
            row = [
                doc.get("document_id", ""),
                doc.get("content_id", ""),
                doc.get("official_sop_number") or "",
                (doc.get("official_title") or "").replace(",", " "),
                doc.get("category", ""),
                doc.get("issue_date") or "",
                doc.get("revision") or "",
                doc.get("identity_status", ""),
                doc.get("verification_method") or "",
                (doc.get("verification_notes") or "").replace(",", " "),
                doc.get("updated_at", ""),
                str(len(sources)),
                filenames,
            ]
            lines.append(",".join(row))
        return "\n".join(lines)

    def export_xlsx(self) -> bytes:
        """Ekspor ke XLSX. Mengembalikan bytes file XLSX.

        Menggunakan openpyxl jika tersedia, jika tidak menghasilkan
        bytes placeholder dengan penjelasan.
        """
        try:
            from openpyxl import Workbook  # type: ignore

            wb = Workbook()
            ws = wb.active
            ws.title = "Katalog SOP"
            header = [
                "document_id",
                "content_id",
                "official_sop_number",
                "official_title",
                "category",
                "issue_date",
                "revision",
                "identity_status",
                "verification_method",
                "verification_notes",
                "updated_at",
                "source_count",
                "source_filenames",
            ]
            ws.append(header)
            documents = self.repo.list_documents(limit=10000, offset=0)
            for doc in documents:
                sources = self.repo.get_sources_by_content(doc["content_id"])
                filenames = ";".join(s["source_filename"] for s in sources)
                ws.append(
                    [
                        doc.get("document_id", ""),
                        doc.get("content_id", ""),
                        doc.get("official_sop_number") or "",
                        doc.get("official_title") or "",
                        doc.get("category", ""),
                        doc.get("issue_date") or "",
                        doc.get("revision") or "",
                        doc.get("identity_status", ""),
                        doc.get("verification_method") or "",
                        doc.get("verification_notes") or "",
                        doc.get("updated_at", ""),
                        len(sources),
                        filenames,
                    ]
                )
            buffer: Any = None
            from io import BytesIO

            buffer = BytesIO()
            wb.save(buffer)
            return buffer.getvalue()
        except ImportError:
            # openpyxl tidak tersedia; kembalikan CSV sebagai fallback
            return self.export_csv().encode("utf-8")
