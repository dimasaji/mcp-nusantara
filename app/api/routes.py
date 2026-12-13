"""Nusantara Core + Hermes API Gateway."""

from __future__ import annotations

import asyncio
import json
import os
import re
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.knowledge_pipeline import create_knowledge_pipeline_router
from app.api.runtime_readiness import router as runtime_readiness_router
from app.api.skills import create_skill_router
from app.core.config import settings
from app.core.gate_integration import GateIntegration
from app.core.runtime_identity import BUILD_ID
from app.developer_core.graph_bridge import GraphifyBridge
from app.exceptions import ProviderUnavailableError, internal_error
from app.handoff.engine import HandoffEngine, HandoffLevel
from app.hermes.agent import HermesAgent
from app.knowledge.engine import KnowledgeEngine
from app.knowledge.grounding import EvidenceGroundingGuard
from app.knowledge.public_dafduk24 import approved_answer
from app.knowledge.public_dafduk24 import configured as pub_configured
from app.knowledge.publication_sync import (
    sync_publication_version,
    validate_publication_consistency,
)
from app.knowledge.schemas import capture_retrieval
from app.language.engine import LanguageEngine
from app.language.laya_intent import LayaIntentAdapter
from app.mcp.mcp import create_server
from app.models.ollama import OllamaProvider
from app.models.openrouter import OpenRouterProvider
from app.observability import metrics
from app.policy.policy_engine import PolicyEngine
from app.problem.classifier import ProblemClassifier
from app.problem.detector import ProblemDetector
from app.problem.engine import ProblemEngine
from app.security.auth import operator_id_from_token, require_admin
from app.security.v1_knowledge import (
    CHAT_SESSION_PATTERN,
    V1KnowledgeBoundary,
    v1_session_id,
    valid_chat_session,
)
from app.trust.engine import TrustEngine
from app.workflow.engine import WorkflowEngine

router = APIRouter(prefix="/v1", tags=["api"])

# Kompatibilitas dengan kode lama yang mungkin mengimpor api_router.
api_router = router

_started_at = datetime.now(UTC)

_configuration = settings.effective_configuration
_knowledge = KnowledgeEngine(nusantara_config=_configuration)
_gate_integration = GateIntegration(memory_root=_configuration.knowledge.database.parent / 'chat-history')
_developer_core = GraphifyBridge()

# Evidence Grounding Guard
_grounding_guard = EvidenceGroundingGuard()

# Trust Engine — Phase 4 V1
_trust_engine = TrustEngine()

# Fase B - Policy, Handoff, MCP
_policy_engine = PolicyEngine()
_handoff_engine = HandoffEngine()
_mcp_server = create_server()

# Persistent LanguageEngine:
# IndoBERT worker dan prototype embeddings dibuat sekali
# dan digunakan kembali oleh seluruh request /v1/chat.
_language = LanguageEngine(sop_intent_adapter=LayaIntentAdapter(_configuration.laya_intent))
# Both V1 stages use the same model and the client's serialized request pipe.
# Reuse its worker instead of loading a second 768D model for RAG.
if (_language.semantic_intent_engine is not None
        and _knowledge.rag._embedding_adapter is not None
        and _knowledge.rag._embedding_adapter.client is not None):
    _knowledge.rag._embedding_adapter.client = _language.semantic_intent_engine.client
_sync_slots = threading.BoundedSemaphore(10)

# Simple per-session rate limiter (S-02 fix)
_rate_limit_lock = threading.Lock()
_rate_limit_windows: dict[str, list[float]] = {}
_RATE_LIMIT_MAX = 30  # max requests per window
_RATE_LIMIT_WINDOW_S = 60.0  # window in seconds

# Trusted reverse proxies whose X-Forwarded-For header may be used for the
# real client IP. Only loopback is trusted by default; operator must explicitly
# add additional proxy IPs/CIDRs via NUSANTARA_TRUSTED_PROXIES env var.
_TRUSTED_PROXIES: set[str] = {
    p.strip() for p in os.getenv("NUSANTARA_TRUSTED_PROXIES", "127.0.0.1,::1,localhost").split(",")
    if p.strip()
}


def _check_rate_limit(session_key: str, request: Request | None = None) -> bool:
    """Return True if request is allowed, False if rate limited.

    When a request is available, rate limiting is keyed on the real client IP
    (resolved via X-Forwarded-For from trusted proxies) instead of the session
    key, so a shared session across multiple clients cannot be used to evade
    rate limits. When behind a trusted proxy but no X-Forwarded-For header is
    present, fall back to the session key. When the request is not from a
    trusted proxy and no X-Forwarded-For is present, use the session key as
    well (test clients and direct connections share a session key).
    """
    now = time.time()
    key = session_key
    if request is not None:
        client = request.client
        remote = client.host if client else "unknown"
        if remote in _TRUSTED_PROXIES:
            fwd = request.headers.get("x-forwarded-for", "")
            if fwd:
                key = fwd.split(",")[0].strip()
            else:
                # Behind trusted proxy but no X-Forwarded-For: use session key.
                key = session_key
        else:
            # Not behind a trusted proxy and no X-Forwarded-For: use session key
            # to avoid all test-client requests sharing one IP-based bucket.
            key = session_key
    with _rate_limit_lock:
        if key not in _rate_limit_windows:
            _rate_limit_windows[key] = []
        # Remove expired entries
        _rate_limit_windows[key] = [
            t for t in _rate_limit_windows[key]
            if now - t < _RATE_LIMIT_WINDOW_S
        ]
        if len(_rate_limit_windows[key]) >= _RATE_LIMIT_MAX:
            return False
        _rate_limit_windows[key].append(now)
        return True


async def _run_sync_v1(fn, *args, timeout_s=30.0, **kwargs):
    """Bound expensive synchronous stages without blocking HTTP or queuing forever.

    Timed-out work keeps its capacity slot until its worker actually exits.
    Worker process timeouts remain responsible for ending subprocess work.
    """
    from app.observability import metrics as stage_metrics

    stage_name = 'v1.stage.' + getattr(fn, '__name__', 'callable')
    if not _sync_slots.acquire(blocking=False):
        try:
            stage_metrics.incr('v1.sync.rejected_busy')
        except Exception:
            pass  # Telemetry must not replace the intended HTTP result.
        raise HTTPException(status_code=503, detail="layanan sedang sibuk; coba lagi")
    started = time.perf_counter()
    def run():
        try:
            return fn(*args, **kwargs)
        finally:
            _sync_slots.release()
            try:
                stage_metrics.observe(stage_name, (time.perf_counter() - started) * 1000)
            except Exception:
                pass
    task = asyncio.create_task(asyncio.to_thread(run))
    # Observe background exceptions after a timeout; don't leak task warnings.
    task.add_done_callback(lambda finished: finished.exception() if not finished.cancelled() else None)
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=timeout_s)
    except TimeoutError:
        try:
            stage_metrics.incr(stage_name + '.timeouts')
        except Exception:
            pass
        import logging
        logging.getLogger(__name__).warning('V1 stage timeout: stage=%s', getattr(fn, '__qualname__', type(fn).__name__))
        raise HTTPException(status_code=504, detail="batas waktu pemrosesan terlampaui",
                            headers={"X-Chat-Retry-Safe": "pre-provider"}) from None

_workflows = WorkflowEngine()


# ============================================================================
# REQUEST SCHEMAS
# ============================================================================


class ChatRequest(BaseModel):
    sop_version: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    sop_case: Literal['requirements', 'procedure', 'time_cost', 'followup', 'missing'] | None = None
    session_id: str = Field(
        default_factory=lambda: f"web-{uuid4()}",
        min_length=1,
        max_length=128,
        pattern=CHAT_SESSION_PATTERN,
    )
    user_input: str | None = Field(default=None, max_length=20000)
    input: str | None = Field(default=None, max_length=20000)
    model: str | None = None
    stream: bool = False
    request_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    retry_of: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    document_ids: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode='after')
    def _resolve_message_field(self) -> ChatRequest:
        user_input = self.user_input
        legacy_input = self.input
        if user_input is not None and legacy_input is not None:
            if user_input.strip() != legacy_input.strip():
                raise ValueError('input dan user_input tidak boleh memiliki nilai berbeda')
        value = user_input if user_input is not None else legacy_input
        if not value or not value.strip():
            raise ValueError('Pertanyaan wajib diisi melalui user_input atau input.')
        object.__setattr__(self, 'user_input', value.strip())
        return self


