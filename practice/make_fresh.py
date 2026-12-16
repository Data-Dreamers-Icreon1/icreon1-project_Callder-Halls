"""Write practice/fresh/November CRM export.xlsx: a small Excel workbook of fresh records for the demonstration.

Synthetic data only. The workbook is what a CRM export for early November 2026 could look like: one cover
sheet and three sheets of records, with the headings and the words such an export uses. It is made to
show, in one upload on the Open data page, what is read, what is refused and what is left blank:

- "About this export" is a cover sheet, not a table. It is not read, and the report says so.
- "Meetings" has four rows. Two are read and move two companies. One is dated November 17, 2026, after the
  demonstration's last review date, so the review date moves to that day (or the record waits, when that
  day is still in the future on the computer). One has its date typed as 05/11/2026, so that row
  is refused: the tool does not guess which number is the day.
- "Proposals" has two rows. One was sent on October 31 and logged on November 3, so it arrived
  after the last export. One fee is typed as "to be agreed", so that fee is left blank.
- "Notes" has one row, written with phrases the notes reader knows.

The dates are real Excel dates, as Excel stores them. No row touches ABC Corp.

Run from the project folder:  python practice/make_fresh.py
tests/test_excel.py checks that the workbook in the repo holds exactly these rows.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

NAME = "November CRM export.xlsx"


def who(company: str, role: str = "CFO") -> str:
    """The name of this company's contact in this role, as the demonstration's own contact list has it.

    Every company has its own people, so a name is looked up and never typed here."""
    import csv

    with (Path(__file__).resolve().parent.parent / "data" / "clean" / "crm_contacts.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["company_name"] == company and row["role"] == role:
                return row["person_name"]
    raise LookupError(f"{company} has no {role} on the contact list.")


ABOUT = [
    ["Calder Hollis: CRM export for early November 2026"],
    ["Meetings, proposals and notes logged after October 30, 2026. Synthetic records for the demonstration."],
    ["Add this workbook on the Open data page of the dashboard."],
]

MEETINGS = [
    ["Company", "Contact", "Title", "Activity Type", "Date", "Logged", "Subject"],
    ["Nimblepath Software", who("Nimblepath Software"), "CFO", "Discovery meeting", dt.date(2026, 11, 5), dt.date(2026, 11, 6), "Discovery meeting with the CFO."],
    ["Drumlin Foods", who("Drumlin Foods"), "CFO", "Meeting with decision maker", dt.date(2026, 11, 3), dt.date(2026, 11, 4), "The CFO asked to start the conversation again."],
    ["Golden Glen Clinics", who("Golden Glen Clinics"), "CFO", "Meeting with decision maker", dt.date(2026, 11, 17), dt.date(2026, 11, 17), "Follow-up meeting after the proposal."],
    ["Silver Gate Retail", who("Silver Gate Retail"), "CFO", "Meeting with decision maker", "05/11/2026", "05/11/2026", "Proposal follow-up."],
]

PROPOSALS = [
    ["Company", "Sent on", "Logged", "Amount (USD)", "Status", "Notes"],
    ["South Line Bank", dt.date(2026, 10, 31), dt.date(2026, 11, 3), 340000, "Proposal sent", "Proposal sent to the CFO after the working session."],
    ["South Peak Health", dt.date(2026, 11, 6), dt.date(2026, 11, 6), "to be agreed", "Proposal sent", "The fee is still to be agreed."],
]

NOTES = [
    ["Company", "Contact", "Title", "Date", "Entered", "Note", "Written by"],
    [
        "Nimblepath Software",
        who("Nimblepath Software"),
        "CFO",
        dt.date(2026, 11, 5),
        dt.date(2026, 11, 6),
        "The budget is approved. They want to decide by January.",
        "Engagement partner",
    ],
]

SHEETS = {"About this export": ABOUT, "Meetings": MEETINGS, "Proposals": PROPOSALS, "Notes": NOTES}


def write(path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    book = Workbook()
    book.remove(book.active)
    for title, rows in SHEETS.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
        if title == "About this export":
            sheet["A1"].font = Font(bold=True, size=13)
            sheet.column_dimensions["A"].width = 100
            continue
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for column in sheet.columns:
            longest = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column)
            sheet.column_dimensions[column[0].column_letter].width = min(max(12, longest + 2), 60)
            for cell in column:
                if isinstance(cell.value, dt.date):
                    cell.number_format = "yyyy-mm-dd"
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)
    return path


if __name__ == "__main__":
    print(write(Path(__file__).resolve().parent / "fresh" / NAME))
