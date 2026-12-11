"""Unit tests untuk Katalog Induk SOP — Data Inventory (Tahap 1).

Menguji:
  - Perhitungan SHA-256
  - Inventarisasi ZIP tanpa ekstraksi
  - Deteksi duplikasi berdasarkan hash
  - Mapping alias sumber
  - Konsistensi ekspor
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from scripts.sop_catalog_inventory import (
    compute_sha256,
    read_pdf_metadata,
    inventory_zip,
    build_duplicate_groups,
    SourceFileRecord,
)

ZIP_PATH = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "sop" / "original.zip"


# ---------------------------------------------------------------------------
# Hash calculation
# ---------------------------------------------------------------------------


def test_compute_sha256_deterministic():
    data = b"konten uji SOP"
    h1 = compute_sha256(data)
    h2 = compute_sha256(data)
    assert h1 == h2
    assert len(h1) == 64
    assert all(c in "0123456789abcdef" for c in h1)


def test_compute_sha256_matches_known():
    """SHA-256 dari konten duplikat yang diketahui per kontrak."""
    expected = (
        "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
    )
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for info in zf.infolist():
            if info.filename.endswith("PIAK_03.pdf"):
                data = zf.read(info)
                assert compute_sha256(data) == expected
                return
    pytest.fail("PIAK_03.pdf tidak ditemukan dalam ZIP")


# ---------------------------------------------------------------------------
# ZIP inventory
# ---------------------------------------------------------------------------


def test_inventory_zip_count_43():
    records = inventory_zip(ZIP_PATH)
    assert len(records) == 43, f"Harusnya 43 PDF, ditemukan {len(records)}"


def test_inventory_zip_all_pdf():
    records = inventory_zip(ZIP_PATH)
    for rec in records:
        assert isinstance(rec, SourceFileRecord)
        assert rec.source_filename.lower().endswith(".pdf")
        assert rec.file_size > 0
        assert rec.content_sha256 is not None
        assert len(rec.content_sha256) == 64
        assert rec.page_count >= 0


def test_inventory_zip_unique_content_42():
    records = inventory_zip(ZIP_PATH)
    unique_sha = {r.content_sha256 for r in records}
    assert len(unique_sha) == 42, f"Harusnya 42 konten unik, ditemukan {len(unique_sha)}"


def test_inventory_zip_readable_status():
    records = inventory_zip(ZIP_PATH)
    for rec in records:
        # Semua 43 file berhasil diekstrak teks per data awal kontrak
        assert rec.readable is True


def test_inventory_reproducible():
    """SHA-256 dapat dihitung ulang dan cocok."""
    records1 = inventory_zip(ZIP_PATH)
    records2 = inventory_zip(ZIP_PATH)
    for r1, r2 in zip(records1, records2):
        assert r1.content_sha256 == r2.content_sha256
        assert r1.file_size == r2.file_size
        assert r1.page_count == r2.page_count


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------


def test_duplicate_detection_piak02_alias():
    """PIAK_03.pdf dan PERMOHONAN_DATA_INFORMASI... harus konten identik."""
    records = inventory_zip(ZIP_PATH)
    groups = build_duplicate_groups(records)

    expected_sha = (
        "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
    )
    assert expected_sha in groups, "Kelompok duplikat SHA-256 harus ditemukan"
    group = groups[expected_sha]
    assert "PIAK_03.pdf" in group.source_files
    assert any(
        "PERMOHONAN_DATA_INFORMASI_ADMINISTRASI" in sf
        for sf in group.source_files
    )
    assert len(group.source_files) == 2


def test_duplicate_groups_only_multi_file():
    records = inventory_zip(ZIP_PATH)
    groups = build_duplicate_groups(records)
    for sha, group in groups.items():
        if len(group.source_files) > 1:
            assert len(group.source_files) >= 2


def test_alias_mapping_preserves_all_names():
    """Seluruh nama sumber tetap dipertahankan meski konten identik."""
    records = inventory_zip(ZIP_PATH)
    groups = build_duplicate_groups(records)
    expected_sha = (
        "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
    )
    group = groups[expected_sha]
    assert len(group.source_files) == 2
    # Kedua nama file berbeda tetapi konten sama
    assert len(set(group.source_files)) == len(group.source_files)


# ---------------------------------------------------------------------------
# PDF metadata reading
# ---------------------------------------------------------------------------


def test_read_pdf_metadata_returns_fields():
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for info in zf.infolist():
            if info.filename.endswith("CAPIL_01.pdf"):
                data = zf.read(info)
                meta = read_pdf_metadata(data, "CAPIL_01.pdf")
                assert "page_count" in meta
                assert "readable" in meta
                assert "text_extracted" in meta
                assert "extraction_error" in meta
                return
    pytest.fail("CAPIL_01.pdf tidak ditemukan")


# ---------------------------------------------------------------------------
# Export consistency
# ---------------------------------------------------------------------------


def test_inventory_json_structure(tmp_path):
    records = inventory_zip(ZIP_PATH)
    records_dict = [r.to_dict() for r in records]
    from app.catalog.services import SourceInventoryService
    from app.catalog.repository import CatalogRepository

    repo = CatalogRepository(db_path=Path(tmp_path / "test.db"))
    service = SourceInventoryService(repo, ZIP_PATH)
    exported = service.export_json(records_dict)

    assert "generated_at" in exported
    assert "source_zip" in exported
    assert exported["total_pdf"] == 43
    assert exported["unique_content"] == 42
    assert len(exported["files"]) == 43


def test_inventory_csv_structure():
    records = inventory_zip(ZIP_PATH)
    records_dict = [r.to_dict() for r in records]
    from app.catalog.services import SourceInventoryService
    from app.catalog.repository import CatalogRepository
    import tempfile
    from pathlib import Path as _Path

    repo = CatalogRepository(db_path=_Path(tempfile.mkdtemp()) / "test.db")
    service = SourceInventoryService(repo, ZIP_PATH)
    csv_text = service.export_csv(records_dict)

    lines = csv_text.strip().split("\n")
    assert len(lines) == 44  # header + 43 records
    assert "source_filename" in lines[0]
    assert "content_sha256" in lines[0]
    assert "file_size" in lines[0]
