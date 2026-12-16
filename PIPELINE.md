# Pipeline

Each step is one module. `python -m calder_abm.pipeline` runs them for the messy export and again for a clean twin. The messy database is `data/calder_abm.db`. The clean twin is `data/calder_abm_clean.db`.

A record counts on a review date only when both the event date and the date we received the record are on or before that review date. The review dates are May 12, 2025, November 11, 2025, May 12, 2026, and November 11, 2026.

| Step | Module | What it writes |
| --- | --- | --- |
| 0 | `generate_data.py` | `data/raw`, `data/clean`, `data/answer_key` |
| 1 | `ingest.py` | `raw_records` |
| 2 | `clean.py` | standard records, `data_quality_issues` |
| 3 | `identity.py` | `identity_matches`, `account_aliases`, `contacts` |
| 4 | `signals.py`, `notes.py` | `signals` |
| 5 | `stages.py` | `account_assessments`, `stage_history` |
| 6 | `uncertainty.py` | confidence, Known / Inferred / Unknown lines |
| 7 | `recommend.py`, `prioritize.py` | recommendations, attention tiers |
| 8 | `measurement.py` | 30-day and 330-day views |
| 9 | `attribution.py` | program comparisons, budget notes, credit rules |
| 10 | `summary.py` | executive summary |
| 11 | `evaluate.py` | comparison with the answer key, skipped when there is no key |
| 12 | `partner_view.py` | `Calder-Hollis-Partner-View.html` |

`evaluate.py` is the only pipeline step that reads `data/answer_key/`.

Rules and thresholds live in `config/`. Source column names live only in `config/source_mappings.yaml`.

Other commands:

```bash
python -m calder_abm.generate_data
python -m calder_abm.pipeline --messy
streamlit run app.py
pytest -m "not slow"
```

`--messy` builds only the messy database and skips the answer-key check.
