"""Run: python3 code/test_plan.py. Checks the calculations against the 37 worked samples."""
import csv
import json

import data
import plan

KEYS = ("name", "value", "unit", "status")


def alloc_set(items):
    return {(a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])) for a in items}


def test_samples():
    reqs = data.requests("sample_marketing_requests.csv")
    with open(data.DATASET / "sample_output.csv", encoding="utf-8", newline="") as f:
        worked = list(csv.DictReader(f))
    bad = []
    for want in worked:
        req = reqs[want["case_id"]]
        rows = plan.metrics(data.evidence(req))
        got, left = plan.allocate(rows, req["budget_usd"])
        if alloc_set(got) != alloc_set(json.loads(want["allocations_json"])) or left != float(want["unallocated_budget_usd"]):
            bad.append((want["case_id"], "allocation", got, left, want["allocations_json"], want["unallocated_budget_usd"]))
        mine = {(r["ad_variant_id"], r["scope"]["scope_id"]): r for r in rows}
        for m in json.loads(want["decision_metrics_json"]):
            r = mine.get((m["ad_variant_id"], m["scope"]["scope_id"]))
            for side in ("primary", "secondary"):
                keys = KEYS + (("limit", "meets_limit") if side == "secondary" else ())
                if not r or any(r[side][k] != m[side][k] for k in keys):
                    bad.append((want["case_id"], side, r and r[side], m[side]))
    for b in bad:
        print(*b, sep="\n   ")
    assert not bad, f"{len(bad)} mismatches"


def test_no_future_evidence():
    for name in ("marketing_requests.csv", "sample_marketing_requests.csv"):
        for req in data.requests(name).values():
            ev = data.evidence(req)
            for scope in ev["scopes"] + data.peers(req):
                dated = scope.get("limits", []) + [r for d in scope["deliveries"] for k in
                        ("outcomes", "secondary", "ab_tests", "video_segments") for r in d[k]]
                assert all(r["reported_on"] <= req["as_of"] for r in dated), req["case_id"]


def row(ad, scope, spend, outcomes, scope_cap=None, ad_cap=None):
    return {"ad_variant_id": ad, "scope": {"scope_id": scope}, "spend_usd": spend, "qualifying_outcomes": outcomes,
            "primary": {"name": "cost_per_outcome"}, "scope_cap_usd": scope_cap, "ad_cap_usd": ad_cap, "blockers": []}


def test_caps_and_blocks():
    rows = [row("a", "s1", 10, 10, 100, 72), row("b", "s2", 10, 5, 100, 53)]
    got, left = plan.allocate(rows, 125, {"ad_ids": ["a", "b"], "usd": 110})
    assert alloc_set(got) == {("a", "s1", 72), ("b", "s2", 38)} and left == 15

    req = {"case_id": "t", "objective": "max_confirmed_outcomes", "budget_usd": "160"}
    got, left, _ = plan.best_block([row("a", "s", 1453.08, 108, 160, 150), row("b", "s", 1453.08, 156, 160, 71)], req)
    assert alloc_set(got) == {("a", "s", 150)} and left == 10  # 11 outcomes beats 7

    req |= {"objective": "net_value", "outcome_value_usd": "", "incentive_cost_usd": "1"}
    got, left, _ = plan.best_block([row("a", "s", 100, 10, 160, 100)], req, {"a": 5})
    assert got == [] and left == 160  # 10 x $4 does not cover the $100 block


def test_cents_and_zero_spend():
    # 68.9 - 38.9 - 16.33 - 13.67 leaves float dust, which must not become a $0 funding line.
    rows = [row(str(i), str(i), 10, 10 - i, None, cap) for i, cap in enumerate((38.9, 16.33, 13.67, 5))]
    got, left = plan.allocate(rows, 68.9)
    assert len(got) == 3 and left == 0
    # With no historical spend there is no rate to project a block from.
    req = {"case_id": "t", "objective": "max_confirmed_outcomes", "budget_usd": "10"}
    assert plan.best_block([row("a", "s", 0, 3, None, 5)], req) == ([], 10, [])


def test_unsigned_export_never_wins():
    signed = {"reported_on": "2026-01-26", "count": 23, "measurement_definition": "Signed seven-day reconciliation."}
    export = {"reported_on": "2026-01-29", "count": 27, "measurement_definition": "Operational dashboard export."}
    assert data.latest([signed, export]) is signed


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
