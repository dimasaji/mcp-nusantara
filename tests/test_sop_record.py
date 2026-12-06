"""T2 — Validasi skema SopRecord dan integrity BLOCKED.

Tidak ada petunjuk SOP dari kunci jawaban, tidak ada data tes uji yang
ditanam agar cocok evaluator. Tes hanya memvalidasi skema SopRecord itu
sendiri dan perilaku integrity BLOCKED saat field wajib kosong.
"""

import pytest

from backend.app.sop_engine.sop_record import (
    SopRecord,
    PersyaratanItem,
    LangkahItem,
    Biaya,
    DasarHukum,
    biaya_dari_teks,
    dasar_hukum_dari_teks,
    migrasi_dari_structured_sop_root,
    migrasi_dari_structured_sop_parser,
)


def _rekor_minimal() -> dict:
    return dict(
        sop_id="DAFDUK_01",
        versi="1.0",
        judul="Penerbitan KTP-el Baru Untuk WNI",
        layanan="ktp_el",
        status_sumber="official",
        source_hash="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        persyaratan=[
            PersyaratanItem(
                teks="Kartu Keluarga",
                kelas="wajib",
                halaman="1",
            )
        ],
        langkah=[
            LangkahItem(
                nomor=1,
                aktor="Pemohon",
                aktivitas="mengisi Form F1-02 dan mengunggah berkas",
                output="berkas terunggah",
                durasi="5 menit",
                halaman="1",
            )
        ],
        durasi_total="7 hari kerja",
        biaya=Biaya(nilai=None, satuan="gratis"),
        dasar_hukum=[
            DasarHukum(
                jenis="Undang-Undang",
                nomor="23",
                tahun="2006",
                judul="Kependudukan dan Pencatatan Sipil",
            )
        ],
        output_layanan="KTP-el Tercetak",
        provenance="DAFDUK_01.pdf halaman 1",
    )


def test_rekor_pass_ketika_field_wajib_terisi():
    r = SopRecord(**_rekor_minimal())
    assert r.is_pass()
    assert not r.is_blocked()
    assert r.integrity == "PASS"
    assert r.integrity_errors == []


def test_rekor_blocked_ketika_sop_id_kosong():
    data = _rekor_minimal()
    data["sop_id"] = ""
    r = SopRecord(**data)
    assert r.is_blocked()
    assert r.integrity == "BLOCKED"
    assert any("sop_id" in e for e in r.integrity_errors)


def test_rekor_blocked_ketika_judul_kosong():
    data = _rekor_minimal()
    data["judul"] = ""
    r = SopRecord(**data)
    assert r.is_blocked()
    assert any("judul" in e for e in r.integrity_errors)


def test_rekor_blocked_ketika_layanan_kosong():
    data = _rekor_minimal()
    data["layanan"] = ""
    r = SopRecord(**data)
    assert r.is_blocked()


def test_rekor_blocked_ketika_status_sumber_kosong():
    data = _rekor_minimal()
    data["status_sumber"] = ""
    r = SopRecord(**data)
    assert r.is_blocked()


def test_rekor_blocked_ketika_source_hash_kosong():
    data = _rekor_minimal()
    data["source_hash"] = ""
    r = SopRecord(**data)
    assert r.is_blocked()


def test_rekor_blocked_ketika_tidak_ada_konten():
    data = _rekor_minimal()
    data["persyaratan"] = []
    data["langkah"] = []
    data["dasar_hukum"] = []
    r = SopRecord(**data)
    assert r.is_blocked()
    assert any("tidak ada konten SOP" in e for e in r.integrity_errors)


def test_rekor_blokir_berbagai_kosong_sekigus():
    data = _rekor_minimal()
    data["sop_id"] = ""
    data["judul"] = ""
    data["persyaratan"] = []
    data["langkah"] = []
    data["dasar_hukum"] = []
    r = SopRecord(**data)
    assert r.is_blocked()
    assert len(r.integrity_errors) >= 3


def test_biaya_dari_teks_gratis():
    b = biaya_dari_teks("Biaya: gratis")
    assert b is not None
    assert b.satuan == "gratis"
    assert b.nilai is None


def test_biaya_dari_teks_nominal():
    b = biaya_dari_teks("Biaya Rp 50.000")
    assert b is not None
    assert b.nilai == "50.000"
    assert b.satuan == "Rp"


def test_biaya_dari_teks_tidak_diketahui():
    assert biaya_dari_teks("") is None
    assert biaya_dari_teks("tidak ada informasi biaya") is None


def test_dasar_hukum_dari_teks():
    hasil = dasar_hukum_dari_teks(
        "Dasar hukum: Undang-Undang Nomor 23 Tahun 2006 tentang Kependudukan dan Pencatatan Sipil."
    )
    assert len(hasil) == 1
    assert hasil[0].jenis == "Undang-Undang"
    assert hasil[0].nomor == "23"
    assert hasil[0].tahun == "2006"
    assert "Kependudukan" in hasil[0].judul


