"""Pydantic skema untuk Katalog Induk SOP (Tahap 2 & 3).

Semua field yang belum diketahui diwakili sebagai NULL (None), bukan hasil
tebakan. Status identitas dan verifikasi menggunakan enum yang ketat.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class IdentityStatusEnum(str, Enum):
    UNREVIEWED = "UNREVIEWED"
    OCR_CANDIDATE = "OCR_CANDIDATE"
    VISUALLY_VERIFIED = "VISUALLY_VERIFIED"
    AUTHORITATIVELY_VERIFIED = "AUTHORITATIVELY_VERIFIED"
    IDENTITY_CONFLICT = "IDENTITY_CONFLICT"


class VerificationMethodEnum(str, Enum):
    OCR = "OCR"
    VISUAL = "VISUAL"
    AUTHORITATIVE = "AUTHORITATIVE"


class ConfidenceEnum(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class CategoryEnum(str, Enum):
    CAPIL = "CAPIL"
    DAFDUK = "DAFDUK"
    PIAK = "PIAK"
    UNKNOWN = "UNKNOWN"


class ReadinessStatusEnum(str, Enum):
    NOT_READY = "NOT_READY"
    READY = "READY"
    BLOCKED = "BLOCKED"


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------


class SourceFileBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_filename: str
    archive_path: str
    source_sha256: str
    file_size: int
    page_count: int
    readable: bool
    text_extracted: bool
    extraction_error: Optional[str] = None


class SourceFileResponse(SourceFileBase):
    source_id: str
    content_id: str
    created_at: str


class ContentBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    content_id: str
    sha256: str
    file_size: int
    page_count: int
    extracted_text_status: str
    created_at: str


class DocumentBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    content_id: str
    official_sop_number: Optional[str] = None
    official_title: Optional[str] = None
    category: str = "UNKNOWN"
    issue_date: Optional[date] = None
    revision: Optional[str] = None
    identity_status: str = "UNREVIEWED"
    verification_method: Optional[str] = None
    verification_notes: Optional[str] = None
    updated_at: str


class CatalogDocumentResponse(DocumentBase):
    sources: list[SourceFileResponse] = []
    verification_history: list["VerificationEventResponse"] = []
    ingestion_status: Optional[ReadinessStatusEnum] = None


class CatalogSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_id: str
    content_id: str
    source_filename: str
    archive_path: str
    source_sha256: str
    file_size: int
    page_count: int
    created_at: str


class CatalogSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_source_files: int
    total_unique_content: int
    total_duplicate_groups: int
    by_category: dict[str, int]
    by_identity_status: dict[str, int]
    by_readiness: dict[str, int]


class DuplicateGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    content_sha256: str
    file_size: int
    page_count: int
    source_files: list[str]
    alias_count: int


class VerifyRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    document_id: str = Field(min_length=1)
    new_status: IdentityStatusEnum
    verification_method: VerificationMethodEnum
    evidence_reference: Optional[str] = Field(default=None, max_length=1024)
    notes: Optional[str] = Field(default=None, max_length=4000)
    actor: str = Field(min_length=1, max_length=256)


class VerificationEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: str
    document_id: str
    previous_status: Optional[str]
    new_status: str
    verification_method: Optional[str]
    evidence_reference: Optional[str]
    actor: str
    timestamp: str
    notes: Optional[str]


class CatalogExportRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    format: str = Field(pattern=r"^(json|csv|xlsx)$")
    include_sources: bool = True
    include_verification: bool = True
    include_ingestion: bool = False


# Update metadata request (PATCH)
class CatalogDocumentUpdate(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    official_sop_number: Optional[str] = Field(default=None, max_length=128)
    official_title: Optional[str] = Field(default=None, max_length=1024)
    category: Optional[CategoryEnum] = None
    issue_date: Optional[date] = None
    revision: Optional[str] = Field(default=None, max_length=64)
    identity_status: Optional[IdentityStatusEnum] = None
    verification_method: Optional[VerificationMethodEnum] = None
    verification_notes: Optional[str] = Field(default=None, max_length=4000)


# Forward reference resolution
CatalogDocumentResponse.model_rebuild()
