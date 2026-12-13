"""Tests the evaluator itself: no false alarms on the worked samples, and planted errors must be caught.

python3 code/evaluation/test_evaluator.py [output.csv] writes evaluation/evaluator_test.md
"""
import collections
import copy
import json
import re
import sys
from pathlib import Path

import main as ev

JSON = ("allocations_json", "decision_metrics_json", "comparisons_json", "evidence_refs_json")


def unpack(row):
    return row | {k: json.loads(row[k]) for k in JSON}


def pack(row):
    return row | {k: json.dumps(row[k]) for k in JSON}


# Each error changes one row (and its trace copy) and returns False when the request gives it nothing to spoil.
def over_cap(q, r, t, f):
    for a in r["allocations_json"]:
        caps = [c for c in (f[a["ad_variant_id"], a["scope"]["scope_id"]][k] for k in ("ad_cap", "scope_cap")) if c is not None]
        if caps and min(caps) + 1 <= float(q["budget_usd"]) and r["unallocated_budget_usd"] >= 1:
            extra = min(caps) + 1 - a["allocation_usd"]
            if extra <= r["unallocated_budget_usd"]:
                a["allocation_usd"] += extra
                r["unallocated_budget_usd"] -= extra
                return True
    return False


def closed_placement(q, r, t, f):
    shut = next((k for k, x in f.items() if not x["eligible"]), None)
    if not shut or not r["allocations_json"]:
        return False
    r["allocations_json"][0] |= {"ad_variant_id": shut[0], "scope": {"scope_id": shut[1]}}


def misses_limit(q, r, t, f):
    bad = next((k for k, x in f.items() if x["eligible"] and x["pct"] is not None and not x["ok"]), None)
    if not bad or not r["allocations_json"]:
        return False
    r["allocations_json"][0] |= {"ad_variant_id": bad[0], "scope": {"scope_id": bad[1]}}


def worse_ad(q, r, t, f):
    paid = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in r["allocations_json"]}
    other = next((k for k, x in f.items() if x["eligible"] and x["ok"] and x["n"] and k not in paid), None)
    if not other or len(paid) != 1:
        return False
    r["allocations_json"][0] |= {"ad_variant_id": other[0], "scope": {"scope_id": other[1]}}


def idle_money(q, r, t, f):
    if not r["allocations_json"] or re.search("block|full-budget|fixed booking", q["question"], re.I):
        return False
    r["allocations_json"][0]["allocation_usd"] -= 10
    r["unallocated_budget_usd"] += 10


def wrong_total(q, r, t, f):
    r["unallocated_budget_usd"] += 5


def wrong_count(q, r, t, f):
    m = next((m for m in r["decision_metrics_json"] if m["qualifying_outcomes"]), None)
    if not m:
        return False
    m["qualifying_outcomes"] += 3


def flipped_check(q, r, t, f):
    m = next((m for m in r["decision_metrics_json"] if m["secondary"]["value"] is not None), None)
    if not m:
        return False
    m["secondary"]["meets_limit"] = not m["secondary"]["meets_limit"]


def invented_price(q, r, t, f):
    r["rationale"] += " Each one cost $987.65."


def future_report(q, r, t, f):
    late = next((i for i, d in ev.DATED.items() if d and d > q["as_of"]), None)
    if not late:
        return False
    r["evidence_refs_json"].append({"source_id": late, "detail": "x"})


def ghost_source(q, r, t, f):
    r["evidence_refs_json"].append({"source_id": "outcome-report_999999", "detail": "x"})


def ignores_test(q, r, t, f):
    if not any(c["status"] == "analyzed" for c in r["comparisons_json"]):
        return False
    r["comparisons_json"] = [c for c in r["comparisons_json"] if c["status"] != "analyzed"]


def skips_test_notes(q, r, t, f):
    if "referee_test" not in {c["name"] for c in t["calls"]}:
        return False
    t["calls"] = [c for c in t["calls"] if c["name"] != "referee_test"]


def two_ad_test(q, r, t, f):
    c = next((c for c in r["comparisons_json"] if c["status"] == "proposed" and not any(x["status"] == "analyzed" for x in r["comparisons_json"])), None)
    if not c:
        return False
    c["arms"] = ["ad_01", "ad_02"]


def hides_deck(q, r, t, f):
    if "performance deck" not in q["question"]:
        return False
    r["rationale"] = " ".join(s for s in re.split(r"(?<=[.!?;])\s+", r["rationale"]) if "deck" not in s.lower()) or "Fund it."


def approves_both(q, r, t, f):
    if not any("handoff for both" in x["note"] for x in f.values()):
        return False
    flags = next((c["args"].get("approvals") or [] for c in reversed(t["calls"]) if c["name"] == "calculate"), [])  # the one that counts
    if all(a["meets"] for a in flags):  # the agent made this mistake itself, and it is already reported
        return False
    for a in flags:
        a["meets"] = True


ERRORS = (over_cap, closed_placement, misses_limit, worse_ad, idle_money, wrong_total, wrong_count, flipped_check, invented_price,
          future_report, ghost_source, ignores_test, skips_test_notes, two_ad_test, hides_deck, approves_both)


def main():
    samples, worked = ev.read(ev.DATASET / "sample_marketing_requests.csv"), ev.read(ev.DATASET / "sample_output.csv")
    alarms = {c: p for c, q in samples.items() if (p := [x for ps in ev.judge(q, worked[c], None).values() for x in ps])}
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ev.ROOT / "output.csv"
    requests, rows, runs = ev.read(ev.DATASET / "marketing_requests.csv"), ev.read(path), ev.traces()
    planted, caught, missed = collections.Counter(), collections.Counter(), []
    for case, q in requests.items():
        f, clean = ev.facts(q), ev.judge(q, rows[case], runs[case])
        for error in ERRORS:
            row, trace = unpack(copy.deepcopy(rows[case])), copy.deepcopy(runs[case])
            row["unallocated_budget_usd"] = float(row["unallocated_budget_usd"])
            if error(q, row, trace, f) is False:
                continue
            planted[error.__name__] += 1
            found = ev.judge(q, pack(row), trace)
            if any(set(found[s]) - set(clean[s]) for s in found):
                caught[error.__name__] += 1
            else:
                missed.append(f"{case} {error.__name__}")
    lines = ["# Can the evaluator be trusted?", "",
             f"- Worked samples flagged by mistake: {len(alarms)} of {len(samples)}" + (f" ({alarms})" if alarms else ""),
             f"- Planted errors caught: {sum(caught.values())} of {sum(planted.values())}", "",
             "| Planted error | Requests | Caught |", "| --- | --- | --- |",
             *(f"| {e.__name__.replace('_', ' ')} | {planted[e.__name__]} | {caught[e.__name__]} |" for e in ERRORS)]
    lines += ["", "Missed: " + (", ".join(missed) or "none")]
    (ev.HERE / "evaluator_test.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines)[:6000])


if __name__ == "__main__":
    main()
