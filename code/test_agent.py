"""Run: python3 code/test_agent.py. A fake model drives the real loop and tools, so no API call is made."""
import io
import json
import tempfile
import urllib.error
from pathlib import Path

import agent
import data
import llm
import main
import tools

REQS = data.requests()


def turn(*calls):
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": n, "args": a}, "thoughtSignature": "sig"} for n, a in calls]}}],
        "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}


def client(replies, folder, **kw):
    replies = iter(replies)
    return llm.Gemini("gemini-3.5-flash-lite", store=folder, post=lambda m, b: next(replies), sleep=lambda s: None, **kw)


def fresh(case_id, *steps, strict=False):
    """A case after running the given tool calls, which must all succeed."""
    cases = {case_id: tools.Case(REQS[case_id], strict)}
    cases[case_id].show(tools.open_case(cases[case_id]))
    for name, args in steps:
        out = tools.call(cases, name, args | {"case_id": case_id})
        assert "error" not in out, out
    return cases


GOOD = {"asks": ["which ad to fund", "a clean comparison"],
        "rationale": "Fund ad_71 in Nashik at $7.34 per verified purchase. The $2.47 refill batch held repeat shoppers, so the new "
                     "line earns no credit until a clean retest settles.",
        "evidence": [{"source_id": "delivery_623", "detail": "Refill batch with repeat shoppers, kept out of the test."}],
        "creative_recommendations": [{"ad_variant_id": "ad_71", "element": "storefront photo", "proposed_change": "Show the top 76% only",
                                      "reference": "top 76% of its height", "reason": "The lower part shows another store.", "source_id": "ad_71"}],
        "comparisons": [
            {"status": "analyzed", "arms": ["arm_01", "arm_02"], "varied": ["opening line"], "held_fixed": ["media"],
             "finding": "ad_71 cost $7.34 from 48 purchases. The refill batch is not comparable, so no lift can be claimed."},
            {"status": "proposed", "arms": ["original", "new line"], "varied": ["opening line"], "held_fixed": ["audience"],
             "decision_rule": "Switch if cost falls and invalid codes stay within the limit."}]}
APPROVED = [{"ad_id": a, "meets": True, "detail": "common storefront photo"} for a in ("ad_71", "ad_167")]
INVALID = {"ab_test_valid": False, "ab_test_reason": "repeat shoppers in the refill batch", "approvals": APPROVED}
NEW_YORK_TEST = {"cost_per_arm_usd": 22, "fees_usd": 6, "start_date": "2026-01-28", "result_deadline": "2026-01-31",
                 "needed_per_arm": 15, "available_per_arm": 34, "daily_per_arm": 18, "review_days": 2}
READ = (("referee_test", {}), ("inspect_creative", {"ad_id": "ad_71"}), ("inspect_creative", {"ad_id": "ad_167"}))


def test_session_end_to_end_and_replay():
    case = {"case_id": "case_52"}
    script = [turn(*((n, case | a) for n, a in READ)),
              turn(("calculate", case | INVALID)), turn(("submit", case | GOOD))]
    with tempfile.TemporaryDirectory() as d:
        live = client(script, d)
        row = agent.run_session(live, [REQS["case_52"]], d)["case_52"].row
        assert json.loads(row["allocations_json"]) == [
            {"ad_variant_id": "ad_71", "scope": {"scope_id": "scope_191"}, "allocation_usd": 150}]
        proposed = json.loads(row["comparisons_json"])[1]
        assert "fits_budget" not in proposed  # the request never prices a test
        assert proposed["comparison_id"] is None and "\n" not in "".join(map(str, row.values()))
        assert tuple(row) == main.COLUMNS
        assert live.remaining() == 450 - 3
        # A second run needs neither the network nor a key, and gives the same answer.
        again = client([], d, offline=True)
        assert agent.run_session(again, [REQS["case_52"]], d)["case_52"].row == row
        assert all(u["replayed"] for u in again.used)