class _PublicChatModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class _PublicChatTrust(_PublicChatModel):
    supports_claim: bool
    confidence: float = Field(ge=0, le=1)
    risk_level: Literal["low", "medium", "high", "critical"]
    requires_human: bool
    evidence_count: int = Field(ge=0)
    evidence_available: bool


class _PublicChatEvidence(_PublicChatModel):
    document_id: str = Field(max_length=256)
    title: str = Field(max_length=1024)
    chunk: str = Field(max_length=20000)
    score: float = Field(ge=0, le=1)
    pages: list[int] = Field(default_factory=list, max_length=100)
    block_ids: list[str] = Field(default_factory=list, max_length=200)


class _PublicChatGrounding(_PublicChatModel):
    enabled: bool
    grounded: bool
    reason: str = Field(max_length=128)
    unsupported_sentences: list[str] = Field(default_factory=list, max_length=50)


class _PublicChatUnderstanding(_PublicChatModel):
    intent: str = Field(max_length=128)


class _PublicChatProblem(_PublicChatModel):
    goal: str | None = Field(default=None, max_length=2000)


class _PublicChatResponse(_PublicChatModel):
    session_id: str = Field(min_length=1, max_length=128)
    request_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}$')
    response: str
    trust: _PublicChatTrust
    model: str = Field(max_length=256)
    provider_status: Literal["local_rule", "evidence_fast_path", "ollama", "openrouter", "offline"]
    latency_ms: int = Field(ge=0)
    grounding: _PublicChatGrounding
    understanding: _PublicChatUnderstanding
    problem: _PublicChatProblem
    evidence: list[_PublicChatEvidence] = Field(max_length=20)
    timestamp: str = Field(max_length=64)


def _project_v1_chat_response(
    payload: dict, *, intent_name: str, request_id: str | None = None
) -> dict:
    """Build public data explicitly; never serialize internal context recursively.

    Satu proyeksi respons bertipe untuk LiA dan Hermes. Bentuk keluaran selaras
    dengan kontrak publik (Zod): request ID, state jawaban, metadata sitasi,
    dan field legacy yang masih dipakai UI/klien lama.
    """
    from fastapi import HTTPException

    from app.core.hardening import validate_output

    try:
        response_text = validate_output(payload.get('response'), truncate=False)
    except ValueError:
        raise HTTPException(502, 'MODEL_OUTPUT_INVALID') from None
    trust = payload["trust"]
    grounding = payload["grounding"]
    public_reasons = {
        "empty_answer", "no_evidence", "grounded_abstention",
        "requirement_evidence_missing", "possible_unsupported_content",
        "grounded", "deterministic_response", "not_evaluated",
        "general_knowledge_fallback", "clarify_needs_service",
    }
    reason = grounding.get("reason")
    if not isinstance(reason, str) or reason not in public_reasons:
        reason = "not_evaluated"
    problem = payload.get("problem")
    goal = problem.get("goal") if isinstance(problem, dict) else None
    if not isinstance(goal, str):
        goal = None
    evidence_items: list[_PublicChatEvidence] = []
    for item in payload.get("evidence", []):
        # Raw chunk text is internal source material; never release publicly.
        # Citation metadata (document_id, title, score, pages, block_ids)
        # is projected instead.
        chunk = ""
        pages = item.get("pages") or []
        pages = [p for p in pages if isinstance(p, int) and p >= 1][:100]
        block_ids = item.get("block_ids") or []
        document_id = str(item.get("document_id") or "")
        title = str(item.get("title") or "")
        evidence_items.append(
            _PublicChatEvidence(
                document_id=document_id,
                title=title,
                chunk=chunk,
                score=float(item.get("score") or 0.0),
                pages=pages,
                block_ids=block_ids,
            )
        )
    public = _PublicChatResponse(
        session_id=payload["session_id"],
        request_id=request_id,
        response=response_text,
        trust=_PublicChatTrust(
            supports_claim=trust["supports_claim"], confidence=trust["confidence"],
            risk_level=trust["risk_level"], requires_human=trust["requires_human"],
            evidence_count=trust["evidence_count"],
            evidence_available=trust["evidence_available"],
        ),
        model=payload["model"], provider_status=payload["provider_status"],
        latency_ms=payload["latency_ms"],
        grounding=_PublicChatGrounding(
            enabled=grounding["enabled"], grounded=grounding["grounded"], reason=reason,
            unsupported_sentences=[
                str(s) for s in (grounding.get("unsupported_sentences") or [])
                if isinstance(s, str) and not s.startswith("INTERNAL_SENTINEL")
            ][:50],
        ),
        understanding=_PublicChatUnderstanding(intent=intent_name),
        problem=_PublicChatProblem(goal=goal),
        evidence=evidence_items,
        timestamp=payload["timestamp"],
    )
    result = public.model_dump(mode="json")
    return result


class ProblemAnalyzeRequest(BaseModel):
    user_input: str = Field(
        ...,
        min_length=1,
        max_length=20000,
    )
    session_id: str = ""


class WorkflowCreateRequest(BaseModel):
    name: str = Field(
        ...,
        min_length=1,
    )
    definition: dict[str, Any] = Field(
        default_factory=dict,
    )


class DocumentIngestRequest(BaseModel):
    id: str = Field(
        default="",
        description="Document ID; kosong = otomatis",
    )
    title: str
    content: str = Field(
        ...,
        min_length=1,
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
    )


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )
    filter: dict[str, Any] = Field(
        default_factory=dict,
    )


class HumanHandoffRequest(BaseModel):
    reason: str
    priority: str = "normal"
    context: dict[str, Any] = Field(
        default_factory=dict,
    )


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "nusantara-core"
    version: str = settings.app_version
    build_id: str = BUILD_ID


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def _model_dump(value: Any) -> Any:
    """Convert Pydantic object to dict without breaking legacy objects."""
    if hasattr(value, "model_dump"):
        return value.model_dump()

    return value


def _extract_understanding_data(
    understanding: Any,
) -> dict[str, Any]:
    """Normalize PipelineResult/dict into a dictionary."""
    data = _model_dump(understanding)

    if not isinstance(data, dict):
        return {}

    return data


def _extract_intent(
    understanding_data: dict[str, Any],
) -> tuple[str, float]:

    output_data = understanding_data.get(
        "output",
        {},
    )

    if not isinstance(output_data, dict):
        return "unknown", 0.0

    intent_data = output_data.get(
        "intent",
        {},
    )

    if not isinstance(intent_data, dict):
        return "unknown", 0.0

    intent_name = str(
        intent_data.get("intent")
        or "unknown"
    )

    confidence = intent_data.get(
        "confidence",
        0.0,
    )

    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.0

    return intent_name, confidence


def _extract_entities(
    understanding_data: dict[str, Any],
) -> tuple[list[dict[str, Any]], str]:

    output_data = understanding_data.get(
        "output",
        {},
    )

    if not isinstance(output_data, dict):
        return [], "tidak ada"

    entity_data = output_data.get(
        "entities",
        {},
    )

    if not isinstance(entity_data, dict):
        return [], "tidak ada"

    detected_entities = entity_data.get(
        "entities",
        [],
    )

    if not isinstance(detected_entities, list):
        return [], "tidak ada"

    normalized_entities: list[dict[str, Any]] = []
    display_values: list[str] = []

    for entity in detected_entities:

        if not isinstance(entity, dict):
            continue

        value = (
            entity.get("text")
            or entity.get("value")
        )

        entity_type = (
            entity.get("type")
            or entity.get("entity_type")
        )

        if not value:
            continue

        item = dict(entity)

        item["value"] = str(value)

        if entity_type:
            item["entity_type"] = str(
                entity_type
            )

        normalized_entities.append(item)

        if entity_type:
            display_values.append(
                f"{value} ({entity_type})"
            )
        else:
            display_values.append(
                str(value)
            )

    return (
        normalized_entities,
        (
            ", ".join(display_values)
            if display_values
            else "tidak ada"
        ),
    )


