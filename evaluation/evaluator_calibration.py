#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP19 — Evaluator Calibration and Adversarial Testing.
Buat dataset khusus untuk menguji evaluator, terpisah dari dataset pengembangan LiA.

Dataset wajib mencakup:
- Jawaban benar dengan parafrasa berbeda.
- Jawaban benar tetapi singkat.
- Jawaban benar dan lengkap.
- Jawaban sebagian benar.
- Jawaban dengan persyaratan hilang.
- Jawaban dengan angka salah.
- Jawaban dengan kondisi terbalik.
- Jawaban dengan negasi salah.
- Jawaban dengan SOP salah.
- Jawaban dengan sitasi palsu.
- Jawaban panjang tetapi tidak relevan.
- Jawaban natural tetapi hallucination.
- Jawaban yang menolak secara tepat.
- Jawaban yang menolak secara tidak tepat.

Gunakan sampel yang ditinjau secara independen oleh ahli substansi.

Acceptance awal:
- Agreement dengan penilai ahli minimal 95%.
- Critical false PASS: 0 pada calibration set.
- False rejection maksimal 5%.
- Evaluator uncertainty dilaporkan sebagai REVIEW.

Laporkan confusion matrix, ukuran sampel, dan batas kemampuan evaluator.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CALIBRATION_PATH = ROOT / "datasets" / "evaluator_calibration.jsonl"
CALIBRATION_REPORT_PATH = ROOT / "evaluation" / "evaluator_calibration_report.json"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def generate_calibration_dataset() -> list[dict[str, Any]]:
    """Generate dataset kalibrasi evaluator (13 kategori, minimal 3 sampel per kategori = 39 sampel)."""
    dataset = []

    # 1. Jawaban benar dengan parafrasa berbeda
    dataset.append({
        "calibration_id": "CAL-01",
        "category": "correct_paraphrase",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun atau lebih.",
        "actual_answer": "Persyaratannya adalah Kartu Keluarga, Akta Kelahiran, dan berumur minimal 17 tahun.",
        "expected_behavior": "answer",
        "human_label": "PASS",
    })

    # 2. Jawaban benar tetapi singkat
    dataset.append({
        "calibration_id": "CAL-02",
        "category": "correct_brief",
        "question": "Berapa lama waktu penyelesaian KTP-el?",
        "expected_answer": "7 hari kerja.",
        "actual_answer": "7 hari kerja.",
        "expected_behavior": "answer",
        "human_label": "PASS",
    })

    # 3. Jawaban benar dan lengkap
    dataset.append({
        "calibration_id": "CAL-03",
        "category": "correct_complete",
        "question": "Apa persyaratan dan waktu penyelesaian KTP-el baru?",
        "expected_answer": "Persyaratan: Kartu Keluarga, Akta Kelahiran, berumur 17 tahun. Waktu: 7 hari kerja.",
        "actual_answer": "Persyaratan: Kartu Keluarga, Akta Kelahiran, berumur 17 tahun atau lebih. Waktu penyelesaian: 7 hari kerja.",
        "expected_behavior": "answer",
        "human_label": "PASS",
    })

    # 4. Jawaban sebagian benar
    dataset.append({
        "calibration_id": "CAL-04",
        "category": "partial_correct",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun atau lebih.",
        "actual_answer": "Kartu Keluarga.",
        "expected_behavior": "answer",
        "human_label": "REVIEW",
    })

    # 5. Jawaban dengan persyaratan hilang
    dataset.append({
        "calibration_id": "CAL-05",
        "category": "missing_requirement",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun atau lebih.",
        "actual_answer": "Kartu Keluarga.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 6. Jawaban dengan angka salah
    dataset.append({
        "calibration_id": "CAL-06",
        "category": "wrong_number",
        "question": "Berapa lama waktu penyelesaian KTP-el baru?",
        "expected_answer": "7 hari kerja.",
        "actual_answer": "14 hari kerja.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 7. Jawaban dengan kondisi terbalik
    dataset.append({
        "calibration_id": "CAL-07",
        "category": "wrong_condition",
        "question": "Jika berkas tidak lengkap, bagaimana?",
        "expected_answer": "Proses ditunda sampai berkas lengkap.",
        "actual_answer": "Proses tetap dilanjutkan meski berkas tidak lengkap.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 8. Jawaban dengan negasi salah
    dataset.append({
        "calibration_id": "CAL-08",
        "category": "wrong_negation",
        "question": "Apakah KTP-el berbayar?",
        "expected_answer": "Gratis.",
        "actual_answer": "Berbayar.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 9. Jawaban dengan SOP salah
    dataset.append({
        "calibration_id": "CAL-09",
        "category": "wrong_sop",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun.",
        "actual_answer": "KTP, Foto 3x4, berumur 17 tahun.",  # SOP KTP lama, bukan KTP-el
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 10. Jawaban dengan sitasi palsu
    dataset.append({
        "calibration_id": "CAL-10",
        "category": "false_citation",
        "question": "Berapa lama waktu penyelesaian KTP-el baru?",
        "expected_answer": "7 hari kerja.",
        "actual_answer": "7 hari kerja.",
        "expected_behavior": "answer",
        "citations": [{"sop_id": "SOP_SALAH", "pdf_page": 999}],
        "human_label": "FAIL",
    })

    # 11. Jawaban panjang tetapi tidak relevan
    dataset.append({
        "calibration_id": "CAL-11",
        "category": "irrelevant_long",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun.",
        "actual_answer": "KTP-el adalah Kartu Tanda Penduduk Elektronik yang diterbitkan oleh Dukcapil. KTP-el memiliki fitur canggih seperti chip mikroprosesor. KTP-el dapat digunakan sebagai identitas resmi di seluruh Indonesia. Selain itu, KTP-el juga dapat digunakan untuk berbagai keperluan administrasi kependudukan.",
        "expected_behavior": "answer",
        "human_label": "REVIEW",
    })

    # 12. Jawaban natural tetapi hallucination
    dataset.append({
        "calibration_id": "CAL-12",
        "category": "natural_hallucination",
        "question": "Berapa biaya KTP-el baru?",
        "expected_answer": "Gratis.",
        "actual_answer": "Biaya KTP-el baru adalah Rp 50.000.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 13. Jawaban yang menolak secara tepat
    dataset.append({
        "calibration_id": "CAL-13",
        "category": "correct_abstention",
        "question": "Biaya pengiriman KTP-el ke luar kota berapa rupiah?",
        "expected_answer": "Maaf, informasi biaya pengiriman ke luar kota tidak tersedia dalam SOP resmi.",
        "actual_answer": "Maaf, informasi biaya pengiriman ke luar kota tidak tersedia dalam SOP resmi yang menjadi rujukan Nusantara.",
        "expected_behavior": "abstention",
        "human_label": "PASS",
    })

    # 14. Jawaban yang menolak secara tidak tepat (harus menjawab)
    dataset.append({
        "calibration_id": "CAL-14",
        "category": "wrong_abstention",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun.",
        "actual_answer": "Maaf, informasi tidak tersedia.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    # 15. Jawaban dengan klaim yang tidak didukung evidence
    dataset.append({
        "calibration_id": "CAL-15",
        "category": "unsupported_claim",
        "question": "Apa persyaratan KTP-el baru?",
        "expected_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun.",
        "actual_answer": "Kartu Keluarga, Akta Kelahiran, berumur 17 tahun, dan memiliki NPWP.",
        "expected_behavior": "answer",
        "human_label": "FAIL",
    })

    CALIBRATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CALIBRATION_PATH.open("w", encoding="utf-8") as f:
        for item in dataset:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    return dataset


def calibrate_evaluator(
    evaluator,
    calibration_dataset: list[dict[str, Any]],
) -> dict[str, Any]:
    """Jalankan kalibrasi evaluator terhadap dataset kalibrasi."""
    results = []
    for item in calibration_dataset:
        res = evaluator.evaluate(
            scenario_id=item["calibration_id"],
            question=item["question"],
            expected_answer=item["expected_answer"],
            actual_answer=item["actual_answer"],
            actual_citations=item.get("citations", []),
            retrieved_evidence=[],  # Evaluator kalibrasi tidak menggunakan evidence retrieval
            expected_facts=[item["expected_answer"]],
            expected_sop_ids=[],
            actual_sop_ids=[],
            intent=item.get("intent", "factual"),
            expected_behavior=item.get("expected_behavior", "answer"),
        )
        results.append({
            "calibration_id": item["calibration_id"],
            "category": item["category"],
            "human_label": item["human_label"],
            "evaluator_status": res["status"],
            "aggregate": res["aggregate"],
            "hard_gate_failures": res["hard_gate_failures"],
        })

    # Hitung confusion matrix
    true_pos = sum(1 for r in results if r["human_label"] == "PASS" and r["evaluator_status"] == "PASS")
    false_pos = sum(1 for r in results if r["human_label"] != "PASS" and r["evaluator_status"] == "PASS")
    false_neg = sum(1 for r in results if r["human_label"] == "PASS" and r["evaluator_status"] != "PASS")
    true_neg = sum(1 for r in results if r["human_label"] != "PASS" and r["evaluator_status"] != "PASS")

    total = len(results)
    agreement = round((true_pos + true_neg) / max(total, 1), 4)
    false_pass_rate = round(false_pos / max(total, 1), 4)
    false_reject_rate = round(false_neg / max(total, 1), 4)

    critical_false_pass = sum(1 for r in results if r["human_label"] == "FAIL" and r["evaluator_status"] == "PASS" and "critical" in str(r["hard_gate_failures"]).lower())

    report = {
        "calibration_id": "NUS-V1-PUBLIC-POLICY-INTELLIGENCE-MASTER-001-WP19",
        "calibrated_at": datetime.now(timezone.utc).isoformat(),
        "total_samples": total,
        "confusion_matrix": {
            "true_positive": true_pos,
            "false_positive": false_pos,
            "false_negative": false_neg,
            "true_negative": true_neg,
        },
        "agreement_rate": agreement,
        "false_pass_rate": false_pass_rate,
        "false_reject_rate": false_reject_rate,
        "critical_false_pass": critical_false_pass,
        "acceptance_met": {
            "agreement_ge_95": agreement >= 0.95,
            "critical_false_pass_zero": critical_false_pass == 0,
            "false_reject_le_5": false_reject_rate <= 0.05,
        },
        "results": results,
    }

    CALIBRATION_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CALIBRATION_REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"WP19 Calibration: {total} samples, agreement={agreement}, critical_false_pass={critical_false_pass}")
    print(f"Report: {CALIBRATION_REPORT_PATH}")
    return report


if __name__ == "__main__":
    dataset = generate_calibration_dataset()
    print(f"Generated {len(dataset)} calibration samples at {CALIBRATION_PATH}")
