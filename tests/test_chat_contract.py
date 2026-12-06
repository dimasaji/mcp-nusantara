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


def test_dafduk24_public_procedure_duration_and_revocation(monkeypatch, tmp_path):
    import json

    from app.knowledge import public_dafduk24

    approval = {
        "official_metadata": {"logical_sop_id": "DAFDUK-24", "validity": "confirmed_current"},
        "status": "Aktif",
        "version_id": "fixture-active",
        "source_sha256": "a" * 64,
        "source_page_count": 2,
        "title": "Fixture DAFDUK-24",
    }
    publication = {
        "document_id": "fixture-dafduk24",
        "version_id": approval["version_id"],
        "pdf_sha256": approval["source_sha256"],
        "public_revision": "Fixture v1",
        "procedure": {"text": "1. Ajukan permohonan. 2. Hadiri perekaman. 3. Terima dokumen.",
                      "page": 2, "block_id": "internal-procedure"},
        "duration": {"text": "1 hari kerja jika data siap cetak.",
                     "page": 1, "block_id": "internal-duration"},
    }
    path = tmp_path / "publication.json"
    path.write_text(json.dumps(publication), encoding="utf-8")
    monkeypatch.setenv("NUS_DAFDUK24_PUBLICATION_FILE", str(path))
    monkeypatch.setattr(public_dafduk24.SOPReview, "detail", lambda *args: approval)
    from types import SimpleNamespace

    def extracted(*args, **kwargs):
        return SimpleNamespace(baca_dokumen=lambda *args: {"blocks": [
            {"block_id": "internal-procedure", "page_numbers": [2]},
            {"block_id": "internal-duration",
             "page_numbers": [1 if approval["version_id"] == "fixture-active" else 2]},
        ]})

    monkeypatch.setattr(public_dafduk24, "DocumentTools", extracted)

    with TestClient(app) as client:
        session = _valid_session_id()
        procedure_request = {
            "session_id": session,
            "request_id": session.removeprefix("web-").replace("-", ""),
            "input": "Tata cara DAFDUK-24 dari awal hingga akhir?",
        }
        for payload, field in (
            (procedure_request, "procedure"),
            ({"session_id": session, "input": "Berapa lama prosesnya?"}, "duration"),
        ):
            response = client.post("/v1/chat", json=payload)
            assert response.status_code == 200, response.text
            body = response.json()
            fact = publication[field]
            assert body["response"] == fact["text"]
            assert body["grounding"]["grounded"] and not body["abstained"]
            assert body["citations"] == [{
                "document_id": "DAFDUK_24", "title": "Fixture DAFDUK-24",
                "version": "Fixture v1", "pages": [fact["page"]],
            }]
            assert fact["block_id"] not in response.text
            assert publication["pdf_sha256"] not in response.text

        outside = client.post("/v1/chat", json={
            "session_id": session, "input": "Tata cara DAFDUK-240?",
        })
        assert outside.json()["abstained"] and not outside.json()["citations"]
        unrelated = client.post("/v1/chat", json={
            "session_id": session, "input": "Bagaimana prosedurnya untuk KK?",
        })
        assert unrelated.json()["abstained"] and not unrelated.json()["citations"]
        assert client.post("/v1/chat", json=procedure_request).status_code == 200

        history = client.get("/v1/chat/history", headers={"X-Chat-Session": session})
        assert publication["procedure"]["text"] in history.text
        assert publication["duration"]["text"] in history.text

        approval["status"] = "Dicabut"
        assert client.post("/v1/chat", json=procedure_request).status_code == 409
        history = client.get("/v1/chat/history", headers={"X-Chat-Session": session})
        assert publication["procedure"]["text"] not in history.text
        assert publication["duration"]["text"] not in history.text

        approval.update(status="Aktif", version_id="fixture-v2", source_sha256="b" * 64)
        publication.update(version_id="fixture-v2", pdf_sha256="b" * 64, public_revision="Fixture v2")
        publication["duration"].update(text="2 hari kerja jika data siap cetak.", page=2)
        path.write_text(json.dumps(publication), encoding="utf-8")
        updated = client.post("/v1/chat", json={
            "session_id": session, "input": "Berapa lama prosesnya?", "stream": True,
        })
        events = [json.loads(line) for line in updated.text.splitlines()]
        final = events[-1]["answer"]
        assert final["response"] == publication["duration"]["text"]
        assert final["citations"][0]["version"] == "Fixture v2"
        assert final["citations"][0]["pages"] == [2]
        assert client.post("/v1/chat", json=procedure_request).status_code == 409

        publication["duration"]["page"] = 1
        path.write_text(json.dumps(publication), encoding="utf-8")
        invalid = client.post("/v1/chat", json={
            "session_id": session, "input": "Berapa lama prosesnya?",
        })
        assert invalid.json()["abstained"] and not invalid.json()["citations"]
