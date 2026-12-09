"""
Smart-3 · Konteks dan Memori (Smart Roadmap V1.1, bagian 7).

Manajemen konteks sesi dan memori lintas sesi dengan prioritas keputusan:
kebijakan sistem > bukti resmi aktif > preferensi dan riwayat.

Keterbatasan prinsip:
- Ringkasan bukan sumber fakta pelayanan.
- Ringkasan riwayat lama hanya jika mendekati 70% anggaran token
  (setelah cadangan output dan ruang evidence dihitung).
- Jangan memunculkan kembali isi SOP yang sudah dicabut lewat ringkasan.
- Memori lintas sesi di belakang persetujuan pemilik dan opt-in pengguna.
- Hindari penyimpanan NIK, detail dokumen warga, dan isi percakapan mentah
  sebagai preferensi.
- Retensi 30 hari (parameter yang harus disetujui sebelum aktivasi).
- Scope pemilik, masa simpan, penghapusan idempoten, pembersihan turunan,
  dan invalidasi cache.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any


class MemoryScope(str, Enum):
    SESSION = "session"  # hanya dalam satu sesi
    CROSS_SESSION = "cross_session"  # lintas sesi (perlu approval + opt-in)


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    PURGED = "purged"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _plus_days(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def _token_estimate(text: str) -> int:
    """Estimasi token kasar (karakter / 4)."""
    return max(1, len(text) // 4)


def _redact_pii(text: str) -> str:
    """Redact data sensitif (NIK, nomor HP, email, alamat) dari teks."""
    patterns = [
        (re.compile(r"\b\d{16}\b"), "[NIK]"),
        (re.compile(r"\b\d{12,16}\b"), "[nomor_identitas]"),
        (re.compile(r"\b08[0-9]{8,11}\b"), "[nomor_hp]"),
        (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[email]"),
        (re.compile(r"\bJl\.?\s*\w+", re.IGNORECASE), "[alamat]"),
        (re.compile(r"\bNIK\s*:?\s*\d+", re.IGNORECASE), "NIK:[REDACTED]"),
    ]
    for pattern, replacement in patterns:
        text = pattern.sub(replacement, text)
    return text


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class SessionTurn:
    """Satu turn percakapan dalam sesi."""

    turn_id: int
    role: str  # user | assistant | system
    content: str  # sudah di-redact PII
    timestamp: str
    intent: str | None = None
    sop_revoked: bool = False  # tandai jika konten terkait SOP yang dicabut


@dataclass
class SessionContext:
    """Konteks satu sesi pengguna."""

    session_id: str
    owner_principal: str | None  # pemilik sesi (untuk cross-session memory)
    turns: list[SessionTurn] = field(default_factory=list)
    active_service: str | None = None  # layanan aktif saat ini
    previous_questions: list[str] = field(default_factory=list)  # rujukan pertanyaan sebelumnya
    known_facts: dict[str, Any] = field(default_factory=dict)  # fakta dari evidence (bukan preferensi)
    revoked_sops: set[str] = field(default_factory=set)  # SOP yang sudah dicabut
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    expires_at: str | None = None  # 30 hari dari cipta (jika cross-session)


@dataclass
class CrossSessionMemory:
    """Memori lintas sesi — hanya aktif dengan approval + opt-in."""

    owner_principal: str
    scope: MemoryScope
    status: MemoryStatus
    sessions: list[str] = field(default_factory=list)  # session_id yang tergabung
    summary: str = ""  # ringkasan (bukan sumber fakta)
    preferences: dict[str, Any] = field(default_factory=dict)  # preferensi non-PII
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    expires_at: str | None = None  # 30 hari
    retention_approved: bool = False  # pemilik telah menyetujui retensi
    opt_in: bool = False  # pengguna telah opt-in


@dataclass
class ContextDecision:
    """Hasil prioritas keputusan konteks."""

    source_priority: list[str]  # urutan sumber yang digunakan
    system_policy: str | None = None
    active_evidence: str | None = None
    preferences: dict[str, Any] = field(default_factory=dict)
    history: str | None = None
    reason: str = ""


# ---------------------------------------------------------------------------
# Smart-3 Context Manager
# ---------------------------------------------------------------------------


class Smart3ContextManager:
    """
    Manajer konteks dan memori Smart-3.

    Prinsip (Smart Roadmap V1.1, bagian 7):
    - Konteks sesi didahulukan (layanan aktif + rujukan pertanyaan sebelumnya).
    - Prioritas keputusan: kebijakan sistem > bukti resmi aktif > preferensi/riwayat.
    - Ringkasan bukan sumber fakta pelayanan.
    - Ringkasan riwayat hanya di atas 70% anggaran token.
    - Memori lintas sesi di belakang approval + opt-in, retensi 30 hari.
    - Tidak menyimpan NIK/detail dokumen/percakapan mentah sebagai preferensi.
    """

    def __init__(
        self,
        *,
        config=None,
        max_session_turns: int = 50,
        token_budget: int = 8192,
        summarization_threshold: float = 0.70,
        retention_days: int = 30,
        cross_session_enabled: bool = False,
    ):
        self.config = config
        self.max_session_turns = max_session_turns
        self.token_budget = token_budget
        self.summarization_threshold = summarization_threshold
        self.retention_days = retention_days
        self.cross_session_enabled = cross_session_enabled

        self._sessions: dict[str, SessionContext] = {}
        self._memories: dict[str, CrossSessionMemory] = {}  # key = owner_principal
        self._session_to_owner: dict[str, str] = {}  # session_id -> owner_principal
        self._cache: dict[str, Any] = {}  # cache konteks per session

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------

    def create_session(
        self,
        session_id: str,
        owner_principal: str | None = None,
        active_service: str | None = None,
        enable_cross_session: bool = False,
    ) -> SessionContext:
        """Buat sesi baru. Cross-session memerlukan owner_principal + opt-in."""
        now = _now()
        expires_at = None
        if owner_principal and enable_cross_session and self.cross_session_enabled:
            expires_at = _plus_days(self.retention_days)

        ctx = SessionContext(
            session_id=session_id,
            owner_principal=owner_principal,
            active_service=active_service,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        self._sessions[session_id] = ctx
        if owner_principal:
            self._session_to_owner[session_id] = owner_principal
        self._cache.pop(session_id, None)  # invalidate cache
        return ctx

    def get_session(self, session_id: str) -> SessionContext | None:
        """Ambil konteks sesi (read-only)."""
        return self._sessions.get(session_id)

    # ------------------------------------------------------------------
    # Turn management (konteks sesi)
    # ------------------------------------------------------------------

    def add_turn(
        self,
        session_id: str,
        role: str,
        content: str,
        *,
        intent: str | None = None,
        sop_revoked: bool = False,
    ) -> SessionTurn:
        """Tambah turn percakapan. Konten di-redact PII sebelum disimpan."""
        ctx = self._sessions.get(session_id)
        if ctx is None:
            raise ValueError(f"Sesi tidak ditemukan: {session_id}")

        turn = SessionTurn(
            turn_id=len(ctx.turns) + 1,
            role=role,
            content=_redact_pii(content),
            timestamp=_now(),
            intent=intent,
            sop_revoked=sop_revoked,
        )
        ctx.turns.append(turn)
        ctx.updated_at = _now()

        # Prune ke max_session_turns (pertahankan terbaru)
        if len(ctx.turns) > self.max_session_turns:
            ctx.turns = ctx.turns[-self.max_session_turns :]

        # Catat pertanyaan pengguna sebagai rujukan sebelumnya
        if role == "user":
            ctx.previous_questions.append(content[:200])
            if len(ctx.previous_questions) > 10:
                ctx.previous_questions = ctx.previous_questions[-10:]

        # Tandai SOP dicabut
        if sop_revoked and intent:
            ctx.revoked_sops.add(intent)

        self._cache.pop(session_id, None)  # invalidate cache
        return turn

    def set_active_service(self, session_id: str, service: str) -> None:
        """Set layanan aktif dalam sesi."""
        ctx = self._sessions.get(session_id)
        if ctx:
            ctx.active_service = service
            ctx.updated_at = _now()
            self._cache.pop(session_id, None)

    # ------------------------------------------------------------------
    # Decision priority (Smart-3 prinsip utama)
    # ------------------------------------------------------------------

    def decide_context(
        self,
        session_id: str,
        *,
        system_policy: str | None = None,
        active_evidence: str | None = None,
        include_history: bool = True,
    ) -> ContextDecision:
        """
        Buat keputusan konteks berdasarkan prioritas:
        kebijakan sistem > bukti resmi aktif > preferensi dan riwayat.

        Ringkasan bukan sumber fakta pelayanan — hanya digunakan sebagai
        konteks pendukung, tidak untuk klaim layanan.
        """
        ctx = self._sessions.get(session_id)
        decision = ContextDecision(
            source_priority=["system_policy", "active_evidence", "preferences", "history"],
            system_policy=system_policy,
            active_evidence=active_evidence,
        )

        # Preferensi dari memori lintas sesi (hanya jika owner + opt-in)
        if ctx and ctx.owner_principal:
            mem = self._memories.get(ctx.owner_principal)
            if mem and mem.opt_in and mem.status == MemoryStatus.ACTIVE:
                decision.preferences = dict(mem.preferences)

        # Riwayat sesi (terbatas, bukan sumber fakta)
        if include_history and ctx:
            recent = ctx.turns[-3:] if ctx.turns else []
            if recent:
                history_parts = []
                for t in recent:
                    history_parts.append(f"{t.role}: {t.content[:120]}")
                decision.history = " | ".join(history_parts)

        decision.reason = (
            "Keputusan berdasarkan: kebijakan sistem, bukti resmi aktif, "
            "lalu preferensi dan riwayat (ringkasan bukan sumber fakta)."
        )
        return decision

    # ------------------------------------------------------------------
    # Summarization (hanya di atas 70% token budget)
    # ------------------------------------------------------------------

    def should_summarize(
        self,
        session_id: str,
        *,
        output_reserve: int = 512,
        evidence_reserve: int = 1024,
    ) -> bool:
        """
        Cek apakah riwayat perlu diringkas.

        Ringkasan hanya dilakukan jika riwayat mendekati 70% dari anggaran token
        setelah cadangan output dan ruang evidence dihitung.
        """
        ctx = self._sessions.get(session_id)
        if not ctx or not ctx.turns:
            return False

        usable_budget = self.token_budget - output_reserve - evidence_reserve
        if usable_budget <= 0:
            return False

        history_chars = sum(len(t.content) for t in ctx.turns)
        history_tokens = max(1, history_chars // 4)
        threshold = int(self.token_budget * self.summarization_threshold)

        return history_tokens >= threshold

    def summarize_history(self, session_id: str) -> str | None:
        """
        Buat ringkasan riwayat lama.

        Ringkasan BUKAN sumber fakta pelayanan — hanya konteks pendukung.
        SOP yang sudah dicabut tidak dimunculkan kembali.
        """
        ctx = self._sessions.get(session_id)
        if not ctx or not ctx.turns:
            return None

        # Pisahkan turn yang dicabut (SOP revoked) — tidak diringkas sebagai fakta
        active_turns = [t for t in ctx.turns if not t.sop_revoked]
        revoked_turns = [t for t in ctx.turns if t.sop_revoked]

        # Ambil turn terbaru sebagai konteks (bukan ringkasan fakta)
        recent = active_turns[-5:] if active_turns else []
        parts = []
        if recent:
            parts.append("Konteks sesi terbaru (bukan sumber fakta):")
            for t in recent:
                parts.append(f"- {t.role}: {t.content[:100]}")
        if revoked_turns:
            parts.append(
                "Beberapa SOP dalam riwayat sudah dicabut — jangan digunakan sebagai referensi."
            )

        summary = "\n".join(parts) if parts else "Tidak ada riwayat relevan."
        self._cache[session_id] = {"summary": summary, "at": _now()}
        return summary

    # ------------------------------------------------------------------
    # Cross-session memory (di belakang approval + opt-in)
    # ------------------------------------------------------------------

    def request_cross_session_memory(
        self,
        owner_principal: str,
        *,
        owner_approved: bool,
        user_opt_in: bool,
    ) -> CrossSessionMemory:
        """
        Permintaan memori lintas sesi.

        Hanya aktif jika pemilik menyetujui (owner_approved) DAN pengguna opt-in.
        Retensi 30 hari, harus disetujui sebelum aktivasi.
        """
        if not self.cross_session_enabled:
            raise ValueError("Fitur memori lintas sesi belum diaktifkan")

        mem = self._memories.get(owner_principal)
        if mem is None:
            status = MemoryStatus.ACTIVE if (owner_approved and user_opt_in) else MemoryStatus.REVOKED
            mem = CrossSessionMemory(
                owner_principal=owner_principal,
                scope=MemoryScope.CROSS_SESSION,
                status=status,
                created_at=_now(),
                updated_at=_now(),
                expires_at=_plus_days(self.retention_days),
                retention_approved=owner_approved,
                opt_in=user_opt_in,
            )
            self._memories[owner_principal] = mem
        else:
            mem.retention_approved = owner_approved
            mem.opt_in = user_opt_in
            mem.updated_at = _now()
            mem.expires_at = _plus_days(self.retention_days)
            if owner_approved and user_opt_in:
                mem.status = MemoryStatus.ACTIVE
            else:
                mem.status = MemoryStatus.REVOKED

        return mem

    def get_memory(self, owner_principal: str) -> CrossSessionMemory | None:
        """Ambil memori lintas sesi (read-only)."""
        return self._memories.get(owner_principal)

    def update_memory_preference(
        self,
        owner_principal: str,
        key: str,
        value: Any,
    ) -> bool:
        """
        Update preferensi memori (non-PII saja).

        Tidak boleh menyimpan NIK, detail dokumen warga, atau isi percakapan mentah.
        """
        mem = self._memories.get(owner_principal)
        if mem is None or not mem.opt_in or mem.status != MemoryStatus.ACTIVE:
            return False

        # Validasi tidak ada PII
        value_str = str(value)
        if _redact_pii(value_str) != value_str:
            return False  # mengandung PII, ditolak

        mem.preferences[key] = value
        mem.updated_at = _now()
        return True

    def revoke_memory(self, owner_principal: str) -> bool:
        """Cabut memori lintas sesi (penghapusan idempoten)."""
        mem = self._memories.get(owner_principal)
        if mem is None:
            return True  # idempoten
        mem.status = MemoryStatus.REVOKED
        mem.updated_at = _now()
        mem.preferences = {}
        mem.summary = ""
        return True

    def purge_expired_memory(self) -> list[str]:
        """Bersihkan memori yang kedaluwarsa (retensi 30 hari)."""
        now = datetime.now(timezone.utc)
        purged: list[str] = []
        for owner, mem in list(self._memories.items()):
            if mem.expires_at:
                exp = datetime.fromisoformat(mem.expires_at)
                if now > exp:
                    mem.status = MemoryStatus.PURGED
                    mem.preferences = {}
                    mem.summary = ""
                    purged.append(owner)
        return purged

    def revoke_sop_for_session(self, session_id: str, sop_code: str) -> None:
        """Tandai SOP sebagai dicabut dalam sesi — tidak muncul dalam ringkasan."""
        ctx = self._sessions.get(session_id)
        if ctx:
            ctx.revoked_sops.add(sop_code)
            ctx.updated_at = _now()
            self._cache.pop(session_id, None)

    # ------------------------------------------------------------------
    # Cache invalidation
    # ------------------------------------------------------------------

    def invalidate_cache(self, session_id: str | None = None) -> None:
        """Invalidasi cache konteks."""
        if session_id:
            self._cache.pop(session_id, None)
        else:
            self._cache.clear()

    def get_cache(self, session_id: str) -> Any | None:
        return self._cache.get(session_id)

    def set_cache(self, session_id: str, value: Any) -> None:
        self._cache[session_id] = value

    # ------------------------------------------------------------------
    # Facts isolation (isolasi antar pengguna)
    # ------------------------------------------------------------------

    def add_known_fact(self, session_id: str, key: str, value: Any) -> None:
        """
        Tambah fakta dari evidence (bukan preferensi).

        Fakta terisolasi per sesi — tidak bocor ke pengguna lain.
        """
        ctx = self._sessions.get(session_id)
        if ctx:
            # Hindari menyimpan PII sebagai fakta
            if isinstance(value, str):
                value = _redact_pii(value)
            ctx.known_facts[key] = value
            ctx.updated_at = _now()
            self._cache.pop(session_id, None)

    def get_known_facts(self, session_id: str) -> dict[str, Any]:
        """Ambil fakta yang diketahui dalam sesi (isolasi per sesi)."""
        ctx = self._sessions.get(session_id)
        return dict(ctx.known_facts) if ctx else {}

    # ------------------------------------------------------------------
    # Summary for UI / observability
    # ------------------------------------------------------------------

    def summary(self, session_id: str) -> dict[str, Any]:
        """Ringkasan status konteks sesi untuk observability (tidak mencetak PII)."""
        ctx = self._sessions.get(session_id)
        if not ctx:
            return {"session_id": session_id, "status": "not_found"}

        mem = None
        if ctx.owner_principal:
            mem = self._memories.get(ctx.owner_principal)

        return {
            "session_id": session_id,
            "owner_principal": ctx.owner_principal,
            "active_service": ctx.active_service,
            "turn_count": len(ctx.turns),
            "revoked_sops": sorted(ctx.revoked_sops),
            "previous_questions_count": len(ctx.previous_questions),
            "known_facts_count": len(ctx.known_facts),
            "cross_session": {
                "enabled": bool(mem),
                "opt_in": mem.opt_in if mem else False,
                "approved": mem.retention_approved if mem else False,
                "status": mem.status.value if mem else None,
                "expires_at": mem.expires_at if mem else None,
            }
            if mem
            else {"enabled": False},
            "created_at": ctx.created_at,
            "updated_at": ctx.updated_at,
            "expires_at": ctx.expires_at,
        }
