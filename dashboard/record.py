"""The record of what was done: one row for each thing a person does on the pages, kept as evidence.

Why it exists: to show later what a person put in, when, and on which company. A written note is a row in a
CSV file of its own, but Start again and taking the note back remove it. This file is what stays.

- One file, record/what-was-done.csv in the project (beside the data when CALDER_DATA_DIR points elsewhere, as
  in the tests; CALDER_RECORD_DIR names another folder). It is outside supplied/, which Start again clears, and
  outside the demonstration files.
- Rows are only ever added. Nothing in the project edits or removes one: not Start again, not taking a note
  back, not building the list again. The file is opened for appending and for reading, never for writing over.
- What is recorded: signing in and out, adding a data package or a file, writing a note back, taking a note
  back, Start again, a question to the AI, and the two other buttons that ask the AI. Not page views, and
  never a passcode or a key: no function here is handed one.
- No rule reads this file. It is written after the rules have answered and never changes a stage, a step or a
  count. Nothing here calls a model.
- Text typed by a person is data. A cell that begins with =, +, -, @, a tab, a return or an apostrophe is
  written with one apostrophe in front, so a spreadsheet shows it as text and never works it out as a formula.
  The words after that apostrophe are exactly the words that were typed.
- A row that cannot be written does not stop what the person was doing. The page says that the record could
  not be written (problem()).

The shared code writes the rows (write_back, ask, the Today views, the sign-in view), so the React pages and the
earlier Streamlit dashboard write to the same file.
"""

from __future__ import annotations

import csv
import io
import os
import threading
from datetime import datetime
from pathlib import Path

from calder_abm.paths import PROJECT, data_root
from calder_abm.paths import elsewhere as _elsewhere

FILE = "what-was-done.csv"
COLUMNS = ["When", "Time zone", "Person id", "Person", "Role", "Action", "Company id", "Company", "Review date", "Details", "What changed"]
# a cell that starts with one of these could be worked out as a formula by a spreadsheet; the apostrophe is in
# the list so that taking the guard off again (plain) can never take a typed apostrophe with it
RISKY = ("=", "+", "-", "@", "\t", "\r", "'")
GUARD = "'"

# the actions, in the words the file uses
SIGNED_IN = "Signed in"
SIGNED_OUT = "Signed out"
ADDED_PACKAGE = "Added a data package"
ADDED_FILE = "Added a file"
ADD_REFUSED = "Tried to add a file; nothing was stored"
WROTE_NOTE = "Wrote back a note"
TOOK_NOTE_BACK = "Took a note back"
STARTED_AGAIN = "Pressed Start again"
TOOK_OFF = "Took a data set off the list"
ASKED_AI = "Asked the AI"
READ_NOTES_AI = "Pressed Read the new notes with AI"
ASKED_HEADINGS = "Pressed Ask AI how to read it"

_LOCK = threading.Lock()
_problem = ""


def folder() -> Path:
    """Where the record is kept: record/ in the project, or beside the data when CALDER_DATA_DIR points
    elsewhere (the tests). CALDER_RECORD_DIR names another folder."""
    named = os.environ.get("CALDER_RECORD_DIR")
    if named:
        return Path(named)
    if _elsewhere():
        return data_root() / "record"
    return PROJECT / "record"


def path() -> Path:
    return folder() / FILE


def problem() -> str:
    """Why the last row could not be written, in one sentence; empty when it was written."""
    return _problem


def now() -> datetime:
    """The date and time on this computer's clock, with its time zone. (The tool's own "today" follows the
    data; a record of what a person did is dated by the clock.)"""
    return datetime.now().astimezone()


def safe(value) -> str:
    """One cell as text a spreadsheet will not work out: see RISKY. Nothing else about the words changes."""
    text = "" if value is None else str(value).replace("\x00", "")
    return GUARD + text if text.startswith(RISKY) else text


def plain(cell: str) -> str:
    """The words of a cell as they were before safe() guarded them."""
    return cell[1:] if cell.startswith(GUARD) else cell


def who(person) -> dict:
    """The person as the record names them: a signed-in user, or the name the shared code was handed."""
    from dashboard import access

    if isinstance(person, dict):
        found = person
    else:
        name = str(person or "")
        found = next((user for user in access.users() if user.get("name") == name), None) or {"id": "", "name": name, "role": ""}
    return {"id": found.get("id") or "", "name": found.get("name") or "", "role": access.role_label(found) if found.get("role") else ""}


