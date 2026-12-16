# Reference: every part in detail

This is the long reference. For a short start, read `README.md` at the top of the repository; for the whole story, read `materials/Project Handbook.pdf`. Paths in this file are written from the top of the repository.

This is a working prototype for the AI Assurance and Controls practice. It answers four questions for each target company:

- Which company should we focus on?
- Whom do we contact, what do we do next, and why?
- Is the company moving forward?
- What do we still not know?

It also says what each marketing program appears to be doing. It never says a program caused a sale. When the record is thin or the sources disagree, it says **Insufficient evidence**.

The companies, notes, and dates are synthetic. They are not Calder Hollis clients.

The folder `materials` holds the project handbook (the project book: the problem, the data, every experiment, and the steps to replicate; start there if you are taking the project over), the final presentation slides, and a nine-minute demo video.

The practice launched on November 12, 2024. The goal, shown only as context, is 12 signed engagements by May 12, 2026, at about $340,000 each, from a $1.2 million marketing budget. Sales cycles are about 11 months. The pages show what has happened. The one forecast, the action Forecast on a company's page, says so and decides nothing (`docs/forecast.md`); the Trained model beside it is not a forecast and decides nothing either (below).

## The quickest way to run it: Docker

You need only [Docker Desktop](https://www.docker.com/products/docker-desktop/). Download this project (the green **Code** button, then **Download ZIP**, and unzip it; or `git clone`), open Docker Desktop, and double-click **Open with Docker.command** (Mac) or **Open with Docker (Windows).bat**. Or, in a terminal in this folder:

```bash
docker compose up --build
```

The first time takes a few minutes. Then the pages are at <http://127.0.0.1:8760>: sign in as **Daniel Reyes**, passcode `daniel-2026`. No key is needed: the saved AI answers come with the project. `docs/docker.md` says the rest. The check **Runs in Docker** on GitHub does exactly this on a clean computer at every change.

## How to run it without Docker

From this folder, with Python 3.12 or 3.13 (the versions it is tested on; pandas has no package for 3.14 yet):

```bash
bash start.sh
```

That creates `.venv` if it is missing (and gets the packages a newer version needs), builds the database when it is missing or was built by an older version of the rules, and opens the pages in the browser at <http://127.0.0.1:8760> (the first free port from there; on a Mac the browser opens by itself). Leave the window open; close it to stop.

On a Mac you can double-click **Open Calder Hollis.command** in this folder instead; it runs `start.sh` with the saved AI answers and never runs git. The window first says which copy this is ("Calder Hollis prototype, the copy of November 27, 2026 (2211d7a)." and its folder). Only one copy of the pages runs on a computer, the newest: an older copy that is running, from another folder, is stopped and named in the window (its folder is not touched), and when a newer copy is running, the browser opens that one and this one does not start (`server/copies.py`).

With Docker instead (Mac, Windows or Linux, no Python needed): `docker compose up --build`, then open <http://127.0.0.1:8760>. The image holds no key; the account list and what a person writes stay in a volume. `docs/docker.md` says how to run it, which settings it takes and how to run the tests in it.

`bash start.sh --old` opens the earlier Streamlit dashboard instead, at <http://127.0.0.1:8741>. It has the same rules and the same lines, and it is the backup until after the speed run.

You can also do the steps yourself:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m calder_abm.pipeline
.venv/bin/python -m server            # the pages, http://127.0.0.1:8760
.venv/bin/streamlit run app.py        # or the earlier dashboard, http://127.0.0.1:8741
```

If the database is missing, the dashboard says to run `python -m calder_abm.pipeline`. Every database carries a stamp of the schema, the rules and the settings that built it. If the one on this computer was built by an older version, the dashboard says so and names the same command instead of failing on a page; a list with added files is built again by itself.

## A folder of supplied files

Put CSV exports or an Excel workbook in a folder, then run:

```bash
.venv/bin/python -m calder_abm.intake practice/inbox
```

The command writes `practice/out/calder_abm.db`, `practice/out/Calder-Hollis-Partner-View.html`, and `practice/out/run_report.txt`. Open the page in a browser. The report names the files it read, the companies it found, the rows it refused, and the fields it left blank.

A file is recognised by its name if the name is listed under `intake` in `config/source_mappings.yaml`, and otherwise by its headings: the kind of export whose essential headings are all present and that matches the most headings. A tie, or no match, is reported with the reason and the file is not read. Headings match regardless of case and spacing; the common words of CRM exports ("Company name", "Deal Stage", "Close Date", "Amount (USD)", "Activity Type", "Logged") are listed as aliases. Values written in other words ("Meeting - Discovery", "Proposal Sent", "Closed Lost") are mapped by `value_aliases`; a value that is not listed makes no signal and is logged, never guessed. A notes file (company, date, received, note) is read too, so the AI notes reader has something to read on supplied data. `practice/stranger` is a second example set named the way HubSpot and Salesforce name their exports. A heading that is not listed is reported as unused. A date has to be YYYY-MM-DD. A date written with a time of day (`2026-03-25 14:30:00`, `2026-03-26T09:00:00Z`) keeps its day, and the report says how many did; every other way of writing a date (`25/03/2026`, `Mar 27, 2026`) is refused row by row, because it would have to be guessed. A deal, meeting, or proposal row also needs a receipt date; a blank one is refused and is not copied from the event date. Two headings for the same field must agree. Two companies with the same account id stop the run. A missing fee is left blank. The command does not fill a blank with a guess, and it does not use the demonstration files in `data/raw` or `data/clean`. A failed run leaves the last successful database, page, and report in place. A deal file needs an opportunity id. A missing fee is shown as fee not recorded. A fee typed with a dollar sign, commas or a k or m ending (`$410,000`, `410k`) is read as its number; a fee that is not a dollar amount is left blank and the report names it. A deal with no stage is marked Unknown. A deal stage that is not one of the tool's own stage names ("Negotiation") is kept as the CRM's claim, shown as written and logged: it cannot be compared with the evidence until a person decides which stage it means. Two stage changes for one deal on the same day are both kept. The opportunity list uses only the fee that had arrived by the review date.

A file that Excel on Windows saved (Windows-1252), a UTF-16 file, and a file whose columns are separated by semicolons or tabs are read, and the report says how each was read. A file that is not text is refused with a reason.

An Excel workbook (`.xlsx` or `.xlsm`) is read too (`calder_abm/excel.py`). Each visible worksheet is one table, read by the same rules as a CSV file, and the report names the workbook and the sheet in every line. A worksheet named like a supported export ("Meetings", "Notes", "Target accounts") is read as that export; any other worksheet is recognised by its headings, which must be in the first row that is not empty. A date cell is read as the day Excel stored, so a real Excel date is never ambiguous; a date typed as text another way (`05/11/2026`) is still refused. A whole number is read without ".0". What Excel did not work out is read as blank and said: a cell that holds an error such as `#N/A`, a formula with no saved result, a column with values but no heading. A hidden sheet is not read; an empty sheet has nothing to read. Macros are never run. An older `.xls` or `.xlsb` file, a workbook protected with a password, and a workbook that unpacks to more than the limit in `config/source_mappings.yaml` are refused with a reason. `practice/fresh/November CRM export.xlsx` is a small example: fresh records for late September 2026 about companies already on the demonstration list, written by `practice/make_fresh.py`.

Every page answers for one of the review dates in `config/scenario.yaml`. A record dated, or received, after the last of them is stored but not counted. The run report and Data health say how many there are and for which companies, and on the last review date the company's Account page says that newer records are on file.

To open the same result in the dashboard, point it at the output folder on a different port from the demonstration:

```bash
CALDER_DATA_DIR=practice/out .venv/bin/streamlit run app.py --server.port 8742
```

## Sign-in: one view per kind of user

The dashboard opens on a sign-in screen. **It offers one person: Daniel Reyes, an account leader**, because the presentation shows one user. The other six people below are kept exactly as they were, behind a setting: in `config/roles.yaml`, `sign_in: offer: [daniel]` names who is offered, and `offer: all` offers everyone again. (The tests offer everyone, so every role is still tested.) Type the passcode and you see only what that person's work needs.

| Person | Role | Passcode | What they see |
|---|---|---|---|
| Maya Okafor, Daniel Reyes, Sofia Lindqvist, Tom Becker | Account leader | `maya-2026`, `daniel-2026`, `sofia-2026`, `tom-2026` | Today, Pipeline, Account and For the partners, for **their own companies only** (30 each in the demonstration; ABC Corp is Daniel's, Ivenbrook Energy is Sofia's). They can add the week's data package, or a file of their own, from the sidebar. The sign-in screen offers Daniel Reyes alone; the others are kept (`sign_in` in `config/roles.yaml`). |
| Hannah Weiss | Marketing leader | `hannah-2026` | Marketing only: the measures, the program verdicts, and which companies each program touched. No company page. |
| Anne Calder | Management | `anne-2026` | Overview, For the partners, Pipeline, Account and Marketing for every company, with each company's account leader |
| Sam Whitfield | Data admin | `sam-2026` | Open data and Data health only |

The roles, people and passcodes are in `config/roles.yaml`. This is a prototype sign-in for the demonstration, **not real security**: the passcodes are plain text in that file, so never put a real password there. Who owns a company comes from the target list's `account_owner` column (a supplied export's "Owner", "Account Owner" or "Company owner" heading is read the same way). A blank owner is never guessed; a company with no owner is seen by management only, and Data health lists those companies. Only management and the data admin can download the offline partner page, because it holds every company.

