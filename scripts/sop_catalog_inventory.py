"""SOP Katalog Induk — Data Inventory (Tahap 1).

Membaca ZIP sumber tanpa mengekstrak atau mengubah arsip,
menghitung SHA-256, ukuran, jumlah halaman, status keterbacaan,
dan status ekstraksi teks untuk seluruh PDF.

Non-destruktif: hanya membaca, tidak menulis ke ZIP atau database.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf  # PyMuPDF

# ---------------------------------------------------------------------------
# Konfigurasi path
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = PROJECT_ROOT / "data" / "knowledge" / "sop" / "original.zip"
OUTPUT_DIR = PROJECT_ROOT / "data" / "knowledge" / "sop" / "catalog"

INVENTORY_JSON = OUTPUT_DIR / "source_inventory.json"
INVENTORY_CSV = OUTPUT_DIR / "source_inventory.csv"
DUPLICATE_GROUPS_JSON = OUTPUT_DIR / "duplicate_groups.json"


@dataclass
class SourceFileRecord:
    """Satu record file sumber dari inventaris ZIP."""

    source_filename: str
    archive_path: str
    file_size: int
    content_sha256: str
    page_count: int
    readable: bool
    text_extracted: bool
    extraction_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ContentGroup:
    """Kelompok file dengan konten identik (sha256 sama)."""

    content_sha256: str
    file_size: int
    page_count: int
    source_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "content_sha256": self.content_sha256,
            "file_size": self.file_size,
            "page_count": self.page_count,
            "source_files": self.source_files,
            "alias_count": len(self.source_files),
        }


def compute_sha256(data: bytes) -> str:
    """Hitung SHA-256 dari bytes."""
    return hashlib.sha256(data).hexdigest()


def read_pdf_metadata(data: bytes, filename: str) -> dict[str, Any]:
    """Baca metadata PDF dari bytes tanpa menulis file ke disk.

    Mengembalikan page_count, readable, text_extracted, extraction_error.
    """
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

        # Coba ekstrak teks dari setiap halaman
        total_text = ""
        for page in doc:
            total_text += page.get_text()
        doc.close()

        stripped = total_text.strip()
        result["text_extracted"] = len(stripped) > 0

    except Exception as exc:  # noqa: BLE001 - tangkap semua kegagalan PDF
        result["extraction_error"] = f"{type(exc).__name__}: {exc}"

    return result


def inventory_zip(zip_path: Path = ZIP_PATH) -> list[SourceFileRecord]:
    """Inventarisasi seluruh PDF dalam ZIP tanpa mengekstrak arsip sumber."""
    records: list[SourceFileRecord] = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if not name.lower().endswith(".pdf"):
                continue

            archive_path = info.filename
            with zf.open(info) as fh:
                data = fh.read()

            file_size = len(data)
            content_sha256 = compute_sha256(data)
            pdf_meta = read_pdf_metadata(data, name)

            records.append(
                SourceFileRecord(
                    source_filename=name,
                    archive_path=archive_path,
                    file_size=file_size,
                    content_sha256=content_sha256,
                    page_count=pdf_meta["page_count"],
                    readable=pdf_meta["readable"],
                    text_extracted=pdf_meta["text_extracted"],
                    extraction_error=pdf_meta["extraction_error"],
                )
            )

    # Urutkan berdasarkan nama file untuk output yang konsisten
    records.sort(key=lambda r: r.source_filename)
    return records


def build_duplicate_groups(
    records: list[SourceFileRecord],
) -> dict[str, ContentGroup]:
    """Kelompokkan file berdasarkan content_sha256 untuk deteksi duplikasi."""
    groups: dict[str, ContentGroup] = {}
    for rec in records:
        sha = rec.content_sha256
        if sha not in groups:
            groups[sha] = ContentGroup(
                content_sha256=sha,
                file_size=rec.file_size,
                page_count=rec.page_count,
            )
        groups[sha].source_files.append(rec.source_filename)
    return groups


def write_outputs(
    records: list[SourceFileRecord],
    groups: dict[str, ContentGroup],
) -> None:
    """Tulis file output inventory (JSON, CSV, dan duplicate groups)."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # --- source_inventory.json ---
    inventory_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_zip": str(ZIP_PATH),
        "total_pdf": len(records),
        "unique_content": len(groups),
        "files": [rec.to_dict() for rec in records],
    }
    INVENTORY_JSON.write_text(
        json.dumps(inventory_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # --- source_inventory.csv ---
    with INVENTORY_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "source_filename",
                "archive_path",
                "file_size",
                "content_sha256",
                "page_count",
                "readable",
                "text_extracted",
                "extraction_error",
            ],
        )
        writer.writeheader()
        for rec in records:
            writer.writerow(rec.to_dict())

    # --- duplicate_groups.json ---
    # Hanya kelompok yang memiliki lebih dari 1 file (duplikat sebenarnya)
    duplicate_groups = {
        sha: group.to_dict()
        for sha, group in groups.items()
        if len(group.source_files) > 1
    }
    duplicate_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_unique_content": len(groups),
        "duplicate_groups_count": len(duplicate_groups),
        "groups": duplicate_groups,
    }
    DUPLICATE_GROUPS_JSON.write_text(
        json.dumps(duplicate_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def main() -> None:
    print(f"[Tahap 1] Membaca ZIP: {ZIP_PATH}")
    records = inventory_zip(ZIP_PATH)
    print(f"  Total PDF ditemukan: {len(records)}")

    groups = build_duplicate_groups(records)
    unique_count = len(groups)
    duplicate_count = sum(1 for g in groups.values() if len(g.source_files) > 1)
    print(f"  Konten unik: {unique_count}")
    print(f"  Kelompok duplikat: {duplicate_count}")

    write_outputs(records, groups)
    print(f"  Output JSON: {INVENTORY_JSON}")
    print(f"  Output CSV:  {INVENTORY_CSV}")
    print(f"  Output duplikat: {DUPLICATE_GROUPS_JSON}")

    # Validasi kriteria penerimaan
    assert len(records) == 43, f"Harusnya 43 PDF, ditemukan {len(records)}"
    assert unique_count == 42, f"Harusnya 42 konten unik, ditemukan {unique_count}"

    # Cek duplikat wajib per kontrak: PIAK_03.pdf dan
    # PERMOHONAN_DATA_INFORMASI_ADMINISTRASI_KEPENDUDUKAN_(UNTUK_INDIVIDU).pdf
    # harus menjadi konten identik dengan SHA-256 yang diketahui.
    EXPECTED_SHA256 = (
        "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
    )
    expected_group = groups.get(EXPECTED_SHA256)
    assert expected_group is not None, (
        f"Kelompok duplikat dengan SHA-256 {EXPECTED_SHA256} harus ditemukan"
    )
    assert "PIAK_03.pdf" in expected_group.source_files, (
        "PIAK_03.pdf harus ada dalam kelompok duplikat"
    )
    assert any(
        "PERMOHONAN_DATA_INFORMASI_ADMINISTRASI_KEPENDUDUKAN" in sf
        for sf in expected_group.source_files
    ), (
        "PERMOHONAN_DATA_INFORMASI_ADMINISTRASI_KEPENDUDUKAN_(UNTUK_INDIVIDU).pdf "
        "harus ada dalam kelompok duplikat"
    )
    print("  [OK] Semua kriteria penerimaan terpenuhi.")


if __name__ == "__main__":
    main()
