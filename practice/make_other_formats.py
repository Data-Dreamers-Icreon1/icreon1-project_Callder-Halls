"""Write "Data packages/Other formats/": two small CSV files that are not laid out the way the tool expects.

Synthetic data only. They are for the question "what if the data is different?": add them on the Today page with
Choose files, and the page says, before anything is added, what the tool can read in them.

- "HubSpot meetings.csv" has the headings a HubSpot export uses. The rules know them, so it is read as it is.
- "My call log.csv" is a sheet somebody kept by hand, with headings of their own ("Customer", "Day", "What we
  did", "Spoke to", "Their job", "Remarks"). The rules do not know them, so it is not read. The person may then ask
  the AI how to read it (dashboard/headings.py): it is sent the six headings and what each column's values look
  like, never a value. One row has its date typed the other way round, so the rules refuse that row even after
  the headings are confirmed: the tool does not guess which number is the day.

The rows are about four of Daniel Reyes's companies, dated November 12 and 13, 2026, just after the demonstration
ends and before the first weekly data package. Add them to the demonstration alone (use Start again first).

Run from the project folder:  python practice/make_other_formats.py
tests/test_headings.py checks that the files in the repo hold exactly these rows.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

FOLDER = "Other formats"
CALL_LOG = "My call log.csv"
HUBSPOT = "HubSpot meetings.csv"


def who(company: str, role: str = "CFO") -> str:
    """The name of this company's contact in this role, as the demonstration's own contact list has it.

    Every company has its own people, so a name is looked up and never typed here."""
    with (Path(__file__).resolve().parent.parent / "data" / "clean" / "crm_contacts.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["company_name"] == company and row["role"] == role:
                return row["person_name"]
    raise LookupError(f"{company} has no {role} on the contact list.")


def tables() -> dict[str, tuple[list[str], list[list[str]]]]:
    return {
        CALL_LOG: (
            ["Customer", "Day", "What we did", "Spoke to", "Their job", "Remarks"],
            [
                ["Blue Gate Retail", "2026-11-12", "Meeting requested", who("Blue Gate Retail"), "CFO", "She asked for a working session on AI controls"],
                ["Oak Line Bank", "2026-11-13", "Discovery meeting", who("Oak Line Bank"), "CFO", "First scoping conversation"],
                ["River Peak Health", "2026-11-13", "Inbound inquiry", who("River Peak Health"), "CFO", "He wrote in after the webinar"],
                ["South Gate Retail", "11/14/2026", "Discovery meeting", who("South Gate Retail"), "CFO", "Typed with the date the other way round"],
            ],
        ),
        HUBSPOT: (
            ["Company name", "Activity Type", "Activity Date", "Logged", "Subject", "Contact", "Title"],
            [["Red Glen Clinics", "Meeting - Discovery", "2026-11-12", "2026-11-12", "Scoping discussion", who("Red Glen Clinics"), "CFO"]],
        ),
    }


def text(headings: list[str], rows: list[list[str]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(headings)
    writer.writerows(rows)
    return out.getvalue()


def write(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, (headings, rows) in tables().items():
        path = folder / name
        path.write_text(text(headings, rows), encoding="utf-8", newline="")
        made.append(path)
    return made


if __name__ == "__main__":
    for made in write(Path(__file__).resolve().parent.parent / "Data packages" / FOLDER):
        print(f"Wrote {made}")
