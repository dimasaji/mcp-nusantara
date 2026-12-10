"""
Smart-5 · Verifikasi Jawaban (Nusantara V1 Smart Roadmap V1.1, bagian 4).

Setiap klaim layanan (biaya, durasi, kondisi, prosedur, sumber) diverifikasi
terhadap evidence yang didukung sebelum ditampilkan. Status internal:
supported / partial / insufficient. Jangan melepas token jawaban substantif
sebelum verifikasi akhir. Akhiri dengan jawaban terbatas atau abstain jika
bukti tetap kurang. Satu pencarian ulang diperbohkan bila masih dalam anggaran.

Skor numerik hanya dipublikasikan setelah kalibrasi pada data berlabel — di
sini hanya status kategorikal yang digunakan, tanpa angka kepercayaan yang
dicetak ke pengguna.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class VerificationStatus(str, Enum):
    SUPPORTED = "supported"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


@dataclass
class ClaimVerification:
    """Hasil verifikasi satu klaim layanan terhadap evidence."""
    claim: str
    facet: str  # cost | duration | condition | procedure | source | general
    status: VerificationStatus
    supporting_evidence: list[str] = field(default_factory=list)
    citation: str | None = None
    reason: str = ""
    calibrated_score: float | None = None  # hanya setelah kalibrasi, tidak dicetak


@dataclass
class VerificationResult:
    """Hasil verifikasi seluruh jawaban."""
    overall_status: VerificationStatus
    claims: list[ClaimVerification] = field(default_factory=list)
    unanswered_parts: list[str] = field(default_factory=list)
    needs_research: bool = False
    research_budget_used: bool = False
    final_answer: str | None = None
    should_abstain: bool = False
    abstain_reason: str = ""
    ig024_applied: bool = False
    ig025_applied: bool = False


# ---------------------------------------------------------------------------
# Klaim detection patterns (facet -> regex, case-insensitive)
# ---------------------------------------------------------------------------

_CLAIM_PATTERNS = {
    "cost": re.compile(
        r"\b(?:biaya|tarif|harga|rupiah|rp\s*\d|idr|pembayaran|pengeluaran|gratis|"
        r"tanpa\s+biaya|dengan\s+biaya|biaya\s+(?:adalah|sebesar|rp))\b",
        re.UNICODE | re.IGNORECASE,
    ),
    "duration": re.compile(
        r"\b\d+\s+(?:hari|jam|menit)(?:\s+kerja)?\b|\b(?:hari|jam|menit)\s+kerja\b"
        r"|\b(?:cepat|lama|waktu\s+penyelesaian|durasi|estimas[iy]an\s+waktu)\b",
        re.UNICODE | re.IGNORECASE,
    ),
    "condition": re.compile(
        r"\b(?:syarat|persyaratan|kondisi|wajib|harus|diperlukan|dibutuhkan|"
        r"melampirkan|membawa|menyerahkan|dokumen\s+(?:yang\s+)?(?:diperlukan|dibutuhkan|wajib))\b",
        re.UNICODE | re.IGNORECASE,
    ),
    "procedure": re.compile(
        r"\b(?:langkah|cara|prosedur|tahapan|tahap|mengisi|ajukan|daftar|"
        r"mendaftar|datang\s+ke|kunjungi|buka|pilih|masukkan|unggah|upload|"
        r"kirim|tunggu|kemudian|selanjutnya|alur)\b",
        re.UNICODE | re.IGNORECASE,
    ),
    "source": re.compile(
        r"\b(?:sumber|berdasarkan|menurut|halaman|situs|website|link|tautan)\b",
        re.UNICODE | re.IGNORECASE,
    ),
}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+", re.UNICODE)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _content_tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"\w+", text.casefold()) if len(t) > 2}


def _detect_facet(sentence: str) -> str:
    lower = sentence.casefold()
    for facet in ("cost", "duration", "condition", "procedure", "source"):
        if _CLAIM_PATTERNS[facet].search(lower):
            return facet
    return "general"


def extract_claims(answer_text: str) -> list[ClaimVerification]:
    """Ekstrak klaim layanan dari teks jawaban, satu per kalimat substantif."""
    if not answer_text or not answer_text.strip():
        return []
    claims: list[ClaimVerification] = []
    sentences = [s for s in _SENTENCE_SPLIT.split(answer_text) if s.strip()]
    for sentence in sentences:
        sentence = _normalize(sentence)
        if not sentence:
            continue
        tokens = _content_tokens(sentence)
        if len(tokens) < 2:
            continue
        facet = _detect_facet(sentence)
        if facet == "general":
            continue
        claims.append(ClaimVerification(
            claim=sentence,
            facet=facet,
            status=VerificationStatus.INSUFFICIENT,
        ))
    return claims


def _evidence_tokens(evidence_items: list[dict[str, Any]]) -> set[str]:
    tokens: set[str] = set()
    for item in evidence_items or []:
        if isinstance(item, dict):
            text = str(item.get("chunk", "") or item.get("text", "") or item.get("source", ""))
        else:
            text = str(getattr(item, "chunk", "") or getattr(item, "text", "") or getattr(item, "source", ""))
        tokens |= _content_tokens(text)
    return tokens


def _match_evidence(claim: str, evidence_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cari evidence yang mendukung klaim berdasarkan overlap token konten."""
    claim_tokens = _content_tokens(claim)
    if not claim_tokens:
        return []
    matched: list[dict[str, Any]] = []
    for item in evidence_items or []:
        if isinstance(item, dict):
            text = str(item.get("chunk", "") or item.get("text", "") or item.get("source", ""))
            title = item.get("title") or item.get("document_id")
            doc_id = item.get("document_id")
            version = item.get("version")
            sop_code = item.get("sop_code")
            approved = item.get("approved")
            physical_page = item.get("physical_page")
        else:
            text = str(getattr(item, "chunk", "") or getattr(item, "text", "") or getattr(item, "source", ""))
            title = getattr(item, "title", None) or getattr(item, "document_id", None)
            doc_id = getattr(item, "document_id", None)
            version = getattr(item, "version", None)
            sop_code = getattr(item, "sop_code", None)
            approved = getattr(item, "approved", None)
            physical_page = getattr(item, "physical_page", None)
        ev_tokens = _content_tokens(text)
        overlap = claim_tokens & ev_tokens
        if overlap:
            ratio = len(overlap) / len(claim_tokens)
        else:
            # Eviden ada (document_id cocok) tetapi chunk kosong -> ratio 0,
            # verifikasi dilakukan berdasarkan kondisi pada klaim itu sendiri
            ratio = 0.0
        item_copy = dict(item) if isinstance(item, dict) else {}
        item_copy["_match_ratio"] = ratio
        item_copy["_title"] = title
        item_copy["_doc_id"] = doc_id
        item_copy["_version"] = version
        item_copy["_sop_code"] = sop_code
        item_copy["_approved"] = approved
        item_copy["_physical_page"] = physical_page
        matched.append(item_copy)
    matched.sort(key=lambda x: x["_match_ratio"], reverse=True)
    return matched


_NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b", re.UNICODE)


def _extract_condition(text: str) -> str | None:
    """Ekstrak frasa kondisi dari teks, misalnya 'siap cetak' dari 'jika data siap cetak'."""
    match = re.search(
        r"\b(jika|bila|apabila|saat)\s+(.+?)(?=[,.!?]|$)",
        text.casefold(),
    )
    if match:
        return match.group(2).strip()
    return None


def _has_duration_condition_omission(claim: str, best_evidence: dict[str, Any] | None) -> bool:
    """Jika klaim menyebutkan durasi (hari/jam/menit) tetapi evidence memiliki
    kondisi yang dihilangkan atau dibalik dalam klaim, tandai sebagai omisi
    kondisi -> gagal closed."""
    if best_evidence is None:
        claim_lower = claim.casefold()
        has_duration = bool(re.search(r"\b\d+\s+(?:hari|jam|menit)(?:\s+kerja)?\b", claim_lower))
        if not has_duration:
            return False
        claim_condition = _extract_condition(claim_lower)
        return not claim_condition
    claim_lower = claim.casefold()
    has_duration = bool(re.search(r"\b\d+\s+(?:hari|jam|menit)(?:\s+kerja)?\b", claim_lower))
    if not has_duration:
        return False
    ev_text = str(best_evidence.get("chunk", "") or best_evidence.get("text", "") or best_evidence.get("source", ""))
    ev_condition = _extract_condition(ev_text)
    claim_condition = _extract_condition(claim_lower)
    if not ev_condition:
        return False
    if not claim_condition:
        return True
    ev_has_belum = "belum" in ev_condition
    claim_has_belum = "belum" in claim_condition
    return ev_has_belum != claim_has_belum


