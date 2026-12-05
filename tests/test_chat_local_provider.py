"""Check V1 chat's local provider boundary before constructing a provider."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("provider", "base_url"),
    [
        ("openrouter", "https://provider.invalid/api"),
        ("ollama", "https://remote.invalid"),
        ("ollama", "http://127.0.0.1@remote.invalid"),
    ],
)
def test_chat_rejects_nonlocal_generation_before_dispatch(monkeypatch, provider, base_url):
    from app.api import routes
    from app.main import app

    config = SimpleNamespace(llm=SimpleNamespace(provider=provider, base_url=base_url))

    def unexpected_dispatch(*args, **kwargs):
        pytest.fail("Provider or retrieval was constructed for a rejected request")

    monkeypatch.setattr(type(routes.settings), "configuration_snapshot", lambda self: (config, 0))
    monkeypatch.setattr(routes, "OllamaProvider", unexpected_dispatch)
    monkeypatch.setattr(routes, "V1KnowledgeBoundary", unexpected_dispatch)
    monkeypatch.setattr(routes, "_record_chat_result", lambda *args, **kwargs: True)

    with TestClient(app) as client:
        response = client.post(
            "/v1/chat",
            json={
                "user_input": "Apa syarat KTP dengan NIK contoh 0000000000000000?",
                "session_id": f"web-{uuid4()}",
                "request_id": uuid4().hex,
            },
        )

    assert response.status_code == 503
    assert response.json()["detail"] == "LOCAL_CHAT_PROVIDER_REQUIRED"
