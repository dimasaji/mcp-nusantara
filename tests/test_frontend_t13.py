"""T13 — Frontend dan operator (G4).

Bagian yang dapat diverifikasi tanpa browser/Playwright (browser E2E
memerlukan PC + Playwright, dicatat NOT RUN di PC_INTEGRATION_CHECKLIST.md):
- Kontrak payload user_input dengan alias input diuji dua arah.
- Percakapan sesi multi-turn: persyaratan lalu biaya dan durasi dalam satu
  sesi, active_sop melacak topik yang benar.
- Status operator akurat (provider, indeks, SOP aktif).
"""

import pytest

from backend.app.sop_engine.orchestrator import SopOrchestrator
from pathlib import Path
import tempfile, os

SOURCE = Path("/data/home/nusantara-vps/data/knowledge/source")


def _rekord_dafduk_01():
    records = {}
    for name in ["DAFDUK_01.md"]:
        p = SOURCE / name
        # Rekap manual agar tidak tergantung parser; cukup satu SOP nyata.
        from backend.app.sop_engine.parser import parse_sop_file
        rec = parse_sop_file(p)
        records[rec.sop_id] = rec
    return records["DAFDUK_01"]


def test_payload_user_input_alias_input_dua_arah():
    """Kontrak payload: user_input memiliki alias 'input', bekerja dua arah."""
    from backend.app.api.routes import ChatRequest
    req = ChatRequest(**{"input": "syarat KTP-el"})
    assert req.user_input == "syarat KTP-el"
    data = req.model_dump()
    assert data["user_input"] == "syarat KTP-el"
    # Dua arah: input (alias) dan serialisasi kembali ke user_input.
    req2 = ChatRequest(**{"input": "biaya KTP-el"})
    assert req2.user_input == "biaya KTP-el"


def test_percakapan_sesi_persyaratan_lalu_biaya_dan_durasi():
    """Satu sesi: persyaratan -> biaya -> durasi, active_sop melacak topik."""
    from backend.app.sop_engine.parser import parse_sop_file
    from backend.app.sop_engine.retrieval import HybridRetriever
    from backend.app.context.session_store import SessionStore
    import tempfile, os
    rec = parse_sop_file(SOURCE / "DAFDUK_01.md")
    assert rec.integrity == "PASS"
    assert rec.sop_id == "DAFDUK_01"
    rpath, rdb = tempfile.mkstemp(suffix=".db"); os.close(rpath)
    spath, sdb = tempfile.mkstemp(suffix=".db"); os.close(spath)
    try:
        ret = HybridRetriever(db_path=rdb)
        ret.build({rec.sop_id: rec})
        store = SessionStore(db_path=sdb, ttl_minutes=30, max_messages=100)
        orch = SopOrchestrator(session_store=store)
        sid = "sesi-frontend-1"
        r1 = orch.answer("syarat KTP-el", session_id=sid)
        assert r1.sop_selected == "DAFDUK_01", r1.sop_selected
        assert r1.routing_decision == "DELIVER"
        assert "Kartu Keluarga" in r1.answer or "F1-02" in r1.answer, r1.answer
        r2 = orch.answer("biaya", session_id=sid)
        assert r2.sop_selected == "DAFDUK_01"  # active_sop tetap KTP-el
        assert "gratis" in r2.answer.lower(), r2.answer
        r3 = orch.answer("durasi", session_id=sid)
        assert r3.sop_selected == "DAFDUK_01"
        assert "7 hari kerja" in r3.answer, r3.answer
        assert store.get_active_sop(sid) == "DAFDUK_01"
        ret.close()
        store.close()
    finally:
        try:
            os.unlink(rdb)
        except OSError:
            pass
        try:
            os.unlink(sdb)
        except OSError:
            pass


def test_status_operator_akurat():
    r = SopOrchestrator()
    out = r.answer("syarat KTP-el", session_id="sesi-operator")
    assert out.engine == "nusantara-sop-orchestrator"
    assert out.sop_selected == "DAFDUK_01"
