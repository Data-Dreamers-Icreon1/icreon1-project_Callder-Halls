# AI notes reader scoreboard

Group: candidates. Run: 20261107T221825Z. Each number is the median of the complete runs, then the range. Cost is an upper-bound estimate from full token counts (input, cache read, cache write at the input rate; output and thinking at the output rate); providers report no billed amount per call.

| Model | Status | Known notes | Hedged note held every run | Invalid (max) | Quotes rejected | Negated | Flagged extras (max) | Cost per pass (est.) | Seconds per pass | Runs agree |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| anthropic:claude-haiku-5-5 | incomplete | 0 (0–0) | – | 0 (0) | 0 (0–0) | 0 | 0 (0) | $0.0000 (0–0) | 0 (0–0) | 0% |
| openai:gpt-6-luna | incomplete | 0 (0–0) | – | 0 (0) | 0 (0–0) | 0 | 0 (0) | $0.0000 (0–0) | 0 (0–0) | 0% |
| google:gemini-3.1-flash-lite | incomplete | 0 (0–0) | – | 0 (0) | 0 (0–0) | 0 | 0 (0) | $0.0000 (0–0) | 0 (0–0) | 0% |

## Pick rule, step by step

- anthropic:claude-haiku-5-5: 0 complete runs, 1 incomplete. Stopped: error: AuthenticationError: Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}, 'request_id': 'req_011CgpLsnJRAGRb6NJQMunDi'}. It cannot win until it is rerun, and the comparison is not complete without it.
- openai:gpt-6-luna: 0 complete runs, 1 incomplete. Stopped: error: AuthenticationError: Error code: 401 - Incorrect API key provided: key_rBn0********xF5f. You can find your API key at https://platform.openai.com/account/api-keys.. It cannot win until it is rerun, and the comparison is not complete without it.
- google:gemini-3.1-flash-lite: 0 complete runs, 1 incomplete. Stopped: error: ClientError: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Q. It cannot win until it is rerun, and the comparison is not complete without it.

**No result yet: the comparison is not complete (see the steps above).**

## Errors

- anthropic:claude-haiku-5-5: AuthenticationError: Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}, 'request_id': 'req_011CgpLsnJRAGRb6NJQMunDi'}. Fix the setting in config/ai_reader.yaml (written down, before any rerun), then rerun only this model with `--only anthropic:claude-haiku-5-5`.
- openai:gpt-6-luna: AuthenticationError: Error code: 401 - Incorrect API key provided: key_rBn0********xF5f. You can find your API key at https://platform.openai.com/account/api-keys.. Fix the setting in config/ai_reader.yaml (written down, before any rerun), then rerun only this model with `--only openai:gpt-6-luna`.
- google:gemini-3.1-flash-lite: ClientError: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Q. Fix the setting in config/ai_reader.yaml (written down, before any rerun), then rerun only this model with `--only google:gemini-3.1-flash-lite`.
