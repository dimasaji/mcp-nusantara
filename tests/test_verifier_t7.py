"""T7 — Verifier dan grounding (G3).

Tes negatif: klaim "biaya Rp 500.000" tanpa dukungan sumber ditolak.
Pertanyaan di luar SOP di-abstain lewat aturan umum.
Metrik halusinasi numerik pada set kritikal = 0.
"""

from backend.app.sop_engine.verifier import (
    Verifier, verifikasi_atau_perbaiki, _klaim_numerik, _klaim_terdukka,
    _fakta_sumber,
)
from backend.app.sop_engine.sop_record import (
    SopRecord, PersyaratanItem, LangkahItem, Biaya, DasarHukum,
)
from backend.app.sop_engine.composer import compose


def _rekord():
    return SopRecord(
        sop_id="DAFDUK_01", versi="1.0",
        judul="Penerbitan KTP-el Baru Untuk WNI",
        layanan="ktp_el", status_sumber="official",
        source_hash="a" * 64,
        persyaratan=[
            PersyaratanItem(teks="Kartu Keluarga", kelas="wajib", halaman="1"),
        ],
        langkah=[
            LangkahItem(nomor=1, aktor="Pemohon", aktivitas="mengisi Form F1-02 dan mengunggah berkas online", halaman="1"),
        ],
        durasi_total="7 hari kerja",
        biaya=Biaya(nilai=None, satuan="gratis"),
        dasar_hukum=[DasarHukum(jenis="Undang-Undang", nomor="23", tahun="2006", judul="Kependudukan dan Pencatatan Sipil")],
        output_layanan="KTP-el Tercetak",
        provenance="DAFDUK_01.md halaman 1",
    )


def _evidence():
    return [
        {
            "sop_id": "DAFDUK_01",
            "title": "Penerbitan KTP-el Baru Untuk WNI",
            "content": "Biaya: gratis. Waktu pelayanan: 7 hari kerja. Dasar hukum: Undang-Undang Nomor 23 Tahun 2006 tentang Kependudukan dan Pencatatan Sipil.",
            "page": "1",
            "provenance": "DAFDUK_01.md halaman 1",
            "score": 0.9,
        }
    ]


def test_klaim_biaya_tanpa_dukungan_ditolak():
    r = _rekord()
    ev = _evidence()
    # Jawaban klaim biaya Rp 500.000 yang TIDAK ada di sumber.
    jawaban = "Biaya pembuatan KTP-el adalah Rp 500.000."
    hasil = Verifier().verify(jawaban, ev, r, "biaya")
    assert hasil["status"] in ("REPAIR", "ABSTAIN"), hasil
    assert hasil["verified"] is False
    assert any("500.000" in i or "tidak didukung" in i for i in hasil["issues"]), hasil


def test_verifikasi_atau_perbaiki_kembali_ke_deterministik():
    r = _rekord()
    ev = _evidence()
    jawaban = "Biaya KTP-el Rp 500.000."
    hasil = verifikasi_atau_perbaiki(jawaban, ev, r, "biaya")
    # Setelah perbaikan deterministik, biaya harus "gratis" (dari sumber).
    assert "gratis" in hasil["repaired_to"].lower(), hasil
    assert "500.000" not in hasil["repaired_to"], hasil


def test_di_luar_sop_abstain_aturan_umum():
    r = _rekord()
    # Tidak ada evidence sama sekali -> ABSTAIN (aturan umum, bukan kasus khusus).
    hasil = Verifier().verify("Biaya mahal.", [], r, "biaya")
    assert hasil["status"] == "ABSTAIN", hasil
    assert hasil["verified"] is False


def test_relevansi_di_bawah_ambang_abstain():
    r = _rekord()
    ev = [_evidence()[0] | {"score": 0.05}]
    hasil = Verifier().verify("Biaya gratis.", ev, r, "biaya")
    assert hasil["status"] == "ABSTAIN", hasil


def test_halusinasi_numerik_nol_pada_set_kritikal():
    """Setiap klaim numerik dalam jawaban deterministik didukung sumber."""
    r = _rekord()
    ev = _evidence()
    kritikal = [
        ("biaya", compose("biaya", r, ev)),
        ("durasi", compose("durasi", r, ev)),
        ("dasar_hukum", compose("dasar_hukum", r, ev)),
    ]
    hilusinasi = 0
    total_klaim = 0
    fakta = _fakta_sumber(ev)
    for intent, jawaban in kritikal:
        for klaim in _klaim_numerik(jawaban):
            total_klaim += 1
            if not _klaim_terdukka(klaim, fakta):
                hilusinasi += 1
    assert total_klaim > 0, "set kritikal harus mengandung klaim numerik"
    assert hilusinasi == 0, f"halusinasi numerik: {hilusinasi}/{total_klaim}"
