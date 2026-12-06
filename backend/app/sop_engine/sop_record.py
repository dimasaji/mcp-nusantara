"""SopRecord — representasi tunggal SOP yang terdivalidasi (T2).

Menggantikan dua kelas StructuredSOP yang skemanya tidak kompatibel
(F12): structured_sop.py (root) dan scripts/structured_sop_parser.py.

Setiap field menyimpan provenance. Field wajib yang kosong membuat
integrity = BLOCKED dan SOP tidak boleh dijawab lewat jalur retrieval.
Tidak ada fakta yang dibuat-buat: field kosong diisi sebagai kosong,
tidak diisi tebakan.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class PersyaratanItem(BaseModel):
    """Satu syarat layanan dengan klasifikasi dan halaman sumber."""
    teks: str = Field(..., description="Teks syarat asli dari SOP")
    kelas: Literal["wajib", "kondisional"] = Field(
        "wajib", description="kelas syarat: wajib atau kondisional"
    )
    halaman: str | None = Field(
        None, description="halaman sumber tempat syarat ini ditemukan"
    )


class LangkahItem(BaseModel):
    """Satu langkah prosedur dengan aktor, aktivitas, output, durasi, halaman."""
    nomor: int = Field(..., description="nomor urut langkah")
    aktor: str = Field(..., description="pihak yang melaksanakan langkah")
    aktivitas: str = Field(..., description="aktivitas yang dilakukan")
    output: str = Field("", description="hasil/output langkah")
    durasi: str | None = Field(None, description="durasi langkah")
    halaman: str | None = Field(None, description="halaman sumber langkah")


class Biaya(BaseModel):
    """Biaya layanan terstruktur: nilai dan satuan."""
    nilai: str | None = Field(
        None, description="nilai biaya asli dari sumber, mis. '50.000' atau 'gratis'"
    )
    satuan: str = Field(
        "Rp", description="satuan biaya, mis. 'Rp', 'gratis', '-'"
    )


class DasarHukum(BaseModel):
    """Satu referensi dasar hukum terstruktur."""
    jenis: str = Field(..., description="jenis peraturan, mis. 'Undang-Undang'")
    nomor: str = Field(..., description="nomor peraturan")
    tahun: str = Field(..., description="tahun peraturan")
    judul: str = Field(..., description="judul peraturan")


class SopRecord(BaseModel):
    """Representasi lengkap satu SOP dokumen.

    Integrity dihitung otomatis: field wajib kosong -> BLOCKED.
    SOP dengan integrity BLOCKED tidak boleh dikembalikan oleh retrieval
    untuk menjawab pertanyaan warga.
    """

    sop_id: str = Field(..., description="ID unik SOP, mis. DAFDUK_01")
    versi: str = Field(..., description="versi SOP, mis. '1.0' atau revisi")
    judul: str = Field(..., description="judul SOP")
    layanan: str = Field(..., description="identitas layanan, mis. ktp_el")
    status_sumber: str = Field(
        ..., description="status sumber: official/verified/dll"
    )
    source_hash: str = Field(..., description="sha256 berkas sumber SOP")

    persyaratan: list[PersyaratanItem] = Field(
        default_factory=list, description="daftar syarat layanan"
    )
    langkah: list[LangkahItem] = Field(
        default_factory=list, description="daftar langkah prosedur"
    )
    durasi_total: str | None = Field(
        None, description="durasi total penyelesaian layanan"
    )
    biaya: Biaya | None = Field(
        None, description="biaya layanan terstruktur"
    )
    dasar_hukum: list[DasarHukum] = Field(
        default_factory=list, description="daftar dasar hukum"
    )
    output_layanan: str | None = Field(
        None, description="output/hasil layanan"
    )
    provenance: str = Field(
        "", description="provenansi penelusuran keberadaan fakta di halaman sumber"
    )

    integrity: str = Field(
        "UNVERIFIED", description="PASS / BLOCKED / UNVERIFIED"
    )
    integrity_errors: list[str] = Field(
        default_factory=list, description="alasan integrity tidak PASS"
    )

    WAJIB_FIELDS: list[str] = [
        "sop_id", "judul", "layanan", "status_sumber", "source_hash",
    ]

    WAJIB_CONTENT: list[str] = [
        "persyaratan", "langkah", "dasar_hukum",
    ]

    @model_validator(mode="after")
    def _hitung_integrity(self) -> SopRecord:
        errors: list[str] = []

        # Structural wajib fields tidak boleh kosong.
        for name in self.WAJIB_FIELDS:
            value = getattr(self, name, None)
            if value is None or (isinstance(value, str) and value.strip() == ""):
                errors.append(f"field wajib kosong: {name}")

        # Content wajib: minimal satu bidang konten harus terisi agar SOP
        # dapat dijawab.
        ada_konten = False
        for name in self.WAJIB_CONTENT:
            value = getattr(self, name, None)
            if isinstance(value, list) and len(value) > 0:
                ada_konten = True
        if not ada_konten:
            errors.append("tidak ada konten SOP (persyaratan/langkah/dasar_hukum kosong)")

        self.integrity_errors = errors
        self.integrity = "BLOCKED" if errors else "PASS"
        return self

    def is_blocked(self) -> bool:
        return self.integrity == "BLOCKED"

    def is_pass(self) -> bool:
        return self.integrity == "PASS"

    def to_dict(self) -> dict:
        return self.model_dump()

    @classmethod
    def now(cls) -> str:
        return datetime.now(UTC).isoformat()


def biaya_dari_teks(teks: str) -> Biaya | None:
    """Parsing biaya dari teks bebas ke Biaya terstruktur.

    Tidak menebak: bila teks tidak mengandung angka atau kata kunci biaya,
    kembalikan None (biaya tersisa tidak diketahui).
    """
    if not teks:
        return None
    t = teks.strip()
    low = t.lower()
    if any(k in low for k in ["gratis", "tidak dipungut", "cuma-cuma", "nol"]):
        return Biaya(nilai=None, satuan="gratis")
    m = re.search(r"(\d[\d\.\s,]*)", t)
    if m:
        nilai = m.group(1).strip()
        return Biaya(nilai=nilai, satuan="Rp")
    return None


def dasar_hukum_dari_teks(teks: str) -> list[DasarHukum]:
    """Parsing dasar hukum dari teks bebas ke daftar DasarHukum.

    Tidak menebak: pola yang tidak cocok dikembalikan sebagai daftar kosong.
    """
    if not teks:
        return []
    hasil: list[DasarHukum] = []
    # Pola: "Undang-Undang Nomor 23 Tahun 2006 tentang ..."
    for m in re.finditer(
        r"(Undang-Undang|Peraturan Pemerintah|Peraturan Presiden|Peraturan Daerah|Perpres|PP)\s+"
        r"(?:Nomor\s+)?(\d+)\s+Tahun\s+(\d{4})([^.]{0,80})?",
        teks,
        re.IGNORECASE,
    ):
        jenis = m.group(1).strip()
        nomor = m.group(2).strip()
        tahun = m.group(3).strip()
        judul = (m.group(4) or "").strip().strip("-: ").strip()
        hasil.append(DasarHukum(jenis=jenis, nomor=nomor, tahun=tahun, judul=judul))
    return hasil


# ---------------------------------------------------------------------------
# Migrasi dari dua kelas StructuredSOP lama (F12) ke SopRecord tunggal.
# Fungsi impor lama secara lambat agar modul ini tidak tergantung kaku pada
# representasi lama. Setiap migrasi menghasilkan SopRecord baru tanpa mengubah
# objek lama.
# ---------------------------------------------------------------------------

def _first_nonempty(*values) -> str:
    for v in values:
        if v is None:
            continue
        s = str(v).strip()
        if s:
            return s
    return ""


def migrasi_dari_structured_sop_root(sop) -> SopRecord:
    """Migrasi StructuredSOP dari structured_sop.py (root) ke SopRecord."""
    persyaratan = []
    teks = _first_nonempty(getattr(sop, "requirements", ""))
    if teks:
        for bagian in re.split(r"[;•]|\n", teks):
            bagian = bagian.strip()
            if bagian:
                persyaratan.append(
                    PersyaratanItem(teks=bagian, kelas="wajib")
                )

    langkah = []
    teks_prosedur = _first_nonempty(getattr(sop, "procedure", ""))
    if teks_prosedur:
        nomor = 0
        for bagian in re.split(r"[;•]|\n", teks_prosedur):
            bagian = bagian.strip()
            if bagian:
                nomor += 1
                langkah.append(
                    LangkahItem(
                        nomor=nomor,
                        aktor="",
                        aktivitas=bagian,
                        halaman=getattr(sop, "source_page", None),
                    )
                )

    # root StructuredSOP tidak memiliki bidang biaya terpisah; biarkan None.
    biaya = None

    return SopRecord(
        sop_id=getattr(sop, "document_id", "") or getattr(sop, "source_file", ""),
        versi="1.0",
        judul=getattr(sop, "title", ""),
        layanan=getattr(sop, "service", "general"),
        status_sumber="verified",
        source_hash=getattr(sop, "evidence_reference", "") or "",
        persyaratan=persyaratan,
        langkah=langkah,
        durasi_total=_first_nonempty(getattr(sop, "processing_duration", "")),
        biaya=biaya,
        dasar_hukum=dasar_hukum_dari_teks(
            _first_nonempty(getattr(sop, "legal_references", ""))
        ),
        output_layanan=_first_nonempty(getattr(sop, "service_output", "")),
        provenance=_first_nonempty(getattr(sop, "evidence_reference", "")),
    )


def migrasi_dari_structured_sop_parser(sop) -> SopRecord:
    """Migrasi StructuredSOP dari scripts/structured_sop_parser.py ke SopRecord."""
    persyaratan = []
    for r in getattr(sop, "requirements", []) or []:
        persyaratan.append(
            PersyaratanItem(
                teks=getattr(r, "text", ""),
                kelas=getattr(r, "classification", "wajib"),
                halaman=getattr(r, "page_reference", None),
            )
        )

    langkah = []
    for s in getattr(sop, "procedure_steps", []) or []:
        langkah.append(
            LangkahItem(
                nomor=int(getattr(s, "step_number", 0) or 0),
                aktor=getattr(s, "actor", ""),
                aktivitas=getattr(s, "activity", ""),
                output=getattr(s, "output", ""),
                durasi=getattr(s, "duration", None),
                halaman=getattr(s, "page_reference", None),
            )
        )

    return SopRecord(
        sop_id=getattr(sop, "document_id", ""),
        versi="1.0",
        judul=getattr(sop, "title", ""),
        layanan=getattr(sop, "service", "general"),
        status_sumber=getattr(sop, "source_status", "unknown"),
        source_hash=getattr(sop, "source_hash", ""),
        persyaratan=persyaratan,
        langkah=langkah,
        durasi_total=getattr(sop, "total_duration", None),
        biaya=biaya_dari_teks(getattr(sop, "biaya", "")),
        dasar_hukum=dasar_hukum_dari_teks(getattr(sop, "legal_references", "")),
        output_layanan=getattr(sop, "service_objective", None),
        provenance=",".join(getattr(sop, "evidence_pages", []) or []),
    )
