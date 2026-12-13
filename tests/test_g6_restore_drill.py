"""G6 Restore drill test.

Verifies the backup/restore procedure for SQLite + metadata:
1. Creates a real backup via scripts.backup_nusantara.backup().
2. Verifies the backup via scripts.backup_nusantara.verify_restore()
   (cross-platform temp path, SHA-256, PRAGMA integrity_check).
3. Confirms documents/chunks counts match the live database.

Exit criteria (contract Section 6 G6): restore drill succeeds from a real
backup; restored artifacts pass integrity checks.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "knowledge" / "nusantara_knowledge.db"
BACKUP_DIR = ROOT / "backups"


def _db_counts(path: Path) -> tuple[int, int]:
    conn = sqlite3.connect(str(path))
    try:
        docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()
    return docs, chunks, integrity


@pytest.mark.asyncio
async def test_g6_restore_drill():
    """End-to-end restore drill: backup -> verify -> integrity -> counts."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_nusantara

    # 1. Live database counts (before backup)
    live_docs, live_chunks, live_integrity = _db_counts(DB_PATH)
    assert live_integrity == "ok", f"live DB integrity: {live_integrity}"
    assert live_docs > 0, "live DB should contain documents"

    # 2. Create a real backup
    manifest = backup_nusantara.backup()
    assert manifest["verified"] is True
    assert manifest["documents"] == live_docs
    assert manifest["chunks"] == live_chunks

    backup_file = BACKUP_DIR / manifest["backup_file"]
    manifest_file = BACKUP_DIR / f"manifest_{manifest['timestamp']}.json"
    assert backup_file.exists(), f"backup file missing: {backup_file}"
    assert manifest_file.exists(), f"manifest missing: {manifest_file}"

    # 3. Manifest contains SHA-256
    with open(manifest_file, encoding="utf-8") as f:
        saved_manifest = json.load(f)
    assert "sha256" in saved_manifest and len(saved_manifest["sha256"]) == 64

    # 4. Verify restore drill (cross-platform temp path + integrity + hash)
    result = backup_nusantara.verify_restore(str(backup_file))
    assert result is True, "restore drill should pass"

    # 5. Restored artifact matches live counts
    restored_docs, restored_chunks, restored_integrity = _db_counts(backup_file)
    assert restored_integrity == "ok", f"restored DB integrity: {restored_integrity}"
    assert restored_docs == live_docs
    assert restored_chunks == live_chunks

    print(
        f"\nG6 restore drill PASS: backup={manifest['backup_file']} "
        f"sha256={manifest['sha256'][:12]}... docs={live_docs} chunks={live_chunks}"
    )


def test_g6_verify_restore_cli():
    """verify_restore returns True for a real backup (non-async path)."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_nusantara

    # Ensure a backup exists
    backup_nusantara.backup()
    manifests = sorted(
        [f for f in os.listdir(BACKUP_DIR) if f.startswith("manifest_")],
        reverse=True,
    )
    assert manifests, "at least one manifest should exist"
    latest = BACKUP_DIR / manifests[0]
    m = json.load(open(latest, encoding="utf-8"))
    backup_path = BACKUP_DIR / m["backup_file"]

    assert backup_nusantara.verify_restore(str(backup_path)) is True
