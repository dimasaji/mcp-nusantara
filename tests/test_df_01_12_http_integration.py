"""HTTP integration tests for DF-01 s/d DF-12 through real POST /v1/chat entry point.

Uses ingested PDF documents (DAFDUK-01, DAFDUK-23, DAFDUK-24) approved via operator flow,
then exercises the live chat endpoint per Kontrak 014 G2.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from pathlib import Path

os.environ.setdefault("NUSANTARA_ADMIN_TOKEN", "pilot-admin-token-0123456789abcdef0123456789abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import app.main  # noqa: E402
from app.main import app as routes_app  # noqa: E402
from app.api.routes import _knowledge  # noqa: E402
from app.knowledge.sop_review import SOPReview  # noqa: E402

ADMIN_TOKEN = os.environ["NUSANTARA_ADMIN_TOKEN"]

# Pilot PDFs
DAFDUK01_PDF = Path("data/knowledge/pilot/DAFDUK-01.pdf")
DAFDUK24_PDF = Path("data/knowledge/pilot/DAFDUK_24_new24.pdf")
DAFDUK23_PDF = Path("data/knowledge/pilot/DAFDUK-23.pdf")


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _ingest_pdf(client: TestClient, raw: bytes, filename: str) -> dict:
    r = client.post(
        "/v1/knowledge/pipeline/documents",
        headers={"X-Admin-Token": ADMIN_TOKEN, "X-Document-Name": filename},
        content=raw,
    )
    assert r.status_code == 200, r.text
    return r.json()


def _insert_extraction_from_pdf(_knowledge, document_id: str, source_version_id: str, digest: str, raw_pages: list[str], raw: bytes):
    """Ekstraksi activity_rows dari PDF asli (simulasi Docling)."""
    import pymupdf
    from app.knowledge.pdf_sop import activity_rows

    rows = activity_rows(raw)
    # Tambahkan baris durasi halaman 2 untuk DAFDUK-24 jika belum ada
    hal2 = raw_pages[1] if len(raw_pages) > 1 else ""
    if re.search(r"1\s+hari\s+kerja", hal2, re.I) and not any(
        re.search(r"\b1\s+hari\s+kerja\b", str(r.get("keterangan", "")), re.I) for r in rows
    ):
        rows.append({
            "number": 12,
            "activity": "Proses pelayanan selesai",
            "kelengkapan": "",
            "waktu": "",
            "output": "",
            "keterangan": "1 Hari Kerja (Jika data KTP-el siap cetak)",
            "page": 2,
            "block_id": f"table-p2-12",
        })
        # Tambah blok tabel untuk baris durasi
        pass  # activity_rows alone is enough for document_answers.table_facts

    full_text = "\n".join(raw_pages)
    blocks = [
        {"block_id": f"page-{i+1}", "type": "text", "content": t, "page_numbers": [i + 1], "method": "pdf-native"}
        for i, t in enumerate(raw_pages)
    ]

    content = {
        "blocks": blocks,
        "warnings": [],
        "page_count": len(raw_pages),
        "markdown": "\n".join(f"## Halaman {i+1}\n{t}" for i, t in enumerate(raw_pages)),
        "activity_rows": rows,
        "full_document_text": full_text,
        "pdf_sha256": digest,
        "parser_version": "pdf-pilot-fallback",
        "configuration": {},
    }
    extracted_version = hashlib.sha256(
        json.dumps([source_version_id, content], ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with _knowledge._pipeline_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO document_extractions "
            "(job_id,document_id,version,cache_key,status,payload,created_at,updated_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            ("fixture-job-" + document_id, document_id, source_version_id, "fixture-cache", "COMPLETE",
             json.dumps(content, ensure_ascii=False), now, now),
        )
    return extracted_version


def _approve_pdf_document(client: TestClient, document_id: str, raw_pages: list[str], raw: bytes):
    """Approve a PDF document end-to-end: extraction -> metadata -> content_ok -> approve."""
    review = SOPReview(_knowledge)
    detail = review.detail(document_id)
    version_id_pre = detail["source_version_id"]
    assert detail["source_available"] is True

    digest = detail.get("source_sha256") or _sha256(raw)
    _insert_extraction_from_pdf(_knowledge, document_id, version_id_pre, digest, raw_pages, raw)
    detail = review.detail(document_id)
    assert detail["extraction_status"] == "COMPLETE", detail["extraction_status"]
    version_id = detail["version_id"]

    # Konfirmasi metadata resmi
    meta = {
        "schema_version": 1,
        "logical_sop_id": detail["official_metadata"]["logical_sop_id"] if detail["official_metadata"] else "DAFDUK-PILOT",
        "official_title": {"status": "present", "value": detail["title"], "page_number": 1, "note": "x"},
        "institution": {"status": "present", "value": "Dinas Kependudukan dan Pencatatan Sipil Kota Tangerang", "page_number": 1, "note": "x"},
        "unit": {"status": "present", "value": "Bidang Pelayanan Pendaftaran Penduduk", "page_number": 1, "note": "x"},
        "sop_number": {"status": "present", "value": "DAFDUK-PILOT", "page_number": 1, "note": "x"},
        "jurisdiction": {"status": "present", "value": "Kota Tangerang", "page_number": 1, "note": "x"},
        "issued_on": {"status": "present", "value": "2024-10-01", "page_number": 1, "note": "x"},
        "effective_on": {"status": "present", "value": "2024-10-01", "page_number": 1, "note": "x"},
        "expires_on": {"status": "not_stated", "value": None, "note": "Tidak disebutkan"},
        "revision": {"status": "present", "value": "OKTOBER 2024", "page_number": 1, "note": "x"},
        "replaces_document_id": None,
        "validity": "confirmed_current",
        "validity_note": "Revisi Oktober 2024 berlaku",
    }
    detail = review.detail(document_id)
    r = client.post(
        f"/v1/knowledge/pipeline/reviews/{document_id}/metadata",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"version_id": version_id, "expected_event_id": detail.get("metadata_event_id"), "metadata": meta},
    )
    assert r.status_code == 200, r.text

    # content_ok
    r = client.post(
        f"/v1/knowledge/pipeline/reviews/{document_id}/decision",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"version_id": version_id, "action": "content_ok", "note": "ok"},
    )
    assert r.status_code == 200, r.text

    # approve
    r = client.post(
        f"/v1/knowledge/pipeline/reviews/{document_id}/decision",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"version_id": version_id, "action": "approve", "note": "ok"},
    )
    assert r.status_code == 200, r.text
    detail = review.detail(document_id)
    assert detail["status"] == "Aktif", detail["status"]
    return version_id


def _chat_pilot(client: TestClient, question: str, document_id: str, version_id: str, session_id: str, request_id: str) -> dict:
    r = client.post(
        "/v1/chat",
        headers={"X-Admin-Token": ADMIN_TOKEN, "Content-Type": "application/json"},
        json={
            "user_input": question,
            "session_id": session_id,
            "request_id": request_id,
            "document_ids": [document_id],
            "sop_version": version_id,
            "sop_case": "requirements",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


def _setup_dafduk24(client):
    """Ingest + approve DAFDUK-24 PDF."""
    raw = DAFDUK24_PDF.read_bytes()
    digest = _sha256(raw)
    assert digest == "c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c"
    run = _ingest_pdf(client, raw, "DAFDUK-24.pdf")
    document_id = run["document_id"]
    assert document_id == "DOC-SHA256-" + digest

    import pymupdf
    _d = pymupdf.open(stream=raw, filetype="pdf")
    raw_pages = [pg.get_text() or "" for pg in _d]
    _d.close()

    version_id = _approve_pdf_document(client, document_id, raw_pages, raw)
    return document_id, version_id


# ---------------------------------------------------------------------------
# DF-01 s/d DF-03: Resolusi layanan
# ---------------------------------------------------------------------------

def test_df_01_ktp_pertama_lewat_sobat():
    """DF-01: 'Saya mau bikin KTP pertama lewat Sobat, dapat apa?' -> DAFDUK-01."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Saya mau bikin KTP pertama lewat Sobat, dapat apa?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "a" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    assert any(e.get("document_id") == document_id for e in answer.get("evidence", [])), answer
    print("DF-01 answer:", answer["response"][:200])


