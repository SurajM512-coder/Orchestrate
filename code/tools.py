"""The agent's tools. Each returns evidence or a calculation, and `submit` refuses claims the evidence lacks."""
import json
import re
from pathlib import Path

import data
import plan
import trust

HERE = Path(__file__).resolve().parent
CREATIVES = HERE / "creatives.json"
ID = re.compile(r"\b(ad-limit|video-segment|outcome-report|secondary-report|ab-test|ad|case|scope|delivery|campaign|arm)[_ ](\d+)\b", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
PRICED_TEST = re.compile(r"\$\d[\d.]*[^.?]{0,40}\b(per|each|every)[ -]arm\b", re.I)
MAX_REFUSALS = 3


class ToolError(ValueError):
    """Sent back to the model as text it can act on."""


def _ids(text):
    """Record ids in the text. Prose may write Ad_12 or "ad 12" for ad_12, and "Arm 1" for arm_01."""
    return {f"{kind.lower()}_{n.zfill(2)}" for kind, n in ID.findall(text)}


def _numbers(text):
    return [n.replace(",", "") for n in NUMBER.findall(ID.sub(" ", text))]


class Case:
    """Everything the agent has seen and decided for one request."""

    def __init__(self, request):
        self.request, self.case_id = request, request["case_id"]
        self.evidence = data.evidence(request)
        # Raw results do not depend on the question's rules, so a missing unit value must not hide them.
        self.facts = plan.metrics(self.evidence | {"request": request | {"objective": "cost_per_outcome"}})
        self.opened, self.inspected, self.seen_numbers = set(), set(), set()
        self.test = trust.referee(self.evidence, self.facts)
        self.calc = self.row = None
        # Rules may only come from what the client or a signed limit actually says.
        terms = [request["question"], *(l["reason"] or "" for s in self.evidence["scopes"] for l in s["limits"])]
        self.stated = {float(n) for t in terms for n in _numbers(t)}
        self.test_read = False
        self.refusals = 0

    def show(self, result):
        """Record what the model is about to read, so later claims can be checked against it."""
        text = json.dumps(result, ensure_ascii=False)
        self.opened |= _ids(text)
        self.seen_numbers |= {float(n) for n in _numbers(text)}
        return result


def _per(top, bottom):
    return round(top / bottom, 2) if bottom and top is not None else None


def _metric(m):
    return {k: m[k] for k in ("name", "value", "unit", "status", "operator", "limit", "meets_limit") if k in m}


def open_case(case):
    req, scopes = case.request, []
    for s in case.evidence["scopes"]:
        rows = [r for r in case.facts if r["scope"]["scope_id"] == s["scope_id"]]
        scopes.append({
            **{k: s[k] for k in ("scope_id", "country", "region", "audience", "platform", "channel", "device", "language")},
            "eligible": bool(s["eligible"]), "spend_cap_usd": s["max_spend_usd"],
            "ad_limits": [{k: l[k] for k in ("limit_id", "ad_id", "max_spend_usd", "effective_on", "state", "reason")}
                          for l in s["limits"]],
            "results": [{"ad_id": r["ad_variant_id"], "spend_usd": r["spend_usd"], "outcomes": r["qualifying_outcomes"],
                         "outcome_status": r["primary"]["status"], "cost_per_outcome": r["primary"]["value"],
                         "secondary_pct": r["secondary"]["value"], "secondary_status": r["secondary"]["status"],
                         "secondary_counts": f"{r['secondary']['numerator']} of {r['secondary']['denominator']}",
                         "blockers": r["blockers"], "sources": r["sources"]} for r in rows]})
    return {
        **{k: v for k, v in req.items() if v != ""}, "brief": data.brief(req["campaign_id"]), "placements": scopes,
        "ads": {a: {"copy": x["ad_copy"], "cta": x["cta"], "media_files": len(x["media_paths"])}
                for a, x in case.evidence["ads"].items()},
        "completed_ab_test": case.test["comparison_id"] if case.test else None,
    }


def judge_evidence(case):
    """Only the reports that should not be taken at face value, so the reply stays short."""
    shown = [x for x in trust.judge(case.evidence) if x["label"] != "believe" and "funnel step" not in x["reason"]]
    return {"do_not_take_at_face_value": shown, "everything_else": "believed: newest settled report, eligible placement"}


def referee_test(case):
    if not case.test:
        raise ToolError("this request has no completed A/B test")
    return case.test


def _described(path):
    notes = json.loads(CREATIVES.read_text(encoding="utf-8")) if CREATIVES.exists() else {}
    return notes.get(path, {"description": "not described; make no claim about what it shows"})


def inspect_creative(case, ad_id):
    ad = case.evidence["ads"].get(ad_id)
    if not ad:
        raise ToolError(f"{ad_id} is not an ad in this request")
    case.inspected.add(ad_id)
    played = [{"delivery_id": d["delivery_id"], "scope_id": s["scope_id"], "from_s": v["segment_start_ms"] / 1000,
               "to_s": v["segment_end_ms"] / 1000, "playing_at_start": v["playbacks_at_start"],
               "playing_at_end": v["playbacks_at_end"], "cta_clicks": v["cta_clicks"],
               "clicks_per_100_playing_at_start": _per(100 * v["cta_clicks"], v["playbacks_at_start"]),
               "still_watching_pct": _per(100 * v["playbacks_at_end"], v["playbacks_at_start"])}
              for s in case.evidence["scopes"] for d in s["deliveries"] if d["ad_id"] == ad_id for v in d["video_segments"]]
    return {"ad_id": ad_id, "copy": ad["ad_copy"], "cta": ad["cta"],
            "media": [{"file": p, **_described(p)} for p in ad["media_paths"]],
            "played_windows": played, "note": "viewers saw only the played windows" if played else None}


def open_reference(case, delivery_id=None):
    """A named benchmark delivery, or the list of peer deliveries when none is named."""
    req = case.request
    if not delivery_id:
        return {"peers": [{"delivery_id": d["delivery_id"], "brand": s["ads"][d["ad_id"]]["brand"], "region": s["region"],
                           "audience": s["audience"], "copy": s["ads"][d["ad_id"]]["ad_copy"][:200]}
                          for s in data.peers(req) for d in s["deliveries"]][:8]}
    d = data.reference(delivery_id, req["as_of"])
    if not d:
        raise ToolError(f"{delivery_id} does not exist or ran after the cutoff {req['as_of']}")
    s, events = d["scope"], {o["event"] for o in d["outcomes"]}
    ours = s["case_id"] == case.case_id
    return {
        "delivery_id": delivery_id, "delivery_date": d["delivery_date"], "ad_id": d["ad_id"], "brand": d["ad"]["brand"],
        "source": d["ad"]["ad_source"], "copy": d["ad"]["ad_copy"], "cta": d["ad"]["cta"],
        "media": [{"file": p, **_described(p)} for p in d["ad"]["media_paths"]],
        "scope": {k: s[k] for k in ("scope_id", "country", "region", "audience", "platform", "channel", "language")},
        "spend_usd": d["spend_usd"], "impressions": d["impressions"], "clicks": d["clicks"],
        "outcomes": [{k: o[k] for k in ("report_id", "event", "count", "reported_on", "measurement_definition")}
                     | {"cost_each_usd": _per(d["spend_usd"], o["count"])} for o in d["outcomes"]],
        "secondary": [{k: x[k] for k in ("report_id", "metric", "numerator", "denominator", "window_days")}
                      | {"pct": _per(x["numerator"] and 100 * x["numerator"], x["denominator"])} for x in d["secondary"]],
        "fundable": bool(ours and s["eligible"]), "same_success_event": req["success_event"] in events,
        "same_secondary_metric": req["secondary_metric"] in {x["metric"] for x in d["secondary"]},
    }


def calculate(case, mode="split", min_outcomes=1, unit_values=(), shared_cap=None, excluded_ads=(),
              ab_test_valid=None, ab_test_reason="", options=()):
    req, ads = case.request, case.evidence["ads"]
    named = [x["ad_id"] for x in (*unit_values, *excluded_ads)] + list((shared_cap or {}).get("ad_ids", []))
    if unknown := sorted(set(named) - set(ads)):
        raise ToolError(f"not ads in this request: {unknown}")
    ignored = []
    if unit_values and req["objective"] != "net_value":
        ignored, unit_values = [*ignored, "unit_values: this request does not optimise net value"], ()
    if shared_cap and float(shared_cap["usd"]) not in case.stated:
        ignored, shared_cap = [*ignored, "shared_cap: no such cap is stated. Placement and ad caps are applied already"], None
    if options and mode != "options":
        ignored, options = [*ignored, "options: only used with mode options"], ()
    stated = [x["usd"] for x in unit_values] + [b[k] for o in options for b in o["buys"] for k in ("usd", "outcomes")]
    if min_outcomes != 1:
        stated.append(min_outcomes)
    if invented := [v for v in stated if float(v) not in case.stated]:
        raise ToolError(f"the question and signed limits never state these rule values: {invented}")
    for x in excluded_ads:
        if x["ad_id"] not in case.inspected and not _ids(x["reason"]) & case.opened:
            raise ToolError(f"call inspect_creative for {x['ad_id']} first, or name the record that rules it out")
    excluded = {x["ad_id"]: x["reason"] for x in excluded_ads}
    if case.test:
        if not case.test_read:
            raise ToolError("this request has an A/B test: call referee_test before calculating")
        if ab_test_valid is None or not ab_test_reason:
            raise ToolError("set ab_test_valid and ab_test_reason after reading the assignment notes")
        excluded |= dict.fromkeys(trust.rejected_ads(case.test, ab_test_valid), "its only evidence is an invalid A/B test")
    values = {x["ad_id"]: float(x["usd"]) for x in unit_values}
    try:
        rows = plan.metrics(case.evidence, values, int(min_outcomes), excluded)
        if mode == "one_block":
            allocations, left, detail = plan.best_block(rows, req, values)
        elif mode == "options":
            if not options:
                raise ToolError("mode options needs the signed options from the question")
            allocations, left, detail = plan.best_options(rows, req, list(options))
        else:
            allocations, left = plan.allocate(rows, req["budget_usd"], shared_cap)
            detail = None
    except ToolError:
        raise
    except ValueError as e:
        raise ToolError(f"{e}. Read the signed value in the question or the ad limits and pass unit_values") from None
    case.calc = {"allocations": allocations, "unallocated_budget_usd": left, "rows": rows, "rules": {
        "mode": mode, "min_outcomes": min_outcomes, "unit_values": values, "shared_cap": shared_cap,
        "excluded_ads": excluded, "ab_test_valid": ab_test_valid, "ab_test_reason": ab_test_reason}}
    return {"allocations": allocations, "unallocated_budget_usd": left, "facts": _facts(case, rows, allocations, mode == "split"),
            **({"projections": detail} if detail is not None else {}), **({"ignored": ignored} if ignored else {})}


def _totals(funded, spent):
    """Sums, gaps and complements a client may ask for, so the model never has to work them out."""
    out = []
    for r in funded:
        s = r["secondary"]
        gap = abs(round(s["limit"] - s["value"], 2))
        room = f"{gap:g} points inside the {s['limit']:g}% limit" if gap else f"exactly on the {s['limit']:g}% limit, which passes"
        out.append(f"ROOM: {r['ad_variant_id']} in {r['region']} is {room}. The remaining {s['denominator'] - s['numerator']} of "
                   f"{s['denominator']} reviewed ({round(100 - s['value'], 2):g}%) are outside {s['name']}.")
    if len(funded) > 1:
        bad, base = (sum(r["secondary"][k] for r in funded) for k in ("numerator", "denominator"))
        out.append(f"TOTAL funded: ${spent:g}; past results together {sum(r['qualifying_outcomes'] for r in funded)} outcomes; "
                   f"{funded[0]['secondary']['name']} {bad} of {base} ({_per(100 * bad, base)}%).")
    return out


def _facts(case, rows, allocations, by_rate=True):
    """The decision in plain sentences, so the write-up repeats true reasons instead of guessing at them."""
    key = lambda x: (x["ad_variant_id"], x["scope"]["scope_id"])
    paid, index = {key(a): a["allocation_usd"] for a in allocations}, {key(r): r for r in rows}

    def describe(r):
        p, s, n = r["primary"], r["secondary"], r["qualifying_outcomes"]
        each = _per(r["spend_usd"], n)
        result = f"past result {n} outcomes for ${r['spend_usd']:g}" if n is not None else "outcomes still pending"
        result += f" (${each:g} each)" if each else ""
        result += f", net value ${p['value']:g}" if p["name"] == "net_value" and p["value"] is not None else ""
        rate = f"{s['value']:g}% ({s['numerator']} of {s['denominator']})" if s["value"] is not None else s["status"]
        return f"{r['ad_variant_id']} in {r['region']} ({r['scope']['scope_id']}): {result}; {s['name']} {rate} against {s['operator']} {s['limit']:g}%"

    facts = [f"FUND ${usd:g}: {describe(index[k])}." for k, usd in paid.items()]
    if not paid:
        facts.append("FUND NOTHING: no ad passes every check, so the whole budget stays unallocated.")
    facts += _totals([index[k] for k in paid], sum(paid.values()))
    for f in trust.flips(case.evidence, rows, allocations):
        r = index[key(f)]
        s, who = r["secondary"], f"{r['ad_variant_id']} in {r['region']} ({r['scope']['scope_id']})"
        if f["state"] == "blocked":
            until = f" Settles {f['settles_on']}." if f["settles_on"] else ""
            gap = (f" Misses the limit by {abs(round(s['value'] - s['limit'], 2))} points." if s["meets_limit"] is False else "")
            facts.append(f"NOT FUNDED because {', '.join(r['blockers'])}: {describe(r)}.{gap}{until}")
            continue
        n = f["adverse_events_until_limit_fails"]
        count = s["numerator"] + n * (1 if s["operator"] == "<=" else -1)
        what = "more adverse result(s)" if s["operator"] == "<=" else "fewer passing result(s)"
        facts.append(f"FLIP: {who} fails the limit after {n} {what} in the same cohort, "
                     f"{_per(100 * count, s['denominator'])}% ({count} of {s['denominator']}).")
        if by_rate and (rival := f["next_best"]):  # blocks and packages are chosen on whole projections, not on rate
            facts.append(f"FLIP: {rival['ad_variant_id']} in {index[key(rival)]['region']} ({rival['scope']['scope_id']}) becomes the "
                         f"better buy if {who} had {rival['outcomes_lost_until_it_wins']} fewer outcomes.")
    for x in trust.naive(rows, case.request["budget_usd"], allocations)["refused"]:
        if "scope is not eligible" in x["why_not"]:
            facts.append(f"TEMPTING BUT REFUSED because {', '.join(x['why_not'])}: {describe(index[key(x)])}.")
    return facts


def _unseen(case, text):
    """Numbers in the text that no tool has shown for this case. Rounding a shown number is fine."""
    return [n for n in _numbers(text) if float(n) and
            not any(round(x, len(n.partition(".")[2])) == float(n) for x in case.seen_numbers)]


def _text_problems(case, label, text, numbers=True):
    """Claims in prose must use ids and numbers the model was actually shown for this case."""
    problems = []
    if ghosts := sorted(_ids(text) - case.opened):
        problems.append(f"{label} mentions records you never opened: {ghosts}")
    if numbers and (unseen := _unseen(case, text)):
        problems.append(f"{label} uses numbers no tool returned: {unseen}")
    return problems


def _comparison(case, c):
    """Validate one comparison and let code do its budget arithmetic. Returns (clean, problems)."""
    need = ("status", "arms", "varied", "held_fixed")
    missing = [k for k in need if not c.get(k)]
    done = c.get("status") == "analyzed"
    text = c.get("finding" if done else "decision_rule") or ""
    problems = [f"comparison is missing {missing}"] if missing else []
    if c.get("status") not in ("analyzed", "proposed"):
        problems.append("comparison status must be analyzed or proposed")
    if not text:
        problems.append("an analyzed comparison needs finding" if done else "a proposed comparison needs decision_rule")
    if done:
        c = c | {"arms": [a["arm_id"] for a in case.test["arms"]]}
    problems += _text_problems(case, "comparison", text, numbers=done)
    clean = {"status": c.get("status"), "comparison_id": case.test["comparison_id"] if done and case.test else None,
             **{k: c.get(k) or [] for k in need[1:]}, "finding" if done else "decision_rule": text}
    per_arm = c.get("cost_per_arm_usd")
    if not done and per_arm and float(per_arm) in case.stated and case.calc:
        fees = float(c.get("fees_usd") or 0)
        cost, left = 2 * float(per_arm) + (fees if fees in case.stated else 0), case.calc["unallocated_budget_usd"]
        clean |= {"estimated_cost_usd": cost, "available_for_test_usd": left, "fits_budget": cost <= left}
        if c.get("fits_deadline") is not None:
            clean["fits_deadline"] = c["fits_deadline"]
    return clean, problems


def _core_refs(case):
    """The records every number in the decision rests on, described from the data itself."""
    req, refs = case.request, {}
    refs[case.case_id] = f"Budget ${float(req['budget_usd']):g}, evidence cutoff {req['as_of']}."
    limits = {l["limit_id"]: l for s in case.evidence["scopes"] for l in s["limits"]}
    for s in case.evidence["scopes"]:
        rows = [r for r in case.calc["rows"] if r["scope"]["scope_id"] == s["scope_id"]]
        if not s["eligible"]:
            continue
        cap = "no placement cap" if s["max_spend_usd"] is None else f"spend cap ${s['max_spend_usd']:g}"
        refs[s["scope_id"]] = f"Eligible placement in {s['region']}, {cap}."
        for r in rows:
            who, sec, src = f"{r['ad_variant_id']} in {s['region']}", r["secondary"], r["sources"]
            refs |= {i: f"{who} spent ${r['spend_usd']:g} in total." for i in src["deliveries"]}
            refs |= {i: f"{who}: " + ("qualifying outcomes still pending." if r["qualifying_outcomes"] is None else
                                      f"{r['qualifying_outcomes']} qualifying outcomes.") for i in src["outcomes"]}
            refs |= {i: f"{who}: {sec['name']} " + (f"{sec['numerator']} of {sec['denominator']}." if sec["value"] is not None
                                                    else f"is {sec['status']}.") for i in src["secondary"]}
            if src["limit"]:
                refs[src["limit"]] = f"{r['ad_variant_id']} current ad cap ${limits[src['limit']]['max_spend_usd']:g}."
    return refs


def submit(case, asks, rationale, evidence=(), creative_recommendations=(), comparisons=()):
    if not case.calc:
        raise ToolError("call calculate first: the plan and its metrics come from there")
    funded = {a["ad_variant_id"] for a in case.calc["allocations"]}
    problems = _text_problems(case, "rationale", rationale)
    if not 15 <= len(rationale.split()) <= 60:
        problems.append("rationale must be 15 to 60 words")
    if funded and not funded & _ids(rationale):
        problems.append(f"rationale must name a funded ad: {sorted(funded)}")
    refs = {}
    for e in evidence:
        if e["source_id"] not in case.opened:
            problems.append(f"you cited {e['source_id']} without opening it")
        problems += _text_problems(case, f"evidence detail for {e['source_id']}", e["detail"])
        refs[e["source_id"]] = e["detail"]
    recs = []
    for r in creative_recommendations:
        if r.get("ad_variant_id") and r["ad_variant_id"] not in case.inspected:
            problems.append(f"call inspect_creative for {r['ad_variant_id']} before recommending a change to it")
        if r.get("source_id") not in case.opened:
            problems.append("each creative recommendation needs a source_id you opened")
        said = " ".join(str(r.get(k) or "") for k in ("element", "proposed_change", "reason"))
        problems += _text_problems(case, "creative recommendation", said, numbers=False)
        problems += _text_problems(case, "creative reference", str(r.get("reference") or ""))
        recs.append({k: r.get(k) for k in ("ad_variant_id", "element", "proposed_change", "reference", "reason", "source_id")})
    # With no recorded test there is nothing to analyse, so an entry claiming one is dropped, not argued over.
    checked = [_comparison(case, c) for c in comparisons if case.test or c.get("status") != "analyzed"]
    problems += [p for _, ps in checked for p in ps]
    if case.test and not any(c["status"] == "analyzed" for c, _ in checked):
        problems.append("report the completed A/B test as an analyzed comparison")
    if case.test and not case.calc["rules"]["ab_test_valid"] and not any(c["status"] == "proposed" for c, _ in checked):
        problems.append("the test was ruled invalid, so propose a clean retest")
    if PRICED_TEST.search(case.request["question"]) and not any("fits_budget" in c for c, _ in checked):
        problems.append("the question prices a test, so propose it with cost_per_arm_usd set to the stated price")
    if problems:
        case.refusals += 1
        raise ToolError("not accepted, fix and submit again: " + "; ".join(dict.fromkeys(problems)))
    case.row = _output_row(case, rationale, refs, recs, [c for c, _ in checked])
    return {"accepted": case.case_id}


def _output_row(case, rationale, refs, recs, comparisons):
    cell = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    open_scopes = {s["scope_id"] for s in case.evidence["scopes"] if s["eligible"]}
    metrics = [{**{k: r[k] for k in ("ad_variant_id", "scope", "spend_usd", "qualifying_outcomes")},
                "primary": _metric(r["primary"]), "secondary": _metric(r["secondary"])}
               for r in case.calc["rows"] if r["scope"]["scope_id"] in open_scopes]
    left = case.calc["unallocated_budget_usd"]
    return {"case_id": case.case_id, "allocations_json": cell(case.calc["allocations"]),
            "unallocated_budget_usd": int(left) if left == int(left) else left, "decision_metrics_json": cell(metrics),
            "creative_recommendations_json": cell(recs), "comparisons_json": cell(comparisons),
            "evidence_refs_json": cell([{"source_id": k, "detail": v} for k, v in (_core_refs(case) | refs).items()]),
            "rationale": " ".join(rationale.split())}


def fallback_row(case):
    """Used only when the agent could not finish. It says so, and funds nothing it cannot calculate."""
    if not case.calc:
        try:
            rows = plan.metrics(case.evidence)
            allocations, left = plan.allocate(rows, case.request["budget_usd"])
        except ValueError:
            rows, allocations, left = case.facts, [], float(case.request["budget_usd"])
        case.calc = {"allocations": allocations, "unallocated_budget_usd": left, "rows": rows}
    paid = ", ".join(f"{a['ad_variant_id']} ${a['allocation_usd']:g}" for a in case.calc["allocations"]) or "nothing"
    return _output_row(case, f"Calculated by rules only because the agent did not finish this request. Fund {paid} on settled, "
                             "eligible results and keep the rest unallocated until a person reviews the question.", {}, [], [])


# What the model reads about each tool lives beside the system prompt, because it is prompt text.
DECLARATIONS = json.loads((HERE / "prompts" / "tools.json").read_text(encoding="utf-8"))
SCHEMAS = {d["name"]: d["parameters"] for d in DECLARATIONS}
TOOLS = {f.__name__: f for f in (judge_evidence, referee_test, inspect_creative, open_reference, calculate, submit)}


def call(cases, name, args):
    """Run one tool call from the model. Anything wrong with it comes back as an error the model can fix."""
    args = {k: v for k, v in (args or {}).items() if v is not None}  # models send null for "not used"
    case = cases.get(args.pop("case_id", None))
    if name not in TOOLS or not case:
        return {"error": f"unknown tool or case_id. Your cases: {sorted(cases)}. Your tools: {sorted(TOOLS)}"}
    if case.row:
        return {"error": f"{case.case_id} is already submitted"}
    schema = SCHEMAS[name]
    if extra := sorted(set(args) - set(schema["properties"])):
        return {"error": f"{name} does not take {extra}"}
    if absent := [r for r in schema["required"] if r != "case_id" and args.get(r) in (None, "")]:
        return {"error": f"{name} needs {absent}"}
    try:
        result = TOOLS[name](case, **args)
    except ToolError as e:
        return {"error": str(e)}
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return {"error": f"{name} could not read those arguments ({type(e).__name__}: {e})"}
    if name == "referee_test":
        case.test_read = True
    return case.show(result)