## The dashboard

The dashboard is the product. Six pages (each person sees the ones their role lists), in the order a partner uses them:

- **Today** (account leaders only, and the page they land on): "Good morning, Daniel." How many of your companies need you this week, then the companies themselves under one-word headings, in the order to work on them: Act (Act now), Push (Push), Verify (Find out), Revive (Stalled). **Each word has its own colour**: on the first tile the counts are coloured chips ("2 to act", "1 to push"), and the heading and its cards carry the same colour; the word always stays beside the colour (the words and the colours are in `config/today.yaml`). Under each heading is the playbook's own sentence for that label. Each card has the step, the person and the reason in the playbook's own words, and an Open button for the company. What he has to do comes first; under it: what changed since the last review date, "What changed, day by day" (the records that arrived about your companies, each opening the row of its file), the companies that need nothing this week, and, folded, what the added files changed company by company. In the sidebar: "This week's data package" and, folded under it, "Add a file of your own". The page repeats what the rules wrote; it decides nothing.
- **Pipeline**: every company on the review date, most attention points first, with a stage bar on top, a search box and an "Act now only" switch. **The table shows every column on the page at once**: Company, Stage, Attention points, Trend, Confidence, Attention, Tone and Next step. Words wrap inside their column, so nothing is cut off and nothing scrolls sideways, and there is no column of tick boxes. Each company is one line with an **Open** button at its end. Where the window is too narrow for eight columns, each company becomes a small sheet with every value under its heading.
- **Account**: at the top, only what the account leader needs: the company's name and its stage, trend, confidence and attention; the next step in a dark panel (what, who, how, why); **the actions in one row**, of which one opens at a time under the row: **Prepare the call**, **Ask AI**, **Write back what happened** (these two for account leaders, on their own companies), **Forecast** and **Trained model** (both decide nothing); and the questions to confirm before the call, three at most with the rest one press away (not on a signed or lost company, where there is no call to prepare). Everything else is the proof, in one folded section, **Background and proof**, with a tab for each part: the time line, the people, the tone of the messages, why this priority and the profile, how we got here (each decision, its rule and its records, with "traced is not the same as verified", and the AI's plain-words explanation of the step when one passed the fact check), the full history, the facts on the record and what the rules inferred, and the rule codes and record ids for the team. Nothing was taken off the page; it moved down.
- **For the partners** (account leaders and management): one screen that answers "is it working?" for a partner meeting, in plain words and with counts only. The line at the top: how many companies are signed and how many more have said yes. **Period** is a choice of three that moves with the review date, with no date in any heading: Last 6 months, Last 12 months, Since launch. A period starts at the review date on the list closest to that many months back, or at the launch when it reaches back that far; a grey note says which day was used. For the chosen period the page shows where the companies stand now and the change, what was signed in the period, and what else changed (each line opens the company). **Every count opens in a box over the page:** press a stage under the table and its companies open in a box, each with its next step and an Open button; press a marketing program and the companies it touched open the same way (an account leader gets the names of their own companies and the count of the others). The page under the box does not move. Then the marketing programs (budget, companies touched, how many of those moved forward, the verdict), what is still not known, and **Download this page**, one sheet of Markdown with the same words. An account leader sees their own companies, with the totals of the whole practice beside them (`practice_totals` in `config/roles.yaml`); management sees every company. Every number is one another page shows: nothing is decided or worked out here, there is no forecast, no rule code and no model (`dashboard/partners.py`, `tests/test_partners.py`).
- **Overview**: the goal, four numbers, companies at each stage on each review date, then and now, and what each company needs now.
- **Marketing**: the measures as tiles, the 30-day and 330-day counts, and one table of programs with budget, verdict and companies touched.
- **Open data**: add files to the list, and Data health (companies with no owner, data quality, failure modes, the AI status).