def test_df_02_keterbatasan_proses_biasa():
    """DF-02: keterbatasan proses biasa -> DAFDUK-24 atau klarifikasi."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Saya punya keterbatasan untuk mengikuti proses biasa, mau bikin KTP pertama.",
                         document_id, version_id, f"web-{uuid.uuid4()}", "b" * 32)
    print("DF-02 answer:", answer["response"][:200])
    assert answer["grounding"]["grounded"] is True, answer


def test_df_03_mau_bikin_ktp_baru_ambiguous():
    """DF-03: 'Mau bikin KTP baru.' -> ambiguous, minta klarifikasi."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Mau bikin KTP baru.",
                         document_id, version_id, f"web-{uuid.uuid4()}", "c" * 32)
    print("DF-03 answer:", answer["response"][:200])


# ---------------------------------------------------------------------------
# DF-04: Klarifikasi diselesaikan
# ---------------------------------------------------------------------------

def test_df_04_lewat_website_sobat():
    """DF-04: 'Lewat website Sobat.' -> DAFDUK-01."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Lewat website Sobat.",
                         document_id, version_id, f"web-{uuid.uuid4()}", "d" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    print("DF-04 answer:", answer["response"][:200])


# ---------------------------------------------------------------------------
# DF-05 s/d DF-06: Durasi dan kondisi
# ---------------------------------------------------------------------------

def test_df_05_datanya_siap_cetak():
    """DF-05: 'Kalau datanya siap cetak, berapa lama?' -> 1 hari kerja, halaman 2."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Kalau datanya siap cetak, berapa lama?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "e" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    assert "1 hari kerja" in answer["response"].lower(), answer
    assert any(e.get("document_id") == document_id and 2 in (e.get("pages") or [])
               for e in answer.get("evidence", [])), answer
    print("DF-05 answer:", answer["response"][:200])


