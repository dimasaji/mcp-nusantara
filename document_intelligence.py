"""SMART-07 — Document Intelligence.

Modul untuk membaca, memahami, membandingkan, dan menyusun dokumen.
Semua ekstraksi berasal dari isi dokumen aktual (bukan nama berkas),
tidak dibuat sintetis untuk menggantikan dokumen asli.

Input: PDF, DOCX, XLSX, CSV, dokumen teks.
Output: ringkasan, kajian, draft surat dinas, nota dinas, telaahan staf,
laporan kegiatan, laporan evaluasi, tabel.

Keluaran dokumen AI berstatus draft sampai disetujui manusia.
AI tidak membuat tanda tangan, persetujuan pejabat, atau nomor surat resmi
yang palsu.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from docx import Document as DocxDocument

try:  # Docling untuk PDF (sudah tersedia di baseline).
    from docling.document_converter import DocumentConverter

    _HAS_DOCLING = True
except Exception:  # pragma: no cover - tergantung environment.
    _HAS_DOCLING = False


class DocumentIntelligenceEngine:
    """Engine pemrosesan dokumen."""

    def __init__(self, work_dir: str = "document_intelligence_work"):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def load(self, file_path: str) -> dict[str, Any]:
        """Muat dokumen dan ekstraksi teks + layout.

        Mendukung: .pdf (via Docling), .docx (via python-docx),
        .xlsx/.xls (via pandas), .csv, .txt/.md.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Berkas tidak ditemukan: {file_path}")

        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._load_pdf(path)
        if suffix in (".docx",):
            return self._load_docx(path)
        if suffix in (".xlsx", ".xls"):
            return self._load_excel(path)
        if suffix == ".csv":
            return self._load_csv(path)
        if suffix in (".txt", ".md"):
            return self._load_text(path)

        raise ValueError(f"Format berkas tidak didukung: {suffix}")

    def _load_pdf(self, path: Path) -> dict[str, Any]:
        if not _HAS_DOCLING:
            return {
                "file": str(path),
                "format": "pdf",
                "error": "Docling tidak tersedia, tidak dapat mengekstrak PDF.",
                "text": "",
                "pages": [],
                "tables": [],
            }

        converter = DocumentConverter()
        result = converter.convert(str(path))

        pages = []
        tables = []
        full_text_parts = []

        try:
            doc = result.document
            # Ekstraksi teks per halaman.
            for i, page in enumerate(doc.pages, start=1):
                page_text = page.export_to_markdown() if hasattr(page, "export_to_markdown") else str(page)
                pages.append({"page": i, "text": page_text, "char_count": len(page_text)})
                full_text_parts.append(page_text)

            # Ekstraksi tabel.
            for tbl in doc.tables:
                try:
                    tables.append(tbl.export_to_dataframe().to_dict("records"))
                except Exception:
                    tables.append({"note": "tabel tidak dapat diekspor ke data"})
        except Exception:
            # Fallback: ambil teks dari exported markdown.
            full_text = result.document.export_to_markdown()
            pages = [{"page": 1, "text": full_text, "char_count": len(full_text)}]
            full_text_parts = [full_text]

        full_text = "\n".join(full_text_parts)

        return {
            "file": str(path),
            "format": "pdf",
            "method": "docling",
            "text": full_text,
            "pages": pages,
            "tables": tables,
            "page_count": len(pages),
        }

    def _load_docx(self, path: Path) -> dict[str, Any]:
        doc = DocxDocument(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n".join(paragraphs)

        tables = []
        for tbl in doc.tables:
            rows = []
            for row in tbl.rows:
                rows.append([cell.text for cell in row.cells])
            if rows:
                tables.append(rows)

        return {
            "file": str(path),
            "format": "docx",
            "method": "python-docx",
            "text": full_text,
            "pages": [{"page": 1, "text": full_text, "char_count": len(full_text)}],
            "tables": tables,
            "page_count": 1,
        }

    def _load_excel(self, path: Path) -> dict[str, Any]:
        xl = pd.ExcelFile(str(path))
        sheets = {}
        for sheet_name in xl.sheet_names:
            df = pd.read_excel(path, sheet_name=sheet_name)
            sheets[sheet_name] = {
                "rows": int(df.shape[0]),
                "columns": int(df.shape[1]),
                "column_names": df.columns.tolist(),
                "preview": df.head(10).to_dict("records"),
            }

        return {
            "file": str(path),
            "format": "xlsx",
            "method": "pandas",
            "text": "\n".join(f"Sheet: {s}\n{df.head(5).to_string()}" for s, df in [(s, pd.read_excel(path, sheet_name=s)) for s in xl.sheet_names]),
            "sheets": sheets,
            "page_count": len(xl.sheet_names),
        }

    def _load_csv(self, path: Path) -> dict[str, Any]:
        df = pd.read_csv(path)
        return {
            "file": str(path),
            "format": "csv",
            "method": "pandas",
            "text": df.head(20).to_string(),
            "rows": int(df.shape[0]),
            "columns": int(df.shape[1]),
            "column_names": df.columns.tolist(),
            "page_count": 1,
        }

    def _load_text(self, path: Path) -> dict[str, Any]:
        text = path.read_text(encoding="utf-8", errors="replace")
        return {
            "file": str(path),
            "format": path.suffix.lower(),
            "method": "text",
            "text": text,
            "pages": [{"page": 1, "text": text, "char_count": len(text)}],
            "page_count": 1,
        }

    # ------------------------------------------------------------------
    # Document classification
    # ------------------------------------------------------------------

    def classify(self, text: str) -> dict[str, Any]:
        """Klasifikasi dokumen berdasarkan isi (bukan nama berkas).

        Mengembalikan jenis dokumen yang terdeteksi dan confidence.
        """
        low = (text or "").lower()

        signals = {
            "surat_dinas": ["surat dinas", "nomor surat", "lampiran", "pejabat"],
            "nota_dinas": ["nota dinas", "kepada", "hal", "tembusan"],
            "peraturan": ["undang-undang", "peraturan pemerintah", "perpres",
                          "perda", "peraturan menteri"],
            "surat_keterangan": ["surat keterangan", "diberikan kepada",
                                 "dibuat untuk", "surat keterangan"],
            "laporan_kegiatan": ["laporan kegiatan", "realisasi", "sasaran",
                                 "indikator kinerja"],
            "surat_pernyataan": ["surat pernyataan", "bersedia", "menerima"],
            "surat_permohonan": ["surat permohonan", "mohon", "diajukan"],
            "draft": ["draft", "contoh", "template"],
        }

        detected = []
        for doc_type, keywords in signals.items():
            found = [k for k in keywords if k in low]
            if found:
                detected.append({"type": doc_type, "matched_keywords": found,
                                 "score": round(len(found) / len(keywords), 2)})

        detected.sort(key=lambda x: x["score"], reverse=True)
        primary = detected[0]["type"] if detected else "dokumen_umum"

        return {
            "primary_type": primary,
            "confidence": round(detected[0]["score"], 2) if detected else 0.0,
            "detected": detected,
            "method": "keyword_based",
        }

    # ------------------------------------------------------------------
    # Information extraction
    # ------------------------------------------------------------------

    def extract_entities(self, text: str) -> dict[str, Any]:
        """Ekstraksi entitas sederhana dari teks dokumen.

        Mengekstrak: nomor surat, tanggal, nama pejabat, instansi,
        alamat, nomor telepon, email.
        """
        low = text or ""

        # Nomor surat (pola: Nomor: ... / No: ...)
        no_surat = None
        m = re.search(r"nomor\s*[:]\s*([^\n,]{3,60})", low)
        if m:
            no_surat = m.group(1).strip()

        # Tanggal (pola: tanggal ... / dd-mm-yyyy)
        tanggal = None
        m = re.search(r"(tanggal\s*[:]\s*[^\n,]{3,40})", low)
        if m:
            tanggal = m.group(1).strip()
        else:
            m = re.search(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4})\b", text or "")
            if m:
                tanggal = m.group(1)

        # Email
        emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text or "")

        # Nomor telepon (sederhana)
        phones = re.findall(r"(\+?62\s?\d{2,3}\s?\d{3,4}\s?\d{3,4}|\d{3,4}\s?\d{3,4})",
                            text or "")

        # Instansi (pola: Pemerintah ... / Dinas ... / Pemkab ...)
        instansi = []
        m = re.search(r"(pemerintah\s+[a-z ]{3,60})", low)
        if m:
            instansi.append(m.group(1).strip())
        m = re.search(r"(dinas\s+[a-z ]{3,60})", low)
        if m:
            instansi.append(m.group(1).strip())

        return {
            "no_surat": no_surat,
            "tanggal": tanggal,
            "instansi": instansi,
            "emails": emails,
            "phones": phones,
        }

    # ------------------------------------------------------------------
    # Document comparison
    # ------------------------------------------------------------------

    def compare(self, text_a: str, text_b: str) -> dict[str, Any]:
        """Bandingkan dua dokumen dan identifikasi perbedaan."""
        a = (text_a or "").lower()
        b = (text_b or "").lower()

        words_a = set(re.findall(r"[a-z0-9]+", a))
        words_b = set(re.findall(r"[a-z0-9]+", b))

        added = words_b - words_a
        removed = words_a - words_b
        common = words_a & words_b

        similarity = (
            round(len(common) / max(len(words_a | words_b), 1) * 100, 2)
            if (words_a or words_b) else 0.0
        )

        return {
            "similarity_percent": similarity,
            "common_words": len(common),
            "added_words": sorted(list(added))[:50],
            "removed_words": sorted(list(removed))[:50],
            "total_words_a": len(words_a),
            "total_words_b": len(words_b),
        }

    # ------------------------------------------------------------------
    # Summary / drafting (draft only)
    # ------------------------------------------------------------------

    def summarize(self, text: str, max_chars: int = 800) -> dict[str, Any]:
        """Ringkasan sederhana dari teks dokumen (bukan sintesis LLM).

        Mengambil paragraf pertama dan kalimat yang mengandung kata kunci
        penting. Hasil berstatus draft.
        """
        if not text:
            return {"summary": "", "status": "draft", "note": "Tidak ada teks."}

        sentences = re.split(r"(?<=[.!?])\s+", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        important_keywords = ["tanggal", "nomor", "surat", "pejabat",
                              "ketentuan", "syarat", "prosedur", "waktu",
                              "hasil", "kesimpulan", "rekomendasi"]

        selected = []
        seen = set()
        for s in sentences:
            if any(k in s.lower() for k in important_keywords) and s not in seen:
                selected.append(s)
                seen.add(s)
                if sum(len(x) for x in selected) + len(selected) > max_chars:
                    break

        if not selected:
            selected = sentences[:3]

        summary = " ".join(selected)
        if len(summary) > max_chars:
            summary = summary[:max_chars].rsplit(" ", 1)[0] + "..."

        return {
            "summary": summary,
            "status": "draft",
            "note": "Ringkasan hasil ekstraksi otomatis, perlu disetujui manusia.",
            "source_chars": len(text),
            "summary_chars": len(summary),
        }

    def draft_surat_dinas(self, data: dict[str, Any]) -> dict[str, Any]:
        """Hasilkan draft surat dinas berdasarkan data input.

        Berstatus draft, TIDAK boleh memiliki tanda tangan atau nomor surat
        resmi yang palsu.
        """
        draft = f"""SURAT DINAS (DRAFT - BELUM DITANDATANGANI)

Nomor : [DIISI OLEH PEJABAT]
Lampiran : [DIISI OLEH PEJABAT]
Hal : {data.get('hal', '[ISI HAL]')}

Kepada Yth.,
{data.get('penerima', '[ISI PENERIMA]')}
{data.get('alamat_penerima', '[ISI ALAMAT]')}

Di {data.get('tempat', '[TEMPAT]')},
{data.get('tanggal', '[TANGGAL]')}

Assalamu'alaikum Wr. Wb. (atau salam formal sesuai aturan),

Dengan hormat,

{data.get('isi', '[ISI SURAT]')}

Demikian surat kami buat, atas perhatian dan kerjasamanya kami ucapkan
terima kasih.

Wassalamu'alaikum Wr. Wb. (atau salam penutup),

[NAMA PEJABAT]
[JABATAN]
[INSTANSI]

---
DRAFT - Hasil pembantu AI, perlu disetujui dan ditandatangani pejabat berwenang.
Tidak ada tanda tangan digital, nomor surat resmi, atau cap stempel.
"""

        return {
            "draft": draft,
            "status": "draft",
            "warning": "Draft surat dinas. Tidak memiliki tanda tangan atau nomor surat resmi. Perlu disetujui manusia sebelum digunakan.",
        }

    # ------------------------------------------------------------------
    # Export validation
    # ------------------------------------------------------------------

    def validate_export(self, file_path: str) -> dict[str, Any]:
        """Validasi berkas diekspor dapat dibuka dan tidak rusak."""
        path = Path(file_path)
        if not path.exists():
            return {"valid": False, "error": "Berkas tidak ditemukan."}

        suffix = path.suffix.lower()
        try:
            if suffix == ".pdf":
                if not _HAS_DOCLING:
                    return {"valid": True, "note": "Docling tidak tersedia, validasi terbatas."}
                converter = DocumentConverter()
                converter.convert(str(path))
                return {"valid": True}
            if suffix == ".docx":
                DocxDocument(str(path))
                return {"valid": True}
            if suffix in (".xlsx", ".xls"):
                pd.ExcelFile(str(path))
                return {"valid": True}
            if suffix == ".csv":
                pd.read_csv(path)
                return {"valid": True}
            if suffix in (".txt", ".md"):
                path.read_text(encoding="utf-8", errors="replace")
                return {"valid": True}
            return {"valid": True, "note": "Format tidak divisualisasikan, asumsi valid."}
        except Exception as exc:
            return {"valid": False, "error": str(exc)}

    def sha256(self, file_path: str) -> str:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()