def test_submit_refuses_unsupported_claims():
    cases = fresh("case_52", *READ, ("calculate", INVALID))
    for change, expected in (
            ({"rationale": GOOD["rationale"].replace("7.34", "6.11")}, "numbers no tool returned"),
            ({"rationale": GOOD["rationale"].replace("Nashik", "Nashik, unlike ad_05,")}, "never opened"),
            ({"evidence": [{"source_id": "outcome-report_1", "detail": "x"}]}, "without opening it"),
            ({"comparisons": GOOD["comparisons"][:1]}, "propose a clean retest"),
            ({"comparisons": GOOD["comparisons"][1:]}, "report the completed A/B test"),
            ({"creative_recommendations": [{"ad_variant_id": "ad_72", "source_id": "ad_71"}]}, "inspect_creative")):
        error = tools.call(cases, "submit", GOOD | change | {"case_id": "case_52"}).get("error", "")
        assert expected in error, (expected, error)
    assert cases["case_52"].row is None and cases["case_52"].refusals == 6


def test_order_and_arguments_are_enforced():
    cases = fresh("case_52")
    ask = lambda name, **a: tools.call(cases, name, {"case_id": "case_52"} | a).get("error", "")
    assert "call calculate first" in ask("submit", **GOOD)
    assert "sign-off" in ask("calculate")
    for a in ("ad_71", "ad_167"):
        ask("inspect_creative", ad_id=a)
    assert "missing ['ad_167']" in ask("calculate", approvals=APPROVED[:1])
    assert "referee_test" in ask("calculate", approvals=APPROVED)
    assert "does not take" in ask("calculate", budget=9999)
    assert "not ads in this request" in ask("calculate", excluded_ads=[{"ad_id": "ad_05", "reason": "x"}])
    assert "unknown tool" in tools.call(cases, "calculate", {"case_id": "case_99999"})["error"]
    assert "cutoff" in ask("open_reference", delivery_id="delivery_999999")


def test_question_rules_reach_the_plan():
    value = fresh("case_36")
    assert "unit_values" in tools.call(value, "calculate", {"case_id": "case_36"})["error"]
    got = tools.call(value, "calculate", {"case_id": "case_36", "unit_values": [{"ad_id": "ad_09", "usd": 22}, {"ad_id": "ad_11", "usd": 25}]})
    assert "error" not in got and got["allocations"]

    buy = lambda ad, s, usd, n, bad, base: {"ad_id": ad, "scope_id": s, "usd": usd, "outcomes": n, "adverse": bad, "base": base}
    sea, bos = "scope_291", "scope_292"
    options = [{"name": "Seattle", "buys": [buy("ad_13", sea, 60, 12, 3, 20)]}, {"name": "Boston", "buys": [buy("ad_12", bos, 60, 8, 1, 20)]},
               {"name": "bundle", "buys": [buy("ad_13", sea, 42, 10, 1, 12), buy("ad_12", bos, 58, 7, 1, 18)]}]
    got = tools.call(fresh("case_293"), "calculate", {"case_id": "case_293", "mode": "options", "options": options})
    assert [a["allocation_usd"] for a in got["allocations"]] == [60, 60]  # 4 of 40 pooled is exactly 10%


def test_invented_rules_are_refused():
    ask = lambda cases, **a: tools.call(cases, "calculate", {"case_id": next(iter(cases))} | a).get("error", "")
    values = lambda usd: [{"ad_id": "ad_09", "usd": usd}, {"ad_id": "ad_11", "usd": 25}]
    contribution, shared = fresh("case_36"), fresh("case_82")
    assert "999" in ask(contribution, unit_values=values(999))
    assert ask(contribution, unit_values=values(22), shared_cap=None, excluded_ads=None, options=None) == ""
    for usd in (5000, 80):  # an invented cap, or a placement cap passed off as shared, never replaces the stated one
        assert "states a shared cap" in ask(shared, shared_cap={"ad_ids": ["ad_135", "ad_136"], "usd": usd})
    out = tools.call(contribution, "calculate", {"case_id": "case_36", "unit_values": values(22), "shared_cap": {"ad_ids": ["ad_09"], "usd": 5000}})
    assert out["ignored"] and contribution["case_36"].calc["rules"]["shared_cap"] is None
    assert "77" in ask(shared, min_outcomes=77, shared_cap={"ad_ids": ["ad_135", "ad_136"], "usd": 110})
    assert ask(shared, shared_cap={"ad_ids": ["ad_135", "ad_136"], "usd": 110}) == ""


