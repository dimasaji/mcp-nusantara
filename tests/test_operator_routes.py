"""Operator endpoints require credentials while public liveness stays open."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/v1/health/detail", None),
        ("GET", "/v1/metrics", None),
        ("GET", "/v1/developer-core", None),
        ("POST", "/v1/problem/analyze", {"user_input": "Contoh analisis"}),
        ("POST", "/v1/workflow/create", {"name": "Contoh workflow"}),
    ],
)
def test_operator_endpoint_rejects_missing_and_wrong_tokens(monkeypatch, method, path, payload):
    from app.main import app

    monkeypatch.setenv("NUSANTARA_ADMIN_TOKEN", "test-operator-credential-0123456789")
    with TestClient(app) as client:
        assert client.request(method, path, json=payload).status_code == 403
        assert client.request(
            method, path, json=payload, headers={"X-Admin-Token": "invalid"}
        ).status_code == 403


def test_operator_can_read_metrics(monkeypatch):
    from app.main import app

    monkeypatch.setenv("NUSANTARA_ADMIN_TOKEN", "test-operator-credential-0123456789")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get(
            "/v1/metrics", headers={"X-Admin-Token": "test-operator-credential-0123456789"}
        ).status_code == 200



@pytest.mark.parametrize("configured", ["short", "replace-me-with-your-real-admin-token"])
def test_operator_rejects_weak_configuration(monkeypatch, configured):
    from app.main import app

    monkeypatch.setenv("NUSANTARA_ADMIN_TOKEN", configured)
    with TestClient(app) as client:
        assert client.get("/v1/metrics", headers={"X-Admin-Token": configured}).status_code == 403
