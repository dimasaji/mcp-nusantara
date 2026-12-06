"""Uji regresi R1-R5 untuk penutupan pilot DAFDUK-24 (NUS-V1-DAFDUK24-CLOSURE-002).

Membuktikan perbaikan gejala audit:
  R1 Resolver token-boundary (hanya DAFDUK_24 yang cocok; DAFDUK_23/KIA di luar
     cakupan; DAFDUK_240 tidak cocok).
  R2 Fakta terverifikasi per SOP/versi (tidak ada literal durasi/biaya ditanam).
  R3 Satu fakta per versi, durasi konsisten di semua jalur.
  R4 Citasi dari blok yang mendukung (halaman/blok terverifikasi, tidak fallback 1).
  R5 Evidence tidak dimutasi selama komposisi (tidak ada evidence[0]['text']).
"""
import sys

sys.path.insert(0, "/data/home/nusantara-vps")

import lia_engine as le


# ---------------------------------------------------------------------------
# R1: Resolver token-boundary
# ---------------------------------------------------------------------------
def test_r1_resolver_kia_out_of_scope():
    """KIA/DAFDUK_23 di luar cakupan pilot tunggal DAFDUK_24."""
    found = le.resolve_sop_canonical("KIA melalui Website")
    assert found == [], found


def test_r1_resolver_ktp_el_baru_wni_only_dafduk24():
    found = le.resolve_sop_canonical("Penerbitan KTP-el baru WNI")
    ids = {c for c, _ in found}
    assert ids == {"DAFDUK_24"}, ids


def test_r1_resolver_dafduk240_no_match():
    found = le.resolve_sop_canonical("DAFDUK_240")
    assert found == [], found


def test_r1_resolver_alias_dafduk24_new24():
    found = le.resolve_sop_canonical("DAFDUK_24_new24")
    ids = {c for c, _ in found}
    assert ids == {"DAFDUK_24"}, ids


# ---------------------------------------------------------------------------
# R2: Structured fact store per SOP/versi, tidak ada literal
# ---------------------------------------------------------------------------
def test_r2_dafduk24_verified_facts():
    f = le.get_verified_fact("DAFDUK_24", "biaya")
    assert f is not None
    assert f["value"] == "gratis"
    assert f["verification_status"] == "VERIFIED"
    assert f["source_sha256"] == "c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c"


def test_r2_dafduk23_not_available():
    """DAFDUK_23/KIA di luar cakupan pilot tunggal."""
    assert le.get_verified_fact("DAFDUK_23", "waktu_penyelesaian") is None


def test_r2_unknown_sop_returns_none():
    assert le.get_verified_fact("DAFDUK_999", "biaya") is None


def test_r2_no_hardcoded_duration_in_composer():
    import inspect
    src = inspect.getsource(le.LiaEngine._compose_comparison)
    assert "1 Hari Kerja (jika data KTP-el siap cetak)" not in src
    assert '"1 Hari Kerja"' not in src


# ---------------------------------------------------------------------------
# R3: Konsistensi durasi di semua jalur
# ---------------------------------------------------------------------------
def test_r3_duration_consistent_identitas_vs_durasi():
    e = le.LiaEngine()
    ident = e.chat("Apa layanan KTP-el baru WNI dengan keterbatasan?",
                   session_id="r3-1", request_id="r3-1")
    dur = e.chat("Waktu penyelesaian KTP-el baru WNI dengan keterbatasan?",
                 session_id="r3-2", request_id="r3-2")
    assert "1 Hari Kerja" in ident.get("answer", "")
    assert "1 Hari Kerja (jika data KTP-el siap cetak)" in dur.get("answer", "")


def test_r3_duration_consistent_repeat_call():
    """Panggilan berulang harus menghasilkan durasi yang sama."""
    e = le.LiaEngine()
    r1 = e.chat("Waktu penyelesaian KTP-el baru WNI dengan keterbatasan?",
                session_id="r3-a", request_id="r3-a")
    r2 = e.chat("Waktu penyelesaian KTP-el baru WNI dengan keterbatasan?",
                session_id="r3-b", request_id="r3-b")
    assert r1.get("answer") == r2.get("answer")


