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


def solve(client, requests, finish=False, second=None):
    """Batched first, then one retry alone for anything unfinished, then an openly labelled rules-only answer.

    A filed answer that rests on a doubtful judgement is redone alone by the `second` model under stricter checks.
    A spent quota or an outage pauses the run: the same command resumes it. `finish` labels the rest instead.
    """
    rows, retry, doubtful = {}, [], []
    try:
        for i in range(0, len(requests), BATCH):
            done = agent.run_session(client, requests[i:i + BATCH])
            rows |= {c.case_id: c.row for c in done.values() if c.row}
            retry += [r for r in requests[i:i + BATCH] if r["case_id"] not in rows]
            doubtful += [c for c in done.values() if c.row and c.doubt]
            print(f"{len(rows)} filed, {len(retry)} to retry, {client.remaining()} calls left today", flush=True)
        for r in retry:
            case = agent.run_session(client, [r])[r["case_id"]]
            rows[r["case_id"]] = case.row or tools.fallback_row(case)
            doubtful += [case] if case.row and case.doubt else []
            print(f"retry {r['case_id']}: {'filed' if case.row else 'rules-only fallback'}", flush=True)
        for case in doubtful if second else ():
            again = agent.run_session(second, [case.request], strict=True)[case.case_id]
            rows[case.case_id] = again.row or case.row
            print(f"second model on {case.case_id}, because {case.doubt}: {'refiled' if again.row else 'first answer kept'}", flush=True)
    except RuntimeError as e:
        print(f"paused with {len(rows)} of {len(requests)} done: {type(e).__name__}: {str(e)[:200]}", flush=True)
        if not finish:
            return [rows[r["case_id"]] for r in requests if r["case_id"] in rows]
    return [rows.get(r["case_id"]) or tools.fallback_row(tools.Case(r)) for r in requests]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", action="store_true", help="run the 37 worked samples instead of the scored requests")
    p.add_argument("--limit", type=int, help="only the first N requests")
    p.add_argument("--cases", nargs="+", help="only these case ids")
    p.add_argument("--offline", action="store_true", help="replay saved replies, never call the API")
    p.add_argument("--finish", action="store_true", help="if the quota or the service stops the run, label the rest as rules-only")
    p.add_argument("--model", default="gemini-3.5-flash-lite")
    p.add_argument("--second", default="gemini-3.1-flash-lite", help="redoes answers that rest on a doubtful judgement")
    p.add_argument("--out", type=Path, help="default: output.csv for a full run, logs/trial.csv for a partial one")
    a = p.parse_args()
    root = data.DATASET.parent
    a.out = a.out or (root / "logs" / "trial.csv" if a.samples or a.limit or a.cases else root / "output.csv")
    a.out.parent.mkdir(exist_ok=True)
    requests = list(data.requests("sample_marketing_requests.csv" if a.samples else "marketing_requests.csv").values())
    requests = [r for r in requests if not a.cases or r["case_id"] in a.cases][:a.limit]
    rows = solve(Gemini(a.model, a.offline), requests, a.finish, Gemini(a.second, a.offline))
    if len(rows) < len(requests):
        raise SystemExit("nothing written: run the same command again to resume")
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {a.out}, {sum(r['rationale'].startswith(tools.RULES_ONLY) for r in rows)} of them rules-only")


if __name__ == "__main__":
    main()
