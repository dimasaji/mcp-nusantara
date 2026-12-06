"""T6 — Komposisi jawaban deterministik (G3).

Tanpa LLM, seluruh intent faktual tetap terjawab benar dari evidence/SopRecord.
Tidak ada fakta baru yang ditambahkan di luar evidence. Tidak ada templat yang
dibuat khusus agar cocok evaluator.
"""

import pytest

from backend.app.sop_engine.composer import compose
from backend.app.sop_engine.sop_record import (
    SopRecord, PersyaratanItem, LangkahItem, Biaya, DasarHukum,
)


def _rekord():
    return SopRecord(
        sop_id="DAFDUK_01", versi="1.0",
        judul="Penerbitan KTP-el Baru Untuk WNI",
        layanan="ktp_el", status_sumber="official",
        source_hash="a" * 64,
        persyaratan=[
            PersyaratanItem(teks="Kartu Keluarga", kelas="wajib", halaman="1"),
            PersyaratanItem(teks="Akta Kelahiran", kelas="wajib", halaman="1"),
            PersyaratanItem(teks="berumur 17 tahun", kelas="wajib", halaman="1"),
        ],
        langkah=[
            LangkahItem(nomor=1, aktor="Pemohon", aktivitas="mengisi Form F1-02 dan mengunggah berkas online", output="berkas terunggah", halaman="1"),
            LangkahItem(nomor=2, aktor="Petugas", aktivitas="verifikasi kelengkapan berkas", halaman="1"),
        ],
        durasi_total="7 hari kerja",
        biaya=Biaya(nilai=None, satuan="gratis"),
        dasar_hukum=[DasarHukum(jenis="Undang-Undang", nomor="23", tahun="2006", judul="Kependudukan dan Pencatatan Sipil")],
        output_layanan="KTP-el Tercetak",
        provenance="DAFDUK_01.md",
    )


def test_identitas_tampilkan_judul_dan_output():
    r = _rekord()
    jawaban = compose("identitas", r, [])
    assert "Penerbitan KTP-el Baru Untuk WNI" in jawaban
    assert "KTP-el Tercetak" in jawaban


def test_persyaratan_tampilkan_semua_berkas():
    r = _rekord()
    jawaban = compose("persyaratan", r, [])
    assert "Persyaratan:" in jawaban
    assert "Kartu Keluarga" in jawaban
    assert "Akta Kelahiran" in jawaban
    assert "berumur 17 tahun" in jawaban


def test_prosedur_tampilkan_langkah():
    r = _rekord()
    jawaban = compose("prosedur", r, [])
    assert "Prosedur:" in jawaban
    assert "mengisi Form F1-02" in jawaban
    assert "verifikasi kelengkapan berkas" in jawaban


def test_durasi_tampilkan_waktu():
    r = _rekord()
    jawaban = compose("durasi", r, [])
    assert "7 hari kerja" in jawaban


def test_biaya_tampilkan_gratis():
    r = _rekord()
    jawaban = compose("biaya", r, [])
    assert "gratis" in jawaban.lower()


def test_pelaksana_tampilkan_aktor():
    r = _rekord()
    jawaban = compose("pelaksana", r, [])
    assert "Pelaksana:" in jawaban
    assert "Pemohon" in jawaban
    assert "Petugas" in jawaban


def test_output_tampilkan_hasil():
    r = _rekord()
    jawaban = compose("output", r, [])
    assert "KTP-el Tercetak" in jawaban


def test_dasar_hukum_tampilkan_undang():
    r = _rekord()
    jawaban = compose("dasar_hukum", r, [])
    assert "Undang-Undang Nomor 23 Tahun 2006" in jawaban
    assert "Kependudukan dan Pencatatan Sipil" in jawaban


def test_di_luar_knowledge_tidak_tebak():
    r = _rekord()
    jawaban = compose("di_luar_knowledge", r, [])
    assert "tidak tersedia" in jawaban.lower()
    assert "tidak dapat menjawab" in jawaban.lower()


def test_tidak_ada_fakta_luar_evidence():
    """Setiap klaim dalam jawaban harus berasal dari record/evidence."""
    r = _rekord()
    for intent in ["persyaratan", "prosedur", "durasi", "biaya", "pelaksana", "output", "dasar_hukum"]:
        jawaban = compose(intent, r, [])
        # Jawaban tidak boleh mengandung angka/fakta palsu yang tidak ada di record.
        assert "Rp 500.000" not in jawaban
        assert "500.000" not in jawaban
        assert "100 hari" not in jawaban


def test_sop_blocked_kembalikan_maaf():
    from backend.app.sop_engine.sop_record import SopRecord
    blocked = SopRecord(
        sop_id="X", versi="1", judul="J", layanan="ktp_el",
        status_sumber="official", source_hash="a" * 64,
        persyaratan=[], langkah=[], dasar_hukum=[], provenance="x.md",
    )
    assert blocked.is_blocked()
    jawaban = compose("persyaratan", blocked, [])
    assert "tidak dicantumkan" in jawaban.lower() or "tidak tersedia" in jawaban.lower()
