# Should I believe this number?

An agent that plans ad budgets for 500 client requests. Dashboards, decks and A/B tests often show a number that looks good and is wrong for the decision:
a count from a market the client cannot buy, a result credited to the wrong ad, a test that changed two things. The agent's job is to decide which numbers deserve money.

## Run it

Python 3.11 or newer. There is nothing to install: only the standard library is used (`requirements.txt` has no packages on purpose).
Put this folder at `code/` next to the supplied `dataset/`, then from the folder that holds both:

```bash
python3 code/main.py --offline               # writes output.csv from the saved replies: no key, no cost
python3 code/evaluation/main.py              # one verdict per request: evaluation/evaluation.md
python3 code/evaluation/test_evaluator.py    # tests the evaluator: evaluation/evaluator_test.md
python3 code/evaluation/usage.py             # calls, tokens and cost: evaluation/usage_report.md
for t in plan trust agent; do python3 code/test_$t.py; done
```

To ask Gemini again instead of replaying, put `GEMINI_API_KEY=...` in a `.env` file next to `code/` (see `.env.example`), delete `code/replies/` and drop `--offline`. A full run needs about 550 calls on two models.
A spent quota or an outage pauses the run, and the same command resumes it.

## How it works

One agent (Gemini 3.5 Flash Lite) gets five requests with their records and works in a loop of at most 10 steps. It chooses its own tools:

| Tool | Use |
| --- | --- |
| `judge_evidence` | Labels each report believe, discount or reject, with the reason |
| `referee_test` | What an A/B test really changed, who was assigned, whether the gap could be chance |
| `inspect_creative` | What an image or video shows, and which seconds viewers saw |
| `open_reference` | A named benchmark or peer ads, with whether they are comparable |
| `calculate` | Metrics, caps and the best split, from rules the agent read in the request |
| `plan_test` | Cost and dates of a proposed test |
| `submit` | Files the answer, or refuses it and says what is wrong |

- **The model judges, the code counts.** The model reads the request, the notes, the tests and the creatives. Code enforces the `as_of` cutoff, does all arithmetic and splits the money.
- **`submit` pushes back.** It refuses records the agent never opened, numbers no tool returned, credit for one edit when several changed, a deck's claim left untested, and similar. After three refusals a request gets one fresh try alone, then an openly labelled rules-only plan. In the final run 2 requests needed the fresh try and none the plan.
- **Doubt goes to a second model.** If the agent signs off every variant although the requirement separates them, or calls a test invalid without naming a fault, Gemini 3.1 Flash Lite redoes that request alone, and must check its judgement against the requirement in force. This happened for 16 requests; 1 kept its first answer.
- **Files:** `data.py` evidence and cutoff, `plan.py` metrics and money, `trust.py` labels and test referee, `tools.py` the tools and checks, `agent.py` the loop, `llm.py` the client, `creatives.py` one-time image and video descriptions, `prompts/` the instructions and tool schemas, `traces/` every scored session, `replies/` every saved model reply.

## How comparisons are used

A finished test is compared arm by arm from the raw deliveries. The referee lists what differs in the catalog and the played windows, not only what the notes claim.
If one thing changed and the gap is larger than chance, that change gets the credit. If several changed, only the whole ad does. If a batch came from outside the test, the test is invalid, the original ad is judged on its own results and a clean retest is proposed.
A proposed test changes one thing, is priced for both arms plus fees, and is compared with the money left after the rollout and the date the result is needed.

## How the evaluator works

It rebuilds every number and plan from the raw tables without importing the agent, reads the traces, and gives PASS, REVIEW or FAIL. A second, stronger model judges sign-offs on creatives without seeing the agent's answer. See `evaluation/evaluation.md`.

## Cost and repeatability

Free tier only, $0 spent. See `evaluation/usage_report.md`. The model can answer differently if asked again, so every reply is saved under a hash of its exact request. Replaying gives the same `output.csv` byte for byte. Changing a prompt or a tool's text invalidates the saved replies it touches.

## Known limits

- There is no answer key, so the evaluator shows that plans follow the records and rules, not that they are the best possible.
- Images and videos were described once by a model, and the agent reads those descriptions. A missed detail there can mislead a sign-off.
- Checks in `submit` were added after reading the agent's mistakes on these requests. They are general rules with no request ids or answers in them, but new kinds of requests would need new checks.
