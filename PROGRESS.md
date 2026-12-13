# Progress

Last updated: Sun 13 Dec 2026, about 02:25 IST.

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

- Pushed `49c4abf`: trust layer and agent.
- Creatives: all 79 images and videos described in `code/creatives.json` (17 of 18 allowed 3.8 Flash calls used today). Four spot-checked against the real images, all correct.
- Sample trials with 3.5 Flash Lite (`code/evaluation/samples.py` scores money and structure, not wording):
  - Trial 1: 3 of 10 match, 41 calls. Causes: placement caps passed as shared caps, "Ad_103" refused by a case-sensitive id check, rates missing from tools, no thinking, one case at a time.
  - Trial 2, same 10 after fixes: 9 of 10, 7 calls. Tuned on these, so not a fair score.
  - Trial 3, 10 unseen samples: 10 of 10 allocations, 9 of 10 fully, 7 calls. This is the honest number. Later edits were tested offline only.
- 26 tests pass. 3.5 Flash Lite has about 395 of 450 calls left until 13:30 IST Sunday.

- Pushed `6143768`: third review (false reason for the losing ad of an invalid test, misleading flip points for blocks, loose comparison checks), creative descriptions, saved replies.

## In progress
- First 25 scored requests were run three times (65 Flash Lite calls; about 18 had been estimated). Answers: `logs/first25_v1.csv`, `_v2.csv`, `first25.csv` (latest). 330 calls left until 13:30 IST Sunday.
- Run 1 had 2 wrong budgets: 54 split money over two whole blocks, 61 funded an ad without the required creative. Case 46 judged a named report without opening it.
- Fix: `Case.todo()` gives each request duties (open named reports, inspect creatives behind a sign-off, whole-block mode, price a test). New `plan_test` tool costs and dates a test; `calculate` takes `approvals`; facts list funnel counts. 29 tests pass; the 500 offline plans are unchanged.
- Run 2 broke 52 (a required crop was read as a failed sign-off, so nothing was funded). Fixed in run 3. The photo confirms the crop removes the wrong address.
- Run 3: all 27 funding lines pass a separate raw-record check (eligibility, limit, caps, totals). This does not prove they are the best choices.
- Fourth review fixed the explanation problems at their cause: facts name the runner-up and why it lost, the breakdown that decides eligibility, and sign-off conditions. Submit refuses internal ids, a false "not eligible", and an unexplained disagreement; tests nobody asked for are dropped. None of the 37 sample answers trips these checks.
- It also fixed 4 bugs: stale test price after a new plan, pending funnel counts shown as 0, output fields outside the contract, and creatives ruled out without being opened.
- Pushed `05cadab`. Run 4 of the 25 (19 calls, `logs/first25.csv`): budgets unchanged, all pass the raw-record check, the 8 flagged explanations are fixed. 311 calls left until 13:30 IST Sunday. **The user said not to start the other 475 without approval.**
- New wording problems in run 4: 43 gives a false reason for losing ad_42 (an $80 cap; it only costs more); 65, 67 print raw field names; 52, 55 have placeholder switch rules ("primary metric improves"); 50 tests ad_01 against ad_05 although more than the model check may differ; 61, 64 have no creative recommendation; 46, 60 still use jargon.
- Fifth review fixed those at their cause: facts use plain words, not field names or team jargon; submit refuses a false "failed" reason, a proposed test of two different ads, and missing keep-visible advice, edit tests or wait dates. Plain-wording refusals stop after two tries so they never cost a correct answer. 30 tests pass; no false alarms on the 37 samples; the 500 plans are unchanged.
- Pushed `02da23e`. Run 5 of the 25 (26 calls, `logs/first25.csv`): 25 of 25 filed, no fallbacks, budgets identical to runs 3 and 4, the 10 listed wording problems are fixed. 285 calls left until 13:30 IST Sunday. The wording checks cost about 7 extra calls, so 475 requests need about 500 calls.
- **Main run started (user approved all 475).** Requests 1-129 of 500 filed by 02:07 IST Sunday, no fallbacks; all 148 funding lines pass the separate raw-record check. The quota (our own stop at 450 of 500) is spent until 13:30 IST. `logs/part_130.csv` holds the answers so far; `python3 code/main.py` resumes for free up to the stop.
- Found and fixed during the run:
  - Funnel steps came from a set, so the text changed order between processes for 73 requests and saved replies did not replay. Now sorted; two offline replays with different hash seeds are byte-identical.
  - A 503 or spent quota used to drop batches. Now the run pauses, writes nothing, and the same command resumes; `--finish` labels the rest as rules-only. Refused 5xx calls are not charged to our counter.
  - 123 called a test invalid because two things changed (wrong budget; sample case_32 shows the right reading). 171 and 192 rejected the ad the sign-off described. 87 said $130 was committed when $65 was. 82, 143, 165, 207 read "next week's budget" as the leftover. 138 misdated a test. 34 "performance deck" requests invite invented claims about a deck nobody supplied. All are now refused or stated in the facts.
  - A stated shared cap can no longer be dropped, and a requested test must be filed.
