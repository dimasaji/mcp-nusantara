"""Generate semua deliverable Katalog Induk SOP.

Menghasilkan:
  - source_inventory.json (inventory 43 file, 42 konten unik)
  - source_inventory.csv
  - duplicate_groups.json
  - catalog.json (ekspor lengkap dengan metadata)
  - catalog.csv
  - catalog.xlsx (atau CSV fallback jika openpyxl tidak tersedia)

Non-destruktif: hanya membaca ZIP sumber, tidak mengubah database produksi.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# Tambahkan project root dan backend ke path untuk impor modul
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# Set DB path to temp database to avoid modifying production
tmp_db = Path(tempfile.mkdtemp()) / "catalog_deliverables.db"
os.environ["NUSANTARA_CATALOG_DB_PATH"] = str(tmp_db)

from app.catalog.repository import CatalogRepository
from app.catalog.services import (
    SourceInventoryService,
    CatalogExportService,
)
from scripts.sop_catalog_inventory import ZIP_PATH, inventory_zip

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "sop" / "catalog"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Inventarisasi
    print("[1/4] Menjalankan inventarisasi sumber dokumen...")
    records = inventory_zip(ZIP_PATH)
    records_dict = [r.to_dict() for r in records]
    print(f"    {len(records)} PDF, {len({r['content_sha256'] for r in records_dict})} konten unik")

    # 2. Persist ke database temporer
    repo = CatalogRepository(db_path=tmp_db)
    from app.catalog.migration import MIGRATION_SQL
    repo.apply_migration()
    service = SourceInventoryService(repo, ZIP_PATH)
    service.persist_inventory(records_dict)
    print(f"    Data tersimpan di database katalog: {tmp_db}")

    # 3. Generate source_inventory.json dan csv (dari inventory script)
    from scripts.sop_catalog_inventory import (
        INVENTORY_JSON, INVENTORY_CSV, DUPLICATE_GROUPS_JSON,
        write_outputs, build_duplicate_groups,
    )
    groups = build_duplicate_groups(records)
    write_outputs(records, groups)
    print(f"    source_inventory.json -> {INVENTORY_JSON}")
    print(f"    source_inventory.csv  -> {INVENTORY_CSV}")
    print(f"    duplicate_groups.json -> {DUPLICATE_GROUPS_JSON}")

    # 4. Generate catalog export (JSON, CSV, XLSX)
    print("[2/4] Menghasilkan ekspor katalog lengkap...")
    export_service = CatalogExportService(repo)

    # JSON
    catalog_json = export_service.export_json()
    catalog_json_path = OUTPUT_DIR / "catalog.json"
    catalog_json_path.write_text(
        json.dumps(catalog_json, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"    catalog.json -> {catalog_json_path}")
    print(f"    Dokumen dalam ekspor: {len(catalog_json['documents'])}")

    # CSV
    catalog_csv = export_service.export_csv()
    catalog_csv_path = OUTPUT_DIR / "catalog.csv"
    catalog_csv_path.write_text(catalog_csv, encoding="utf-8")
    print(f"    catalog.csv -> {catalog_csv_path}")

    # XLSX (atau CSV fallback)
    catalog_xlsx = export_service.export_xlsx()
    catalog_xlsx_path = OUTPUT_DIR / "catalog.xlsx"
    catalog_xlsx_path.write_bytes(catalog_xlsx)
    print(f"    catalog.xlsx -> {catalog_xlsx_path}")

    # 5. Validasi
    print("[3/4] Validasi deliverable...")
    assert len(records) == 43, f"Harusnya 43 PDF, ditemukan {len(records)}"
    assert len({r["content_sha256"] for r in records_dict}) == 42
    assert catalog_json_path.exists()
    assert catalog_csv_path.exists()
    assert catalog_xlsx_path.exists()
    print("    Semua validasi lulus.")

    print("[4/4] Selesai. Deliverable tersedia di:")
    print(f"  {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
