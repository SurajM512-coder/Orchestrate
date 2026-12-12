# Progress

Last updated: Sat 12 Dec 2026, about 19:50 IST.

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

## In progress
- Trust layer (step 1 below). The data and planning code is reviewed, committed and pushed.

## Failing or unhandled cases
No test fails. These scored cases are not handled yet:
| Cases | Cause |
|---|---|
| 36, 44, 59, 145, 158, 245, 282, 291, 296, 343, 346, 470, 518, 532, 569, 626 | `net_value` needs a dollar value per outcome that is only in the question or a signed limit. `metrics()` raises ValueError on purpose until `unit_values` is supplied. |
| 293 | Fixed multi-placement packages with projected counts. `best_block()` handles single-ad blocks only. |
| 429 | Two separate checks (94% first-attempt floor and zero live-mode misroutes). Code checks one. It funds $0, which is right on the first check alone. |
| Requests with rules in the question | Minimum outcomes, shared caps, approved creative and fixed blocks are supported by parameters, but nothing reads them from the question yet. |
| Creative-dependent requests | `excluded_ads` exists, but no image or video inspection yet. Example: `case_78` needs the white shoe (ad_219); `case_216` needs the footage that actually played. |

Correction on record: `case_52` was wrongly reported as a bug. The code handles it correctly.

## Next steps, in order
1. Trust layer: trust labels, A/B referee with the user's rule, flip points, naive-plan baseline, with tests. Offline.
2. Agent: Gemini client with per-model call limits, saved replies and retries; tools; prompts; submit checks. Test with fake replies only.
3. First real calls: describe the creatives, then 8 to 10 samples. Decide whether 3.5 Flash Lite is good enough.
4. Fix problems, try about 25 scored cases, then start the full run before sleeping (target 00:30).
5. Sunday: evaluator with planted errors, README and both reports, rerun weak cases after 13:30, package, interview prep, submit by 16:30.