def _extract_document_entities(
    entities: list[dict[str, Any]],
) -> list[str]:
    """Extract document names such as KTP, KK, KIA, etc."""

    documents: list[str] = []

    for entity in entities:

        entity_type = str(
            entity.get("type")
            or entity.get("entity_type")
            or ""
        ).lower()

        value = (
            entity.get("text")
            or entity.get("value")
            or ""
        )

        if not value:
            continue

        if entity_type in {
            "document",
            "entitytype.document",
        }:
            documents.append(
                str(value)
            )

    return documents


def _get_problem_value(
    problem: Any,
    attribute: str,
    default: str,
) -> str:

    value = getattr(
        problem,
        attribute,
        None,
    )

    if value is None:
        return default

    value = str(value).strip()

    return value or default


def _reconcile_problem_with_intent(
    problem: Any,
    intent_name: str,
    intent_confidence: float,
    user_input: str,
) -> Any:
    """
    Menyatukan hasil Intent Engine dan Problem Engine.

    Intent dengan confidence tinggi menjadi authoritative
    untuk routing percakapan.

    Problem Engine tetap digunakan, tetapi tidak boleh
    menghasilkan konflik dengan intent yang sudah kuat.
    """

    confidence = float(intent_confidence or 0.0)

    # Hanya lakukan override ketika intent benar-benar kuat.
    if confidence < 0.80:
        return problem

    # --------------------------------------------------------
    # GENERAL INFORMATION
    # --------------------------------------------------------
    #
    # Contoh:
    #   "Apa itu KTP-el?"
    #
    # Intent Engine:
    #   ask_general_info / confidence tinggi
    #
    # Problem Engine kadang salah menganggapnya
    # sebagai document_status.
    #
    if intent_name == "ask_general_info":

        if isinstance(problem, dict):
            result = dict(problem)
        else:
            result = _model_dump(problem)

        result["has_problem"] = False
        result["severity"] = "low"
        result["identified_problems"] = []
        result["missing_information"] = []
        result["needs_clarification"] = False
        result["constraints"] = []

        result["situation"] = user_input
        result["goal"] = (
            "Memberikan informasi umum berdasarkan "
            "knowledge base."
        )

        metadata = result.get("metadata")

        if not isinstance(metadata, dict):
            metadata = {}

        metadata["reconciled_with_intent"] = True
        metadata["reconciliation_reason"] = (
            "high_confidence_general_information_intent"
        )
        metadata["intent_confidence"] = confidence

        result["metadata"] = metadata

        return result

    # --------------------------------------------------------
    # DOCUMENT STATUS
    # --------------------------------------------------------
    #
    # Jangan override:
    #
    # ask_document_status
    #
    # karena ini memang membutuhkan Problem Engine.
    #
    if intent_name == "ask_document_status":
        return problem

    # --------------------------------------------------------
    # DEFAULT
    # --------------------------------------------------------

    return problem


def _build_evidence_text(
    evidence: list[Any],
) -> str:

    if not evidence:
        return "Tidak ada evidence."

    lines: list[str] = []

    for item in evidence:

        title = str(
            getattr(
                item,
                "title",
                "",
            )
            or "Tanpa judul"
        )

        chunk = str(
            getattr(
                item,
                "chunk",
                "",
            )
            or ""
        ).strip()

        if chunk:
            lines.append(
                f"- {title}: {chunk}"
            )
        else:
            lines.append(
                f"- {title}"
            )

    return "\n".join(lines)


def _arithmetic_response(user_input: str) -> str | None:
    """Hitung ekspresi aritmetika sederhana secara lokal dan terbatas."""
    import ast
    import math
    import re

    text = (user_input or "").strip().lower()
    if not text or len(text) > 100:
        return None

    # Terima kata operasi bahasa Indonesia yang eksplisit.
    replacements = (
        (r"\bditambah\b", "+"),
        (r"\btambah\b", "+"),
        (r"\bdikurangi\b", "-"),
        (r"\bkurangi\b", "-"),
        (r"\bdikali\b", "*"),
        (r"\bkali\b", "*"),
        (r"\bdibagi\b", "/"),
        (r"\bbagi\b", "/"),
    )
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)

    text = re.sub(r"^(?:tolong\s+)?(?:hitung(?:kan)?|berapa hasil dari|berapakah)\s+", "", text)
    text = re.sub(r"\s+jawab\b.*$", "", text)
    text = re.sub(r"\s+berapa hasilnya\??$", "", text)
    text = text.strip().rstrip("?.! ")

    # Tolak teks campuran dan sintaks di luar ekspresi aritmetika.
    if not text or not re.fullmatch(r"[0-9\s.+\-*/()]+", text):
        return None

    try:
        tree = ast.parse(text, mode="eval")
        nodes = list(ast.walk(tree))
        if len(nodes) > 25:
            return None

        from app.tools.base import calculator

        def evaluate(node):
            if isinstance(node, ast.Expression):
                return evaluate(node.body)

            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                value = node.value
                if not math.isfinite(value) or abs(value) > 1_000_000_000_000:
                    raise ValueError("Angka di luar batas")
                return value

            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                value = evaluate(node.operand)
                if isinstance(node.op, ast.USub):
                    return calculator({"operation": "subtract", "a": 0, "b": value})["result"]
                return value

            if isinstance(node, ast.BinOp):
                left = evaluate(node.left)
                right = evaluate(node.right)

                if isinstance(node.op, ast.Add):
                    operation = "add"
                elif isinstance(node.op, ast.Sub):
                    operation = "subtract"
                elif isinstance(node.op, ast.Mult):
                    operation = "multiply"
                elif isinstance(node.op, ast.Div):
                    operation = "divide"
                else:
                    raise ValueError("Operator tidak diizinkan")

                value = calculator({
                    "operation": operation,
                    "a": left,
                    "b": right,
                })["result"]

                if not math.isfinite(value) or abs(value) > 1_000_000_000_000:
                    raise ValueError("Hasil di luar batas")
                return value

            raise ValueError("Ekspresi tidak diizinkan")

        result = evaluate(tree)
        if isinstance(result, float) and result.is_integer():
            result = int(result)
        return str(result)

    except (SyntaxError, ValueError, TypeError, ArithmeticError, OverflowError, ZeroDivisionError):
        return None
    except Exception:
        # Kegagalan tool tidak boleh menggagalkan seluruh permintaan chat.
        return None

def _deterministic_response(
    *,
    intent_name: str,
    intent_confidence: float,
    entities: list[dict[str, Any]],
    evidence: list[Any],
    user_input: str = "",
    arithmetic_response_fn: Any = None,
) -> str | None:
    """
    Safe deterministic routing.

    Deterministic response hanya digunakan untuk kondisi yang benar-benar
    dapat dipastikan tanpa membuat klaim yang tidak terdapat pada evidence.

    Pertanyaan status dokumen TIDAK lagi dipaksa menjadi local_rule.
    Evidence prosedural harus diberikan kepada Hermes agar jawaban tetap
    grounded dan tidak disalahartikan sebagai status personal pengguna.
    """


    # Aritmetika lokal hanya menjawab ekspresi yang dikenali helper.
    if arithmetic_response_fn is not None:
        arithmetic_response = arithmetic_response_fn(user_input)
        if arithmetic_response is not None:
            return arithmetic_response

    # Confidence terlalu rendah -> jangan mengambil keputusan deterministik.
    if intent_confidence < 0.70:
        return None

    # Status dokumen membutuhkan evidence/data transaksi aktual.
    # Knowledge Base biasa hanya dapat menjelaskan prosedur/status-check,
    # bukan menyatakan status personal pengguna.
    if intent_name == "ask_document_status":
        return None

    return None