def test_code_prices_and_dates_the_test():
    cases = fresh("case_50", ("calculate", {}))
    terms = {"case_id": "case_50"} | NEW_YORK_TEST
    got = tools.call(cases, "plan_test", terms)
    assert (got["estimated_cost_usd"], got["available_for_test_usd"], got["fits_budget"]) == (50, 51, True)
    assert "result on 2026-01-31" in " ".join(got["facts"]) and got["fits_deadline"]  # one delivery day, then two review days
    error = tools.call(cases, "plan_test", terms | {"cost_per_arm_usd": 9.5})["error"]
    assert "never state these values: [9.5]" in error and "22.0" in error  # the way out is in the message


def test_requests_create_duties():
    block = fresh("case_54")
    assert "one_block" in tools.call(block, "calculate", {"case_id": "case_54"})["error"]
    got = tools.call(block, "calculate", {"case_id": "case_54", "mode": "one_block"})["allocations"]
    assert [(a["ad_variant_id"], a["allocation_usd"]) for a in got] == [("ad_41", 150)]

    looks = [("inspect_creative", {"ad_id": a}) for a in ("ad_63", "ad_64")]
    judged = [{"ad_id": "ad_63", "meets": False, "detail": "Battle Royale art"}, {"ad_id": "ad_64", "meets": True, "detail": "football field"}]
    got = tools.call(fresh("case_61", *looks), "calculate", {"case_id": "case_61", "approvals": judged})
    assert [a["ad_variant_id"] for a in got["allocations"]] == ["ad_64"] and "Battle Royale art" in " ".join(got["facts"])

    assert all(tools.Case(REQS[c]).needs_approval for c in ("case_71", "case_101", "case_237", "case_303", "case_570"))
    assert not any(tools.Case(REQS[c]).needs_approval for c in ("case_36", "case_43", "case_82"))

    facts = " ".join(tools.call(fresh("case_65"), "calculate", {"case_id": "case_65"})["facts"])
    assert "288 at the step 'announcement scheduled' and 69 at 'first confirmed" in facts and "_confirmed" not in facts
    steps = list(tools._funnel(tools.Case(REQS["case_37"]), tools.Case(REQS["case_37"]).evidence["scopes"][0], "ad_98"))
    assert steps == sorted(steps)  # saved replies replay only if the text never changes order
    assert tools._ids("Outcome report 1682") == {"outcome-report_1682"}

    facts = " ".join(tools.call(fresh("case_49"), "calculate", {"case_id": "case_49"})["facts"])
    assert "others is device (mobile can be booked; desktop cannot)." in facts  # both regions hold both kinds
    mixed = tools._breakdown(tools.Case(REQS["case_90"]).evidence["scopes"])[0]
    assert "device desktop instead of mobile" in mixed and "region Chicago instead of Twin Cities" in mixed

    named = fresh("case_46", ("calculate", {}))
    answer = {"case_id": "case_46", "asks": ["benchmark"], "evidence": [],
              "rationale": "The past report is no benchmark for this client, so spend the money on ad_58 in US Eastern, the best eligible ad."}
    assert "open_reference delivery_1963" in tools.call(named, "submit", answer)["error"]
    tools.call(named, "open_reference", {"case_id": "case_46", "delivery_id": "delivery_1963"})
    promise = answer | {"rationale": answer["rationale"] + " We recommend a follow-up test."}
    assert "nobody asked" in tools.call(named, "submit", promise)["error"]
    assert "accepted" in tools.call(named, "submit", answer)


