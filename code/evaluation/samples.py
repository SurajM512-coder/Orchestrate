"""Score a sample run against the worked answers: python3 code/evaluation/samples.py logs/trial.csv"""
import csv
import json
import sys
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "dataset"


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def money(row):
    return {(a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])) for a in json.loads(row["allocations_json"])}


def check(ours, worked):
    """Differences a reader would care about. Wording is compared by eye, not by this script."""
    out = []
    if money(ours) != money(worked) or float(ours["unallocated_budget_usd"]) != float(worked["unallocated_budget_usd"]):
        out.append(f"allocation {sorted(money(ours))} should be {sorted(money(worked))}")
    if "rules only" in ours["rationale"]:
        out.append("agent did not finish")
    for col in ("comparisons_json", "creative_recommendations_json"):
        mine, theirs = (json.loads(r[col]) for r in (ours, worked))
        kinds = [sorted(str(x.get("status")) for x in v) for v in (mine, theirs)]
        if kinds[0] != kinds[1]:
            out.append(f"{col}: {kinds[0]} but the worked answer has {kinds[1]}")
    return out


if __name__ == "__main__":
    ours, worked = read(sys.argv[1]), read(DATASET / "sample_output.csv")
    results = {c: check(r, worked[c]) for c, r in ours.items()}
    for c, problems in results.items():
        print(c, "match" if not problems else "; ".join(problems))
    print(f"{sum(not p for p in results.values())} of {len(results)} match")
