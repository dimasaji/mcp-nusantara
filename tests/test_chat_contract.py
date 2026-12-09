"""P0.1: satu kontrak permintaan dan respons untuk UI, LiA dan Hermes.

Cakupan:
- field `input` (klien lama) dan `user_input` divalidasi sebagai satu field;
  keduanya dengan nilai berbeda ditolak.
- proyeksi respons satu (_project_v1_chat_response) bersesuaikan dengan skema
  Zod UI: request ID, state jawaban, metadata sitasi, field legacy.
- respons nyata API: answer, clarify, abstain; respons 503; request ID yang
  sama (replay); respons JSON dan final NDJSON dengan kontrak yang sama.
"""
import asyncio
import json
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from test_v1_langgraph import fixture as v1_fixture

from app.api.routes import ChatRequest, router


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
    understanding: dict[str, Any]
    problem: dict[str, Any]
    evidence: list[_UiEvidence]
    timestamp: str
    model_config = ConfigDict(extra="forbid", strict=True)


def project_public(payload: dict, intent_name: str, request_id: str | None = None):
    from app.api.routes import _project_v1_chat_response

    return _project_v1_chat_response(payload, intent_name=intent_name,
                                     request_id=request_id)


def v1_execute(parts, question, session='contract-session', **extra):
    core = asyncio.run(parts[1].execute_v1(SimpleNamespace(
        user_input=question, session_id=session, model=None, stream=False, **extra), **parts[2]))
    return parts[3](core.payload, intent_name=core.intent_name)


# ---------------------------------------------------------------------------
# Validasi field permintaan
# ---------------------------------------------------------------------------

def test_chat_request_accepts_input_field_legacy():
    req = ChatRequest(session_id='web-11111111-1111-4111-8111-111111111111',
                      input='Siapa yang boleh mengajukan KTP-el?')
    assert req.user_input == 'Siapa yang boleh mengajukan KTP-el?'


def test_chat_request_accepts_user_input():
    req = ChatRequest(session_id='web-11111111-1111-4111-8111-111111111111',
                      user_input='Siapa yang boleh mengajukan KTP-el?')
    assert req.user_input == 'Siapa yang boleh mengajukan KTP-el?'


def test_chat_request_conflicting_fields_rejected():
    with pytest.raises(ValidationError):
        ChatRequest(session_id='web-11111111-1111-4111-8111-111111111111',
                    user_input='A', input='B')


def test_chat_request_message_required():
    with pytest.raises(ValidationError):
        ChatRequest(session_id='web-11111111-1111-4111-8111-111111111111')


# ---------------------------------------------------------------------------
# Proyeksi respons selaras dengan skema Zod UI
# ---------------------------------------------------------------------------

def test_projection_matches_aligned_ui_contract():
    payload = {
        'session_id': 'sess', 'request_id': 'a' * 32,
        'response': 'Jawaban.',
        'trust': {'supports_claim': True, 'confidence': 0.9, 'risk_level': 'low',
                  'requires_human': False, 'evidence_count': 1, 'evidence_available': True},
        'model': 'llama3.2:1b', 'provider_status': 'ollama', 'latency_ms': 10,
        'grounding': {'enabled': True, 'grounded': True, 'reason': 'grounded',
                      'unsupported_sentences': []},
        'understanding': {'intent': 'ask_general_info'}, 'problem': {'goal': 'g'},
        'evidence': [{'document_id': 'doc-1', 'title': 'SOP Uji', 'chunk': None,
                      'score': 0.5, 'pages': [0, 1, -1], 'block_ids': []}],
        'timestamp': '2026-12-07T00:00:00+00:00',
    }
    public = project_public(payload, 'ask_general_info', request_id='a' * 32)
    validated = _UiPublic.model_validate(public)
    assert validated is not None
    assert public['request_id'] == 'a' * 32
    assert public['grounding']['unsupported_sentences'] == []
    assert public['evidence'][0]['chunk'] == ''
    assert public['evidence'][0]['pages'] == [1]
    assert public['evidence'][0]['block_ids'] == []


def test_projection_drops_internal_fields():
    parts = v1_fixture()
    agent, services = parts[1], parts[2]
    core = asyncio.run(agent.execute_v1(SimpleNamespace(
        user_input='Apa itu KTP-el?', session_id='sess', model=None, stream=False),
        knowledge=services['knowledge'], gates=services['gates'], trust=services['trust'],
        grounding=services['grounding'], developer_core=services['developer_core'],
        run_sync=services['run_sync'], helpers=services['helpers']))
    public = project_public(core.payload, intent_name=core.intent_name)
    for forbidden in ('developer_core', 'policy', 'handoff', 'mcp', 'gate_pipeline',
                      'sop_intent_hint'):
        assert forbidden not in public


# ---------------------------------------------------------------------------
# Bentuk respons nyata: answer, clarify, abstain
# ---------------------------------------------------------------------------

def test_answer_response_contract():
    parts = v1_fixture(answer='KTP-el adalah kartu identitas penduduk.')
    result = v1_execute(parts, 'Apa itu KTP-el?')
    _UiPublic.model_validate(result)
    assert result['response'] == 'KTP-el adalah kartu identitas penduduk.'


