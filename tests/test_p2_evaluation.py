"""P2: Framework evaluasi penggunaan warga (lokal, tanpa VPS/browser).

Bagian 1: Tes unit berbasis fixture (cepat, tanpa Ollama) untuk format
respons dan klasifikasi jawaban.
Bagian 2: Tes integrasi HTTP ringan (2 kasus, dengan Ollama) untuk
verifikasi endpoint dan latensi.

Catatan: gate 20/20 kritis + sitasi valid memerlukan DAFDUK-24 disetujui
untuk akses publik (belum terjadi di audit ini; BLOCKED_SOURCE).
Verifikasi browser via Playwright dan deploy VPS staging = blocker eksternal.
"""
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from test_v1_langgraph import fixture as v1_fixture

from app.api.routes import router


class _UiEvidence(BaseModel):
    document_id: str
    title: str
    chunk: str
    score: float
    pages: list[int] = Field(default_factory=list)
    block_ids: list[str] = Field(default_factory=list)
    model_config = ConfigDict(extra="forbid", strict=True)


class _UiGrounding(BaseModel):
    enabled: bool
    grounded: bool
    reason: str
    unsupported_sentences: list[str] = Field(default_factory=list)
    model_config = ConfigDict(extra="forbid", strict=True)


class _UiTrust(BaseModel):
    supports_claim: bool
    confidence: float
    risk_level: str
    requires_human: bool
    evidence_count: int
    evidence_available: bool
    model_config = ConfigDict(extra="forbid", strict=True)


class _UiPublic(BaseModel):
    session_id: str
    request_id: str | None = None
    response: str
    trust: _UiTrust
    model: str
    provider_status: str
    latency_ms: int
    grounding: _UiGrounding
    understanding: dict
    problem: dict
    evidence: list[_UiEvidence]
    timestamp: str
    model_config = ConfigDict(extra="forbid", strict=True)


app = FastAPI()
app.include_router(router)
client = TestClient(app, raise_server_exceptions=False)

SESSION = "web-12345678-1234-1234-1234-123456789012"


def _project(parts, question, session='p2-session', **extra):
    core = __import__('asyncio').run(parts[1].execute_v1(SimpleNamespace(
        user_input=question, session_id=session, model=None, stream=False,
        **extra), **parts[2]))
    return parts[3](core.payload, intent_name=core.intent_name,
                    request_id='a' * 32)


# ---------------------------------------------------------------------------
# Tes unit: format respons valid untuk berbagai jenis jawaban
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("question,answer", [
    ("Apa itu KTP-el?", "KTP-el adalah identitas penduduk."),
    ("Apa itu KTP-el?", "Identitas penduduk adalah KTP-el."),
])
def test_answer_format_valid(question, answer):
    """Jawaban substantif harus valid menurut skema Zod UI."""
    parts = v1_fixture(answer=answer)
    result = _project(parts, question)
    _UiPublic.model_validate(result)
    assert result['response'] == answer


def test_abstain_format_valid():
    """Jawaban abstain harus valid menurut skema Zod UI."""
    parts = v1_fixture(empty=True, answer='tidak ada')
    result = _project(parts, 'Siapa presiden Indonesia sekarang?')
    _UiPublic.model_validate(result)
    assert result['grounding']['grounded'] is False


def test_clarify_format_valid():
    """Proyeksi respons clarify harus valid menurut skema Zod UI."""
    payload = {
        'session_id': 'sess', 'request_id': 'a' * 32,
        'response': 'Layanan apa yang Anda maksud?',
        'trust': {'supports_claim': False, 'confidence': 0.0, 'risk_level': 'high',
                  'requires_human': True, 'evidence_count': 0, 'evidence_available': False},
        'model': 'llama3.2:1b', 'provider_status': 'local_rule', 'latency_ms': 5,
        'grounding': {'enabled': True, 'grounded': False, 'reason': 'clarify',
                      'unsupported_sentences': []},
        'understanding': {'intent': 'clarify'}, 'problem': {'goal': None},
        'evidence': [],
        'timestamp': '2026-12-07T00:00:00+00:00',
    }
    from app.api.routes import _project_v1_chat_response
    public = _project_v1_chat_response(payload, intent_name='clarify', request_id='a' * 32)
    _UiPublic.model_validate(public)
    assert public['response'] == 'Layanan apa yang Anda maksud?'


# ---------------------------------------------------------------------------
# Tes unit: gate format 20 kasus (simulasi)
# ---------------------------------------------------------------------------

def test_format_gate_20_cases():
    """Simulasi gate format: 20 respons harus valid menurut skema Zod."""
    answers = [
        "KTP-el adalah kartu identitas penduduk.",
        "3 hari kerja.",
        "Surat permohonan, KTP lama, dan KK.",
        "Menyampaikan Surat Permohonan; petugas memverifikasi data.",
        "Informasi belum tersedia.",
        "Layanan apa yang Anda maksud?",
    ]
    passed = 0
    for i in range(20):
        parts = v1_fixture(answer=answers[i % len(answers)])
        result = _project(parts, f'Pertanyaan uji {i}')
        try:
            _UiPublic.model_validate(result)
            passed += 1
        except ValidationError:
            pass
    assert passed == 20, f"Format gate: {passed}/20 valid"


# ---------------------------------------------------------------------------
# Tes integrasi HTTP ringan (2 kasus, dengan Ollama)
# ---------------------------------------------------------------------------

def test_http_endpoint_available():
    """Endpoint /v1/chat harus merespons (200 atau 503 jika provider mati)."""
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/v1/chat", json={
        "session_id": SESSION, "user_input": "Apa itu KTP-el?",
    })
    assert r.status_code in (200, 503)


def test_http_format_valid_when_200():
    """Jika HTTP 200, respons harus valid menurut skema Zod UI."""
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/v1/chat", json={
        "session_id": SESSION, "user_input": "Apa itu KTP-el?",
    })
    if r.status_code == 503:
        pytest.skip("Provider unavailable")
    assert r.status_code == 200
    _UiPublic.model_validate(r.json())


def test_http_p95_latency_sample():
    """Latensi p95 pada contoh kecil (2 panggilan)."""
    client = TestClient(app, raise_server_exceptions=False)
    latencies = []
    for _ in range(2):
        start = time.perf_counter()
        r = client.post("/v1/chat", json={
            "session_id": SESSION, "user_input": "Apa itu KTP-el?",
        })
        latencies.append((time.perf_counter() - start) * 1000)
        if r.status_code == 503:
            pytest.skip("Provider unavailable")

    latencies.sort()
    p95 = latencies[-1] if latencies else 0
    print(f"\nP2 LATENCY SAMPLE: p95={p95:.0f}ms n=2")
