#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP07 — Conversational Context Intelligence.
Implementasikan atau sempurnakan conversation state.

Simpan konteks minimal:
{
  "session_id": "session-id",
  "active_sop_ids": [],
  "active_service": null,
  "applicant_conditions": {},
  "previous_intent": null,
  "resolved_entities": {},
  "pending_clarification": null,
  "last_evidence_ids": []
}

LiA wajib memahami pertanyaan lanjutan seperti:
- Kalau persyaratannya belum lengkap?
- Berapa lama prosesnya?
- Siapa yang memverifikasi?
- Kalau pemohon berada di luar kota?
- Apa dasar hukumnya?
- Apakah ada pengecualian?
- Apa perbedaannya dengan layanan sebelumnya?

Wajib mendukung pergantian topik dan isolasi antar-session.
Jangan membawa konteks SOP lama jika pengguna telah mengganti layanan.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MEMORY_DB = ROOT / "data" / "nusantara" / "memory.db"


class ConversationContext:
    def __init__(self, memory_db: Path = MEMORY_DB):
        self.memory_db = memory_db
        self.memory_db.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_context (
                session_id TEXT PRIMARY KEY,
                active_sop_ids TEXT,
                active_service TEXT,
                applicant_conditions TEXT,
                previous_intent TEXT,
                resolved_entities TEXT,
                pending_clarification TEXT,
                last_evidence_ids TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                role TEXT,
                content TEXT,
                intent TEXT,
                service TEXT,
                created_at TEXT
            )
            """
        )
        conn.commit()
        conn.close()

    def get(self, session_id: str) -> dict[str, Any]:
        conn = sqlite3.connect(str(self.memory_db))
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(
                "SELECT * FROM conversation_context WHERE session_id=?",
                (session_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return {
                "session_id": session_id,
                "active_sop_ids": [],
                "active_service": None,
                "applicant_conditions": {},
                "previous_intent": None,
                "resolved_entities": {},
                "pending_clarification": None,
                "last_evidence_ids": [],
            }
        return {
            "session_id": row["session_id"],
            "active_sop_ids": json.loads(row["active_sop_ids"] or "[]"),
            "active_service": row["active_service"],
            "applicant_conditions": json.loads(row["applicant_conditions"] or "{}"),
            "previous_intent": row["previous_intent"],
            "resolved_entities": json.loads(row["resolved_entities"] or "{}"),
            "pending_clarification": row["pending_clarification"],
            "last_evidence_ids": json.loads(row["last_evidence_ids"] or "[]"),
        }

    def set(
        self,
        session_id: str,
        active_sop_ids: list[str] | None = None,
        active_service: str | None = None,
        applicant_conditions: dict[str, Any] | None = None,
        previous_intent: str | None = None,
        resolved_entities: dict[str, Any] | None = None,
        pending_clarification: str | None = None,
        last_evidence_ids: list[str] | None = None,
    ) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            """
            INSERT INTO conversation_context(session_id, active_sop_ids, active_service,
                 applicant_conditions, previous_intent, resolved_entities,
                 pending_clarification, last_evidence_ids, updated_at)
            VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(session_id) DO UPDATE SET
                active_sop_ids=excluded.active_sop_ids,
                active_service=excluded.active_service,
                applicant_conditions=excluded.applicant_conditions,
                previous_intent=excluded.previous_intent,
                resolved_entities=excluded.resolved_entities,
                pending_clarification=excluded.pending_clarification,
                last_evidence_ids=excluded.last_evidence_ids,
                updated_at=excluded.updated_at
            """,
            (
                session_id,
                json.dumps(active_sop_ids or []),
                active_service,
                json.dumps(applicant_conditions or {}),
                previous_intent,
                json.dumps(resolved_entities or {}),
                pending_clarification,
                json.dumps(last_evidence_ids or []),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        conn.close()

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        intent: str | None = None,
        service: str | None = None,
    ) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            "INSERT INTO messages(session_id, role, content, intent, service, created_at) VALUES(?,?,?,?,?,?)",
            (session_id, role, content, intent, service, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        conn.close()

    def recent(self, session_id: str, limit: int = 6) -> list[dict[str, Any]]:
        conn = sqlite3.connect(str(self.memory_db))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT role, content, intent, service, created_at FROM messages
                WHERE session_id=? ORDER BY id DESC LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]
        finally:
            conn.close()

    def clear(self, session_id: str) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute("DELETE FROM conversation_context WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM messages WHERE session_id=?", (session_id,))
        conn.commit()
        conn.close()

    def switch_topic(self, session_id: str, new_sop_ids: list[str], new_service: str | None) -> None:
        """Pindah topik: reset konteks SOP lama, simpan kondisi pemohon yang relevan."""
        ctx = self.get(session_id)
        # Pertahankan kondisi pemohon yang relevan jika masih berlaku
        conditions = ctx.get("applicant_conditions", {})
        self.set(
            session_id,
            active_sop_ids=new_sop_ids,
            active_service=new_service,
            applicant_conditions=conditions,
            previous_intent=None,
            resolved_entities={},
            pending_clarification=None,
            last_evidence_ids=[],
        )


if __name__ == "__main__":
    ctx = ConversationContext()
    ctx.set("s1", active_sop_ids=["DAFDUK_01"], active_service="ktp_el",
            applicant_conditions={"umur": "17+"}, previous_intent="requirement")
    print(ctx.get("s1"))
    ctx.switch_topic("s1", new_sop_ids=["CAPIL_01"], new_service="akta_kelahiran")
    print("After switch:", ctx.get("s1"))
