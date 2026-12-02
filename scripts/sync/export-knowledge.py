#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 Export Knowledge Database to SQL
Ekspor SQLite knowledge database ke file teks SQL untuk transfer via GitHub.
File *.db tidak dapat di-commit (gitignored), jadi diekspor sebagai teks SQL.
"""
import sqlite3
import json
import sys
from pathlib import Path
from datetime import datetime

REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "knowledge" / "production_knowledge.db"
OUTPUT_PATH = REPO_ROOT / "evidence" / "sync" / "knowledge_export.sql"


def export_sqlite_to_sql(db_path: Path, output_path: Path):
    if not db_path.exists():
        print(f"ERROR: Database tidak ditemukan: {db_path}")
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Dapatkan semua tabel
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cursor.fetchall()

    lines = []
    lines.append("-- Nusantara V1 Knowledge Database Export")
    lines.append(f"-- Generated: {datetime.now().isoformat()}")
    lines.append(f"-- Source: {db_path}")
    lines.append("")

    for table in tables:
        table_name = table[0]
        lines.append(f"-- Table: {table_name}")
        lines.append(f"DELETE FROM {table_name};")

        cursor.execute(f"SELECT * FROM {table_name}")
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()

        for row in rows:
            values = []
            for val in row:
                if val is None:
                    values.append("NULL")
                elif isinstance(val, str):
                    escaped = val.replace("'", "''")
                    values.append(f"'{escaped}'")
                elif isinstance(val, bytes):
                    values.append(f"X'{val.hex()}'")
                else:
                    values.append(str(val))
            lines.append(f"INSERT INTO {table_name} ({','.join(columns)}) VALUES ({','.join(values)});")
        lines.append("")

    conn.close()

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Exported {len(tables)} tables to {output_path}")
    print(f"Total rows: {sum(1 for line in lines if line.startswith('INSERT INTO'))}")


if __name__ == "__main__":
    export_sqlite_to_sql(DB_PATH, OUTPUT_PATH)