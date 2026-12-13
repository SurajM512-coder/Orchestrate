"""One agent that picks its own tools, working through a small batch of requests per session."""
import json
from pathlib import Path

import tools
from llm import BadReply

HERE = Path(__file__).resolve().parent
PROMPT = (HERE / "prompts" / "system.md").read_text(encoding="utf-8")
MAX_STEPS = 10


def _open_cases(cases):
    return [c for c in cases.values() if not c.row and c.refusals < tools.MAX_REFUSALS]


def _status(cases):
    """What is left, per request. Asking for every request in one turn is what keeps the run inside the free quota."""
    left = [f"{c.case_id}: {', then '.join(c.todo())}" for c in _open_cases(cases)]
    return ("Open requests with the least each one still needs. Investigate further where the question calls for it. "
            "Make at least one call for EVERY one of them in this turn:\n" + "\n".join(left))


def run_session(client, requests, traces=HERE / "traces", strict=False):
    """Work one batch until every request is filed, refused too often, or out of steps. Returns the cases."""
    cases = {r["case_id"]: tools.Case(r, strict) for r in requests}
    # Every request has to be read, so its records are handed over up front and no call is spent on asking.
    opened = [json.dumps(c.show(tools.open_case(c)), ensure_ascii=False) for c in cases.values()]
    contents = [{"role": "user", "parts": [{"text": t} for t in (*opened, _status(cases))]}]
    stopped = "all requests closed"
    for _ in range(MAX_STEPS):
        body = {"systemInstruction": {"parts": [{"text": PROMPT}]}, "contents": contents,
                "tools": [{"functionDeclarations": tools.DECLARATIONS}],
                "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
                "generationConfig": {"thinkingConfig": {"thinkingLevel": "high"}}}
        try:
            try:
                reply = client.generate(body)
            except BadReply:  # usually a one-off, and cheaper to repeat than to restart the batch
                reply = client.generate(body)
        except BadReply as e:
            stopped = f"BadReply: {e}"
            break
        except RuntimeError as e:  # quota or outage: the run pauses, and saved replies bring it back to this point
            _save_trace(traces, client.model, cases, contents, f"{type(e).__name__}: {e}")
            raise
        # Returned unchanged, because Gemini signs its reasoning and checks it on the next turn.
        contents.append(reply | {"role": "model"})
        calls = [p["functionCall"] for p in reply["parts"] if "functionCall" in p]
        answers = [{"functionResponse": {"name": c["name"], "response": tools.call(cases, c["name"], c.get("args")),
                                         **({"id": c["id"]} if "id" in c else {})}} for c in calls]
        if not _open_cases(cases):
            contents.append({"role": "user", "parts": answers})
            break
        contents.append({"role": "user", "parts": [*answers, {"text": _status(cases)}]})
    else:
        stopped = f"step limit of {MAX_STEPS}"
    _save_trace(traces, client.model, cases, contents, stopped)
    return cases


def _save_trace(folder, model, cases, contents, stopped):
    Path(folder).mkdir(parents=True, exist_ok=True)
    ids = list(cases)
    outcome = {c.case_id: "submitted" if c.row else "unfinished" for c in cases.values()}
    with open(Path(folder) / f"{ids[0]}_x{len(ids)}.jsonl", "w", encoding="utf-8") as f:
        for line in ({"model": model, "cases": ids, "outcome": outcome, "stopped": stopped}, *contents):
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
