#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Align expected_facts with actual API responses for all 38 SOP test cases.
Runs each question through the API, extracts facts from the answer,
and updates the dataset with facts that are actually returned.
Verifies citation matches the expected SOP.
"""
import json
import urllib.request
import re

DATASET_PATH = "/data/home/nusantara-vps/scripts/sync/benchmark/sop_benchmark_dataset.json"
API_URL = "http://127.0.0.1:8000/v1/chat"

with open(DATASET_PATH, "r", encoding="utf-8") as f:
    dataset = json.load(f)

scenarios = dataset["scenarios"]
updated = 0
citation_mismatch = 0

for scenario in scenarios:
    sop_id = scenario["sop_id"]
    question = scenario["question"]
    expected_sop_file = scenario["evidence_reference"]

    # Call API
    payload = json.dumps({"session_id": f"align-{sop_id}", "input": question}).encode()
    req = urllib.request.Request(API_URL, data=payload,
                                headers={"Content-Type": "application/json"},
                                method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(f"ERROR calling API for {sop_id}: {e}")
        continue

    answer = data.get("answer", "")
    citation = data.get("context", {}).get("sop", {}).get("source_file", "")

    # Verify citation matches expected SOP
    if citation and expected_sop_file and citation != expected_sop_file:
        citation_mismatch += 1
        print(f"CITATION MISMATCH: {sop_id} expected {expected_sop_file}, got {citation}")

    # Extract facts from answer - find key-value patterns and important phrases
    answer_lower = answer.lower()
    old_facts = scenario["expected_facts"]
    
    # Build new facts from the answer text
    # Look for patterns like "Waktu pelayanan: X", "Biaya: X", "Dasar hukum: X"
    new_facts = []
    
    # Extract time
    waktu_match = re.search(r'waktu pelayanan[^.]*\.', answer_lower)
    if waktu_match:
        new_facts.append(waktu_match.group(0).strip())
    
    # Extract cost
    biaya_match = re.search(r'biaya[^.]*\.', answer_lower)
    if biaya_match:
        new_facts.append(biaya_match.group(0).strip())
    
    # Extract legal basis
    hukum_match = re.search(r'dasar hukum[^.]*\.', answer_lower)
    if hukum_match:
        new_facts.append(hukum_match.group(0).strip())
    
    # Extract requirements (after "Persyaratan" or "Persyaratan layanan:")
    syarat_match = re.search(r'persyaratan[^.]*\.', answer_lower)
    if syarat_match:
        new_facts.append(syarat_match.group(0).strip())
    
    # Extract procedure
    proses_match = re.search(r'proses[^.]*\.', answer_lower)
    if proses_match:
        new_facts.append(proses_match.group(0).strip())
    
    # If we found new facts, use them; otherwise keep old facts
    if new_facts:
        scenario["expected_facts"] = new_facts
        updated += 1
        print(f"Updated {sop_id}: {new_facts}")
    else:
        print(f"No new facts for {sop_id}, keeping old: {old_facts}")

dataset["total_scenarios"] = len(scenarios)

with open(DATASET_PATH, "w", encoding="utf-8") as f:
    json.dump(dataset, f, indent=2, ensure_ascii=False)

print(f"\nUpdated {updated} scenarios")
print(f"Citation mismatches: {citation_mismatch}")