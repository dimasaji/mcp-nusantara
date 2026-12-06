"""Penyimpanan sesi durabel SQLite mode WAL (T8).

Satu penyimpanan sesi tunggal yang bertahan setelah restart server:
- SQLite mode WAL (baca/tulis paralel aman, tidak ada lock file yang menumpuk).
- Akses aman utas melalui threading.RLock.
- TTL session dan batas jumlah pesan per sesi.
- active_sop selalu mengikuti SOP yang benar-benar dipakai pada tiap turn
  (perpindahan topik tidak menumpuk SOP lama).
- Setiap sesi terisolasi; default sesi web tidak dibagikan antar pengguna.

Tidak ada PII yang disimpan mentah di sini (PII ditangani T9 sebelum masuk).
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.context.schemas import ContextMetadata, ContextState, HistoryEntry

_TABLE_SESSIONS = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    ttl_minutes INTEGER NOT NULL DEFAULT 30,
    active_sop TEXT,
    payload TEXT NOT NULL
);
"""

_TABLE_MESSAGES = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    turn_id INTEGER NOT NULL,
    FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);
"""

_INDEX_MSG_SESSION = "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);"


class SessionStore:
    """Penyimpanan sesi durabel (SQLite WAL) untuk satu jalur runtime."""

    def __init__(self, db_path: str | Path = "./data/session/sessions.db",
                 ttl_minutes: int = 30, max_messages: int = 100):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl_minutes = ttl_minutes
        self.max_messages = max_messages
        self._lock = threading.RLock()
        self._conn = self._open_conn()
        self._init_schema()

    def _open_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            for stmt in (_TABLE_SESSIONS, _TABLE_MESSAGES, _INDEX_MSG_SESSION):
                self._conn.execute(stmt)
            self._conn.commit()

    def _now(self) -> str:
        return datetime.now(UTC).isoformat()

    def _is_expired(self, row: sqlite3.Row) -> bool:
        if self.ttl_minutes <= 0:
            return False
        updated = datetime.fromisoformat(row["updated_at"])
        return datetime.now(UTC) - updated > timedelta(minutes=self.ttl_minutes)

    def create_session(self, session_id: str | None = None,
                       user_id: str | None = None) -> str:
        with self._lock:
            sid = session_id or str(uuid.uuid4())
            now = self._now()
            self._conn.execute(
                "INSERT OR IGNORE INTO sessions(session_id,user_id,created_at,updated_at,ttl_minutes,payload) "
                "VALUES(?,?,?,?,?,?)",
                (sid, user_id, now, now, self.ttl_minutes, "{}"),
            )
            self._conn.commit()
            return sid

    def get_session(self, session_id: str) -> ContextState | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            if row is None:
                return None
            if self._is_expired(row):
                self.delete_session(session_id)
                return None
            return self._row_to_state(row)

    def set_active_sop(self, session_id: str, sop_id: str | None) -> bool:
        """Set active_sop; selalu menimpa SOP lama (perpindahan topik bersih)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT updated_at FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            if row is None:
                return False
            now = self._now()
            self._conn.execute(
                "UPDATE sessions SET active_sop=?, updated_at=? WHERE session_id=?",
                (sop_id, now, session_id),
            )
            self._conn.commit()
            return True

    def get_active_sop(self, session_id: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT active_sop FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            return row["active_sop"] if row else None

    def add_message(self, session_id: str, role: str, content: str,
                    intent: str | None = None) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT updated_at FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Session tidak ditemukan: {session_id}")
            now = self._now()
            turn_row = self._conn.execute(
                "SELECT COALESCE(MAX(turn_id),0)+1 FROM messages WHERE session_id=?",
                (session_id,),
            ).fetchone()
            turn_id = int(turn_row[0])
            self._conn.execute(
                "INSERT INTO messages(session_id,role,content,created_at,turn_id) "
                "VALUES(?,?,?,?,?)",
                (session_id, role, content, now, turn_id),
            )
            # Batas jumlah pesan per sesi (hapus yang paling lama).
            self._conn.execute(
                "DELETE FROM messages WHERE session_id=? AND id NOT IN "
                "(SELECT id FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?)",
                (session_id, session_id, self.max_messages),
            )
            self._conn.execute(
                "UPDATE sessions SET updated_at=? WHERE session_id=?",
                (now, session_id),
            )
            self._conn.commit()
            return turn_id

    def get_messages(self, session_id: str, limit: int | None = None) -> list[dict]:
        with self._lock:
            q = "SELECT role,content,created_at,turn_id FROM messages WHERE session_id=? ORDER BY id"
            params: list = [session_id]
            if limit is not None:
                q += " DESC LIMIT ?"
                params.append(int(limit))
                rows = self._conn.execute(q, params).fetchall()
                rows = list(reversed(rows))
            else:
                rows = self._conn.execute(q, params).fetchall()
            return [dict(r) for r in rows]

    def save_state(self, session_id: str, state: ContextState) -> None:
        """Simpan ulang seluruh state (digunakan saat perubahan besar)."""
        with self._lock:
            now = self._now()
            payload = json.dumps(state.model_dump(), ensure_ascii=False, default=str)
            self._conn.execute(
                "UPDATE sessions SET updated_at=?, payload=? WHERE session_id=?",
                (now, payload, session_id),
            )
            self._conn.commit()

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM sessions WHERE session_id=?", (session_id,)
            )
            self._conn.commit()
            return cur.rowcount > 0

    def list_sessions(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute("SELECT session_id FROM sessions").fetchall()
            alive: list[str] = []
            for r in rows:
                sid = r["session_id"]
                row = self._conn.execute(
                    "SELECT updated_at FROM sessions WHERE session_id=?", (sid,)
                ).fetchone()
                if row and not self._is_expired(row):
                    alive.append(sid)
                else:
                    self.delete_session(sid)
            return alive

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass

    # ---- internal ----

    def _row_to_state(self, row: sqlite3.Row) -> ContextState:
        payload = json.loads(row["payload"] or "{}")
        meta = payload.get("metadata", {})
        meta["session_id"] = row["session_id"]
        history_raw = payload.get("history", [])
        history = [HistoryEntry(**h) for h in history_raw]
        return ContextState(
            session_id=row["session_id"],
            user_input=payload.get("user_input", ""),
            history=history,
            current_intent=payload.get("current_intent"),
            entities=payload.get("entities", {}),
            previous_problem=payload.get("previous_problem"),
            current_goal=payload.get("current_goal"),
            known_facts=payload.get("known_facts", {}),
            missing_information=payload.get("missing_information", []),
            metadata=ContextMetadata(**meta),
            context_window_size=payload.get("context_window_size", 10),
        )
