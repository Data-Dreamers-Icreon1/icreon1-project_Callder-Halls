"""The record of what was done, as the Today page shows it: one folded line at the foot, with two downloads.

The rows are kept by dashboard/record.py. This module only words the line: how many rows are the person's own,
the newest one, and the two files to download. A person sees and downloads their own rows only.
"""

from __future__ import annotations

from datetime import datetime

from dashboard import record

LABEL = "Record of what was done"
NOTE = "What you add and write here is recorded."
KEPT = "Rows are only added: Start again and taking a note back leave them as they are. These are your own rows."
NOTHING = "Nothing is recorded for you yet."
CSV = "Download (CSV)"
EXCEL = "Download (Excel)"
CSV_PATH = "/api/record.csv"
EXCEL_PATH = "/api/record.xlsx"


def when_words(stamp: str) -> str:
    """A row's date and time as a person reads it: November 22, 2026 at 4:08 pm."""
    try:
        moment = datetime.fromisoformat(stamp)
    except ValueError:
        return stamp
    hour = moment.hour % 12 or 12
    return f"{moment.strftime('%B')} {moment.day}, {moment.year} at {hour}:{moment.minute:02d} {'am' if moment.hour < 12 else 'pm'}"


def file_name(user: dict, ending: str) -> str:
    """The download's name: plain letters only, with the person's id."""
    who = "".join(ch for ch in str(user.get("id") or "") if ch.isalnum() or ch in "-_") or "mine"
    return f"what-was-done-{who}.{ending}"


def count_line(mine: list[dict]) -> str:
    if not mine:
        return NOTHING
    last = mine[-1]
    return f"{len(mine)} {'row' if len(mine) == 1 else 'rows'}. The newest: {record.plain(last.get('Action') or '')}, {when_words(last.get('When') or '')}."


def box(user: dict) -> dict:
    mine = record.rows(user.get("id") or "")
    from dashboard.views import deck

    return {
        "label": LABEL,
        # the fold's name in one word, at the page's foot ("Record")
        "short": deck.words()["record"],
        "note": NOTE,
        "count": count_line(mine),
        "kept": KEPT,
        "csv": {"label": CSV, "href": CSV_PATH},
        "xlsx": {"label": EXCEL, "href": EXCEL_PATH},
        "problem": record.problem(),
    }
