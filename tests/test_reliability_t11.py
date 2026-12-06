"""T11 — Keandalan dan model lokal (G4).

Circuit breaker, timeout, retry, warm-up, benchmark, dan degradasi anggun
saat Ollama mati (bukan 503 buntu). Ollama tidak tersedia di lingkungan uji,
jadi tes menyimulasikan ketidakteryediaan model.
"""

import os
import tempfile
import time

import pytest

from backend.app.sop_engine.reliability import (
    CircuitBreaker,
    OllamaClient,
    warm_up,
    degrade_answer,
    benchmark,
    simpan_benchmark,
)
from backend.app.sop_engine.sop_record import SopRecord


def test_circuit_breaker_dibuka_setelah_kegagalan_berulang():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=1)
    assert cb.allow() is True
    cb.record_failure()
    assert cb.allow() is True
    cb.record_failure()
    assert cb.allow() is False  # terbuka
    cb.record_success()
    assert cb.allow() is True  # reset setelah sukses


def test_circuit_breaker_pulih_setelah_cooldown():
    cb = CircuitBreaker(failure_threshold=1, cooldown_seconds=1)
    cb.record_failure()
    assert cb.allow() is False
    time.sleep(1.1)
    assert cb.allow() is True  # half-open setelah cooldown


def test_ollama_chat_tidak_tersedia_mengembalikan_none_bukan_kecualian():
    client = OllamaClient(url="http://127.0.0.1:1", model="llama3.2:1b", timeout=2, retries=0)
    assert client.health() is False
    hasil = client.chat([{"role": "user", "content": "halo"}])
    assert hasil is None  # degradasi anggun, tidak melempar


def test_degrade_answer_label_terdegradasi():
    r = SopRecord(
        sop_id="DAFDUK_01", versi="1", judul="Penerbitan KTP-el Baru Untuk WNI",
        layanan="ktp_el", status_sumber="official", source_hash="a" * 64,
        persyaratan=[], langkah=[], dasar_hukum=[], provenance="x.md",
        output_layanan="KTP-el Tercetak",
    )
    teks = degrade_answer("output", r, [])
    assert "MODE TERTUNDA" in teks
    assert "KTP-el Tercetak" in teks


def test_warm_up_saat_model_mati_mengembalikan_false():
    client = OllamaClient(url="http://127.0.0.1:1", model="llama3.2:1b", timeout=2)
    assert warm_up(client) is False


def test_benchmark_tercatat_bahkan_model_mati():
    client = OllamaClient(url="http://127.0.0.1:1", model="llama3.2:1b", timeout=2, retries=0)
    r = SopRecord(
        sop_id="DAFDUK_01", versi="1", judul="Penerbitan KTP-el Baru Untuk WNI",
        layanan="ktp_el", status_sumber="official", source_hash="a" * 64,
        persyaratan=[], langkah=[], dasar_hukum=[], provenance="x.md",
    )
    cases = [("biaya", "biaya KTP-el", "gratis")]
    result = benchmark(client, cases, runs=2)
    assert result.total > 0
    assert result.verifikasi_lolos == 0  # model mati, tidak ada hasil yang cocok
    assert result.p95_ms >= 0

    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    try:
        simpan_benchmark(path, result)
        with open(path, encoding="utf-8") as f:
            baris = [line for line in f if line.strip()]
        assert len(baris) == 1
        import json
        data = json.loads(baris[0])
        assert data["model"] == "llama3.2:1b"
        assert data["p95_ms"] >= 0
    finally:
        os.unlink(path)