What every page would otherwise repeat ("Counts of what happened; the one forecast, on a company's page, says so."; attention points add up written rules and are not a probability) is said once, in the sidebar. The sidebar also has **Download the partner page**: the offline HTML copy of the list that is showing.

## The look

One style sheet, `dashboard/ui.py`, and nothing in it comes from the internet: the pages look the same in a room with no connection (`tests/test_look.py`).

- **Two typefaces of one family, both shipped with the dashboard itself.** Source Serif for what is read first: the firm's name, a page's title, the next step, a count. Source Sans for everything else. The label over a step is set in the typeface's real small capitals, a question a person asked is in the serif's italic, and numbers inside a sentence are spaced like letters while numbers that are counted keep one width.
- **One spacing scale** (4, 8, 12, 16, 24, 36). Things that belong together sit one or two steps apart; a new group starts five or six apart. The firm's name is a quiet line at the top, a hairline apart from the page's own title.
- **Paper and ink, lit from above.** The page is a shade deeper than a sheet, so a white card lifts without a heavy border. A card has a bright top edge and a soft shadow under it; the dark panels are a little lighter at the top; a button stands out, a field is pressed in. A box over the page (For the partners) shows the page behind it through frosted glass.
- **The week as a picture.** On the Today page, under the briefing sentence, one mark for each of the account leader's companies, grouped and coloured by what it needs this week, with the heading's word under each group (`_week_strip`). The colours and words are the ones in `config/today.yaml`. Hovering a mark names the company and its step. The marks draw in once when the week changes, and not at all for a person who asked their computer for less movement. The strip counts nothing the page does not count below it.
- **The sign-in screen** shows, beside the form, the four answers the tool gives for each company: who to call, what to do next, why, and what is still not known. It is shown when one person is offered, the account leader.
- **The sidebar says less.** The pages are a menu: the open page is a white tab, and there are no round marks to tick. **Sign out** is a quiet link beside the person's name, so it does not look like one of the page's actions. A file of one's own is folded under the week's data package.

## The React pages

The pages are React now, and Python keeps the rules, the data and every word and number (the build plan). `bash start.sh` opens them. Every page of the demo is there: the sign-in screen, Today (the week's data package, a file of one's own, what changed day by day, Start again), Pipeline, a company's page (Prepare the call, Ask AI, Write back what happened, the questions to confirm, Background and proof) and For the partners. The whole demo script plays on them, line for line (`tests/test_demo_script_react.py`, and once in a real browser).

A small Python service (`server/`) signs people in, checks on every request what each person may see, and hands each page its data from `dashboard/views/`, the same functions the earlier dashboard draws those pages from. Overview (management) and Marketing (the marketing leader and management) are React pages too. Open data, the data admin's page, is still only on the earlier dashboard; on the React pages its place in the menu says so. More in `web/README.md`.

