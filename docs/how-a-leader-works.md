# How an account leader works ("Way of working")

Prithvi, November 27, 2026: "I want the model to understand what Daniel is doing, how Daniel is working and how Daniel
is making the deals ... just in case Daniel is no more, or is off, or got fired ... help the other person: how it could
have been predicted." Code: `dashboard/way.py`. Settings and every word: `config/way.yaml`. Tests: `tests/test_way.py`.
It is not wired to any page yet (the wiring is proposed in the builders' report).

## The name on the page, and who may read it

The page is called **Way of working**; its title is "How Daniel works" (the first name of the leader). The same
function gives a company's tab, beside the Forecast, under Background and proof.

| Who | May read | Where it is decided |
|---|---|---|
| Management (`accounts: all`) | any account leader's page | `access.scope` |
| An account leader (`accounts: own`) | their own page; once cover for leave is joined, also the page of a leader they cover for, while the review date shown is inside the cover's dates | `access.owns`, then `access.looks_after(user, leader, review)` |
| The marketing leader, the data admin | nothing | `accounts: none` |

The practice's figures (a column beside the leader's, the practice's tally, and the fallback when the leader's own
sales are too few) are shown only to a role that sees the practice's totals (`access.sees_practice`: management, and
an account leader with `practice_totals`). They are counts; they never name another leader's company. A role without
them gets its own sentences, which do not mention the practice.

## What it reads

A leader's sales are the opportunities of the companies whose owner on the target list is that name. A sale is one
opportunity exactly as the forecast reads it: open from the day its first CRM record counted until its signing or loss
counted. Only what was on the record on the review date is read: a record counts once it had happened and had arrived
(rule 5), a probable company match is never read (rule 7), the firm's own outreach and ads are counted in one line and
never as contact (rule 6), no tone is read (rule 14), and a step means what the forecast's lists say it means.

**No record names who at the firm did each thing.** A meeting, a proposal and a check name the client's person; the
note's writer is the only name, and on the demonstration every note says "Engagement partner". So every record of a
leader's companies is counted as that leader's work, and the page says so in its first line.

**The firm's own log.** The export `crm_tasks.csv` (joined November 27, 2026) fills the table `firm_activity`: one
row for each call, email, follow-up, preparation for a meeting, client meeting, proposal draft, internal review, check
request and answer to a client's message, with the person's name. When a list holds it, the measures below that need
the firm's own actions read it (a row counts once it had happened and had been logged; a probable match never). When
it holds no row (a list built from exports without the tasks), each of them says **"Not on the record"**, and a log
without the column `owner` (or the company, the kind, the day) is said in one sentence. Of a client's message only its
day and id are read, to time the answer: never its words, never its tone. On the demonstration, November 11, 2026:
"A client's message answered · middle 1 day later (47 messages in 18 sales); 4 with no answer on the log" beside the
practice's "middle 2 days later (197 messages in 74 sales)", and the check against chance names two of Daniel's
figures, the answer and the preparation for a meeting, as outside chance ("They may be Daniel's own way, or chance."):
the two ways the made-up log gives him.

## The three parts

**1. The way of working.** In plain counts, the leader's figure beside the practice's: how long the sales take from the
first CRM record to each step ("A discovery meeting · 13 of 18 sales · middle 35 days"), what became of the sales six
months on, the order of things ("The need was confirmed on or before the day of the discovery meeting · 13 of 13
sales"), who the meetings are with ("CFO, 45 of 47 meetings"), how often in touch (a contact is a day with a meeting or
a verbal yes), the firm's own outreach (counted apart), what the notes record, what was on the record when a sale
ended, signed against lost, and from the firm's log: a client's message answered, meetings prepared for in the seven
days before, someone else from the firm at the meeting, the wait from one time the leader was in touch to the next,
people at the client reached, an internal review and a first draft before the proposal, and follow-ups in the 30 days
after the proposal in signed against lost sales.

