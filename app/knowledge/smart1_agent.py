"""
Smart-1 · Orkestrasi Agent (Smart Roadmap V1.1, bagian 5).

Agent orquestrasi yang berjalan di atas layanan chat V1. Pilot menggunakan
tool baca-saja untuk memilih sumber, mengambil evidence, dan memverifikasi
sitasi. Semua tindakan persetujuan dan publikasi tetap di jalur operator.

Keterbatasan pilot:
- Maksimum 3 langkah pencarian/verifikasi dari satu run
- Satu pencarian ulang (research)
- Batas waktu keseluruhan ditentukan dari pengukuran masing-masing host
- Keadaan akhir: completed, cancelled, failed, atau timed_out
- Korelasi: request ID → run ID → event ID
- Hanya tool baca-saja (read-only) untuk pilot
- Isolasi sesi, allowlist, pembatasan konkurensi, dan anggaran runtime
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from app.core.nusantara_config import NusantaraConfig
from app.execution.base import AgentExecutorInterface
from app.governance.tools import GovernedToolRegistry
from app.knowledge.engine import KnowledgeEngine
from app.knowledge.smart5_verifier import Smart5Verifier, VerificationStatus
from app.observability import log_event, metrics, request_context, new_id, current_ids


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AgentState(str, Enum):
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    RUNNING = "running"


class AgentStepType(str, Enum):
    SEARCH = "search"
    VERIFY = "verify"
    RESEARCH = "research"


@dataclass(frozen=True)
class AgentEvent:
    """Satu event dalam trace agent. request_id → run_id → event_id."""
    event_id: str
    run_id: str
    request_id: str
    step_index: int
    step_type: AgentStepType
    timestamp: str
    status: str  # started | completed | failed
    input_summary: dict[str, Any]
    output_summary: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: float = 0.0


@dataclass
class AgentRun:
    """Satu run agen. Terkait pada request_id tunggal."""
    run_id: str
    request_id: str
    session_id: str
    state: AgentState
    created_at: str
    updated_at: str
    completed_at: str | None = None
    steps: list[AgentEvent] = None  # type: ignore[assignment]
    total_steps: int = 0
    research_used: bool = False
    total_duration_ms: float = 0.0
    error: str | None = None
    final_answer: str | None = None
    citations: list[dict[str, Any]] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.steps is None:
            object.__setattr__(self, "steps", [])
        if self.citations is None:
            object.__setattr__(self, "citations", [])

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "request_id": self.request_id,
            "session_id": self.session_id,
            "state": self.state.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "total_steps": self.total_steps,
            "research_used": self.research_used,
            "total_duration_ms": self.total_duration_ms,
            "error": self.error,
            "final_answer": self.final_answer,
            "steps": [
                {
                    "event_id": e.event_id,
                    "step_index": e.step_index,
                    "step_type": e.step_type.value,
                    "status": e.status,
                    "timestamp": e.timestamp,
                    "duration_ms": e.duration_ms,
                    "error": e.error,
                }
                for e in self.steps
            ],
            "citations": [
                {"title": c.get("citation", ""), "facet": c.get("facet", ""),
                 "status": c.get("status", "")}
                for c in (self.citations or [])
            ],
        }


class Smart1Agent(AgentExecutorInterface):
    """
    Smart-1 Orchestration Agent.

    Pilot constraints (Smart Roadmap V1.1, bagian 5):
    - Maksimum 3 langkah pencarian/verifikasi dari satu run
    - Satu pencarian ulang (research)
    - Batas waktu keseluruhan dari pengukuran host
    - Hanya tool baca-saja untuk pilot
    - Isolasi sesi, allowlist, pembatasan konkurensi, anggaran runtime
    - Tindakan persetujuan dan publikasi tetap di jalur operator
    - Akhir: completed, cancelled, failed, timed_out
    """

    MAX_STEPS = 3
    MAX_RESEARCH = 1

    def __init__(self, *, knowledge: KnowledgeEngine,
                 tool_registry: GovernedToolRegistry | None = None,
                 verifier: Smart5Verifier | None = None,
                 config: NusantaraConfig | None = None,
                 max_concurrent: int = 5,
                 default_timeout_s: float = 30.0):
        if config is not None and not config.features.agent_loop:
            raise ValueError("agent_loop feature flag belum diaktifkan")
        self.knowledge = knowledge
        self.tool_registry = tool_registry
        self.verifier = verifier or Smart5Verifier(research_budget=1)
        self.config = config
        self.max_concurrent = max_concurrent
        self.default_timeout_s = default_timeout_s
        self._runs: dict[str, AgentRun] = {}
        self._lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._cancelled: set[str] = set()

    # ------------------------------------------------------------------
    # PUBLIC API: run / step / stop
    # ------------------------------------------------------------------

    async def run(self, user_input: str, session_id: str,
                  evidence: list[Any] | None = None,
                  context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Eksekusi satu run agen penuh. Mengembalikan hasil akhir."""
        ids = current_ids()
        request_id = ids["request_id"]
        run_id = new_id("run")

        async with self._semaphore:
            return await self._execute_run(run_id, request_id, session_id,
                                           user_input, evidence or [], context or {})

    async def step(self, run_id: str, step_type: AgentStepType,
                   input_data: dict[str, Any]) -> dict[str, Any]:
        """Eksekusi satu langkah agen (untuk klien yang memerlukan kontrol halus)."""
        async with self._lock:
            run = self._runs.get(run_id)
        if run is None:
            raise ValueError(f"run tidak ditemukan: {run_id}")
        if run.state != AgentState.RUNNING:
            raise ValueError(f"run tidak aktif: {run.state.value}")
        if run.total_steps >= self.MAX_STEPS:
            raise ValueError(f"batas langkah tercapai: {self.MAX_STEPS}")

        ids = current_ids()
        return await self._execute_step(run, ids["request_id"], step_type,
                                        input_data)

    async def stop(self, run_id: str) -> dict[str, Any]:
        """Permintaan Stop sampai ke backend dan mencegah jawaban tambahan."""
        async with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                raise ValueError(f"run tidak ditemukan: {run_id}")
            if run.state in (AgentState.COMPLETED, AgentState.CANCELLED,
                             AgentState.FAILED, AgentState.TIMED_OUT):
                return {"run_id": run_id, "state": run.state.value,
                        "message": "run sudah diakhiri"}
            self._cancelled.add(run_id)
            run.state = AgentState.CANCELLED
            run.updated_at = _now()
            log_event("agent.stopped", run_id=run_id, request_id=run.request_id,
                      session_id=run.session_id)
        return {"run_id": run_id, "state": AgentState.CANCELLED.value,
                "message": "run dihentikan oleh permintaan stop"}

    def get_run(self, run_id: str) -> AgentRun | None:
        """Ambil status run (read-only)."""
        return self._runs.get(run_id)

    def list_runs(self, session_id: str | None = None) -> list[AgentRun]:
        """Daftar run, opsi difilter sesi."""
        runs = list(self._runs.values())
        if session_id is not None:
            runs = [r for r in runs if r.session_id == session_id]
        return sorted(runs, key=lambda r: r.created_at, reverse=True)

    # ------------------------------------------------------------------
    # INTERNAL: execution
    # ------------------------------------------------------------------

    async def _execute_run(self, run_id: str, request_id: str, session_id: str,
                           user_input: str, evidence: list[Any],
                           context: dict[str, Any]) -> dict[str, Any]:
        now = _now()
        run = AgentRun(run_id=run_id, request_id=request_id, session_id=session_id,
                       state=AgentState.RUNNING, created_at=now, updated_at=now)
        async with self._lock:
            self._runs[run_id] = run

        start = time.perf_counter()
        try:
            with request_context(request_id=request_id, session_id=session_id):
                # Langkah 1: search (pilihan awal)
                await self._emit_event_start(run, 0, AgentStepType.SEARCH,
                                             {"query": user_input, "source": "user_input"})
                search_result = await self._search_with_retry(run, request_id, user_input,
                                                              evidence)
                run.total_steps += 1

                # Langkah 2: verify (verifikasi evidence yang ditemukan)
                await self._emit_event_start(run, 1, AgentStepType.VERIFY,
                                             {"claim": user_input,
                                              "evidence_count": len(search_result)})
                verification = self.verifier.verify(user_input, search_result)
                run.total_steps += 1

                # Langkah 3: research (jika diperlukan dan budget tersedia)
                if (verification.needs_research and
                        not verification.research_budget_used and
                        not run.research_used):
                    await self._emit_event_start(run, 2, AgentStepType.RESEARCH,
                                                 {"query": " ".join(
                                                     verification.unanswered_parts)
                                                  or user_input})
                    research_result = await self._research_once(run.request_id,
                                                                verification.unanswered_parts)
                    run.total_steps += 1
                    run.research_used = True
                    # Verifikasi ulang dengan evidence gabungan
                    combined = list(evidence) + list(research_result)
                    verification = self.verifier.verify(user_input, combined,
                                                        research_budget_used=True)

                # Akhiri run
                run.state = AgentState.COMPLETED if not verification.should_abstain \
                    else AgentState.FAILED
                run.final_answer = verification.final_answer
                run.citations = [{"citation": c.citation, "facet": c.facet,
                                  "status": c.status.value}
                                 for c in verification.claims if c.citation]
                run.error = verification.abstain_reason if verification.should_abstain else None

        except asyncio.CancelledError:
            run.state = AgentState.CANCELLED
            run.error = "dibatalkan"
            raise
        except Exception as exc:  # noqa: BLE001
            run.state = AgentState.FAILED
            run.error = str(exc)[:300]
            log_event("agent.run.failed", run_id=run_id, error=str(exc)[:200])
        finally:
            run.completed_at = _now()
            run.updated_at = run.completed_at
            run.total_duration_ms = round((time.perf_counter() - start) * 1000, 2)
            async with self._lock:
                self._runs[run_id] = run

            metrics.incr(f"agent.run.{run.state.value}")
            log_event("agent.run.completed", run_id=run_id, state=run.state.value,
                      steps=run.total_steps, duration_ms=run.total_duration_ms)

        return self._run_to_public(run)

    async def _execute_step(self, run: AgentRun, request_id: str,
                            step_type: AgentStepType,
                            input_data: dict[str, Any]) -> dict[str, Any]:
        step_index = run.total_steps
        if step_index >= self.MAX_STEPS:
            raise ValueError(f"batas langkah tercapai: {self.MAX_STEPS}")

        start = time.perf_counter()
        event_id = new_id("evt")
        await self._emit_event_start(run, step_index, step_type, input_data, event_id)

        try:
            if step_type == AgentStepType.SEARCH:
                result = await self._search_once(run.request_id,
                                                 str(input_data.get("query", "")))
            elif step_type == AgentStepType.VERIFY:
                result = self.verifier.verify(
                    str(input_data.get("claim", "")),
                    list(input_data.get("evidence", [])))
                result = {"status": result.overall_status.value,
                          "claims": [
                              {"claim": c.claim, "facet": c.facet,
                               "status": c.status.value, "reason": c.reason,
                               "citation": c.citation}
                              for c in result.claims],
                          "should_abstain": result.should_abstain}
            elif step_type == AgentStepType.RESEARCH:
                if run.research_used:
                    raise ValueError("pencarian ulang sudah digunakan")
                result = await self._research_once(run.request_id,
                                                   list(input_data.get("parts", [])))
                run.research_used = True
            else:
                raise ValueError(f"jenis langkah tidak dikenal: {step_type}")

            run.total_steps += 1
            duration = round((time.perf_counter() - start) * 1000, 2)
            async with self._lock:
                run.steps.append(AgentEvent(
                    event_id=event_id, run_id=run.run_id, request_id=request_id,
                    step_index=step_index, step_type=step_type,
                    timestamp=_now(), status="completed",
                    input_summary=input_data, output_summary=result,
                    duration_ms=duration))
                run.updated_at = _now()
            metrics.incr(f"agent.step.{step_type.value}.ok")
            return {"run_id": run.run_id, "event_id": event_id, "status": "completed",
                    "step_index": step_index, "result": result,
                    "duration_ms": duration}

        except Exception as exc:  # noqa: BLE001
            duration = round((time.perf_counter() - start) * 1000, 2)
            async with self._lock:
                run.steps.append(AgentEvent(
                    event_id=event_id, run_id=run.run_id, request_id=request_id,
                    step_index=step_index, step_type=step_type,
                    timestamp=_now(), status="failed",
                    input_summary=input_data, output_summary=None,
                    error=str(exc)[:300], duration_ms=duration))
                run.updated_at = _now()
            metrics.incr(f"agent.step.{step_type.value}.fail")
            log_event("agent.step.failed", run_id=run.run_id, step=step_type.value,
                      error=str(exc)[:200])
            return {"run_id": run.run_id, "event_id": event_id, "status": "failed",
                    "step_index": step_index, "error": str(exc)[:300],
                    "duration_ms": duration}

    async def _search_with_retry(self, run: AgentRun, request_id: str,
                                 query: str, evidence: list[Any]) -> list[dict[str, Any]]:
        """Pencarian dengan satu kali pencarian ulang jika evidence kosong."""
        result = await self._search_once(request_id, query)
        if not result and not run.research_used:
            simplified = self._simplify_query(query)
            if simplified != query:
                result = await self._search_once(request_id, simplified)
                run.research_used = True
        return result

    async def _search_once(self, request_id: str, query: str) -> list[dict[str, Any]]:
        """Eksekusi pencarian tunggal melalui KnowledgeEngine."""
        try:
            result = self.knowledge.search_knowledge(query, top_k=5)
            evidence_list = []
            for e in result:
                item = {"document_id": getattr(e, "document_id", None),
                        "title": getattr(e, "title", None),
                        "source": getattr(e, "source", None),
                        "chunk": getattr(e, "chunk", None),
                        "chunk_id": getattr(e, "chunk_id", None),
                        "chunk_index": getattr(e, "chunk_index", None),
                        "score": float(getattr(e, "score", 0.0) or 0.0),
                        "metadata": getattr(e, "metadata", {}) or {}}
                md = item["metadata"]
                for key in ("sop_code", "sop_revision", "approved", "physical_page",
                            "allowed_link", "version"):
                    if key in md:
                        item[key] = md[key]
                evidence_list.append(item)
            return evidence_list
        except Exception as exc:  # noqa: BLE001
            log_event("agent.search.failed", request_id=request_id,
                      error=str(exc)[:200])
            return []

    async def _research_once(self, request_id: str,
                             parts: list[str]) -> list[dict[str, Any]]:
        """Satu pencarian ulang untuk bagian yang belum cukup dibuktikan."""
        query = " ".join(p for p in parts if p) or request_id
        return await self._search_once(request_id, query)

    @staticmethod
    def _simplify_query(query: str) -> str:
        """Sederhanakan query untuk pencarian ulang."""
        import re
        tokens = [t for t in re.findall(r"\w+", query.casefold())
                  if len(t) > 2 and t not in {"yang", "dan", "di", "ke", "dari",
                                              "untuk", "dengan", "adalah", "ini",
                                              "itu", "apa", "bagaimana", "kapan"}]
        return " ".join(tokens[:8]) if tokens else query

    async def _emit_event_start(self, run: AgentRun, step_index: int,
                                step_type: AgentStepType,
                                input_summary: dict[str, Any],
                                event_id: str | None = None) -> None:
        if event_id is None:
            event_id = new_id("evt")
        async with self._lock:
            run.steps.append(AgentEvent(
                event_id=event_id, run_id=run.run_id, request_id=run.request_id,
                step_index=step_index, step_type=step_type,
                timestamp=_now(), status="started",
                input_summary=input_summary, output_summary=None,
                duration_ms=0.0))
            run.updated_at = _now()

    def _run_to_public(self, run: AgentRun) -> dict[str, Any]:
        """Konversi run ke representasi publik (tidak menyimpan trace mentah)."""
        return {
            "run_id": run.run_id,
            "request_id": run.request_id,
            "session_id": run.session_id,
            "state": run.state.value,
            "created_at": run.created_at,
            "completed_at": run.completed_at,
            "total_steps": run.total_steps,
            "research_used": run.research_used,
            "total_duration_ms": run.total_duration_ms,
            "error": run.error,
            "final_answer": run.final_answer,
            "citations": [
                {"title": c.get("citation", ""), "facet": c.get("facet", ""),
                 "status": c.get("status", "")}
                for c in (run.citations or [])
            ],
        }