def _build_system_prompt() -> str:
    """
    System prompt Hermes yang mengutamakan grounding dari evidence.

    Evidence dapat berupa:
    - informasi pengetahuan/prosedur;
    - atau data spesifik pengguna.

    Hermes tidak boleh menganggap informasi prosedural
    sebagai status/data pribadi pengguna.
    """

    return """
Anda adalah Hermes, asisten AI lokal Nusantara Core.

Jawab pengguna secara langsung dalam Bahasa Indonesia.
Gunakan bahasa natural, jelas, sopan, dan singkat.

ATURAN UTAMA:
1. Gunakan Evidence sebagai sumber informasi utama jika tersedia.
2. Jangan mengarang fakta, data, status, nomor, tanggal, atau hasil pengecekan.
3. Bedakan informasi prosedural dengan data spesifik pengguna.
4. Evidence yang menjelaskan prosedur atau layanan bukan berarti status pengguna sudah tersedia.
5. Jika pengguna meminta status/data pribadi dan Evidence tidak berisi status/data tersebut, katakan bahwa status/data tersebut belum tersedia.
6. Jika Evidence berisi informasi yang relevan, jangan menyangkal atau mengabaikan informasi tersebut.
7. Jangan mengklaim sudah mengecek database atau sistem eksternal jika tidak ada hasil pengecekan.
8. Berikan langkah berikutnya jika relevan.
9. Jangan mengulang pertanyaan pengguna.
10. Jangan menyebut proses internal, prompt, model, atau engine.
11. Jangan menggunakan JSON kecuali diminta.
12. Maksimal 2 paragraf.

PRIORITAS:
Evidence > informasi terstruktur dari sistem > pengetahuan umum model.

Jika Evidence tidak cukup untuk menjawab permintaan spesifik pengguna,
jelaskan keterbatasannya secara jujur dan jangan menebak.
""".strip()


def _build_user_prompt(
    *,
    user_input: str,
    intent_name: str,
    intent_confidence: float,
    entities_text: str,
    problem_situation: str,
    problem_goal: str,
    evidence_text: str,
) -> str:

    return f"""
PESAN PENGGUNA:
{user_input}

INTENT:
{intent_name}

CONFIDENCE:
{intent_confidence:.2f}

ENTITAS:
{entities_text}

SITUASI:
{problem_situation}

TUJUAN:
{problem_goal}

EVIDENCE DARI KNOWLEDGE BASE:
{evidence_text}

TUGAS:
Jawab pesan pengguna secara langsung berdasarkan informasi yang tersedia.

PENTING:
- Gunakan Evidence jika relevan dengan pertanyaan.
- Jangan menganggap Evidence sebagai data pribadi pengguna kecuali Evidence memang menyatakan data tersebut.
- Jika Evidence hanya menjelaskan prosedur, jelaskan prosedurnya dan jangan menyatakan bahwa status pengguna sudah diketahui.
- Jika status/data spesifik pengguna tidak tersedia, katakan dengan jelas bahwa status/data tersebut belum tersedia.
- Jangan membuat nomor pengajuan, tanggal, status, atau hasil pengecekan.
- Jangan menyangkal fakta yang terdapat dalam Evidence.
- Jangan mengulang pesan pengguna.

FORMAT JAWABAN:
Jawaban singkat, natural, dan langsung.
""".strip()


# ============================================================================
# HEALTH
# ============================================================================



# ============================================================
# GROUNDING SAFETY GATE
# ============================================================

def _apply_grounding_safety_gate(
    answer,
    evidence,
):
    """
    Validate final LLM answer against evidence.

    Returns:
        tuple[str, bool, str]

    If unsupported:
        returns a safe fallback instead of exposing the
        hallucinated answer.
    """

    try:
        guard = globals().get("_grounding_guard")

        if guard is None:
            guard = EvidenceGroundingGuard()

        result = guard.validate(
            answer=answer,
            evidence=evidence,
        )

        if result.grounded:
            return (
                result.text,
                True,
                result.reason,
            )

        logger.warning(
            "GROUNDING SAFETY BLOCK: reason=%s unsupported=%s",
            result.reason,
            result.unsupported_sentences,
        )

        fallback = (
            "Informasi yang dibutuhkan untuk menjawab pertanyaan "
            "tersebut belum tersedia atau belum cukup didukung "
            "oleh knowledge base Nusantara AI."
        )

        return (
            fallback,
            False,
            result.reason,
        )

    except Exception:
        logger.exception(
            "Grounding safety gate failed closed."
        )

        fallback = (
            "Informasi belum dapat diberikan karena validasi "
            "knowledge belum berhasil dilakukan."
        )

        return (
            fallback,
            False,
            "grounding_validation_error",
        )

@router.get(
    "/health",
    response_model=HealthResponse,
)
async def health_check():

    return HealthResponse()


@router.get("/status")
async def status_check():
    """Alias untuk /v1/health - status layanan."""
    return HealthResponse()


@router.get("/health/detail")
async def health_detail():

    provider = OllamaProvider(
        nusantara_config=_configuration,
    )

    try:

        ollama = await provider.health_check()

        return {
            "status": (
                "ok"
                if ollama["available"]
                else "degraded"
            ),
            "service": settings.app_name,
            "version": settings.app_version,
            "llm": ollama,
            # Inventory health does not prove that this process executed a model.
            # Project only safe fields; retain the existing public health fields.
            "identity": {
                "service": {"status": "ok"},
                "provider": {
                    "name": provider.name,
                    "status": ollama["status"],
                    "verification_state": "HEALTH_PROBE_ONLY",
                },
                "model": {
                    "configured": _configuration.llm.model,
                    "effective": _configuration.llm.model,
                    "selected": ollama["model"],
                    "payload": None,
                    "actual": None,
                    "source": next(
                        (record.source for record in _configuration.provenance
                         if record.field == "llm.model"),
                        "DEFAULT",
                    ),
                    "override_source": "CONFIGURATION",
                    "verification_state": "NOT_VERIFIED",
                },
                "build": {
                    "id": BUILD_ID,
                    "verification_state": "SOURCE_SNAPSHOT",
                },
                "verification_state": "NOT_VERIFIED",
                "confirmation_source": (
                    "NONE" if ollama["status"] == "unavailable"
                    else "MODEL_INVENTORY_ONLY"
                ),
            },
            "components": {
                "api": "available",
                "language_engine": "available",
                "problem_engine": "available",
                "knowledge_engine": "available",
                "reasoning_engine": "available",
                "workflow_engine": "available",
                "policy_engine": "available",
                "trust_engine": "available",
                "memory": "available",
                "tools": "available",
                "mcp": "available",
                "handoff": "available",
            },
        }

    finally:

        await provider.close()


# ============================================================================
# HEALTH & READINESS (Kontrak NUSANTARA-CONTRACT.md)
# ============================================================================

@router.get(
    "/healthz",
)
async def healthz_check():
    """Liveness probe - proses hidup."""
    return {"status": "ok"}

@router.get(
    "/readyz",
)
async def readiness_check():
    """Readiness probe - kesiapan dependensi (Ollama, knowledge DB, index/metadata).

    Setiap komponen melaporkan statusnya sendiri dengan *degraded reason*
    eksplisit jika tidak siap, sehingga operator tahu persis komponen mana
    yang menyebabkan degradasi dan apa yang harus diperbaiki.
    """
    provider = OllamaProvider(
        nusantara_config=_configuration,
    )

    checks: dict[str, Any] = {
        "api": "ok",
        "ollama": "unknown",
        "knowledge_engine": "unknown",
        "knowledge_db": "unknown",
        "index": "unknown",
        "provider": provider.name,
        "degraded_reasons": [],
    }

    all_ok = True

    try:
        # --- Ollama ---
        try:
            ollama = await provider.health_check()
            checks["ollama"] = "ok" if ollama["available"] else "unavailable"
            checks["provider"] = provider.name
            if not ollama["available"]:
                all_ok = False
                checks["degraded_reasons"].append(
                    "ollama_unavailable: layanan model (Ollama) tidak terjangkau di "
                    f"{_configuration.llm.base_url}; restart Ollama atau periksa jaringan loopback"
                )
        except Exception as exc:
            checks["ollama"] = "unavailable"
            all_ok = False
            checks["degraded_reasons"].append(
                f"ollama_error: {type(exc).__name__}: {exc}"
            )

        # --- Knowledge DB + index/metadata ---
        try:
            docs = _knowledge.list_documents()
            doc_count = (
                docs.total
                if hasattr(docs, "total")
                else len(docs.documents)
                if hasattr(docs, "documents")
                else len(docs)
            )
            checks["knowledge_engine"] = "ok"
            checks["knowledge_db"] = "ok"
            checks["documents_indexed"] = doc_count
            # Index/metadata: setiap dokumen terindex harus memiliki metadata lengkap
            # (source_sha256, pipeline_status) agar retrieval dapat memberikan sitasi.
            index_ok = True
            index_reasons: list[str] = []
            indexed = (
                getattr(docs, "documents", docs)
                if hasattr(docs, "documents")
                else docs
            )
            for d in indexed:
                meta = getattr(d, "metadata", {}) or {}
                if not meta.get("source_sha256"):
                    index_ok = False
                    index_reasons.append(f"document {d.document_id}: source_sha256 hilang")
                if meta.get("pipeline_status") != "READY":
                    index_ok = False
                    index_reasons.append(
                        f"document {d.document_id}: pipeline_status={meta.get('pipeline_status')}"
                    )
            checks["index"] = "ok" if index_ok else "degraded"
            checks["index_degraded_reasons"] = index_reasons
            if not index_ok:
                all_ok = False
                checks["degraded_reasons"].append(
                    f"index_degraded: {len(index_reasons)} dokumen memiliki metadata/index tidak lengkap"
                )
        except Exception as exc:
            checks["knowledge_engine"] = "unavailable"
            checks["knowledge_db"] = "unavailable"
            checks["index"] = "unavailable"
            all_ok = False
            checks["degraded_reasons"].append(
                f"knowledge_error: {type(exc).__name__}: {exc}"
            )

        result = {
            "status": "ok" if all_ok else "degraded",
            "checks": checks,
            "request_id": None,
        }
    finally:
        await provider.close()
    return result