def test_client_wording_is_checked():
    def errors(case, text, *steps, **more):
        cases = fresh(case, *steps, ("calculate", more.pop("rules", {})))
        return tools.call(cases, "submit", {"case_id": case, "asks": ["where"], "evidence": [], "rationale": text, **more}), cases[case]
    look = ("open_reference", {"delivery_id": "delivery_1967"})
    text = "The old report counted clicks, so it is no benchmark. Spend the money on ad_28 in Dallas at $5.10 per household. "
    test = {"status": "proposed", "arms": ["ad_28", "ad_29"], "varied": ["ad"], "held_fixed": ["market"], "decision_rule": "Switch if cheaper."}
    assert "ad_29 is eligible" in errors("case_57", text + "Ad_29 missed eligibility.", look)[0]["error"]
    got, case = errors("case_57", text + "Ad_29 in Houston cannot be booked.", look, comparisons=[test])
    assert "accepted" in got and case.row["comparisons_json"] == "[]"  # nobody asked for a test
    assert "nobody asked" in errors("case_57", text + "We recommend a test.", look)[0]["error"]
    assert "internal ids" in errors("case_57", text + "It ran in scope_1085.", look)[0]["error"]
    assert "both counts" in errors("case_65", "Scheduling is not publishing, so fund ad_58 in US Eastern with all of the money this time around.")[0]["error"]
    assert "accepted" in errors("case_65", "Of 288 announcements scheduled only 69 were confirmed, so fund ad_58 in US Eastern with all of it.")[0]


def test_client_wording_names_real_reasons():
    def filed(case, text, *steps, rules={}, **more):
        cases = fresh(case, *steps, ("calculate", rules))
        return tools.call(cases, "submit", {"case_id": case, "asks": ["where"], "evidence": [], "rationale": text, **more}).get("error", "accepted")
    plain = "Yes, commit the last $160 to ad_41 in California, where each kept order cost $4.15. "
    assert "ad_42 failed nothing" in filed("case_43", plain + "Ad_42 failed to clear the $80 ceiling.")
    assert filed("case_43", plain + "Ad_42 also passes, but each kept order cost $7.54.") == "accepted"
    assert filed("case_43", plain + "Some ad_41 buyers failed to keep their orders.") == "accepted"
    assert "internal wording ['incumbent', 'retained_order']" in filed("case_43", plain + "The incumbent had 20 retained_order.")
    assert filed("case_43", plain + "That clears the minimum of 9 outcomes.") == "accepted"  # the client's own word

    cases = fresh("case_43", ("calculate", {}))  # wording alone never costs a correct answer its place
    for i in range(tools.MAX_REFUSALS):
        got = tools.call(cases, "submit", {"case_id": "case_43", "asks": ["x"], "evidence": [], "rationale": plain + "It is the incumbent."})
    assert got == {"accepted": "case_43"}

    test = {"status": "proposed", "varied": ["model check first"], "held_fixed": ["audience"], "decision_rule": "Switch if each kit gets cheaper."}
    kits = "Reserve ad_01 in New York City and ad_05 in Chicago first, which leaves room for the test there by the end of January."
    price = ("plan_test", NEW_YORK_TEST)
    def arms(*names, **change):
        cases = fresh("case_50", ("calculate", {}), price)
        return tools.call(cases, "submit", {"case_id": "case_50", "asks": ["test"], "evidence": [], "rationale": kits,
                                            "comparisons": [test | {"arms": list(names)} | change]}).get("error", "accepted")
    assert "two different ads" in arms("ad_01", "ad_05")
    assert arms("ad_01", "ad_01 with the check first") == "accepted"
    assert "internal wording ['primary metric']" in arms("ad_01", "check first", decision_rule="Switch if primary metric improves.")

    looks = [("inspect_creative", {"ad_id": a}) for a in ("ad_63", "ad_64")]
    judged = [{"ad_id": "ad_63", "meets": False, "detail": "Battle Royale art"}, {"ad_id": "ad_64", "meets": True, "detail": "football field"}]
    error = filed("case_61", "Fund ad_64 in this market, because it alone shows the football first session that the placement review requires.",
                  *looks, rules={"approvals": judged})
    assert "what to keep visible" in error and "propose one comparison" in error

    wait = fresh("case_58", ("referee_test", {}), ("calculate", {"ab_test_valid": True, "ab_test_reason": "exclusive roster"}))
    late = {"case_id": "case_58", "asks": ["wait"], "evidence": [], "rationale": "Texas should keep ad_131. The newer ad is unproven, because its "
            "publication checks are still pending, so wait for them before paying for it."}
    assert "settles on 2026-09-01" in tools.call(wait, "submit", late)["error"]


