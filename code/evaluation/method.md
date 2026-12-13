# Evaluation

`python3 code/evaluation/main.py` judges `output.csv` together with the agent's traces and writes this file.
It rebuilds every number and every plan from the raw tables and imports nothing from the agent, so a bug in the agent's code cannot hide here.

| Stage | What is checked for each request |
| --- | --- |
| Evidence | The brief and every eligible placement were read, the finished test, named references and creatives were opened, every cited record exists, and nothing published after `as_of` was shown or cited |
| Reasoning | Spend, counts, costs, net values and limit checks match the records. Prices and rates in the prose have a source. A deck's claim is tested. One edit gets credit only if one thing changed. Proposed tests change one thing and are priced against the money left |
| Decision | Eligibility, ad, placement and shared caps, the secondary limit and the total hold. The best plan inside those limits is rebuilt and must equal the agent's. A test may be called invalid only if a batch ran outside it, and a handoff for two variants must approve exactly one |

- **PASS:** every check holds. **FAIL:** a check is broken, and the reason names it.
- **REVIEW:** the arithmetic holds, but a person should look. Sign-offs on images and video are judgement, so `reviewer.py` asks a stronger model (Gemini 3.8 Flash) which ads fit the signed requirement **without showing it the agent's answer**. A disagreement is reported here, not hidden.
- **Trust in the evaluator:** `test_evaluator.py` runs it on the 37 worked samples and on thousands of planted errors. See `evaluator_test.md`.
- **Tried and dropped:** a second model that graded finished answers. On an earlier run it approved all 4 sign-off mistakes we already knew about. The blind version, which never sees the answer, found all 4.
- **What it changed:** those mistakes led to the second model described in the README. The FAILs left below funded the same ad the blind reviewer chose, but the agent wrongly signed off both variants, so they stay FAIL.

**Limits.** No answer key exists for the scored requests, so PASS means "follows the records and rules", not "proven best". Excluded ads and exact wording rest on the agent's reading. Only sign-offs get a second opinion. Creative suggestions are checked for a real ad and source, not for taste. Image and video facts come from descriptions made once by Gemini.