- Sixth review fixed 5 bugs before the commit: an HTTP 400 on one batch would have paused the run forever, an honest "fund nothing" answer could be refused, "$0.55" read as "$0", "missed" read as a claim about the deck, and offline runs did not say how many rows are rules-only. 33 tests pass and the 130-request replay is still byte-identical.
- **All 500 were filed on Sunday 13 Dec by 14:25 IST** (`logs/final_v1.csv`): 584 funding lines pass the raw-record check, 4 correctly fund nothing, 0 rules-only, offline replay byte-identical. Reading every answer still found mistakes that check cannot see:
  - **Deck requests (34):** I had wrongly concluded that no record shows the deck. Each has an outcome report `planning_deck_credited_outcomes`: the deck gives the winner's count to the losing ad. Budgets were right; the rationale must now say whose count it is, and the record is cited.
  - **Sign-offs that separate two variants (30 checked by hand):** 268, 397, 409, 536 approved both ads and funded the cheaper, wrong one. The agent now gets one second look at what really played.
  - 438 called a valid test invalid (the word "randomized" passed for a fault). 210, 235, 83, 571, 578 misread "only if the settled count is zero". 250 credited one edit when two changed. 359, 407, 451, 452, 458, 128, 196 skipped the client's question. 293 misstated a rate. 192 borrowed another client's flavor.
- The last rerun paused at request 285 on our own 450-call stop; about 9 batches with the last fixes are left. `python3 code/main.py --out logs/final.csv` resumes.
- **Do not change prompts, tool schemas or facts text now:** it invalidates saved replies. Submit checks are safe, they only affect sessions they trigger in.

- **Final run, Sunday 15:31 IST:** 3.5 Flash Lite hit Google's real daily limit at 465 recorded calls, because Google also counts 503 refusals (our counter now does too). So the first answers stay, and the 16 that rest on a doubtful judgement were redone by 3.1 Flash Lite. All 5 known wrong budgets are fixed and 388 no longer follows a superseded note.
- **`output.csv` is written** by `python3 code/main.py --offline`: 500 rows, 0 rules-only, repeatable byte for byte, 0 raw-record errors, 34 tests pass.
- **Evaluator done:** 495 PASS, 2 REVIEW (157, 192), 3 FAIL (388, 394, 612). 0 of 37 worked samples flagged by mistake, every planted error caught. 551 calls behind the final answers, 9.5M tokens, $0 paid, about $5.00 at list prices.

## Failing or unhandled cases
| Cases | Cause |
|---|---|
| 388, 394, 612 | Money is right, but the agent signed off both variants although the handoff separates them. |
| 157 | Funds ad_97; the blind reviewer prefers ad_98. The budget may be wrong. |
| 192 | Funds ad_201; the blind reviewer says ad_200. My reading of the scenes agrees with ad_201. |
| 442 | One phrase names the Seattle video with the wrong ad number. The budget is right. |

## Next steps, in order
1. Package `code.zip`, `output.csv`, `chat_transcript.zip`; submit by 16:30 Sunday.
2. 30-minute AI interview within 1 hour of submitting.
