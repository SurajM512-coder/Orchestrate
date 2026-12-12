"""One agent that picks its own tools, working through a small batch of requests per session."""
import json
from pathlib import Path

import tools
from llm import BadReply, BudgetSpent

HERE = Path(__file__).resolve().parent
PROMPT = (HERE / "prompts" / "system.md").read_text(encoding="utf-8")
MAX_STEPS = 12


def _open_cases(cases):
    return [c for c in cases.values() if not c.row and c.refusals < tools.MAX_REFUSALS]


def run_session(client, requests, traces=HERE / "traces"):
    """Work one batch until every request is filed, refused too often, or out of steps. Returns the cases."""
    cases = {r["case_id"]: tools.Case(r) for r in requests}
    start = f"Your requests: {', '.join(cases)}. Open them all first, then investigate and submit each one."
    contents = [{"role": "user", "parts": [{"text": start}]}]
    stopped = "all requests closed"
    for _ in range(MAX_STEPS):
        body = {"systemInstruction": {"parts": [{"text": PROMPT}]}, "contents": contents,
                "tools": [{"functionDeclarations": tools.DECLARATIONS}],
                "toolConfig": {"functionCallingConfig": {"mode": "ANY"}}}
        try:
            try:
                reply = client.generate(body)
            except BadReply:  # usually a one-off, and cheaper to repeat than to restart the batch
                reply = client.generate(body)
        except (BadReply, BudgetSpent, RuntimeError) as e:
            stopped = f"{type(e).__name__}: {e}"
            break
        # Returned unchanged, because Gemini signs its reasoning and checks it on the next turn.
        contents.append(reply | {"role": "model"})
        calls = [p["functionCall"] for p in reply["parts"] if "functionCall" in p]
        answers = [{"functionResponse": {"name": c["name"], "response": tools.call(cases, c["name"], c.get("args")),
                                         **({"id": c["id"]} if "id" in c else {})}} for c in calls]
        todo = [c.case_id for c in _open_cases(cases)]
        if not todo:
            contents.append({"role": "user", "parts": answers})
            break
        contents.append({"role": "user", "parts": [*answers, {"text": f"Still to submit: {', '.join(todo)}."}]})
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
