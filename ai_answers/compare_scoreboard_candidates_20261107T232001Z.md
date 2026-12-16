# AI notes reader scoreboard

Group: candidates. Run: 20261107T232001Z. Each number is the median of the complete runs, then the range. Cost is an upper-bound estimate from full token counts (input, cache read, cache write at the input rate; output and thinking at the output rate); providers report no billed amount per call.

| Model | Status | Known notes | Hedged note held every run | Invalid (max) | Quotes rejected | Negated | Flagged extras (max) | Cost per pass (est.) | Seconds per pass | Runs agree |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| google:gemini-3.1-flash-lite | incomplete | 0 (0–0) | – | 0 (0) | 0 (0–0) | 0 | 0 (0) | $0.0000 (0–0) | 0 (0–0) | 0% |
| anthropic:claude-haiku-5-5 | complete | 97 (97–97) | yes | 0 (0) | 0 (0–0) | 0 | 5 (6) | $0.0399 (0.0399–0.04) | 109.7 (105.1–114.4) | 92% |
| openai:gpt-6-luna | complete | 107 (102–107) | yes | 0 (0) | 1 (1–2) | 0 | 2 (2) | $0.0230 (0.0229–0.023) | 148.0 (133.2–183.9) | 87% |

## Pick rule, step by step

- google:gemini-3.1-flash-lite: 0 complete runs, 1 incomplete. Stopped: error: ClientError: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Q. It cannot win until it is rerun, and the comparison is not complete without it.
- anthropic:claude-haiku-5-5: rule 2 pending. 6 flagged extras in one run await a person's right/wrong marks.
- openai:gpt-6-luna: rule 2 pending. 2 flagged extras in one run await a person's right/wrong marks.

**No eligible model reaches 108. Rule 6: run the step-up list under the same rule.**

## Errors

- google:gemini-3.1-flash-lite: ClientError: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Q. Fix the setting in config/ai_reader.yaml (written down, before any rerun), then rerun only this model with `--only google:gemini-3.1-flash-lite`.