**2. Where each open company stands.** For each open opportunity: what is on its record (Known), set against the
leader's other sales (Inferred), never against itself. Example, ABC Corp on November 11, 2026: "The last step on the
record is the proposal, on June 1, 2026 (163 days before this date). A verbal yes is not on the record." and "Of
Daniel's 9 other sales with a proposal, 4 had a verbal yes within 163 days of it." Every other sale that had the step
is counted: one that took the next step in that time, one that ended, one that was followed that long. A sale still
open whose step came more recently is left out, its end not known yet (counting only the sales that went on said "29 of
those 29" and made every open sale look late). It says how long, never whether that is good or bad.

**3. Could it have been seen coming?** For each finished sale: what the forecast said at earlier dates, learning only
from what was on the record by each date (`forecast.learn` on that date), at six and three months before the end and
at every 14-day look while it was open; then whether the records pointed to the end, did not say, or pointed the other
way, or that there was too little history. From the firm's log, when it is there: the follow-ups in the 30 days after
the proposal, against the leader's sales that had ended by then, learning only from what had been logged by then. It
is said as "what the records showed then, not a judgement of what anyone did". On Daniel's list: "Of Daniel's 9
finished sales, the tool had too little history at every look for 8." The ninth, South Glen Clinics, signed: "The
records did not say: at the last look, on December 19, 2025, 14 days before it signed, the forecast said about 5 in 10,
neither low nor high."

## When there is too little

A figure that rests on fewer than five sales says **"Too few to say (4)"** (rule 4), and the practice's figure stays
beside it for a role that sees it ("Signed · Too few to say (4) · 22 sales · middle 122 days (80 days to 216 days)").
For an open company, the practice's figure is used and named when the leader's own are too few ("The practice's 22
signed sales took a middle of 122 days"); for a role without the practice's totals, it says too few. Before the
forecast has history (fewer than 8 companies signed within six months of a moment), a look says so and gives no number.

## Checked against chance

A leader has about 18 sales, so a figure can differ from the practice's by luck alone (on the made-up list, the wait
from one contact to the next is 42 days for Daniel, 91 for Maya and 64 for the practice). For a role that sees the
practice's totals, each middle value and share that rests on enough sales is counted again on 1,000 random draws of as many of the
practice's sales (the same draws each time); inside the middle 95 in 100 of them it is within chance, and the page
says which figures are outside: "It may be Daniel's own way, or chance." With many figures, about one in twenty is
outside by chance alone, and the page says that too. On the demonstration list every figure of every leader is within
chance: "Checked against chance: every middle value and share of Daniel's here is within the middle 95 in 100 of 1,000
random draws of 18 of the practice's sales."

## What it never does

It is not a score of a person and ranks no one: one leader is set against the practice, never against another leader,
and no other leader is named. It is not on Today (rule 13) and not on For the partners (rule 27). It changes no stage,
no step, no order of work: no rule, stage, trend, confidence, priority, forecast or other page reads it (a test reads
every module). It names no other leader's company. It is not a forecast of the person: the one forecast is the
Forecast tab's (rule 34), and the counts of signed against lost say what went together, not what made a client sign.
"Could it have been seen coming?" never blames: it says what the records showed then. It calls no model and is stored
nowhere: it is counted the first time a page needs it and kept in memory for that list and date.

## What this data can say

The made-up data writes every leader's sales from one recipe and gives owners by account number, so on the CRM records
one leader differs from another only by which companies fell to them; the page says so under How this was made. The
firm's log is made up with a different way of working for each leader (`leader_ways` in `config/scenario.yaml`, a pattern
planted with noise), so that part differs by design. On the firm's own records both would show each person's own way.

## How it is checked

`tests/test_way.py`: a copy of the list with every record dated or received after the review date taken out gives the
same page, word for word, for a leader and for management, with and without a log; it writes nothing; each measure of
the log reads it when it is there and says "Not on the record" when not, under either export's column names; a row
logged after the date or matched as probable is never read; a client's words never reach the page; a finished sale is
set only against what was logged by then; who may read it, with and without cover; and that it names no other leader's
company and scores, ranks and blames no one.