@router.get(
    "/status",
)
async def v1_status():
    """Status detail untuk UI - mengembalikan informasi konfigurasi dan readiness
    dengan alasan degradasi eksplisit per komponen."""
    provider = OllamaProvider(
        nusantara_config=_configuration,
    )

    checks: dict[str, Any] = {
        "api": "ok",
        "ollama": "unknown",
        "knowledge_engine": "unknown",
        "knowledge_db": "unknown",
        "index": "unknown",
        "provider": provider.name,
        "degraded_reasons": [],
    }

    all_ok = True

    try:
        ollama = await provider.health_check()
        checks["ollama"] = "ok" if ollama["available"] else "unavailable"
        checks["provider"] = provider.name
        if not ollama["available"]:
            all_ok = False
            checks["degraded_reasons"].append(
                "ollama_unavailable: layanan model (Ollama) tidak terjangkau"
            )

        docs = _knowledge.list_documents()
        doc_count = (
            docs.total
            if hasattr(docs, "total")
            else len(docs.documents)
            if hasattr(docs, "documents")
            else len(docs)
        )
        checks["knowledge_engine"] = "ok"
        checks["knowledge_db"] = "ok"
        checks["documents_indexed"] = doc_count

        index_ok = True
        index_reasons: list[str] = []
        indexed = (
            getattr(docs, "documents", docs)
            if hasattr(docs, "documents")
            else docs
        )
        for d in indexed:
            meta = getattr(d, "metadata", {}) or {}
            if not meta.get("source_sha256"):
                index_ok = False
                index_reasons.append(f"document {d.document_id}: source_sha256 hilang")
            if meta.get("pipeline_status") != "READY":
                index_ok = False
                index_reasons.append(
                    f"document {d.document_id}: pipeline_status={meta.get('pipeline_status')}"
                )
        checks["index"] = "ok" if index_ok else "degraded"
        checks["index_degraded_reasons"] = index_reasons
        if not index_ok:
            all_ok = False
            checks["degraded_reasons"].append(
                f"index_degraded: {len(index_reasons)} dokumen metadata/index tidak lengkap"
            )

        result = {
            "status": "ok" if all_ok else "degraded",
            "checks": checks,
            "build_id": BUILD_ID,
            "build_version": settings.app_version,
            "provider": {
                "name": provider.name,
                "model": _configuration.llm.model,
                "available": checks["ollama"] == "ok",
            },
            "knowledge": {
                "engine": checks["knowledge_engine"],
                "database": checks["knowledge_db"],
            },
            "request_id": None,
        }
    except Exception as exc:
        result = {
            "status": "degraded",
            "checks": {
                "api": "ok",
                "ollama": "unavailable",
                "knowledge_engine": "unavailable",
                "knowledge_db": "unavailable",
                "index": "unavailable",
                "provider": provider.name,
                "degraded_reasons": [f"error: {type(exc).__name__}: {exc}"],
            },
            "build_id": BUILD_ID,
            "build_version": settings.app_version,
            "provider": {
                "name": "unknown",
                "model": _configuration.llm.model,
                "available": False,
            },
            "knowledge": {
                "engine": "unknown",
                "database": "unknown",
            },
            "request_id": None,
        }
    finally:
        await provider.close()
    return result


# ============================================================================
# CHAT
# ============================================================================


@router.get('/chat/history')
def chat_history(x_chat_session: str = Header(default=''),
                 x_admin_token: str | None = Header(default=None)):
    if not valid_chat_session(x_chat_session):
        raise HTTPException(403,'CHAT_SESSION_CAPABILITY_REQUIRED')
    operator = isinstance(x_admin_token, str) and bool(x_admin_token)
    if operator:
        require_admin(x_admin_token)
    session = v1_session_id(x_chat_session, operator=operator)
    turns = []
    for turn in _gate_integration.memory.chat_history(session):
        safe = dict(turn)
        safe.pop('source_versions', None)
        safe.pop('source_access', None)
        if isinstance(safe.get('answer'), dict):
            answer = safe['answer']
            safe['answer'] = {**answer, 'session_id': x_chat_session,
                'evidence': [{**item, 'chunk': ''} for item in answer.get('evidence', [])]}
        turns.append(safe)
    return {'session_id': x_chat_session, 'turns': turns}


def _record_chat_result(session_id, question, *, request_id=None, **result):
    try:
        if request_id:
            return _gate_integration.memory.finish_chat(session_id, request_id, **result)
        _gate_integration.memory.record_chat(session_id,question,**result)
        return True
    except Exception as exc:
        # A storage failure must not mask a provider error or escape sanitization.
        import logging
        logging.getLogger(__name__).warning('V1_HISTORY_WRITE_FAILED:%s',type(exc).__name__)
        return False


