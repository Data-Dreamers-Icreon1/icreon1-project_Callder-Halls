"""Fixes of December 1, 2026, on look B: "1 company" on Marketing, no dot left hanging at the end of a line of names on
the handover page, four actions that stand two by two where four do not fit, and Write back putting the focus in its
note box when it opens (the keyboard walk cost 24 presses for Write back instead of 17)."""

from __future__ import annotations

import re
from pathlib import Path

from calder_abm.db import connect
from dashboard import book

WEB = Path(__file__).resolve().parent.parent / "web" / "src"


def test_a_count_of_one_says_company(built):
    """The windows on Marketing said "1 companies first reached Discovery". Every sentence the measures write says
    "1 company" for one, on every review date."""
    conn = connect(book.current_db())
    try:
        lines = [row[0] for row in conn.execute("SELECT value_text || ' ' || detail FROM marketing_measures")]
    finally:
        conn.close()
    assert lines
    assert not [line for line in lines if re.search(r"(^|[^0-9,.])1 companies\b", line)]


def test_the_handover_names_carry_their_dot_before_them():
    """A dot after each name hung at the end of a line when the next name wrapped. Each name now carries the dot before
    it, and the list is cut one slot to the left, so the first name of every line shows none."""
    css = (WEB / "pages" / "handover" / "handover.css").read_text(encoding="utf-8")
    assert ".handover-names li:not(:last-child)::after" not in css
    assert ".handover-names li::before" in css and "clip-path: inset(" in css and "--dot-slot" in css


def test_four_actions_stand_two_by_two_where_four_do_not_fit():
    """The Forecast made four actions; at 1280 by 720 it stood alone on a second row. Measured on the row itself."""
    css = (WEB / "styles" / "components.css").read_text(encoding="utf-8")
    assert "container-type: inline-size" in css[css.index(".acts {") : css.index("}", css.index(".acts {"))]
    assert "@container (max-width: 879px) { .step-card-acts .acts .btn { flex-basis: calc(50% - var(--s3)); } }" in css


def test_write_back_puts_the_focus_in_its_note_box():
    """Opened, Write back's part takes no heading focus; the page puts the focus in the note box once it is shown."""
    page = (WEB / "Account.tsx").read_text(encoding="utf-8")
    assert 'focus={open === "write" ? "none" : "heading"}' in page
    assert "noteBox.current?.focus({ preventScroll: true })" in page


def test_the_days_quiet_carry_their_unit(built):
    """Prithvi, December 1, 2026: "it is saying 2, not 2d like 2 days". A company's line on Today and on Pipeline shows
    "3d"; a screen reader hears "3 days quiet". The words are Python's (config/today.yaml, quiet_short)."""
    from dashboard import access
    from dashboard.views import deck, monday

    assert (deck.quiet_short(3), deck.quiet_short(1), deck.quiet_short(None)) == ("3d", "1d", "")
    conn = connect(book.current_db())
    try:
        page = monday.page(conn, access.find("daniel"))
    finally:
        conn.close()
    week = page["weeks"][-1]
    shown = [company for company in week["companies"] if company.get("quiet") is not None]
    assert shown and all(company["quiet_short"] == f"{company['quiet']}d" for company in shown)
    line = (WEB / "ui" / "LineRow.tsx").read_text(encoding="utf-8")
    assert '<span aria-hidden="true">{company.quiet_short || company.quiet}</span>' in line
    table = (WEB / "pages" / "pipeline" / "index.tsx").read_text(encoding="utf-8")
    assert '<span aria-hidden="true">{row.quiet_short || row.quiet_days}</span>' in table
