"""T1 — Satu jalur runtime (answer()).

Tes memastikan answer() menghasilkan SATU request_id dengan jejak per tahap:
engine, SOP terpilih, halaman diambil, keputusan routing. Tidak ada jalur ganda
di dalam answer(). Komponen hanya pakai SopRecord/parser/SessionStore/pii (T2,
T3, T8, T9); tidak ada LLM, tidak ada LiA/Hermes/OpenRouter.
"""

import os
import tempfile
import pytest

from app.sop_engine.orchestrator import SopOrchestrator, AnswerResult
from app.sop_engine.sop_record import SopRecord
from pathlib import Path


def _write_sop(dirpath, name, doc_id, title, service, body, revisi="1.0"):
    content = (
        f"---\nSERVICE: {service}\nCONTENT_TYPE: requirements\nSOURCE_STATUS: official\n"
        f"AUTHORITY: official\nSOURCE_TYPE: government\nDOMAIN: kependudukan\nVERIFIED: true\n"
        f"---\n\n# {title}\n\nDOCUMENT_ID: {doc_id}\nTITLE: {title}\nSERVICE: {service}\n"
        f"CONTENT_TYPE: requirements\nSOURCE_STATUS: official\nAUTHORITY: official\n"
        f"SOURCE_TYPE: government\nDOMAIN: kependudukan\nVERIFIED: true\nREVISI: {revisi}\n\n{body}\n"
    )
    p = Path(dirpath) / f"{name}.md"
    p.write_text(content, encoding="utf-8")
    return p


def test_satu_request_id_jejak_lengkap_semua_tahap():
    d = tempfile.mkdtemp()
    _write_sop(d, "sop1", "SOP-001", "Penerbitan KTP-el Baru Untuk WNI", "ktp_el",
               "Persyaratan: mengisi Form F1-02, Kartu Keluarga, KTP-el. "
               "Proses: mengisi data dan mengunggah berkas online. "
               "Waktu pelayanan: 7 hari kerja. Biaya: gratis. "
               "Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    orch = SopOrchestrator(source_dir=d)
    res = orch.answer("Apa persyaratan KTP-el?", session_id="sesi-1")
    assert isinstance(res, AnswerResult)
    assert len(res.request_id) == 32
    # Satu engine, tidak ada engine kembar.
    assert res.engine == "nusantara-sop-orchestrator"
    assert res.sop_selected == "SOP-001"
    assert res.page_fetched is not None
    assert res.routing_decision == "DELIVER"
    assert not res.abstained
    assert res.verified
    assert "F1-02" in res.answer, res.answer
    assert "KTP-el" in res.answer, res.answer
    # Trace lengkap semua 9 tahap.
    stage_nama = [s.stage for s in res.trace]
    for harapan in ["normalisasi", "konteks", "intent", "resolusi_layanan", "retrieval",
                    "komposisi", "verifikasi", "sitasi", "simpan_sesi"]:
        assert harapan in stage_nama, stage_nama
    # Setiap span ada decision dan durasi.
    for s in res.trace:
        assert s.decision
        assert s.duration_ms >= 0


def test_di_luar_knowledge_abstain():
    d = tempfile.mkdtemp()
    _write_sop(d, "sop1", "SOP-001", "Penerbitan KTP-el Baru Untuk WNI", "ktp_el",
               "Persyaratan: Kartu Keluarga. Proses: mengisi formulir. "
               "Waktu pelayanan: 7 hari kerja. Biaya: gratis. "
               "Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    orch = SopOrchestrator(source_dir=d)
    res = orch.answer("Berapa ongkos kirim ke luar negeri?", session_id="sesi-2")
    assert res.routing_decision == "ABSTAIN"
    assert res.abstained
    assert res.sop_selected is None
    assert "cukup" in res.answer


def test_active_sop_ikut_topik_diganti():
    d = tempfile.mkdtemp()
    _write_sop(d, "sop1", "SOP-001", "Penerbitan KTP-el Baru Untuk WNI", "ktp_el",
               "Persyaratan: KTP. Waktu pelayanan: 7 hari kerja. Biaya: gratis. "
               "Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    _write_sop(d, "sop2", "SOP-002", "Pembuatan Kartu Keluarga", "kk",
               "Persyaratan: Akta Kelahiran. Waktu pelayanan: 3 hari kerja. Biaya: gratis. "
               "Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    orch = SopOrchestrator(source_dir=d)
    r1 = orch.answer("syarat KTP", session_id="sesi-3")
    assert r1.sop_selected == "SOP-001"
    assert orch._store.get_active_sop("sesi-3") == "SOP-001"
    r2 = orch.answer("syarat KK", session_id="sesi-3")
    assert r2.sop_selected == "SOP-002"
    assert orch._store.get_active_sop("sesi-3") == "SOP-002"  # topik beralih
    r3 = orch.answer("syarat KTP lagi", session_id="sesi-3")
    assert r3.sop_selected == "SOP-001"  # kembali ke KTP
    assert orch._store.get_active_sop("sesi-3") == "SOP-001"


def test_dasar_hukum_tidak_dipotong():
    d = tempfile.mkdtemp()
    _write_sop(d, "sop1", "SOP-001", "Penerbitan KTP-el Baru Untuk WNI", "ktp_el",
               "Persyaratan: KTP. Proses: online. Waktu pelayanan: 7 hari kerja. "
               "Biaya: gratis. Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    orch = SopOrchestrator(source_dir=d)
    res = orch.answer("dasar hukum KTP-el", session_id="sesi-5")
    assert res.routing_decision == "DELIVER"
    assert "23" in res.answer, res.answer
    assert "2006" in res.answer, res.answer
    # Tidak terpotong menjadi "Undang-Undang No".
    assert "Undang-Undang Nomor" in res.answer or "Undang-Undang 23" in res.answer


def test_tidak_ada_engine_kembar_dalam_answer():
    d = tempfile.mkdtemp()
    _write_sop(d, "sop1", "SOP-001", "Penerbitan KTP-el Baru Untuk WNI", "ktp_el",
               "Persyaratan: KTP-el. Proses: online. Waktu pelayanan: 7 hari kerja. "
               "Biaya: gratis. Dasar hukum: Undang-Undang Nomor 23 Tahun 2006.")
    orch = SopOrchestrator(source_dir=d)
    res = orch.answer("biaya KTP-el", session_id="sesi-4")
    # Hanya satu jalur: tidak ada pemanggilan LiA / Hermes / OpenRouter dalam trace.
    nama_tahap = [s.stage for s in res.trace]
    assert "lia" not in [n.lower() for n in nama_tahap]
    assert "hermes" not in [n.lower() for n in nama_tahap]
    assert "openrouter" not in [n.lower() for n in nama_tahap]
    assert res.answer
    assert "gratis" in res.answer.lower()
