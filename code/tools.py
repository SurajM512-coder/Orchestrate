"""The agent's tools. Each returns evidence or a calculation, and `submit` refuses claims the evidence lacks."""
import json
import math
import re
from datetime import date, timedelta
from pathlib import Path

import data
import plan
import trust

HERE = Path(__file__).resolve().parent
CREATIVES = HERE / "creatives.json"
ID = re.compile(r"\b(ad-limit|video[- ]segment|outcome[- ]report|secondary[- ]report|ab-test|ad|case|scope|delivery|campaign|arm)[_ ](\d+)\b", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# What a request or signed note obliges the agent to do. These only raise the duty; the agent makes the judgement.
PRICED_TEST = re.compile(r"\$\d[\d.]*[^.?]{0,40}\b(per|each|every)[ -]arm\b|\bper arm per day\b", re.I)
CREATIVE_RULE = re.compile(r"\b(artwork|image|picture|footage|video|render|caption|visible|on screen|served|opening|card|cut)\b", re.I)
ONE_BLOCK = re.compile(r"at most one complete block|full-budget alternatives|no partial blocks", re.I)
PROMISED_TEST = re.compile(r"\b(propos\w*|recommend\w*|run|plan)\b[^.]{0,40}\b(test|retest|comparison)\b|"
                           r"(^|[.;] )Test (?!gap|result)|\b(test|retest|comparison)\b[^.]{0,30}\b(is|are) (proposed|recommended|needed)\b", re.I)
WANTS_TEST = re.compile(r"how would you test|what to test next|\bnext test\b|what a/b test|edit that can be tested|"
                        r"\b(propose|design|recommend|suggest|give)\b(?![^.?!]*only if)[^.?!:]{0,30}\b(test|comparison|next edit|one change)\b", re.I)
ONLY_IF_ZERO = re.compile(r"[^.]*\btest for (ad_\d+) only if[^.]*settled count of zero", re.I)
NO_TEST = re.compile(r"\bno\b[^.,;]{0,25}\b(test|retest|comparison)\b[^.,;]*|\bnot (yet )?(recommend|propos|run|plan)\w*[^.,;]*", re.I)
# Checks on what the client reads.
TEST_ASKED = re.compile(r"\b(tests?|testable|retest|experiment\w*|comparison|follow-up|a/b|revis\w+)\b", re.I)
INTERNAL_ID = re.compile(r"\b(scope|arm|campaign|ad-limit|video-segment|outcome-report|secondary-report|ab-test)_\d+", re.I)
CALLED_INELIGIBLE = re.compile(r"\b(ineligible|not eligible|missed eligibility|not bookable|cannot be (booked|funded))\b", re.I)
CALLED_FAILED = re.compile(r"\b(fail(?:ed|s) to (?!beat|match|return|outperform)|failed (the|its|due|because|on)|fails (due|because|on)|was rejected|is rejected|rejected (due|because))\b", re.I)
RAW_NAME = re.compile(r"\b(?!(?:ad|case|delivery)_\d)[a-z]+\d*(?:_[a-z\d]+)+\b")
JARGON = re.compile(r"\b((?<!out of )scopes?|outcomes?|CPO|CPA|incumbent|(?:primary|secondary) (?:limit|metric|result)s?)\b", re.I)
KEEP_VISIBLE = re.compile(r"keep visible|must be displayed", re.I)
EDIT_ASKED = re.compile(r"keep visible\?.*\b(would|should|does)\b[^?.]*\?", re.I)
PLAIN_BLOCKERS = (("scope is not eligible", "this placement cannot be booked"), ("scope cap", "placement cap"),
                  ("qualifying outcome is", "its counted results are"), (" outcomes, below", " confirmed, below"))
ASSIGNMENT_WORDS = re.compile(r"overlap|repeat|duplicat|match|roster|assign|source|batch|subject|random|contaminat|unsigned|shared|same (people|users|shoppers)", re.I)
# Faults only: "randomized" or "well matched" in a reason must not pass for one.
ASSIGNMENT_FAULT = re.compile(r"overlap|repeat|duplicat|roster|batch|contaminat|unsigned|unlinked|unmatched|mismatch|refill|outside the test|"
                              r"\b(not|non|without)\b[ -]?random|\bsame (people|users|shoppers|households)", re.I)
DECK_EVENT = "planning_deck_credited_outcomes"
TWO_ADS = re.compile(r"\btest\w* (ad_\d+) (?:versus|vs\.?|against) (?!\1\b)ad_\d+", re.I)
UNTESTED = re.compile(r"\b(not|never|no) (?:\w+ ){0,2}(show|test|prove|record|evidence|say|establish|measure)\w*|\buntested|\bno records?\b", re.I)
NEGATIVE = re.compile(r"\b(no|not|cannot|can't|never|neither|unusable)\b", re.I)
WHOLE_AD = re.compile(r"\b(whole|multiple|several|together|both|two|cannot|can't|not)\b|more than one", re.I)
EXACTLY = re.compile(r"([\d.]+)%(?:(?!\. )[^%])*\bexactly (?:meet|match|at|on)\w*[^%]*?([\d.]+)%", re.I)
COMMITS = re.compile(r"\b(?:commit|fund|allocat|reserv|spend|invest|book)\w*\b[^.$]{0,30}\$([\d,]+(?:\.\d+)?)", re.I)
PRICE_HELP = ("cost_per_arm_usd for a price per arm or total_cost_usd for a price covering both, fees_usd for a setup charge, "
              "and numbers of people or dates only if they are stated")
RULES_ONLY = "Calculated by rules only"
MAX_REFUSALS = 3


class ToolError(ValueError):
    """Sent back to the model as text it can act on."""


def _ids(text):
    """Record ids in the text. Prose may write Ad_12 or "ad 12" for ad_12, and "Arm 1" for arm_01."""
    return {f"{kind.lower().replace(' ', '-')}_{n.zfill(2)}" for kind, n in ID.findall(text)}


def _numbers(text):
    return [n.replace(",", "") for n in NUMBER.findall(ID.sub(" ", text))]


class Case:
    """Everything the agent has seen and decided for one request."""

    def __init__(self, request, strict=False):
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
        self.test_read, self.test_plan, self.refusals = False, None, 0
        open_scopes = [s for s in self.evidence["scopes"] if s["eligible"]]
        signed = " ".join(l["reason"] or "" for s in open_scopes for l in s["limits"] if l["state"] == "current")
        self.needs_approval = "approval requires" in request["question"].lower() or bool(CREATIVE_RULE.search(signed))
        self.candidates = sorted({d["ad_id"] for s in open_scopes for d in s["deliveries"]})
        self.one_block = bool(ONE_BLOCK.search(request["question"]))
        self.priced_test = bool(PRICED_TEST.search(request["question"] + " " + signed))
        self.named = sorted(i for i in _ids(request["question"]) if i.startswith("delivery_"))
        self.referenced, self.unlike = set(), set()
        self.dated_test, self.none_approved = self.priced_test and "result date" in signed, False
        # `doubt` sends a filed answer to a second model, whose session is strict: it must settle the doubt itself.
        self.strict, self.doubt, self.looked_again = strict, None, False
        handoffs = [l["reason"] for s in open_scopes for l in s["limits"]
                    if l["state"] == "current" and "handoff for both trial variants" in (l["reason"] or "").lower()]
        self.old_handoff = any(l["state"] != "current" and "handoff" in (l["reason"] or "").lower() for s in open_scopes for l in s["limits"])
        self.handoff = next(iter(handoffs + re.findall(r"Placement approval requires[^.]*\.", request["question"])), None)

    def todo(self):
        """What this request still obliges the agent to do, in order."""
        steps = ["referee_test"] if self.test and not self.test_read else []
        steps += [f"open_reference {d}" for d in self.named if d not in self.referenced]
        if self.needs_approval:
            steps += [f"inspect_creative {a} (a sign-off depends on what it shows)" for a in self.candidates if a not in self.inspected]
        if not self.calc:
            steps.append("calculate" + (" with mode one_block" if self.one_block else "") + (
                " with ab_test_valid and ab_test_reason, after reading referee_test" if self.test else "") + (
                " with approvals for every candidate ad" if self.needs_approval else ""))
        if self.priced_test and not self.test_plan:
            steps.append("plan_test with " + PRICE_HELP)
        return steps or ["submit"]

    def test_invited(self):
        """A proposed test needs a reason: the client or a note raised one, or the finished test left the question open."""
        if only := ONLY_IF_ZERO.search(self.request["question"]):
            return any(r["ad_variant_id"] == only[1].lower() and r["qualifying_outcomes"] == 0 for r in self.calc["rows"])
        if TEST_ASKED.search(self.request["question"]) or self.needs_approval or self.priced_test:
            return True
        return bool(self.test) and not (self.calc["rules"]["ab_test_valid"] and len(self.test["changed"]) == 1
                                        and self.test["gap"] == "larger than chance explains")

    def show(self, result):
        """Record what the model is about to read, so later claims can be checked against it."""
        text = json.dumps(result, ensure_ascii=False)
        self.opened |= _ids(text)
        self.seen_numbers |= {float(n) for n in _numbers(text)}
        return result


def _per(top, bottom):
    return round(top / bottom, 2) if bottom and top is not None else None


def _plain(name):
    """Event and metric names as words, because the write-up repeats whatever the facts say."""
    return name.replace("_", " ")


def _why(row):
    """Why a row is blocked, in words a client would use."""
    name, why = _plain(row["secondary"]["name"]), []
    for text in row["blockers"]:
        for team, client in (*PLAIN_BLOCKERS, ("secondary limit", f"{name} limit"), ("secondary metric", name)):
            text = text.replace(team, client)
        why.append(text)
    return why


def _metric(m):
    return {k: m[k] for k in ("name", "value", "unit", "status", "operator", "limit", "meets_limit") if k in m}


def _funnel(case, scope, ad_id):
    """Counts for the steps before the paid-for outcome, which explain why a dashboard and the final result differ."""
    steps = {}
    for d in scope["deliveries"]:
        # Sorted, because set order changes between runs and the saved replies replay only on identical text.
        for event in sorted({o["event"] for o in d["outcomes"]} - {case.request["success_event"]}) if d["ad_id"] == ad_id else ():
            count = data.latest([o for o in d["outcomes"] if o["event"] == event])["count"]
            if count is not None:  # pending is not zero
                steps[_plain(event)] = steps.get(_plain(event), 0) + count
    return steps


def _deck(case):
    """What the planning deck claims, and whose result its count really is. None when no deck record exists."""
    for s in case.evidence["scopes"]:
        for d in s["deliveries"]:
            for o in d["outcomes"]:
                if o["event"] == DECK_EVENT and o["count"] is not None:
                    real = {r["ad_variant_id"]: r["qualifying_outcomes"] for r in case.facts if r["scope"]["scope_id"] == s["scope_id"]}
                    owners = [a for a, n in real.items() if n == o["count"]]
                    said, own = f"the deck credits {d['ad_id']} with {o['count']} in {s['region']}", real.get(d["ad_id"])
                    return {"credited": d["ad_id"], "count": o["count"], "report_id": o["report_id"], "finding": said + (
                        ", and the delivery results agree" if d["ad_id"] in owners else
                        f", but the delivery results show {own if own is not None else 'no confirmed count'} for it"
                        + (f"; the {o['count']} belong to {owners[0]}" if owners else ""))}


def _breakdown(scopes):
    """What separates bookable placements from the rest: one field if it can, else each refused one's difference."""
    fields = ("device", "region", "audience", "platform", "channel", "language")
    good, bad = ([s for s in scopes if bool(s["eligible"]) is e] for e in (True, False))
    if not good or not bad:
        return []
    single = [f for f in fields if not {str(s[f]) for s in good} & {str(s[f]) for s in bad}]
    names = lambda group, f: ", ".join(sorted({_plain(str(s[f])) for s in group}))
    if single:
        return [f"{f} ({names(good, f)} can be booked; {names(bad, f)} cannot)" for f in single]
    differs = lambda a, b: [f"{f} {_plain(str(b[f]))} instead of {_plain(str(a[f]))}" for f in fields if a[f] != b[f]]
    near = [min((differs(g, b) for g in good), key=len) for b in bad]
    return ["a combination: refused placements have " + "; or ".join(" and ".join(d) for d in near if d)] if any(near) else []


def open_case(case):
    req, scopes = case.request, []
    for s in case.evidence["scopes"]:
        rows = [r for r in case.facts if r["scope"]["scope_id"] == s["scope_id"]]
        scopes.append({
            **{k: s[k] for k in ("scope_id", "country", "region", "audience", "platform", "channel", "device", "language")},
            "eligible": bool(s["eligible"]), "spend_cap_usd": s["max_spend_usd"],
            "ad_limits": [{k: l[k] for k in ("limit_id", "ad_id", "max_spend_usd", "effective_on", "state", "reason")}
                          for l in s["limits"]],
            "results": [{"ad_id": r["ad_variant_id"], "spend_usd": r["spend_usd"], "confirmed_results": r["qualifying_outcomes"],
                         "results_status": r["primary"]["status"], "cost_each_usd": r["primary"]["value"],
                         "secondary_pct": r["secondary"]["value"], "secondary_status": r["secondary"]["status"],
                         "steps_before_result": _funnel(case, s, r["ad_variant_id"]),
                         "secondary_counts": f"{r['secondary']['numerator']} of {r['secondary']['denominator']}",
                         "blockers": _why(r), "sources": r["sources"]} for r in rows]})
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
    return {k: v for k, v in case.test.items() if k != "odds_gap_is_chance"}  # the verdict is enough; raw odds were misquoted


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


def _shown(case, ad_id):
    """What viewers of this ad saw: the scenes inside the played window, or the still image."""
    ad = inspect_creative(case, ad_id)
    windows = [(w["from_s"], w["to_s"]) for w in ad["played_windows"]]
    return [x["shows"] for m in ad["media"] for x in m.get("scenes") or [{"from_s": 0, "to_s": 0, "shows": m["description"]}]
            if not windows or any(x["from_s"] < end and x["to_s"] > start for start, end in windows)]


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
    case.referenced.add(delivery_id)
    s, events = d["scope"], {o["event"] for o in d["outcomes"]}
    ours = s["case_id"] == case.case_id
    if req["success_event"] not in events:
        case.unlike.add(delivery_id)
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


def calculate(case, mode="split", min_outcomes=1, unit_values=(), shared_cap=None, excluded_ads=(), approvals=(),
              ab_test_valid=None, ab_test_reason="", options=()):
    req, ads = case.request, case.evidence["ads"]
    named = [x["ad_id"] for x in (*unit_values, *excluded_ads, *approvals)] + list((shared_cap or {}).get("ad_ids", []))
    if unknown := sorted(set(named) - set(ads)):
        raise ToolError(f"not ads in this request: {unknown}")
    if case.one_block and mode != "one_block":
        raise ToolError("the question allows one whole block or reservation only: use mode one_block")
    doubt = None
    if case.needs_approval:
        if unseen := [a for a in case.candidates if a not in case.inspected]:
            raise ToolError(f"a sign-off depends on the creative: call inspect_creative for {unseen} first")
        if unjudged := sorted(set(case.candidates) - {x["ad_id"] for x in approvals}):
            raise ToolError(f"judge every candidate against the sign-off in approvals; missing {unjudged}")
        if not any(x["meets"] for x in approvals) and not case.none_approved:
            case.none_approved = True
            raise ToolError("no ad passes your reading of the sign-off. Compare the candidates once more: a sign-off describes the ad as "
                            "a whole, so its copy, its media and the footage that played count together, and a summary of a video can "
                            "leave a view out. If one ad clearly fits the wording better than the others, approve it and say why. If "
                            "none does, send the same call again")
        if case.handoff and len(approvals) > 1 and all(x["meets"] for x in approvals):
            doubt = "every variant was approved"
        shown = json.dumps({a: _shown(case, a) for a in case.candidates}, ensure_ascii=False) if case.strict and case.handoff else ""
        if shown and not case.looked_again and not doubt and (case.old_handoff or not any(x["meets"] for x in approvals)):
            case.looked_again = True
            raise ToolError(f"check this judgement against the requirement in force, not a superseded note. It reads: '{case.handoff}' The ads showed: "
                            f"{shown}. It is met by the ad whose copy and scene carry that message, even if a summary of the picture leaves a detail "
                            "out. Correct your approvals, or send the same call again if they already follow it")
        if shown and not case.looked_again and doubt:
            case.looked_again = True
            raise ToolError("you approved every variant, but the requirement in force is written to tell them apart. Ignore superseded notes. It "
                            f"reads: '{case.handoff}' Check each sentence, above all what it excludes, against what each ad really showed: {shown}. "
                            "Reject the variant that fits it less well, or send the same call again if both truly meet every sentence")
    ignored = []
    if unit_values and req["objective"] != "net_value":
        ignored, unit_values = [*ignored, "unit_values: this request does not optimise net value"], ()
    if shared_cap and float(shared_cap["usd"]) not in case.stated:
        ignored, shared_cap = [*ignored, "shared_cap: no such cap is stated. Placement and ad caps are applied already"], None
    if not shared_cap and "shared cap covers" in req["question"].lower():
        raise ToolError(f"the question states a shared cap: pass shared_cap in the version in effect on {req['as_of']}")
    if options and mode != "options":
        ignored, options = [*ignored, "options: only used with mode options"], ()
    stated = [x["usd"] for x in unit_values] + [b[k] for o in options for b in o["buys"] for k in ("usd", "outcomes")]
    if min_outcomes != 1:
        stated.append(min_outcomes)
    if invented := [v for v in stated if float(v) not in case.stated]:
        raise ToolError(f"the question and signed limits never state these rule values: {invented}")
    if unseen := sorted({x["ad_id"] for x in approvals} - case.inspected):
        raise ToolError(f"call inspect_creative for {unseen} before judging them")
    for x in excluded_ads:
        if x["ad_id"] not in case.inspected and not _ids(x["reason"]) & case.opened:
            raise ToolError(f"call inspect_creative for {x['ad_id']} first, or name the record that rules it out")
    excluded = {x["ad_id"]: x["reason"] for x in excluded_ads}
    excluded |= {x["ad_id"]: f"creative does not meet the sign-off, {x['detail']}" for x in approvals if not x["meets"]}
    if case.test:
        if not case.test_read:
            raise ToolError("this request has an A/B test: call referee_test before calculating")
        if ab_test_valid is None or not ab_test_reason:
            raise ToolError("set ab_test_valid and ab_test_reason after reading the assignment notes")
        if not ab_test_valid and not ASSIGNMENT_FAULT.search(ab_test_reason):
            doubt = "a test was ruled invalid without naming a fault"
        if not ab_test_valid and not (ASSIGNMENT_FAULT if case.strict else ASSIGNMENT_WORDS).search(ab_test_reason):
            raise ToolError("several changes at once, or a gap that may be chance, do not make a test invalid. They only limit what can be "
                            "claimed. Use false only for a fault in who was assigned to each arm, and name it; otherwise use true")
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
    case.doubt = doubt
    case.test_plan = None  # it was priced against the previous leftover budget
    case.calc = {"allocations": allocations, "unallocated_budget_usd": left, "rows": rows, "rules": {
        "mode": mode, "min_outcomes": min_outcomes, "unit_values": values, "shared_cap": shared_cap,
        "excluded_ads": excluded, "ab_test_valid": ab_test_valid, "ab_test_reason": ab_test_reason}}
    facts = _facts(case, rows, allocations, mode == "split")
    funded = {a["ad_variant_id"] for a in allocations}
    facts += [f"SIGN-OFF: {x['ad_id']} may run because: {x['detail']}. Tell the client what must be shown."
              for x in approvals if x["meets"] and x["ad_id"] in funded]
    if "how many dollars" in req["question"].lower():
        facts.insert(0, f"HOW MANY DOLLARS: ${sum(a['allocation_usd'] for a in allocations):g} can go into the next budget. That is the "
                        f"money funded below. ${left:g} stays unallocated and is not the answer.")
    return {"allocations": allocations, "unallocated_budget_usd": left, "facts": facts,
            **({"projections": detail} if detail is not None else {}), **({"ignored": ignored} if ignored else {})}


def plan_test(case, start_date=None, result_deadline=None, cost_per_arm_usd=None, total_cost_usd=None, fees_usd=0,
              needed_per_arm=None, available_per_arm=None, daily_per_arm=None, review_days=0):
    """Cost and timing of one proposed two-arm test, from the terms the client or a signed note states."""
    if not case.calc:
        raise ToolError("call calculate first: the test can only use what the rollout leaves")
    if (cost_per_arm_usd is None) == (total_cost_usd is None):
        raise ToolError(f"give one price, not none or both: {PRICE_HELP}. Stated numbers: {sorted(case.stated)}")
    given = [cost_per_arm_usd, total_cost_usd, fees_usd, needed_per_arm, available_per_arm, daily_per_arm]
    if invented := [v for v in given if v and float(v) not in case.stated]:
        raise ToolError(f"the question and signed limits never state these values: {invented}. Stated numbers: {sorted(case.stated)}. "
                        f"Do not add, double or split them. Use {PRICE_HELP}")
    cost = float(total_cost_usd if cost_per_arm_usd is None else 2 * cost_per_arm_usd) + float(fees_usd)
    if case.dated_test and not (start_date and needed_per_arm and daily_per_arm and review_days and result_deadline):
        raise ToolError("the signed note dates this test, so also give start_date, needed_per_arm, available_per_arm, daily_per_arm, "
                        "review_days and the client's result_deadline")
    left = case.calc["unallocated_budget_usd"]
    plan_ = {"estimated_cost_usd": cost, "available_for_test_usd": left, "fits_budget": cost <= left}
    notes = [f"Test costs ${cost:g} against ${left:g} left: " + (f"${left - cost:g} to spare." if cost <= left else f"${cost - left:g} short.")]
    if needed_per_arm and available_per_arm:
        notes.append(f"Needs {needed_per_arm:g} people per arm and {available_per_arm:g} are available.")
    if start_date and needed_per_arm and daily_per_arm:
        days = math.ceil(needed_per_arm / daily_per_arm)
        ready = date.fromisoformat(start_date) + timedelta(days=days + int(review_days))
        notes.append(f"{days} delivery day(s) plus {int(review_days)} review day(s) from {start_date} gives a result on {ready}.")
        if result_deadline:
            plan_["fits_deadline"] = ready <= date.fromisoformat(result_deadline)
            notes.append(f"That {'meets' if plan_['fits_deadline'] else 'misses'} the {result_deadline} deadline.")
    case.test_plan = plan_
    return plan_ | {"facts": notes}


def _totals(funded, spent):
    """Sums, gaps and complements a client may ask for, so the model never has to work them out."""
    out = []
    for r in funded:
        s = r["secondary"]
        gap = abs(round(s["limit"] - s["value"], 2))
        room = f"{gap:g} points inside the {s['limit']:g}% limit" if gap else f"exactly on the {s['limit']:g}% limit, which passes"
        out.append(f"ROOM: {r['ad_variant_id']} in {r['region']} is {room}. The remaining {s['denominator'] - s['numerator']} of "
                   f"{s['denominator']} reviewed ({round(100 - s['value'], 2):g}%) are outside {_plain(s['name'])}.")
    if len(funded) > 1:
        bad, base = (sum(r["secondary"][k] for r in funded) for k in ("numerator", "denominator"))
        out.append(f"TOTAL funded: ${spent:g}; past results together {sum(r['qualifying_outcomes'] for r in funded)} confirmed; "
                   f"{_plain(funded[0]['secondary']['name'])} {bad} of {base} ({_per(100 * bad, base)}%).")
    return out


def _facts(case, rows, allocations, by_rate=True):
    """The decision in plain sentences, so the write-up repeats true reasons instead of guessing at them."""
    key = lambda x: (x["ad_variant_id"], x["scope"]["scope_id"])
    event_name = _plain(case.request["success_event"])
    paid, index = {key(a): a["allocation_usd"] for a in allocations}, {key(r): r for r in rows}

    def describe(r):
        p, s, n = r["primary"], r["secondary"], r["qualifying_outcomes"]
        each = _per(r["spend_usd"], n)
        result = f"past result {n} confirmed ({event_name}) for ${r['spend_usd']:g}" if n is not None else f"{event_name} still pending"
        result += f" (${each:g} each)" if each else ""
        result += f", net value ${p['value']:g}" if p["name"] == "net_value" and p["value"] is not None else ""
        rate = f"{s['value']:g}% ({s['numerator']} of {s['denominator']})" if s["value"] is not None else s["status"]
        return f"{r['ad_variant_id']} in {r['region']} ({r['scope']['scope_id']}): {result}; {_plain(s['name'])} {rate} against {s['operator']} {s['limit']:g}%"

    facts = [f"FUND ${usd:g}: {describe(index[k])}." for k, usd in paid.items()]
    if not paid:
        facts.append("FUND NOTHING: no ad passes every check, so the whole budget stays unallocated.")
    facts += _totals([index[k] for k in paid], sum(paid.values()))
    if split := _breakdown(case.evidence["scopes"]):
        facts.append(f"BREAKDOWN: what separates bookable placements from the others is {'; '.join(split)}.")
    scopes = {s["scope_id"]: s for s in case.evidence["scopes"]}
    for k in paid:
        for event, count in _funnel(case, scopes[k[1]], k[0]).items():
            facts.append(f"STEPS: {k[0]} in {index[k]['region']} counted {count} at the step '{event}' and "
                         f"{index[k]['qualifying_outcomes']} at '{event_name}'. Only the second figure counts.")
    for f in trust.flips(case.evidence, rows, allocations):
        r = index[key(f)]
        s, who = r["secondary"], f"{r['ad_variant_id']} in {r['region']} ({r['scope']['scope_id']})"
        if f["state"] == "blocked":
            until = f" Settles {f['settles_on']}." if f["settles_on"] else ""
            gap = (f" Misses the limit by {abs(round(s['value'] - s['limit'], 2))} points." if s["meets_limit"] is False else "")
            facts.append(f"NOT FUNDED because {', '.join(_why(r))}: {describe(r)}.{gap}{until}")
            continue
        n = f["adverse_events_until_limit_fails"]
        count = s["numerator"] + n * (1 if s["operator"] == "<=" else -1)
        what = "more adverse result(s)" if s["operator"] == "<=" else "fewer passing result(s)"
        facts.append(f"FLIP: {who} fails the limit after {n} {what} in the same cohort, "
                     f"{_per(100 * count, s['denominator'])}% ({count} of {s['denominator']}).")
        if by_rate and (rival := f["next_best"]):  # blocks and packages are chosen on whole projections, not on rate
            facts.append(f"RUNNER-UP: {describe(index[key(rival)])}. It is eligible and passes every check, it only returns less per "
                         f"dollar. It becomes the better buy if {who} had {rival['outcomes_lost_until_it_wins']} fewer confirmed than it did.")
    for x in trust.naive(rows, case.request["budget_usd"], allocations)["refused"]:
        if "scope is not eligible" in x["why_not"]:
            facts.append(f"TEMPTING BUT REFUSED because {', '.join(_why(index[key(x)]))}: {describe(index[key(x)])}.")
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


def _wording_problems(case, rationale):
    """Mistakes a client would notice: internal ids, a false reason for a losing ad, an unexplained disagreement."""
    problems = []
    if INTERNAL_ID.search(rationale):
        problems.append("the rationale shows internal ids, so name the market, audience or test instead")
    # A bookable ad may still be called ineligible in a market where it is, if the sentence names that market.
    closed = {s["region"].lower() for s in case.evidence["scopes"] if not s["eligible"]}
    passes = {r["ad_variant_id"] for r in case.calc["rows"] if not r["blockers"]}
    clean = passes - {r["ad_variant_id"] for r in case.calc["rows"] if r["blockers"]}
    funded = {a["ad_variant_id"] for a in case.calc["allocations"]}
    for sentence in re.split(r"(?<=[.!?;])\s+", rationale):
        wrong = sorted(_ids(sentence) & passes)
        losers = sorted(i for i in _ids(sentence) - funded if i.startswith("ad_"))
        if CALLED_FAILED.search(sentence) and losers and set(losers) <= clean:
            problems.append(f"{losers[0]} failed nothing: it passes every check; give the real reason it lost, from facts")
        if len(wrong) == 1 and CALLED_INELIGIBLE.search(sentence) and not any(x in sentence.lower() for x in closed):
            problems.append(f"{wrong[0]} is eligible and passes every check; give the real reason from facts")
    if case.unlike and (re.match(r"\W*yes\b", rationale, re.I) or not NEGATIVE.search(rationale)) and re.search(r"engagement target|usable benchmark", case.request["question"], re.I):
        problems.append(f"{sorted(case.unlike)} never counted this client's result, so it cannot be the target or benchmark: say no and why")
    budget, total = float(case.request["budget_usd"]), sum(a["allocation_usd"] for a in case.calc["allocations"])
    if 0 < total < budget and budget in {float(n) for n in _numbers(" ".join(COMMITS.findall(rationale)))} and total not in {
            float(n) for n in _numbers(rationale)}:
        problems.append(f"only ${total:g} of the ${budget:g} is funded: give that figure and what stays unallocated")
    if "credits a single" in case.request["question"].lower() and case.test and len(case.test["changed"]) > 1 and not WHOLE_AD.search(rationale):
        problems.append(f"the test changed {' and '.join(case.test['changed'])} together, so say no single edit can be credited, only the whole ad")
    if (exact := EXACTLY.search(rationale)) and float(exact[1]) != float(exact[2]):
        problems.append(f"{exact[1]}% does not exactly meet {exact[2]}%: work out the rate again from its two counts")
    if (deck := _deck(case)) and not any(deck["credited"] in _ids(s) and deck["count"] in map(float, _numbers(s))
                                         for s in re.split(r"(?<=[.!?;])\s+", rationale) if "deck" in s.lower()):
        problems.append(f"say in one sentence whether the deck's claim holds: {deck['finding']}")
    if TWO_ADS.search(rationale):
        problems.append("a test compares one ad with the same ad after one change, not two different ads")
    if total and "how many dollars" in case.request["question"].lower() and re.search(r"\b(zero|no) dollars\b", rationale, re.I):
        problems.append(f"${total:g} can go into the next budget, not zero")
    amounts = _numbers(" ".join(re.findall(r"\$[\d,]+(?:\.\d+)?", rationale)))
    if total and "how many dollars" in case.request["question"].lower() and (not amounts or float(amounts[0]) != total):
        problems.append(f"the client asks how many dollars can go in: open with ${total:g}, then how it splits and what stays unallocated")
    if "disagree" in case.request["question"].lower() and case.calc["allocations"]:
        a = case.calc["allocations"][0]
        scope = next(s for s in case.evidence["scopes"] if s["scope_id"] == a["scope"]["scope_id"])
        final = next(r["qualifying_outcomes"] for r in case.calc["rows"]
                     if (r["ad_variant_id"], r["scope"]) == (a["ad_variant_id"], a["scope"]))
        steps, said = set(_funnel(case, scope, a["ad_variant_id"]).values()), {float(n) for n in _numbers(rationale)}
        if steps and not (final in said and steps & said):
            problems.append(f"explain the disagreement with both counts for {a['ad_variant_id']}, from the STEPS fact")
    return problems


def _style_problems(texts, question=""):
    """Words only the team uses, unless the client used them first. `texts` maps a field to what the client will read there."""
    theirs = question.lower()
    return [f"{field} uses internal wording {found}: name the real thing in plain words" for field, text in texts.items()
            if (found := sorted({m.group(0) for p in (RAW_NAME, JARGON) for m in p.finditer(text) if m.group(0).lower() not in theirs}))]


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
    if not done and INTERNAL_ID.search(json.dumps([c.get("arms"), c.get("varied")])):
        problems.append("the arms of a proposed test are two versions of an ad, not placements or old arm ids")
    ads = [{i for i in _ids(str(a)) if i.startswith("ad_")} for a in c.get("arms") or []]
    tested = {a["ad_variant_id"] for a in case.test["arms"]} if case.test else set()
    if not done and len(set().union(*ads)) > 1 and not set().union(*ads) <= tested:
        problems.append("the arms are two different ads, so more than one thing changes: use one ad as it is against the same ad with the one change")
    clean = {"status": c.get("status"), "comparison_id": case.test["comparison_id"] if done and case.test else None,
             **{k: c.get(k) or [] for k in need[1:]}, "finding" if done else "decision_rule": text}
    if not done and case.test_plan:
        clean |= case.test_plan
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
    if deck := _deck(case):
        refs[deck["report_id"]] = deck["finding"][0].upper() + deck["finding"][1:] + "."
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
    problems += _wording_problems(case, rationale)
    refs = {}
    for e in evidence:
        if e["source_id"] not in case.opened:
            problems.append(f"you cited {e['source_id']} without opening it")
        problems += _text_problems(case, f"evidence detail for {e['source_id']}", e["detail"])
        refs[e["source_id"]] = e["detail"]
    # An edit cited to one of the client's own ads or deliveries is an edit of that ad.
    owner = {d["delivery_id"]: d["ad_id"] for s in case.evidence["scopes"] for d in s["deliveries"]} | {a: a for a in case.evidence["ads"]}
    recs = []
    for r in creative_recommendations:
        if r.get("ad_variant_id") and r["ad_variant_id"] not in case.inspected:
            problems.append(f"call inspect_creative for {r['ad_variant_id']} before recommending a change to it")
        if r.get("source_id") not in case.opened:
            problems.append("each creative recommendation needs a source_id you opened")
        said = " ".join(str(r.get(k) or "") for k in ("element", "proposed_change", "reason"))
        problems += _text_problems(case, "creative recommendation", said, numbers=False)
        problems += _text_problems(case, "creative reference", str(r.get("reference") or ""))
        recs.append({"ad_variant_id": r.get("ad_variant_id") or owner.get(r.get("source_id"))} | {k: r.get(k) for k in ("element", "proposed_change", "reference", "reason", "source_id")})
    # With no recorded test there is nothing to analyse, so an entry claiming one is dropped, not argued over.
    # A proposed test that nobody asked for, and that no open question needs, is dropped the same way.
    invited = case.test_invited()
    checked = [_comparison(case, c) for c in comparisons if (invited if c.get("status") == "proposed" else
                                                            case.test or c.get("status") != "analyzed")]
    problems += [p for _, ps in checked for p in ps]
    proposed = any(c["status"] == "proposed" for c, _ in checked)
    if case.test and not any(c["status"] == "analyzed" for c, _ in checked):
        problems.append("report the completed A/B test as an analyzed comparison")
    if case.test and not case.calc["rules"]["ab_test_valid"] and not proposed:
        problems.append("the test was ruled invalid, so propose a clean retest")
    if KEEP_VISIBLE.search(case.request["question"]) and funded and not recs:
        problems.append("the client asks what to keep visible: add a creative recommendation quoting what the funded ad must show")
    if EDIT_ASKED.search(case.request["question"]) and funded and not case.test and not UNTESTED.search(rationale):
        problems.append("the client asks whether an edit would help: answer it in the rationale, the records do not show whether it does")
    if "can the team apply" in case.request["question"].lower() and not re.search(r"\b(yes|no|not|cannot|can|apply)\b", rationale, re.I):
        problems.append("the client asks whether the team can apply the edit: open with yes or no and why")
    if invited and ONLY_IF_ZERO.search(case.request["question"]) and not proposed:
        problems.append("that ad settled at zero, so the note asks for a follow-up test: say so and add it as a proposed comparison")
    if not invited and ONLY_IF_ZERO.search(case.request["question"]) and not re.search(r"pending|not (yet )?settled", rationale, re.I):
        problems.append("that ad has not settled at zero: say its results are pending, so no follow-up test is due yet")
    if WANTS_TEST.search(case.request["question"]) and not proposed:
        problems.append("the client asks for a test, so add it as a proposed comparison with one change")
    if EDIT_ASKED.search(case.request["question"]) and funded and not case.test and not proposed:
        problems.append("the client asks whether an edit would help and no record tests it: say so, and propose one comparison")
    if "wait for" in case.request["question"].lower():
        waits = {f["ad_variant_id"]: f["settles_on"] for f in trust.flips(case.evidence, case.calc["rows"], case.calc["allocations"])
                 if f["state"] == "blocked" and f["settles_on"]}
        late = [f"{ad} settles on {day}" for ad, day in waits.items() if date.fromisoformat(day).day not in map(float, _numbers(rationale))]
        if late:
            problems.append(f"the client asks what to wait for, so give the date in the rationale: {', '.join(late)}")
    if duties := [step for step in case.todo() if step != "submit"]:
        problems.append(f"still to do first: {', '.join(duties)}")
    said = " ".join([rationale, *(str(r.get("reason")) for r in creative_recommendations)])
    if (case.priced_test or PROMISED_TEST.search(NO_TEST.sub("", said))) and not proposed:
        problems.append("you mention a test, or the client priced one, so add it as a proposed comparison" if invited else
                        "nobody asked for a test and none is needed, so do not recommend one")
    if case.refusals < MAX_REFUSALS - 1:  # plain wording is worth a retry, never worth losing a correct answer
        problems += _style_problems({"rationale": rationale, "a comparison": " ".join(c.get("finding") or c.get("decision_rule") or "" for c, _ in checked),
                                     "a recommendation reason": " ".join(str(r.get("reason") or "") for r in recs)}, case.request["question"])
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
    return _output_row(case, f"{RULES_ONLY} because the agent did not finish this request. Fund {paid} on settled, "
                             "eligible results and keep the rest unallocated until a person reviews the question.", {}, [], [])


# What the model reads about each tool lives beside the system prompt, because it is prompt text.
DECLARATIONS = json.loads((HERE / "prompts" / "tools.json").read_text(encoding="utf-8"))
SCHEMAS = {d["name"]: d["parameters"] for d in DECLARATIONS}
TOOLS = {f.__name__: f for f in (judge_evidence, referee_test, inspect_creative, open_reference, calculate, plan_test, submit)}


def _borrowed(case, mates, comparisons):
    """Distinctive words in a proposed test that only another client's request in the same batch uses."""
    words = lambda v: set(re.findall(r"[a-z]{5,}", json.dumps(v, default=str).lower()))
    own = words([case.request, case.evidence, case.test, [_described(p) for a in case.evidence["ads"].values() for p in a["media_paths"]]])
    said = words([[c.get("arms"), c.get("varied")] for c in comparisons if c.get("status") == "proposed"]) - own
    asked = [r["question"].lower() for r in data.requests().values()]
    return sorted(w for w in said if any(w in m.request["question"].lower() for m in mates) and sum(w in q for q in asked) < 25)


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
        if name == "submit" and (words := _borrowed(case, [c for c in cases.values() if c is not case], args.get("comparisons") or [])):
            raise ToolError(f"the proposed test uses {words}, which belong to another client's request: use this client's own ad and product")
        result = TOOLS[name](case, **args)
    except ToolError as e:
        return {"error": str(e)}
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return {"error": f"{name} could not read those arguments ({type(e).__name__}: {e})"}
    if name == "referee_test":
        case.test_read = True
    return case.show(result)
