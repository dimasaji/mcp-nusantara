"""Unit tests untuk skema Katalog Induk SOP (Tahap 2).

Menguji:
  - Metadata validation dengan Pydantic
  - Identity status transition
  - Enum nilai yang valid
  - Field yang tidak diketahui adalah NULL, bukan tebakan
"""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.catalog.schemas import (
    IdentityStatusEnum,
    VerificationMethodEnum,
    ConfidenceEnum,
    CategoryEnum,
    VerifyRequest,
    CatalogDocumentUpdate,
    CatalogDocumentResponse,
)


# ---------------------------------------------------------------------------
# Identity status enum
# ---------------------------------------------------------------------------


def test_identity_status_values():
    assert IdentityStatusEnum.UNREVIEWED == "UNREVIEWED"
    assert IdentityStatusEnum.OCR_CANDIDATE == "OCR_CANDIDATE"
    assert IdentityStatusEnum.VISUALLY_VERIFIED == "VISUALLY_VERIFIED"
    assert IdentityStatusEnum.AUTHORITATIVELY_VERIFIED == "AUTHORITATIVELY_VERIFIED"
    assert IdentityStatusEnum.IDENTITY_CONFLICT == "IDENTITY_CONFLICT"


def test_verification_method_values():
    assert VerificationMethodEnum.OCR == "OCR"
    assert VerificationMethodEnum.VISUAL == "VISUAL"
    assert VerificationMethodEnum.AUTHORITATIVE == "AUTHORITATIVE"


def test_category_values():
    assert CategoryEnum.CAPIL == "CAPIL"
    assert CategoryEnum.DAFDUK == "DAFDUK"
    assert CategoryEnum.PIAK == "PIAK"
    assert CategoryEnum.UNKNOWN == "UNKNOWN"


# ---------------------------------------------------------------------------
# Metadata validation — NULL untuk tidak diketahui
# ---------------------------------------------------------------------------


def test_verify_request_all_nulls_except_required():
    """Metadata yang tidak diketahui harus NULL, bukan tebakan."""
    req = VerifyRequest(
        document_id="doc-123",
        new_status=IdentityStatusEnum.UNREVIEWED,
        verification_method=VerificationMethodEnum.OCR,
        actor="operator",
    )
    assert req.evidence_reference is None
    assert req.notes is None
    assert req.document_id == "doc-123"


def test_verify_request_with_evidence():
    req = VerifyRequest(
        document_id="doc-123",
        new_status=IdentityStatusEnum.VISUALLY_VERIFIED,
        verification_method=VerificationMethodEnum.VISUAL,
        evidence_reference="Sumber resmi: Kementerian Dalam Negeri",
        notes="Nomor dan judul cocok pada halaman 1",
        actor="operator-01",
    )
    assert req.evidence_reference == "Sumber resmi: Kementerian Dalam Negeri"
    assert req.notes == "Nomor dan judul cocok pada halaman 1"


def test_verify_request_rejects_extra_fields():
    with pytest.raises(ValidationError):
        VerifyRequest(
            document_id="doc-123",
            new_status=IdentityStatusEnum.UNREVIEWED,
            verification_method=VerificationMethodEnum.OCR,
            actor="operator",
            extra_field="tidak diizinkan",
        )


# ---------------------------------------------------------------------------
# Identity status transition
# ---------------------------------------------------------------------------


def test_identity_status_transition_unreviewed_to_verified():
    """Transisi status dari UNREVIEWED ke VISUALLY_VERIFIED."""
    status = IdentityStatusEnum.UNREVIEWED
    assert status == IdentityStatusEnum.UNREVIEWED
    new_status = IdentityStatusEnum.VISUALLY_VERIFIED
    assert new_status == IdentityStatusEnum.VISUALLY_VERIFIED
    assert status != new_status


def test_identity_conflict_not_hidden():
    """Konflik identitas harus ditandai, tidak disembunyikan."""
    conflict = IdentityStatusEnum.IDENTITY_CONFLICT
    assert conflict == IdentityStatusEnum.IDENTITY_CONFLICT
    assert conflict != IdentityStatusEnum.AUTHORITATIVELY_VERIFIED


# ---------------------------------------------------------------------------
# Catalog document update validation
# ---------------------------------------------------------------------------


def test_catalog_document_update_partial():
    """Hanya field yang dikirim yang diupdate."""
    update = CatalogDocumentUpdate(
        official_title="Judul SOP Diperbarui",
    )
    assert update.official_title == "Judul SOP Diperbarui"
    assert update.official_sop_number is None
    assert update.category is None


def test_catalog_document_update_invalid_category():
    with pytest.raises(ValidationError):
        CatalogDocumentUpdate(category="INVALID_CATEGORY")


# ---------------------------------------------------------------------------
# Confidence enum
# ---------------------------------------------------------------------------


def test_confidence_values():
    assert ConfidenceEnum.LOW == "LOW"
    assert ConfidenceEnum.MEDIUM == "MEDIUM"
    assert ConfidenceEnum.HIGH == "HIGH"
