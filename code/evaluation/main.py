"""Judge every scored request: python3 code/evaluation/main.py [output.csv]. Writes evaluation/evaluation.md.

It recalculates the plan from the raw records and imports nothing from the agent, so a bug there cannot hide here.
"""
import collections
import csv
import json
import math
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATASET = ROOT / "dataset"
STAGES = ("Evidence", "Reasoning", "Decision")
REVIEWS = HERE / "reviews.json"


def table(name):
    with sqlite3.connect(f"{(DATASET / name).as_uri()}.sqlite?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(f"SELECT * FROM {name}")]


def group(rows, key):
    out = collections.defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


SCOPES, DELIVERIES = group(table("case_scopes"), "case_id"), group(table("delivery_report"), "scope_id")
OUTCOMES, SECONDARY = group(table("outcome_reports"), "delivery_id"), group(table("secondary_reports"), "delivery_id")
LIMITS, TESTS = group(table("ad_limits"), "scope_id"), group(table("ab_tests"), "delivery_id")
WINDOWS, ADS = group(table("video_segment_metrics"), "delivery_id"), {a["ad_id"]: a for a in table("ads")}
# Every citable id with the day it became visible; None means it is not dated.
DATED = {r[k]: r.get(d) for rows, k, d in (
    (OUTCOMES, "report_id", "reported_on"), (SECONDARY, "report_id", "reported_on"), (LIMITS, "limit_id", "reported_on"),
    (TESTS, "comparison_id", "reported_on"), (WINDOWS, "segment_report_id", "reported_on"),
    (DELIVERIES, "delivery_id", "delivery_date"), (SCOPES, "scope_id", None)) for rs in rows.values() for r in rs}


def numbers(text):
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def counted(reports, kind, wanted, as_of):
    """The report that counts at the cutoff: newest visible one, and a signed one before any dashboard export."""
    seen = [r for r in reports if r[kind] == wanted and r["reported_on"] <= as_of]
    signed = [r for r in seen if not re.search("operational|dashboard", r.get("measurement_definition") or "", re.I)]
    return max(signed or seen, key=lambda r: r["reported_on"], default=None)


def facts(q):
    """One row per ad and placement, straight from the tables."""
    rows, as_of = {}, q["as_of"]
    for s in SCOPES[q["case_id"]]:
        runs = group([d for d in DELIVERIES[s["scope_id"]] if d["delivery_date"] <= as_of], "ad_id")
        for ad, ds in runs.items():
            got = [counted(OUTCOMES[d["delivery_id"]], "event", q["success_event"], as_of) for d in ds]
            sec = [counted(SECONDARY[d["delivery_id"]], "metric", q["secondary_metric"], as_of) for d in ds]
            live = [x for x in LIMITS[s["scope_id"]] if x["ad_id"] == ad and x["reported_on"] <= as_of and x["effective_on"] <= as_of]
            limit = max(live, key=lambda x: (x["effective_on"], x["reported_on"]), default={})
            n = None if any(not o or o["count"] is None for o in got) else sum(o["count"] for o in got)
            pct = None
            if all(x and x["numerator"] is not None for x in sec) and sum(x["denominator"] for x in sec):
                pct = 100 * sum(x["numerator"] for x in sec) / sum(x["denominator"] for x in sec)
            edge = float(q["secondary_limit_pct"])
            rows[ad, s["scope_id"]] = {
                "region": s["region"], "eligible": bool(s["eligible"]), "spend": sum(d["spend_usd"] for d in ds), "n": n, "pct": pct,
                "ok": pct is not None and (pct <= edge + 1e-9 if q["secondary_operator"] == "<=" else pct >= edge - 1e-9),
                "scope_cap": s["max_spend_usd"], "ad_cap": limit.get("max_spend_usd"), "note": limit.get("reason") or "",
                "deliveries": [d["delivery_id"] for d in ds]}
    return rows


def traces(folder=HERE.parent / "traces"):
    """The session that filed each request, with only that request's own tool calls and answers."""
    out = {}
    for path in sorted(folder.glob("*.jsonl"), key=lambda p: p.stem.endswith("_x1")):  # a request redone alone counts last
        head, *turns = [json.loads(line) for line in open(path, encoding="utf-8")]
        parts = [p for t in turns for p in t["parts"]]
        for case in head["cases"]:
            if head["outcome"][case] != "submitted" and case in out:
                continue
            calls, ids = [], set()
            for p in parts:
                if (c := p.get("functionCall")) and (c.get("args") or {}).get("case_id") == case:
                    calls.append({"name": c["name"], "args": c["args"]})
                    ids.add(c.get("id"))
            mine = [p["text"] for p in parts if p.get("text", "").startswith(f'{{"case_id": "{case}"')]
            mine += [json.dumps(p["functionResponse"]["response"], ensure_ascii=False) for p in parts
                     if "functionResponse" in p and p["functionResponse"].get("id") in ids]
            out[case] = {"file": path.name, "filed": head["outcome"][case] == "submitted", "calls": calls, "seen": "\n".join(mine)}
    return out


def test_facts(q):
    """Arms of the request's own finished test, and what differs between the two ads in the catalog."""
    arms = collections.defaultdict(lambda: {"ads": set(), "scopes": set(), "windows": set()})
    for s in SCOPES[q["case_id"]]:
        for d in DELIVERIES[s["scope_id"]]:
            for t in TESTS[d["delivery_id"]]:
                if t["reported_on"] <= q["as_of"] and d["delivery_date"] <= q["as_of"]:
                    arm = arms[t["arm_id"]]
                    arm["ads"].add(d["ad_id"])
                    arm["scopes"].add(s["scope_id"])
                    arm["windows"] |= {(w["segment_start_ms"], w["segment_end_ms"]) for w in WINDOWS[d["delivery_id"]]
                                       if w["reported_on"] <= q["as_of"]}
    if len(arms) != 2:
        return None
    a, b = arms.values()
    x, y = ADS[min(a["ads"])], ADS[min(b["ads"])]
    changed = sum(x[k] != y[k] for k in ("ad_copy", "cta", "media_path")) + (a["windows"] != b["windows"])
    return {"ads": a["ads"] | b["ads"], "changed": changed, "stray_batch": a["scopes"] != b["scopes"]}


def check_evidence(q, row, f, trace, test):
    bad, as_of = [], q["as_of"]
    for r in json.loads(row["evidence_refs_json"]):
        i = r["source_id"]
        if i not in DATED and i not in ADS and i not in (q["case_id"], q["campaign_id"]):
            bad.append(f"cites {i}, which does not exist")
        elif (DATED.get(i) or "") > as_of:
            bad.append(f"cites {i}, published {DATED[i]}, after the cutoff {as_of}")
    if trace is None:
        return bad
    if not trace["filed"]:
        bad.append("the agent never filed this request")
    own = [d for s in SCOPES[q["case_id"]] for d in DELIVERIES[s["scope_id"]]]
    late = [r["report_id"] for d in own for r in OUTCOMES[d["delivery_id"]] + SECONDARY[d["delivery_id"]] if r["reported_on"] > as_of]
    bad += [f"was shown {i}, published after the cutoff" for i in late if re.search(rf"\b{re.escape(i)}\b", trace["seen"])]
    if f'"campaign_id": "{q["campaign_id"]}"' not in trace["seen"] or '"brief"' not in trace["seen"]:
        bad.append("never read the campaign brief")
    bad += [f"never saw eligible placement {s}" for s in {s for (_, s), r in f.items() if r["eligible"]} if f'"{s}"' not in trace["seen"]]
    used = {(c["name"], c["args"].get("ad_id") or c["args"].get("delivery_id")) for c in trace["calls"]}
    if test and "referee_test" not in {n for n, _ in used}:
        bad.append("never examined the finished A/B test")
    bad += [f"never opened {d}, which the client named" for d in re.findall(r"\bdelivery_\d+", q["question"]) if ("open_reference", d) not in used]
    if "approval requires" in q["question"].lower():
        bad += [f"never looked at the creative of {a}" for a in {a for (a, _), r in f.items() if r["eligible"]} if ("inspect_creative", a) not in used]
    return bad


def check_reasoning(q, row, f, trace, test):
    bad, question, said = [], q["question"], row["rationale"]
    stated = numbers(question) + [x for r in f.values() for x in numbers(r["note"])]
    for m in json.loads(row["decision_metrics_json"]):
        who = f"{m['ad_variant_id']} in {m['scope']['scope_id']}"
        r = f.get((m["ad_variant_id"], m["scope"]["scope_id"]))
        if not r:
            bad.append(f"reports results for {who}, which never ran")
            continue
        if abs(m.get("spend_usd", r["spend"]) - r["spend"]) > 0.011 or m.get("qualifying_outcomes", r["n"]) != r["n"]:
            bad.append(f"{who}: says {m.get('qualifying_outcomes')} for ${m.get('spend_usd')}, records say {r['n']} for ${r['spend']:.2f}")
        p, s = m["primary"], m["secondary"]
        if (s["value"] is None) != (r["pct"] is None) or (r["pct"] is not None and (abs(s["value"] - r["pct"]) > 0.006 or s["meets_limit"] != r["ok"])):
            bad.append(f"{who}: secondary rate {s['value']} does not match the records ({r['pct']})")
        if p["value"] is None or not r["n"]:
            continue
        if p["name"] == "cost_per_outcome" and abs(p["value"] - r["spend"] / r["n"]) > 0.006:
            bad.append(f"{who}: cost {p['value']} should be {r['spend'] / r['n']:.2f}")
        if p["name"] == "net_value":
            # The unit value may be the request's own or one the client states per ad, so any stated value may explain it.
            values = {float(q["outcome_value_usd"] or 0), *stated}
            if not any(abs(r["n"] * (v - float(q["incentive_cost_usd"] or 0)) - r["spend"] - p["value"]) < 0.02 for v in values):
                bad.append(f"{who}: net value {p['value']} fits no stated contribution")
    deck = [(o, d) for s in SCOPES[q["case_id"]] for d in DELIVERIES[s["scope_id"]] for o in OUTCOMES[d["delivery_id"]]
            if o["event"] == "planning_deck_credited_outcomes" and o["reported_on"] <= q["as_of"]]
    for o, d in deck:
        owners = {a for (a, s), r in f.items() if s == d["scope_id"] and r["n"] == o["count"]}
        if d["ad_id"] not in owners and not ("deck" in said.lower() and d["ad_id"] in said.lower().replace("ad ", "ad_")):
            bad.append(f"does not say that the deck credits {d['ad_id']} with {o['count']} that belong to {sorted(owners)}")
    comparisons = json.loads(row["comparisons_json"])
    done = [c for c in comparisons if c["status"] == "analyzed"]
    if test and trace and not done:
        bad.append("does not report the finished A/B test")
    if test and test["changed"] > 1 and re.search(r"\b(isolat\w+|single (creative )?edit|opening line)\b[^.]{0,40}\b(caused|proves?|drove|lift\w*)\b", said, re.I) \
            and not re.search(r"\b(whole|multiple|several|together|both|cannot|can't|not|fails)\b", said, re.I):
        bad.append(f"credits one edit although {test['changed']} things changed")
    for c in json.loads(row["creative_recommendations_json"]):
        ad, source = c["ad_variant_id"], c.get("source_id")  # no ad means a new idea, and worked samples may leave the source out
        if ad and ad not in {a for a, _ in f} or source and source not in DATED and source not in ADS and source != q["campaign_id"]:
            bad.append(f"recommends a change to {ad} from source {source}, which is not in the records of this request")
    for c in comparisons:
        if c["status"] != "proposed":
            continue
        ads = [set(re.findall(r"ad_\d+", a)) for a in c["arms"]]
        if len(c["arms"]) != 2 or not c["varied"] or not c["held_fixed"] or not c.get("decision_rule"):
            bad.append("proposes a test without two arms, a change, fixed conditions and a decision rule")
        if len(set().union(*ads)) > 1 and not (test and set().union(*ads) <= test["ads"]):
            bad.append("proposes a test between two different ads, so it isolates nothing")
        cost = c.get("estimated_cost_usd")
        if cost is not None and (c["available_for_test_usd"] != float(row["unallocated_budget_usd"]) or c["fits_budget"] != (cost <= c["available_for_test_usd"])):
            bad.append("test cost is not compared with the money left after the rollout")
    if only := re.search(r"test for (ad_\d+) only if[^.]*settled count of zero", question, re.I):
        zero = any(r["n"] == 0 for (a, _), r in f.items() if a == only[1])
        if zero != any(c["status"] == "proposed" for c in comparisons):
            bad.append(f"{only[1]} {'settled at zero, so a follow-up test was due' if zero else 'has not settled at zero, so no test was due'}")
    if not trace:  # worked samples derive sums of their own, and no trace shows where they came from
        return bad
    # Prices and rates in the prose must exist in the records, the question or the plan itself.
    known = stated + [float(q["budget_usd"]), float(row["unallocated_budget_usd"]), float(q["secondary_limit_pct"])]
    known += numbers(re.sub(r"[a-z-]+_\d+", "", row["allocations_json"] + row["decision_metrics_json"] + row["comparisons_json"]))
    known += [x for r in f.values() for x in (r["spend"], r["spend"] / (r["n"] or math.inf), r["pct"], r["ad_cap"], r["scope_cap"]) if x is not None]
    known += numbers(trace["seen"])
    for n in re.findall(r"\$([\d,]+(?:\.\d+)?)|([\d.]+)%", said):
        text = (n[0] or n[1]).rstrip(".").replace(",", "")
        if not any(round(k, len(text.partition(".")[2])) == float(text) for k in known):
            bad.append(f"the rationale says {text}, which no record supports")
    return bad


def best_split(q, rows, shared):
    """Greedy by historical return per dollar inside every cap, which is optimal for a fixed return per dollar."""
    net, left, room, plan = q["objective"] == "net_value", float(q["budget_usd"]), {}, {}
    cap = shared
    for (ad, s), r in sorted(rows.items(), key=lambda x: -x[1]["gain"] / x[1]["spend"]):
        if net and r["gain"] <= 0:
            continue
        room.setdefault(s, math.inf if r["scope_cap"] is None else r["scope_cap"])
        usd = round(min(left, room[s], math.inf if r["ad_cap"] is None else r["ad_cap"], cap), 2)
        if usd > 0:
            plan[ad, s] = usd
            left, cap, room[s] = left - usd, cap - usd, room[s] - usd
    return plan


def check_decision(q, row, f, trace, test):
    bad, question, budget = [], q["question"], float(q["budget_usd"])
    plan = {(a["ad_variant_id"], a["scope"]["scope_id"]): float(a["allocation_usd"]) for a in json.loads(row["allocations_json"])}
    by_scope = collections.Counter()
    for (ad, s), usd in plan.items():
        r, who = f.get((ad, s)), f"{ad} in {s}"
        if not r:
            bad.append(f"funds {who}, which has no results")
            continue
        by_scope[s] += usd
        if not r["eligible"]:
            bad.append(f"funds {who}, which the client cannot book")
        if r["ad_cap"] is not None and usd > r["ad_cap"] + 0.001:
            bad.append(f"{who} gets ${usd:g}, over its ${r['ad_cap']:g} ad cap")
        if not r["n"]:
            bad.append(f"funds {who} without any confirmed result")
        if not r["ok"] and not re.search("combined projected", question):  # that rollout is judged on its projected total
            bad.append(f"{who} does not pass the secondary limit ({r['pct']})")
    for s, usd in by_scope.items():
        cap = next(r["scope_cap"] for (_, x), r in f.items() if x == s)
        if cap is not None and usd > cap + 0.001:
            bad.append(f"{s} gets ${usd:g}, over its ${cap:g} cap")
    if abs(sum(plan.values()) + float(row["unallocated_budget_usd"]) - budget) > 0.011:
        bad.append("allocations and leftover do not add up to the budget")
    caps = [(d, float(v)) for d, v in re.findall(r"shared cap published and effective on (\d{4}-\d\d-\d\d) (?:was|is) \$([\d.]+)", question) if d <= q["as_of"]]
    shared = max(caps)[1] if caps else math.inf
    if sum(plan.values()) > shared + 0.001:
        bad.append(f"spends more than the ${shared:g} shared cap in force")
    if not trace:
        return bad
    # The agent's own judgements are taken from its trace, checked where data can settle them, then the plan is rebuilt.
    ruled = next((c["args"] for c in reversed(trace["calls"]) if c["name"] == "calculate"), {})
    out = {x["ad_id"] for x in ruled.get("excluded_ads") or []} | {x["ad_id"] for x in ruled.get("approvals") or [] if not x["meets"]}
    if any("handoff for both trial variants" in r["note"] for r in f.values() if r["eligible"]):
        fits = [x["ad_id"] for x in ruled.get("approvals") or [] if x["meets"]]
        if len(fits) != 1:
            bad.append(f"the signed handoff separates two variants, but the agent approved {len(fits)} of them")
    if test and ruled.get("ab_test_valid") is False:
        if not test["stray_batch"]:
            bad.append("calls the A/B test invalid, but both arms ran only in the same placement")
        out |= test["ads"] - {min(test["ads"], key=lambda a: int(a[3:]))}
    elif test and test["stray_batch"]:
        bad.append("trusts an A/B test that has a batch from outside the test placement")
    floor = re.search(r"at least (\d+) (?:confirmed|qualifying|settled)", question)
    need = int(floor[1]) if floor else int(ruled.get("min_outcomes") or 1)
    values = {x["ad_id"]: float(x["usd"]) for x in ruled.get("unit_values") or []}
    if re.search("combined projected", question):  # fixed options: every purchase must be one the signed plan offers
        offers = re.findall(r"\$(\d+)([^$.]*)", question)
        bad += [f"${usd:g} for {ad} in {f[ad, s]['region']} is not an offered option" for (ad, s), usd in plan.items()
                if not any(float(n) == usd and ad in text and f[ad, s]["region"] in text for n, text in offers)]
        return bad
    good = {}
    for k, r in f.items():
        if r["eligible"] and r["ok"] and r["n"] and r["n"] >= need and k[0] not in out:
            unit = values.get(k[0], float(q["outcome_value_usd"] or 0)) - float(q["incentive_cost_usd"] or 0)
            good[k] = r | {"unit": unit, "gain": r["n"] * unit - r["spend"] if q["objective"] == "net_value" else r["n"]}
    if re.search("no partial blocks|full-budget alternatives|at most one complete block", question, re.I):
        worth = {}
        for k, r in good.items():
            price = r["ad_cap"]
            if price is not None and price <= min(budget, math.inf if r["scope_cap"] is None else r["scope_cap"]):
                n = math.floor(round(price * r["n"] / r["spend"], 6))
                worth[k] = (n * r["unit"] - price if q["objective"] == "net_value" else n, -price)
        top = max((w for w in worth.items() if w[1][0] > 0), key=lambda w: w[1], default=None)
        best = {top[0]: -top[1][1]} if top else {}
    else:
        best = best_split(q, good, shared)
    if {k: round(v, 2) for k, v in best.items()} != plan:
        show = lambda p: ", ".join(f"{a} ${v:g} in {f[a, s]['region']}" for (a, s), v in p.items()) or "nothing"
        bad.append(f"the best plan inside the limits is {show(best)}, not {show(plan)}")
    return bad


def judge(q, row, trace):
    f, test = facts(q), test_facts(q)
    return {stage: check(q, row, f, trace, test) for stage, check in zip(STAGES, (check_evidence, check_reasoning, check_decision))}


def steps(trace):
    """The path the agent took, with how often it had to redo a step."""
    names = [c["name"] for c in trace["calls"]]
    return " > ".join(f"{n} x{names.count(n)}" if names.count(n) > 1 else n for n in dict.fromkeys(names))


def report(requests, rows, runs, reviews):
    lines, tally = [], collections.Counter()
    for case, q in requests.items():
        found = judge(q, rows[case], runs.get(case)) if case in rows else {"Decision": ["no row in output.csv"]}
        if case in rows and case not in runs:
            found["Evidence"].append("no trace of how it was decided")
        said, paid = reviews.get(case), {a["ad_variant_id"] for a in json.loads(rows[case]["allocations_json"])} if case in rows else set()
        problems = [f"{stage}: {p}" for stage, ps in found.items() for p in ps]
        doubt = said and not paid <= set(said["fits"])
        verdict = "FAIL" if problems else "REVIEW" if doubt else "PASS"
        tally[verdict] += 1
        plan = ", ".join(f"{a['ad_variant_id']} ${a['allocation_usd']:g}" for a in json.loads(rows[case]["allocations_json"])) if case in rows else ""
        reason = "; ".join(problems) or (
            f"Arithmetic and limits hold, but the blind reviewer would sign off {said['fits'] or 'no ad'}: {said['reason']}" if doubt else
            f"Records, limits and best plan agree ({plan or 'nothing can be funded'})." + (
                f" The blind reviewer also signs off {', '.join(said['fits'])}." if said and paid else ""))
        run = runs.get(case)
        lines.append(f"| {case} | {verdict} | {reason} | {steps(run) if run else '-'} ({run['file'] if run else '-'}) |".replace("\n", " "))
    return tally, lines


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output.csv"
    requests, rows, runs = read(DATASET / "marketing_requests.csv"), read(path), traces()
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8")) if REVIEWS.exists() else {}
    tally, lines = report(requests, rows, runs, reviews)
    intro = (HERE / "method.md").read_text(encoding="utf-8") if (HERE / "method.md").exists() else "# Evaluation\n"
    text = [intro.rstrip(), "", "## Result", "", "| Verdict | Requests |", "| --- | --- |", *(f"| {v} | {tally[v]} |" for v in ("PASS", "REVIEW", "FAIL")),
            "", "## One verdict per request", "", "| Request | Verdict | Reason | Agent steps (trace) |", "| --- | --- | --- | --- |", *lines]
    (HERE / "evaluation.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    print(dict(tally))


if __name__ == "__main__":
    main()
