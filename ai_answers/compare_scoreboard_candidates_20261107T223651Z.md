# AI notes reader scoreboard

Group: candidates. Run: 20261107T223651Z. Each number is the median of the complete runs, then the range. Cost is an upper-bound estimate from full token counts (input, cache read, cache write at the input rate; output and thinking at the output rate); providers report no billed amount per call.

| Model | Status | Known notes | Hedged note held every run | Invalid (max) | Quotes rejected | Negated | Flagged extras (max) | Cost per pass (est.) | Seconds per pass | Runs agree |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| openai:gpt-6-luna | incomplete | 0 (0–0) | – | 0 (0) | 0 (0–0) | 0 | 0 (0) | $0.0000 (0–0) | 0 (0–0) | 0% |
| anthropic:claude-haiku-5-5 | complete | 97 (97–97) | yes | 0 (0) | 0 (0–0) | 0 | 5 (6) | $0.0399 (0.0399–0.04) | 109.7 (105.1–114.4) | 92% |
| google:gemini-3.1-flash-lite | not run | 0 (–) | – | 0 (0) | 0 (–) | 0 | 0 (0) | $0.0000 (–) | 0 (–) | 0% |

## Pick rule, step by step

- openai:gpt-6-luna: 0 complete runs, 1 incomplete. Stopped: error: RateLimitError: Error code: 429 - You have no credits remaining. Add credits to continue using the API at https://platform.openai.com/settings/organization/billing/.. It cannot win until it is rerun, and the comparison is not complete without it.
- anthropic:claude-haiku-5-5: rule 2 pending. 6 flagged extras in one run await a person's right/wrong marks.
- google:gemini-3.1-flash-lite: not run (no complete earlier run to reuse). It is neither in nor out; the comparison is not complete without it.

**No eligible model reaches 108. Rule 6: run the step-up list under the same rule.**

## Errors

- openai:gpt-6-luna: RateLimitError: Error code: 429 - You have no credits remaining. Add credits to continue using the API at https://platform.openai.com/settings/organization/billing/.. Fix the setting in config/ai_reader.yaml (written down, before any rerun), then rerun only this model with `--only openai:gpt-6-luna`.
