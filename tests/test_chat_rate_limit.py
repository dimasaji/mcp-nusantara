"""Chat request budgets are shared across sessions from the same client."""

from collections import OrderedDict
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient


def test_chat_rate_limit_ignores_client_supplied_session_rotation(monkeypatch):
    from app.api import routes
    from app.main import app

    async def complete(request, *, operator):
        return {"response": "Contoh", "evidence": []}

    monkeypatch.setattr(routes, "_chat_completed", complete)
    monkeypatch.setattr(routes, "_rate_limit_windows", OrderedDict())
    monkeypatch.setattr(routes, "_RATE_LIMIT_MAX", 1)
    with TestClient(app) as client:
        first = client.post("/v1/chat", json={"user_input": "Halo", "session_id": f"web-{uuid4()}"})
        second = client.post("/v1/chat", json={"user_input": "Halo", "session_id": f"web-{uuid4()}"})
    assert first.status_code == 200
    assert second.status_code == 429


def test_expired_clients_are_removed_from_bounded_limiter(monkeypatch):
    from app.api import routes

    now = 100.0
    monkeypatch.setattr(routes, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(routes, "_rate_limit_windows", OrderedDict())
    monkeypatch.setattr(routes, "_RATE_LIMIT_MAX_CLIENTS", 1)

    assert routes._check_rate_limit(("client-a", False))
    assert not routes._check_rate_limit(("client-b", False))
    now += routes._RATE_LIMIT_WINDOW_S
    assert routes._check_rate_limit(("client-b", False))
    assert list(routes._rate_limit_windows) == [("client-b", False)]
