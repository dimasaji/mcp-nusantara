"""Kontrak respons resmi POST /v1/chat (WP01).

Memastikan respons endpoint resmi mencakup answer, citations[], confidence,
route, abstained dan request_id, sambil field legacy (response, evidence,
trust.confidence, provider_status) tetap tersedia untuk UI lama.
"""
from fastapi.testclient import TestClient

from app.main import app


def _valid_session_id() -> str:
    import uuid

    return f"web-{uuid.uuid4()}"


def test_chat_response_contract_fields():
    client = TestClient(app)
    session_id = _valid_session_id()
    payload = {
        "input": "Biaya pembuatan KTP-el baru untuk WNI?",
        "session_id": session_id,
    }
    resp = client.post("/v1/chat", json=payload, timeout=60)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    # Field inti kontrak
    assert "answer" in body or "response" in body, body
    answer = body.get("answer") or body.get("response")
    assert isinstance(answer, str) and answer.strip(), body

    assert "citations" in body or "evidence" in body, body
    citations = body.get("citations") or body.get("evidence") or []
    assert isinstance(citations, list), body
    for c in citations[:3]:
        assert "document_id" in c or "sop_id" in c, c
        assert "pages" in c or "pdf_page" in c, c

    assert "confidence" in body or "trust" in body, body
    confidence = body.get("confidence")
    if confidence is None and isinstance(body.get("trust"), dict):
        confidence = body["trust"].get("confidence")
    assert isinstance(confidence, (int, float)), body

    assert "route" in body, body
    assert isinstance(body.get("route"), str) and body.get("route"), body

    assert "abstained" in body, body
    assert isinstance(body.get("abstained"), bool), body

    assert "request_id" in body, body
    assert isinstance(body.get("request_id"), str) and len(body.get("request_id")) > 0, body


def test_chat_abstained_when_no_evidence():
    client = TestClient(app)
    session_id = _valid_session_id()
    resp = client.post(
        "/v1/chat",
        json={"input": "status aplikasi KTP-el orang tua saya yang belum pernah daftar", "session_id": session_id},
        timeout=60,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # Saat tidak ada evidence yang mendukung, seharusnya abstain / tidak mengaklaim layanan.
    assert body.get("abstained") is True or not body.get("grounding", {}).get("grounded", True), body
    assert "request_id" in body and body["request_id"], body


def test_chat_request_id_echoed():
    client = TestClient(app)
    session_id = _valid_session_id()
    request_id = "a" * 32
    resp = client.post(
        "/v1/chat",
        json={"input": "biaya pembuatan KTP-el baru", "session_id": session_id, "request_id": request_id},
        timeout=60,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("request_id") == request_id, body


def test_dafduk24_sa04_traces_procedure_before_public_approval(monkeypatch):
    """Replay SA-04 with a fixture source and the real public access policy."""
    from types import SimpleNamespace

    from app.api import routes

    source = {
        "document_id": "DAFDUK_24",
        "source_file": "DAFDUK_24_new24.md",
        "title": "Fixture pilot DAFDUK-24",
        "service": "ktp_el",
        "content_type": "prosedur",
        "page_no": 2,
        "score": 1.0,
        "text": "Fixture untuk menguji alur prosedur.",
    }
    knowledge = SimpleNamespace(
        search=lambda *args, **kwargs: [source.copy()],
        get_chunks_by_source_file=lambda *args, **kwargs: [source.copy()],
    )
    monkeypatch.setattr(routes._lia, "knowledge", knowledge)
    original_chat = routes._lia.chat
    traced = []

    def record_lia_result(*args, **kwargs):
        result = original_chat(*args, **kwargs)
        traced.append(result)
        return result

    monkeypatch.setattr(routes._lia, "chat", record_lia_result)

    def unexpected_provider(*args, **kwargs):
        raise AssertionError("provider fallback must not run for an access refusal")

    monkeypatch.setattr(routes, "OllamaProvider", unexpected_provider)
    response = TestClient(app).post(
        "/v1/chat",
        json={
            "session_id": _valid_session_id(),
            "input": (
                "Tata cara pengajuan KTP-el baru WNI dengan keterbatasan "
                "dari awal hingga akhir? (follow-up)"
            ),
        },
    )

    assert len(traced) == 1, traced
    result = traced[0]
    assert result["intent"]["intent"] == "prosedur", result
    assert result["answer"].startswith("1. "), result["answer"]
    assert "12. " in result["answer"], result["answer"]
    assert response.status_code == 200, response.text
    public = response.json()
    assert public["abstained"] and public["route"] == "lia_engine", public
    assert not public.get("grounding", {}).get("grounded"), public
    assert not public.get("evidence") and not public.get("citations"), public
    assert (public.get("answer") or public.get("response")) == (
        "Informasi SOP ini belum tersedia untuk akses publik."
    ), public
