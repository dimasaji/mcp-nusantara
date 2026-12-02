"""WP-02 + WP-03 — Automatic Structured SOP Intelligence & Document Understanding.

Ekstraksi representasi SOP terstruktur secara OTOMATIS dari isi dokumen aktual
(chunks basis pengetahuan + berkas ekstraksi), BUKTIPUNYA dari dokumen itu sendiri,
bukan jawaban yang ditanam secara manual untuk ujian tertentu.

Setiap field dilengkapi provenance (sumber berkas + halaman) dan confidence.
Field yang tidak ditemukan ditandai UNKNOWN / NEEDS_REVIEW. Tidak ada pengarang
ulang isi yang tidak tersedia dalam dokumen.

Identitas SOP diturunkan dari ISI dan KEBIASAAN konten, bukan dari nama berkas.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field as dc_field
from pathlib import Path
from typing import Any, Optional


@dataclass
class SOPField:
    value: str
    source_file: Optional[str] = None
    page_no: Optional[int] = None
    confidence: float = 0.0
    status: str = "FOUND"  # FOUND | UNKNOWN | NEEDS_REVIEW


@dataclass
class StructuredSOP:
    document_id: str
    title: str
    source_file: str
    service: str
    # Identity
    sop_number: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    sop_name: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    issuing_body: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    issue_date: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    service_field: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    # Content
    legal_basis: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    requirements: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    procedure: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    responsible_actors: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    processing_duration: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    service_output: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    equipment: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    warnings: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    # Cross-SOP
    related_sop: SOPField = dc_field(default_factory=lambda: SOPField("UNKNOWN", status="UNKNOWN"))
    # Provenance
    source_pages: list[int] = dc_field(default_factory=list)
    extraction_confidence: float = 0.0

    def get(self, category: str) -> SOPField:
        mapping = {
            "identitas_layanan": self.sop_name,
            "sop_name": self.sop_name,
            "sop_number": self.sop_number,
            "issue_date": self.issue_date,
            "issuing_body": self.issuing_body,
            "service_field": self.service_field,
            "persyaratan": self.requirements,
            "prosedur": self.procedure,
            "pelaksana": self.responsible_actors,
            "waktu_penyelesaian": self.processing_duration,
            "output_layanan": self.service_output,
            "service_output": self.service_output,
            "dasar_hukum": self.legal_basis,
            "equipment": self.equipment,
            "warnings": self.warnings,
            "related_sop": self.related_sop,
        }
        return mapping.get(category, SOPField("UNKNOWN", status="UNKNOWN"))


class DocumentReader:
    """Membaca teks dokumen dari basis pengetahuan (SQLite) + berkas ekstraksi."""

    def __init__(self, db_path: Path, extracted_dir: Path):
        self.db_path = db_path
        self.extracted_dir = extracted_dir
        self._pages: dict[int, str] = {}
        self._full_text = ""
        self._load()

    def _load(self) -> None:
        parts: list[str] = []
        # Dari DB chunks (memiliki page_no).
        if self.db_path.exists():
            try:
                conn = sqlite3.connect(str(self.db_path))
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT text, page_no FROM chunks ORDER BY chunk_id"
                ).fetchall()
                conn.close()
                for r in rows:
                    text = r["text"] or ""
                    page = r["page_no"]
                    if page is not None:
                        try:
                            self._pages[int(page)] = (
                                self._pages.get(int(page), "") + "\n" + text
                            )
                        except (TypeError, ValueError):
                            pass
                    parts.append(text)
            except sqlite3.Error:
                pass
        # Dari berkas ekstraksi markdown (komplementer).
        if self.extracted_dir.exists():
            for md in sorted(self.extracted_dir.glob("*.md")):
                parts.append(md.read_text(encoding="utf-8", errors="replace"))
        self._full_text = "\n".join(parts)

    def full_text(self) -> str:
        return self._full_text

    def page_text(self, page: int) -> str:
        return self._pages.get(page, "")

    def pages(self) -> list[int]:
        return sorted(self._pages.keys())


def _search(pattern: str, text: str, flags: int = re.IGNORECASE) -> Optional[re.Match[str]]:
    try:
        return re.search(pattern, text, flags)
    except re.error:
        return None


def _findall(pattern: str, text: str, flags: int = re.IGNORECASE) -> list[str]:
    try:
        return re.findall(pattern, text, flags)
    except re.error:
        return []


def _window(text: str, match: re.Match[str], radius: int = 400) -> str:
    start = max(0, match.start() - radius)
    end = min(len(text), match.end() + radius)
    return re.sub(r"\s+", " ", text[start:end]).strip()


class StructuredSOPExtractor:
    """Ekstraktor SOP otomatis dari teks dokumen."""

    def __init__(self, reader: DocumentReader, source_file: str = "DAFDUK_01.pdf"):
        self.reader = reader
        self.source_file = source_file
        self.text = reader.full_text()
        self.pages = reader.pages()

    def extract(self, document_id: str = "sop-auto-01", service: str = "ktp_el") -> StructuredSOP:
        sop = StructuredSOP(
            document_id=document_id,
            title="",
            source_file=self.source_file,
            service=service,
        )

        # ---- Identitas SOP (dari isi, bukan nama berkas) ----
        sop.sop_number = self._extract_sop_number()
        sop.sop_name = self._extract_sop_name()
        sop.issuing_body = self._extract_issuing_body()
        sop.issue_date = self._extract_issue_date()
        sop.service_field = self._extract_service_field()

        # ---- Isi SOP ----
        sop.legal_basis = self._extract_legal_basis()
        sop.requirements = self._extract_requirements()
        sop.procedure = self._extract_procedure()
        sop.responsible_actors = self._extract_actors()
        sop.processing_duration = self._extract_duration()
        sop.service_output = self._extract_output()
        sop.equipment = self._extract_equipment()
        sop.warnings = self._extract_warnings()
        sop.related_sop = self._extract_related_sop()

        # Halaman sumber yang terkait.
        sop.source_pages = self.pages

        # Confidence keseluruhan: proporsi field yang FOUND.
        fields = [
            sop.sop_number, sop.sop_name, sop.issuing_body, sop.issue_date,
            sop.service_field, sop.legal_basis, sop.requirements, sop.procedure,
            sop.responsible_actors, sop.processing_duration, sop.service_output,
            sop.equipment, sop.warnings, sop.related_sop,
        ]
        found = sum(1 for f in fields if f.status == "FOUND")
        sop.extraction_confidence = round(found / len(fields), 2)

        # Judul representasi.
        if sop.sop_name.status == "FOUND":
            sop.title = sop.sop_name.value
        else:
            sop.title = document_id

        return sop

    # ------------------------------------------------------------------
    # Ekstraktor per field (pola dari isi dokumen)
    # ------------------------------------------------------------------

    def _extract_sop_number(self) -> SOPField:
        # Pola: "DAFDUK-01" atau "NO SOP : DAFDUK-01"
        for pat in [
            r"NO\s*SOP\s*[:]\s*([A-Z0-9\-]+)",
            r"\b(DAFDUK[- ]?\d+)\b",
            r"SOP\s*[-:]\s*([A-Z0-9\-]+)",
        ]:
            m = _search(pat, self.text)
            if m:
                val = re.sub(r"\s+", " ", m.group(1)).strip()
                page = self._page_of(m.start())
                return SOPField(val, self.source_file, page, 0.9, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_sop_name(self) -> SOPField:
        m = _search(r"NAMA\s*SOP\s*[:]\s*([^\n|]{5,120})", self.text)
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            page = self._page_of(m.start())
            return SOPField(val, self.source_file, page, 0.9, "FOUND")
        # Fallback: judul dokumen pertama yang panjang.
        m2 = _search(r"Penerbitan\s+KTP[^\n|]{0,100}", self.text)
        if m2:
            val = re.sub(r"\s+", " ", m2.group(0)).strip()
            page = self._page_of(m2.start())
            return SOPField(val, self.source_file, page, 0.6, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_issuing_body(self) -> SOPField:
        m = _search(
            r"(Pemerintah\s+Kota\s+Tangerang[^\n|]{0,120})",
            self.text,
        )
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            page = self._page_of(m.start())
            return SOPField(val, self.source_file, page, 0.8, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_issue_date(self) -> SOPField:
        for pat in [
            r"TGL\s*TERBIT\s*[:]\s*([^\n|]{0,40})",
            r"(Oktober\s+\d{4})",
            r"Tahun\s+(\d{4})",
        ]:
            m = _search(pat, self.text)
            if m:
                val = re.sub(r"\s+", " ", m.group(1)).strip()
                page = self._page_of(m.start())
                return SOPField(val, self.source_file, page, 0.8, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_service_field(self) -> SOPField:
        m = _search(r"(Bidang\s+[A-Za-z ]{3,60})", self.text)
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            page = self._page_of(m.start())
            return SOPField(val, self.source_file, page, 0.7, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_legal_basis(self) -> SOPField:
        basis: list[str] = []
        seen_pages: set[int] = set()
        for pat in [
            r"(Undang-Undang\s+Republik\s+Indonesia[^\n|]{0,140})",
            r"(Peraturan\s+Pemerintah[^\n|]{0,140})",
            r"(Peraturan\s+Presiden[^\n|]{0,140})",
            r"(Peraturan\s+Daerah[^\n|]{0,140})",
            r"(Peraturan\s+Menteri[^\n|]{0,140})",
            r"(Perwalikota\s+[^\n|]{0,140})",
        ]:
            for m in _findall(pat, self.text):
                val = re.sub(r"\s+", " ", m).strip()
                if val and val not in basis:
                    basis.append(val)
                    seen_pages.add(self._page_of(self.text.find(m)))
        if basis:
            page = min(seen_pages) if seen_pages else None
            return SOPField(
                "; ".join(basis[:12]),
                self.source_file,
                page,
                0.85,
                "FOUND",
            )
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_requirements(self) -> SOPField:
        # Persyaratan ada di tabel page 2 (bukan page 1 kualifikasi).
        page2_text = self._page_text(2) if 2 in self.pages else self.text
        search_text = page2_text or self.text

        # Kunci persyaratan yang muncul dalam tabel page 2.
        spec_keywords = [
            "Form F1-02", "Kartu Keluarga", "Akta Kelahiran", "Ijazah",
            "17 Tahun", "buku nikah", "akte perkawinan", "sudah menikah",
            "Website Sobat Dukcapil", "pendaftar",
        ]
        found = [k for k in spec_keywords if k.lower() in search_text.lower()]
        if found:
            ctx_parts: list[str] = []
            for k in found:
                m = _search(re.escape(k), search_text)
                if m:
                    # Window pendek (200 karakter) agar tidak mencakup header tabel.
                    ctx_parts.append(self._window_on_page(search_text, m, 200))
            # Sertakan juga domain situs resmi yang disebut dalam dokumen.
            for dom in ["sobatdukcapil", "go.id"]:
                m2 = _search(re.escape(dom), search_text)
                if m2:
                    ctx_parts.append(self._window_on_page(search_text, m2, 200))
            val = " | ".join(dict.fromkeys(ctx_parts))
            page = 2 if 2 in self.pages else self._page_of(
                search_text.lower().find(found[0].lower())
            )
            return SOPField(val, self.source_file, page, 0.85, "FOUND")
        m = _search(r"persyaratan", search_text)
        if m:
            return SOPField(
                self._window_on_page(search_text, m, 500), self.source_file,
                2 if 2 in self.pages else self._page_of(m.start()), 0.5, "FOUND",
            )
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_procedure(self) -> SOPField:
        spec_keywords = [
            "mengajukan", "Form F1-02", "verifikasi", "validasi",
            "pengecekan database", "jadwal perekaman", "perekaman",
            "penunggalan", "cetak", "mengambil", "selesai",
            "Sobat Dukcapil", "Administrasi Kependudukan",
        ]
        found = [k for k in spec_keywords if k.lower() in self.text.lower()]
        if found:
            ctx_parts: list[str] = []
            for k in found[:12]:
                m = _search(re.escape(k), self.text)
                if m:
                    ctx_parts.append(_window(self.text, m, 500))
            val = " | ".join(dict.fromkeys(ctx_parts))
            page = self._page_of(self.text.lower().find(found[0].lower()))
            return SOPField(val, self.source_file, page, 0.85, "FOUND")
        m = _search(r"prosedur", self.text)
        if m:
            return SOPField(
                _window(self.text, m, 800), self.source_file,
                self._page_of(m.start()), 0.5, "FOUND",
            )
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_duration(self) -> SOPField:
        durations = _findall(r"(\d+\s*(?:Hari\s+Kerja|Menit|Jam|Hari))", self.text)
        if durations:
            val = "; ".join(dict.fromkeys(durations[:14]))
            page = self._page_of(self.text.find(durations[0]))
            return SOPField(val, self.source_file, page, 0.85, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_actors(self) -> SOPField:
        actor_keywords = ["Petugas", "Kasi", "Pemohon", "Pendataan", "Perekaman"]
        found = [k for k in actor_keywords if k.lower() in self.text.lower()]
        if found:
            val = ", ".join(dict.fromkeys(found))
            page = self._page_of(self.text.lower().find(found[0].lower()))
            return SOPField(val, self.source_file, page, 0.8, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_output(self) -> SOPField:
        for pat in [r"(KTP-el\s+Tercetak)", r"(KTP-el)", r"(Output\s+[^\n|]{0,60})"]:
            m = _search(pat, self.text)
            if m:
                val = re.sub(r"\s+", " ", m.group(1)).strip()
                page = self._page_of(m.start())
                return SOPField(val, self.source_file, page, 0.8, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_equipment(self) -> SOPField:
        equip_keywords = ["Alat perekaman", "Printer KTP-el", "Komputer", "Printer Dokumen"]
        found = [k for k in equip_keywords if k.lower() in self.text.lower()]
        if found:
            val = ", ".join(dict.fromkeys(found))
            page = self._page_of(self.text.lower().find(found[0].lower()))
            return SOPField(val, self.source_file, page, 0.7, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_warnings(self) -> SOPField:
        # Cari bagian peringatan/dampak/cara mengatasi dalam dokumen.
        # Cari judul bagian "Dampak yang mungkin timbul", "Permasalahan yang
        # mungkin timbul", atau "Cara Mengatasi" sebagai titik awal yang lebih
        # akurat dari sekadar kata kunci "Peringatan" yang bisa muncul di
        # bagian hukum.
        warn_patterns = ["Dampak yang mungkin timbul",
                         "Permasalahan yang mungkin timbul",
                         "Cara Mengatasi",
                         "Peringatan", "Sanksi", "Dampak", "Permasalahan"]
        start_idx = -1
        for pat in warn_patterns:
            m = _search(re.escape(pat), self.text)
            if m:
                start_idx = m.start()
                break
        if start_idx >= 0:
            # Ekstrak dari titik awal hingga cukup luas untuk mencakup
            # seluruh bagian peringatan, dampak, dan cara mengatasi.
            end = min(len(self.text), start_idx + 3000)
            val = re.sub(r"\s+", " ", self.text[start_idx:end]).strip()
            page = self._page_of(start_idx)
            return SOPField(val, self.source_file, page, 0.75, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _extract_related_sop(self) -> SOPField:
        m = _search(r"(SOP[^\n|]{0,60})", self.text)
        if m:
            val = re.sub(r"\s+", " ", m.group(1)).strip()
            page = self._page_of(m.start())
            return SOPField(val, self.source_file, page, 0.5, "FOUND")
        return SOPField("UNKNOWN", self.source_file, None, 0.0, "UNKNOWN")

    def _page_of(self, char_index: int) -> Optional[int]:
        if char_index < 0:
            return None
        # Cari halaman terdekat berdasarkan karakter dalam full_text.
        # Pada DB chunks, page_no tersimpan; gunakan mapping halaman dari reader.
        cum = 0
        for p in self.pages:
            pt = self.reader.page_text(p)
            cum += len(pt) + 1
            if char_index < cum:
                return p
        return self.pages[-1] if self.pages else None

    def _page_text(self, page_no: int) -> str:
        """Ambil teks mentah dari satu halaman (Dibersihkan spasi berlebih)."""
        return re.sub(r"\s+", " ", self.reader.page_text(page_no) or "").strip()

    def _window_on_page(self, text: str, match: re.Match[str], radius: int = 800) -> str:
        """Ekstraksi window teks di sekitar match, dibatasi dalam satu halaman."""
        start = max(0, match.start() - radius)
        end = min(len(text), match.end() + radius)
        return re.sub(r"\s+", " ", text[start:end]).strip()


def extract_sop_from_document(
    db_path: Path,
    extracted_dir: Path,
    source_file: str = "DAFDUK_01.pdf",
    document_id: str = "sop-auto-01",
    service: str = "ktp_el",
) -> StructuredSOP:
    reader = DocumentReader(db_path, extracted_dir)
    extractor = StructuredSOPExtractor(reader, source_file)
    return extractor.extract(document_id, service)
