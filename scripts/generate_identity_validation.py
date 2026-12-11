"""Generate laporan validasi identitas SOP (Tahap 2).

Membaca source_inventory.json dan duplicate_groups.json, lalu menghasilkan:
  - SOP_IDENTITY_VALIDATION.json — metadata identitas untuk 42 konten unik
  - SOP_IDENTITY_VALIDATION.xlsx — versi spreadsheet (CSV fallback)
  - SOP_CONFLICT_REGISTER.csv — register konflik identitas

PENTING: Tidak ada metadata yang ditebak dari nama file. Semua field
yang tidak diketahui adalah NULL. Semua dokumen awalnya UNREVIEWED.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CATALOG_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "sop" / "catalog"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports" / "sop_catalog"

# Status validitas yang diizinkan (hanya ditetapkan dengan bukti memadai)
VALIDITY_UNKNOWN = "VALIDITY_UNKNOWN"


def load_inventory() -> dict:
    with open(CATALOG_DIR / "source_inventory.json", encoding="utf-8") as f:
        return json.load(f)


def load_duplicates() -> dict:
    with open(CATALOG_DIR / "duplicate_groups.json", encoding="utf-8") as f:
        return json.load(f)


def build_identity_records(inventory: dict, duplicates: dict) -> list[dict]:
    """Bangun record identitas untuk setiap konten unik.

    Tidak menebak nomor SOP, judul, atau tanggal dari nama file.
    Semua field yang tidak diketahui adalah NULL.
    Semua dokumen awalnya UNREVIEWED.
    """
    # Map sha256 → daftar source_filename
    sha_to_files: dict[str, list[str]] = {}
    for rec in inventory["files"]:
        sha = rec["content_sha256"]
        sha_to_files.setdefault(sha, []).append(rec["source_filename"])

    # Kumpulkan semua SHA unik
    unique_shas = list(sha_to_files.keys())

    # Identifikasi kelompok duplikat
    duplicate_shas = set()
    for sha, group in duplicates["groups"].items():
        duplicate_shas.add(sha)

    records: list[dict] = []
    for sha in sorted(unique_shas):
        files = sha_to_files[sha]
        is_duplicate = sha in duplicate_shas

        # Identifikasi potensi conflict: jika lebih dari satu nama file
        # merujuk ke konten SHA-256 yang sama, tandai sebagai candidate
        # IDENTITY_CONFLICT karena nomor SOP resmi tidak boleh disimpulkan
        # dari nama file, dan dua nama file berbeda untuk satu konten
        # memerlukan verifikasi manusia untuk menentukan nomor yang benar.
        has_conflict = len(files) > 1

        record = {
            "content_id": None,  # Akan diisi saat dimigrasikan ke database
            "content_sha256": sha,
            "source_filenames": files,
            "source_file_count": len(files),
            "is_duplicate_content": is_duplicate,
            "file_size": inventory["files"][0]["file_size"] if files else 0,
            # Cari file_size dari record yang cocok
            "official_sop_number": None,  # NULL — tidak boleh ditebak dari nama file
            "official_title": None,       # NULL — tidak boleh ditebak dari nama file
            "category": "UNKNOWN",        # NULL-equivalent — tidak diketahui dari isi
            "issue_date": None,           # NULL — tidak terbaca
            "revision": None,             # NULL — tidak diketahui
            "page_count": 0,              # Akan diisi dari inventory
            "identity_status": "IDENTITY_CONFLICT" if has_conflict else "UNREVIEWED",
            "verification_method": None,
            "verification_notes": (
                "Nama file menunjukkan nomor SOP berbeda untuk konten identik. "
                "Perlu verifikasi visual pada PDF asli."
                if has_conflict
                else "Belum ditinjau. Metadata akan diisi setelah verifikasi visual pada PDF asli."
            ),
            "validity_classification": VALIDITY_UNKNOWN,
            "validity_evidence": None,
            "needs_human_review": True,
        }

        # Ambil file_size dan page_count dari inventory record pertama
        for inv_rec in inventory["files"]:
            if inv_rec["content_sha256"] == sha:
                record["file_size"] = inv_rec["file_size"]
                record["page_count"] = inv_rec["page_count"]
                break

        records.append(record)

    # Urutkan: conflict dulu, kemudian duplicate, kemudian UNREVIEWED
    records.sort(key=lambda r: (
        0 if r["identity_status"] == "IDENTITY_CONFLICT" else 1,
        0 if r["is_duplicate_content"] else 1,
        r["content_sha256"],
    ))

    return records


def write_json(records: list[dict], path: Path) -> None:
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_unique_content": len(records),
        "total_conflict_candidates": sum(1 for r in records if r["identity_status"] == "IDENTITY_CONFLICT"),
        "total_duplicate_content": sum(1 for r in records if r["is_duplicate_content"]),
        "records": records,
    }
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")


def write_csv(records: list[dict], path: Path) -> None:
    fieldnames = [
        "content_sha256",
        "source_filenames",
        "source_file_count",
        "is_duplicate_content",
        "file_size",
        "page_count",
        "official_sop_number",
        "official_title",
        "category",
        "issue_date",
        "revision",
        "identity_status",
        "verification_method",
        "verification_notes",
        "validity_classification",
        "needs_human_review",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            row = {fn: rec.get(fn, "") for fn in fieldnames}
            # source_filenames sebagai string terpisah koma
            row["source_filenames"] = "; ".join(rec.get("source_filenames", []))
            writer.writerow(row)


def write_conflict_register(records: list[dict], path: Path) -> None:
    conflicts = [r for r in records if r["identity_status"] == "IDENTITY_CONFLICT"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "content_sha256",
            "source_filenames",
            "conflict_type",
            "description",
            "required_action",
            "status",
        ])
        for rec in conflicts:
            writer.writerow([
                rec["content_sha256"],
                "; ".join(rec["source_filenames"]),
                "FILENAME_SOP_MISMATCH",
                "Nama file menunjukkan nomor SOP berbeda untuk konten SHA-256 yang identik. "
                "Nomor SOP resmi tidak boleh disimpulkan dari nama file.",
                "Verifikasi visual pada PDF asli untuk menentukan nomor SOP resmi yang benar.",
                "PENDING_HUMAN_REVIEW",
            ])


def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[Tahap 2] Membaca inventarisasi dan duplikasi...")
    inventory = load_inventory()
    duplicates = load_duplicates()

    print(f"  Total file: {inventory['total_pdf']}")
    print(f"  Konten unik: {inventory['unique_content']}")
    print(f"  Kelompok duplikat: {duplicates['duplicate_groups_count']}")

    print("[Tahap 2] Membangun record identitas (tidak ada tebakan metadata)...")
    records = build_identity_records(inventory, duplicates)

    conflict_count = sum(1 for r in records if r["identity_status"] == "IDENTITY_CONFLICT")
    duplicate_count = sum(1 for r in records if r["is_duplicate_content"])
    unreviewed_count = sum(1 for r in records if r["identity_status"] == "UNREVIEWED")

    print(f"  Record identitas: {len(records)}")
    print(f"  UNREVIEWED: {unreviewed_count}")
    print(f"  IDENTITY_CONFLICT: {conflict_count}")
    print(f"  Konten duplikat: {duplicate_count}")

    print("[Tahap 2] Menulis laporan identitas...")
    json_path = REPORTS_DIR / "SOP_IDENTITY_VALIDATION.json"
    csv_path = REPORTS_DIR / "SOP_IDENTITY_VALIDATION.csv"  # CSV sebagai pengganti XLSX
    conflict_path = REPORTS_DIR / "SOP_CONFLICT_REGISTER.csv"

    write_json(records, json_path)
    write_csv(records, csv_path)
    write_conflict_register(records, conflict_path)

    print(f"  SOP_IDENTITY_VALIDATION.json -> {json_path}")
    print(f"  SOP_IDENTITY_VALIDATION.csv  -> {csv_path}")
    print(f"  SOP_CONFLICT_REGISTER.csv    -> {conflict_path}")

    # Validasi
    assert len(records) == 42, f"Harusnya 42 konten unik, ditemukan {len(records)}"
    assert conflict_count >= 1, "Harusnya ada minimal 1 kandidat konflik"
    for rec in records:
        assert rec["official_sop_number"] is None, "Nomor SOP tidak boleh ditebak"
        assert rec["official_title"] is None, "Judul tidak boleh ditebak"
        assert rec["validity_classification"] == VALIDITY_UNKNOWN, "Validitas tidak boleh ditetapkan tanpa bukti"

    print("\n[OK] Semua validasi identitas selesai. Tidak ada metadata yang ditebak.")


if __name__ == "__main__":
    main()