def test_claims_must_fit_the_plan():
    for strict in (False, True):
        loose = fresh("case_123", ("referee_test", {}), strict=strict)
        out = tools.call(loose, "calculate", {"case_id": "case_123", "ab_test_valid": False, "ab_test_reason": "randomized, but several changes"})
        assert ("error" in out) == strict and (strict or "without naming a fault" in loose["case_123"].doubt)

    cases = fresh("case_123", ("referee_test", {}), strict=True)
    ask = lambda why, valid=False: tools.call(cases, "calculate", {"case_id": "case_123", "ab_test_valid": valid, "ab_test_reason": why})
    assert "do not make a test invalid" in ask("several things changed together")["error"]
    assert ask("random, exclusive arms", True)["allocations"][0]["ad_variant_id"] == "ad_176"  # as in sample case_32
    assert "do not make a test invalid" in ask("Randomized test, but multiple changes occurred together")["error"]
    assert "error" not in ask("repeat shoppers in one batch")

    both = ("ad_204", "ad_205")
    cases = fresh("case_536", ("referee_test", {}), *(("inspect_creative", {"ad_id": a}) for a in both), strict=True)
    judge = lambda ok: tools.call(cases, "calculate", {"case_id": "case_536", "ab_test_valid": True, "ab_test_reason": "exclusive arms",
                                  "approvals": [{"ad_id": a, "meets": a in ok, "detail": "title card"} for a in both]})
    again = judge(both)["error"]
    assert "Checkout screen" in again and "solid purple" in again and "Man wearing glasses" not in again  # that scene never played
    assert judge(("ad_204",))["allocations"][0]["ad_variant_id"] == "ad_204"
    assert "error" not in judge(both)  # asked once only
    note = tools.Case(REQS["case_268"]).handoff
    stale = fresh("case_388", ("referee_test", {}), *(("inspect_creative", {"ad_id": a}) for a in ("ad_216", "ad_217")), strict=True)
    wrong = {"case_id": "case_388", "ab_test_valid": True, "ab_test_reason": "exclusive arms",
             "approvals": [{"ad_id": a, "meets": a == "ad_217", "detail": "Telugu copy"} for a in ("ad_216", "ad_217")]}
    assert "only the English body copy" in tools.call(stale, "calculate", wrong)["error"]  # the Telugu note was replaced
    assert "error" not in tools.call(stale, "calculate", wrong)  # asked once only
    assert "onboarding slot" in note and "output-verification" not in note  # the superseded note says the opposite

    cases = fresh("case_87", ("calculate", {}))
    answer = {"case_id": "case_87", "asks": ["commit"], "evidence": []}
    tail = " to ad_12 in Seattle, where each first order cost $5.99. Ad_13 is still waiting for its results."
    assert "only $65 of the $130" in tools.call(cases, "submit", answer | {"rationale": "Yes, you can commit $130" + tail})["error"]
    assert "accepted" in tools.call(cases, "submit", answer | {"rationale": "Of the $130, commit only $65" + tail})

    cases = fresh("case_171", *(("inspect_creative", {"ad_id": a}) for a in ("ad_67", "ad_68")))
    judged = lambda ok: {"case_id": "case_171", "approvals": [{"ad_id": a, "meets": a == ok, "detail": "copy"} for a in ("ad_67", "ad_68")]}
    assert "Compare the candidates once more" in tools.call(cases, "calculate", judged(None))["error"]
    assert tools.call(cases, "calculate", judged(None))["allocations"] == []  # a second, considered no is accepted
    nothing = {"case_id": "case_171", "asks": ["fund"], "evidence": [], "rationale": "No existing ad can be funded, so $145 stays unallocated: "
               "neither video shows the weekend retailer message that the placement review asks for."}
    assert "accepted" in tools.call(dict(cases), "submit", nothing)
    cases["case_171"].row = None
    assert tools.call(cases, "calculate", judged("ad_68"))["allocations"][0]["ad_variant_id"] == "ad_68"

    cases = fresh("case_526", ("calculate", {}))
    plan = " Fund ad_97 in Colorado with $65 and ad_98 in Texas with $35, and leave $30 unallocated."
    answer = {"case_id": "case_526", "asks": ["which version"], "evidence": []}
    assert "154 belong to ad_97" in tools.call(cases, "submit", answer | {"rationale": "The deck is not a delivery report." + plan})["error"]
    assert "accepted" in tools.call(cases, "submit", answer | {"rationale": "The deck credits ad_98 with 154 orders that ad_97 earned." + plan})
    assert "The deck credits ad_98 with 154 in Colorado" in cases["case_526"].row["evidence_refs_json"]
    both = ("ad_21", "ad_23")
    cases = fresh("case_138", *(("inspect_creative", {"ad_id": a}) for a in both),
                  ("calculate", {"approvals": [{"ad_id": a, "meets": True, "detail": "booth cut"} for a in both]}))
    ask = {"case_id": "case_138", "cost_per_arm_usd": 23}
    assert "dates this test" in tools.call(cases, "plan_test", ask)["error"]
    dated = ask | {"start_date": "2026-12-10", "needed_per_arm": 19, "available_per_arm": 24, "daily_per_arm": 21, "review_days": 2,
                   "result_deadline": "2026-12-13"}
    assert tools.call(cases, "plan_test", dated)["fits_deadline"]

    cases = fresh("case_106", ("open_reference", {"delivery_id": "delivery_2014"}), ("calculate", {}))
    claim = "Anker soundcore sets an engagement target. Fund ad_117 in California, where each kept order was the cheapest."
    assert "say no and why" in tools.call(cases, "submit", {"case_id": "case_106", "asks": ["x"], "evidence": [], "rationale": "Yes, " + claim})["error"]

    cases = fresh("case_82")
    assert "shared cap" in tools.call(cases, "calculate", {"case_id": "case_82"})["error"]
    cap = {"case_id": "case_82", "shared_cap": {"ad_ids": ["ad_135", "ad_136"], "usd": 110}}
    out = tools.call(cases, "calculate", cap)
    assert out["unallocated_budget_usd"] == 15 and "$110 can go into" in out["facts"][0]
    wrong = {"case_id": "case_82", "asks": ["how much"], "evidence": [], "rationale": "$15 of the remaining $125 goes into next week's budget, "
             "after $72 to ad_135 in the Northeast and $38 to ad_136 on the West Coast."}
    assert "open with $110" in tools.call(cases, "submit", wrong)["error"]
    assert tools.PROMISED_TEST.search("A follow-up test for ad_54 is recommended because")


