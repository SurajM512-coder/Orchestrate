"""Run: python3 code/test_trust.py. Margins are proved by applying them, across all 500 requests."""
import data
import plan
import trust

REQS = data.requests()


def solve(case_id, excluded=None):
    req = REQS[case_id]
    ev = data.evidence(req)
    rows = plan.metrics(ev, excluded_ads=excluded)
    return ev, rows, plan.allocate(rows, req["budget_usd"])[0]


def solvable():
    for case_id in REQS:
        try:
            yield case_id, *solve(case_id)
        except ValueError:  # net_value requests whose unit value is stated only in the question
            pass


def test_unsigned_and_old_reports_are_rejected():
    labels = {x["source_id"]: x for x in trust.judge(data.evidence(REQS["case_164"]))}
    assert any(x["label"] == "reject" and "unsigned" in x["reason"] for x in labels.values())
    for case_id in REQS:
        ev = data.evidence(REQS[case_id])
        believed = [(x["ad_variant_id"], x["scope_id"], x["measures"]) for x in trust.judge(ev) if x["label"] == "believe"]
        runs = sum(len(s["deliveries"]) for s in ev["scopes"] if s["eligible"])
        assert len(believed) <= 2 * runs, case_id  # at most one outcome and one secondary report per delivery


def test_invalid_test_funds_the_original():
    ev, rows, _ = solve("case_52")
    ref = trust.referee(ev, rows)
    assert ref["original_ad"] == "ad_71" and ref["batch_outside_the_test_scope"]
    assert ref["changed"] == ["opening line added to the copy"]
    excluded = trust.rejected_ads(ref, valid=False)
    assert excluded == {"ad_167"} and not trust.rejected_ads(ref, valid=True)
    assert {a["ad_variant_id"] for a in solve("case_52", dict.fromkeys(excluded, "invalid test"))[2]} == {"ad_71"}


def test_clean_batches_are_pooled():
    ev, rows, got = solve("case_107")
    ref = trust.referee(ev, rows)
    treatment = ref["arms"][1]
    assert len(treatment["batches"]) == 2 and not ref["batch_outside_the_test_scope"]
    assert [r["qualifying_outcomes"] for r in treatment["results"]] == [168]
    assert {a["ad_variant_id"] for a in got} == {"ad_156"} and ref["odds_gap_is_chance"] < 0.001


def test_bundled_changes_get_no_single_credit():
    several = 0
    for case_id, ev, rows, _ in solvable():
        ref = trust.referee(ev, rows)
        if ref:
            assert ref["changed"], case_id
            several += len(ref["changed"]) > 1
            single = ref["changed"][0] in ("opening line added to the copy", "CTA") and len(ref["changed"]) == 1
            assert ("alone" in ref["credit"]) == single, case_id
    assert several >= 20


def test_chance():
    a, b = ({"spend_usd": 100, "qualifying_outcomes": n} for n in (10, 10))
    assert trust._chance(a, b) == 1
    assert trust._chance(a | {"qualifying_outcomes": 5}, b | {"qualifying_outcomes": 0}) == round(2 / 32, 4)


def test_margins_are_exact():
    checked = 0
    for case_id, ev, rows, got in solvable():
        index = {(r["ad_variant_id"], r["scope"]["scope_id"]): r for r in rows}
        for f in trust.flips(ev, rows, got):
            r = index[f["ad_variant_id"], f["scope"]["scope_id"]]
            s = r["secondary"]
            if f["state"] == "blocked":
                continue
            step, meets = (1 if s["operator"] == "<=" else -1), plan.COMPARE[s["operator"]]
            n = f["adverse_events_until_limit_fails"]
            passes = [meets((s["numerator"] + step * k) * 100, s["limit"] * s["denominator"]) for k in (n - 1, n)]
            assert passes == [True, False], case_id
            if f["next_best"]:
                rival = index[f["next_best"]["ad_variant_id"], f["next_best"]["scope"]["scope_id"]]
                lost, target = f["next_best"]["outcomes_lost_until_it_wins"], plan.return_per_dollar(rival)
                net = r["primary"]["name"] == "net_value"
                unit = (r["primary"]["value"] + r["spend_usd"]) / r["qualifying_outcomes"] if net else 1
                rate = lambda k: ((r["qualifying_outcomes"] - k) * unit - (r["spend_usd"] if net else 0)) / r["spend_usd"]
                assert rate(lost - 1) >= target - 1e-9 > rate(lost) - 1e-9, case_id
            checked += 1
    assert checked > 500


def test_naive_plan_explains_every_refusal():
    differs = 0
    for case_id, _, rows, got in solvable():
        refused = trust.naive(rows, REQS[case_id]["budget_usd"], got)["refused"]
        assert all(x["why_not"] for x in refused), case_id
        differs += bool(refused)
    assert differs > 300


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
