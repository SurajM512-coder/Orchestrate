"""Read-only evidence tools. Nothing dated after the request's `as_of` leaves this module."""
import csv
import re
import sqlite3
from pathlib import Path

DATASET = Path(__file__).resolve().parent.parent / "dataset"
TABLES = ("ab_tests", "ad_limits", "ads", "case_scopes", "delivery_report",
          "outcome_reports", "secondary_reports", "video_segment_metrics")
# An unsigned export never replaces a signed reconciliation, however new it is.
UNSIGNED = re.compile(r"operational|dashboard", re.I)


def _connect():
    con = sqlite3.connect(":memory:", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    for t in TABLES:
        con.execute(f"ATTACH ? AS db_{t}", (f"{(DATASET / t).as_uri()}.sqlite?mode=ro",))
    return con


_con = _connect()


def _rows(sql, *args):
    return [dict(r) for r in _con.execute(sql, args)]


def requests(name="marketing_requests.csv"):
    with open(DATASET / name, encoding="utf-8", newline="") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def brief(campaign_id):
    for path in sorted((DATASET / "campaign_briefs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if f"`{campaign_id}`" in text:
            return text
    raise KeyError(campaign_id)


def ad(ad_id):
    row = _rows("SELECT * FROM ads WHERE ad_id=?", ad_id)[0]
    row["media_paths"] = row.pop("media_path").split()
    return row


def latest(reports):
    """The report that counts: newest visible one, signed before unsigned."""
    signed = [r for r in reports if not UNSIGNED.search(r.get("measurement_definition") or "")]
    return max(signed or reports, key=lambda r: r["reported_on"], default=None)


def _delivery(row, as_of):
    for key, table in (("outcomes", "outcome_reports"), ("secondary", "secondary_reports"),
                       ("ab_tests", "ab_tests"), ("video_segments", "video_segment_metrics")):
        row[key] = _rows(f"SELECT * FROM {table} WHERE delivery_id=? AND reported_on<=? "
                         "ORDER BY reported_on, rowid", row["delivery_id"], as_of)
    return row


def _deliveries(scope_id, as_of):
    return [_delivery(d, as_of) for d in _rows(
        "SELECT * FROM delivery_report WHERE scope_id=? AND delivery_date<=? ORDER BY rowid", scope_id, as_of)]


def _limits(scope_id, as_of):
    """Visible ad limits. Exactly one per ad is `current`: the newest one already in effect."""
    limits = _rows("SELECT * FROM ad_limits WHERE scope_id=? AND reported_on<=? ORDER BY effective_on, reported_on",
                   scope_id, as_of)
    current = {l["ad_id"]: l["limit_id"] for l in limits if l["effective_on"] <= as_of}
    for l in limits:
        l["state"] = ("not_yet_effective" if l["effective_on"] > as_of
                      else "current" if current[l["ad_id"]] == l["limit_id"] else "superseded")
    return limits


def evidence(request):
    """Every client scope, limit, delivery and report visible for one request."""
    as_of = request["as_of"]
    scopes = _rows("SELECT * FROM case_scopes WHERE case_id=? ORDER BY rowid", request["case_id"])
    for s in scopes:
        s["limits"] = _limits(s["scope_id"], as_of)
        s["deliveries"] = _deliveries(s["scope_id"], as_of)
    ad_ids = {x["ad_id"] for s in scopes for x in s["deliveries"] + s["limits"]}
    return {"request": request, "scopes": scopes, "ads": {a: ad(a) for a in sorted(ad_ids)}}


def peers(request):
    """Peer deliveries for the same campaign, visible at the cutoff. Ideas only, never fundable."""
    scopes = _rows("""SELECT DISTINCT s.* FROM case_scopes s JOIN delivery_report d USING (scope_id)
                      JOIN ads a USING (ad_id) WHERE s.case_id IS NULL AND a.campaign_id=?
                      AND d.delivery_date<=?""", request["campaign_id"], request["as_of"])
    for s in scopes:
        s["deliveries"] = _deliveries(s["scope_id"], request["as_of"])
        s["ads"] = {d["ad_id"]: ad(d["ad_id"]) for d in s["deliveries"]}
    return scopes


def reference(delivery_id, as_of):
    """One named delivery from any scope, for benchmark questions. None if it ran after the cutoff."""
    found = _rows("SELECT * FROM delivery_report WHERE delivery_id=? AND delivery_date<=?", delivery_id, as_of)
    if not found:
        return None
    row = _delivery(found[0], as_of)
    row["scope"] = _rows("SELECT * FROM case_scopes WHERE scope_id=?", row["scope_id"])[0]
    row["ad"] = ad(row["ad_id"])
    return row
