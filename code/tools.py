"""The agent's tools. Each returns evidence or a calculation, and `submit` refuses claims the evidence lacks."""
import json
import re
from pathlib import Path

import data
import plan
import trust

HERE = Path(__file__).resolve().parent
CREATIVES = HERE / "creatives.json"
ID = re.compile(r"\b(?:ad|case|scope|delivery|ad-limit|video-segment|outcome-report|secondary-report|ab-test|campaign|arm)_\d+\b")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
MAX_REFUSALS = 3


class ToolError(ValueError):
    """Sent back to the model as text it can act on."""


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
        self.test_read = False
        self.refusals = 0

    def show(self, result):
        """Record what the model is about to read, so later claims can be checked against it."""
        text = json.dumps(result, ensure_ascii=False)
        self.opened |= set(ID.findall(text))
        self.seen_numbers |= {float(n) for n in _numbers(text)}
        return result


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
               "playing_at_end": v["playbacks_at_end"], "cta_clicks": v["cta_clicks"]}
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
        "outcomes": [{k: o[k] for k in ("report_id", "event", "count", "reported_on", "measurement_definition")} for o in d["outcomes"]],
        "secondary": [{k: x[k] for k in ("report_id", "metric", "numerator", "denominator", "window_days")} for x in d["secondary"]],
        "fundable": bool(ours and s["eligible"]), "same_success_event": req["success_event"] in events,
        "same_secondary_metric": req["secondary_metric"] in {x["metric"] for x in d["secondary"]},
    }


def calculate(case, mode="split", min_outcomes=1, unit_values=(), shared_cap=None, excluded_ads=(),
              ab_test_valid=None, ab_test_reason="", options=()):
    req, ads = case.request, case.evidence["ads"]
    named = [x["ad_id"] for x in (*unit_values, *excluded_ads)] + list((shared_cap or {}).get("ad_ids", []))
    if unknown := sorted(set(named) - set(ads)):
        raise ToolError(f"not ads in this request: {unknown}")
    stated = [x["usd"] for x in unit_values] + [(shared_cap or {}).get("usd", 0)] + [
        b[k] for o in options for b in o["buys"] for k in ("usd", "outcomes", "adverse", "base")]
    if min_outcomes != 1:
        stated.append(min_outcomes)
    if invented := [v for v in stated if float(v) and float(v) not in case.seen_numbers]:
        raise ToolError(f"these rule values appear nowhere in the request or its records: {invented}")
    for x in excluded_ads:
        if x["ad_id"] not in case.inspected and not set(ID.findall(x["reason"])) & case.opened:
            raise ToolError(f"call inspect_creative for {x['ad_id']} first, or name the record that rules it out")
    excluded = {x["ad_id"] for x in excluded_ads}
    if case.test:
        if not case.test_read:
            raise ToolError("this request has an A/B test: call referee_test before calculating")
        if ab_test_valid is None or not ab_test_reason:
            raise ToolError("set ab_test_valid and ab_test_reason after reading the assignment notes")
        excluded |= trust.rejected_ads(case.test, ab_test_valid)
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
    careless = trust.naive(rows, req["budget_usd"], allocations)
    case.calc = {"allocations": allocations, "unallocated_budget_usd": left, "rows": rows, "rules": {
        "mode": mode, "min_outcomes": min_outcomes, "unit_values": values, "shared_cap": shared_cap,
        "excluded_ads": sorted(excluded), "ab_test_valid": ab_test_valid, "ab_test_reason": ab_test_reason}}
    shown = {"allocations": allocations, "unallocated_budget_usd": left, "projections": detail,
             "blocked_in_eligible_placements": [
                 {"ad_id": r["ad_variant_id"], **r["scope"], "blockers": r["blockers"]} for r in rows
                 if r["blockers"] and "scope is not eligible" not in r["blockers"]],
             "what_would_change_this": trust.flips(case.evidence, rows, allocations),
             "careless_plan_would_also_fund": careless["refused"]}
    if req["objective"] == "net_value":
        shown["net_value_usd"] = [{"ad_id": r["ad_variant_id"], **r["scope"], "value": r["primary"]["value"]} for r in rows]
    return shown


def _unseen(case, text):
    """Numbers in the text that no tool has shown for this case. Rounding a shown number is fine."""
    return [n for n in _numbers(text) if float(n) and
            not any(round(x, len(n.partition(".")[2])) == float(n) for x in case.seen_numbers)]


def _text_problems(case, label, text, numbers=True):
    """Claims in prose must use ids and numbers the model was actually shown for this case."""
    problems = []
    if ghosts := sorted(set(ID.findall(text)) - case.opened):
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
    if not text:
        problems.append("an analyzed comparison needs finding" if done else "a proposed comparison needs decision_rule")
    if done and (not case.test or sorted(c.get("arms") or []) != [a["arm_id"] for a in case.test["arms"]]):
        problems.append("an analyzed comparison must use the recorded arm ids from referee_test")
    problems += _text_problems(case, "comparison", text, numbers=done)
    clean = {"status": c.get("status"), "comparison_id": case.test["comparison_id"] if done and case.test else None,
             **{k: c.get(k) or [] for k in need[1:]}, "finding" if done else "decision_rule": text}
    if not done and c.get("estimated_cost_usd") is not None and case.calc:
        left = case.calc["unallocated_budget_usd"]
        clean |= {"estimated_cost_usd": c["estimated_cost_usd"], "available_for_test_usd": left,
                  "fits_budget": c["estimated_cost_usd"] <= left}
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


def submit(case, rationale, evidence=(), creative_recommendations=(), comparisons=()):
    if not case.calc:
        raise ToolError("call calculate first: the plan and its metrics come from there")
    funded = {a["ad_variant_id"] for a in case.calc["allocations"]}
    problems = _text_problems(case, "rationale", rationale)
    if not 15 <= len(rationale.split()) <= 60:
        problems.append("rationale must be 15 to 60 words")
    if funded and not funded & set(ID.findall(rationale)):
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
    checked = [_comparison(case, c) for c in comparisons]
    problems += [p for _, ps in checked for p in ps]
    if case.test and not any(c["status"] == "analyzed" for c, _ in checked):
        problems.append("report the completed A/B test as an analyzed comparison")
    if case.test and not case.calc["rules"]["ab_test_valid"] and not any(c["status"] == "proposed" for c, _ in checked):
        problems.append("the test was ruled invalid, so propose a clean retest")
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
TOOLS = {f.__name__: f for f in (open_case, judge_evidence, referee_test, inspect_creative, open_reference, calculate, submit)}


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
    if name != "open_case" and case.case_id not in case.opened:
        return {"error": f"call open_case for {case.case_id} first"}
    try:
        result = TOOLS[name](case, **args)
    except ToolError as e:
        return {"error": str(e)}
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return {"error": f"{name} could not read those arguments ({type(e).__name__}: {e})"}
    if name == "referee_test":
        case.test_read = True
    return case.show(result)
