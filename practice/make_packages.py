"""Write "Data packages/": five small Excel workbooks, one for each week.

Synthetic data only. Each workbook is what a weekly CRM export could look like for the companies Daniel
Reyes looks after: a few client messages, a meeting, a proposal or a note. The export is made on a Monday
and holds the records of the week before it: each record carries the day it happened, and the Monday it was
logged or received. They are made to be added one after the other, Week 1 first. Adding a week's package
moves the review date to that Monday, and every earlier week stays on the list.

The five weeks, exported on November 16, 23 and 30 and December 7 and 14, 2026 (the demonstration itself
ends on November 11):

- ABC Corp moves forward. Week 1: the CFO says the General Counsel wants the walkthrough. Week 2: a time
  is agreed. Week 3: the walkthrough is held and the CFO gives a verbal yes. Week 4: a signature date
  is known. Week 5: it is signed.
- Hart & Voss Logistics goes quiet. Nothing arrives for it, and its conflict check has been open since June,
  so from Week 1 the rules call it Stalled. No file clears the check: that is for the account leader to
  chase and write back. In Week 4 the CFO meets the firm again.
- Blue Gate Retail answers a seminar invitation in Week 2 and asks for a meeting in Week 4.
- South Line Bank gets its proposal in Week 2. Nimblepath Software and Drumlin Foods each get a meeting.
- A week is long enough for time to pass: a company that gets no record can go quiet from one week to the next.

The dates are real Excel dates, as Excel stores them. Every sheet is a table the intake reads; nothing in
these files is refused or left blank (practice/fresh shows that).

Run from the project folder:  python practice/make_packages.py
tests/test_daily.py checks that the workbooks in the repo hold exactly these rows.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

MEETINGS = ["Company", "Contact", "Title", "Activity Type", "Date", "Logged", "Subject"]
PROPOSALS = ["Company", "Sent on", "Logged", "Amount (USD)", "Status", "Notes"]
NOTES = ["Company", "Contact", "Title", "Date", "Entered", "Note", "Written by"]
REPLIES = ["reply_id", "company_name", "person_name", "role", "occurred_at", "received_at", "body"]
DEALS = ["Company", "Opportunity ID", "Opportunity", "Stage", "Date", "Received", "Amount"]

# The Monday each week's export is made, and received.
W1, W2, W3, W4, W5 = dt.date(2026, 11, 16), dt.date(2026, 11, 23), dt.date(2026, 11, 30), dt.date(2026, 12, 7), dt.date(2026, 12, 14)


def d(month: int, day: int) -> dt.date:
    return dt.date(2026, month, day)


def who(company: str, role: str = "CFO") -> str:
    """The name of this company's contact in this role, as the demonstration's own contact list has it.

    Every company has its own people, so a name is looked up and never typed here."""
    import csv

    with (Path(__file__).resolve().parent.parent / "data" / "clean" / "crm_contacts.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["company_name"] == company and row["role"] == role:
                return row["person_name"]
    raise LookupError(f"{company} has no {role} on the contact list.")


WEEKS = {
    "2026-11-16 Week 1.xlsx": {
        "Client replies": [
            REPLIES,
            ["WK1-01", "ABC Corp", "Elena Voss", "CFO", d(11, 13), W1, "Jordan has read the terms again. He would like the walkthrough you offered. Thank you for staying on this."],
            ["WK1-02", "South Line Bank", who("South Line Bank"), "CFO", d(11, 16), W1, "The committee met on Friday. They are happy with the scope and asked for the proposal in writing."],
            ["WK1-03", "Golden Glen Clinics", who("Golden Glen Clinics"), "CFO", d(11, 12), W1, "We are still comparing options. I will come back to you soon."],
        ],
        "Meetings": [
            MEETINGS,
            ["Nimblepath Software", who("Nimblepath Software"), "CFO", "Discovery meeting", d(11, 12), W1, "Discovery meeting with the CFO on the controls review."],
        ],
        "Notes": [
            NOTES,
            ["Nimblepath Software", who("Nimblepath Software"), "CFO", d(11, 12), W1, "The budget is approved. They want to decide by January.", "Engagement partner"],
        ],
    },
    "2026-11-23 Week 2.xlsx": {
        "Client replies": [
            REPLIES,
            ["WK2-01", "Blue Gate Retail", who("Blue Gate Retail"), "CFO", d(11, 18), W2, "Yes, please register me for the roundtable. I would like to hear how others test their AI controls."],
            ["WK2-02", "ABC Corp", "Jordan Hale", "General Counsel", d(11, 20), W2, "Wednesday at ten works for the walkthrough. Our CFO will join."],
        ],
        "Meetings": [
            MEETINGS,
            ["Silver Gate Retail", who("Silver Gate Retail"), "CFO", "Meeting with decision maker", d(11, 18), W2, "The CFO went through the proposal with us."],
        ],
        "Proposals": [
            PROPOSALS,
            ["South Line Bank", d(11, 19), W2, 340000, "Proposal sent", "Proposal sent to the CFO after the committee meeting."],
        ],
    },
    "2026-11-30 Week 3.xlsx": {
        "Client replies": [
            REPLIES,
            ["WK3-01", "ABC Corp", "Elena Voss", "CFO", d(11, 27), W3, "We are happy to go ahead. Please send the engagement letter."],
            ["WK3-02", "South Line Bank", who("South Line Bank"), "CFO", d(11, 24), W3, "Thank you, the proposal arrived. It is clear and I have passed it to our legal team."],
        ],
        "Meetings": [
            MEETINGS,
            ["ABC Corp", "Jordan Hale", "General Counsel", "Meeting with decision maker", d(11, 25), W3, "Walkthrough of the terms with the General Counsel."],
            ["ABC Corp", "Elena Voss", "CFO", "Verbal yes", d(11, 27), W3, "The CFO said they will go ahead."],
            ["Drumlin Foods", who("Drumlin Foods"), "CFO", "Meeting with decision maker", d(11, 24), W3, "The CFO asked to start the conversation again."],
        ],
        "Notes": [
            NOTES,
            ["ABC Corp", "Elena Voss", "CFO", d(11, 27), W3, "They gave a verbal yes. Legal has no more comments on the terms.", "Daniel Reyes"],
        ],
    },
    "2026-12-07 Week 4.xlsx": {
        "Client replies": [
            REPLIES,
            ["WK4-01", "Golden Glen Clinics", who("Golden Glen Clinics"), "CFO", d(12, 3), W4, "We have decided to wait until the new year. I am sorry for the delay."],
        ],
        "Meetings": [
            MEETINGS,
            ["Blue Gate Retail", who("Blue Gate Retail"), "CFO", "Meeting requested", d(12, 2), W4, "Asked for a meeting after the roundtable."],
            ["Hart & Voss Logistics", who("Hart & Voss Logistics"), "CFO", "Meeting with decision maker", d(12, 3), W4, "The CFO agreed to meet again."],
        ],
        "Notes": [
            NOTES,
            ["ABC Corp", "Elena Voss", "CFO", d(12, 4), W4, "Signature is planned for next week.", "Daniel Reyes"],
        ],
    },
    "2026-12-14 Week 5.xlsx": {
        "Client replies": [
            REPLIES,
            ["WK5-01", "ABC Corp", "Elena Voss", "CFO", d(12, 11), W5, "The signed engagement letter is attached. We look forward to starting."],
        ],
        "Deals": [
            DEALS,
            ["ABC Corp", "ACC-001-1", "AI assurance review", "Closed won", d(12, 11), W5, 360000],
        ],
        "Notes": [
            NOTES,
            ["South Line Bank", who("South Line Bank"), "CFO", d(12, 10), W5, "The budget is approved.", "Engagement partner"],
        ],
    },
}
DAYS = WEEKS  # the name the tests knew it by


def write(folder: Path) -> list[Path]:
    from openpyxl import Workbook

    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, sheets in DAYS.items():
        book = Workbook()
        book.remove(book.active)
        for title, rows in sheets.items():
            sheet = book.create_sheet(title)
            for row in rows:
                sheet.append(row)
            for column in sheet.columns:
                width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column)
                sheet.column_dimensions[column[0].column_letter].width = min(max(12, width + 2), 70)
        path = folder / name
        book.save(path)
        made.append(path)
    return made


if __name__ == "__main__":
    for made in write(Path(__file__).resolve().parent.parent / "Data packages"):
        print(made)
