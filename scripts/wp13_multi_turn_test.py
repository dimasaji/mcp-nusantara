#!/usr/bin/env python3
"""
WP-13 Multi-Turn Conversation Test.
Menguji apakah follow-up question dapat di-resolve dengan benar menggunakan
konteks sesi (active SOP/service) dari turn sebelumnya.

Skenario:
  Turn 1: Pertanyaan induk tentang SOP X (menetapkan konteks sesi)
  Turn 2: Pertanyaan follow-up pendek ("Dan berapa lama prosesnya?")
          tanpa menyebut nama layanan, diharapkan mengembalikan jawaban
          yang sama dengan SOP X dari turn 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lia_engine

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "master_qa_dataset.jsonl"

ENGINE = lia_engine.LiaEngine()


def load_dataset(path):
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def is_short_followup(question: str) -> bool:
    q = question.strip().lower()
    words = q.split()
    if len(words) > 6:
        return False
    starters = ("dan ", "bagaimana ", "berapa ", "siapa ", "apakah ", "lama ")
    pronouns = ("itu", "tersebut", "ini", "nya", "lagi")
    return any(q.startswith(s) for s in starters) or any(p in q for p in pronouns)


def run():
    records = load_dataset(DATASET)
    # Ambil skenario follow-up (pendek, diawali konjungsi/kata tanya)
    followups = [r for r in records if is_short_followup(r["question"])]
    print(f"Total skenario: {len(records)}")
    print(f"Skenario follow-up teridentifikasi: {len(followups)}")

    correct = 0
    total = 0
    details = []

    for fr in followups[:30]:  # batasi 30 untuk kecepatan demo
        followup_q = fr["question"]
        expected_sop = (fr.get("sop_ids") or [])
        expected_answer = fr.get("expected_answer", "")

        # Cari parent question: skenario non-followup dengan expected_sop_ids yang sama
        parent = None
        for r in records:
            if is_short_followup(r["question"]):
                continue
            r_sops = set(r.get("sop_ids") or [])
            if r_sops and r_sops == set(expected_sop):
                parent = r
                break

        if not parent:
            continue

        session_id = f"wp13-{parent['scenario_id']}"

        # Turn 1: parent question
        r1 = ENGINE.chat(parent["question"], session_id=session_id,
                         request_id=f"wp13-{parent['scenario_id']}-t1")
        # Turn 2: follow-up (konteks sesi harus diwarnai)
        r2 = ENGINE.chat(followup_q, session_id=session_id,
                         request_id=f"wp13-{parent['scenario_id']}-t2")

        # Follow-up harus menggunakan service dari konteks (turn 1)
        ctx_service = r2["intent"].get("service")
        ctx_is_followup = r2["intent"].get("is_followup")
        ctx_sops = [e.get("document_id") for e in r2["evidence"]]

        # Apakah follow-up mengembalikan jawaban yang sesuai (mengandung expected_answer)
        answer_ok = expected_answer.lower() in r2["answer"].lower() if expected_answer else False
        # Apakah SOP yang di-retrieve sama dengan expected
        sop_ok = any(s in expected_sop for s in ctx_sops) if expected_sop else False

        total += 1
        if answer_ok:
            correct += 1

        details.append({
            "parent": parent["question"][:50],
            "followup": followup_q,
            "expected_sop": expected_sop,
            "actual_sops": ctx_sops[:3],
            "expected_answer": expected_answer[:50],
            "actual_answer": r2["answer"][:80],
            "intent": r2["intent"]["intent"],
            "service": ctx_service,
            "is_followup": ctx_is_followup,
            "answer_ok": answer_ok,
            "sop_ok": sop_ok,
        })

    print("\n=== Hasil Multi-Turn (terbatas 30 skenario follow-up) ===")
    print(f"Total dievaluasi: {total}")
    print(f"Jawaban follow-up benar: {correct}")
    print(f"Akurasi follow-up: {correct/max(total,1):.2%}")

    print("\n--- Detail (10 pertama) ---")
    for d in details[:10]:
        mark = "✓" if d["answer_ok"] else "✗"
        print(f"  {mark} FU: {d['followup'][:45]}")
        print(f"      Parent: {d['parent'][:45]}")
        print(f"      Expected: {d['expected_answer']} | Actual: {d['actual_answer']}")
        print(f"      Intent: {d['intent']} | Service: {d['service']} | Followup: {d['is_followup']} | SOP OK: {d['sop_ok']}")

    return correct, total, details


if __name__ == "__main__":
    run()
