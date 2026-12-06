"""Parser SOP non-destructif (T3).

Mengganti ekstraksi berbasis regex [^.]+ dan pemisah tanda hubung yang
memotong fakta (F4):

- dasar hukum "Undang-Undang No. 23 ..." jangan jadi "Undang-Undang No"
- biaya "Rp. 50.000" jangan jadi "Rp"
- "KTP-el" jangan jadi "KTP"
- "F1-02" jangan jadi "F1"

Setiap fakta terekstraksi dicatat halaman sumbernya dan disilang (cross-check)
terhadap teks sumber: fakta yang tidak ditemukan di sumber dicatat sebagai
kesalahan integritas. SOP dengan field wajib kosong atau fakta tak terduka
di sumber diberi integrity BLOCKED.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .sop_record import (
    LangkahItem,
    PersyaratanItem,
    SopRecord,
    biaya_dari_teks,
    dasar_hukum_dari_teks,
)

# Label-section dalam tubuh SOP (Indonesian). Urutan menentukan batas section.
SECTION_LABELS = [
    ("persyaratan", r"(?i)persyaratan\s*[:\-]?\s*"),
    ("proses", r"(?i)(?:proses|prosedur)\s*[:\-]?\s*"),
    ("waktu_pelayanan", r"(?i)waktu\s+pelayanan\s*[:\-]?\s*"),
    ("biaya", r"(?i)biaya\s*[:\-]?\s*"),
    ("dasar_hukum", r"(?i)dasar\s+hukum\s*[:\-]?\s*"),
]


@dataclass
class SopSource:
    path: Path
    text: str
    sha256: str
    metadata: dict


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _baca_metadata(path: Path) -> dict:
    """Baca baris KEY: VALUE dari header (frontmelt + header DOCUMENT_ID dll)."""
    meta: dict = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return meta
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            continue
        m = re.match(r"^([A-Z][A-Z0-9_ -]{1,60})\s*:\s*(.*?)\s*$", line)
        if not m:
            continue
        key = m.group(1).strip().upper().replace(" ", "_").replace("-", "_")
        meta[key] = m.group(2).strip()
    return meta


def _judul_dari_markdown(text: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _tubuh(text: str) -> str:
    """Ambil tubuh SOP setelah header metadata (baris pertama setelah # judul)."""
    lines = text.splitlines()
    mulai = 0
    for i, ln in enumerate(lines):
        if ln.strip().startswith("# "):
            mulai = i + 1
            break
    while mulai < len(lines):
        ln = lines[mulai].strip()
        if not ln or ln.startswith("---"):
            mulai += 1
            continue
        if re.match(r"^[A-Z][A-Z0-9_ -]{1,60}\s*:", ln):
            mulai += 1
            continue
        break
    return "\n".join(lines[mulai:])


def _potong_section(tubuh: str, label: str) -> str:
    """Potong isi satu section tanpa merusak titik (No. 23) maupun hubung (KTP-el).

    Tidak menggunakan split pada "." atau "-". Section berakhir pada label
    section berikutnya atau akhir teks.
    """
    pat_label = None
    for nam, pat in SECTION_LABELS:
        if nam == label:
            pat_label = pat
            break
    if pat_label is None:
        return ""
    start = re.search(pat_label, tubuh)
    if not start:
        return ""
    aw = start.end()
    akhir = len(tubuh)
    for nam, pat in SECTION_LABELS:
        if nam == label:
            continue
        m = re.search(pat, tubuh[aw:])
        if m:
            posisi = aw + m.start()
            if posisi < akhir:
                akhir = posisi
    return tubuh[aw:akhir].strip()


def _split_syarat(teks: str) -> list[str]:
    """Pisah daftar syarat tanpa memotong hubung atau garis miring.

    Pemisah: koma, titik koma, bullet, baris baru. Titik di dalam "No. 23"
    dan hubung di "KTP-el"/"F1-02" dipertahankan.
    """
    if not teks:
        return []
    bagian = re.split(r"[,;•\n\r]", teks)
    out = []
    for b in bagian:
        b = b.strip().strip("-• ").strip()
        if b and len(b) > 2:
            out.append(b)
    return out


def _split_proses(teks: str) -> list[str]:
    """Pisah proses menjadi langkah tanpa memotong titik/hubung."""
    if not teks:
        return []
    bagian = re.split(r"[,;•\n\r]|(?<=[.])\s+(?=[A-Z0-9])", teks)
    out = []
    for b in bagian:
        b = b.strip().strip("-• ").strip()
        if b and len(b) > 2:
            out.append(b)
    return out


def parse_sop_file(path: Path) -> SopRecord:
    """Parse satu berkas SOP .md menjadi SopRecord dengan cross-check."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    sha = _sha256_file(path)
    meta = _baca_metadata(path)
    tubuh_teks = _tubuh(text)

    judul = meta.get("TITLE") or _judul_dari_markdown(text) or path.stem
    sop_id = meta.get("DOCUMENT_ID") or path.stem
    layanan = meta.get("SERVICE") or "general"
    status_sumber = meta.get("SOURCE_STATUS") or "unknown"
    versi = meta.get("REVISI") or "1.0"

    teks_persyaratan = _potong_section(tubuh_teks, "persyaratan")
    teks_proses = _potong_section(tubuh_teks, "proses")
    teks_waktu = _potong_section(tubuh_teks, "waktu_pelayanan")
    teks_biaya = _potong_section(tubuh_teks, "biaya")
    teks_hukum = _potong_section(tubuh_teks, "dasar_hukum")

    persyaratan = [
        PersyaratanItem(teks=b, kelas="wajib", halaman=str(path.name))
        for b in _split_syarat(teks_persyaratan)
    ]

    langkah = [
        LangkahItem(
            nomor=i + 1,
            aktor="",
            aktivitas=b,
            halaman=str(path.name),
        )
        for i, b in enumerate(_split_proses(teks_proses))
    ]

    biaya = biaya_dari_teks(teks_biaya)
    dasar_hukum = dasar_hukum_dari_teks(teks_hukum)
    durasi_total = teks_waktu if teks_waktu else None

    output_layanan = None
    m_out = re.search(r"(?:diterbitkan|dikeluarkan|output)[^.]{0,60}", tubuh_teks, re.I)
    if m_out:
        output_layanan = m_out.group(0).strip()

    provenance = f"{path.name} (sha256={sha[:12]})"

    record = SopRecord(
        sop_id=sop_id,
        versi=versi,
        judul=judul,
        layanan=layanan,
        status_sumber=status_sumber,
        source_hash=sha,
        persyaratan=persyaratan,
        langkah=langkah,
        durasi_total=durasi_total,
        biaya=biaya,
        dasar_hukum=dasar_hukum,
        output_layanan=output_layanan,
        provenance=provenance,
    )

    # Cross-check: setiap fakta wajib ditemukan di teks sumber.
    errors: list[str] = list(record.integrity_errors)
    for p in persyaratan:
        if p.teks and p.teks.lower() not in tubuh_teks.lower():
            errors.append(f"persyaratan tidak ditemukan di sumber: {p.teks[:60]}")
    for s in langkah:
        if s.aktivitas and s.aktivitas.lower() not in tubuh_teks.lower():
            errors.append(f"langkah tidak ditemukan di sumber: {s.aktivitas[:60]}")
    for h in dasar_hukum:
        if (h.jenis.lower() not in tubuh_teks.lower()
                or h.nomor not in tubuh_teks
                or h.tahun not in tubuh_teks):
            errors.append(
                f"dasar hukum tidak ditemukan di sumber: {h.jenis} {h.nomor} Tahun {h.tahun}"
            )

    if errors:
        record.integrity_errors = errors
        record.integrity = "BLOCKED"

    return record


def parse_sop_directory(source_dir: Path) -> dict[str, SopRecord]:
    """Parse semua berkas .md di direktori menjadi map sop_id -> SopRecord."""
    source_dir = Path(source_dir)
    hasil: dict[str, SopRecord] = {}
    for md in sorted(source_dir.glob("*.md")):
        try:
            rec = parse_sop_file(md)
        except Exception as exc:  # pragma: no cover - jangan mati seluruh batch
            rec = SopRecord(
                sop_id=md.stem,
                versi="1.0",
                judul=md.stem,
                layanan="general",
                status_sumber="unknown",
                source_hash=_sha256_file(md),
                provenance=f"{md.name} (gagal parse: {exc})",
            )
            rec.integrity = "BLOCKED"
            rec.integrity_errors = [f"gagal mem-parse berkas: {exc}"]
        hasil[rec.sop_id] = rec
    return hasil
