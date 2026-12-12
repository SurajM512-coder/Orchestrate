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


def fresh(case_id, *steps):
    """A case after running the given tool calls, which must all succeed."""
    cases = {case_id: tools.Case(REQS[case_id])}
    for name, args in (("open_case", {}), *steps):
        out = tools.call(cases, name, args | {"case_id": case_id})
        assert "error" not in out, out
    return cases


GOOD = {"rationale": "Fund ad_71 in Nashik at $7.34 per verified purchase. The $2.47 refill batch held repeat shoppers, so the new "
                     "line earns no credit until a clean retest settles.",
        "evidence": [{"source_id": "delivery_623", "detail": "Refill batch with repeat shoppers, kept out of the test."}],
        "comparisons": [
            {"status": "analyzed", "arms": ["arm_01", "arm_02"], "varied": ["opening line"], "held_fixed": ["media"],
             "finding": "ad_71 cost $7.34 from 48 purchases. The refill batch is not comparable, so no lift can be claimed."},
            {"status": "proposed", "arms": ["original", "new line"], "varied": ["opening line"], "held_fixed": ["audience"],
             "decision_rule": "Switch if cost falls and invalid codes stay within the limit.", "estimated_cost_usd": 40}]}
INVALID = {"ab_test_valid": False, "ab_test_reason": "repeat shoppers in the refill batch"}


def test_session_end_to_end_and_replay():
    case = {"case_id": "case_52"}
    script = [turn(("open_case", case)), turn(("judge_evidence", case), ("referee_test", case)),
              turn(("calculate", case | INVALID)), turn(("submit", case | GOOD))]
    with tempfile.TemporaryDirectory() as d:
        live = client(script, d)
        row = agent.run_session(live, [REQS["case_52"]], d)["case_52"].row
        assert json.loads(row["allocations_json"]) == [
            {"ad_variant_id": "ad_71", "scope": {"scope_id": "scope_191"}, "allocation_usd": 150}]
        proposed = json.loads(row["comparisons_json"])[1]
        assert proposed["available_for_test_usd"] == 0 and proposed["fits_budget"] is False
        assert proposed["comparison_id"] is None and "\n" not in "".join(map(str, row.values()))
        assert tuple(row) == main.COLUMNS
        assert live.remaining() == 450 - 4
        # A second run needs neither the network nor a key, and gives the same answer.
        again = client([], d, offline=True)
        assert agent.run_session(again, [REQS["case_52"]], d)["case_52"].row == row
        assert all(u["replayed"] for u in again.used)


def test_submit_refuses_unsupported_claims():
    cases = fresh("case_52", ("referee_test", {}), ("calculate", INVALID))
    for change, expected in (
            ({"rationale": GOOD["rationale"].replace("7.34", "6.11")}, "numbers no tool returned"),
            ({"rationale": GOOD["rationale"].replace("Nashik", "Nashik, unlike ad_05,")}, "never opened"),
            ({"evidence": [{"source_id": "outcome-report_1", "detail": "x"}]}, "without opening it"),
            ({"comparisons": GOOD["comparisons"][:1]}, "propose a clean retest"),
            ({"comparisons": GOOD["comparisons"][1:]}, "report the completed A/B test"),
            ({"creative_recommendations": [{"ad_variant_id": "ad_71", "source_id": "ad_71"}]}, "inspect_creative")):
        error = tools.call(cases, "submit", GOOD | change | {"case_id": "case_52"}).get("error", "")
        assert expected in error, (expected, error)
    assert cases["case_52"].row is None and cases["case_52"].refusals == 6


def test_order_and_arguments_are_enforced():
    cases = {"case_52": tools.Case(REQS["case_52"])}
    ask = lambda name, **a: tools.call(cases, name, {"case_id": "case_52"} | a).get("error", "")
    assert "open_case" in ask("calculate")
    ask("open_case")
    assert "call calculate first" in ask("submit", **GOOD)
    assert "referee_test" in ask("calculate")
    assert "does not take" in ask("calculate", budget=9999)
    assert "not ads in this request" in ask("calculate", excluded_ads=[{"ad_id": "ad_05", "reason": "x"}])
    assert "unknown tool" in tools.call(cases, "open_case", {"case_id": "case_99999"})["error"]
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
    assert "5000" in ask(shared, shared_cap={"ad_ids": ["ad_135", "ad_136"], "usd": 5000})
    assert "77" in ask(shared, min_outcomes=77)
    assert ask(shared, shared_cap={"ad_ids": ["ad_135", "ad_136"], "usd": 110}) == ""


def test_creative_claims_need_a_source():
    cases = fresh("case_52", ("referee_test", {}), ("inspect_creative", {"ad_id": "ad_71"}), ("calculate", INVALID))
    rec = {"ad_variant_id": "ad_71", "element": "opening", "proposed_change": "use the ad_05 shot", "reference": "00:47",
           "reason": "clearer", "source_id": "ad_71"}
    error = tools.call(cases, "submit", GOOD | {"case_id": "case_52", "creative_recommendations": [rec]})["error"]
    assert "ad_05" in error and "47" in error


def test_cut_off_reply_is_retried_and_never_saved():
    case = {"case_id": "case_52"}
    cut = turn(("open_case", case))
    cut["candidates"][0]["finishReason"] = "MAX_TOKENS"
    script = [cut, turn(("open_case", case)), turn(("referee_test", case)), turn(("calculate", case | INVALID)),
              turn(("submit", case | GOOD))]
    with tempfile.TemporaryDirectory() as d:
        assert agent.run_session(client(script, d), [REQS["case_52"]], d)["case_52"].row
        assert not any("MAX_TOKENS" in p.read_text() for p in Path(d).glob("*.json"))


def test_unfinished_cases_are_labelled():
    case = {"case_id": "case_52"}
    with tempfile.TemporaryDirectory() as d:
        agent_traces, agent.run_session.__defaults__ = agent.run_session.__defaults__, (Path(d),)
        try:
            rows = main.solve(client([turn(("open_case", case))] * 2 * agent.MAX_STEPS, d), [REQS["case_52"]])
        finally:
            agent.run_session.__defaults__ = agent_traces
    assert "rules only" in rows[0]["rationale"] and json.loads(rows[0]["allocations_json"])


def test_every_request_opens_and_falls_back():
    for r in REQS.values():
        case = tools.Case(r)
        assert "error" not in tools.call({r["case_id"]: case}, "open_case", {"case_id": r["case_id"]})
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
