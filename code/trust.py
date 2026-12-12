"""Should I believe this number? Labels evidence, checks A/B tests and finds what would flip a plan.

Code supplies facts the model cannot miscount. Whether a test's assignment notes make it valid is the
agent's judgement, passed back in through `rejected_ads`.
"""
import math
import re

from data import UNSIGNED, latest
from plan import allocate, return_per_dollar

# One catalog field, but several details inside it can differ at once.
WHOLE = {"copy", "image or video", "part of the video that played"}
CONTROL = re.compile(r"\b(control|incumbent)\b", re.I)


def _verdict(report, best, scope, value, wanted):
    """(label, reason) for one report. First matching rule wins."""
    if not wanted:
        return "discount", "a funnel step or side metric, not the result the client pays for"
    if report is not best:
        if UNSIGNED.search(report.get("measurement_definition") or ""):
            return "reject", f"unsigned export; {best['report_id']} is the signed count"
        return "reject", f"replaced by {best['report_id']} reported on {best['reported_on']}"
    if not scope["eligible"]:
        return "discount", "real result, but from a placement this client cannot buy"
    if value is None:
        return "discount", f"still pending, settles {report['settles_on'] or 'on an unknown date'}"
    return "believe", "newest settled report for an eligible placement"


def judge(ev):
    """One believe / discount / reject label per visible outcome and secondary report."""
    req, out = ev["request"], []
    for scope in ev["scopes"]:
        for d in scope["deliveries"]:
            for kind, name, field, wanted in (("outcomes", "event", "count", req["success_event"]),
                                              ("secondary", "metric", "numerator", req["secondary_metric"])):
                best = latest([r for r in d[kind] if r[name] == wanted])
                for r in d[kind]:
                    label, reason = _verdict(r, best, scope, r[field], r[name] == wanted)
                    out.append({"source_id": r["report_id"], "ad_variant_id": d["ad_id"],
                                "scope_id": scope["scope_id"], "measures": r[name], "value": r[field],
                                "label": label, "reason": reason})
    return out


def _chance(a, b):
    """Two-sided exact odds of a split this uneven if both ads earned outcomes at the same rate per dollar."""
    n, share = a["qualifying_outcomes"] + b["qualifying_outcomes"], a["spend_usd"] / (a["spend_usd"] + b["spend_usd"])
    odds = [math.comb(n, k) * share ** k * (1 - share) ** (n - k) for k in range(n + 1)]
    return round(min(1, sum(p for p in odds if p <= odds[a["qualifying_outcomes"]] * (1 + 1e-9))), 4)


def _changes(ev, ads, windows):
    """What really differed between the arms, read from the catalog and playback logs, not the test notes."""
    a, b = (ev["ads"][x] for x in ads)
    found = []
    if a["ad_copy"] != b["ad_copy"]:
        short, long = sorted((a["ad_copy"], b["ad_copy"]), key=len)
        found.append("opening line added to the copy" if long.endswith(short) else "copy")
    found += [label for key, label in (("cta", "CTA"), ("media_paths", "image or video")) if a[key] != b[key]]
    if windows[0] != windows[1]:
        found.append("part of the video that played")
    return found


def referee(ev, rows):
    """Facts needed to rule on the request's A/B test, or None when it has no test."""
    arms, by_key = {}, {(r["scope"]["scope_id"], r["ad_variant_id"]): r for r in rows}
    for scope in ev["scopes"]:
        for d in scope["deliveries"]:
            for t in d["ab_tests"]:
                arm = arms.setdefault(t["arm_id"], {"arm_id": t["arm_id"], "ad_variant_id": d["ad_id"], "batches": [],
                                                    "notes": [], "windows": set(), "comparison_id": t["comparison_id"]})
                arm["batches"].append({"delivery_id": d["delivery_id"], "scope_id": scope["scope_id"],
                                       "eligible": bool(scope["eligible"]), "spend_usd": d["spend_usd"]})
                arm["windows"] |= {(v["segment_start_ms"], v["segment_end_ms"]) for v in d["video_segments"]}
                arm["notes"] += [n for n in (t["assignment_method"], t["held_fixed"], t["changed_element"])
                                 if n not in arm["notes"]]
                if CONTROL.search(t["changed_element"]):
                    arm["original"] = True
    if len(arms) != 2:
        return None
    arms = [arms[k] for k in sorted(arms)]
    scopes = [{b["scope_id"] for b in arm["batches"]} for arm in arms]
    shared = scopes[0] & scopes[1]
    for arm in arms:
        # Batches are pooled only inside one scope. A batch kept in another scope is reported on its own.
        arm["results"] = [{k: r[k] for k in ("scope", "spend_usd", "qualifying_outcomes", "primary", "secondary")}
                          for s in dict.fromkeys(b["scope_id"] for b in arm["batches"])
                          if (r := by_key.get((s, arm["ad_variant_id"])))]
    main = [by_key.get((s, arm["ad_variant_id"])) for s in sorted(shared)[:1] for arm in arms]
    usable = len(main) == 2 and all(r and r["qualifying_outcomes"] is not None and r["spend_usd"] for r in main)
    changed = _changes(ev, [arm["ad_variant_id"] for arm in arms], [arm.pop("windows") for arm in arms])
    return {
        "comparison_id": arms[0].pop("comparison_id"), "arms": [{k: v for k, v in a.items() if k != "comparison_id"} for a in arms],
        "original_ad": next((a["ad_variant_id"] for a in arms if a.get("original")), None),
        "changed": changed,
        "credit": ("the whole ad only: several things changed together" if len(changed) != 1 else
                   f"the {changed[0]} alone" if changed[0] not in WHOLE else
                   f"the {changed[0]} as a whole: look inside it before crediting one detail"),
        "batch_outside_the_test_scope": scopes[0] != scopes[1],
        "odds_gap_is_chance": (odds := _chance(*main) if usable else None),
        "gap": ("not measurable yet" if odds is None else "too small to rule out chance" if odds > 0.05 else "larger than chance explains"),
    }


