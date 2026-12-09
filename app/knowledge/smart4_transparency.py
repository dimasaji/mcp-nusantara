"""
Smart-4 · Transparansi, API dan UI (Smart Roadmap V1.1, bagian 6).

Panel Pemeriksaan sumber menampilkan status kerja, sumber yang dipilih,
pemeriksaan halaman dan alasan keterbatasan. Trace operasional berisi event
terstruktur. Pemikiran mentah model, argumen privat, prompt internal, teks
SOP mentah dan data warga TETAP di luar trace yang disajikan.

Transport chat yang aktif. SSE opsional untuk endpoint agent terpisah.
Urutan event, event terminal tunggal, penanganan error, disconnect dan replay
ditentukan di sini. Jangan mengulang operasi saat klien reconnect.

Backend memverifikasi pemilik sesi atau hak operator pada setiap pembacaan
trace. ID sesi saja tidak memberikan izin. Redaksi dilakukan sebelum
serialisasi. Retensi terpisah untuk metadata audit.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class TraceEventType(str, Enum):
    """Jenis event dalam trace operasional."""
    RETRIEVAL_STARTED = "retrieval_started"
    RETRIEVAL_COMPLETED = "retrieval_completed"
    CITATION_CHECKED = "citation_checked"
    CLAIM_VERIFIED = "claim_verified"
    CLAIM_ABSTAINED = "claim_abstained"
    VERIFICATION_PARTIAL = "verification_partial"
    ANSWER_DRAFTED = "answer_drafted"
    ANSWER_RELEASED = "answer_released"
    ANSWER_WITHHELD = "answer_withheld"
    ERROR_OCCURRED = "error_occurred"
    DISCONNECT = "disconnect"
    REPLAY_REQUESTED = "replay_requested"


class TraceStatus(str, Enum):
    """Status event trace."""
    STARTED = "started"
    SUPPORTED = "supported"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"
    FAILED = "failed"
    COMPLETED = "completed"
    WITHHELD = "withheld"


# ---------------------------------------------------------------------------
# PII patterns — tidak boleh muncul dalam trace yang disajikan
# ---------------------------------------------------------------------------

_PII_PATTERNS = [
    (re.compile(r"\b\d{16}\b"), "[NIK]"),
    (re.compile(r"\b\d{12,16}\b"), "[nomor_identitas]"),
    (re.compile(r"\b08[0-9]{8,11}\b"), "[nomor_hp]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[email]"),
    (re.compile(r"\bJl\.?\s*\w+", re.IGNORECASE), "[alamat]"),
    (re.compile(r"\bNIK\s*:?\s*\d+", re.IGNORECASE), "NIK:[REDACTED]"),
]


def _redact_pii(text: str) -> str:
    """Redact data sensitif sebelum serialisasi trace."""
    for pattern, replacement in _PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _is_raw_sop_text(text: str) -> bool:
    """Deteksi teks SOP mentah yang jangan disertakan dalam trace publik."""
    markers = ["pasal", "ayat", "klausul", "sop", "standard operating procedure"]
    return any(m in text.casefold() for m in markers) and len(text) > 200


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    import uuid
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def _hash_session(session_id: str) -> str:
    return hashlib.sha256(session_id.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class TraceEvent:
    """Satu event dalam trace operasional.

    request_id → run_id → event_id (seq). Teks mentah model, argumen privat,
    prompt internal, teks SOP mentah, dan data warga dikecualikan dari bidang
    yang disajikan.
    """
    event_id: str
    run_id: str
    request_id: str
    seq: int
    event: TraceEventType
    status: TraceStatus
    timestamp: str
    source: dict[str, Any] | None = None
    detail: str | None = None
    error: str | None = None
    is_terminal: bool = False
    redacted_fields: list[str] = field(default_factory=list)

    def to_public_dict(self) -> dict[str, Any]:
        """Serialisasi untuk publikasi dengan redaksi."""
        data: dict[str, Any] = {
            "event_id": self.event_id,
            "run_id": self.run_id,
            "request_id": self.request_id,
            "seq": self.seq,
            "event": self.event.value,
            "status": self.status.value,
            "timestamp": self.timestamp,
            "is_terminal": self.is_terminal,
        }
        if self.source is not None:
            # Sumber hanya boleh berisi metadata aman, bukan teks mentah
            safe_source = {}
            for key in ("sop_code", "revision", "page", "document_id", "version"):
                if key in self.source:
                    safe_source[key] = self.source[key]
            data["source"] = safe_source
        if self.detail is not None:
            data["detail"] = _redact_pii(self.detail)
        if self.error is not None:
            data["error"] = _redact_pii(self.error)
        if self.redacted_fields:
            data["redacted_fields"] = self.redacted_fields
        return data


@dataclass
class SourceInspection:
    """Panel Pemeriksaan sumber — status kerja, sumber yang dipilih,
    pemeriksaan halaman, dan alasan keterbatasan."""
    source_id: str
    sop_code: str | None = None
    sop_revision: str | None = None
    page: int | None = None
    status: TraceStatus = TraceStatus.INSUFFICIENT
    is_verified: bool = False
    is_revoked: bool = False
    limitation_reason: str | None = None
    allowed_link: str | None = None
    last_checked: str | None = None

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "sop_code": self.sop_code,
            "sop_revision": self.sop_revision,
            "page": self.page,
            "status": self.status.value,
            "is_verified": self.is_verified,
            "is_revoked": self.is_revoked,
            "limitation_reason": self.limitation_reason,
            "allowed_link": self.allowed_link,
            "last_checked": self.last_checked,
        }


@dataclass
class TraceRun:
    """Satu run trace — terkait pada request_id tunggal."""
    run_id: str
    request_id: str
    session_id: str
    owner_principal: str | None  # pemilik sesi (untuk otorisasi)
    events: list[TraceEvent] = field(default_factory=list)
    sources: dict[str, SourceInspection] = field(default_factory=dict)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    terminal_event: TraceEvent | None = None
    is_closed: bool = False

    def to_public_dict(self, *, include_events: bool = True) -> dict[str, Any]:
        """Serialisasi publik — tidak menyertakan data mentah atau PII."""
        data: dict[str, Any] = {
            "run_id": self.run_id,
            "request_id": self.request_id,
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "is_closed": self.is_closed,
            "event_count": len(self.events),
            "terminal_event": self.terminal_event.to_public_dict()
            if self.terminal_event else None,
        }
        if include_events:
            data["events"] = [e.to_public_dict() for e in self.events]
        data["sources"] = {
            sid: s.to_public_dict() for sid, s in self.sources.items()
        }
        return data


# ---------------------------------------------------------------------------
# Smart-4 Transparency Manager
# ---------------------------------------------------------------------------

class Smart4TransparencyManager:
    """
    Manajer transparansi Smart-4.

    Prinsip (Smart Roadmap V1.1, bagian 6):
    - Trace operasional berisi event terstruktur.
    - Pemikiran mentah model, argumen privat, prompt internal, teks SOP mentah
      dan data warga TETAP di luar trace yang disajikan.
    - Transport chat yang aktif; SSE opsional untuk endpoint agent terpisah.
    - Urutan event, event terminal tunggal, penanganan error, disconnect,
      dan replay ditentukan di sini. Jangan mengulang operasi saat klien
      reconnect.
    - Backend memverifikasi pemilik sesi atau hak operator pada setiap
      pembacaan trace. ID sesi saja tidak memberikan izin.
    - Redaksi sebelum serialisasi. Retensi terpisah untuk metadata audit.
    """

    def __init__(
        self,
        *,
        max_events_per_run: int = 500,
        retention_days: int = 30,
    ):
        self.max_events_per_run = max_events_per_run
        self.retention_days = retention_days
        self._runs: dict[str, TraceRun] = {}
        self._request_to_run: dict[str, str] = {}  # request_id -> run_id
        self._session_to_runs: dict[str, list[str]] = {}  # session_id -> [run_id]
        self._seq_counter: dict[str, int] = {}  # run_id -> next seq

    # ------------------------------------------------------------------
    # Event recording
    # ------------------------------------------------------------------

    def record_event(
        self,
        *,
        run_id: str,
        request_id: str,
        event: TraceEventType,
        status: TraceStatus,
        source: dict[str, Any] | None = None,
        detail: str | None = None,
        error: str | None = None,
        is_terminal: bool = False,
        redacted_fields: list[str] | None = None,
    ) -> TraceEvent:
        """Catat event trace. Event ditolak jika run sudah tertutup."""
        run = self._runs.get(run_id)
        if run is None:
            raise ValueError(f"Run tidak ditemukan: {run_id}")
        if run.is_closed:
            raise ValueError(f"Run sudah ditutup: {run_id}")

        seq = self._seq_counter.get(run_id, 0) + 1
        self._seq_counter[run_id] = seq

        # Redaksi detail dan error sebelum disimpan
        safe_detail = _redact_pii(detail) if detail else None
        safe_error = _redact_pii(error) if error else None

        # Deteksi teks SOP mentah dalam detail — jangan simpan utuh
        if safe_detail and _is_raw_sop_text(safe_detail):
            safe_detail = "[TEKS_SOP_MENTAH_DIREDACT]"
            if redacted_fields is None:
                redacted_fields = []
            redacted_fields.append("detail")

        evt = TraceEvent(
            event_id=_new_id("evt"),
            run_id=run_id,
            request_id=request_id,
            seq=seq,
            event=event,
            status=status,
            timestamp=_now(),
            source=source,
            detail=safe_detail,
            error=safe_error,
            is_terminal=is_terminal,
            redacted_fields=redacted_fields or [],
        )
        run.events.append(evt)
        run.updated_at = _now()

        if is_terminal:
            run.terminal_event = evt
            run.is_closed = True

        # Enforce max events
        if len(run.events) > self.max_events_per_run:
            run.events = run.events[-self.max_events_per_run:]

        return evt

    def start_run(
        self,
        *,
        run_id: str,
        request_id: str,
        session_id: str,
        owner_principal: str | None = None,
    ) -> TraceRun:
        """Mulai run trace baru."""
        run = TraceRun(
            run_id=run_id,
            request_id=request_id,
            session_id=session_id,
            owner_principal=owner_principal,
            created_at=_now(),
            updated_at=_now(),
        )
        self._runs[run_id] = run
        self._request_to_run[request_id] = run_id
        self._session_to_runs.setdefault(session_id, []).append(run_id)
        self._seq_counter[run_id] = 0
        return run

    # ------------------------------------------------------------------
    # Source inspection panel
    # ------------------------------------------------------------------

    def register_source(
        self,
        *,
        source_id: str,
        sop_code: str | None = None,
        sop_revision: str | None = None,
        page: int | None = None,
        allowed_link: str | None = None,
    ) -> SourceInspection:
        """Daftarkan sumber untuk panel pemeriksaan."""
        si = SourceInspection(
            source_id=source_id,
            sop_code=sop_code,
            sop_revision=sop_revision,
            page=page,
            status=TraceStatus.INSUFFICIENT,
            allowed_link=allowed_link,
            last_checked=_now(),
        )
        # Simpan di semua run yang ada (sumber bersifat global)
        for run in self._runs.values():
            run.sources[source_id] = si
        return si

    def update_source_status(
        self,
        *,
        source_id: str,
        status: TraceStatus,
        is_verified: bool = False,
        is_revoked: bool = False,
        limitation_reason: str | None = None,
        page: int | None = None,
    ) -> SourceInspection | None:
        """Perbarui status sumber di semua run."""
        si = None
        for run in self._runs.values():
            if source_id in run.sources:
                si = run.sources[source_id]
                break
        if si is None:
            # Buat baru jika belum ada
            si = SourceInspection(
                source_id=source_id,
                status=status,
                is_verified=is_verified,
                is_revoked=is_revoked,
                limitation_reason=limitation_reason,
                page=page,
                last_checked=_now(),
            )
        si.status = status
        si.is_verified = is_verified
        si.is_revoked = is_revoked
        si.limitation_reason = limitation_reason
        if page is not None:
            si.page = page
        si.last_checked = _now()
        # Sinkronkan ke semua run
        for run in self._runs.values():
            run.sources[source_id] = si
        return si

    def get_source(self, source_id: str) -> SourceInspection | None:
        """Ambil sumber (read-only)."""
        for run in self._runs.values():
            if source_id in run.sources:
                return run.sources[source_id]
        return None

    # ------------------------------------------------------------------
    # Authorization — ID sesi saja TIDAK cukup, butuh pemilik atau operator
    # ------------------------------------------------------------------

    def _check_access(
        self,
        *,
        session_id: str,
        owner_principal: str | None,
        is_operator: bool = False,
    ) -> None:
        """Verifikasi akses ke trace. ID sesi saja tidak memberikan izin."""
        if is_operator:
            return  # Operator memiliki akses penuh
        if owner_principal is None:
            raise PermissionError("Tidak ada pemilik sesi yang tercatat")
        # Pemilik sesi hanya boleh mengakses run miliknya sendiri
        # (dikirimkan run_id dan dicek di method get_run / get_trace)

    def _run_owner(self, run_id: str) -> str | None:
        run = self._runs.get(run_id)
        return run.owner_principal if run else None

    def _run_session(self, run_id: str) -> str | None:
        run = self._runs.get(run_id)
        return run.session_id if run else None

    # ------------------------------------------------------------------
    # Trace retrieval
    # ------------------------------------------------------------------

    def get_run(
        self,
        *,
        run_id: str,
        session_id: str | None = None,
        owner_principal: str | None = None,
        is_operator: bool = False,
        include_events: bool = True,
    ) -> TraceRun | None:
        """Ambil run trace dengan otorisasi.

        ID sesi saja tidak cukup — butuh pemilik sesi atau operator.
        """
        run = self._runs.get(run_id)
        if run is None:
            return None

        # Otorisasi
        if is_operator:
            pass  # Operator boleh lihat semua
        elif owner_principal is not None:
            if run.owner_principal != owner_principal:
                return None  # Bukan pemilik run ini
        else:
            # ID sesi saja TIDAK cukup — butuh pemilik sesi atau operator
            raise PermissionError("Otorisasi diperlukan: pemilik sesi atau operator")

        return run

    def get_trace_public(
        self,
        *,
        run_id: str,
        session_id: str | None = None,
        owner_principal: str | None = None,
        is_operator: bool = False,
        include_events: bool = True,
    ) -> dict[str, Any] | None:
        """Ambil trace dalam bentuk publik (sudah di-redact)."""
        run = self.get_run(
            run_id=run_id,
            session_id=session_id,
            owner_principal=owner_principal,
            is_operator=is_operator,
            include_events=True,
        )
        if run is None:
            return None
        return run.to_public_dict(include_events=include_events)

    def list_runs_for_session(
        self,
        *,
        session_id: str,
        owner_principal: str | None = None,
        is_operator: bool = False,
    ) -> list[dict[str, Any]]:
        """Daftar run untuk sesi (dengan otorisasi)."""
        if not is_operator and owner_principal is None:
            raise PermissionError("Otorisasi diperlukan")
        run_ids = self._session_to_runs.get(session_id, [])
        result = []
        for rid in run_ids:
            run = self.get_run(
                run_id=rid,
                session_id=session_id,
                owner_principal=owner_principal,
                is_operator=is_operator,
                include_events=False,
            )
            if run is not None:
                result.append(run.to_public_dict(include_events=False))
        return sorted(result, key=lambda r: r["created_at"], reverse=True)

    # ------------------------------------------------------------------
    # Replay — tidak mengulang operasi saat reconnect
    # ------------------------------------------------------------------

    def get_replay_events(
        self,
        *,
        run_id: str,
        from_seq: int = 1,
        session_id: str | None = None,
        owner_principal: str | None = None,
        is_operator: bool = False,
    ) -> list[dict[str, Any]]:
        """Ambil event untuk replay (dari seq tertentu).

        Tidak mengulang operasi — hanya menyediakan event yang sudah tercatat
        untuk ditampilkan kembali pada klien yang reconnect.
        """
        run = self.get_run(
            run_id=run_id,
            session_id=session_id,
            owner_principal=owner_principal,
            is_operator=is_operator,
            include_events=True,
        )
        if run is None:
            return []
        return [
            e.to_public_dict()
            for e in run.events
            if e.seq >= from_seq
        ]

    # ------------------------------------------------------------------
    # Cleanup / retention
    # ------------------------------------------------------------------

    def purge_expired_runs(self) -> list[str]:
        """Bersihkan run yang kedaluwarsa (retensi 30 hari)."""
        now = datetime.now(timezone.utc)
        purged: list[str] = []
        for run_id, run in list(self._runs.items()):
            created = datetime.fromisoformat(run.created_at)
            if (now - created).days > self.retention_days:
                del self._runs[run_id]
                self._seq_counter.pop(run_id, None)
                # Hapus dari mapping
                self._request_to_run.pop(run.request_id, None)
                if run.session_id in self._session_to_runs:
                    self._session_to_runs[run.session_id] = [
                        x for x in self._session_to_runs[run.session_id] if x != run_id
                    ]
                purged.append(run_id)
        return purged

    def get_run_count(self) -> int:
        return len(self._runs)

    def summary(self) -> dict[str, Any]:
        """Ringkasan manajer transparansi untuk observability."""
        return {
            "total_runs": len(self._runs),
            "total_events": sum(len(r.events) for r in self._runs.values()),
            "closed_runs": sum(1 for r in self._runs.values() if r.is_closed),
            "retention_days": self.retention_days,
            "max_events_per_run": self.max_events_per_run,
        }


# ---------------------------------------------------------------------------
# Singleton instance (digunakan oleh API routes)
# ---------------------------------------------------------------------------

_transparency_manager: Smart4TransparencyManager | None = None


def get_transparency_manager() -> Smart4TransparencyManager:
    global _transparency_manager
    if _transparency_manager is None:
        _transparency_manager = Smart4TransparencyManager()
    return _transparency_manager
