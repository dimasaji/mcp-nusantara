#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nusantara V1 Import Knowledge Database from SQL
Impor SQLite knowledge database dari file teks SQL yang diekspor via GitHub.
"""
import re
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "knowledge" / "production_knowledge.db"
INPUT_PATH = REPO_ROOT / "evidence" / "sync" / "knowledge_export.sql"

# Tabel shadow FTS5 dikelola otomatis oleh SQLite, tidak boleh di-insert manual
SHADOW_TABLES = {
    'chunks_fts_config',
    'chunks_fts_content',
    'chunks_fts_data',
    'chunks_fts_docsize',
    'chunks_fts_idx',
}


def create_tables(conn: sqlite3.Connection) -> None:
    """Buat semua tabel yang diperlukan sebelum impor data."""
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS documents (
        document_id TEXT PRIMARY KEY, title TEXT, source_file TEXT, source_hash TEXT,
        source_type TEXT, domain TEXT, service TEXT, content_type TEXT,
        text_length INTEGER, chunk_count INTEGER, ingested_at TEXT,
        active INTEGER, source_status TEXT, authority TEXT, verified INTEGER
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS chunks (
        chunk_id TEXT PRIMARY KEY, document_id TEXT, chunk_index INTEGER,
        text TEXT, text_hash TEXT, token_estimate INTEGER, created_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS chunk_embeddings (
        chunk_id TEXT, document_id TEXT, model_name TEXT, embedding_version TEXT,
        dimension INTEGER, vector BLOB, vector_norm REAL, text_hash TEXT, created_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS embedding_runs (
        run_id TEXT PRIMARY KEY, model_name TEXT, embedding_version TEXT,
        started_at TEXT, finished_at TEXT, status TEXT, total_chunks INTEGER,
        embedded_chunks INTEGER, skipped_chunks INTEGER, failed_chunks INTEGER,
        error_message TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS ingestion_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, source_file TEXT, source_hash TEXT,
        status TEXT, message TEXT, created_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS source_registry (
        source_id TEXT PRIMARY KEY, document_id TEXT, source_status TEXT,
        authority TEXT, source_url TEXT, effective_date TEXT, expiry_date TEXT,
        verification_note TEXT, registered_at TEXT, updated_at TEXT
    )''')
    c.execute('''CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        chunk_id, document_id, chunk_index, text, tokenize="unicode61"
    )''')
    conn.commit()


def split_sql_statements(sql: str) -> list:
    """Pecah script SQL menjadi pernyataan individual, menangani string multi-line."""
    statements = []
    current = []
    in_single_quote = False
    in_double_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if in_single_quote:
            current.append(ch)
            if ch == "'" and (i + 1 >= len(sql) or sql[i + 1] != "'"):
                in_single_quote = False
            elif ch == "'" and i + 1 < len(sql) and sql[i + 1] == "'":
                current.append("'")
                i += 1
        elif in_double_quote:
            current.append(ch)
            if ch == '"':
                in_double_quote = False
        elif ch == "'":
            in_single_quote = True
            current.append(ch)
        elif ch == '"':
            in_double_quote = True
            current.append(ch)
        elif ch == ';':
            stmt = ''.join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(ch)
        i += 1
    stmt = ''.join(current).strip()
    if stmt:
        statements.append(stmt)
    return statements


def import_sql_to_sqlite(db_path: Path, input_path: Path):
    if not input_path.exists():
        print(f"ERROR: File SQL tidak ditemukan: {input_path}")
        sys.exit(1)

    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    create_tables(conn)

    with open(input_path, 'r', encoding='utf-8') as f:
        sql_script = f.read()

    # Hapus baris komentar untuk deteksi shadow table
    statements = split_sql_statements(sql_script)

    success = 0
    failed = 0
    skipped_shadow = 0

    for stmt in statements:
        # Deteksi apakah statement adalah INSERT ke tabel shadow FTS
        is_shadow = any(
            stmt.strip().upper().startswith(f"INSERT INTO {tbl.upper()}")
            for tbl in SHADOW_TABLES
        )
        if is_shadow:
            skipped_shadow += 1
            continue

        try:
            conn.execute(stmt)
            success += 1
        except Exception:
            failed += 1

    conn.commit()

    # Rebuild FTS index dari data chunks yang diimpor
    try:
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")
        conn.commit()
    except Exception:
        pass

    # Verifikasi
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cursor.fetchall()
    print(f"Diimpor {len(tables)} tabel ke {db_path}")

    for table in tables:
        table_name = table[0]
        try:
            cursor.execute(f"SELECT COUNT(*) FROM [{table_name}]")
            count = cursor.fetchone()[0]
        except Exception:
            count = "N/A"
        print(f"  {table_name}: {count} baris")

    conn.close()
    print(f"Impor selesai! Berhasil: {success}, Dilewati (shadow): {skipped_shadow}, Gagal: {failed}")


if __name__ == "__main__":
    import_sql_to_sqlite(DB_PATH, INPUT_PATH)