## The demo: three weeks with Daniel

`docs/demo-daniel.md` is the script for a three-minute live demo of one user, three weeks in a row. Each Monday Daniel Reyes adds the week's data package from the sidebar, the review date moves to that Monday, and the Today page says what arrived and what changed. In Week 1 a company has gone quiet and he writes back; in Week 2 a proposal went out and he asks the AI about that company; in Week 3 ABC Corp gives a verbal yes and he prepares the call. Each step says what to click, what to say and which lines on the page to point at, and the script says what to do if the internet or the AI fails. `tests/test_demo_script.py` plays the six steps (and the two spare weeks) on a list built the way the presenting computer builds it, and checks that every quoted line and every number said is on the page.

`docs/explaining-the-prototype.md` explains the tool in plain words for a teammate or an outsider: what it does, how a decision is made, what it does not do, the story of the demo, and the questions you are likely to get with a one-sentence answer for each.

## The data packages

The folder `Data packages`, at the top of the project, holds five small Excel workbooks, one a week: Week 1 (Monday, November 16, 2026), Week 2 (November 23), Week 3 (November 30), Week 4 (December 7) and Week 5 (December 14). They are written by `practice/make_packages.py`. Each is one Monday's export for Daniel's companies: the client messages, meetings, proposals and notes of the week before it. Every record carries the day it happened and is logged or received on the Monday, which is the day it starts to count. They are synthetic and made for the demo; they are not a live connection.

- **Add them one after the other, with one press.** The sidebar offers them by name under "This week's data package" ("Week 1, November 16, 2026"), the next week first, and **Add the data package** adds it: no file to look for. A package that is on the list is not offered again. Below it, folded, "Add a file of your own" takes any CSV or Excel export; the data admin can add the same files on Open data. The same intake reads them all, with the AI off. The folder is named in `config/today.yaml` (`data_packages`).
- **Add new data: any file, screened first (the React pages).** On the Today page, **Add new data** takes any CSV or Excel file: **Choose files**. Before anything is added the page says, table by table, what the tool can read: **Read**, **Read in part** (with the rows it would refuse and why) or **Not read**. That is the intake's own dry run (`intake.screen`): the same recognition and the same row checks, with nothing written. An export from another tool with other names for its columns is usually read, because the rules know many names (`config/source_mappings.yaml`). For a table the rules do not know, the page shows its headings and offers **Ask AI how to read it**, with the cost on the button and only where the key is. The AI is sent the headings and a few fixed words for what each column's values look like, never a value and never the file's name. It proposes which export the table is and which heading is which column; code checks the proposal; the person leaves **Read it this way** ticked or not and presses **Add to the list**. The same rules then read every row, and the report says the table was read by headings the AI proposed and who confirmed them. A file whose first row is data, not headings, is never sent. Two practice files are in `Data packages/Other formats` (written by `practice/make_other_formats.py`): `HubSpot meetings.csv`, which the rules read, and `My call log.csv`, which they do not. Settings: `config/headings.yaml`. Passed answers are kept in `ai_answers/headings.jsonl`.
- **Start again.** An account leader has a folded **Start again** in the sidebar once something was added: **Take every added file off the list**, then **Yes, take them all off**. Every added file and every note written here leaves the list, the list is the demonstration alone again, and the Today page says what went back. The demonstration files are never touched.
- **The record of what was done.** Each thing a person does adds one row to `record/what-was-done.csv`: signing in and out, adding a data package or a file, a note written back (its full words) or taken back, Start again, a question to the AI, and the two other AI buttons. A row says who, what, when on the computer's clock, which company, and what changed. Rows are only ever added; Start again does not touch them; git does not keep the file. No passcode or key is recorded, no rule reads it, and looking at a page writes nothing. At the foot of Today, **Record of what was done** gives a person their own rows as a CSV file or an Excel file (`dashboard/record.py`, `RULES.md` rule 35).
- **Everything loaded stays.** Each file is a data set of its own under `supplied/`. Week 2 is built on top of Week 1, Week 3 on top of both, and every answer on every earlier date is exactly what it was (tested).
- **The five weeks, as the rules read them.** Week 1: Nimblepath Software moves to Discovery, and Hart & Voss Logistics goes quiet (no record; its conflict check has been open since June, and time passed). Week 2: South Line Bank moves to Proposal. Week 3: ABC Corp moves to Verbal win and Drumlin Foods comes back from Stalled. Week 4: Hart & Voss Logistics is back at Discovery and Blue Gate Retail asks for a meeting. Week 5: ABC Corp is Signed, and Golden Glen Clinics goes quiet because nothing new arrived for it.
- **A wrong file can be taken off again.** A file that cannot be read (broken, wrong columns, not a CSV or Excel file) is refused on the way in with the reason, and nothing from it is stored. A file that was added can be removed on Open data, which lists every data set with who added it, when, and which companies it holds records for. **Delete** asks first; then the list is built again from what is left, the review date is worked out again, and a card, "What went back", names the companies that are different. **Take every added file off the list** does it for all of them at once. The demonstration files are never touched.

## Prepare the call

On the Account page, **Prepare the call** builds a one-page call sheet for the company that is open: the next step, who to call and why, the dated records behind that step, the questions to confirm, the decision makers known by the review date, the last three messages with how each was read, and a few empty lines for what happened on the call. It holds only what the page already shows on that date. Press **Print this sheet** inside it, or **Download the call sheet** to keep the page as one HTML file. No model is called, there is no rule code on it, and it decides nothing (`dashboard/call_sheet.py`).

