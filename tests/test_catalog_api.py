"""Integration tests untuk Katalog Induk SOP API (Tahap 3 & F).

Menguji:
  - Backend catalog service
  - Database repository
  - API authentication
  - Pagination dan filtering
  - Audit trail
  - Error handling

Catatan: Test ini menggunakan database temporer dan tidak mengubah
database produksi. Endpoint administratif memerlukan admin token.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.catalog.repository import CatalogRepository
from app.catalog.services import SourceInventoryService, DocumentIdentityService
from app.catalog.schemas import IdentityStatusEnum, VerificationMethodEnum
from app.api.catalog_routes import router as catalog_router

# Set admin token for testing
os.environ["NUSANTARA_ADMIN_TOKEN"] = "test-admin-token-0123456789abcdef0123456789abcdef"

ZIP_PATH = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "sop" / "original.zip"


@pytest.fixture
def temp_db():
    """Buat database temporer untuk test."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_path = Path(path)
    yield db_path
    db_path.unlink(missing_ok=True)


@pytest.fixture
def client(temp_db, monkeypatch):
    """TestClient dengan database yang sudah diterapkan migrasi katalog."""
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    monkeypatch.setenv("NUSANTARA_CATALOG_DB_PATH", str(temp_db))
    with TestClient(app) as tc:
        yield tc


@pytest.fixture
def admin_headers():
    return {"X-Admin-Token": os.environ["NUSANTARA_ADMIN_TOKEN"]}


# ---------------------------------------------------------------------------
# Database repository tests
# ---------------------------------------------------------------------------


