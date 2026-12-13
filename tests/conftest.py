"""G2 golden-set harness fixtures.

Provides a deterministic HTTP-style model stub and a knowledge boundary stub
that plug into the real FastAPI /v1/chat route via TestClient. The private
chat functions (HermesAgent.execute_v1, grounding guard, projection) are NOT
patched; only the external provider and retrieval boundaries are replaced,
which is legitimate test-double usage per contract rule 6.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

import app.main  # noqa: E402  (ensures app + routes are composed)
from app.main import app as routes_app  # noqa: E402
from app.api.routes import _knowledge  # noqa: E402

ADMIN_TOKEN = os.environ.get("NUSANTARA_ADMIN_TOKEN", "golden-test-admin-token")

DAFDUK24_DOC_ID = "DOC-SHA256-c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c"
DAFDUK24_SOURCE = (
    "Pemohon menyampaikan Surat Permohonan. Pelayanan selesai 3 Hari Kerja. "
    "Proses pelayanan selesai 1 Hari Kerja (Jika data KTP-el siap cetak)."
)


class StubOllamaProvider:
    """Deterministic model stub. Returns configured content; no real Ollama."""

    def __init__(self, nusantara_config=None, **_kwargs):
        self.name = "ollama"
        self.model = "stub-model"
        self._content = "Informasi tersebut belum tersedia secara cukup dalam knowledge base."

    async def health_check(self):
        return {"available": True}

    async def generate(self, request):
        # Echo a deterministic answer driven by the test-configured content.
        return {"content": self._content}

    async def close(self):
        return None


class StubKnowledge:
    """Knowledge boundary stub returning DAFDUK-24 source text.

    Not a private chat function; only the retrieval boundary is replaced so
    CI is deterministic and does not depend on the real ingest/index pipeline.
    """

    def __init__(self):
        self.item = SimpleNamespace(
            document_id=DAFDUK24_DOC_ID,
            title="Penerbitan KTP-el Baru Untuk WNI dengan Keterbatasan",
            source=DAFDUK24_SOURCE,
            chunk=DAFDUK24_SOURCE,
            score=1.0,
            metadata={
                "citation_pages": [2],
                "source_pages": [{"page": 1, "start": 0, "end": len(DAFDUK24_SOURCE)},
                                 {"page": 2, "start": len(DAFDUK24_SOURCE) // 2,
                                  "end": len(DAFDUK24_SOURCE)}],
                "full_document_text": DAFDUK24_SOURCE,
                "docling_blocks": [],
            },
        )

    async def search_knowledge(self, query, top_k=None, **_kwargs):
        # DAFDUK-24 is relevant for KTP-el / service questions; empty otherwise.
        low = (query or "").lower()
        relevant = any(k in low for k in ("ktp", "cetak", "siap", "haris", "kerja",
                                          "surat", "permohonan", "verifikasi", "perekaman"))
        return [self.item] if relevant else []

    def rag(self):
        return self

    def get_document_info(self, identifier):
        if identifier == DAFDUK24_DOC_ID:
            return SimpleNamespace(metadata={}, title=self.item.title, source=DAFDUK24_SOURCE)
        return None

    def source_versions(self, public):
        return {"document_id": DAFDUK24_DOC_ID, "version": "stub"}

    def validate_response(self, public):
        return None

    def reuse_prior_citation(self, document_id):
        return None

    # SOPReview surface used by the operator chat path.
    @contextmanager
    def _pipeline_db(self):
        import sqlite3
        conn = sqlite3.connect(":memory:")
        try:
            yield conn
        finally:
            conn.close()

    def session_binding(self, session_id):
        return None

    def is_pilot(self, identifier):
        return False

    def detail(self, document_id):
        return {"status": "Aktif", "version_id": "5bcee989edf0d9a4601b1dbe31f88b66cb01b433fbef17f9b78b9df13712b564",
                "source_version_id": "5bcee989edf0d9a4601b1dbe31f88b66cb01b433fbef17f9b78b9df13712b564"}


@pytest.fixture
def e2e_client(monkeypatch):
    """TestClient hitting the real /v1/chat route with stubbed boundaries."""
    # Admin token for operator (document) chat path.
    monkeypatch.setenv("NUSANTARA_ADMIN_TOKEN", "golden-test-admin-token")
    # Replace provider and knowledge boundaries at the route module level.
    monkeypatch.setattr("app.api.routes.OllamaProvider", StubOllamaProvider, raising=False)
    monkeypatch.setattr("app.api.routes._knowledge", StubKnowledge(), raising=False)

    # Stub SOPReview so the operator document-chat path works without a real DB.
    from app.knowledge.sop_review import SOPReview

    def _stub_sopreview_init(self, engine, *, read_only=False):
        self.engine = engine
        self._read_only = read_only

    monkeypatch.setattr(SOPReview, '__init__', _stub_sopreview_init, raising=False)
    monkeypatch.setattr(SOPReview, 'session_binding', lambda self, sid: None, raising=False)
    monkeypatch.setattr(SOPReview, 'is_pilot', lambda self, doc: False, raising=False)
    monkeypatch.setattr(SOPReview, 'detail',
                        lambda self, doc, **k: {"status": "Aktif",
                            "version_id": "5bcee989edf0d9a4601b1dbe31f88b66cb01b433fbef17f9b78b9df13712b564",
                            "source_version_id": "5bcee989edf0d9a4601b1dbe31f88b66cb01b433fbef17f9b78b9df13712b564"},
                        raising=False)
    # Force non-conversation so retrieval runs (public path, no operator token).
    monkeypatch.setattr("app.hermes.agent._conversation_request", lambda text: False, raising=False)

    # Ensure read-only evidence mode is off so /v1/chat is registered.
    monkeypatch.delenv("NUSANTARA_CONTROL_PLANE_READ_ONLY", raising=False)

    client = TestClient(routes_app)
    yield client


@pytest.fixture
def stub_content():
    """Configurable content returned by StubOllamaProvider.generate."""
    return {}


def set_stub_content(client, content: str):
    """Set the stub provider content for the next request (test helper)."""
    from app.api import routes as routes_mod
    routes_mod.OllamaProvider._default_content = content


def chat_payload(question, session_id="golden-session", request_id="a" * 32,
                 document_ids=None, sop_version=None, sop_case=None):
    body = {
        "user_input": question,
        "session_id": session_id,
        "request_id": request_id,
    }
    if document_ids is not None:
        body["document_ids"] = document_ids
    if sop_version is not None:
        body["sop_version"] = sop_version
    if sop_case is not None:
        body["sop_case"] = sop_case
    return body
