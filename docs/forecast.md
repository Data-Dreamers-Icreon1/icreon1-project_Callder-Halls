# The forecast: will a company with an open opportunity sign within six months?

Prithvi's decision of November 27, 2026: "it will be a forecast option, that's all, nothing else". It is the one
forecast in the tool (RULES.md rules 1 and 34). Code: `dashboard/forecast.py`. Settings and every word:
`config/forecast.yaml`. Tests: `tests/test_forecast.py`.

## Where it is, and what it does not do

On a company's page, the button **Forecast**, among the actions at the top after **Write back** and before the **Trained model**, which is not a forecast (since December 1,
2026; it was a tab under **Background and proof**, where the earlier dashboard still has it; both are drawn from the
same function, and it is read from the service only when it is opened). It says:

- the chance that the company signs within 180 days of the review date, in words ("About 7 in 10 that ABC Corp signs
  by May 29, 2027.");
- for a company with more than one opportunity on the record by that date, which one it speaks of, named as the
  Deals tab names it ("This is about its open opportunity, Follow-on assurance review (LANTERN-2). A record that names
  another opportunity is not read."). Lantern & Coe is the one such company in the demonstration: on November 11,
  2025 the Deals tab shows its first deal signed, with the note that says it needs the work, beside a forecast that
  says the need is not confirmed; both are right, each about another deal, and this line says so. A test holds that
  on every review date the forecast's opportunities are the Deals tab's deals (`tests/test_deals_tab.py`);
- what moved that chance most, each with "raises it" or "lowers it", and that this is what the model weighed, not why
  a client signs; and, when the company has something no moment in the history had, that it could not weigh it;
- the person's own companies with an open opportunity, their chances added up; for a role that sees the practice's
  totals, the whole practice too (counts only: another leader's company is never named); the test, the check
  forward and how it was made count the whole practice too, so they are shown only to such a role. While a
  colleague covers for a leader on leave (`cover` in `config/roles.yaml`), the colleague opens the leader's companies
  and reads each one's forecast on its own page, but "Your companies" stays the colleague's own: a covered company
  is its owner's, and a sum cannot say whose each company is (the same choice as for the handover sheet;
  `tests/test_cover.py`);
- that it is inferred from past sales, can be wrong, and does not change the next step;
- its check forward, beside that sentence: how it did on what came after (below);
- folded, how it was made and its test on past moments of companies it had not seen.

It decides nothing. No stage, trend, confidence, step, priority, order of work, Today, For the partners or any other
page reads it. It calls no model and is stored nowhere: it is learned from the list the first time a page needs it (on
the React pages, when Background and proof is opened; on the earlier dashboard, when the company's page is drawn) and
kept in memory for that list and that date. Every other page is exactly as it was before the forecast.

## How it learns

- **An opportunity** is open from the day its first CRM record counted (it had happened and arrived, and the company
  match was confident) until a signing or a loss of that opportunity counted. A company's later opportunity starts
  afresh: it reads only what came in after the earlier one ended, and never a record that names another opportunity
  (Lantern & Coe has two). An outcome that names no opportunity ends one only, the latest opened that was open then.
- **A moment** is every 14 days of an open opportunity. At each moment only what was on the record then is read: a
  record counts once it had happened and arrived (rule 5). A probable company match (rule 7), the firm's own outreach
  and ads (rule 6), a program's records such as referrals, events and email clicks (rule 4), the tone (rule 14) and the stage
  labels' percentages (rule 1) are never read. Time since something is measured from the day it happened.
- **The question** each moment answers: was the opportunity signed within the next 180 days? Only a moment whose
  whole 180 days had passed by the review date is learned from. So nothing after the review date is used, not even to
  learn; and a later moment is left out even when its answer is already known, because keeping the quick answers (a
  fast signing, a loss) and dropping the slow ones would tilt what it learns. A test cuts every record after the date
  from a copy of the list and gets the same answer to the last digit.
- **The ten inputs**, each cut at a ceiling: months since the last step forward; months since the client last took
  part; a discovery meeting; meetings with a decision maker (up to 3); the need confirmed; a proposal sent; a verbal
  yes; checks still open (a second quote, a conflict, independence, acceptance; up to 2); setbacks (a contact who
  left, a budget freeze and the like; up to 2); already a client (a bill dated in the two years before, once it had
  arrived).
- **The model** is a logistic regression with its weights pulled towards zero for a steadier fit, fitted with numpy
  by Newton's method. No new package; the same list always gives the same answer.
- **Its tests.** On past moments of companies it had not seen: the companies are split into five groups, each
  forecast by a model that never saw it. Forward: on the date six months before, learning only from what was on the
  record then, the chances it gave are added up and set beside how many of those opportunities were signed in the six
  months after.

## What it says on the demonstration list (November 11, 2026)

The list as the launcher builds it, with the saved AI answers: 74 companies, 1,178 moments, 21 companies that signed.

| What it said, on past moments of companies it had not seen | Moments | Signed within 6 months |
|---|---|---|
| About 2 in 10 or less | 810 | 77 (10%) |
| About 3 to 6 in 10 | 347 | 128 (37%) |
| About 7 in 10 or more | 21 | 16 (76%) |

Given one moment that led to a signing and one that did not, it gave the higher chance to the one that signed
82 times in 100.

**Forward, it says too much.** Learning only from what was on the record on May 15, 2026, it gave the 33 companies
with an open opportunity on May 15, 2026 chances adding up to about 3; in the six months after, 0 of them signed. Six
months earlier the same check gave about 7, and 4 signed. In this made-up history the signings stop after March 2026,
and a model learned from the years before cannot know that. The tab says this check forward, unfolded, beside "can be wrong".

The largest weights: a long time since the last step forward lowers the chance most; a discovery meeting, a verbal
yes, being a client already and a recent part taken by the client raise it; setbacks lower it.

On the weekly packages the story reads as it should: ABC Corp is about 4 in 10 on November 11 (a proposal, a second
quote cleared, no verbal yes yet), about 7 in 10 after Week 3 (a verbal yes came in), and it has nothing to forecast
after Week 5 (signed). South Line Bank goes from less than 1 in 20 (no step forward for 16 months) to about 6 in 10
after its proposal in Week 2.

## Limits, said plainly

- **The history is made up**, like all the data in this prototype. The forecast shows how it would work; how well it
  would work on Calder Hollis's own sales can only be learned from them.
- **It is small.** 21 companies signed. The band "about 7 in 10 or more" holds 21 moments, so its 76% is thin, and
  leaving out one company that signed can move another's chance a lot (on November 11, 2025, leaving out Silver
  Harbor Mills moves South Shore Software from about 4 in 10 to about 2 in 10).
- **Forward, it says too much** on this list (above). The check is on the tab so that no one has to take the test's
  numbers on trust.
- **Moments of one company are alike.** 1,178 moments come from 74 companies, so the test counts are not 1,178
  independent tries; the test keeps each company's moments together, in one group.
- **It learns again from each list.** After data is added, the history is longer and the numbers move a little.
- **"What moved it most" is not a reason.** It names the inputs that moved this chance most against an average moment
  in the history. It shows what the model weighed, not why a client will or will not sign.
- **"Already a client" reads the bills on file**, which stop in July 2025 in this data; a company billed before then
  counts as a client for two years after its last bill.
