# Progress

Last updated: Sat 12 Dec 2026, about 19:44 IST.

## Done
- Starter code pulled into the user's private repo `SurajM512-coder/Orchestrate` (`origin`); HackerRank's repo is `upstream`.
- `code/data.py`: cutoff-safe evidence tools (`requests, brief, ad, latest, evidence, peers`).
- `code/plan.py`: `metrics, allocate, best_block`.
- `code/test_plan.py`: 5 tests pass. All 37 samples match on allocations, leftover budget and metric values.
- 484 of 500 scored requests produce a split offline. There is no answer key, so correctness is unproven; 12 were checked by hand.
- Offline finding: a careless plan (ignoring eligibility and the secondary limit) changes 325 of 484 decisions. Singly: eligibility 279, cutoff 84, limit or pending 76. The baseline is deliberately careless; say so.
- 92 of 574 funded placements can absorb at most one more bad event before failing the limit.
- Gemini key saved in `.env` and verified with the free model list. **No generation calls made yet.**
- Code graph in `graphify-out/` (gitignored, code only).

- Code review: fixed a possible $0 funding line from float rounding and a crash on a block with no historical spend. Neither changed any of the 500 results.
- Checked on all 500 requests: no value is published before it settles, no same-day report ties, no ad whose only limit is still in the future. `ad_limits.remaining_capacity` is always 0 with a $0 cap in scored rows, so the dollar cap already covers it.
- `code/trust.py` (trust layer): `judge, referee, rejected_ads, flips, naive`. `code/test_trust.py`: 7 tests pass; margins are proved by applying them to every solvable request.
- Trust findings on the 96 A/B tests: 26 changed two or three things at once (10 of them involve the CTA, image or video window, which only the catalog shows); in 36 of 95 measurable tests the gap has odds above 5% of being chance.

- Agent, offline part: `code/llm.py` (call limits, saved replies, retries), `code/tools.py` (7 tools, submit checks), `code/agent.py` (loop, traces), `code/prompts/system.md`, `code/creatives.py` (79 files in 10 vision calls, not run yet), `code/main.py` (CLI). `plan.best_options` handles fixed booking packages.
- `code/test_agent.py`: 10 tests with a fake model. 22 tests pass in total.
- Second review fixed 7 problems before the push: invented rule values and creative timestamps were accepted, null arguments crashed a tool, cut-off replies were saved, and partial runs would have overwritten `output.csv`.

## In progress
- First real calls (step 1 below).

## Failing or unhandled cases
No test fails. These scored cases are not handled yet:
| Cases | Cause |
|---|---|
| 36, 44, 59, 145, 158, 245, 282, 291, 296, 343, 346, 470, 518, 532, 569, 626 | Signed value per outcome: supported by `unit_values`, but the model must read it from the question. |
| 293, 442 | Fixed booking packages: supported by mode `options`, tested by hand on 293. The model must fill in the options. |
| 429 | Second safety check: supported by `excluded_ads`. The model must find the routing review. |
| Creative-dependent requests | Tool is ready, but `code/creatives.json` does not exist until the 10 vision calls run. |

Correction on record: `case_52` was wrongly reported as a bug. The code handles it correctly.

## Next steps, in order
1. First real calls: describe the creatives, then 8 to 10 samples. Decide whether 3.5 Flash Lite is good enough.
2. Fix problems, try about 25 scored cases, then start the full run before sleeping (target 00:30).
3. Sunday: evaluator with planted errors, README and both reports, rerun weak cases after 13:30, package, interview prep, submit by 16:30.
