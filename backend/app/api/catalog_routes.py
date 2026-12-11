"""Rute API Katalog Induk SOP (Tahap 3 & F).

Semua endpoint diimplementasikan setelah audit routing V1.
Endpoint administratif dilindungi oleh require_admin_header.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel

from app.catalog.migration import MIGRATION_SQL
from app.catalog.repository import CatalogRepository, _connect
from app.catalog.schemas import (
    CatalogDocumentResponse,
    CatalogExportRequest,
    CatalogSummaryResponse,
    DuplicateGroupResponse,
    IdentityStatusEnum,
    VerificationEventResponse,
    VerifyRequest,
)
from app.catalog.services import (
    CatalogAuditService,
    CatalogExportService,
    DocumentIdentityService,
    DuplicateDetectionService,
    SourceInventoryService,
)
from app.security.auth import require_admin_header

router = APIRouter(prefix="/v1/catalog", tags=["catalog"])

# ---------------------------------------------------------------------------
# Konfigurasi path (disesuaikan dengan struktur proyek)
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[3]
ZIP_PATH = PROJECT_ROOT / "data" / "knowledge" / "sop" / "original.zip"
_DB_PATH_ENV = os.getenv("NUSANTARA_CATALOG_DB_PATH")
DB_PATH = Path(_DB_PATH_ENV) if _DB_PATH_ENV else (
    PROJECT_ROOT / "data" / "knowledge" / "nusantara_knowledge.db"
)


def _get_repo() -> CatalogRepository:
    db_path = Path(os.getenv("NUSANTARA_CATALOG_DB_PATH", str(DB_PATH)))
    return CatalogRepository(db_path=db_path)


# ---------------------------------------------------------------------------
# Dependency: admin auth (untuk endpoint mutasi)
# ---------------------------------------------------------------------------


def _require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    require_admin_header(x_admin_token)


# ---------------------------------------------------------------------------
# GET /v1/catalog — Daftar dokumen (pagination, filter, validasi)
# ---------------------------------------------------------------------------


class CatalogListResponse(BaseModel):
    items: list[CatalogDocumentResponse]
    total: int
    limit: int
    offset: int


@router.get("", response_model=CatalogListResponse)
async def list_catalog(
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    category: Optional[str] = Query(default=None),
    identity_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> Any:
    repo = _get_repo()
    items_raw = repo.list_documents(
        limit=limit, offset=offset, category=category,
        identity_status=identity_status, search=search,
    )
    total = repo.count_documents(
        category=category, identity_status=identity_status, search=search,
    )
    items: list[CatalogDocumentResponse] = []
    for row in items_raw:
        doc_id = row["document_id"]
        sources_raw = repo.get_sources_by_content(row["content_id"])
        history_raw = repo.get_verification_history(doc_id)
        ingestion_raw = repo.get_ingestion_status(doc_id)
        items.append(
            CatalogDocumentResponse(
                **row,
                sources=sources_raw,
                verification_history=history_raw,
                ingestion_status=ingestion_raw.get("readiness_status")
                if ingestion_raw
                else None,
            )
        )
    return CatalogListResponse(items=items, total=total, limit=limit, offset=offset)


# ---------------------------------------------------------------------------
# GET /v1/catalog/summary — Ringkasan katalog
# ---------------------------------------------------------------------------


@router.get("/summary", response_model=CatalogSummaryResponse)
async def catalog_summary() -> Any:
    repo = _get_repo()
    return repo.get_summary()


# ---------------------------------------------------------------------------
# GET /v1/catalog/duplicates — Daftar duplikasi
# ---------------------------------------------------------------------------


@router.get("/duplicates", response_model=list[DuplicateGroupResponse])
async def catalog_duplicates() -> Any:
    repo = _get_repo()
    service = DuplicateDetectionService(repo)
    return service.find_duplicate_groups()


# ---------------------------------------------------------------------------
# GET /v1/catalog/export — Ekspor katalog
# (Ditaruh sebelum route parameter {document_id} agar tidak tertangkap)
# ---------------------------------------------------------------------------


@router.get("/export")
async def export_catalog(
    format: str = Query(default="json", pattern=r"^(json|csv|xlsx)$"),
) -> Any:
    repo = _get_repo()
    service = CatalogExportService(repo)

    if format == "json":
        data = service.export_json()
        return data
    if format == "csv":
        csv_text = service.export_csv()
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="sop_catalog.csv"'
            },
        )
    if format == "xlsx":
        xlsx_bytes = service.export_xlsx()
        return Response(
            content=xlsx_bytes,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            headers={
                "Content-Disposition": 'attachment; filename="sop_catalog.xlsx"'
            },
        )
    raise HTTPException(status_code=422, detail="Format tidak didukung")


# ---------------------------------------------------------------------------
# GET /v1/catalog/{document_id} — Detail dokumen
# ---------------------------------------------------------------------------


@router.get("/{document_id}", response_model=CatalogDocumentResponse)
async def get_catalog_document(document_id: str) -> Any:
    repo = _get_repo()
    row = repo.get_document_by_id(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")
    sources_raw = repo.get_sources_by_content(row["content_id"])
    history_raw = repo.get_verification_history(document_id)
    ingestion_raw = repo.get_ingestion_status(document_id)
    return CatalogDocumentResponse(
        **row,
        sources=sources_raw,
        verification_history=history_raw,
        ingestion_status=ingestion_raw.get("readiness_status")
        if ingestion_raw
        else None,
    )


# ---------------------------------------------------------------------------
# GET /v1/catalog/{document_id}/sources — Alias sumber
# ---------------------------------------------------------------------------


@router.get("/{document_id}/sources", response_model=list[dict[str, Any]])
async def get_catalog_sources(document_id: str) -> Any:
    repo = _get_repo()
    row = repo.get_document_by_id(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")
    return repo.get_sources_by_content(row["content_id"])


# ---------------------------------------------------------------------------
# GET /v1/catalog/{document_id}/verification — Riwayat verifikasi
# ---------------------------------------------------------------------------


@router.get(
    "/{document_id}/verification",
    response_model=list[VerificationEventResponse],
)
async def get_catalog_verification(document_id: str) -> Any:
    repo = _get_repo()
    row = repo.get_document_by_id(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")
    return repo.get_verification_history(document_id)


# ---------------------------------------------------------------------------
# POST /v1/catalog/scan — Memulai inventarisasi (idempotent)
# ---------------------------------------------------------------------------


class ScanResponse(BaseModel):
    total_pdf: int
    unique_content: int
    duplicate_groups: int
    message: str


@router.post("/scan", response_model=ScanResponse)
async def catalog_scan(x_admin_token: Optional[str] = Header(default=None)) -> Any:
    _require_admin(x_admin_token)
    repo = _get_repo()
    service = SourceInventoryService(repo, ZIP_PATH)
    records = service.inventory()
    service.persist_inventory(records)
    dup_service = DuplicateDetectionService(repo)
    dup_count = len(dup_service.find_duplicate_groups())
    unique = len({r["content_sha256"] for r in records})
    return ScanResponse(
        total_pdf=len(records),
        unique_content=unique,
        duplicate_groups=dup_count,
        message="Inventarisasi selesai. Tidak ada file sumber yang diubah.",
    )


# ---------------------------------------------------------------------------
# PATCH /v1/catalog/{document_id} — Memperbarui metadata
# ---------------------------------------------------------------------------


@router.patch("/{document_id}", response_model=CatalogDocumentResponse)
async def update_catalog_document(
    document_id: str,
    updates: dict[str, Any],
    x_admin_token: Optional[str] = Header(default=None),
) -> Any:
    _require_admin(x_admin_token)
    repo = _get_repo()
    doc = repo.get_document_by_id(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")

    service = DocumentMetadataService(repo)
    try:
        result = service.update_metadata(document_id, updates, actor=x_admin_token or "")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    sources_raw = repo.get_sources_by_content(result["content_id"])
    history_raw = repo.get_verification_history(document_id)
    ingestion_raw = repo.get_ingestion_status(document_id)
    return CatalogDocumentResponse(
        **result,
        sources=sources_raw,
        verification_history=history_raw,
        ingestion_status=ingestion_raw.get("readiness_status")
        if ingestion_raw
        else None,
    )


# ---------------------------------------------------------------------------
# POST /v1/catalog/{document_id}/verify — Mencatat verifikasi
# ---------------------------------------------------------------------------


@router.post("/{document_id}/verify", response_model=VerificationEventResponse)
async def verify_catalog_document(
    document_id: str,
    request: VerifyRequest,
    x_admin_token: Optional[str] = Header(default=None),
) -> Any:
    _require_admin(x_admin_token)
    repo = _get_repo()
    doc = repo.get_document_by_id(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")

    previous_status = doc.get("identity_status")

    service = DocumentIdentityService(repo)
    try:
        service.create_or_update_identity(
            content_id=doc["content_id"],
            official_sop_number=doc.get("official_sop_number"),
            official_title=doc.get("official_title"),
            category=doc.get("category", "UNKNOWN"),
            issue_date=(
                date.fromisoformat(doc["issue_date"])
                if doc.get("issue_date")
                else None
            ),
            revision=doc.get("revision"),
            identity_status=request.new_status,
            verification_method=request.verification_method,
            verification_notes=request.notes,
            actor=request.actor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Ambil event terbaru untuk dokumen ini
    history = repo.get_verification_history(document_id)
    latest = history[0] if history else None
    if latest is None:
        raise HTTPException(status_code=500, detail="Gagal mencatat verifikasi")
    return VerificationEventResponse(**latest)


# ---------------------------------------------------------------------------
# (Tidak ada endpoint ingestion dalam kontrak tahap katalog)
# ============================================================================

__all__ = ["router"]
