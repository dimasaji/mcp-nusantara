"""T12 — Evaluasi (G5).

Menjalankan golden set melalui jalur tunggal (SopOrchestrator, tanpa
sop_hint dan tanpa mock retrieval) dan menghasilkan laporan metrik.
Regresi di bawah ambang gagal CI.
"""

import os
import subprocess
import sys

import pytest

from backend.app.sop_engine.evaluasi import run_evaluasi, laporan


def test_evaluasi_menghasilkan_laporan_dan_lulus_ambang():
    result = run_evaluasi()
    rep = laporan(result)
    print("\n=== T12 Evaluasi ===")
    print(json_dumps(rep))
    assert rep["total"] > 0
    assert rep["intent_accuracy"] >= 0.80, rep
    assert rep["fact_accuracy"] >= 0.80, rep
    assert rep["oos_abstain_rate"] >= 0.80, rep
    assert rep["numeric_hallucination"] == 0, rep
    assert rep["passed"] is True


def test_evaluasi_cli_exit_code_nol():
    completed = subprocess.run(
        [sys.executable, "-m", "backend.app.sop_engine.evaluasi"],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": "backend"},
        cwd="/data/home/nusantara-vps",
    )
    print(completed.stdout[-2000:])
    assert completed.returncode == 0, completed.stderr


def json_dumps(rep):
    import json
    return json.dumps(rep, indent=2, ensure_ascii=False)