## Ask about this company

On the Account page an account leader presses **Ask AI** and types a question, for example "What are we doing with ABC Corp?", or presses the starter question offered there. After an answer the other offered questions appear under it as **Ask next**, among them "Why is this the next step?" (`dashboard/ask.py`, settings in `config/ask.yaml`; `config/ai_reader.yaml` is not changed).

**A saved answer fits one record exactly.** An answer that passed the check is kept, and the same question on the same record is answered again with no call and no internet. Answers that come with the tool are in `ai_answers/ask.jsonl` in the repository, so every computer finds them; an answer saved on a computer is kept beside them. When the record is different (a new file, a new note), the saved answer is not used and the page says so: "The records of this company changed after this question was answered, so the saved answer is not used." On a computer with the key it offers one button, **Answer again from the new records**, with the cost on it; one press sends the question and the new answer is the one kept. The line shown after data is added, in the sidebar and on Open data, says the same: "On a company with new records, Ask answers again from them." The tool never sends a question by itself. When this computer cannot ask, the page says for which company and review date a saved answer is there.

**What the model gets.** Only this company's record on the review date, the way the AI adviser gets it: the stage, trend and confidence, the next step the rules chose with its reason, the 24 newest dated records with the ones the decisions rest on (an id, a date and a rule-written one-line summary each) and the open questions. Every company and person name is replaced before anything is sent, in the record and in the question. The model never sees a note's own words, and a CRM stage a seller picked is left out. The ids are numbered inside the company's own record, so files added for other companies do not change what is sent.

**What comes back.** Plain sentences: where the company is, the last few records with their dates, the next step and why, and what is still open. The model explains; it never chooses a stage or a next step. Each sentence lists what it rests on, and the page shows that as numbers after the sentence. **A number is a link:** pressing it opens that record in a small box (the date, the kind of record, the file, the row and the reference, who or what produced it, and the row as it is in the file). Under the answer is one tag, "Draft", and one folded line, **Sources**, which lists everything the answer rests on and says where the answer came from.

**The check.** Code checks every answer before it is shown. The stage and the step must be the rules', unchanged. Every sentence must cite something, and every id must be this company's on this date. **A date or an amount in a sentence must be on a record or a question that same sentence cites.** A date written in a way that cannot be checked ("in April", "9/8/2026"), a year that is on no cited record, a name, an unfilled token and a forecast word all fail. An answer that fails is asked for once more with what was wrong; if it fails again the page shows **"I can't answer that from the record."** and why. Every answer carries the tag **"Draft"**; the full label, "Answered from the record on this date. A draft, not advice.", is the first line under Sources.

**Cost and key.** A new question is sent only when a model is chosen, its key is on the computer, and the person has said yes where the cost is shown: by ticking the box "Send new questions (about $0.004 each)", or by pressing the button with the cost on it that the page offers for one question with no saved answer (about $0.004 at most for one question with `google:gemini-3.1-flash-lite`). The cost is said in those two places and nowhere else. The key is used for the call and never shown; without it the page says so.

**Saved answers.** An answer that passed is saved in `ai_answers/ask.jsonl` (no names in it). The same question on the same record is then answered from the saved answer: no call, no cost, no internet, and under Sources the page says "A saved answer". Capital letters and the last question mark do not matter. Twelve answers come with the tool (written by `google:gemini-3.1-flash-lite` on November 15, 2026): the four offered questions for Hart & Voss Logistics after Week 1, South Line Bank after Week 2 and ABC Corp after Week 3. For any other company or date, ask once on a computer that has the key. A failed answer is never saved. Asking writes nothing to the database: no stage, trend, confidence, attention or next step can change.

## Write back after the call

On the Account page, under the next step, an account leader presses **Write back what happened**. He types what happened, picks the date of the call, and can pick an outcome from the words the rules already know ("They gave a verbal yes", "The budget is approved", "Another firm is in the process"; the list is in `config/write_back.yaml`). The outcome's sentence is added to the end of his note. Pressing **Save the note** does three things (`dashboard/write_back.py`):

1. The note is saved as one row of `notes.csv` in a data set of its own, `supplied/written-notes/`, called "Notes written in the dashboard". It is never written into the demonstration files.
2. The same intake reads that file, with the AI off, and the same phrase list reads the words. No model is called.
3. The one account list is built again by the same rules.

Then the page says what changed and what did not: the stage, the trend, the confidence, the attention, the attention points, the next step and the person, each as it was and as it is now, with the rules' own sentences for why the confidence is what it is and which questions opened or closed. It also says what the rules read in the note. A stage or a next step changes only if the written rules say so: a note with no phrase the list knows changes nothing and the page says so, and a sentence that doubts a step, denies it or ties it to a condition is not counted.

The note is on the record from then on: marked "written at the firm" with the writer's name, as a diamond on the time line, and in the full history. Management sees it and cannot write. **Delete** (only for the person who wrote it) takes the note back and builds the list again without it. An account leader writes only on companies whose owner on the target list is them (`write_notes` in `config/roles.yaml`).

**The date.** A note is dated on the last review date, or earlier back to the day after the review date before it, and it counts as received on the day it is dated. The page says so. With nothing added, the last review date is the demonstration's, November 11, 2026. Once added files moved the review date (see "Today follows the data"), a note can be dated up to that day. Notes are written on the last review date only.

