"""Regression checks for browser payloads and public citations."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("field", "stream"), [("user_input", False), ("input", False), ("user_input", True)]
)
def test_public_chat_accepts_client_payload_and_redacts_evidence(monkeypatch, field, stream):
    from app.api import routes
    from app.main import app

    async def complete(request, *, operator):
        assert request.user_input == "Apa syarat KTP-el baru?"
        assert not operator
        return {
            "response": "Silakan lihat persyaratan layanan.",
            "evidence": [
                {"document_id": "DAFDUK-01", "pages": [2], "chunk": "Isi internal SOP"}
            ],
        }

    monkeypatch.setattr(routes, "_chat_completed", complete)
    with TestClient(app) as client:
        response = client.post(
            "/v1/chat",
            json={
                field: "Apa syarat KTP-el baru?",
                "session_id": f"web-{uuid4()}",
                "request_id": uuid4().hex,
                "stream": stream,
            },
        )

    assert response.status_code == 200
    if stream:
        import json

        event = json.loads(response.text.splitlines()[-1])
        assert event["type"] == "final"
        answer = event["answer"]
    else:
        answer = response.json()
    assert answer["evidence"] == [
        {"document_id": "DAFDUK-01", "pages": [2], "chunk": ""}
    ]
