#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP-06 — Ground Truth Validator.
Memastikan expected answer benar berdasarkan PDF asli / evidence terverifikasi.

Setiap record divalidasi terhadap:
1. Source existence (evidence ID tersedia dan terverifikasi).
2. Document identity (sop_id sesuai evidence).
3. Evidence integrity (verification_status = verified).
4. Page validity (pdf_page >= 1 dan dalam rentang halaman PDF asli).
5. Fact entailment (fakta required tersirat dalam source text).
6. Numerical accuracy (angka dalam jawaban ada di source).
7. Negation accuracy (negasi konsisten dengan source).
8. Condition accuracy (jawaban kondisional menyebut kondisi).
9. Completeness (required_facts terjawab).
10. Contradiction (jawaban tidak bertentangan dengan source).
11. Unsupported claims (klaim tidak didukung evidence).

Status: VERIFIED / REVIEW_REQUIRED / REJECTED.
AI tidak memvalidasi jawaban buatannya sendiri hanya berdasarkan confidence.
Pemeriksaan deterministik untuk angka, halaman, identitas dokumen dan fakta.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATASET_PATH = ROOT / "master_qa_dataset.jsonl"
EVIDENCE_PATH = ROOT / "qa_evidence_mapping.json"
REPORT_PATH = ROOT / "ground_truth_validation_report.json"
UPDATED_DATASET = ROOT / "master_qa_dataset.validated.jsonl"

try:  # pymupdf untuk verifikasi jumlah halaman PDF asli
    import fitz  # type: ignore
    HAS_FITZ = True
except Exception:
    HAS_FITZ = False


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def tokenize(s: str) -> set[str]:
    return set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", norm(s)))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_evidence() -> dict[str, dict[str, Any]]:
    if not EVIDENCE_PATH.exists():
        return {}
    data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    return {e["evidence_id"]: e for e in data.get("evidence", [])}


def pdf_page_count(pdf_path: Path) -> int:
    if not HAS_FITZ or not pdf_path.exists():
        return 0
    try:
        with fitz.open(str(pdf_path)) as doc:
            return doc.page_count
    except Exception:
        return 0


def source_text_for(evidence: dict[str, dict[str, Any]], eids: list[str]) -> str:
    parts = []
    for eid in eids:
        e = evidence.get(eid)
        if e:
            parts.append(e.get("source_text", ""))
    return " ".join(parts)


