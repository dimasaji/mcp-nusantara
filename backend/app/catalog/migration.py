"""Migrasi skema database untuk Katalog Induk SOP (Tahap 3).

Skema ditambahkan ke database Knowledge Base yang sudah ada
(`data/knowledge/nusantara_knowledge.db`) tanpa mengganti atau menghapus
tabel produksi yang ada.

File ini hanya berisi definisi SQL migrasi. Eksekusi terhadap database
produksi HANYA dilakukan setelah persetujuan pemilik proyek dan
tersedianya rencana rollback (lihat Aturan Persetujuan, pasal 9.1 dan 9.11).
"""

from __future__ import annotations

MIGRATION_VERSION = 1

MIGRATION_SQL = """
-- ========================================================================
-- Katalog Induk SOP — Migrasi v1
-- Tabel-tabel ini ditambahkan ke database Knowledge Base yang sudah ada.
-- Tidak ada tabel produksi yang diubah atau dihapus.
-- ========================================================================

-- 1. catalog_contents: satu record per konten unik (berdasarkan SHA-256)
CREATE TABLE IF NOT EXISTS catalog_contents (
    content_id       TEXT PRIMARY KEY,
    sha256           TEXT NOT NULL UNIQUE,
    file_size        INTEGER NOT NULL,
    page_count       INTEGER NOT NULL,
    extracted_text_status TEXT NOT NULL DEFAULT 'pending',
    created_at       TEXT NOT NULL
);

-- 2. catalog_source_files: seluruh file sumber (alias) yang menunjuk ke konten
CREATE TABLE IF NOT EXISTS catalog_source_files (
    source_id        TEXT PRIMARY KEY,
    content_id       TEXT NOT NULL,
    source_filename  TEXT NOT NULL,
    archive_path     TEXT NOT NULL,
    source_sha256    TEXT NOT NULL,
    file_size        INTEGER NOT NULL,
    created_at       TEXT NOT NULL,
    FOREIGN KEY (content_id) REFERENCES catalog_contents(content_id)
);

CREATE INDEX IF NOT EXISTS idx_catalog_source_files_content_id
    ON catalog_source_files(content_id);
CREATE INDEX IF NOT EXISTS idx_catalog_source_files_sha256
    ON catalog_source_files(source_sha256);

-- 3. catalog_documents: identitas resmi SOP per konten unik
CREATE TABLE IF NOT EXISTS catalog_documents (
    document_id        TEXT PRIMARY KEY,
    content_id         TEXT NOT NULL UNIQUE,
    official_sop_number TEXT,
    official_title     TEXT,
    category           TEXT NOT NULL DEFAULT 'UNKNOWN',
    issue_date         TEXT,
    revision           TEXT,
    identity_status    TEXT NOT NULL DEFAULT 'UNREVIEWED',
    verification_method TEXT,
    verification_notes TEXT,
    updated_at         TEXT NOT NULL,
    FOREIGN KEY (content_id) REFERENCES catalog_contents(content_id)
);

-- 4. catalog_verification_events: riwayat proses verifikasi (audit trail)
CREATE TABLE IF NOT EXISTS catalog_verification_events (
    event_id            TEXT PRIMARY KEY,
    document_id         TEXT NOT NULL,
    previous_status     TEXT,
    new_status          TEXT NOT NULL,
    verification_method TEXT,
    evidence_reference  TEXT,
    actor               TEXT NOT NULL,
    timestamp           TEXT NOT NULL,
    notes               TEXT,
    FOREIGN KEY (document_id) REFERENCES catalog_documents(document_id)
);

CREATE INDEX IF NOT EXISTS idx_catalog_verification_events_document_id
    ON catalog_verification_events(document_id);

-- 5. catalog_ingestion_status: status persiapan ingestion Knowledge Base
CREATE TABLE IF NOT EXISTS catalog_ingestion_status (
    document_id       TEXT PRIMARY KEY,
    content_id        TEXT NOT NULL,
    readiness_status  TEXT NOT NULL DEFAULT 'NOT_READY',
    ingestion_version TEXT,
    ingestion_timestamp TEXT,
    error_details     TEXT,
    FOREIGN KEY (document_id) REFERENCES catalog_documents(document_id),
    FOREIGN KEY (content_id) REFERENCES catalog_contents(content_id)
);

-- ========================================================================
-- Akhir migrasi
-- ========================================================================
"""

# Daftar tabel yang dibuat oleh migrasi ini (untuk laporan handover)
CATALOG_TABLES = [
    "catalog_contents",
    "catalog_source_files",
    "catalog_documents",
    "catalog_verification_events",
    "catalog_ingestion_status",
]

# Rencana rollback: DROP TABLE dalam urutan terbalik (foreign key first)
ROLLBACK_SQL = """
DROP TABLE IF EXISTS catalog_ingestion_status;
DROP TABLE IF EXISTS catalog_verification_events;
DROP TABLE IF EXISTS catalog_documents;
DROP TABLE IF EXISTS catalog_source_files;
DROP TABLE IF EXISTS catalog_contents;
"""

__all__ = ["MIGRATION_VERSION", "MIGRATION_SQL", "ROLLBACK_SQL", "CATALOG_TABLES"]
