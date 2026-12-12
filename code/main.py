"""Plan every request: python3 code/main.py. Add --offline to replay saved replies without a key."""
import argparse
import csv
from pathlib import Path

import agent
import data
import tools
from llm import Gemini

COLUMNS = ("case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json", "creative_recommendations_json",
           "comparisons_json", "evidence_refs_json", "rationale")
BATCH = 5


def solve(client, requests):
    """Batched first, then one retry alone for anything unfinished, then an openly labelled rules-only answer."""
    rows, retry = {}, []
    for i in range(0, len(requests), BATCH):
        done = agent.run_session(client, requests[i:i + BATCH])
        rows |= {c.case_id: c.row for c in done.values() if c.row}
        retry += [r for r in requests[i:i + BATCH] if r["case_id"] not in rows]
        print(f"{len(rows)} filed, {len(retry)} to retry, {client.remaining()} calls left today", flush=True)
    for r in retry:
        case = agent.run_session(client, [r])[r["case_id"]]
        rows[r["case_id"]] = case.row or tools.fallback_row(case)
        print(f"retry {r['case_id']}: {'filed' if case.row else 'rules-only fallback'}", flush=True)
    return [rows[r["case_id"]] for r in requests]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", action="store_true", help="run the 37 worked samples instead of the scored requests")
    p.add_argument("--limit", type=int, help="only the first N requests")
    p.add_argument("--cases", nargs="+", help="only these case ids")
    p.add_argument("--offline", action="store_true", help="replay saved replies, never call the API")
    p.add_argument("--model", default="gemini-3.5-flash-lite")
    p.add_argument("--out", type=Path, help="default: output.csv for a full run, logs/trial.csv for a partial one")
    a = p.parse_args()
    root = data.DATASET.parent
    a.out = a.out or (root / "logs" / "trial.csv" if a.samples or a.limit or a.cases else root / "output.csv")
    a.out.parent.mkdir(exist_ok=True)
    requests = list(data.requests("sample_marketing_requests.csv" if a.samples else "marketing_requests.csv").values())
    requests = [r for r in requests if not a.cases or r["case_id"] in a.cases][:a.limit]
    rows = solve(Gemini(a.model, a.offline), requests)
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {a.out}")


if __name__ == "__main__":
    main()
