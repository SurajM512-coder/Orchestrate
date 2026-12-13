# Token usage and cost

The run that produced `output.csv`: 500 requests, 551 model calls, 9,495,069 tokens, 18,990 tokens per request.
**Actual cost: $0**, because every call used Google's free tier. At paid prices it would cost about **$5.00**, or $0.0100 per request.

| Part | Provider, model | Calls | Input tokens | Output tokens (with thinking) | Total | Per request | Paid estimate | Per request |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Agent run | Google, gemini-3.5-flash-lite | 445 | 7,542,532 | 861,029 | 8,403,561 | 16,807 | $4.42 | $0.00883 |
| Doubtful answers redone | Google, gemini-3.1-flash-lite | 96 | 870,946 | 66,315 | 937,261 | 1,875 | $0.32 | $0.00063 |
| Creative descriptions (once) | Google, gemini-3.8-flash | 10 | 104,387 | 49,860 | 154,247 | 308 | $0.27 | $0.00053 |
| **Total** | Google | 551 | 8,517,865 | 977,204 | 9,495,069 | 18,990 | $5.00 | $0.01000 |

Evaluation only, not part of producing `output.csv`:

| Part | Provider, model | Calls | Input | Output | Total | Per request | Paid estimate | Per request |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Blind sign-off reviewer | Google, gemini-3.8-flash | 9 | 22,712 | 15,230 | 37,942 | 76 | $0.07 | $0.00015 |

## How to read this

- Counts come from the `usageMetadata` Google returned with each reply. Replies are saved, so a rerun costs nothing and no call is counted twice.
- The run was built over two days: requests whose answers a later fix changed were asked again, and only the replies behind the final answers are counted above.
- Calls our own counter recorded on this key, development included (a few refused calls were not recorded at first, though Google charges them): 2026-12-12/gemini-3.8-flash 17, 2026-12-12/gemini-3.5-flash-lite 450, 2026-12-13/gemini-3.5-flash-lite 465, 2026-12-13/gemini-3.1-flash-lite 117.
- The estimate uses list prices without the discount for cached input, so it is slightly high.
- What keeps it small: five requests share one session, the second model sees only doubtful answers, records are handed over up front, code does the arithmetic, and each image or video is described once.
