"""Observability (T10).

request_id dari frontend hingga log, span per tahap pipeline, penyimpanan
trace yang dibatasi ukurannya dan tanpa PII, dan metrik latensi per tahap,
rasio abstain, rasio verifikasi gagal, dan jumlah fallback. Pengukuran memori
lintas platform (Windows dan Linux).
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StageSpan:
    stage: str
    decision: str
    duration_ms: float
    detail: dict[str, Any] = field(default_factory=dict)


class TraceStore:
    """Penyimpanan trace terbatas ukuran, tanpa PII (tidak menyimpan teks
    pertanyaan/jawaban, hanya keputusan dan metadata)."""

    def __init__(self, max_traces: int = 1000):
        self.max_traces = max_traces
        self._traces: deque[dict[str, Any]] = deque(maxlen=max_traces)
        self._lock = threading.Lock()

    def start(self, request_id: str) -> dict[str, Any]:
        trace = {
            "request_id": request_id,
            "started_at": time.time(),
            "stages": [],
        }
        with self._lock:
            self._traces.append(trace)
        return trace

    def add_span(self, trace: dict[str, Any], stage: StageSpan) -> None:
        trace["stages"].append({
            "stage": stage.stage,
            "decision": stage.decision,
            "duration_ms": stage.duration_ms,
            "detail": stage.detail,
        })

    def finish(self, trace: dict[str, Any], abstained: bool, verified: bool) -> None:
        trace["finished_at"] = time.time()
        trace["abstained"] = abstained
        trace["verified"] = verified

    def get(self, request_id: str) -> dict[str, Any] | None:
        with self._lock:
            for t in self._traces:
                if t["request_id"] == request_id:
                    return t
        return None

    def all_traces(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._traces)


class MetricsCollector:
    """Metrik agregasi: latensi per tahap, rasio abstain, rasio verifikasi
    gagal, dan jumlah fallback/degradasi."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stage_latency: dict[str, list[float]] = defaultdict(list)
        self._total = 0
        self._abstained = 0
        self._verification_failed = 0
        self._fallback = 0

    def record_stage(self, stage: str, duration_ms: float) -> None:
        with self._lock:
            self._stage_latency[stage].append(duration_ms)

    def record_request(self, *, abstained: bool, verified: bool, fallback: bool) -> None:
        with self._lock:
            self._total += 1
            if abstained:
                self._abstained += 1
            if not verified:
                self._verification_failed += 1
            if fallback:
                self._fallback += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            stage_stats = {}
            for stage, vals in self._stage_latency.items():
                if not vals:
                    continue
                vs = sorted(vals)
                n = len(vs)
                stage_stats[stage] = {
                    "count": n,
                    "avg_ms": round(sum(vs) / n, 2),
                    "p50_ms": round(vs[n // 2], 2),
                    "p95_ms": round(vs[max(0, int(n * 0.95) - 1)], 2),
                }
            total = max(self._total, 1)
            return {
                "total_requests": self._total,
                "abstain_ratio": round(self._abstained / total, 4),
                "verification_failure_ratio": round(self._verification_failed / total, 4),
                "fallback_count": self._fallback,
                "stage_latency": stage_stats,
            }


def memory_usage_mb() -> dict[str, Any]:
    """Pengukuran memori lintas platform (Windows dan Linux). Mengembalikan
    RSS dalam MB, atau None jika tidak tersedia."""
    # Linux: /proc/self/status.
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return {"rss_mb": round(int(line.split()[1]) / 1024, 2), "platform": "linux"}
    except Exception:
        pass
    # Windows / cross-platform fallback via resource module (ruang alamat puncak).
    try:
        import resource
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return {"rss_mb": round(ru.ru_maxrss / 1024, 2), "platform": "posix"}
    except Exception:
        pass
    return {"rss_mb": None, "platform": "unknown"}


# Instansi default (dipasang oleh jalur chat pada T1/T13).
trace_store = TraceStore()
metrics = MetricsCollector()