## Tone of messages

Each client message (`client_replies.csv`) and each note is read with a written word list in `config/tone.yaml`: listed positive and negative words are counted, a "not" before a positive word turns it negative, and the text is Positive, Negative, Mixed or Neutral. No model is used. A company's tone on a review date comes from the texts of the 180 days before it that had happened and arrived: Positive, Negative, Mixed or Neutral, and Warming, Cooling or Steady by comparing the newest text with the ones before. Fewer than two texts is **Too little to say**. With two or more client messages, only the client's own words are used.

Tone shows on the Account page (a chip, and a card with each text and the counted words marked), as a Tone column on Pipeline, and as a "Tone cooling" count per account leader on the Overview. **It is a reading of words, not evidence: it never changes the stage, the attention points or the next step, and no rule reads it.** A note written at the firm shows how we felt, not how the client felt. A word list misses sarcasm and anything said in other words. The demonstration's client messages are synthetic and written to fit each company's story, so they show how the reading works, not that tone predicts an outcome. A supplied folder gets tone from its notes, and from a file named `client_replies.csv` (reply_id, company_name, person_name, role, occurred_at, received_at, body) if it has one.

## Open data: one account list

On **Open data**, drop CSV exports or an Excel workbook, or type a folder, and press **Add to the account list**. The files are copied to a run folder of their own under `supplied/` (not committed) and read with the AI off, exactly as the command above; the page shows what was read, refused and left blank. From a typed folder only the CSV files and Excel workbooks are copied; another file is listed by its name, with none of its content, so the report can say it was not read, and a folder with neither is refused before anything is copied. Files that could not be read into a result are removed again. Then the list is built again, once, from the demonstration files plus every data set added so far (`dashboard/book.py`, into `supplied/_book/out`):

- A company already on the list (the same name after the usual normalisation, or the same web domain) is not added twice. Its records join the company already there, under that company's name; its profile on the list is kept.
- A new company joins the list and is marked **From your files** on the Pipeline and Account pages.
- A row that is already in the files with the same values is not added twice, so adding the same export again changes nothing.
- An id already used by a different record gets a suffix (`-F1` for the first data set added) and is logged in Data health.

Right after the files are added, the page also says what they changed: for every company that got records from them, how many records and of what kind, and the stage, the confidence and the next step before any file was added and now. A record dated after the review date is named as stored and not counted (that now happens only to a record dated after the date on the computer: see "Today follows the data"). The same card is at the top of each account leader's Today, for their own companies only, and the company's Account page says it in one line. Both sides of the comparison are the rules' own answers (`book.fresh_for`), on the same review date, or, when the review date moved, the demonstration on its last date against the list now; nothing is judged on the page. Try it with `practice/fresh/November CRM export.xlsx`: three sheets are read, the cover sheet and one row are refused, one fee is left blank, and three of Daniel Reyes's companies move.

**Delete** (it asks first) removes a data set's files and builds the list again without it. With no data set left, the dashboard shows the demonstration list. The demonstration files and database are never changed, so the answer key still checks the demonstration alone.

**Read with AI** appears once files are added, when a model has been chosen in `config/ai_reader.yaml` and its key is on this computer. It shows the number of calls and the cost for the whole list as an upper bound, and runs only after you tick the box and press it. The AI then reads the notes the phrase list missed and explains the playbook's next step; code checks every answer; the rules still decide; every AI-read line is marked "needs review". Later builds replay the saved answers.

## What changed, day by day

Under the tiles on **Today** a card lists the records that arrived about the account leader's own companies, newest day first: the last 7 days that have records, looking back 30 days from the review date (`queries.day_by_day`, the numbers are in `config/today.yaml`). The newest day is open and the days before it are folded. A day that is the review date itself is headed "Today".

Each line is one record: the company, then the sentence the rules already wrote for it ("Legal was reviewing the terms on October 20, 2026."). A record the rules make no sentence for is named by what it is ("A message from the client arrived, from Elena Voss, CFO."). **Open a line and it shows the row as it is in the file**: the file, the row, the reference and every field. A record is listed on the day it arrived, so a meeting logged four days late is on the day it was logged.

The card decides nothing. No model is called, nothing is scored, and the order is the day, then the company's name. Only account leaders have the page, and each sees their own companies.

**Every day with added records is a date of its own.** When files are added on several days, each day on which a record starts to count is kept as a review date (the newest seven; `days_kept` in `config/today.yaml`), so yesterday's answers stay on the list. The sidebar offers each day, and "Changed" on the Today page compares today with the day before on the list.

## Today follows the data

The demonstration ends on its last review date, November 11, 2026. That is not a wall. When a record that was added is dated later, the one account list gets **a later review date: the day of the newest record that was added** (and each day before it that has added records, see above) (`book.review_dates`, settings in `config/today.yaml`). Every page is then built as of that day, the record counts on the day it arrives, and the pages say so: "Review date moved from November 11 to November 17, 2026 because of the records added." (in the sidebar, on Open data and on the Today page).