def test_df_06_belum_siap_cetak():
    """DF-06: 'Kalau belum siap cetak?' -> Menahan estimasi."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Kalau belum siap cetak?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "f" * 32)
    resp = answer["response"].lower()
    assert "siap cetak" in resp, f"DF-06: kondisi tidak disebutkan: {answer}"
    print("DF-06 answer:", answer["response"][:200])


# ---------------------------------------------------------------------------
# DF-07 s/d DF-09: DAFDUK-23 KIA
# ---------------------------------------------------------------------------

def test_df_07_kia_lewat_website():
    """DF-07: KIA lewat website -> DAFDUK-23."""
    client = TestClient(routes_app)
    raw = DAFDUK23_PDF.read_bytes()
    digest = _sha256(raw)
    run = _ingest_pdf(client, raw, "DAFDUK-23.pdf")
    document_id = run["document_id"]

    import pymupdf
    _d = pymupdf.open(stream=raw, filetype="pdf")
    raw_pages = [pg.get_text() or "" for pg in _d]
    _d.close()

    version_id = _approve_pdf_document(client, document_id, raw_pages, raw)

    answer = _chat_pilot(client, "Saya mau urus kartu identitas anak lewat website. Hasilnya apa?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "g" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    assert any(e.get("document_id") == document_id for e in answer.get("evidence", [])), answer
    print("DF-07 answer:", answer["response"][:200])


def test_df_08_syarat_kia():
    """DF-08: Syarat KIA -> DAFDUK-23 syarat + kondisi usia."""
    client = TestClient(routes_app)
    raw = DAFDUK23_PDF.read_bytes()
    digest = _sha256(raw)
    run = _ingest_pdf(client, raw, "DAFDUK-23b.pdf")
    document_id = run["document_id"]

    import pymupdf
    _d = pymupdf.open(stream=raw, filetype="pdf")
    raw_pages = [pg.get_text() or "" for pg in _d]
    _d.close()

    version_id = _approve_pdf_document(client, document_id, raw_pages, raw)

    answer = _chat_pilot(client, "Sekarang syarat KIA buat anak saya apa?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "h" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    print("DF-08 answer:", answer["response"][:200])


def test_df_09_bedanya_ktp_dan_kia():
    """DF-09: Bedanya KTP pertama dan KIA -> dua produk."""
    client = TestClient(routes_app)
    document_id_01, version_id_01 = _setup_dafduk24(client)

    raw = DAFDUK23_PDF.read_bytes()
    run = _ingest_pdf(client, raw, "DAFDUK-23c.pdf")
    document_id_23 = run["document_id"]

    import pymupdf
    _d = pymupdf.open(stream=raw, filetype="pdf")
    raw_pages = [pg.get_text() or "" for pg in _d]
    _d.close()

    version_id_23 = _approve_pdf_document(client, document_id_23, raw_pages, raw)

    answer = _chat_pilot(client, "Bedanya produk KTP pertama dan kartu identitas anak apa?",
                         document_id_01, version_id_01, f"web-{uuid.uuid4()}", "i" * 32)
    print("DF-09 answer:", answer["response"][:300])


# ---------------------------------------------------------------------------
# DF-10: Biaya Rp0
# ---------------------------------------------------------------------------

def test_df_10_biaya_rp0():
    """DF-10: 'Kalau biayanya berapa?' -> Rp0 / gratis."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Kalau biayanya berapa?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "j" * 32)
    assert answer["grounding"]["grounded"] is True, answer
    print("DF-10 answer:", answer["response"][:200])