def test_abstain_response_contract():
    parts = v1_fixture(empty=True, answer='tidak ada')
    result = v1_execute(parts, 'Tuliskan SQL berisi persyaratan penerbitan SIM')
    assert result['grounding']['grounded'] is False
    assert 'belum tersedia' in result['response']


def test_clarify_response_contract(monkeypatch):
    parts = v1_fixture()
    question = 'Biaya KTP-el?'

    def fake_service_turn(text, previous_topic='', intent=''):
        return {'uses_context': False, 'topic': '', 'query': text,
                'needs_clarification': True, 'facet': ''}

    import app.language.engine as lang_mod
    monkeypatch.setattr(lang_mod.LanguageEngine, 'service_turn',
                        staticmethod(fake_service_turn))

    def fake_facts(turn, evidence, previous=None):
        return {'topic': 'Layanan contoh', 'document_id': 'doc-1', 'title': 'Contoh',
                'fallback': 'Layanan apa yang Anda maksud?', 'clarify': True,
                'missing': False, 'unknown': False, 'score': 0.9, 'source': 'x',
                'quote': 'x', 'rewrite_quote': 'x', 'pages': []}

    import app.knowledge.grounding as grounding_mod
    monkeypatch.setattr(grounding_mod, 'service_answer_facts', fake_facts)
    result = v1_execute(parts, question)
    assert result['grounding']['grounded'] is False
    assert result['response'] == 'Layanan apa yang Anda maksud?'


# ---------------------------------------------------------------------------
# HTTP: field input, respons 503, request ID yang sama
# ---------------------------------------------------------------------------

class _FakeProvider:
    name = 'ollama'
    model = 'fixture-model'
    generation_started = False

    def __init__(self, nusantara_config=None):
        self.available = True

    async def health_check(self):
        return {'available': self.available}

    async def generate(self, request):
        return {'content': 'Jawaban dari fixture.'}

    async def close(self):
        return None


def _http_client(monkeypatch, available=True):
    import app.api.routes as routes_module
    provider = _FakeProvider()
    provider.available = available
    monkeypatch.setattr(routes_module, 'OllamaProvider', lambda *a, **k: provider)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False), provider


def test_http_input_legacy_payload_succeeds(monkeypatch):
    client, _ = _http_client(monkeypatch)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'input': 'Apa itu KTP-el?'})
    assert r.status_code == 200, r.text
    body = r.json()
    _UiPublic.model_validate(body)
    assert body['response']


def test_http_user_input_and_input_same(monkeypatch):
    client, _ = _http_client(monkeypatch)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'user_input': 'Apa itu KTP-el?',
                                      'input': 'Apa itu KTP-el?'})
    assert r.status_code == 200, r.text


def test_http_conflicting_fields_422(monkeypatch):
    client, _ = _http_client(monkeypatch)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'user_input': 'A', 'input': 'B'})
    assert r.status_code == 422, r.text


def test_http_provider_unavailable_503(monkeypatch):
    client, _ = _http_client(monkeypatch, available=False)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'user_input': 'Apa itu KTP-el?'})
    assert r.status_code == 503, r.text
    assert r.headers.get('X-Chat-Retry-Safe') == 'pre-provider'


def test_http_request_id_returned(monkeypatch):
    client, _ = _http_client(monkeypatch)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'user_input': 'Apa itu KTP-el?',
                                      'request_id': 'b' * 32})
    assert r.status_code == 200, r.text
    assert r.json()['request_id'] == 'b' * 32


def test_http_stream_ndjson_same_contract(monkeypatch):
    client, _ = _http_client(monkeypatch)
    r = client.post('/v1/chat', json={'session_id': 'web-11111111-1111-4111-8111-111111111111',
                                      'user_input': 'Apa itu KTP-el?', 'stream': True})
    assert r.status_code == 200, r.text
    assert 'application/x-ndjson' in r.headers['content-type']
    lines = [line for line in r.text.splitlines() if line.strip()]
    final_lines = [line for line in lines if '"type"' in line and '"final"' in line]
    assert final_lines
    answer = json.loads(final_lines[0])['answer']
    _UiPublic.model_validate(answer)


# ---------------------------------------------------------------------------
# Replay: request ID yang sama mengembalikan jawaban tersimpan
# ---------------------------------------------------------------------------

def test_same_request_id_replay_returns_saved_answer():
    from app.memory.engine import MemoryEngine
    from app.security.v1_knowledge import v1_session_id
    memory = MemoryEngine()
    session = v1_session_id('web-11111111-1111-4111-8111-111111111111', operator=False)
    answer = {'response': 'Jawaban tersimpan', 'evidence': []}
    memory.begin_chat(session, 'c' * 32, 'Pertanyaan')
    memory.finish_chat(session, 'c' * 32, answer=answer)
    state = memory.begin_chat(session, 'c' * 32, 'Pertanyaan')
    assert state['state'] == 'SUCCEEDED'
    assert state['answer']['response'] == 'Jawaban tersimpan'