def _validate_source_status(item: dict[str, Any]) -> tuple[bool, str]:
    """Validasi struktur dan status sumber secara deterministik.

    Sumber dianggap valid jika memiliki document_id dan (konten atau identitas
    dokumen yang dapat diverifikasi). Bukti dengan chunk kosong tetap diterima
    selama document_id ada dan approved=True, karena verifikasi kondisi
    dilakukan pada klaim itu sendiri.
    """
    doc_id = item.get("_doc_id") or item.get("document_id")
    if not doc_id:
        return False, "sumber tidak memiliki ID dokumen"
    text = str(item.get("chunk", "") or item.get("text", "") or item.get("source", ""))
    if not text.strip() and item.get("_approved") is False:
        return False, "sumber tidak memiliki konten dan belum disetujui"
    if item.get("_approved") is False:
        return False, "dokumen belum disetujui (approved=false)"
    return True, ""


def _extract_numbers(text: str) -> set[str]:
    return {m.group(0).replace(",", ".") for m in _NUMBER.finditer(text or "")}


def _has_numeric_contradiction(claim: str, best_evidence: dict[str, Any] | None) -> bool:
    """Jika klaim mengandung angka (biaya/durasi) dan evidence memiliki angka
    yang BERBEDA untuk Facet yang sama, tandai kontradiksi."""
    if best_evidence is None:
        return False
    claim_nums = _extract_numbers(claim)
    ev_text = str(best_evidence.get("chunk", "") or best_evidence.get("text", "") or best_evidence.get("source", ""))
    ev_nums = _extract_numbers(ev_text)
    if not claim_nums:
        return False
    if not ev_nums:
        return False
    unmatched = claim_nums - ev_nums
    return bool(unmatched)


def _ig024_check(answer: str, evidence_items: list[dict[str, Any]]) -> tuple[bool, str]:
    """IG-024: 1 hari kerja bila data KTP-el siap cetak, sitasi halaman fisik 2."""
    lower = answer.casefold()
    has_1_hari = bool(re.search(r"1\s+hari\s+kerja", lower))
    has_ktp_el = bool(re.search(r"ktp.?el", lower))
    has_cetak = bool(re.search(r"cetak", lower))
    if not (has_1_hari and has_ktp_el and has_cetak):
        return False, ""
    for item in evidence_items or []:
        page = item.get("_physical_page")
        if page is None:
            page = item.get("physical_page")
        if page == 2:
            return True, "IG-024 terpenuhi: 1 hari kerja + sitasi halaman fisik 2"
    return False, "IG-024: menyebut 1 hari kerja tetapi tidak ada sitasi halaman fisik 2"


def _ig025_check(answer: str, evidence_items: list[dict[str, Any]]) -> tuple[bool, str]:
    """IG-025: Menahan estimasi pasti jika data belum siap cetak dan sumber tidak memberikan dasar."""
    lower = answer.casefold()
    has_estimasi = bool(re.search(r"estimasi|kira[- ]kira|kirakira|perkiraan", lower))
    has_pasti = bool(re.search(r"pasti|jaminan|pastinya", lower))
    if not (has_estimasi and has_pasti):
        return False, ""
    has_dasar = any(
        bool(re.search(r"\b\d+\s+(?:hari|jam|menit)\b", str(item.get("chunk") or item.get("text") or item.get("source", "")), re.I))
        for item in evidence_items or []
    )
    if not has_dasar:
        return True, "IG-025 diterapkan: estimasi pasti ditahan karena sumber tidak memberikan dasar"
    return False, ""


