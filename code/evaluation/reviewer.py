"""Blind second opinion on sign-offs: python3 code/evaluation/reviewer.py [--offline]

A stronger model sees the signed requirement and what each ad showed, never the agent's answer, and says which ads fit.
The evaluator compares the two. Replies are saved and replayed.
"""
import json
import re
import sys

import main as ev

sys.path.insert(0, str(ev.ROOT / "code"))
from llm import Gemini  # noqa: E402  the shared client only: quota, retries and saved replies

MODEL, BATCH = "gemini-3.8-flash", 6
NEEDS = re.compile(r"placement approval requires[^.]*\.", re.I)
PROMPT = """Each item has a signed requirement for an ad placement and the candidate ads with their copy and what viewers really saw.
For every ad decide whether it fits. Judge copy and media together, read every sentence of the requirement, and respect what it excludes.
A requirement for "both trial variants" was written to tell them apart, so look for the detail that only one of them has.
A description can miss a detail: if one ad matches the wording clearly better than the other, it fits. Reason: at most 20 words, naming the detail."""
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["case_id", "reason", "fits"], "properties": {
    "case_id": {"type": "STRING"}, "reason": {"type": "STRING"}, "fits": {"type": "ARRAY", "items": {"type": "STRING"}}}}}
NOTES = json.loads((ev.ROOT / "code" / "creatives.json").read_text(encoding="utf-8"))


def shown(ad, windows):
    """What viewers saw: the still, or the scenes inside the played window."""
    out = []
    for path in ev.ADS[ad]["media_path"].split():
        n = NOTES.get(path) or {}
        out += [{"shows": s["shows"], "text": s.get("text")} for s in n.get("scenes") or [] if not windows or
                any(s["from_s"] < b and s["to_s"] > a for a, b in windows)] or [n.get("description", "not described")]
    return out


def question(q):
    """The requirement in force and its candidates, or None when no sign-off decides this request."""
    f = {k: r for k, r in ev.facts(q).items() if r["eligible"]}
    wants = NEEDS.findall(q["question"]) + sorted({r["note"] for r in f.values() if "handoff for both trial variants" in r["note"]})
    if not wants:
        return None
    ads = {}
    for (ad, _), r in f.items():
        windows = [(w["segment_start_ms"] / 1000, w["segment_end_ms"] / 1000) for d in r["deliveries"] for w in ev.WINDOWS[d]]
        ads[ad] = {"copy": ev.ADS[ad]["ad_copy"], "windows_s": windows, "viewers_saw": shown(ad, windows)}
    return {"case_id": q["case_id"], "requirement": wants, "ads": dict(sorted(ads.items()))}


def main():
    items = [x for q in ev.read(ev.DATASET / "marketing_requests.csv").values() if (x := question(q))]
    client, reviews = Gemini(MODEL, offline="--offline" in sys.argv, store=ev.HERE / "replies"), {}
    print(f"{len(items)} sign-offs, {client.remaining()} calls left today", flush=True)
    for i in range(0, len(items), BATCH):
        batch = {x["case_id"]: x for x in items[i:i + BATCH]}
        body = {"systemInstruction": {"parts": [{"text": PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": json.dumps(list(batch.values()), ensure_ascii=False)}]}],
                "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA}}
        said = json.loads("".join(p.get("text", "") for p in client.generate(body)["parts"]))
        reviews |= {r["case_id"]: {"fits": sorted(set(r["fits"]) & set(batch[r["case_id"]]["ads"])), "reason": r["reason"]}
                    for r in said if r["case_id"] in batch}
        ev.REVIEWS.write_text(json.dumps(reviews, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(reviews)} reviewed", flush=True)


if __name__ == "__main__":
    main()
