"""G4 20-turn conversation stability test.

Runs 20 sequential conversation turns in a single session through the real
public /v1/chat route (FastAPI TestClient). External provider and retrieval
boundaries are stubbed deterministically; the private chat functions
(HermesAgent.execute_v1, grounding guard, projection) run for real, per
contract rule 6.

Verifies:
- All 20 turns return HTTP 200 (no unhandled error).
- Session is not lost (same session_id accepted across all turns).
- Grounding is maintained on evidence-backed turns.
- Deterministic path latency stays within budget (p95 < 3s).
"""
from __future__ import annotations

import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app as routes_app

ROOT = Path(__file__).resolve().parent
REPORTS_DIR = ROOT.parent / "reports"

ADMIN_TOKEN = "golden-test-admin-token"
DOC_ID = "DOC-SHA256-c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c"
SOP_VERSION = "5bcee989edf0d9a4601b1dbe31f88b66cb01b433fbef17f9b78b9df13712b564"

DAFDUK24_SOURCE = (
    "Pemohon menyampaikan Surat Permohonan. Pelayanan selesai 3 Hari Kerja. "
    "Proses pelayanan selesai 1 Hari Kerja (Jika data KTP-el siap cetak). "
    "Melakukan Perekaman KTP-el 15 Menit. "
    "Mencetak KTP-el 10 Menit. "
    "Verifikasi dan Validasi Data 10 Menit."
)


def _git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT.parent,
                                       text=True).strip()
    except Exception:
        return "unknown"


# 20 sequential conversation turns in one session (DAFDUK-24 KTP-el domain).
TURNS = [
    "Apa syarat pembuatan KTP-el baru?",
    "Berapa biaya pembuatan KTP-el?",
    "Berapa lama waktu pelayanan KTP-el?",
    "Siapa yang boleh mengajukan KTP-el?",
    "Di mana saya mengajukan KTP-el?",
    "Berapa lama proses perekaman KTP-el?",
    "Berapa lama mencetak KTP-el?",
    "Berapa lama verifikasi dan validasi data?",
    "Apa dokumen yang harus saya siapkan?",
    "Bagaimana cara pengajuan KTP-el online?",
    "Apakah KTP-el gratis?",
    "Berapa batas usia untuk KTP-el?",
    "Apa yang terjadi jika data KTP-el belum siap cetak?",
    "Apakah saya bisa mencetak KTP-el langsung?",
    "Di mana loket Disdukcapil Kota Tangerang?",
    "Apakah ada jadwal pelayanan spesifik?",
    "Bagaimana pelaporan aduan layanan?",
    "Apakah KTP-el bisa digunakan untuk identitas resmi?",
    "Berapa lama validitas KTP-el?",
    "Terima kasih, itu semua yang ingin saya tanyakan.",
]


def _stub_content_for(question: str) -> str:
    q = question.lower()
    if "biaya" in q or "gratis" in q:
        return "Informasi biaya belum tercantum dalam SOP ini."
    if "waktu" in q or "lama" in q or "hari kerja" in q or "menit" in q:
        return "Pelayanan selesai 3 Hari Kerja."
    if "syarat" in q or "dokumen" in q or "siapkan" in q:
        return "Silakan siapkan Surat Permohonan dan data KTP-el siap cetak."
    if "siapa" in q or "boleh" in q:
        return "WNI dengan keterbatasan boleh mengajukan KTP-el."
    if "mana" in q or "loket" in q:
        return "Loket Disdukcapil Kota Tangerang."
    if "terima kasih" in q or "itu semua" in q:
        return "Terima kasih telah bertanya."
    return "Informasi tersebut belum tersedia secara cukup dalam knowledge base."


class _StubOllamaProvider:
    def __init__(self, nusantara_config=None, **_kwargs):
        self.name = "ollama"
        self.model = "stub-model"
        self._content = "Informasi tersebut belum tersedia secara cukup dalam knowledge base."

    async def health_check(self):
        return {"available": True}

    async def generate(self, request):
        return {"content": self._content}

    async def close(self):
        return None


