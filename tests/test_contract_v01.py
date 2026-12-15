"""Contract tests per NUSANTARA-CONTRACT.md §16.

Cakupan minimal:
1. /healthz -> 200
2. /readyz -> skema valid (status, checks, request_id)
3. X-Request-ID diteruskan & dikembalikan di header respons
4. Envelope error konsisten (code, message, request_id)
5. CORS preflight dari 127.0.0.1:5180
6. Endpoint lama tetap berfungsi (smoke)
"""
from fastapi.testclient import TestClient


def _client():
    from app.main import app
    return TestClient(app)


def test_healthz_returns_200():
    """§3.1 /healthz liveness probe -> 200."""
    with _client() as c:
        r = c.get("/healthz")
    assert r.status_code == 200, f"/healthz expected 200, got {r.status_code}: {r.text}"
    body = r.json()
    assert body["status"] == "ok", f"/healthz status expected 'ok', got {body}"


def test_readyz_schema():
    """§3.1 /readyz skema valid: status in (ok,degraded,down), checks, request_id."""
    with _client() as c:
        r = c.get("/readyz")
    assert r.status_code == 200, f"/readyz expected 200, got {r.status_code}: {r.text}"
    body = r.json()
    assert body["status"] in ("ok", "degraded", "down"), f"readyz status invalid: {body}"
    assert "checks" in body, f"readyz missing checks: {body}"
    assert "request_id" in body, f"readyz missing request_id: {body}"


def test_request_id_passthrough():
    """§4 X-Request-ID dari klien diteruskan & dikembalikan di header respons."""
    with _client() as c:
        r = c.get("/healthz", headers={"X-Request-ID": "req_contract_test"})
    assert r.headers.get("X-Request-ID") == "req_contract_test", (
        f"X-Request-ID not echoed: {r.headers.get('X-Request-ID')}"
    )


def test_request_id_generated_when_missing():
    """§4 Jika klien tidak kirim X-Request-ID, backend buat req_ + UUID."""
    with _client() as c:
        r = c.get("/healthz")
    rid = r.headers.get("X-Request-ID")
    assert rid is not None, "X-Request-ID header missing"
    assert rid.startswith("req_"), f"X-Request-ID should start with 'req_', got {rid}"
    hex_part = rid[4:]
    assert len(hex_part) == 32, f"X-Request-ID hex part should be 32 chars, got {len(hex_part)}"
    int(hex_part, 16)  # raises if not hex


def test_envelope_error_consistent():
    """§4 Envelope error: {error: {code, message, request_id, details}}."""
    # /v1/chat tanpa body harus menghasilkan error dengan envelope format
    with _client() as c:
        r = c.post("/v1/chat", json={})
    assert r.status_code in (400, 422, 403), f"Expected error status, got {r.status_code}"
    body = r.json()
    assert "error" in body, f"Envelope error missing 'error' key: {body}"
    err = body["error"]
    assert "code" in err, f"Envelope error missing 'code': {err}"
    assert "message" in err, f"Envelope error missing 'message': {err}"
    assert "request_id" in err, f"Envelope error missing 'request_id': {err}"
    assert "details" in err, f"Envelope error missing 'details': {err}"


def test_cors_preflight_from_5180():
    """§6 CORS preflight dari 127.0.0.1:5180 harus diizinkan."""
    with _client() as c:
        r = c.options(
            "/readyz",
            headers={
                "Origin": "http://127.0.0.1:5180",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Request-ID, Content-Type",
            },
        )
    assert r.status_code in (200, 204), f"CORS preflight expected 200/204, got {r.status_code}"
    allow_origin = r.headers.get("Access-Control-Allow-Origin", "")
    assert "127.0.0.1:5180" in allow_origin or allow_origin == "*", (
        f"CORS Allow-Origin missing 5180: {allow_origin}"
    )
    allow_headers = r.headers.get("Access-Control-Allow-Headers", "")
    assert "X-Request-ID" in allow_headers, f"CORS Allow-Headers missing X-Request-ID: {allow_headers}"


def test_endpoint_lama_tetap_berfungsi():
    """§10 /health endpoint lama tetap berfungsi (smoke)."""
    with _client() as c:
        r = c.get("/health")
    assert r.status_code == 200, f"/health expected 200, got {r.status_code}: {r.text}"


def test_v1_status_endpoint():
    """§3.1 /v1/status detail untuk UI."""
    with _client() as c:
        r = c.get("/v1/status")
    assert r.status_code == 200, f"/v1/status expected 200, got {r.status_code}: {r.text}"
    body = r.json()
    assert "status" in body, f"/v1/status missing status: {body}"
    assert "checks" in body, f"/v1/status missing checks: {body}"
    assert "request_id" in body, f"/v1/status missing request_id: {body}"
