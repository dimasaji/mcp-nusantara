"""Smoke test for the FastAPI entry point documented in the README."""

from fastapi.testclient import TestClient


def test_backend_health():
    from app.main import app

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