def test_answers_must_follow_the_records():
    say = lambda cases, cid, text, **kw: str(tools.call(cases, "submit", {"case_id": cid, "asks": ["x"], "evidence": [], "rationale": text} | kw))
    test = {"status": "proposed", "arms": ["ad_135", "ad_135 with a new opening"], "varied": ["opening"], "held_fixed": ["audience"],
            "decision_rule": "Switch if each review costs less."}
    cases = fresh("case_210", ("calculate", {}))
    assert "accepted" in say(cases, "case_210", "Commit $62 to ad_136 in the Northeast and leave $63 unallocated. Results for ad_135 are still "
                             "pending, so no follow-up test is recommended yet.", comparisons=[test])
    assert cases["case_210"].row["comparisons_json"] == "[]"  # the note allows a test only once ad_135 settles at zero
    assert tools.PROMISED_TEST.search(tools.NO_TEST.sub("", "Records do not show whether it helps, so we propose a test."))

    cases = fresh("case_250", ("referee_test", {}), ("calculate", {"ab_test_valid": True, "ab_test_reason": "random, exclusive arms"}))
    assert "no single edit" in say(cases, "case_250", "Fund ad_161 in the Northeast. The test confirmed the creative edit caused a genuine lift in demos for this client.")
    assert "does not exactly meet" in say(cases, "case_250", "The rate is 4% for ad_161, exactly meeting your 10% ceiling.")
    assert not any(float(a) != float(b) for a, b in tools.EXACTLY.findall("A 12% test failure rate exactly meeting your 12% ceiling."))

    ad_50, ad_51 = "Cozy Cottage unboxing", "Country Home play scenes"
    cases = fresh("case_407", *(("inspect_creative", {"ad_id": a}) for a in ("ad_50", "ad_51")), ("calculate", {"approvals": [
        {"ad_id": "ad_50", "meets": False, "detail": ad_50}, {"ad_id": "ad_51", "meets": True, "detail": ad_51}]}))
    claim = "Fund ad_51 in the Northeast and keep the dollhouse play scenes visible. A delivery promise callout helps late shoppers."
    assert "records do not show" in say(cases, "case_407", claim)
    assert "records do not show" not in say(cases, "case_407", claim + " Records do not show that yet.")
    assert tools.TWO_ADS.search("Test ad_85 versus ad_86 to evaluate it.") and not tools.TWO_ADS.search("Test ad_85 against ad_85 with it.")
    cases = fresh("case_83", ("calculate", {}))
    assert "results are pending" in say(cases, "case_83", "Commit part to ad_76 in Greater London. Ad_75 has zero settled bookings, so keep its test paused.")
    cases = fresh("case_571", ("calculate", {}))
    assert "settled at zero" in say(cases, "case_571", "Commit $67 to ad_23 in Greater London. Ad_21 had no confirmed claims at all, so pause it now.")

    cases = fresh("case_458", ("referee_test", {}), ("calculate", {"ab_test_valid": True, "ab_test_reason": "random, exclusive arms"}))
    assert "yes or no" in say(cases, "case_458", "Fund ad_159 in the Northeast, where each retained playset order cost the least of the two ads.")

    cases = fresh("case_359", ("open_reference", {"delivery_id": "delivery_2203"}), ("calculate", {}))
    assert "say no and why" in say(cases, "case_359", "Anker sets an engagement benchmark. Fund ad_117 in California, where each kept order cost least.")

    cases = fresh("case_192") | fresh("case_195")
    flavor = test | {"arms": ["ad_201", "ad_201 with first-flavor shot"], "varied": ["first-flavor shot"]}
    assert "another client" in say(cases, "case_192", "x", comparisons=[flavor])


