# AI notes reader scoreboard

Group: candidates. Run: 20261107T232557Z. Each number is the median of the complete runs, then the range. Cost is an upper-bound estimate from full token counts (input, cache read, cache write at the input rate; output and thinking at the output rate); providers report no billed amount per call.

| Model | Status | Known notes | Hedged note held every run | Invalid (max) | Quotes rejected | Negated | Flagged extras (max) | Cost per pass (est.) | Seconds per pass | Runs agree |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| google:gemini-3.1-flash-lite | complete | 120 (120–120) | yes | 0 (0) | 0 (0–0) | 0 | 1 (1) | $0.0580 (0.058–0.058) | 117.2 (116.0–121.9) | 100% |
| anthropic:claude-haiku-5-5 | complete | 97 (97–97) | yes | 0 (0) | 0 (0–0) | 0 | 5 (6) | $0.0399 (0.0399–0.04) | 109.7 (105.1–114.4) | 92% |
| openai:gpt-6-luna | complete | 107 (102–107) | yes | 0 (0) | 1 (1–2) | 0 | 2 (2) | $0.0230 (0.0229–0.023) | 148.0 (133.2–183.9) | 87% |

## Pick rule, step by step

- google:gemini-3.1-flash-lite: rule 2 pending. 1 flagged extras in one run await a person's right/wrong marks.
- anthropic:claude-haiku-5-5: rule 2 pending. 6 flagged extras in one run await a person's right/wrong marks.
- openai:gpt-6-luna: rule 2 pending. 2 flagged extras in one run await a person's right/wrong marks.
- Rule 3: google:gemini-3.1-flash-lite finds the most known notes (120) and no other eligible model is within 3.

**Winner: google:gemini-3.1-flash-lite with a median of 120 known notes. Provisional: the comparison is not complete (see the steps above).**