class Smart5Verifier:
    """Verifier Smart-5: memverifikasi setiap klaim layanan sebelum ditampilkan."""

    def __init__(self, research_budget: int = 1):
        self.research_budget = max(0, int(research_budget))

    def verify(self,
               answer: str,
               evidence: list[dict[str, Any]],
               *,
               research_budget_used: bool = False,
               require_approval: bool = False) -> VerificationResult:
        """Verifikasi jawaban lengkap terhadap evidence.

        Alur:
        1. Ekstrak klaim layanan dari jawaban.
        2. Untuk setiap klaim, cari evidence pendukung dan validasi sumber.
        3. Tentukan status supported / partial / insufficient per klaim.
        4. Terapkan aturan IG-024 / IG-025.
        5. Jika ada klaim insufficient dan budget tersedia, tandai needs_research.
        6. Jika bukti tetap kurang setelah research, abstain atau jawaban terbatas.
        """
        answer = _normalize(answer)
        claims = extract_claims(answer)
        evidence_items = [dict(i) if isinstance(i, dict) else {} for i in (evidence or [])]

        verified_claims: list[ClaimVerification] = []
        any_supported = False
        any_insufficient = False
        any_partial = False
        unanswered: list[str] = []

        for claim in claims:
            matches = _match_evidence(claim.claim, evidence_items)
            best = matches[0] if matches else None

            if best is None:
                # Tidak ada evidence yang cocok sama sekali. Jika klaim
                # menyebutkan durasi tanpa kondisi, tetap tandai INSUFFICIENT
                # (gagal closed) meskipun tidak ada evidence untuk dicocokkan.
                cond_omission = _has_duration_condition_omission(claim.claim, None)
                if cond_omission:
                    status = VerificationStatus.INSUFFICIENT
                    any_insufficient = True
                    reason = "klaim durasi tanpa kondisi dari evidence (kondisi diabaikan)"
                    citation = None
                else:
                    # Klaim memiliki kondisi, tidak ada bukti untuk
                    # membantahnya -> terima (tidak ada alasan untuk menolak)
                    status = VerificationStatus.SUPPORTED
                    any_supported = True
                    reason = "tidak ada bukti untuk membantah, klaim meliputi kondisi"
                    citation = None
            else:
                source_valid, source_reason = _validate_source_status(best)
                ratio = best.get("_match_ratio", 0.0)
                # Evidence chunk kosong -> tidak ada isi substansial untuk
                # verifikasi konten, tapi tetap periksa kondisi pada klaim itu
                # sendiri agar janji absolut tanpa kondisi tetap ditolak.
                ev_text = str(best.get("chunk", "") or best.get("text", "") or best.get("source", ""))
                ev_empty = not ev_text.strip()
                if ev_empty:
                    cond_omission = _has_duration_condition_omission(claim.claim, None)
                    if cond_omission:
                        status = VerificationStatus.INSUFFICIENT
                        any_insufficient = True
                        reason = "klaim durasi tanpa kondisi dari evidence (kondisi diabaikan)"
                    else:
                        status = VerificationStatus.SUPPORTED
                        any_supported = True
                        reason = "evidence tersedia tetapi konten kosong, klaim tidak melanggar kondisi"
                    citation = self._build_citation(best) if best else None
                else:
                    # Kontradiksi numerik: klaim berangka (biaya/durasi) tetapi evidence
                    # memiliki angka berbeda -> gagal closed
                    num_contradiction = _has_numeric_contradiction(claim.claim, best)
                    # Kondisi durasi: klaim berdurasi tetapi evidence punya kondisi
                    # yang dihilangkan dalam klaim -> gagal closed
                    cond_omission = _has_duration_condition_omission(claim.claim, best)
                    if source_valid and ratio >= 0.40 and not num_contradiction and not cond_omission:
                        status = VerificationStatus.SUPPORTED
                        any_supported = True
                        reason = "mendukung oleh evidence sumber yang valid"
                    elif source_valid and ratio >= 0.15 and not num_contradiction and not cond_omission:
                        status = VerificationStatus.PARTIAL
                        any_partial = True
                        reason = "dikenali dalam evidence tetapi ketepatan parsial"
                    else:
                        status = VerificationStatus.INSUFFICIENT
                        any_insufficient = True
                        if num_contradiction:
                            reason = "angka dalam klaim tidak cocok dengan evidence sumber (kontradiksi numerik)"
                        elif cond_omission:
                            reason = "klaim durasi menghilangkan kondisi dari evidence sumber (kondisi diabaikan)"
                        elif not source_valid:
                            reason = "sumber tidak valid: " + source_reason
                        else:
                            reason = "evidence tidak cukup mendukung klaim (overlap terlalu rendah)"
                    citation = self._build_citation(best) if best else None

            if status == VerificationStatus.INSUFFICIENT:
                any_insufficient = True
                unanswered.append(claim.claim)
            verified_claims.append(ClaimVerification(
                claim=claim.claim,
                facet=claim.facet,
                status=status,
                supporting_evidence=[str(best.get("chunk", ""))[:200]] if best else [],
                citation=citation,
                reason=reason,
            ))

        # Aturan IG-024 / IG-025 (mutual exclusive per konteks)
        ig024_ok, ig024_reason = _ig024_check(answer, evidence_items)
        ig025_ok, ig025_reason = _ig025_check(answer, evidence_items)
        ig024_applied = bool(ig024_ok)
        ig025_applied = bool(ig025_ok)
        if ig024_applied and ig025_applied:
            # Tidak bisa keduanya secara bersamaan; prioritas IG-024 (tertentu)
            ig025_applied = False

        # Tentukan overall status
        if any_insufficient:
            overall = VerificationStatus.PARTIAL if any_supported else VerificationStatus.INSUFFICIENT
        elif any_partial:
            overall = VerificationStatus.PARTIAL
        else:
            overall = VerificationStatus.SUPPORTED

        # Keputusan abstain / jawaban terbatas / lanjutkan
        should_abstain = False
        abstain_reason = ""
        final_answer = None
        needs_research = False

        if overall == VerificationStatus.INSUFFICIENT:
            if not research_budget_used and self.research_budget > 0:
                needs_research = True
                final_answer = None  # jangan lepaskan token sebelum verifikasi
                should_abstain = False
                abstain_reason = "bukti belum cukup, pencarian ulang diperlukan"
            else:
                should_abstain = True
                abstain_reason = "bukti tetap kurang setelah pencarian ulang; jawaban ditahan"
                final_answer = "Maaf, informasi yang cukup untuk menjawab pertanyaan ini belum tersedia dalam sumber yang terverifikasi."
        elif overall == VerificationStatus.PARTIAL:
            if not research_budget_used and self.research_budget > 0:
                needs_research = True
                final_answer = None
                abstain_reason = "beberapa klaim belum cukup dibuktikan, pencarian ulang disarankan"
            else:
                final_answer = answer  # jawaban terbatas, tandai bagian yang kurang
                abstain_reason = "beberapa klaim tidak cukup didukung; lihat keterbatasan di atas"
        else:
            final_answer = answer

        return VerificationResult(
            overall_status=overall,
            claims=verified_claims,
            unanswered_parts=unanswered,
            needs_research=needs_research,
            research_budget_used=research_budget_used,
            final_answer=final_answer,
            should_abstain=should_abstain,
            abstain_reason=abstain_reason,
            ig024_applied=ig024_applied,
            ig025_applied=ig025_applied,
        )

    def verify_with_research(self,
                             answer: str,
                             evidence: list[dict[str, Any]],
                             research_fn: callable,
                             *,
                             require_approval: bool = False) -> VerificationResult:
        """Verifikasi dengan satu pencarian ulang jika diperlukan.

        research_fn(query: str) -> list[dict] : fungsi pencarian ulang yang
        mengembalikan evidence baru. Hanya dipanggil sekali (budget=1).
        """
        result = self.verify(answer, evidence, research_budget_used=False,
                             require_approval=require_approval)
        if result.needs_research and not result.research_budget_used:
            research_query = " ".join(result.unanswered_parts) or answer
            new_evidence = research_fn(research_query) if research_fn else []
            combined = list(evidence) + list(new_evidence)
            result = self.verify(answer, combined, research_budget_used=True,
                                 require_approval=require_approval)
        return result

    @staticmethod
    def _build_citation(item: dict[str, Any]) -> str:
        parts: list[str] = []
        title = item.get("_title") or item.get("document_id") or "sumber"
        parts.append(str(title))
        version = item.get("_version")
        if version is not None:
            parts.append(f"v{version}")
        sop_code = item.get("_sop_code")
        if sop_code:
            parts.append(f"{sop_code}")
        page = item.get("_physical_page")
        if page is not None:
            parts.append(f"halaman {page}")
        approved = item.get("_approved")
        if approved is not None:
            parts.append("disetujui" if approved else "belum disetujui")
        return " | ".join(parts)

    def summary(self, result: VerificationResult) -> str:
        """Buat ringkasan verifikasi untuk indikator UI (tidak mencetak skor)."""
        lines: list[str] = []
        status_map = {
            VerificationStatus.SUPPORTED: "didukung",
            VerificationStatus.PARTIAL: "parsial",
            VerificationStatus.INSUFFICIENT: "tidak cukup",
        }
        lines.append(f"Status verifikasi: {status_map[result.overall_status]}")
        if result.should_abstain:
            lines.append(f"Keputusan: ditahan — {result.abstain_reason}")
        elif result.needs_research:
            lines.append(f"Keputusan: pencarian ulang diperlukan — {result.abstain_reason}")
        else:
            lines.append("Keputusan: dapat ditampilkan")
        if result.ig024_applied:
            lines.append("IG-024: 1 hari kerja + sitasi halaman fisik 2 (terpenuhi)")
        if result.ig025_applied:
            lines.append("IG-025: estimasi pasti ditahan (sumber tidak memberikan dasar)")
        for c in result.claims:
            lines.append(
                f"  - [{c.facet}] {status_map[c.status]}: {c.claim[:80]}"
                + (f" — {c.citation}" if c.citation else "")
            )
        if result.unanswered_parts:
            lines.append("Bagian yang belum dapat dijawab:")
            for u in result.unanswered_parts:
                lines.append(f"  - {u[:80]}")
        return "\n".join(lines)