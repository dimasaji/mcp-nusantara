#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 Import Knowledge Database from SQL
Impor SQLite knowledge database dari file teks SQL yang diekspor via GitHub.
"""
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "knowledge" / "production_knowledge.db"
INPUT_PATH = REPO_ROOT / "evidence" / "sync" / "knowledge_export.sql"


def import_sql_to_sqlite(db_path: Path, input_path: Path):
    if not input_path.exists():
        print(f"ERROR: File SQL tidak ditemukan: {input_path}")
        sys.exit(1)

    # Buat direktori jika belum ada
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Baca file SQL
    with open(input_path, 'r', encoding='utf-8') as f:
        sql_script = f.read()

    # Eksekusi semua perintah SQL
    cursor.executescript(sql_script)
    conn.commit()

    # Verifikasi
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f"Diimpor {len(tables)} tabel ke {db_path}")

    for table in tables:
        table_name = table[0]
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        print(f"  {table_name}: {count} baris")

    conn.close()
    print("Impor selesai!")


if __name__ == "__main__":
    import_sql_to_sqlite(DB_PATH, INPUT_PATH)