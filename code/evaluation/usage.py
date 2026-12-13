"""Token and cost report for the run behind output.csv, from the saved replies it replays: python3 code/evaluation/usage.py

--prune also deletes agent replies that the final run never reads.
"""
import contextlib
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
sys.path = [str(CODE)] + [p for p in sys.path if p != str(HERE)]  # both folders have a main.py, and this needs the agent's
import data  # noqa: E402
import main  # noqa: E402
from llm import Gemini  # noqa: E402

AGENT, SECOND = "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"
# USD per million tokens (input, output) on Google's paid tier, ai.google.dev/gemini-api/docs/pricing, read 2026-12-13.
PRICES = {AGENT: (0.30, 2.50), SECOND: (0.25, 1.50), "gemini-3.8-flash": (0.75, 3.75)}


def tokens(path):
    u = json.loads(path.read_text(encoding="utf-8")).get("usageMetadata", {})
    return {"model": "gemini-3.8-flash", "input": u.get("promptTokenCount", 0), "output": u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)}


def line(name, model, used, requests):
    i, o = sum(u["input"] for u in used), sum(u["output"] for u in used)
    cost = i / 1e6 * PRICES[model][0] + o / 1e6 * PRICES[model][1]
    return [i, o, cost], (f"| {name} | Google, {model} | {len(used)} | {i:,} | {o:,} | {i + o:,} | {(i + o) / requests:,.0f} | ${cost:.2f} | ${cost / requests:.5f} |")


def report():
    requests = list(data.requests().values())
    client, second = Gemini(AGENT, offline=True), Gemini(SECOND, offline=True)
    with contextlib.redirect_stdout(io.StringIO()):
        rows = main.solve(client, requests, second=second)
    with open(data.DATASET.parent / "output.csv", encoding="utf-8", newline="") as f:
        assert [{k: str(v) for k, v in r.items()} for r in rows] == list(csv.DictReader(f)), "output.csv is not what the saved replies produce"
    agent, redone = ({u["reply"]: u for u in c.used} for c in (client, second))
    others = [p for p in (CODE / "replies").glob("*.json") if p.name != "quota.json" and p.name not in agent | redone]
    looks = [p for p in others if json.loads(p.read_text(encoding="utf-8")).get("modelVersion", "").startswith("gemini-3.8-flash")]
    if "--prune" in sys.argv:
        for p in set(others) - set(looks):
            p.unlink()
    parts = [("Agent run", AGENT, list(agent.values())), ("Doubtful answers redone", SECOND, list(redone.values())), ("Creative descriptions (once)", "gemini-3.8-flash", [tokens(p) for p in looks])]
    sums, lines = zip(*(line(*p, len(requests)) for p in parts))
    i, o, cost = (sum(s[k] for s in sums) for k in range(3))
    judge = line("Blind sign-off reviewer", "gemini-3.8-flash", [tokens(p) for p in (HERE / "replies").glob("*.json") if p.name != "quota.json"], len(requests))[1]
    calls = json.loads((CODE / "replies" / "quota.json").read_text())
    n = len(requests)
    return "\n".join([
        "# Token usage and cost", "",
        f"The run that produced `output.csv`: {n} requests, {sum(len(p[2]) for p in parts)} model calls, {i + o:,} tokens, {(i + o) / n:,.0f} tokens per request.",
        f"**Actual cost: $0**, because every call used Google's free tier. At paid prices it would cost about **${cost:.2f}**, or ${cost / n:.4f} per request.", "",
        "| Part | Provider, model | Calls | Input tokens | Output tokens (with thinking) | Total | Per request | Paid estimate | Per request |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |", *lines,
        f"| **Total** | Google | {sum(len(p[2]) for p in parts)} | {i:,} | {o:,} | {i + o:,} | {(i + o) / n:,.0f} | ${cost:.2f} | ${cost / n:.5f} |", "",
        "Evaluation only, not part of producing `output.csv`:", "", *("| Part | Provider, model | Calls | Input | Output | Total | Per request | Paid estimate | Per request |",
                                                                       "| --- | --- | --- | --- | --- | --- | --- | --- | --- |", judge), "",
        "## How to read this", "",
        "- Counts come from the `usageMetadata` Google returned with each reply. Replies are saved, so a rerun costs nothing and no call is counted twice.",
        "- The run was built over two days: requests whose answers a later fix changed were asked again, and only the replies behind the final answers are counted above.",
        f"- Calls our own counter recorded on this key, development included (a few refused calls were not recorded at first, though Google charges them): {', '.join(f'{k} {v}' for k, v in calls.items())}.",
        "- The estimate uses list prices without the discount for cached input, so it is slightly high.",
        "- What keeps it small: five requests share one session, the second model sees only doubtful answers, records are handed over up front, code does the arithmetic, and each image or video is described once.", ""])


if __name__ == "__main__":
    text = report()
    (HERE / "usage_report.md").write_text(text, encoding="utf-8")
    print(text[:900])
