import json
with open('results/master_benchmark_results.jsonl') as f:
    for line in f:
        r = json.loads(line)
        if r.get('status') == 'REVIEW_REQUIRED':
            print(f"{r['scenario_id']}: {r['question'][:70]}...")
            print(f"  Missing: {r.get('deterministic_check', {}).get('facts_missing', [])}")
            print()
PYEOF
python3 check_results.py