def test_new_plan_clears_the_old_test_price():
    cases = fresh("case_50", ("calculate", {}), ("plan_test", NEW_YORK_TEST))
    assert cases["case_50"].test_plan
    tools.call(cases, "calculate", {"case_id": "case_50"})
    assert cases["case_50"].test_plan is None


def test_facts_state_the_sums_clients_ask_for():
    case = tools.Case(data.requests("sample_marketing_requests.csv")["case_07"])
    text = " ".join(tools.calculate(case)["facts"])
    for claim in ("TOTAL funded: $143", "26 confirmed", "2 of 28", "(92.86%)", "6.86 points inside"):
        assert claim in text, claim


def test_invalid_test_gives_the_true_reason():
    cases = fresh("case_52", *READ)
    facts = " ".join(tools.call(cases, "calculate", INVALID | {"case_id": "case_52"})["facts"])
    assert "FUND $150: ad_71" in facts and "placement rules" not in facts
    odd = GOOD["comparisons"] + [GOOD["comparisons"][1] | {"status": "weird"}]
    assert "must be analyzed or proposed" in tools.call(cases, "submit", GOOD | {"case_id": "case_52", "comparisons": odd})["error"]
    assert tools._ids("Arm 1 beat ad 9 and Ad_103") == {"arm_01", "ad_09", "ad_103"}


def test_ids_may_be_written_naturally():
    cases = fresh("case_52", *READ, ("calculate", INVALID))
    natural = GOOD["rationale"].replace("Fund ad_71", "Ad_71 wins, so fund ad 71")
    assert "accepted" in tools.call(cases, "submit", GOOD | {"case_id": "case_52", "rationale": natural})


def test_creative_claims_need_a_source():
    cases = fresh("case_52", *READ, ("calculate", INVALID))
    rec = {"ad_variant_id": "ad_71", "element": "opening", "proposed_change": "use the ad_05 shot", "reference": "00:47",
           "reason": "clearer", "source_id": "ad_71"}
    error = tools.call(cases, "submit", GOOD | {"case_id": "case_52", "creative_recommendations": [rec]})["error"]
    assert "ad_05" in error and "47" in error


