"""Recall@5 uji retrieval: dokumen SOP yang relevan harus muncul dalam top 5 hasil pencarian.

Mengukur apakah KnowledgeStore.search() mampu mengambil dokumen SOP yang
relevan (DAFDUK-01) dalam 5 hasil teratas untuk setiap pertanyaan golden.
Tidak ada hardcoded jawaban — hanya mengukur apakah basis pengetahuan dapat
ditemukan melalui pencarian berbasis token.
"""

from __future__ import annotations

import json
from pathlib import Path

import lia_engine as L

GOLDEN_PATH = Path("daffuk01_report/DAFDUK01_GOLDEN_TEST.json")
OUT_PATH = Path("tests/RECALL_AT_5_RESULT.json")

# Dokumen SOP tunggal yang tersedia di basis pengetahuan.
RELEVANT_DOCUMENT_ID = "sop-dafduk-01-keluar"

# Uji negatif tidak butuh retrieval dokumen SOP (harus menolak).
NEGATIVE = {"T31", "T32", "T33", "T34", "T35"}


def run():
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    store = L.KnowledgeStore()

    total = 0
    recalled = 0
    results = []

    for sc in scenarios:
        tid = sc["test_id"]
        if tid in NEGATIVE:
            continue

        total += 1
        q = sc["question"]
        category = sc.get("category", "")

        top5 = store.search(q, top_k=5)
        doc_ids = [r.get("document_id") for r in top5]
        hit = RELEVANT_DOCUMENT_ID in doc_ids
        recalled += 1 if hit else 0

        results.append({
            "test_id": tid,
            "question": q,
            "category": category,
            "top5_document_ids": doc_ids,
            "recalled": hit,
        })

    recall = recalled / max(total, 1)
    summary = {
        "total_queries": total,
        "recalled": recalled,
        "recall_at_5": round(recall, 4),
        "recall_at_5_pct": round(recall * 100, 2),
        "target_recall_at_5": 0.95,
        "target_met": recall >= 0.95,
        "inference_type": "REAL",
        "mock_used": False,
        "synthetic_used": False,
    }
    summary["verdict"] = "PASS" if summary["target_met"] else "PARTIAL"

    report = {"summary": summary, "results": results}
    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nTulis {OUT_PATH}")
    print(f"VERDIK: {summary['verdict']}")


if __name__ == "__main__":
    run()