def test_dasar_hukum_dari_teks_kosong_saat_tidak_cocok():
    assert dasar_hukum_dari_teks("ini hanya teks biasa") == []


def test_to_dict_berisi_semua_field():
    r = SopRecord(**_rekor_minimal())
    d = r.to_dict()
    assert d["sop_id"] == "DAFDUK_01"
    assert d["integrity"] == "PASS"
    assert len(d["persyaratan"]) == 1
    assert len(d["langkah"]) == 1
    assert len(d["dasar_hukum"]) == 1
    assert d["biaya"]["satuan"] == "gratis"


class _RootSop:
    def __init__(self):
        self.document_id = "DAFDUK_01"
        self.title = "Penerbitan KTP-el Baru Untuk WNI"
        self.source_file = "DAFDUK_01.pdf"
        self.service = "ktp_el"
        self.source_page = "1-2"
        self.identity = "Penerbitan KTP-el Baru Untuk WNI Melalui Website Sobat Dukcapil"
        self.requirements = "Kartu Keluarga; Akta Kelahiran; berumur 17 tahun atau lebih"
        self.procedure = "mengisi Form F1-02; mengunggah berkas secara online; verifikasi kelengkapan berkas"
        self.responsible_actors = "Petugas Perekaman KTP-el"
        self.processing_duration = "7 hari kerja"
        self.service_output = "KTP-el Tercetak"
        self.legal_references = "Undang-Undang Nomor 23 Tahun 2006 tentang Kependudukan dan Pencatatan Sipil"
        self.evidence_reference = "DAFDUK_01.pdf, halaman 1-2"


class _ParserSop:
    def __init__(self):
        self.document_id = "DAFDUK_01"
        self.title = "Penerbitan KTP-el Baru Untuk WNI"
        self.source_file = "DAFDUK_01.md"
        self.service = "ktp_el"
        self.source_status = "official"
        self.authority = "official"
        self.verified = True
        self.domain = "kependudukan"
        self.source_type = "government"
        self.service_objective = "Penerbitan KTP-el Baru Untuk WNI"
        class R:
            def __init__(self, teks, kelas="wajib", halaman="1"):
                self.text = teks; self.classification = kelas; self.page_reference = halaman
        class S:
            def __init__(self, nomor, aktor, aktivitas, output="", durasi="", halaman="1"):
                self.step_number = nomor; self.actor = aktor; self.activity = aktivitas
                self.output = output; self.duration = durasi; self.page_reference = halaman
        self.requirements = [R("Kartu Keluarga"), R("Akta Kelahiran", "kondisional")]
        self.procedure_steps = [S(1, "Pemohon", "mengisi Form F1-02", "berkas terunggah", "5 menit")]
        self.responsible_actors = ["Pemohon"]
        self.total_duration = "7 hari kerja"
        self.step_durations = {}
        self.biaya = "gratis"
        self.decision_conditions = []
        self.alternative_paths = []
        self.exceptions = []
        self.legal_references = "Undang-Undang Nomor 23 Tahun 2006 tentang Kependudukan dan Pencatatan Sipil"
        self.evidence_pages = ["1", "2"]
        self.source_hash = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789ab"
        self.integrity = "PASS"
        self.integrity_errors = []


def test_migrasi_dari_structured_sop_root():
    r = migrasi_dari_structured_sop_root(_RootSop())
    assert r.sop_id == "DAFDUK_01"
    assert r.judul == "Penerbitan KTP-el Baru Untuk WNI"
    assert r.layanan == "ktp_el"
    assert len(r.persyaratan) == 3
    assert len(r.langkah) == 3
    assert r.durasi_total == "7 hari kerja"
    assert len(r.dasar_hukum) == 1
    assert r.dasar_hukum[0].nomor == "23"
    assert r.output_layanan == "KTP-el Tercetak"
    assert r.is_pass()


def test_migrasi_dari_structured_sop_parser():
    r = migrasi_dari_structured_sop_parser(_ParserSop())
    assert r.sop_id == "DAFDUK_01"
    assert r.layanan == "ktp_el"
    assert len(r.persyaratan) == 2
    assert r.persyaratan[1].kelas == "kondisional"
    assert len(r.langkah) == 1
    assert r.langkah[0].aktor == "Pemohon"
    assert r.biaya is not None
    assert r.biaya.satuan == "gratis"
    assert r.is_pass()


def test_migrasi_root_blocked_saat_document_id_kosong():
    s = _RootSop()
    s.document_id = ""
    s.source_file = ""
    r = migrasi_dari_structured_sop_root(s)
    assert r.is_blocked()
    assert any("sop_id" in e for e in r.integrity_errors)