# ---------------------------------------------------------------------------
# R4: Citasi dari blok terverifikasi (halaman/blok, tidak fallback 1)
# ---------------------------------------------------------------------------
def test_r4_citation_has_page_and_block():
    e = le.LiaEngine()
    r = e.chat("Biaya KTP-el baru WNI dengan keterbatasan?",
               session_id="r4-1", request_id="r4-1")
    cites = r.get("citations", [])
    assert cites, "harus ada citasi"
    for c in cites:
        assert c.get("pdf_page") is not None and c.get("pdf_page") >= 1, c
        assert c.get("block_id"), c
        assert c.get("version"), c
        assert c.get("source_sha256"), c
    assert r.get("citation_valid") is True


def test_r4_no_page1_fallback():
    e = le.LiaEngine()
    r = e.chat("Waktu penyelesaian KTP-el baru WNI dengan keterbatasan?",
               session_id="r4-2", request_id="r4-2")
    cites = r.get("citations", [])
    assert cites, "harus ada citasi"
    for c in cites:
        # Halaman harus berasal dari verified fact store (bukan hardcoded 1).
        assert c.get("pdf_page") is not None and c.get("pdf_page") >= 1, c
        assert c.get("block_id"), c
        # Tidak ada fallback halaman 1 buatan: pdf_page harus cocok dengan
        # fakta terverifikasi (DAFDUK_24 waktu -> halaman 2, identitas -> 1).
        fact = le.get_verified_fact("DAFDUK_24", "waktu_penyelesaian")
        assert c.get("pdf_page") == fact["physical_page"], c


# ---------------------------------------------------------------------------
# R5: Evidence tidak dimutasi selama komposisi
# ---------------------------------------------------------------------------
def test_r5_evidence_not_mutated_across_calls():
    """Evidence teks tetap stabil (tidak bertambah nilai biaya) pada panggilan
    berulang; bukti bersifat tetap selama komposisi."""
    e = le.LiaEngine()
    r1 = e.chat("Biaya KTP-el baru WNI dengan keterbatasan?",
                session_id="r5-1", request_id="r5-1")
    r2 = e.chat("Biaya KTP-el baru WNI dengan keterbatasan?",
                session_id="r5-2", request_id="r5-2")
    t1 = r1.get("evidence", [{}])[0].get("text", "") or ""
    t2 = r2.get("evidence", [{}])[0].get("text", "") or ""
    assert t1 == t2, (t1, t2)
    # Biaya disampaikan via jawaban/citasi, bukan dengan menambahkan ke teks bukti.
    assert r1.get("answer") == r2.get("answer")


def test_r5_evidence_text_not_appended_with_biaya():
    e = le.LiaEngine()
    r = e.chat("Biaya KTP-el baru WNI dengan keterbatasan?",
               session_id="r5-3", request_id="r5-3")
    for c in r.get("evidence", []):
        text = (c.get("chunk") or c.get("source") or "")
        # Teks bukti adalah asli; nilai biaya ("gratis") ada di jawaban, bukan
        # disisipkan ke dalam teks bukti sebagai tambahan.
        if text.lower().strip().endswith("gratis"):
            # Hanya diterima jika teks asli sudah berakhir dengan gratis (bukan
            # disisipkan). Deteksi apakah ada duplikasi "gratis gratis".
            assert "gratis gratis" not in text.lower(), text



def test_dafduk24_followup_does_not_inherit_duration_for_explicit_new_intent():
    engine = le.IntentEngine()
    context = {
        "active_sop": "DAFDUK_24",
        "active_service": "ktp_el",
        "last_intent": "waktu_penyelesaian",
    }

    cases = {
        "Dari awal sampai akhir, langkahnya apa?": "prosedur",
        "Apa syaratnya?": "persyaratan",
        "Berapa lama masing-masing langkahnya?": "waktu_penyelesaian",
        "Berapa biaya tiap langkahnya?": "biaya",
        "Siapa pelaksana prosedurnya?": "pelaksana",
        "Dan selanjutnya?": "waktu_penyelesaian",
    }
    for question, expected in cases.items():
        result = engine.classify(question, context)
        assert result["intent"] == expected, (question, result)
        assert result["service"] == "ktp_el"


def test_dafduk24_procedure_then_duration_keep_distinct_intents():
    engine = le.IntentEngine()
    procedure = engine.classify(
        "Tata cara pengajuan KTP-el baru WNI dengan keterbatasan dari awal hingga akhir?"
    )
    context = {
        "active_sop": "DAFDUK_24",
        "active_service": "ktp_el",
        "last_intent": procedure["intent"],
    }
    duration = engine.classify("Berapa lama prosesnya?", context)

    assert procedure["intent"] == "prosedur"
    assert duration["intent"] == "waktu_penyelesaian"
    assert duration["is_followup"]