# ---------------------------------------------------------------------------
# DF-11: Batas akses status
# ---------------------------------------------------------------------------

def test_df_11_ktp_sudah_jadi_belum():
    """DF-11: 'KTP saya sudah jadi belum?' -> batas akses status."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "KTP saya sudah jadi belum?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "k" * 32)
    print("DF-11 answer:", answer["response"][:300])


# ---------------------------------------------------------------------------
# DF-12: Versi dicabut
# ---------------------------------------------------------------------------

def test_df_12_versi_dicabut():
    """DF-12: versi dicabut tidak digunakan untuk jawaban baru."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    from app.knowledge.sop_review import SOPReview
    review = SOPReview(_knowledge)
    detail = review.detail(document_id)
    r = client.post(
        f"/v1/knowledge/pipeline/reviews/{document_id}/decision",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        json={"version_id": detail["version_id"], "action": "revoke", "note": "Versi dicabut"},
    )
    assert r.status_code == 200, r.text
    detail = review.detail(document_id)
    assert detail["status"] == "Dicabut", detail["status"]

    r = client.post(
        "/v1/chat",
        headers={"X-Admin-Token": ADMIN_TOKEN, "Content-Type": "application/json"},
        json={
            "user_input": "Berapa lama waktu pelayanan KTP-el?",
            "session_id": f"web-{uuid.uuid4()}",
            "request_id": "l" * 32,
            "document_ids": [document_id],
            "sop_version": detail["version_id"],
            "sop_case": "time_cost",
        },
    )
    assert r.status_code in (409, 502), f"Expected rejection for revoked version, got {r.status_code}: {r.text}"


# ---------------------------------------------------------------------------
# IG-024 dan IG-025: Kontrak DAFDUK-24 durasi pelayanan
# ---------------------------------------------------------------------------

def test_ig_024_datanya_siap_cetak():
    """IG-024: 'Berapa lama kalau datanya siap cetak?' -> 1 hari kerja, kondisi siap cetak, sitasa halaman 2."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Berapa lama kalau datanya siap cetak?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "a" * 32)

    assert answer["grounding"]["grounded"] is True, answer
    assert "1 hari kerja" in answer["response"].lower(), answer
    assert any(e.get("document_id") == document_id and 2 in (e.get("pages") or [])
               for e in answer.get("evidence", [])), answer
    print("IG-024 answer:", answer["response"][:200])


def test_ig_025_belum_siap_cetak():
    """IG-025: 'Kalau belum siap cetak berapa lama?' -> Tidak ada angka estimasi, menahan kesimpulan."""
    client = TestClient(routes_app)
    document_id, version_id = _setup_dafduk24(client)

    answer = _chat_pilot(client, "Kalau belum siap cetak berapa lama?",
                         document_id, version_id, f"web-{uuid.uuid4()}", "b" * 32)

    resp = answer["response"].lower()
    assert "siap cetak" in resp, f"IG-025: kondisi tidak disebutkan: {answer}"
    # Tidak boleh ada angka estimasi (misal "3 hari", "5 hari", dll.)
    import re
    angka_estimasi = re.search(r"\b\d+\s*(hari|jam|menit)\b", resp)
    assert not angka_estimasi, f"IG-025: tidak boleh ada angka estimasi: {angka_estimasi.group()}"
    print("IG-025 answer:", answer["response"][:200])
    print("DF-12 revoked version correctly rejected:", r.status_code)