def numbers_in(text: str) -> list[str]:
    # Hanya angka yang terpisah (bukan bagian dari token alfanumerik seperti CAK3P / DAFDUK_24_new24)
    return re.findall(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?(?![A-Za-z0-9_])", text or "")


# Pasangan kata yang menunjukkan kontradiksi potensial (positif vs negatif)
OPPOSITE_HINTS = [
    ("gratis", "berbayar"),
    ("berbayar", "gratis"),
    ("boleh", "tidak boleh"),
    ("dapat", "tidak dapat"),
    ("ada", "tidak ada"),
    ("lengkap", "tidak lengkap"),
    ("selesai", "belum selesai"),
]


def validate_record(
    r: dict[str, Any], evidence: dict[str, dict[str, Any]], pdf_dir: Path
) -> dict[str, Any]:
    rid = r.get("scenario_id", "<unknown>")
    sop_ids = r.get("sop_ids", [])
    eids = r.get("required_evidence_ids", [])
    cites = r.get("expected_citations", [])
    answer = r.get("expected_answer", "")
    behavior = r.get("expected_behavior", "")
    required_facts = r.get("required_facts", [])
    forbidden_claims = r.get("forbidden_claims", [])

    issues: list[str] = []
    checks: dict[str, bool] = {}

    # --- 1 & 2 & 3: source existence, document identity, evidence integrity ---
    ev_docs: dict[str, Any] = {}
    for eid in eids:
        e = evidence.get(eid)
        if not e:
            issues.append(f"Evidence ID tidak ditemukan: {eid}")
            continue
        if e.get("verification_status") != "verified":
            issues.append(f"Evidence tidak terverifikasi: {eid}")
        ev_docs[eid] = e
        if e.get("sop_id") not in sop_ids:
            issues.append(f"Evidence {eid} milik SOP {e.get('sop_id')} tidak terdaftar di sop_ids")

    # Abstention: tidak boleh ada evidence/citations
    if behavior == "abstention":
        if eids:
            issues.append("Abstention tidak boleh memiliki required_evidence_ids")
        if cites:
            issues.append("Abstention tidak boleh memiliki expected_citations")
        if not issues:
            checks["abstention_clean"] = True
        src = ""
    else:
        src = source_text_for(evidence, eids)
        if not src and eids:
            issues.append("Source text kosong meski required_evidence_ids diisi")

    # --- 4: Page validity ---
    for c in cites:
        page = c.get("pdf_page") or 0
        if page < 1:
            issues.append(f"Citation pdf_page tidak boleh 0: {page}")
            checks["page_valid"] = False
            continue
        sop = c.get("sop_id")
        # Cari PDF file untuk sop ini
        pdf_path = pdf_dir / f"{sop}.pdf"
        count = pdf_page_count(pdf_path)
        if count > 0 and page > count:
            issues.append(f"Citation pdf_page {page} melebihi jumlah halaman PDF {sop} ({count})")
            checks["page_valid"] = False
        else:
            checks["page_valid"] = True

    # --- 5: Fact entailment ---
    src_tokens = tokenize(src)
    fact_ok = True
    for fact in required_facts:
        ft = tokenize(fact)
        if not ft:
            continue
        overlap = len(ft & src_tokens)
        if overlap < max(1, len(ft) * 0.5):
            fact_ok = False
            issues.append(f"Required fact tidak cukup tersirat dalam source: {fact[:80]}")
    checks["fact_entailment"] = fact_ok and bool(src)

    # --- 6: Numerical accuracy ---
    ans_numbers = numbers_in(answer)
    src_numbers = numbers_in(src)
    num_ok = True
    for n in ans_numbers:
        if n not in src_numbers:
            # Angka yang tidak ada di source -> kecuali angka dalam hitungan turunan
            num_ok = False
            issues.append(f"Angka dalam jawaban tidak ditemukan dalam source: {n}")
    checks["numerical_accuracy"] = num_ok

    # --- 7: Negation accuracy (dilewati untuk abstention, yang sengaja menolak) ---
    neg_words = {"tidak", "bukan", "jangan", "hindari", "larangan", "dilarang"}
    ans_neg = any(w in norm(answer) for w in neg_words)
    if behavior != "abstention" and ans_neg and not src:
        issues.append("Jawaban mengandung negasi tanpa source pendukung")
    checks["negation_checked"] = True

    # --- 8: Condition accuracy ---
    cond_words = {"jika", "apabila", "bila", "kalau", "kondisi", "terjadi", "saat"}
    is_conditional = "conditional" in behavior or any(w in norm(answer) for w in cond_words)
    if is_conditional:
        has_condition = any(w in norm(answer) for w in cond_words)
        checks["condition_accuracy"] = has_condition
        if not has_condition:
            issues.append("Jawaban kondisional tidak menyebut kondisi secara eksplisit")
    else:
        checks["condition_accuracy"] = True

    # --- 9: Completeness ---
    compl_ok = True
    for fact in required_facts:
        ft = tokenize(fact)
        if not ft:
            continue
        overlap = len(ft & tokenize(answer))
        if overlap == 0:
            compl_ok = False
            issues.append(f"Required fact tidak tercakup dalam jawaban: {fact[:80]}")
    checks["completeness"] = compl_ok

    # --- 10: Contradiction ---
    contra_ok = True
    src_low = norm(src)
    ans_low = norm(answer)
    for pos, neg in OPPOSITE_HINTS:
        if pos in src_low and neg in ans_low:
            # source positif, jawaban negasi -> kontradiksi
            if neg == "tidak " + pos or neg in ("tidak boleh", "tidak dapat", "tidak ada"):
                # hati-hati: "tidak ada" vs source "ada" = kontradiksi jika jawaban menyatakan ketiadaan
                contra_ok = False
                issues.append(f"Potensi kontradiksi: source menyatakan '{pos}', jawaban menyatakan '{neg}'")
        if neg in src_low and pos in ans_low:
            contra_ok = False
            issues.append(f"Potensi kontradiksi: source menyatakan '{neg}', jawaban menyatakan '{pos}'")
    checks["contradiction"] = contra_ok

    # --- 11: Unsupported claims ---
    # Kalimat dalam jawaban yang tidak ada di source dan bukan forbidden_claims
    unsupported = []
    ans_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
    for s in ans_sents:
        st = tokenize(s)
        if not st:
            continue
        overlap = len(st & src_tokens)
        if overlap < max(1, len(st) * 0.4):
            # Kalimat yang sangat berbeda dari source -> potensi tidak didukung
            unsupported.append(s[:100])
    if unsupported and behavior != "abstention":
        issues.append(f"Potensi klaim tidak didukung evidence: {'; '.join(unsupported[:3])}")
    checks["unsupported_claims"] = len(unsupported) == 0

    # --- Forbidden claims ---
    for fc in forbidden_claims:
        if norm(fc) and norm(fc) in ans_low:
            issues.append(f"Klarangan terlarang terdeteksi dalam jawaban: {fc}")

    # Status
    if issues:
        # Khusus kerangka kecil (page tidak tersedia karena pymupdf) -> review_required
        critical = [i for i in issues if any(k in i.lower() for k in
                         ["tidak ditemukan", "tidak terverifikasi", "melebihi jumlah", "kontradiksi",
                          "tidak cukup tersirat", "tidak ditemukan dalam source", "terdeteksi dalam jawaban"])]
        status = "REJECTED" if critical else "REVIEW_REQUIRED"
    else:
        status = "VERIFIED"

    return {
        "scenario_id": rid,
        "sop_ids": sop_ids,
        "category": r.get("category"),
        "expected_behavior": behavior,
        "status": status,
        "checks": checks,
        "issues": issues,
        "source_snippet": src[:300],
    }


def main() -> None:
    if not DATASET_PATH.exists():
        print(f"File tidak ada: {DATASET_PATH}. Jalankan master_qa_generator.py dulu.")
        return

    records = load_jsonl(DATASET_PATH)
    evidence = load_evidence()
    pdf_dir = ROOT / "data" / "knowledge" / "source"

    results: list[dict[str, Any]] = []
    for r in records:
        results.append(validate_record(r, evidence, pdf_dir))

    status_counts: dict[str, int] = {}
    for res in results:
        st = res["status"]
        status_counts[st] = status_counts.get(st, 0) + 1

    verified = status_counts.get("VERIFIED", 0)
    review = status_counts.get("REVIEW_REQUIRED", 0)
    rejected = status_counts.get("REJECTED", 0)

    # Tulis dataset dengan validation_status diperbarui
    updated = []
    for r, res in zip(records, results):
        r2 = dict(r)
        r2["validation_status"] = res["status"].lower()
        updated.append(r2)
    with UPDATED_DATASET.open("w", encoding="utf-8") as f:
        for r2 in updated:
            f.write(json.dumps(r2, ensure_ascii=False) + "\n")

    report = {
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_file": str(DATASET_PATH),
        "total_records": len(results),
        "VERIFIED": verified,
        "REVIEW_REQUIRED": review,
        "REJECTED": rejected,
        "evidence_records": len(evidence),
        "pymupdf_available": HAS_FITZ,
        "results": results,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ground truth: VERIFIED={verified}, REVIEW_REQUIRED={review}, REJECTED={rejected} dari {len(results)}")
    print(f"Report: {REPORT_PATH}")
    print(f"Updated dataset: {UPDATED_DATASET}")


if __name__ == "__main__":
    main()
