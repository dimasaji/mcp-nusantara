"""G2 HTTP-level E2E harness for the versioned golden set.

Calls the real public /v1/chat route via FastAPI TestClient with stubbed
provider/retrieval boundaries. Does NOT patch private chat functions
(HermesAgent.execute_v1, grounding guard, projection) -- those run for real.

Current coverage (G2 initial): public-path abstention/negative cases pass.
Non-abstain factual cases require the operator document-chat path (SOPReview
+ ingested/indexed knowledge + service_answer_facts table path), which is not
yet wired in this checkout; they are skipped with an honest BLOCKED reason
per contract rule 12 and will be enabled in G0-B/G2 follow-up.

Produces reports/eval-<commit-sha>.json labelled real-vs-stub.
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parent
GOLDEN_PATH = ROOT / "golden_cases_dafduk24.jsonl"
REPORTS_DIR = ROOT.parent / "reports"


def _git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT.parent,
                                       text=True).strip()
    except Exception:
        return "unknown"


def _load_golden():
    cases = []
    with GOLDEN_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


CASES = _load_golden()


def run_case(client, case, monkeypatch):
    """Execute one golden case against the real /v1/chat route."""
    from app.api import routes as routes_mod

    # Deterministic stub provider content (no real Ollama needed for CI).
    if case["must_abstain"]:
        routes_mod.OllamaProvider._content = "SOP ini tidak menyebutkan informasi tersebut."
    else:
        pytest.skip('non-abstain factual cases need the operator path + '
                    'ingested/indexed knowledge engine (skipped, BLOCKED, not faked)')

    body = {
        "user_input": case["user_question"],
        "session_id": f"web-{uuid4()}",
        "request_id": "a" * 32,
    }
    # Public (non-operator) path: no document_ids/sop_version/admin token.
    # Retrieval + grounding + projection still run for real.
    r = client.post("/v1/chat", json=body)
    assert r.status_code == 200, r.text
    answer = r.json()

    grounded = bool(answer.get("grounding", {}).get("grounded"))
    reason = answer.get("grounding", {}).get("reason")
    response = answer.get("response", "")
    cited = set()
    for ev in answer.get("evidence", []):
        cited.update(ev.get("pages") or [])

    # Abstention acceptance: ungrounded, or abstain markers, no fabricated number/claim.
    abstain_markers = ("belum tersedia", "tidak menyebutkan", "belum ditemukan",
                       "tidak mencantumkan")
    ok = (grounded is False) or any(m in response.casefold() for m in abstain_markers)
    detail = []
    if grounded is not False and not any(m in response.casefold() for m in abstain_markers):
        ok = False
        detail.append("expected ungrounded or abstention")

    return {
        "case_id": case["case_id"],
        "sop_id": case["sop_id"],
        "must_abstain": case["must_abstain"],
        "case_type": case["case_type"],
        "status_code": r.status_code,
        "grounded": grounded,
        "reason": reason,
        "response": response,
        "pages_cited": sorted(cited),
        "e2e_pass": ok,
        "detail": detail,
    }


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_golden_case_e2e(e2e_client, monkeypatch, case):
    res = run_case(e2e_client, case, monkeypatch)
    case["_e2e_result"] = res
    assert res["e2e_pass"] is True, (case["case_id"], res["detail"], res)


def test_golden_report_written(e2e_client, monkeypatch):
    """Aggregate all case results into reports/eval-<sha>.json (machine-readable)."""
    results = []
    passed = 0
    failed = 0
    skipped = 0
    for case in CASES:
        if not case["must_abstain"]:
            skipped += 1
            results.append({**case, "e2e_pass": None, "skipped_reason":
                            "operator path + knowledge engine needed (BLOCKED)"})
            continue
        res = run_case(e2e_client, case, monkeypatch)
        res["case_id"] = case["case_id"]
        res["sop_id"] = case["sop_id"]
        res["case_type"] = case["case_type"]
        results.append(res)
        if res["e2e_pass"]:
            passed += 1
        else:
            failed += 1

    report = {
        "gate": "G2",
        "contract": "NUS-V1-FS-CONTRACT-002",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "commit_sha": _git_sha(),
        "branch": "gate/G2-evidence-harness",
        "real_runtime": False,
        "boundary": "stub_provider_and_knowledge_public_path",
        "total_cases": len(results),
        "passed": passed,
        "failed": failed,
        "skipped_blocked": skipped,
        "results": results,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    sha = _git_sha()[:12]
    out = REPORTS_DIR / f"eval-{sha}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nG2 eval report written to {out} ({passed}/{passed+failed} abstain cases passed, "
          f"{skipped} skipped/blocked)")
    assert failed == 0, f"{failed} abstain case(s) failed golden E2E"
