"""Deterministic metrics and budget split. The LLM picks the rules, this file does the arithmetic."""
import math
import operator
from itertools import combinations

from data import latest

COMPARE = {"<=": operator.le, ">=": operator.ge}


def _total(reports, field):
    """Sum a field over deliveries. Returns (value, status)."""
    if not reports or any(r is None for r in reports):
        return None, "unavailable"
    if any(r[field] is None for r in reports):
        return None, "pending"
    return sum(r[field] for r in reports), "confirmed"


def _unit_value(request, ad_id, unit_values):
    value = (unit_values or {}).get(ad_id, request["outcome_value_usd"])
    if value in (None, ""):
        raise ValueError(f"{request['case_id']}: net_value needs a value per outcome for {ad_id}")
    return float(value) - float(request["incentive_cost_usd"] or 0)


def metrics(ev, unit_values=None, min_outcomes=1, excluded_ads=None):
    """One row per (scope, ad) that ran. `blockers` is empty when the row may be funded.

    unit_values: {ad_id: usd contribution per outcome} when the question or a signed limit states it.
    excluded_ads: {ad_id: reason} for ads ruled out by something other than their results.
    """
    req, rows, excluded_ads = ev["request"], [], excluded_ads or {}
    limit, meets = float(req["secondary_limit_pct"]), COMPARE[req["secondary_operator"]]
    for scope in ev["scopes"]:
        caps = {l["ad_id"]: l for l in scope["limits"] if l["state"] == "current"}
        for ad_id in dict.fromkeys(d["ad_id"] for d in scope["deliveries"]):
            runs = [d for d in scope["deliveries"] if d["ad_id"] == ad_id]
            primary = [latest([o for o in d["outcomes"] if o["event"] == req["success_event"]]) for d in runs]
            second = [latest([s for s in d["secondary"] if s["metric"] == req["secondary_metric"]]) for d in runs]
            spend = sum(d["spend_usd"] for d in runs)
            outcomes, status = _total(primary, "count")
            num, num_status = _total(second, "numerator")
            den = _total(second, "denominator")[0]
            if num_status == "confirmed" and not den:
                num_status = "unavailable"
            # Compare counts, not the rounded percentage, so a rate exactly on the limit passes.
            ok = meets(num * 100, limit * den) if num_status == "confirmed" else None

            value = outcomes
            if status == "confirmed" and req["objective"] == "net_value":
                value = round(_unit_value(req, ad_id, unit_values) * outcomes - spend, 2)
            elif status == "confirmed" and req["objective"] == "cost_per_outcome":
                value = round(spend / outcomes, 2) if outcomes else None
                status = status if outcomes else "unavailable"

            cap = caps.get(ad_id)
            blockers = [text for failed, text in (
                (not scope["eligible"], "scope is not eligible"),
                (scope["max_spend_usd"] == 0, "scope cap is $0"),
                (cap and cap["max_spend_usd"] == 0, "ad cap is $0"),
                (ad_id in excluded_ads, f"ruled out: {excluded_ads.get(ad_id)}"),
                (outcomes is None, f"qualifying outcome is {status}"),
                (outcomes is not None and outcomes < min_outcomes, f"{outcomes} outcomes, below the minimum {min_outcomes}"),
                (ok is None, f"secondary metric is {num_status}"),
                (ok is False, "secondary limit is missed"),
                (req["objective"] == "net_value" and value is not None and value <= 0, "net value is not positive"),
            ) if failed]
            rows.append({
                "ad_variant_id": ad_id, "scope": {"scope_id": scope["scope_id"]}, "region": scope["region"],
                "spend_usd": round(spend, 2), "qualifying_outcomes": outcomes,
                "primary": {"name": req["objective"], "value": value, "status": status,
                            "unit": "count" if req["objective"] == "max_confirmed_outcomes" else "USD"},
                "secondary": {"name": req["secondary_metric"], "unit": "percent", "status": num_status,
                              "value": round(100 * num / den, 2) if ok is not None else None,
                              "numerator": num, "denominator": den,
                              "operator": req["secondary_operator"], "limit": limit, "meets_limit": ok},
                "scope_cap_usd": scope["max_spend_usd"], "ad_cap_usd": cap and cap["max_spend_usd"],
                "blockers": blockers,
                "sources": {"deliveries": [d["delivery_id"] for d in runs],
                            "outcomes": [r["report_id"] for r in primary if r],
                            "secondary": [r["report_id"] for r in second if r],
                            "limit": cap and cap["limit_id"]},
            })
    return rows


def return_per_dollar(row):
    """Outcomes (or net value) per historical ad dollar. Higher is better for every objective."""
    gain = row["primary"]["value"] if row["primary"]["name"] == "net_value" else row["qualifying_outcomes"]
    return gain / row["spend_usd"] if row["spend_usd"] else math.inf


def _allocation(row, usd):
    usd = round(usd, 2)
    return {"ad_variant_id": row["ad_variant_id"], "scope": row["scope"],
            "allocation_usd": int(usd) if usd == int(usd) else usd}