- **With nothing added, nothing changes.** The demonstration database is only ever built for the four dates in `config/scenario.yaml`, so every table is the same row for row and the answer key still checks 76 of 76.
- **The four earlier dates stay** on the list, so "Changed" on the Today page (since November 11, 2026) compares the new day with the demonstration's last.
- **Never past the date on this computer.** A record dated in the future (a typing mistake such as 2062, or tomorrow's file) is stored and not counted, and the page says how many are waiting. When its day comes the list is built again on the next start. `accept_until` in `config/today.yaml` allows a later day before it has come.
- **Time passes for every company.** Moving the date six days (the practice workbook's newest record is November 17, 2026) changes one company of 123 with no new record: Hart & Voss Logistics goes from Discovery to Stalled, because its open conflict check has then been silent long enough. The card on the Today page says how many companies are different with no new record, and names them. Measured on the demonstration alone: 0 companies change after 1 day, 1 after 2 to 14 days, 6 after 30 days and 25 after 47 days.
- **Taking the files off the list takes the date back.** Delete a data set and the review date is worked out again from the records that are left.
- **The demonstration's practice files run a few weeks ahead.** `accept_until: "2026-12-14"` in `config/today.yaml` lets their records count before those days have come, so a demo or a rehearsal plays the same way on any day. After December 14, 2026 the setting does nothing.
- The date on the computer can be set for a test or a rehearsal with the environment variable `CALDER_TODAY` (`YYYY-MM-DD`). The tests pin it to the demonstration's last date and switch the days ahead off (`CALDER_ACCEPT_UNTIL` set empty).

## The partner view

After the pipeline runs, `data/Calder-Hollis-Partner-View.html` is the offline export of the demonstration list: one HTML file that works with no server and no internet. The dashboard's **Download the partner page** gives the same file for the list that is showing. Text from the files (a company name, a note) is written into the page as data and cannot run as code.

## The trained model

On a company's page the action **Trained model**, after Forecast, asks which parts of the attention points went with a signing. A small logistic regression learns it from the list's own history: each open company on each review date, and whether it had signed by the first review date at least 180 days later (`config/trained_model.yaml`). The part shows the company's attention points beside its learned points, a test on companies the model never saw (pairs of one company that signed and one that did not: in how many of 100 each put the one that signed first; 50 is a coin toss), and, folded, the table part by part. On the demonstration it learns from 293 moments and 21 signings: the written points score 73, the trained model 68, so the written points keep setting the order. It decides nothing, gives no chance and no date, calls no model and is stored nowhere (`dashboard/trained.py`, `tests/test_trained.py`).

## Tests

```bash
.venv/bin/python -m pytest -m "not slow"
```

Tests build their own copy of the data in a temporary folder. They do not change `data/`.

## What Brief 1 changed

The first prototype missed several real steps in a pursuit. This build includes them:

- Client acceptance, conflict, and independence are real steps. One audit client is blocked. One pursuit waits on an open conflict check. One verbal win waits on acceptance.
- One company that was not on the target list signs a small paid discovery in June 2025 and a larger follow-on in January 2026. Those are two opportunities. The small one is not the goal-sized engagement.
- Companies that were not on the list are linked and marked as off the original list.
- Current and former clients have billing history. One former client’s champion has left, the CRM contacts are stale, and the company starts again at Identified — target. The next step is to find the new CFO or general counsel before any campaign.
- Proposals can include a shortlist, orals, and a required second quote above $250,000. One company loses at orals. One verbal win is waiting on the second quote.
- A few website visits are referred by an AI tool, and one note says the company found us through an AI assistant. That alone does not make the company Interested.
- Companies that reach a proposal have a larger named buying group. The general counsel at ABC Corp appears in notes and meetings only, never in email, web, events, or ads.
- Stage names on the page are the ones partners use (Identified, Qualified, Discovery, Proposal, Verbal win, Signed, Closed lost). The three kinds of Identified stay visible.

With the AI off, the notes reader only catches phrases it was given. A fact written in other words is missed on purpose, and the page says so. With the AI on, the AI notes reader may read it (below).

A known phrase is a fact only when the sentence states it. A sentence that doubts it ("maybe"), denies it ("we do not have a verbal yes yet") or ties it to a condition ("if the budget is approved") makes no signal; the note is listed as an open question on the company's page instead. The denial words are the same list the AI reader's checker uses, and the rule is the same: a denial word within four words before the phrase. The other words are in `config/notes_phrases.yaml`. This is a word check, not understanding: a denial written another way still gets through.

## What the October 19 meeting added

The book now reads a configurable ideal-customer profile (`config/icp.yaml`) and a rule score (`config/priority_rules.yaml`).

- The score is a sum of written rules. It is not a probability and it is not a forecast.
- Each company shows the score, the band, the profile reading, and the points behind them.
- Bramble Payments sits outside the profile and stays on the list, still at Identified — interested.
- Vesper Analytics is missing revenue and employee count. Those gaps stay open questions. The company is kept.
- Reporting lines are never estimated. The page says they are not on the file.
- A blank profile field is logged. It is not filled in.

## Marketing measures

The Marketing page counts what the records show. The definitions are in `config/marketing_measures.yaml`.

- A lead has reached Identified — aware or further. Marketing-qualified means Qualified. Sales-qualified means Discovery.
- Lead to opportunity and opportunity to deal are written as "N of M."
- Pipeline value adds the recorded fee on the primary opportunity for open pursuits. Stage percentages are not applied.
- Average deal size and the length of a pursuit use signed companies only. A group under five says "too few to generalize."
- The 30-day and 330-day lines count companies that first reached a stage in that window. The budget is the full amount on file. It is not split by month, so those windows have no cost.
- Cost per lead, cost per signed company, and fees against the budget are ratios. They do not show that a campaign caused a lead or a sale.
- James's conference example ($100,000, a $2,000 cost per lead, and 50 leads) is printed as an illustration. It is not a target for this book.

### Marketing spend on each company (an estimate)

The files hold one budget for each marketing program and every touch of a program on a company. They hold no cost for a company. So the figure for one company can only be an estimate by a rule, and the rule is written down (`company_share: rule: equal` in `config/marketing_measures.yaml`, `dashboard/spend.py`): **each program's whole budget on file is shared equally among the companies the program reached by the review date**, and a company's figure is the sum of its shares. Example on November 11, 2026: the website's $70,000 reached 3 companies, so ABC Corp's share of it is $23,333; over the 8 programs that reached ABC Corp the estimate is $53,141. The shares of all companies add up to the budgets of the programs that reached anyone ($1,200,000 on that date).

- **Where to find it.** Open a company, then **Background and proof**, then the tab **Marketing spend**: the figure, and each program with its budget, how many companies it reached and this company's share.
- **How to report it.** **For the partners** has a folded part, **Marketing spend by company**: each of the person's own companies with its stage, how many programs reached it and its share, the largest first. **Download this page** carries the same table.
- **What it is not.** It is not what the company cost, and it does not show that a program caused a sale. The budget on file is the whole budget, not the spend by the date, so on an early date it is shared among fewer companies. A company counts as reached when the program has any recorded touch on it by the date, also one after the company moved forward, so this count can be higher than "Companies it touched" in the programs table. No rule uses the figure, and it is stored nowhere: it is read when the page is opened (`tests/test_spend.py`).

## Where this build sits

The shared list is the project plan. Phase 1, Phase 2, Phase 3 and the Phase 4 trial of that list are in this build. Real client files are not connected. With the AI off, a fact written in other words is still missed on purpose. The next action on each company always comes from the written playbook; with the AI on, a model explains that step and code checks the explanation (the phase 4 notes).

## How we got here: tracing a decision

On the Account page, every next step, stage, trend and confidence level traces to the rule that decided it and the records behind it, down to the file, the row and the reference id, with who or what produced each record. A trace shows where a fact came from, not that it is true. Details: `docs/traceability.md`.

## AI notes reader

The phrase reader runs first. A note reaches the AI only when that reader found no phrase and no doubt word. The AI may suggest a signal. It does not choose a stage, a score or an action. The rules still decide.

The partner page never calls a model. The dashboard calls one in two places only, each after the cost is shown and a person confirms: the **Read with AI** button on Open data, and a new question in **Ask about this company** on the Account page. Otherwise only `CALDER_AI=live` does, and only for notes that have no saved answer.

```bash
# Phrase reader only. No model is imported.
python -m calder_abm.pipeline

# Use saved answers from the model named in config/ai_reader.yaml. No network.
CALDER_AI=saved python -m calder_abm.pipeline

# Call that model for notes without a saved answer, and for the Phase 4 drafts. Needs that provider's key.
# It prints how many calls and about how much, then waits for you to type yes. --yes skips the question.
CALDER_AI=live python -m calder_abm.pipeline
```

Anything other than `yes` stops before the first call. Nothing is spent, the books are still built, and the AI steps behave as saved mode with no answers.

Score one model, or compare the list in the config. The comparison is live mode only, and it is run with your own key:

```bash
python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv
CALDER_AI=live python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv --compare candidates --runs 3
CALDER_AI=live python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv --compare step_up --runs 3
```

Prices are in `config/ai_reader.yaml`. A live run prints the calls, the tokens, and the estimated cost. `reader_model` is `google:gemini-3.1-flash-lite`, picked by the comparison in the model comparison on November 8, 2026.

The model sees the fixed instructions and the note's words. It does not see the company, the person, the role, any date, or any other record. An accepted fact must quote the note, and a quote that a nearby "not" turns around is dropped. The page says it was read by AI. Install the provider packages from `requirements-ai.txt` only when you are ready to call a model.

Before spending anything, check that the three provider packages accept every request. This sends each model's request through its real package to a stand-in server, with no key and no network, then runs the whole comparison against the stand-in:

```bash
pip install -r requirements-ai.txt
python -m pytest -q tests/test_ai_sdk_preflight.py
```

The live comparison prints a cost estimate and asks you to type `yes` before the first call (`--yes` skips the question). If one provider rejects a setting, that model stops, the error is written to its run file and the scoreboard, and the other two carry on. After fixing the setting, rerun that model alone; the other models' latest complete runs are reused for the scoreboard:

```bash
CALDER_AI=live python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv --compare candidates --only google:gemini-3.1-flash-lite
```

A live comparison writes one file per model and run under `ai_answers/runs/`. Anyone can rebuild the report and the scoreboard from those files with no network:

```bash
python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv --from-runs ai_answers/runs/*_candidates_*.jsonl --compare candidates
```

## AI next-step drafts (Phase 4 trial)

With the same switch on, after the playbook has chosen each company's next step, a model explains why that step follows from the records, citing record ids. Code checks the action is unchanged, every cited record is the company's and had arrived by the review date, every date and amount comes from those records, and no name or unfilled token appears. A draft that fails is not shown; the playbook step stands. A draft that passes is labelled "Draft: needs the account owner's approval". Details and limits are in the phase 4 notes.
