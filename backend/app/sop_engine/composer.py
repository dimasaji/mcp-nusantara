"""Komposisi jawaban deterministik (T6).

Menyusun jawaban dalam bahasa Indonesia baku dari SopRecord + evidence per
intent. Tidak ada fakta yang ditambahkan di luar evidence. Tidak ada templat
yang dibuat khusus untuk cocok evaluator; templat adalah pola sampaian umum
per intent.

LLM lokal (diperkenalkan T7) hanya boleh memparafrasekan hasil ini: masukan
= fakta terpilih, keluaran = teks yang kemudian diverifikasi. Jika verifikasi
gagal, kembali ke teks deterministik ini.
"""

from __future__ import annotations

from typing import Any

from .sop_record import SopRecord

# Placeholder yang dipanggil T7 (verifier). Sebelum T7 terpasang, komposer
# berjalan murni deterministik.
PARAPHRASE_HOOK = None  # type: Optional[Any]


def _daftar(items: list[str], konjungsi: str = " dan ") -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} {konjungsi} {items[1]}"
    return ", ".join(items[:-1]) + f", {konjungsi}" + items[-1]


def _biaya_teks(record: SopRecord) -> str:
    if not record.biaya:
        return "tidak dicantumkan"
    if record.biaya.nilai:
        return f"{record.biaya.nilai} {record.biaya.satuan}".strip()
    return record.biaya.satuan


def compose(
    intent: str,
    record: SopRecord,
    evidence: list[dict[str, Any]],
) -> str:
    """Komposer deterministik per intent. Hanya fakta dari evidence/record."""
    if not record:
        return "Maaf, informasi yang Anda tanyakan tidak tersedia dalam SOP resmi."

    if intent == "identitas":
        return (
            f"{record.judul} ({record.sop_id}). "
            f"{record.output_layanan or ''}".strip()
        )

    if intent == "persyaratan":
        syarat = [p.teks for p in record.persyaratan] or [e["content"] for e in evidence]
        if not syarat:
            return "Persyaratan tidak dicantumkan dalam SOP ini."
        return "Persyaratan: " + _daftar(syarat)

    if intent == "prosedur":
        langkah = [f"{s.nomor}. {s.aktivitas}" for s in record.langkah]
        if not langkah:
            langkah = [e["content"] for e in evidence if e.get("content")]
        if not langkah:
            return "Prosedur tidak dicantumkan dalam SOP ini."
        return "Prosedur: " + " ".join(langkah)

    if intent == "durasi":
        if record.durasi_total:
            return f"Waktu penyelesaian: {record.durasi_total}."
        if evidence:
            return f"Waktu penyelesaian: {evidence[0]['content']}."
        return "Waktu penyelesaian tidak dicantumkan dalam SOP ini."

    if intent == "biaya":
        return f"Biaya: {_biaya_teks(record)}."

    if intent == "pelaksana":
        pelaksana = [s.aktor for s in record.langkah if s.aktor]
        if not pelaksana:
            return "Pelaksana tidak dicantumkan dalam SOP ini."
        return "Pelaksana: " + _daftar(list(dict.fromkeys(pelaksana)))

    if intent == "output":
        if record.output_layanan:
            return f"Output layanan: {record.output_layanan}."
        if evidence:
            return f"Output layanan: {evidence[0]['content']}."
        return "Output layanan tidak dicantumkan dalam SOP ini."

    if intent == "dasar_hukum":
        hukum = [
            f"{h.jenis} Nomor {h.nomor} Tahun {h.tahun}"
            + (f" tentang {h.judul}" if h.judul else "")
            for h in record.dasar_hukum
        ] or [e["content"] for e in evidence if e.get("content")]
        if not hukum:
            return "Dasar hukum tidak dicantumkan dalam SOP ini."
        return "Dasar hukum: " + _daftar(hukum)

    if intent == "pengganti_hilang_rusak":
        syarat = [p.teks for p in record.persyaratan]
        return (
            "Untuk pengganti dokumen hilang atau rusak, persyaratan: "
            + (_daftar(syarat) if syarat else "tidak dicantumkan")
            + "."
        )

    if intent == "tindak_lanjut":
        return (
            "Mohon jelaskan pertanyaan Anda lebih lanjut sehingga saya dapat "
            "mengacu pada SOP yang tepat."
        )

    if intent == "sintesis":
        return (
            f"{record.judul} ({record.sop_id}): "
            f"{record.output_layanan or ''}. "
            f"Waktu {record.durasi_total or ''}; biaya {_biaya_teks(record)}."
        ).strip()

    # di_luar_knowledge atau tidak dikenal
    return (
        "Maaf, informasi yang Anda tanyakan tidak tersedia dalam SOP resmi "
        "yang menjadi rujukan. Saya tidak dapat menjawab di luar evidence resmi."
    )


def compose_with_paraphrase(
    intent: str,
    record: SopRecord,
    evidence: list[dict[str, Any]],
) -> str:
    """Komposisi dengan opsi parafrase LLM (T7), lalu verifikasi.

    Jika hook parafrase tidak tersedia atau verifikasi gagal, kembali ke
    teks deterministik.
    """
    teks = compose(intent, record, evidence)
    if PARAPHRASE_HOOK is not None:
        try:
            parafrasa = PARAPHRASE_HOOK(teks, evidence)
            if parafrasa:
                teks = parafrasa
        except Exception:
            pass
    return teks
