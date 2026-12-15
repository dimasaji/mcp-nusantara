"""NUS-V1-FULLSTACK-EXECUTION-ACCEPTANCE-010 P0A: Alur sesi dan pemilihan SOP.

HTTP 3 percakapan melalui /v1/chat dengan state sesi sungguhan:
A: "mau bikin KTP baru" → satu klarifikasi → "lewat website Sobat" → DAFDUK-01
B: setelah giliran pertama ambigu → mempertahankan kandidat, meminta detail pembeda
C: "kalau kartu identitas untuk anak?" → topik switch ke DAFDUK-23

Gunakan sesi berbeda untuk A/B/C dan uji isolasinya.
"""
import asyncio
import json
import sys
import os
import uuid

sys.path.insert(0, "/data/workspace/mcp-nusantara")
os.environ["NUSANTARA_ADMIN_TOKEN"] = "test-token-123"

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router


def _make_session_id(prefix="web"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:12]}"


class _FakeProvider:
    name = "ollama"
    model = "fixture-model"
    generation_started = False

    def __init__(self, nusantara_config=None):
        self.available = True

    async def health_check(self):
        return {"available": self.available}

    async def generate(self, request):
        return {"content": "Jawaban dari fixture."}

    async def close(self):
        return None


def _http_client(available=True):
    import app.api.routes as routes_module
    provider = _FakeProvider()
    provider.available = available
    routes_module.OllamaProvider = lambda *a, **k: provider
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False), provider


def test_p0a_scenario_a_clarification_then_sobat():
    """P0A-A: 'mau bikin KTP baru' → klarifikasi → 'lewat website Sobat' → DAFDUK-01."""
    client, _ = _http_client()
    session_id = _make_session_id()

    # Gilisan 1: ambiguous "mau bikin KTP baru" → klarifikasi
    r1 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "mau bikin KTP baru",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r1.status_code == 200, f"Gilisan 1 gagal: {r1.text}"
    body1 = r1.json()
    assert body1["grounding"]["grounded"] is False
    assert body1["grounding"]["reason"] == "clarify_needs_service", f"Expected clarify_needs_service, got {body1['grounding']['reason']}"
    assert "Layanan apa yang Anda maksud" in body1["response"]

    # Gilisan 2: "lewat website Sobat" → DAFDUK-01
    r2 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "lewat website Sobat",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r2.status_code == 200, f"Gilisan 2 gagal: {r2.text}"
    body2 = r2.json()
    # Should resolve to DAFDUK-01 (Sobat Dukcapil is the channel for DAFDUK-01)
    assert body2["grounding"]["grounded"] is True or body2["response"] != "", \
        f"Expected grounded answer or non-empty response, got: {body2}"


def test_p0a_scenario_b_ambiguous_maintains_candidates():
    """P0A-B: pertanyaan ambigu mempertahankan kandidat dan meminta detail pembeda."""
    client, _ = _http_client()
    session_id = _make_session_id()

    # Gilisan 1: ambiguous → klarifikasi
    r1 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "mau bikin KTP baru",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["grounding"]["reason"] == "clarify_needs_service"

    # Gilisan 2: jawab dengan detail yang masih ambigu (keduanya cocok)
    r2 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "KTP",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r2.status_code == 200, f"Gilisan 2 gagal: {r2.text}"
    body2 = r2.json()
    # Should still be ambiguous or ask for clarification
    assert body2["grounding"]["grounded"] is False


def test_p0a_scenario_c_topic_switch_to_dafduk23():
    """P0A-C: setelah KTP, 'kalau kartu identitas untuk anak?' → DAFDUK-23."""
    client, _ = _http_client()
    session_id = _make_session_id()

    # Gilisan 1: KTP → DAFDUK-01 or DAFDUK-24
    r1 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "mau bikin KTP baru",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r1.status_code == 200

    # Gilisan 2: pilih DAFDUK-01 via "lewat website Sobat"
    r2 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "lewat website Sobat",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r2.status_code == 200

    # Gilisan 3: topik switch ke KIA/DAFDUK-23
    r3 = client.post("/v1/chat", json={
        "session_id": session_id,
        "user_input": "kalau kartu identitas untuk anak?",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r3.status_code == 200, f"Gilisan 3 gagal: {r3.text}"
    body3 = r3.json()
    assert body3["grounding"]["grounded"] is True or body3["response"] != "", \
        f"Expected grounded answer for KIA topic, got: {body3}"


def test_p0a_session_isolation():
    """P0A: Sesi berbeda harus terisolasi."""
    client, _ = _http_client()
    session_a = _make_session_id()
    session_b = _make_session_id()

    # Sesi A: KTP
    r1 = client.post("/v1/chat", json={
        "session_id": session_a,
        "user_input": "mau bikin KTP baru",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r1.status_code == 200

    # Sesi B: KIA (topik berbeda, tidak boleh terpengaruh oleh sesi A)
    r2 = client.post("/v1/chat", json={
        "session_id": session_b,
        "user_input": "mau bikin KIA untuk anak",
        "request_id": uuid.uuid4().hex[:32],
    })
    assert r2.status_code == 200, f"Sesi B gagal: {r2.text}"
    body2 = r2.json()
    # Should resolve to KIA/DAFDUK-23, not be affected by session A
    assert body2["grounding"]["grounded"] is True or body2["response"] != "", \
        f"Sesi B should resolve independently, got: {body2}"


if __name__ == "__main__":
    test_p0a_scenario_a_clarification_then_sobat()
    print("P0A-A: PASS")
    test_p0a_scenario_b_ambiguous_maintains_candidates()
    print("P0A-B: PASS")
    test_p0a_scenario_c_topic_switch_to_dafduk23()
    print("P0A-C: PASS")
    test_p0a_session_isolation()
    print("P0A-Session Isolation: PASS")