def allocate(rows, budget, shared_cap=None):
    """Fill the most efficient fundable rows first, inside scope, ad and shared caps.

    shared_cap: {"ad_ids": [...], "usd": n} when the question caps several ads together.
    Returns (allocations, unallocated).
    """
    left = budget = float(budget)
    scope_left, shared_left = {}, float(shared_cap["usd"]) if shared_cap else math.inf
    plan = []
    for row in sorted((r for r in rows if not r["blockers"]), key=return_per_dollar, reverse=True):
        sid = row["scope"]["scope_id"]
        shared = shared_cap and row["ad_variant_id"] in shared_cap["ad_ids"]
        room = [left, scope_left.get(sid, row["scope_cap_usd"]), row["ad_cap_usd"], shared_left if shared else None]
        usd = round(min(x for x in room if x is not None), 2)
        if usd <= 0:
            continue
        plan.append(_allocation(row, usd))
        left -= usd
        if row["scope_cap_usd"] is not None:
            scope_left[sid] = scope_left.get(sid, row["scope_cap_usd"]) - usd
        if shared:
            shared_left -= usd
    return plan, round(left, 2)


def best_block(rows, request, unit_values=None):
    """For "one complete block, no partials" requests: the block with the best whole projected result.

    Each row's ad cap is the signed block price. Returns (allocations, unallocated, projections).
    """
    budget, projections = float(request["budget_usd"]), []
    net = request["objective"] == "net_value"
    for row in rows:
        price = row["ad_cap_usd"]
        # A block's own projection decides its value, so ignore the historical net-value blocker here.
        if price is None or not row["spend_usd"] or [b for b in row["blockers"] if b != "net value is not positive"]:
            continue
        if price > min(budget, row["scope_cap_usd"] if row["scope_cap_usd"] is not None else budget):
            continue
        # Rounding first stops 12.0 stored as 11.999999 from flooring to 11.
        outcomes = math.floor(round(price * row["qualifying_outcomes"] / row["spend_usd"], 6))
        value = round(outcomes * _unit_value(request, row["ad_variant_id"], unit_values) - price, 2) if net else outcomes
        projections.append({"ad_variant_id": row["ad_variant_id"], "scope": row["scope"], "block_usd": price,
                            "projected_outcomes": outcomes, "projected_value": value, "row": row})
    best = max((p for p in projections if p["projected_value"] > 0),
               key=lambda p: (p["projected_value"], -p["block_usd"]), default=None)
    plan = [_allocation(best["row"], best["block_usd"])] if best else []
    for p in projections:
        del p["row"]
    return plan, round(budget - (best["block_usd"] if best else 0), 2), projections


def best_options(rows, request, options):
    """For fixed, signed booking options: the affordable mix with the most projected outcomes.

    options: [{"name", "buys": [{"ad_id", "scope_id", "usd", "outcomes", "adverse", "base"}]}]. Two options that
    buy the same ad in the same scope overlap, so they never combine. The secondary limit applies to the pooled mix.
    Returns (allocations, unallocated, every mix with its verdict).
    """
    budget, meets = float(request["budget_usd"]), COMPARE[request["secondary_operator"]]
    index, mixes = {(r["ad_variant_id"], r["scope"]["scope_id"]): r for r in rows}, []
    for mix in (c for n in range(1, len(options) + 1) for c in combinations(options, n)):
        buys = [b for o in mix for b in o["buys"]]
        keys = [(b["ad_id"], b["scope_id"]) for b in buys]
        used = [index.get(k) for k in keys]
        total = {f: sum(b[f] for b in buys) for f in ("usd", "outcomes", "adverse", "base")}
        per_scope = {}
        for b in buys:
            per_scope[b["scope_id"]] = per_scope.get(b["scope_id"], 0) + b["usd"]
        # The plan supplies its own projected secondary result, so a past miss does not block an option.
        problems = [text for failed, text in (
            (len(set(keys)) < len(keys), "options overlap"),
            (total["usd"] > budget, "over budget"),
            (None in used, "unknown ad or scope"),
            (any(b.startswith(("scope is not eligible", "ruled out")) for r in used if r for b in r["blockers"]),
             "a placement or ad is not allowed"),
            (any(r and r["ad_cap_usd"] is not None and b["usd"] > r["ad_cap_usd"] for r, b in zip(used, buys)), "over an ad cap"),
            (any(r and r["scope_cap_usd"] is not None and per_scope[r["scope"]["scope_id"]] > r["scope_cap_usd"] for r in used),
             "over a scope cap"),
            (not meets(total["adverse"] * 100, float(request["secondary_limit_pct"]) * total["base"]), "misses the secondary limit"),
        ) if failed]
        mixes.append({"options": [o["name"] for o in mix], **total, "problems": problems, "buys": buys})
    best = max((m for m in mixes if not m["problems"]), key=lambda m: (m["outcomes"], -m["usd"]), default=None)
    plan = [_allocation(index[b["ad_id"], b["scope_id"]], b["usd"]) for b in best["buys"]] if best else []
    for m in mixes:
        del m["buys"]
    return plan, round(budget - (best["usd"] if best else 0), 2), mixes