def test_cut_off_reply_is_retried_and_never_saved():
    case = {"case_id": "case_52"}
    cut = turn(("judge_evidence", case))
    cut["candidates"][0]["finishReason"] = "MAX_TOKENS"
    script = [cut, turn(*((n, case | a) for n, a in READ)), turn(("calculate", case | INVALID)),
              turn(("submit", case | GOOD))]
    with tempfile.TemporaryDirectory() as d:
        assert agent.run_session(client(script, d), [REQS["case_52"]], d)["case_52"].row
        assert not any("MAX_TOKENS" in p.read_text() for p in Path(d).glob("*.json"))


def test_unfinished_cases_are_labelled():
    case = {"case_id": "case_52"}
    with tempfile.TemporaryDirectory() as d:
        agent_traces, agent.run_session.__defaults__ = agent.run_session.__defaults__, (Path(d), False)
        try:
            rows = main.solve(client([turn(("judge_evidence", case))] * 2 * agent.MAX_STEPS, d), [REQS["case_52"]])
        finally:
            agent.run_session.__defaults__ = agent_traces
    assert "rules only" in rows[0]["rationale"] and json.loads(rows[0]["allocations_json"])


def test_outage_pauses_and_resumes():
    case = {"case_id": "case_52"}
    script = [turn(*((n, case | a) for n, a in READ)), turn(("calculate", case | INVALID)), turn(("submit", case | GOOD))]
    def overloaded(model, body):
        if not up:
            raise urllib.error.HTTPError("u", 503, "x", {}, io.BytesIO(b"high demand"))
        return next(replies)
    with tempfile.TemporaryDirectory() as d:
        defaults, agent.run_session.__defaults__ = agent.run_session.__defaults__, (Path(d), False)
        try:
            run = lambda **kw: main.solve(llm.Gemini("gemini-3.5-flash-lite", store=d, post=overloaded, sleep=lambda s: None), [REQS["case_52"]], **kw)
            up, replies = [], iter(script)
            assert run() == [] and "rules only" in run(finish=True)[0]["rationale"]
            assert llm.Gemini("gemini-3.5-flash-lite", store=d).remaining() < 450  # Google charges refused calls too
            up = [1]
            assert "ad_71" in run()[0]["rationale"]
            up = []  # now the saved replies carry the whole run
            assert "ad_71" in run()[0]["rationale"]
        finally:
            agent.run_session.__defaults__ = defaults


def test_faulty_request_does_not_block_the_run():
    def refuse(model, body):
        raise urllib.error.HTTPError("u", 400, "x", {}, io.BytesIO(text))
    with tempfile.TemporaryDirectory() as d:
        for text, kind in ((b"Invalid argument", llm.BadReply), (b"API key not valid", RuntimeError)):
            try:
                llm.Gemini("gemini-3.5-flash-lite", store=d, post=refuse, sleep=lambda s: None).generate({"x": 1})
                raise AssertionError("should have failed")
            except RuntimeError as e:
                assert type(e) is kind


def test_every_request_opens_and_falls_back():
    for r in REQS.values():
        case = tools.Case(r)
        case.show(tools.open_case(case))
        row = tools.fallback_row(case)
        spent = sum(a["allocation_usd"] for a in json.loads(row["allocations_json"]))
        assert round(spent + row["unallocated_budget_usd"], 2) == float(r["budget_usd"]), r["case_id"]


def test_quota_stops_before_the_limit_and_daily_429_is_final():
    def refuse(model, body):
        sent.append(1)
        raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(text))
    with tempfile.TemporaryDirectory() as d:
        for text, calls in ((b"GenerateRequestsPerDayPerProjectPerModel", 1), (b"PerMinute", 1 + len(llm.RETRY_WAITS))):
            sent = []
            c = llm.Gemini("gemini-3.8-flash", store=d, post=refuse, sleep=lambda s: None)
            try:
                c.generate({"x": text.decode()})
                raise AssertionError("should have failed")
            except RuntimeError:
                assert len(sent) == calls
        path, days, today = c._count()
        path.write_text(json.dumps({today: 18}))
        sent = []
        try:
            c.generate({"y": 1})
            raise AssertionError("should have stopped")
        except llm.BudgetSpent:
            assert not sent


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
