# Traceability: from a next step back to the file it came from

Built on November 6, 2026, from Nafeisha's proposal, under the evening decision in the project plan. Synthetic data only.

## The chain

**Next action → Rule → Signals → Records → File**

Every stage, trend, confidence level and next action now records the signals it rests on, in the `decision_evidence` table. The rules write these links at the moment they decide; nothing guesses them afterwards, and no model is involved. With the links stored, the Account page (partner view and dashboard) shows a card, "How we got here":

- **Next step**: the playbook rule that fired, its condition in plain words, and the records behind it.
- **Stage**, **Trend**, **Confidence**: the rule id, the rule's own wording from `config/stage_rules.yaml`, and the records behind it.
- **Each record**: the date, the signal, the exact words where there are any, the file and row, its reference id (for example `NOTE-00045`, `ACT-00044`, `PR-00019`, or the deal id for CRM deal rows), its **basis** (who or what produced it) and its **method** (a named field, the phrase list with the phrase that matched, or the AI with its quote, marked "needs review").
- Since November 7, 2026, each record also shows its **assertion status** (whose statement it is: "Reported by the seller", "Reported by the firm", "Recorded by a firm system", "Recorded by a system", "Public source", or "A seller's claim" for a CRM stage), its **opportunity** (the deal name and id), and the date it **arrived** next to the date it happened.

## Nafeisha's two layers, field by field

| Her field | Where it is |
|---|---|
| Account | the Account page the card sits on |
| Opportunity | "Opportunity: AI assurance review (ACC-002-1)". A deal id that the deal file does not have is shown as "not in the deal file", never given a name (27 activity and event records in the demonstration data). |
| Source type | the basis: "Seller's note", "Proposal record", "Email system event" |
| Source record | the reference id, plus the file and row |
| Event date | the date on the left; the arrival date is shown as "Arrived" |
| Assertion status | the tag after the signal name. A note that says "they said yes" is still the seller reporting it: the data cannot show that the buyer said it, so the page never claims that. |
| Extraction | the method: a named field, the phrase list, or "Read by AI from the note (needs review)" |
| Original evidence | the quote |
| Layer 2: decision → rule → signal → record → source | the Next step, Stage, Trend and Confidence parts, each with the rule in words |
| Traceability is not verification | the card's first line, and "not independent confirmation" when every record came from the firm |

Example, Ivenbrook Energy at November 11, 2026: the next step A6 ("Deal with the warning that followed the verbal yes") rests on the verbal yes of October 17 (`NOTE-00043`, `ACT-00044`) and the procurement delay of November 2 (`NOTE-00045`, "Procurement is delaying the decision."). The trend Slowing (`TRD-WARNING`) and the confidence drop (`CONF-WARNING`) rest on the same note.

## Traced is not verified

A trace shows where a fact came from. It does not show that the fact is true. The card says so at the top. When every record behind a decision was typed by someone at the firm (a note, an activity, a CRM deal row, a referral), the card adds: "These records were all entered at the firm, so they are not independent confirmation." A CRM stage is labelled a claim, not proof.

## What it does not change

No stage, trend, confidence, score, attention band or action changes. With the traceability code in place, every row of `account_assessments`, `recommendations`, `statements`, `stage_history`, `signals`, `executive_summary`, `budget_recommendations`, `marketing_measures`, `failure_modes` and `notes_findings` is identical to the build before it, in both demonstration databases.

## Where it lives

- `calder_abm/stages.py` and `calder_abm/recommend.py` write the links; `config/trace.yaml` holds the basis of each file, the plain words for each playbook condition, and the card's wording.
- `calder_abm/trace.py` reads the links and describes each record.
- `tests/test_trace.py` checks that every link belongs to the company and had both happened and arrived by the review date, that every decision has a trace, and that every traced record has a file, row, reference, basis and method.
