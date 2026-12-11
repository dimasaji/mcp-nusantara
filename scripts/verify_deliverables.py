"""Verifikasi semua deliverable Katalog Induk SOP."""
import json
from pathlib import Path

CATALOG_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "sop" / "catalog"

print("=== Verifikasi Deliverable Katalog Induk SOP ===\n")

# 1. source_inventory.json
with open(CATALOG_DIR / "source_inventory.json") as f:
    inv = json.load(f)
print(f"1. source_inventory.json")
print(f"   Total PDF: {inv['total_pdf']}")
print(f"   Konten unik: {inv['unique_content']}")
print(f"   File records: {len(inv['files'])}")
assert inv['total_pdf'] == 43
assert inv['unique_content'] == 42
assert len(inv['files']) == 43
print("   [OK]")

# 2. duplicate_groups.json
with open(CATALOG_DIR / "duplicate_groups.json") as f:
    dup = json.load(f)
print(f"\n2. duplicate_groups.json")
print(f"   Kelompok duplikat: {dup['duplicate_groups_count']}")
for sha, group in dup['groups'].items():
    print(f"   SHA-256: {sha}")
    print(f"   File: {group['source_files']}")
    print(f"   Alias count: {group['alias_count']}")
    assert "PIAK_03.pdf" in group['source_files']
    assert any("PERMOHONAN_DATA_INFORMASI_ADMINISTRASI" in sf for sf in group['source_files'])
    assert sha == "55e8c2f39d6bb93d52609607432aef6c0f5f36c6f8d3b4c6dcf111f55383ea51"
print("   [OK]")

# 3. catalog.json
with open(CATALOG_DIR / "catalog.json") as f:
    cat = json.load(f)
print(f"\n3. catalog.json")
print(f"   Dokumen: {len(cat['documents'])}")
print(f"   Summary: {cat['summary']}")
assert len(cat['documents']) == 42
assert 'generated_at' in cat
print("   [OK]")

# 4. catalog.csv
cat_csv = (CATALOG_DIR / "catalog.csv").read_text(encoding="utf-8")
csv_lines = cat_csv.strip().split("\n")
print(f"\n4. catalog.csv")
print(f"   Baris: {len(csv_lines)} (1 header + {len(csv_lines)-1} data)")
assert len(csv_lines) == 43  # 1 header + 42 documents
print("   [OK]")

# 5. catalog.xlsx
xlsx_path = CATALOG_DIR / "catalog.xlsx"
assert xlsx_path.exists()
print(f"\n5. catalog.xlsx")
print(f"   File ada: {xlsx_path.exists()}, ukuran: {xlsx_path.stat().st_size} bytes")
print("   [OK]")

# 6. source_inventory.csv
inv_csv = (CATALOG_DIR / "source_inventory.csv").read_text(encoding="utf-8")
inv_csv_lines = inv_csv.strip().split("\n")
print(f"\n6. source_inventory.csv")
print(f"   Baris: {len(inv_csv_lines)} (1 header + {len(inv_csv_lines)-1} data)")
assert len(inv_csv_lines) == 44  # 1 header + 43 PDFs
print("   [OK]")

print("\n=== Semua deliverable valid! ===")
