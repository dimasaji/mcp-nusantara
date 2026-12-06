"""T8 — Sesi dan multi-turn (durable SQLite WAL, topik aktif, isolasi).

Tes tidak mengubah kode produksi chat yang ada; menguji SessionStore baru
dan field active_sop pada ContextState.

Skenario lulus:
- 20 percakapan berurutan tanpa error atau sesi hilang.
- Ganti topik KTP → KK → KTP benar (active_sop selalu ikut SOP yang dipakai).
- Restart server (instance SessionStore baru pada DB yang sama) tidak
  menghapus sesi aktif.
- Default sesi tidak dibagikan antar pengguna (isolasi).
"""

import os
import tempfile
import pytest

from app.context.schemas import ContextState, HistoryEntry, ContextMetadata
from app.context.session_store import SessionStore


def _fresh_store():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return SessionStore(db_path=path, ttl_minutes=30, max_messages=100)


def test_dua_puluh_turn_tanpa_error_atau_sesi_hilang():
    store = _fresh_store()
    sid = store.create_session(user_id="warga-1")
    assert store.get_session(sid) is not None
    for i in range(20):
        store.add_message(sid, "user", f"Pertanyaan ke-{i+1} tentang KTP")
        store.add_message(sid, "assistant", f"Jawaban ke-{i+1}")
        store.set_active_sop(sid, "DAFDUK_01")
    msgs = store.get_messages(sid)
    assert len(msgs) == 40, len(msgs)
    assert store.get_active_sop(sid) == "DAFDUK_01"
    state = store.get_session(sid)
    assert state is not None
    assert state.session_id == sid


def test_ganti_topik_ktp_kk_ktp_aktif_sop_berikut_sop_dipakai():
    store = _fresh_store()
    sid = store.create_session(user_id="warga-2")
    store.set_active_sop(sid, "DAFDUK_01")
    assert store.get_active_sop(sid) == "DAFDUK_01"
    store.add_message(sid, "user", "syarat KTP hilang")
    # Topik beralih ke KK
    store.set_active_sop(sid, "CAPIL_01")
    assert store.get_active_sop(sid) == "CAPIL_01"
    store.add_message(sid, "user", "syarat KK")
    # Kembali ke KTP (topik aktif harusikuti SOP yang benar-benar dipakai, tidak SOP lama)
    store.set_active_sop(sid, "DAFDUK_01")
    assert store.get_active_sop(sid) == "DAFDUK_01"
    msgs = store.get_messages(sid)
    assert len(msgs) == 2


def test_restart_server_tidak_menghapus_sesi_aktif():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    store1 = SessionStore(db_path=path, ttl_minutes=30, max_messages=100)
    sid = store1.create_session(user_id="warga-3")
    store1.add_message(sid, "user", "syarat KTP")
    store1.set_active_sop(sid, "DAFDUK_01")
    store1.close()  # simulasi server mati / restart

    store2 = SessionStore(db_path=path, ttl_minutes=30, max_messages=100)  # instance baru
    state = store2.get_session(sid)
    assert state is not None, "sesi aktif tidak boleh hilang setelah restart"
    assert store2.get_active_sop(sid) == "DAFDUK_01"
    msgs = store2.get_messages(sid)
    assert any(m["role"] == "user" for m in msgs)
    store2.close()


def test_default_sesi_tidak_dibagikan_antara_pengguna():
    store = _fresh_store()
    sid_a = store.create_session(user_id="user-a")
    sid_b = store.create_session(user_id="user-b")
    assert sid_a != sid_b
    store.set_active_sop(sid_a, "DAFDUK_01")
    store.set_active_sop(sid_b, "CAPIL_01")
    assert store.get_active_sop(sid_a) == "DAFDUK_01"
    assert store.get_active_sop(sid_b) == "CAPIL_01"
    assert store.get_messages(sid_a) == []
    assert store.get_messages(sid_b) == []


def test_context_state_punyanya_active_sop_default_none():
    state = ContextState(
        session_id="s",
        metadata=ContextMetadata(session_id="s"),
    )
    assert state.active_sop is None
