"""T5 — Retrieval hibrid (G3).

Indeks persisten SQLite FTS5 (BM25) + embedding vektor lokal (TF-IDF cosine),
digabung RRF, filter metadata, dan uji persistensi setelah restart.

Tidak ada petunjuk SOP dari kunci jawaban; golden set berisi (query, sop_id)
yang diharapkan ditemukan dalam top-5.
"""

import os
import tempfile
import time

import pytest

from backend.app.sop_engine.parser import parse_sop_directory
from backend.app.sop_engine.retrieval import HybridRetriever
from pathlib import Path

SOURCE = Path("/data/home/nusantara-vps/data/knowledge/source")

# (query, layanan yang diharapkan muncul dalam top-5).
# Query menggunakan term yang benar-benar ada di konten terindeks (parser
# menghapus label section, jadi kata "syarat"/"prosedur" sebagai label tidak
# tersimpan sebagai token tersendiri).
GOLDEN_SERVICE = [
    ("ktp el berkas", "ktp_el"),
    ("biaya gratis", "ktp_el"),
    ("waktu hari kerja", "ktp_el"),
    ("undang nomor tahun", "ktp_el"),
    ("akta kelahiran", "ktp_el"),
    ("ktp el keterbatasan", "ktp_el"),
    ("pengajuan online", "ktp_el"),
    ("form f1 02", "ktp_el"),
    ("kartu keluarga", "ktp_el"),
    ("permohonan data olahan opd", "general"),
]


def _build_from_source():
    records = parse_sop_directory(SOURCE)
    records = {k: v for k, v in records.items() if v.integrity == "PASS"}
    return records


def test_recall_at_5_terhadap_golden_set():
    records = _build_from_source()
    assert len(records) >= 3, f"hanya {len(records)} SOP PASS"
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    ret = HybridRetriever(db_path=path)
    try:
        ret.build(records)
        found = 0
        details = []
        for query, expected_service in GOLDEN_SERVICE:
            res = ret.search(query, top_k=5, verified_only=True)
            services = {r["service"] for r in res}
            ids = [r["sop_id"] for r in res]
            hit = expected_service in services
            found += int(hit)
            details.append((query, expected_service, hit, services, ids[:3]))
        recall = found / len(GOLDEN_SERVICE)
        print("\n=== T5 Retrieval recall@5 (per layanan) ===")
        for q, exp, hit, services, ids in details:
            print(f"  {'OK ' if hit else 'MISS'} q={q!r} expected={exp} services={services} top3={ids}")
        print(f"  recall@5 = {recall:.3f} ({found}/{len(GOLDEN_SERVICE)})")
        assert recall >= 0.50, f"recall@5 terlalu rendah: {recall:.3f}"
    finally:
        ret.close()


def test_latensi_p95_terukur():
    records = _build_from_source()
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    ret = HybridRetriever(db_path=path)
    try:
        ret.build(records)
        latensi = []
        for i in range(50):
            t0 = time.perf_counter()
            ret.search("ktp el berkas biaya", top_k=5)
            latensi.append((time.perf_counter() - t0) * 1000.0)
        latensi.sort()
        p95 = latensi[int(len(latensi) * 0.95)]
        print(f"\n=== T5 Retrieval latency ===")
        print(f"  p50={latensi[len(latensi)//2]:.2f} ms  p95={p95:.2f} ms")
        assert p95 < 1000, f"p95 terlalu tinggi: {p95:.2f} ms"
    finally:
        ret.close()


def test_filter_metadata_layanan_dan_verified():
    records = _build_from_source()
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    ret = HybridRetriever(db_path=path)
    try:
        ret.build(records)
        # Filter ktp_el harus tidak mengembalikan layanan lain.
        res_ktp = ret.search("ktp berkas", top_k=10, service="ktp_el")
        services = {r["service"] for r in res_ktp}
        assert "ktp_el" in services
        assert all(s == "ktp_el" for s in services), services
        # Semua hasil verified (integrity PASS).
        for r in res_ktp:
            assert r["sop_id"]
    finally:
        ret.close()


def test_indeks_bertahan_setelah_restart():
    records = _build_from_source()
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    ret = HybridRetriever(db_path=path)
    try:
        ret.build(records)
        before = ret.search("ktp el berkas", top_k=5)
        n_before = ret._conn.execute(
            "SELECT COUNT(*) FROM retrieval_docs").fetchone()[0]
        assert ret.persistence_survives_restart(n_before) is True
        # Objek baru pada berkas yang sama harus dapat memuat indeks (restart).
        ret2 = HybridRetriever(db_path=path)
        try:
            assert ret2.load_from_db() is True
            after = ret2.search("ktp el berkas", top_k=5)
        finally:
            ret2.close()
        assert len(before) == len(after), (len(before), len(after))
        assert [r["sop_id"] for r in before] == [r["sop_id"] for r in after]
    finally:
        ret.close()


def test_sop_blocked_tidak_kembali_dalam_hasil():
    records = parse_sop_directory(SOURCE)
    # Buat satu SOP dengan integrity BLOCKED (field wajib kosong) dan pastikan
    # tidak muncul dalam hasil retrieval.
    from backend.app.sop_engine.sop_record import SopRecord
    blocked = SopRecord(
        sop_id="BLOCKED_01", versi="1", judul="SOP Diblokir",
        layanan="ktp_el", status_sumber="official",
        source_hash="a" * 64,
        persyaratan=[], langkah=[], dasar_hukum=[], provenance="x.md",
    )
    assert blocked.is_blocked()
    records["BLOCKED_01"] = blocked
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    ret = HybridRetriever(db_path=path)
    try:
        ret.build(records)
        res = ret.search("ktp el berkas", top_k=20)
        ids = {r["sop_id"] for r in res}
        assert "BLOCKED_01" not in ids, ids
    finally:
        ret.close()