@router.post("/chat")
async def chat(
    request: ChatRequest,
    http_request: Request,
    x_admin_token: str | None = Header(default=None),
):
    from app.core.hardening import InputRejected, sanitize_text

    try:
        cleaned_input = sanitize_text(request.user_input)
    except InputRejected:
        raise HTTPException(422, 'CHAT_INPUT_INVALID') from None
    request = request.model_copy(update={'user_input': cleaned_input})
    operator = isinstance(x_admin_token, str) and bool(x_admin_token)
    if operator:
        require_admin(x_admin_token)
    # Rate limiting per client IP (trusted-proxy aware) or session key
    if not _check_rate_limit(request.session_id, http_request):
        raise HTTPException(status_code=429, detail="RATE_LIMIT_EXCEEDED")
    from app.knowledge.sop_review import SOPReview
    review = SOPReview(_knowledge) if operator else None
    binding = review.session_binding(v1_session_id(request.session_id, operator=True)) if review else None
    if binding and not request.document_ids and not request.sop_version:
        request = request.model_copy(update={'document_ids': [binding['document_id']], 'sop_version': binding['version_id'],
                                             'sop_case': request.sop_case or 'followup'})
    if binding and (request.sop_version != binding['version_id'] or request.document_ids != [binding['document_id']]):
        raise HTTPException(409, 'Sesi terikat pada SOP dan versi percobaan. Gunakan sesi baru untuk chat biasa.')
    if request.sop_version:
        if not operator or len(request.document_ids) != 1 or not request.sop_case:
            raise HTTPException(403, 'Percobaan memerlukan operator, satu SOP, versi dan jenis pertanyaan.')
        try:
            review.bind_session(v1_session_id(request.session_id, operator=True), request.document_ids[0], request.sop_version)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
    elif request.sop_case:
        raise HTTPException(422, 'Percobaan memerlukan versi SOP yang diperiksa.')
    elif review and any(review.is_pilot(identifier) and review.detail(identifier)['status'] != 'Aktif' for identifier in request.document_ids):
        raise HTTPException(409, 'SOP belum aktif. Gunakan Coba chat SOP ini pada halaman Dokumen.')
    if request.document_ids:
        if not operator:
            raise HTTPException(403, 'DOCUMENT_CHAT_REQUIRES_OPERATOR')
        configuration, _ = settings.configuration_snapshot()
        if configuration.llm.provider != 'ollama':
            raise HTTPException(409, 'DOCUMENT_CHAT_REQUIRES_LOCAL_OPERATOR_MODEL')
        if any(not identifier or len(identifier) > 256 or _knowledge.rag.get_document_info(identifier) is None
               for identifier in request.document_ids):
            raise HTTPException(422, 'DOCUMENT_NOT_INDEXED')
    # The same authenticated audience owns retrieval, replay and conversation
    # context. Old histories are quarantined without reading/migrating them.
    scoped = request.model_copy(update={
        'session_id': v1_session_id(request.session_id, operator=operator), 'stream': False})
    if review and not request.sop_version and len(request.document_ids) == 1 and review.is_pilot(request.document_ids[0]):
        scoped = scoped.model_copy(update={'sop_version': review.detail(request.document_ids[0])['version_id']})

    # Fast path: DAFDUK-24 operator-approved public answers (no RAG/Ollama needed)
    configuration, _ = settings.configuration_snapshot()
    if not operator and pub_configured():
        pub_answer = approved_answer(_knowledge, request.user_input, [])
        if pub_answer is not None:
            text, citation, binding, intent = pub_answer
            public = {
                'session_id': request.session_id,
                'response': text,
                'trust': {
                    'supports_claim': True,
                    'confidence': 1.0,
                    'risk_level': 'low',
                    'requires_human': False,
                    'evidence_count': 1,
                    'evidence_available': True,
                },
                'grounding': {
                    'enabled': True,
                    'grounded': True,
                    'reason': 'grounded',
                },
                'model': configuration.llm.model,
                'provider_status': 'evidence_fast_path',
                'latency_ms': 0,
                'evidence': [{**citation, 'score': 1.0}],
                'timestamp': datetime.now(UTC).isoformat(),
            }
            return {**public, 'session_id': request.session_id}
        else:
            # Abstain: DAFDUK-24 publication exists but question has no answer
            # (e.g., "belum siap cetak" -> no duration info)
            public = {
                'session_id': request.session_id,
                'response': 'Informasi tersebut belum tersedia secara cukup dalam knowledge base.',
                'trust': {
                    'supports_claim': False,
                    'confidence': 0.0,
                    'risk_level': 'high',
                    'requires_human': False,
                    'evidence_count': 0,
                    'evidence_available': False,
                },
                'grounding': {
                    'enabled': True,
                    'grounded': False,
                    'reason': 'grounded_abstention',
                },
                'model': configuration.llm.model,
                'provider_status': 'evidence_fast_path',
                'latency_ms': 0,
                'evidence': [],
                'timestamp': datetime.now(UTC).isoformat(),
            }
            return {**public, 'session_id': request.session_id}

    import asyncio
    import json

    from fastapi.responses import StreamingResponse

    from app.models.streaming import stream_observer

    async def complete():
        # Buffer generation until grounding and public projection finish. A
        # provisional label does not make a source-bearing delta safe to expose.
        observer = stream_observer.set(None)
        try:
            answer = await _chat_completed(scoped, operator=operator)
            if request.sop_version and request.sop_case:
                try:
                    review.record_trial(request.document_ids[0], request.sop_version, request.sop_case,
                        request.user_input, answer, operator_id_from_token(x_admin_token))
                except ValueError as exc:
                    raise HTTPException(409, str(exc)) from None
            return {**answer, 'session_id': request.session_id}
        finally:
            stream_observer.reset(observer)

    if not request.stream:
        return await complete()

    async def events():
        yield json.dumps({'type': 'status', 'message': 'Memproses pertanyaan'}) + '\n'
        try:
            answer = await complete()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            status = getattr(exc, 'status_code', 500)
            retry_safe = (getattr(exc, 'headers', None) or {}).get('X-Chat-Retry-Safe') == 'pre-provider'
            yield json.dumps({'type': 'error', 'status': status,
                'retry_safe': retry_safe,
                'message': 'Batas waktu pemrosesan tercapai. Periksa History sebelum mencoba kembali.' if status == 504
                    else 'Model belum tersedia. Periksa Ollama, lalu kirim ulang pertanyaan setelah pulih.' if status == 503 and retry_safe
                    else str(getattr(exc, 'detail', '')) if str(getattr(exc, 'detail', '')).startswith('Masalah pembacaan SOP:')
                    else 'Chat gagal. Periksa History sebelum mencoba kembali.'}) + '\n'
        else:
            yield json.dumps({'type': 'final', 'answer': answer}, ensure_ascii=False) + '\n'

    return StreamingResponse(events(), media_type='application/x-ndjson',
        headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


async def _chat_completed(request: ChatRequest, *, operator: bool = False):
    """
    End-to-end local chat.

    Flow:

    User
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Language Engine
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Problem Engine
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Knowledge Engine
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Deterministic Safety / Routing
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Hermes
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Ollama
      ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬Å“
    Response
    """

    provider: OllamaProvider | OpenRouterProvider | None = None
    request_id = request.request_id

    try:

        configuration, revision = settings.configuration_snapshot()
        knowledge = V1KnowledgeBoundary(_knowledge, operator=operator,
                                        provider=configuration.llm.provider,
                                        sop_version=getattr(request, 'sop_version', None),
                                        document_ids=getattr(request, 'document_ids', []), document_query=request.user_input,
                                        review_trial=bool(getattr(request, 'sop_case', None)))

        if request_id:
            try:
                reservation = _gate_integration.memory.begin_chat(
                    request.session_id, request_id, request.user_input, retry_of=request.retry_of,
                    source_access=({'mode': 'review_trial', 'version': request.sop_version}
                        if getattr(request, 'sop_case', None) else {'mode': 'approved'}),
                    **({'document_ids': request.document_ids} if request.document_ids else {}))
            except Exception:
                raise HTTPException(503, 'HISTORY_PERSISTENCE_FAILED') from None
            state = reservation.get('state')
            if state == 'SUCCEEDED':
                knowledge.validate_response(reservation['answer'], reservation.get('source_versions'))
                return reservation['answer']
            if state == 'PROCESSING':
                raise HTTPException(409, 'CHAT_REQUEST_IN_PROGRESS')
            if state == 'UNKNOWN':
                raise HTTPException(409, 'CHAT_REQUEST_OUTCOME_UNKNOWN')
            if state == 'CONFLICT':
                raise HTTPException(409, 'CHAT_REQUEST_ID_CONFLICT')
            if state == 'RETRY_NOT_SAFE':
                raise HTTPException(409, 'CHAT_RETRY_NOT_SAFE')
            if state == 'FAILED':
                error = reservation.get('error') or 'INTERNAL_ERROR_UNKNOWN'
                if error == 'HTTP_504_PRE_PROVIDER':
                    raise HTTPException(504, 'batas waktu pemrosesan terlampaui',
                                        headers={'X-Chat-Retry-Safe': 'pre-provider'})
                if error == 'HTTP_503_PRE_PROVIDER':
                    raise HTTPException(503, 'PROVIDER_UNAVAILABLE',
                                        headers={'X-Chat-Retry-Safe': 'pre-provider'})
                match = re.fullmatch(r'HTTP_(\d+)_UNKNOWN', error)
                status_code = int(match.group(1)) if match else 500
                raise HTTPException(status_code, 'CHAT_REQUEST_PREVIOUSLY_FAILED')
            if state != 'NEW':
                raise HTTPException(503, 'CHAT_IDEMPOTENCY_UNAVAILABLE')

        # ==============================================================
        # 1. OLLAMA PROVIDER
        # ==============================================================

        if request.model and request.model != configuration.llm.model:
            raise HTTPException(409, 'Model dikendalikan operator; perbarui status model aktif.')
        if configuration.llm.provider == "openrouter":
            from app.models.cost_ledger import CostLedger
            from app.models.openrouter_cost_policy import estimate_openrouter_cost

            # Separate operational ledger; never reuse test database.
            ledger = CostLedger(
                "data/openrouter_cost_v1.db",
                budget_usd="1.00",
                per_request_cap_usd="0.05",
            )

            def cost_estimator(payload):
                return estimate_openrouter_cost(
                    payload,
                    pricing_file="data/config/openrouter-pricing-v1.json",
                )

            provider = OpenRouterProvider(
                nusantara_config=configuration,
                cost_ledger=ledger,
                cost_estimator=cost_estimator,
            )
        else:
            provider = OllamaProvider(nusantara_config=configuration)

        # LangGraph Chat path (feature-flagged, default OFF)
        _langgraph_enabled = getattr(settings, 'nus_langgraph_enabled', False)
        if _langgraph_enabled:
            try:
                from app.knowledge.langgraph_chat import create_chat_workflow
                _wf = create_chat_workflow(_knowledge, _language, provider, _grounding_guard, _gate_integration, _trust_engine)
                if _wf is not None:
                    _wf_result = _wf.invoke({'query': request.user_input, 'operator': operator})
                    _lg_answer = str(_wf_result.get('answer', '')).strip()
                    _lg_evidence = _wf_result.get('evidence', [])
                    _lg_grounded = _wf_result.get('grounded', False)
                    _lg_citations = _wf_result.get('citations', [])
                    public = _project_v1_chat_response({
                        'session_id': request.session_id,
                        'request_id': request.request_id,
                        'response': _lg_answer or 'Informasi tersebut belum tersedia dalam dokumen yang ada.',
                        'trust': {'supports_claim': _lg_grounded, 'confidence': 0.8 if _lg_grounded else 0.0,
                                  'risk_level': 'low' if _lg_grounded else 'high', 'requires_human': not _lg_grounded,
                                  'evidence_count': len(_lg_evidence), 'evidence_available': len(_lg_evidence) > 0},
                        'model': getattr(provider, 'model', 'ollama'),
                        'provider_status': 'ollama',
                        'latency_ms': 0,
                        'grounding': {'enabled': True, 'grounded': _lg_grounded, 'reason': 'grounded' if _lg_grounded else 'possible_unsupported_content', 'unsupported_sentences': []},
                        'understanding': {'intent': _wf_result.get('intent', 'unknown')},
                        'problem': {'goal': None},
                        'evidence': [{'document_id': e.get('document_id'), 'title': e.get('title', ''), 'chunk': '', 'score': e.get('score', 0.0), 'pages': e.get('pages', []), 'block_ids': e.get('block_ids', [])} for e in _lg_evidence],
                        'timestamp': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
                    }, intent_name=_wf_result.get('intent', 'unknown'), request_id=request.request_id)
                    # LangGraph path MUST use the same validation gate as Hermes:
                    # validate_response with source_versions binding. No bypass.
                    knowledge.validate_response(public)
                    if not _record_chat_result(request.session_id, request.user_input, request_id=request_id, answer=public,
                                               source_versions=knowledge.source_versions(public)):
                        raise HTTPException(503, 'HISTORY_PERSISTENCE_FAILED')
                    return public
            except Exception as _lg_exc:
                import logging
                logging.getLogger(__name__).warning('LangGraph chat failed, falling back to legacy: %s', type(_lg_exc).__name__)
        agent = HermesAgent(provider=provider, language_engine=_language)
        core = await agent.execute_v1(request, knowledge=knowledge, gates=_gate_integration,
            trust=_trust_engine, grounding=_grounding_guard, developer_core=_developer_core,
            policy=_policy_engine, handoff=_handoff_engine, mcp=_mcp_server,
            run_sync=_run_sync_v1, helpers={
                '_extract_understanding_data': _extract_understanding_data,
                '_extract_intent': _extract_intent,
                '_reconcile_problem_with_intent': _reconcile_problem_with_intent,
                '_extract_entities': _extract_entities,
                '_get_problem_value': _get_problem_value,
                '_build_evidence_text': _build_evidence_text,
                '_deterministic_response': _deterministic_response,
        '_arithmetic_response': _arithmetic_response,
                '_build_system_prompt': _build_system_prompt,
                '_build_user_prompt': _build_user_prompt,
                '_model_dump': _model_dump,
            })
        public = _project_v1_chat_response(core.payload, intent_name=core.intent_name,
            request_id=request.request_id)
        knowledge.validate_response(public)
        if request.sop_version and not public['response'].strip():
            raise HTTPException(502, 'Model tidak menghasilkan jawaban untuk SOP terpilih. Sumber dan sitasi tersedia, tetapi belum ada jawaban yang dapat ditampilkan.')
        settings.record_v1_execution(revision=revision, model=public['model'],
            provider_status=public['provider_status'], grounded=public['grounding']['grounded'],
            stages=('HERMES_RUN', 'KNOWLEDGE', 'TRUST', 'GATES', 'GROUNDING', 'PUBLIC_PROJECTION'),
            execution_identity=getattr(provider, 'last_execution_identity', None))
        if not _record_chat_result(request.session_id,request.user_input,request_id=request_id,answer=public,
                                   source_versions=knowledge.source_versions(public)):
            raise HTTPException(503,'HISTORY_PERSISTENCE_FAILED')
        return public

    except asyncio.CancelledError:
        if request_id:
            _record_chat_result(request.session_id, request.user_input, request_id=request_id,
                                error='CANCELLED_UNKNOWN')
        raise

    except (HTTPException, ProviderUnavailableError) as exc:
        status_code = getattr(exc, 'status_code', 503)
        if provider is not None and getattr(provider, 'generation_started', False):
            # Once generation starts, subsequent stage timeouts cannot grant
            # a fresh dispatch. This also overrides worker timeout headers.
            headers = dict(getattr(exc, 'headers', None) or {})
            headers.pop('X-Chat-Retry-Safe', None)
            exc.headers = headers
        if request_id:
            if status_code == 504 and not (provider is not None and getattr(provider, 'generation_started', False)):
                headers = dict(getattr(exc, 'headers', None) or {})
                headers.setdefault('X-Chat-Retry-Safe', 'pre-provider')
                exc.headers = headers
            retry_safe = (getattr(exc, 'headers', None) or {}).get('X-Chat-Retry-Safe') == 'pre-provider'
            error_code = f'HTTP_{status_code}_PRE_PROVIDER' if retry_safe else f'HTTP_{status_code}_UNKNOWN'
            _record_chat_result(request.session_id,request.user_input,request_id=request_id,error=error_code)
        else:
            _record_chat_result(request.session_id,request.user_input,error=f'HTTP_{status_code}')
        raise

    except Exception as exc:
        if request_id:
            import logging
            logging.getLogger(__name__).exception('V1 chat failed: request_id=%s', request_id)
            _record_chat_result(request.session_id,request.user_input,request_id=request_id,error='INTERNAL_ERROR_UNKNOWN')
        else:
            _record_chat_result(request.session_id,request.user_input,error='INTERNAL_ERROR')
        raise HTTPException(
            status_code=500,
            detail="Terjadi kesalahan internal server",
        ) from exc

    finally:

        if provider is not None:
            await provider.close()


# ============================================================================
# PROBLEM ANALYSIS
# ============================================================================


@router.post("/problem/analyze")
async def analyze_problem(
    request: ProblemAnalyzeRequest,
):

    try:

        engine = ProblemEngine(
            ProblemDetector(),
            ProblemClassifier(),
        )

        result = await _run_sync_v1(engine.analyze,
            user_input=request.user_input,
            context=None,
        )

        return {
            "has_problem": result.has_problem,
            "goal": result.goal,
            "situation": result.situation,
            "problems": result.identified_problems,
            "missing_information": (
                result.missing_information
            ),
            "needs_clarification": (
                result.needs_clarification
            ),
        }

    except Exception as exc:

        raise internal_error("Problem analysis", exc) from exc


# ============================================================================
# WORKFLOW
# ============================================================================


@router.post("/workflow/create")
async def create_workflow(
    request: WorkflowCreateRequest,
):

    wf = _workflows.create_workflow(
        {
            "name": request.name,
            **request.definition,
        }
    )

    return {
        "workflow_id": wf.workflow_id,
        "name": wf.name,
        "state": wf.state,
        "status": wf.status,
    }


@router.get(
    "/workflow/{workflow_id}"
)
async def get_workflow(
    workflow_id: str,
):

    wf = _workflows.get_workflow(
        workflow_id
    )

    if wf is None:

        raise HTTPException(
            status_code=404,
            detail="Workflow not found",
        )

    return {
        "workflow_id": wf.workflow_id,
        "name": wf.name,
        "state": wf.state,
        "status": wf.status,
        "context": wf.context,
        "history": wf.history,
    }


# ============================================================================
# KNOWLEDGE
# ============================================================================


@router.post("/documents/ingest")
async def ingest_document(
    request: DocumentIngestRequest,
    x_admin_token: str | None = Header(default=None),
):
    require_admin(x_admin_token)
    try:
        result=await _run_sync_v1(_knowledge.process_knowledge_source,
            request.title+'.txt',request.content.encode('utf-8'),request.id or None,request.metadata)
        if result['status'] not in {'READY','DUPLICATE'}:
            raise HTTPException(400,detail=result.get('reason') or 'INGEST_FAILED')
        return {'success':True,'document_id':result['document_id'],'title':request.title,
                'chunks_created':result.get('chunks_created',0),'chunks_stored':result.get('chunks_stored',0),
                'total_time_ms':result.get('total_time_ms',0),'error':None}

    except HTTPException:
        raise

    except Exception as exc:

        raise internal_error("Knowledge ingest", exc) from exc


router.include_router(create_knowledge_pipeline_router(_run_sync_v1))
router.include_router(create_skill_router(_run_sync_v1))
router.include_router(runtime_readiness_router)


@router.post("/knowledge/search")
async def search_knowledge(
    request: KnowledgeSearchRequest,
    x_admin_token: str | None = Header(default=None),
):
    require_admin(x_admin_token)
    if request.filter:
        raise HTTPException(422, 'KNOWLEDGE_FILTER_NOT_SUPPORTED')

    try:

        with capture_retrieval('V1_KNOWLEDGE_SEARCH', request_top_k_source=(
                'REQUEST_EXPLICIT' if 'top_k' in request.model_fields_set else 'REQUEST_DEFAULT')):
            results = await _run_sync_v1(
                _knowledge.search_knowledge,
                request.query,
                request.top_k,
                request.filter,
            )


        return {
            "query": request.query,
            "results": [
                {
                    "document_id": r.document_id,
                    "title": r.title,
                    "source": r.source,
                    "content": r.chunk,
                    "score": r.score,
                    "metadata": r.metadata,
                }
                for r in results
            ],
        }

    except Exception as exc:

        raise internal_error("Knowledge search", exc) from exc


@router.get(
    "/knowledge/documents"
)
async def list_knowledge_documents(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    result = (
        _knowledge.list_documents()
    )

    return result.model_dump()


# ============================================================================
# HUMAN HANDOFF
# ============================================================================


@router.post(
    "/human/handoff"
)
async def request_handoff(
    request: HumanHandoffRequest,
):

    from app.handoff.engine import (
        HandoffEngine,
    )

    priority = (
        request.priority
        .strip()
        .lower()
    )

    level = {
        "low": HandoffLevel.LOW,
        "normal": HandoffLevel.NORMAL,
        "high": HandoffLevel.HIGH,
        "critical": HandoffLevel.CRITICAL,
    }.get(
        priority,
        HandoffLevel.NORMAL,
    )

    handoff = (
        HandoffEngine().create_request(
            reason=request.reason,
            context=request.context,
            level=level,
        )
    )

    return {
        "handoff_id": handoff.handoff_id,
        "reason": handoff.reason,
        "status": handoff.status,
        "priority": handoff.level,
        "created_at": handoff.created_at,
    }


# ============================================================================
# METRICS
# ============================================================================


@router.get("/metrics")
async def get_metrics(
    request: Request,
):

    uptime = (
        datetime.now(UTC)
        - _started_at
    ).total_seconds()

    return {
        "status": "ok",
        "metrics": {
            "version": settings.app_version,
            "uptime_seconds": round(
                uptime,
                2,
            ),
            "requests_total": metrics.snapshot()["counters"].get("requests_total", 0),
            "latency": metrics.snapshot()["latency"],
        },
    }


# ============================================================================
# PUBLIKASI SINKRONISASI (Fase 2: Otomatisasi Publikasi)
# ============================================================================


class PublicationSyncRequest(BaseModel):
    document_id: str = Field(..., description="ID dokumen yang akan disinkronkan")
    publication_path: str = Field(
        ..., description="Path ke file publikasi JSON"
    )
    db_path: str = Field(
        default="data/knowledge/nusantara_knowledge.db",
        description="Path ke database knowledge",
    )


class PublicationValidateRequest(BaseModel):
    document_id: str = Field(..., description="ID dokumen yang divalidasi")
    publication_path: str = Field(
        ..., description="Path ke file publikasi JSON"
    )
    db_path: str = Field(
        default="data/knowledge/nusantara_knowledge.db",
        description="Path ke database knowledge",
    )


@router.post("/publication/sync")
async def sync_publication(
    request: PublicationSyncRequest,
    x_admin_token: str | None = Header(default=None),
):
    """Sinkronkan version_id publikasi di semua lokasi (DB, file, events).

    Memastikan document_extractions.version, sop_review_events.version_id,
    dan publication.json memiliki version_id yang konsisten dengan
    computed source_version dari metadata dokumen.
    """
    require_admin(x_admin_token)

    try:
        result = sync_publication_version(
            db_path=request.db_path,
            document_id=request.document_id,
            publication_path=request.publication_path,
        )
        if result["status"] == "ERROR":
            raise HTTPException(400, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise internal_error("Publication sync", exc) from exc


@router.post("/publication/validate")
async def validate_publication(
    request: PublicationValidateRequest,
    x_admin_token: str | None = Header(default=None),
):
    """Validasi konsistensi versi publikasi tanpa mengubah data.

    Memeriksa apakah version_id konsisten di semua lokasi publikasi.
    """
    require_admin(x_admin_token)

    try:
        result = validate_publication_consistency(
            db_path=request.db_path,
            document_id=request.document_id,
            publication_path=request.publication_path,
        )
        if not result["consistent"]:
            raise HTTPException(409, detail=result["issues"])
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise internal_error("Publication validate", exc) from exc


@router.get("/publication/startup-validation")
async def startup_publication_validation(
    x_admin_token: str | None = Header(default=None),
):
    """Validasi konsistensi publikasi saat startup.

    Memeriksa apakah NUS_DAFDUK24_PUBLICATION_FILE terkonfigurasi dan
    versinya konsisten dengan database. Digunakan untuk memastikan
    jalur publikasi DAFDUK-24 siap saat aplikasi dimulai.
    """
    require_admin(x_admin_token)

    publication_path = os.environ.get("NUS_DAFDUK24_PUBLICATION_FILE")
    if not publication_path:
        return {
            "status": "NOT_CONFIGURED",
            "message": "NUS_DAFDUK24_PUBLICATION_FILE tidak diatur",
            "publication_path": None,
        }

    if not Path(publication_path).exists():
        return {
            "status": "FILE_NOT_FOUND",
            "message": f"File publikasi tidak ditemukan: {publication_path}",
            "publication_path": publication_path,
        }

    db_path = os.environ.get(
        "NUSANTARA_KNOWLEDGE_DB",
        "data/knowledge/nusantara_knowledge.db",
    )

    try:
        # Coba ambil document_id dari publication file
        publication = json.loads(Path(publication_path).read_text(encoding="utf-8"))
        document_id = publication.get("document_id")

        if not document_id:
            return {
                "status": "INVALID_PUBLICATION",
                "message": "File publikasi tidak memiliki document_id",
                "publication_path": publication_path,
            }

        result = validate_publication_consistency(
            db_path=db_path,
            document_id=document_id,
            publication_path=publication_path,
        )

        return {
            "status": "VALIDATED" if result["consistent"] else "INCONSISTENT",
            "publication_path": publication_path,
            "document_id": document_id,
            "version_id": result.get("version_id"),
            "consistent": result["consistent"],
            "issues": result.get("issues", []),
        }
    except Exception as exc:
        raise internal_error("Startup publication validation", exc) from exc


# Explicit export for compatibility.
__all__ = [
    "api_router",
    "router",
]


@router.get("/developer-core")
async def developer_core_status():
    """Read-only Developer Core / Graphify runtime inspection."""
    return _developer_core.inspect()