def test_repository_apply_migration(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    # Verify tables exist
    contents = repo.get_content_by_sha256("nonexistent")
    assert contents is None


def test_repository_upsert_and_get_content(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()

    repo.upsert_content(
        content_id="content-1",
        sha256="abc123",
        file_size=1000,
        page_count=5,
        extracted_text_status="extracted",
    )
    content = repo.get_content_by_sha256("abc123")
    assert content is not None
    assert content["content_id"] == "content-1"
    assert content["sha256"] == "abc123"
    assert content["file_size"] == 1000
    assert content["page_count"] == 5


def test_repository_unique_sha256_constraint(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()

    repo.upsert_content(
        content_id="content-1",
        sha256="dup-sha",
        file_size=1000,
        page_count=5,
        extracted_text_status="extracted",
    )
    # Insert dengan SHA yang sama harus update, bukan gagal
    repo.upsert_content(
        content_id="content-1",
        sha256="dup-sha",
        file_size=2000,
        page_count=10,
        extracted_text_status="pending",
    )
    content = repo.get_content_by_sha256("dup-sha")
    assert content["file_size"] == 2000
    assert content["page_count"] == 10


# ---------------------------------------------------------------------------
# SourceInventoryService tests
# ---------------------------------------------------------------------------


def test_inventory_service_persist(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    service = SourceInventoryService(repo, ZIP_PATH)

    records = service.inventory()
    assert len(records) == 43

    service.persist_inventory(records)

    # Verify unique content count
    unique_shas = {r["content_sha256"] for r in records}
    assert len(unique_shas) == 42

    # Verify documents created for each content
    for sha in unique_shas:
        content = repo.get_content_by_sha256(sha)
        assert content is not None
        doc = repo.get_document_by_content(content["content_id"])
        assert doc is not None
        assert doc["identity_status"] == "UNREVIEWED"


def test_inventory_service_duplicate_group(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    service = SourceInventoryService(repo, ZIP_PATH)

    records = service.inventory()
    service.persist_inventory(records)

    from app.catalog.services import DuplicateDetectionService
    dup_service = DuplicateDetectionService(repo)
    groups = dup_service.find_duplicate_groups()
    assert len(groups) == 1

    expected_sha = (
        "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
    )
    assert groups[0]["content_sha256"] == expected_sha
    assert groups[0]["alias_count"] == 2


# ---------------------------------------------------------------------------
# DocumentIdentityService tests
# ---------------------------------------------------------------------------


def test_identity_service_create_and_update(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    service = DocumentIdentityService(repo)

    # Create content first
    repo.upsert_content(
        content_id="content-1",
        sha256="test-sha-1",
        file_size=1000,
        page_count=5,
        extracted_text_status="extracted",
    )

    # Create identity
    doc_id = service.create_or_update_identity(
        content_id="content-1",
        official_sop_number="DAFDUK-19",
        official_title="SOP DAFDUK-19",
        category="DAFDUK",
        issue_date=None,
        revision="1.0",
        identity_status=IdentityStatusEnum.VISUALLY_VERIFIED,
        verification_method=VerificationMethodEnum.VISUAL,
        verification_notes="Diverifikasi pada halaman 1",
        actor="operator-01",
    )
    assert doc_id is not None

    doc = repo.get_document_by_id(doc_id)
    assert doc is not None
    assert doc["official_sop_number"] == "DAFDUK-19"
    assert doc["official_title"] == "SOP DAFDUK-19"
    assert doc["category"] == "DAFDUK"
    assert doc["identity_status"] == "VISUALLY_VERIFIED"

    # Verify event was recorded
    history = repo.get_verification_history(doc_id)
    assert len(history) == 1
    assert history[0]["new_status"] == "VISUALLY_VERIFIED"
    assert history[0]["previous_status"] is None
    assert history[0]["actor"] == "operator-01"


def test_identity_service_update_transition(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    service = DocumentIdentityService(repo)

    repo.upsert_content(
        content_id="content-2",
        sha256="test-sha-2",
        file_size=1000,
        page_count=3,
        extracted_text_status="extracted",
    )

    # First status: UNREVIEWED
    doc_id = service.create_or_update_identity(
        content_id="content-2",
        official_sop_number=None,
        official_title=None,
        category="UNKNOWN",
        issue_date=None,
        revision=None,
        identity_status=IdentityStatusEnum.UNREVIEWED,
        verification_method=None,
        verification_notes=None,
        actor="operator-01",
    )

    # Transition to VISUALLY_VERIFIED
    service.create_or_update_identity(
        content_id="content-2",
        official_sop_number="PIAK-02",
        official_title="SOP PIAK-02",
        category="PIAK",
        issue_date=None,
        revision=None,
        identity_status=IdentityStatusEnum.VISUALLY_VERIFIED,
        verification_method=VerificationMethodEnum.VISUAL,
        verification_notes="Diverifikasi visual",
        actor="operator-02",
    )

    history = repo.get_verification_history(doc_id)
    assert len(history) == 2
    assert history[0]["previous_status"] == "UNREVIEWED"
    assert history[0]["new_status"] == "VISUALLY_VERIFIED"
    assert history[1]["previous_status"] is None  # First event


def test_identity_service_conflict_not_hidden(temp_db):
    repo = CatalogRepository(db_path=temp_db)
    repo.apply_migration()
    service = DocumentIdentityService(repo)

    repo.upsert_content(
        content_id="content-3",
        sha256="test-sha-3",
        file_size=1000,
        page_count=2,
        extracted_text_status="extracted",
    )

    doc_id = service.create_or_update_identity(
        content_id="content-3",
        official_sop_number="PIAK-02",
        official_title="SOP PIAK-02",
        category="PIAK",
        issue_date=None,
        revision=None,
        identity_status=IdentityStatusEnum.IDENTITY_CONFLICT,
        verification_method=VerificationMethodEnum.VISUAL,
        verification_notes="Nomor dan judul tidak cocok antara halaman",
        actor="operator-03",
    )

    doc = repo.get_document_by_id(doc_id)
    assert doc["identity_status"] == "IDENTITY_CONFLICT"


# ---------------------------------------------------------------------------
# API tests
# ---------------------------------------------------------------------------


def test_catalog_api_routes_registered():
    """Verifikasi semua endpoint katalog terdaftar."""
    routes = [r.path for r in catalog_router.routes if hasattr(r, "path")]
    expected = [
        "/v1/catalog",
        "/v1/catalog/summary",
        "/v1/catalog/duplicates",
        "/v1/catalog/scan",
        "/v1/catalog/export",
    ]
    for path in expected:
        assert any(path in r for r in routes), f"Route {path} tidak terdaftar"


def test_catalog_scan_requires_admin(client):
    """Endpoint scan harus memerlukan autentikasi admin."""
    response = client.post("/v1/catalog/scan")
    assert response.status_code == 403


def test_catalog_scan_with_admin(client, admin_headers):
    """Endpoint scan dengan token admin berhasil."""
    response = client.post("/v1/catalog/scan", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_pdf"] == 43
    assert data["unique_content"] == 42
    assert data["duplicate_groups"] == 1
    assert "Tidak ada file sumber yang diubah" in data["message"]


def test_catalog_list_without_auth(client):
    """Daftar katalog dapat diakses tanpa auth (baca)."""
    response = client.get("/v1/catalog")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


def test_catalog_summary(client):
    response = client.get("/v1/catalog/summary")
    assert response.status_code == 200
    data = response.json()
    assert "total_source_files" in data
    assert "total_unique_content" in data


def test_catalog_duplicates(client, admin_headers):
    # Jalankan inventasi terlebih dahulu agar ada data di database
    client.post("/v1/catalog/scan", headers=admin_headers)
    response = client.get("/v1/catalog/duplicates")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    # The duplicate group should match the known SHA
    assert any(
        g["content_sha256"]
        == "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
        for g in data
    )


def test_catalog_document_not_found(client):
    response = client.get("/v1/catalog/nonexistent-id")
    assert response.status_code == 404


def test_catalog_pagination(client):
    response = client.get("/v1/catalog?limit=5&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["limit"] == 5
    assert data["offset"] == 0
    assert len(data["items"]) <= 5


def test_catalog_filter_by_category(client):
    response = client.get("/v1/catalog?category=DAFDUK")
    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert item["category"] == "DAFDUK"


def test_catalog_export_json(client):
    response = client.get("/v1/catalog/export?format=json")
    assert response.status_code == 200
    data = response.json()
    assert "generated_at" in data
    assert "summary" in data
    assert "documents" in data


def test_catalog_export_csv(client):
    response = client.get("/v1/catalog/export?format=csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers.get("content-type", "")


def test_catalog_export_invalid_format(client):
    response = client.get("/v1/catalog/export?format=xml")
    assert response.status_code == 422
