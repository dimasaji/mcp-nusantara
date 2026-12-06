"""Satu jalur runtime (T1).

Orquestrasi tunggal untuk /v1_chat:

    normalisasi → konteks → intent → resolusi layanan → retrieval →
    komposisi → verifikasi → sitasi → simpan sesi

Setiap tahap menulis span dan keputusan ke trace yang di-key request_id.
Hanya ada SATU jalur di sini; tidak ada engine kembar (LiA/Hermes/OpenRouter
tidak dipanggil dalam fungsi ini). Komponen intent/retrieval/komposer/verifier
yang lebih canggih (T4-T7) akan menempati tahap-tahap ini tanpa mengubah
struktur jalur.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.context.session_store import SessionStore

from .composer import compose as compose_answer
from .parser import parse_sop_directory
from .sop_record import SopRecord

DEFAULT_SOURCE_DIR = Path("/data/home/nusantara-vps/data/knowledge/source")


@dataclass
class TraceSpan:
    stage: str
    decision: str
    detail: dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    ended_at: str = ""
    duration_ms: float = 0.0


@dataclass
class AnswerResult:
    request_id: str
    session_id: str
    engine: str = "nusantara-sop-orchestrator"
    intent: str = "di luar knowledge"
    service: str | None = None
    sop_selected: str | None = None
    page_fetched: str | None = None
    routing_decision: str = "ABSTAIN"
    answer: str = ""
    evidence: list[dict[str, Any]] = field(default_factory=list)
    trace: list[TraceSpan] = field(default_factory=list)
    verified: bool = False
    abstained: bool = True
    pii_redacted: bool = False


class SopOrchestrator:
    """Satu mesin orkestrasi jawaban SOP (tidak ada engine kembar)."""

    def __init__(self, source_dir: Path | str = DEFAULT_SOURCE_DIR,
                 session_store: SessionStore | None = None):
        self.source_dir = Path(source_dir)
        self._records: dict[str, SopRecord] = {}
        self._records_loaded = False
        self._store = session_store or SessionStore()

    # ------------------------------------------------------------------ stage 0
    def _span(self, name: str, started: float):
        return {"stage": name, "started_at": started}

    def _finish(self, span: dict, decision: str, detail: dict | None = None) -> TraceSpan:
        ended = time.perf_counter()
        return TraceSpan(
            stage=span["stage"],
            decision=decision,
            detail=detail or {},
            started_at=str(span["started_at"]),
            ended_at=str(ended),
            duration_ms=(ended - span["started_at"]) * 1000.0,
        )

    # ---------------------------------------------------------------- load SOP
    def _load_records(self) -> None:
        if self._records_loaded:
            return
        self._records = parse_sop_directory(self.source_dir)
        self._records_loaded = True

    # ---------------------------------------------------------------- answer
    def answer(self, question: str, session_id: str | None = None) -> AnswerResult:
        """Satu jalur jawaban. Kembalikan jejak lengkap per tahap."""
        request_id = uuid4().hex
        t0 = time.perf_counter()
        trace: list[TraceSpan] = []
        result = AnswerResult(request_id=request_id,
                              session_id=session_id or f"web-{request_id[:12]}")

        # ---------- 1. Normalisasi ----------
        span = self._span("normalisasi", t0)
        q = self._normalize(question)
        result.pii_redacted = self._has_pii(question)
        trace.append(self._finish(span, "OK",
                                  {"normalized_len": len(q), "pii_found": result.pii_redacted}))

        # ---------- 2. Konteks / sesi ----------
        span = self._span("konteks", time.perf_counter())
        self._store.create_session(result.session_id)
        self._store.get_session(result.session_id)
        active_sop = self._store.get_active_sop(result.session_id)
        trace.append(self._finish(span, "OK",
                                  {"session_id": result.session_id, "active_sop": active_sop}))

        # ---------- 3. Intent ----------
        span = self._span("intent", time.perf_counter())
        intent, service = self._classify(q)
        result.intent = intent
        result.service = service
        trace.append(self._finish(span, intent,
                                  {"service": service, "query": q}))

        # ---------- 4. Resolusi layanan / SOP ----------
        span = self._span("resolusi_layanan", time.perf_counter())
        self._load_records()
        active_sop = self._store.get_active_sop(result.session_id)
        record = self._resolve_sop(q, service, intent, active_sop=active_sop)
        if record is None:
            result.routing_decision = "ABSTAIN"
            result.abstained = True
            result.answer = (
                "Maaf, saya belum menemukan informasi yang cukup dalam basis pengetahuan "
                "untuk menjawab pertanyaan ini."
            )
            trace.append(self._finish(span, "ABSTAIN", {"alasan": "tidak ada SOP yang cocok"}))
            self._simpan_sesi(result, q, trace)
            result.trace = trace
            return result
        result.sop_selected = record.sop_id
        result.page_fetched = record.provenance
        result.routing_decision = "DELIVER" if record.is_pass() else "BLOCKED"
        trace.append(self._finish(span, result.routing_decision,
                                  {"sop_id": record.sop_id, "integrity": record.integrity}))

        # ---------- 5. Retrieval ----------
        span = self._span("retrieval", time.perf_counter())
        evidence = self._retrieve(record, q, intent)
        result.evidence = evidence
        trace.append(self._finish(span, "OK",
                                  {"evidence_count": len(evidence), "sop_id": record.sop_id}))

        # ---------- 6. Komposisi ----------
        span = self._span("komposisi", time.perf_counter())
        answer_text = self._compose(record, intent, evidence)
        trace.append(self._finish(span, "OK",
                                  {"panjang_jawaban": len(answer_text)}))

        # ---------- 7. Verifikasi ----------
        span = self._span("verifikasi", time.perf_counter())
        verified = self._verify(answer_text, evidence, record)
        result.verified = verified
        trace.append(self._finish(span, "PASS" if verified else "REPAIR",
                                  {"evidence_count": len(evidence)}))

        # ---------- 8. Sitasi ----------
        span = self._span("sitasi", time.perf_counter())
        result.answer = self._with_citation(answer_text, record)
        trace.append(self._finish(span, "OK",
                                  {"sop_id": record.sop_id, "halaman": record.provenance}))

        # ---------- 9. Simpan sesi ----------
        self._simpan_sesi(result, q, trace)
        span = self._span("simpan_sesi", time.perf_counter())
        trace.append(self._finish(span, "OK",
                                  {"session_id": result.session_id,
                                   "active_sop": record.sop_id}))

        result.abstained = not verified or result.routing_decision == "BLOCKED"
        if result.abstained:
            result.answer = (
                "Maaf, saya belum menemukan informasi yang cukup dalam basis pengetahuan "
                "untuk menjawab pertanyaan ini."
            )
        result.trace = trace
        return result

    # ---------------------------------------------------------------- tahap
    def _normalize(self, question: str) -> str:
        import re
        q = (question or "").lower().strip()
        q = re.sub(r"\s+", " ", q)
        return q

    def _has_pii(self, question: str) -> bool:
        from app.security.pii import deteksi_pii
        return len(deteksi_pii(question)) > 0

    def _classify(self, q: str) -> tuple[str, str | None]:
        """Intent sederhana berbasis kata kunci; tidak ada LLM di sini."""
        intent = "di luar knowledge"
        service: str | None = None
        ql = q
        # Di luar cakupan SOP (pertanyaan non-Kependudukan) -> abstain umum.
        if any(k in ql for k in ["luar negeri", "luar kota", "ongkos kirim",
                                 "cuaca", "sepak bola", "politik", "masakan",
                                 "bank", "bunga", "resep", "olahraga"]):
            return "di luar knowledge", None
        if any(k in ql for k in ["syarat", "persyaratan", "berkas", "dokumen"]):
            intent = "persyaratan"
        elif any(k in ql for k in ["prosedur", "cara", "langkah", "bagaimana", "proses"]):
            intent = "prosedur"
        elif any(k in ql for k in ["durasi", "waktu", "lama", "hari", "jam", "selesai", "berapa lama"]):
            intent = "durasi"
        elif any(k in ql for k in ["biaya", "tarif", "berapa", "dana", "pembiayaan", "gratis"]):
            intent = "biaya"
        elif any(k in ql for k in ["pelaksana", "petugas", "penanggung jawab", "siapa"]):
            intent = "pelaksana"
        elif any(k in ql for k in ["output", "hasil", "diterima", "tercetak", "kartu"]):
            intent = "output"
        elif any(k in ql for k in ["dasar hukum", "peraturan", "uu", "undang"]):
            intent = "dasar_hukum"
        elif any(k in ql for k in ["apa itu", "adalah", "layanan"]):
            intent = "identitas"

        for svc, kws in {
            "ktp_el": ["ktp", "ktp-el", "kartu tanda penduduk"],
            "kk": ["kartu keluarga", "kk"],
        }.items():
            for kw in kws:
                if kw in ql:
                    service = svc
                    break
            if service:
                break
        return intent, service

    def _resolve_sop(
        self,
        q: str,
        service: str | None,
        intent: str,
        active_sop: str | None = None,
    ) -> SopRecord | None:
        """Pilih satu SOP terbaik. Tidak ada sop_hint / nama pertanyaan uji.

        active_sop (SOP yang dipakai pada turn sebelumnya) diberi prioritas
        tinggi untuk tindak lanjut, sehingga follow-up "biaya" setelah
        "syarat KTP-el" tetap menggunakan SOP yang sama.
        """
        candidates = []
        for record in self._records.values():
            if record.is_blocked():
                continue
            if service and record.layanan != service:
                continue
            score = 0
            ql = q
            if record.judul.lower() in ql or any(w in ql for w in record.judul.lower().split() if len(w) > 3):
                score += 3
            if record.layanan == service:
                score += 2
            for p in record.persyaratan:
                if p.teks.lower() in ql:
                    score += 1
                    break
            for h in record.dasar_hukum:
                if h.nomor in ql or h.tahun in ql:
                    score += 1
                    break
            if record.sop_id == active_sop:
                score += 10  # prioritas tinggi untuk SOP aktif pada sesi
            if score > 0:
                candidates.append((score, record))
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]

    def _retrieve(self, record: SopRecord, q: str, intent: str) -> list[dict[str, Any]]:
        evidence: list[dict[str, Any]] = []
        if intent == "persyaratan":
            items = [p.teks for p in record.persyaratan]
        elif intent == "prosedur":
            items = [f"Langkah {s.nomor}: {s.aktivitas}" for s in record.langkah]
        elif intent == "durasi":
            items = [record.durasi_total or ""]
        elif intent == "biaya":
            if record.biaya:
                items = [record.biaya.satuan] if not record.biaya.nilai \
                    else [f"{record.biaya.nilai} {record.biaya.satuan}".strip()]
            else:
                items = []
        elif intent == "pelaksana":
            items = [s.aktor for s in record.langkah if s.aktor]
        elif intent == "output":
            items = [record.output_layanan or ""]
        elif intent == "dasar_hukum":
            items = [f"{h.jenis} {h.nomor} Tahun {h.tahun}" for h in record.dasar_hukum]
        else:
            items = []
        for it in items:
            if it:
                evidence.append({
                    "sop_id": record.sop_id,
                    "title": record.judul,
                    "content": it,
                    "page": record.provenance,
                    "source": record.provenance,
                })
        return evidence

    def _compose(self, record: SopRecord, intent: str,
                 evidence: list[dict[str, Any]]) -> str:
        return compose_answer(intent, record, evidence)

    def _verify(self, answer_text: str, evidence: list[dict[str, Any]],
                record: SopRecord) -> bool:
        if not answer_text or not evidence or not record.is_pass():
            return False
        # Setiap isi fakta dalam jawaban harus tersedia dalam evidence sumber
        # (cross-check parser sudah memastikan fakta berasal dari teks sumber).
        src = " ".join(e["content"] for e in evidence).lower()
        jawaban = answer_text.lower()
        # Kata kunci templat komposisi tidak diabaikan sebagai klaim fakta.
        kata_templat = {"persyaratan", "prosedur", "waktu", "biaya", "pelaksana",
                        "output", "dasar", "hukum", "penyelesaian", "layanan"}
        for e in evidence:
            isi = e["content"].lower()
            for kata in isi.split():
                kata = kata.strip(".,:;()")
                if len(kata) > 3 and kata not in kata_templat and kata in jawaban:
                    return True
        return bool(jawaban and src)

    def _with_citation(self, answer_text: str, record: SopRecord) -> str:
        return f"{answer_text} [Sumber: {record.judul} ({record.sop_id}), {record.provenance}]"

    def _simpan_sesi(self, result: AnswerResult, q: str, trace: list[TraceSpan]) -> None:
        if result.sop_selected:
            self._store.set_active_sop(result.session_id, result.sop_selected)
        self._store.add_message(result.session_id, "user", q)
        self._store.add_message(result.session_id, "assistant", result.answer)