def rejected_ads(ref, valid):
    """Team rule: an invalid test earns the challenger nothing, and the original stands on its own results."""
    if valid or not ref["original_ad"]:
        return set()
    return {a["ad_variant_id"] for a in ref["arms"]} - {ref["original_ad"]}


def _slack(row):
    """Further adverse events the secondary limit can absorb. Negative means it is already missed by that many."""
    s = row["secondary"]
    edge = s["limit"] * s["denominator"] / 100
    if s["operator"] == "<=":
        return math.floor(edge + 1e-9) - s["numerator"]
    return s["numerator"] - math.ceil(edge - 1e-9)


def _outcomes_to_lose(row, rival):
    """Outcomes the funded ad can lose and still return at least as much per dollar as its rival."""
    n, spend = row["qualifying_outcomes"], row["spend_usd"]
    net = row["primary"]["name"] == "net_value"
    unit = (row["primary"]["value"] + spend) / n if net else 1
    needed = (return_per_dollar(rival) * spend + (spend if net else 0)) / unit
    return n - math.ceil(needed - 1e-9)


def flips(ev, rows, allocations):
    """What would change this plan: the margins of each funded ad, and what each better-looking loser lacks."""
    settles = {r["report_id"]: r["settles_on"] for s in ev["scopes"] for d in s["deliveries"]
               for r in d["outcomes"] + d["secondary"]}
    paid = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocations}
    key = lambda r: (r["ad_variant_id"], r["scope"]["scope_id"])
    ranked = sorted((r for r in rows if not r["blockers"]), key=return_per_dollar, reverse=True)
    funded, out = [r for r in ranked if key(r) in paid], []
    for r in funded:
        rival = next((x for x in ranked[ranked.index(r) + 1:]), None)
        out.append({"ad_variant_id": r["ad_variant_id"], "scope": r["scope"], "state": "funded",
                    "adverse_events_until_limit_fails": _slack(r) + 1,
                    "next_best": rival and {"ad_variant_id": rival["ad_variant_id"], "scope": rival["scope"],
                                            "outcomes_lost_until_it_wins": _outcomes_to_lose(r, rival) + 1}})
    floor = min(map(return_per_dollar, funded), default=0)
    for r in rows:
        if not r["blockers"] or "scope is not eligible" in r["blockers"]:
            continue
        known = r["qualifying_outcomes"] is not None and r["primary"]["value"] is not None
        ruled_out = any(b.startswith("ruled out") for b in r["blockers"])
        if known and return_per_dollar(r) <= floor and not ruled_out:
            continue
        waits = [settles[i] for i in r["sources"]["outcomes"] + r["sources"]["secondary"] if settles[i]]
        out.append({"ad_variant_id": r["ad_variant_id"], "scope": r["scope"], "state": "blocked",
                    "blockers": r["blockers"], "settles_on": max(waits, default=None),
                    "adverse_events_over_limit": -_slack(r) if r["secondary"]["meets_limit"] is False else None})
    return out


def naive(rows, budget, allocations):
    """What chasing the best-looking number would book, and why each pick we refused is wrong.

    Deliberately careless: it ignores eligibility and the secondary limit. A baseline, not a rival method.
    """
    careless = [r | {"blockers": []} for r in rows if r["qualifying_outcomes"] and r["primary"]["value"] is not None]
    plan, _ = allocate(careless, budget)
    ours = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocations}
    why = {(r["ad_variant_id"], r["scope"]["scope_id"]): r["blockers"] for r in rows}
    refused = [a | {"why_not": why[a["ad_variant_id"], a["scope"]["scope_id"]] or ["a better return took the budget"]}
               for a in plan if (a["ad_variant_id"], a["scope"]["scope_id"]) not in ours]
    return {"plan": plan, "refused": refused}