def review_now() -> str:
    """The list's last review date at this moment, or nothing when the list cannot be read."""
    try:
        from calder_abm.db import connect
        from dashboard import book
        from dashboard.queries import reviews

        conn = connect(book.current_db())
        try:
            dates = reviews(conn)
        finally:
            conn.close()
        return dates[-1] if dates else ""
    except Exception:  # noqa: BLE001  (a record row is still worth writing without the date)
        return ""


def add(person, action: str, company: dict | None = None, review: str | None = None, details: str = "", changed: str = "") -> bool:
    """Add one row. person: the signed-in user, or their name. company: {"id", "name"} when there is one.
    review: the review date at that moment (looked up when it is not given). Never raises: a row that cannot be
    written is said by problem() and does not stop what the person was doing."""
    global _problem
    try:
        if not person:
            return False  # nobody is signed in (a test or a script called the shared code): nothing to record
        named = who(person)
        moment = now()
        row = [
            moment.isoformat(timespec="seconds"),
            moment.tzname() or "",
            named["id"],
            named["name"],
            named["role"],
            action,
            (company or {}).get("id") or "",
            (company or {}).get("name") or "",
            review_now() if review is None else review,
            details,
            changed,
        ]
        target = path()
        with _LOCK:
            target.parent.mkdir(parents=True, exist_ok=True)
            new = not target.exists() or target.stat().st_size == 0
            # "a": every write lands after what is already there; the file is never opened to be written over
            with target.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                if new:
                    handle.write("﻿")  # so a spreadsheet reads the accents and quotation marks right
                    writer.writerow(COLUMNS)
                writer.writerow([safe(cell) for cell in row])
                handle.flush()
                os.fsync(handle.fileno())
        _problem = ""
        return True
    except Exception as exc:  # noqa: BLE001  (the person's own action must not fail because of the record)
        from dashboard import disk  # the cause in words, never the error's name ("(OSError)" said nothing to a person)

        why = {disk.FULL: ": the disk is full", disk.NO_WRITE: ": its folder cannot be written"}.get(disk.cause(exc), "")
        _problem = f"The record of what was done could not be written on this computer{why}. What you did was still done."
        return False


def rows(person_id: str | None = None) -> list[dict]:
    """The rows on file, oldest first, as they were written (the guard still on). person_id: that person's only."""
    target = path()
    if not target.exists():
        return []
    with _LOCK:
        text = target.read_text(encoding="utf-8-sig")
    found = [row for row in csv.DictReader(io.StringIO(text, newline="")) if row.get("When")]
    return [row for row in found if person_id is None or row.get("Person id") == person_id]


def as_csv(found: list[dict]) -> bytes:
    """The rows as a CSV file, cell for cell as they are kept: the guard stays on, because this file opens in a
    spreadsheet too."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in found:
        writer.writerow([row.get(name) or "" for name in COLUMNS])
    return ("﻿" + out.getvalue()).encode("utf-8")


def as_xlsx(found: list[dict]) -> bytes:
    """The rows as an Excel workbook. Every cell is written as text, so nothing in it is a formula, and the words
    are shown without the guard."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    book = Workbook()
    sheet = book.active
    sheet.title = "What was done"
    for column, name in enumerate(COLUMNS, start=1):
        cell = sheet.cell(row=1, column=column)
        cell.value = name
        cell.data_type = "s"
        cell.font = Font(bold=True)
    for line, row in enumerate(found, start=2):
        for column, name in enumerate(COLUMNS, start=1):
            cell = sheet.cell(row=line, column=column)
            # the value is set, then the cell is marked as text: openpyxl would read a leading "=" as a formula
            cell.value = plain(row.get(name) or "")
            cell.data_type = "s"
            cell.alignment = Alignment(vertical="top", wrap_text=name in ("Details", "What changed"))
    for column, width in zip("ABCDEFGHIJK", (22, 10, 10, 18, 16, 30, 12, 24, 12, 70, 70)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


# ---- the words of a row, for the shared code that writes one


def quoted(text: str) -> str:
    return f"“{' '.join(str(text or '').split())}”"


def change_lines(items: list[dict]) -> str:
    """Each compared answer before and after, in the page's own words (dashboard/views/account.py, written)."""

    def shown(value) -> str:
        return str(value if value not in (None, "") else "Not named").rstrip(".")

    return " ".join(
        f"{item['what']}: was {shown(item['was'])}, now {shown(item['now'])}." if item["changed"] else f"{item['what']}: {shown(item['now'])}. The same as before."
        for item in items
    )
