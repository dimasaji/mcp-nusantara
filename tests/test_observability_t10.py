"""T10 — Observability (G4).

Trace terbatas ukuran dan tanpa PII; metrik latensi per tahap, rasio abstain,
rasio verifikasi gagal, dan jumlah fallback; pengukuran memori lintas platform.
"""

import pytest

from backend.app.sop_engine.observability import TraceStore, MetricsCollector, memory_usage_mb


def test_trace_terbatas_ukuran_dan_evict_terlama():
    store = TraceStore(max_traces=3)
    ids = []
    for i in range(5):
        t = store.start(f"req-{i}")
        ids.append(f"req-{i}")
    semua = store.all_traces()
    assert len(semua) == 3
    assert [t["request_id"] for t in semua] == ["req-2", "req-3", "req-4"]


def test_trace_tidak_menyimpan_pii():
    store = TraceStore(max_traces=10)
    trace = store.start("req-pii")
    from backend.app.sop_engine.observability import StageSpan
    store.add_span(trace, StageSpan("verifikasi", "PASS", 5.0, {"detail": "ok"}))
    store.finish(trace, abstained=False, verified=True)
    simpan = store.get("req-pii")
    teks = str(simpan)
    assert "NIK" not in teks.upper()
    assert "1234567890123456" not in teks
    # Pertanyaan/jawaban teks tidak disimpan.
    assert "pertanyaan" not in simpan
    assert "jawaban" not in simpan


def test_metrics_abstain_dan_verifikasi_gagal():
    m = MetricsCollector()
    m.record_stage("verifikasi", 10.0)
    m.record_request(abstained=False, verified=True, fallback=False)
    m.record_request(abstained=True, verified=False, fallback=True)
    m.record_request(abstained=False, verified=False, fallback=False)
    snap = m.snapshot()
    assert snap["total_requests"] == 3
    assert snap["abstain_ratio"] == round(1 / 3, 4)
    assert snap["verification_failure_ratio"] == round(2 / 3, 4)
    assert snap["fallback_count"] == 1
    assert snap["stage_latency"]["verifikasi"]["count"] == 1
    assert snap["stage_latency"]["verifikasi"]["p50_ms"] == 10.0


def test_memori_terukur():
    result = memory_usage_mb()
    assert "rss_mb" in result
    assert "platform" in result
    assert result["platform"] in ("linux", "posix", "unknown")
    if result["rss_mb"] is not None:
        assert result["rss_mb"] > 0
