"""Keandalan dan model lokal (T11).

Timeout, retry terbatas, dan circuit breaker pada pemanggilan Ollama di jalur
chat; warm-up model saat startup; benchmark model lokal; degradasi anggun
(jawaban dari komposer deterministik dengan label terdegradasi) saat Ollama
mati — bukan 503 buntu.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .composer import compose as compose_answer


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    cooldown_seconds: int = 30

    _failures: int = 0
    _opened_at: float | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow(self) -> bool:
        with self._lock:
            now = time.monotonic()
            if self._opened_at is not None and now - self._opened_at >= self.cooldown_seconds:
                # Coba kembali (half-open).
                self._opened_at = None
                self._failures = 0
                return True
            if self._opened_at is not None:
                return False
            return self._failures < self.failure_threshold

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold and self._opened_at is None:
                self._opened_at = time.monotonic()


class OllamaClient:
    """Klien Ollama dengan timeout, retry terbatas, dan circuit breaker."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:11434",
        model: str = "llama3.2:1b",
        timeout: int = 30,
        num_predict: int = 512,
        temperature: float = 0.2,
        breaker: CircuitBreaker | None = None,
        retries: int = 1,
    ):
        self.url = url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.num_predict = num_predict
        self.temperature = temperature
        self.breaker = breaker or CircuitBreaker()
        self.retries = max(0, retries)

    def health(self) -> bool:
        try:
            req = urllib.request.Request(f"{self.url}/api/tags")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status != 200:
                    return False
                data = json.loads(resp.read().decode())
                return any(m.get("name") == self.model for m in data.get("models", []))
        except Exception:
            return False

    def chat(self, messages: list[dict[str, str]]) -> str | None:
        """Mengembalikan teks jawaban, atau None jika Ollama tidak tersedia
        (circuit breaker terbuka / semua retry gagal). Tidak pernah melempar
        ke luar sehingga jalur chat tetap degradasi anggun."""
        if not self.breaker.allow():
            return None
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_predict": self.num_predict,
                "temperature": self.temperature,
            },
        }
        body = json.dumps(payload).encode()
        for _ in range(max(1, self.retries + 1)):
            try:
                req = urllib.request.Request(
                    f"{self.url}/api/chat",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode()
                    data = json.loads(raw)
                self.breaker.record_success()
                return (data.get("message") or {}).get("content", "")
            except Exception:
                time.sleep(0.5)
        self.breaker.record_failure()
        return None


def warm_up(client: OllamaClient) -> bool:
    """Warm-up model saat startup. Mengembalikan True jika model siap."""
    try:
        return client.health()
    except Exception:
        return False


def degrade_answer(intent: str, record, evidence) -> str:
    """Jawaban deterministik saat model mati, dengan label terdegradasi."""
    teks = compose_answer(intent, record, evidence)
    return f"[MODE TERTUNDA - model lokal tidak tersedia] {teks}"


@dataclass
class BenchResult:
    model: str
    p50_ms: float
    p95_ms: float
    mem_rss_mb: float | None
    verifikasi_lolos: int
    total: int


def _rss_mb() -> float | None:
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 2)
    except Exception:
        pass
    return None


def benchmark(
    client: OllamaClient,
    cases: list[tuple[str, str, str]],  # (intent, pertanyaan, jawaban_dasar)
    runs: int = 5,
) -> BenchResult:
    """Benchmark model lokal: waktu respons dan tingkat lolos verifikasi."""
    latensi: list[float] = []
    lolos = 0
    total = 0
    for _ in range(runs):
        for _intent, pertanyaan, jawaban_dasar in cases:
            messages = [
                {"role": "system", "content": "Anda asisten Disdukcapil. Jawab hanya berdasarkan fakta yang diberikan."},
                {"role": "user", "content": f"Fakta: {jawaban_dasar}\nPertanyaan: {pertanyaan}\nBuat jawaban natural dalam bahasa Indonesia."},
            ]
            t0 = time.perf_counter()
            hasil = client.chat(messages)
            dt = (time.perf_counter() - t0) * 1000.0
            latensi.append(dt)
            total += 1
            if hasil is not None and jawaban_dasar.lower() in hasil.lower():
                lolos += 1
    latensi.sort()
    n = len(latensi)
    p50 = latensi[n // 2] if n else 0.0
    p95 = latensi[max(0, int(n * 0.95) - 1)] if n else 0.0
    return BenchResult(
        model=client.model,
        p50_ms=round(p50, 2),
        p95_ms=round(p95, 2),
        mem_rss_mb=_rss_mb(),
        verifikasi_lolos=lolos,
        total=total,
    )


def simpan_benchmark(path: str | Path, result: BenchResult) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "model": result.model,
        "p50_ms": result.p50_ms,
        "p95_ms": result.p95_ms,
        "mem_rss_mb": result.mem_rss_mb,
        "verifikasi_lolos": result.verifikasi_lolos,
        "total": result.total,
        "tercatat": time.time(),
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")