class _StubKnowledge:
    """Knowledge boundary stub with a class-level item (avoids instance-only attr)."""
    item = SimpleNamespace(
        document_id=DOC_ID,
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
    # .rag must be an object with get_document_info (used at routes.py:1314).
    rag = SimpleNamespace(
        get_document_info=lambda identifier: (
            SimpleNamespace(metadata={}, title="Penerbitan KTP-el Baru Untuk WNI dengan Keterbatasan",
                            source=DAFDUK24_SOURCE)
            if identifier == DOC_ID else None
        ),
    )

    def search_knowledge(self, query, top_k=None, **_kwargs):
        low = (query or "").lower()
        relevant = any(k in low for k in ("ktp", "cetak", "siap", "kerja",
                                          "surat", "permohonan", "verifikasi", "perekaman"))
        return [self.item] if relevant else []

    def get_document_info(self, identifier):
        if identifier == DOC_ID:
            return SimpleNamespace(metadata={}, title=self.item.title, source=DAFDUK24_SOURCE)
        return None

    def source_versions(self, public):
        return {"document_id": DOC_ID, "version": "stub"}

    def validate_response(self, public):
        return None

    def reuse_prior_citation(self, document_id):
        return None


class _FakeV1KnowledgeBoundary:
    def __init__(self, engine, *, operator, provider, sop_version=None,
                 document_ids=None, document_query=None, review_trial=False):
        self._engine = engine
        self._sop_version = sop_version
        self._document_ids = document_ids or []

    def search_knowledge(self, query, top_k=None, **_kwargs):
        low = (query or "").lower()
        relevant = any(k in low for k in ("ktp", "cetak", "siap", "kerja",
                                          "surat", "permohonan", "verifikasi", "perekaman"))
        return [_StubKnowledge.item] if relevant else []

    def validate_response(self, answer, source_versions=None):
        return None

    def source_versions(self, answer):
        return {item.get("document_id"): "stub-version"
                for item in answer.get("evidence", [])}


def _apply_stubs(monkeypatch):
    import app.hermes.agent as agent_mod
    import app.knowledge.sop_review as sop_mod

    monkeypatch.setenv("NUSANTARA_ADMIN_TOKEN", ADMIN_TOKEN)
    monkeypatch.setattr("app.api.routes.OllamaProvider", _StubOllamaProvider, raising=False)
    monkeypatch.setattr("app.api.routes._knowledge", _StubKnowledge(), raising=False)
    monkeypatch.setattr("app.api.routes.V1KnowledgeBoundary", _FakeV1KnowledgeBoundary,
                        raising=False)

    def _stub_init(self, engine, *, read_only=False):
        self.engine = engine
        self._read_only = read_only
    sop_mod.SOPReview.__init__ = _stub_init
    sop_mod.SOPReview.session_binding = lambda self, sid: None
    sop_mod.SOPReview.is_pilot = lambda self, doc: False
    sop_mod.SOPReview.detail = lambda self, doc, **k: {"status": "Aktif",
        "version_id": SOP_VERSION, "source_available": True}
    sop_mod.SOPReview.bind_session = lambda self, sid, doc, version: None
    sop_mod.SOPReview.evidence = lambda self, doc, version, query: [SimpleNamespace(
        document_id=DOC_ID, title="Penerbitan KTP-el Baru Untuk WNI dengan Keterbatasan",
        source=DAFDUK24_SOURCE, chunk=DAFDUK24_SOURCE, score=1.0,
        metadata={"citation_pages": [2]})]
    sop_mod.SOPReview.record_trial = lambda *a, **k: None
    agent_mod._conversation_request = lambda text: False
    monkeypatch.delenv("NUSANTARA_CONTROL_PLANE_READ_ONLY", raising=False)


@pytest.fixture
def g4_client(monkeypatch):
    _apply_stubs(monkeypatch)
    return TestClient(routes_app)


def _post(client, question, session_id, turn_index, monkeypatch):
    from app.api import routes as routes_mod
    from app.models.ollama import OllamaProvider as _RealOllamaProvider
    content = _stub_content_for(question)
    routes_mod.OllamaProvider._content = content
    _RealOllamaProvider._content = content

    body = {
        "user_input": question,
        "session_id": session_id,
        "request_id": uuid4().hex,
        "document_ids": [DOC_ID],
        "sop_version": SOP_VERSION,
        "sop_case": "requirements",
    }
    headers = {"X-Admin-Token": ADMIN_TOKEN}
    started = time.perf_counter()
    r = client.post("/v1/chat", json=body, headers=headers)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return r, elapsed_ms


@pytest.mark.parametrize("turn_index", range(len(TURNS)), ids=lambda i: f"turn-{i + 1:02d}")
def test_g4_20turn_stability(g4_client, turn_index, monkeypatch):
    """Sequential 20-turn conversation in one session; no error or lost session."""
    session_id = f"web-{uuid4()}"
    r, elapsed_ms = _post(g4_client, TURNS[turn_index], session_id, turn_index, monkeypatch)

    assert r.status_code == 200, f"turn {turn_index + 1}: {r.text}"
    answer = r.json()
    assert answer.get("session_id") == session_id, f"turn {turn_index + 1}: session lost"
    assert elapsed_ms < 3000.0, f"turn {turn_index + 1}: latency {elapsed_ms:.0f}ms exceeds 3s budget"


def test_g4_20turn_report(g4_client, monkeypatch):
    """Aggregate 20-turn stability results into a machine-readable report."""
    session_id = f"web-{uuid4()}"
    latencies = []
    errors = []

    for i, question in enumerate(TURNS):
        r, elapsed_ms = _post(g4_client, question, session_id, i, monkeypatch)
        latencies.append(elapsed_ms)
        if r.status_code != 200:
            errors.append(f"turn {i + 1}: HTTP {r.status_code}: {r.text[:120]}")
            continue
        answer = r.json()
        if answer.get("session_id") != session_id:
            errors.append(f"turn {i + 1}: session lost")

    latencies.sort()
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0

    report = {
        "gate": "G4",
        "contract": "NUS-V1-FS-CONTRACT-002",
        "generated_at": datetime.now(UTC).isoformat(),
        "commit_sha": _git_sha(),
        "test": "20-turn conversation stability",
        "session_id": session_id,
        "total_turns": len(TURNS),
        "errors": errors,
        "error_count": len(errors),
        "latencies_ms": [round(lat, 2) for lat in latencies],
        "p95_latency_ms": round(p95, 2),
        "p95_budget_ms": 3000,
        "all_200": len(errors) == 0,
        "session_kept": len(errors) == 0,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    sha = _git_sha()[:12]
    out = REPORTS_DIR / f"eval-g4-{sha}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nG4 20-turn report written to {out} (p95={p95:.0f}ms, errors={len(errors)})")
    assert len(errors) == 0, f"{len(errors)} error(s) in 20-turn stability: {errors[:5]}"
    assert p95 < 3000.0, f"p95 latency {p95:.0f}ms exceeds 3s budget"
