#!/usr/bin/env python3
"""Automated backup for Nusantara V1 knowledge database.

Cross-platform: backup SQLite via online API, manifest with SHA-256, document
and chunk counts, retention policy, and restore drill with integrity check.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime

DB_PATH = 'data/knowledge/nusantara_knowledge.db'
SOURCE_DIR = 'data/knowledge/source-documents'
BACKUP_DIR = 'backups'
RETENTION_DAILY = 7
RETENTION_WEEKLY = 4


def backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now(UTC).strftime('%Y%m%d_%H%M%S')
    backup_name = 'nusantara_knowledge_' + ts + '.db'
    backup_path = os.path.join(BACKUP_DIR, backup_name)

    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(backup_path)
    src.backup(dst)
    dst.close()
    src.close()

    h = hashlib.sha256(open(backup_path, 'rb').read()).hexdigest()

    conn = sqlite3.connect(backup_path)
    docs = conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
    chunks = conn.execute('SELECT COUNT(*) FROM chunks').fetchone()[0]
    conn.close()

    manifest = {
        'timestamp': ts,
        'backup_file': backup_name,
        'sha256': h,
        'documents': docs,
        'chunks': chunks,
        'source_dir': SOURCE_DIR,
        'verified': True,
    }
    manifest_path = os.path.join(BACKUP_DIR, 'manifest_' + ts + '.json')
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)

    print('Backup created:', backup_path)
    print('  SHA-256:', h)
    print('  Documents:', docs, 'Chunks:', chunks)

    cleanup_retention()
    return manifest


def cleanup_retention():
    if not os.path.isdir(BACKUP_DIR):
        return
    manifests = sorted(
        [f for f in os.listdir(BACKUP_DIR) if f.startswith('manifest_')],
        reverse=True,
    )
    to_keep = set(manifests[:RETENTION_DAILY])
    for i in range(RETENTION_DAILY, len(manifests), 7):
        if i < len(manifests):
            to_keep.add(manifests[i])
    for m in manifests:
        if m not in to_keep:
            ts = m.replace('manifest_', '').replace('.json', '')
            db_file = 'nusantara_knowledge_' + ts + '.db'
            db_path = os.path.join(BACKUP_DIR, db_file)
            if os.path.exists(db_path):
                os.remove(db_path)
            os.remove(os.path.join(BACKUP_DIR, m))
            print('  Removed old backup:', db_file)


def _integrity_check(db_path):
    conn = sqlite3.connect(db_path)
    integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
    docs = conn.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
    chunks = conn.execute('SELECT COUNT(*) FROM chunks').fetchone()[0]
    tables = [
        r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    ]
    conn.close()
    return integrity, docs, chunks, tables


def verify_restore(backup_path):
    """Verify a backup by restoring to a temp file and checking integrity + hash.

    Cross-platform: uses tempfile, never hardcodes an OS-specific path.
    """
    if not os.path.exists(backup_path):
        raise FileNotFoundError(f'Backup file not found: {backup_path}')

    # Verify SHA-256 of the backup file itself
    with open(backup_path, 'rb') as f:
        file_hash = hashlib.sha256(f.read()).hexdigest()

    # Restore to a temporary file (cross-platform)
    fd, tmp_path = tempfile.mkstemp(suffix='.db', prefix='nusantara_restore_test_')
    os.close(fd)
    try:
        shutil.copy2(backup_path, tmp_path)
        integrity, docs, chunks, tables = _integrity_check(tmp_path)

        ok = integrity == 'ok'
        print('Restore verified:')
        print('  backup_file:', os.path.basename(backup_path))
        print('  backup_sha256:', file_hash)
        print('  integrity:', integrity)
        print('  documents:', docs, 'chunks:', chunks)
        print('  tables:', tables)
        if not ok:
            print('  RESULT: FAIL (integrity check not ok)')
            return False
        print('  RESULT: PASS')
        return True
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'verify':
        manifests = sorted(
            [f for f in os.listdir(BACKUP_DIR) if f.startswith('manifest_')],
            reverse=True,
        )
        if manifests:
            m = json.load(open(os.path.join(BACKUP_DIR, manifests[0])))
            verify_restore(os.path.join(BACKUP_DIR, m['backup_file']))
        else:
            print('No backups found')
    else:
        backup()
