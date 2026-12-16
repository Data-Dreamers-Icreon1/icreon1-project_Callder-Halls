"""December 5, 2026, Prithvi: "Too much text, please remove it" (Today, a company's page, every page). What explains
stands behind an ⓘ or is said to a screen reader only; nothing the rules decide is touched, and every word is still
Python's. Also: the change chip on Today names the stages short, so it no longer runs into the next step."""

from __future__ import annotations

from pathlib import Path

from calder_abm.db import connect
from dashboard import access, book
from dashboard.views import account, contact, frame, monday

WEB = Path(__file__).resolve().parent.parent / "web" / "src"


def test_today_says_less_and_its_change_chip_is_short(built):
    conn = connect(book.current_db())
    try:
        page = monday.page(conn, access.find("daniel"))
    finally:
        conn.close()
    week = page["weeks"][-1] if "weeks" in page else page
    hold = week["hold"]
    assert hold["summary"] == f"{hold['heading']}: {hold['short']}" and hold["short"].endswith("nothing this week")
    moved = [company["move"] for company in week["companies"] if company.get("move")]
    assert moved
    for move in moved:
        assert " — " not in move["from_short"] + move["to_short"] and move["from"] and move["to"]
    source = (WEB / "Monday.tsx").read_text(encoding="utf-8")
    # the briefing sentence stays: it is the page's one heading, a line of the demo script, and what the browser
    # checks know the page by
    assert '<h1 className="today-sentence">{title}</h1>' in source
    assert "week.hold.short ?? week.hold.summary" in source
    add = (WEB / "AddData.tsx").read_text(encoding="utf-8")
    assert 'className="today-package-label unseen"' in add and 'className="today-add-formats unseen"' in add


def test_a_companys_page_draws_the_role_once_and_short_words_on_its_two_buttons(built):
    assert account.role_shown("Jordan Hale, General Counsel", "General Counsel") == ""
    assert account.role_shown("Leah Meyer", "CFO") == "CFO" and account.role_shown("Not named", "") == ""
    said = contact.words()
    assert (said["email_short"], said["invite_short"]) == ("Email", "Invite")
    conn = connect(book.current_db())
    try:
        user = access.find("daniel")
        review = account.reviews(conn)[-1]
        row = next(item for item in account.rows_for(conn, user, review) if item["account_name"] == "ABC Corp")
        part = contact.part(conn, row, review, user, review)
    finally:
        conn.close()
    assert part["contact"]["button"]["short"] == "Email" and part["contact"]["button"]["label"] == "Email Jordan Hale"
    assert part["contact"]["invite"]["short"] == "Invite" and part["contact"]["invite"]["label"].startswith("Invite Jordan Hale")
    drawn = (WEB / "ui" / "EmailDraft.tsx").read_text(encoding="utf-8")
    # the whole name stays the button's name
    assert "aria-label={contact.button.label}" in drawn and "aria-label={contact.invite.label}" in drawn


def test_explanations_stand_behind_an_i_in_pythons_words():
    assert frame.WORDS["about_this"] == "About this"
    ask = (WEB / "Ask.tsx").read_text(encoding="utf-8")
    assert "<InfoTip label={about || words.intro}" in ask and "{withAi(words.intro)}" in ask and "{words.saved_only}" in ask
    write = (WEB / "Account.tsx").read_text(encoding="utf-8")
    assert "<InfoTip label={frame?.about_this || form.about}" in write
    notes = (WEB / "ui" / "MyNotes.tsx").read_text(encoding="utf-8")
    assert "<InfoTip label={box.private}" in notes and 'className="my-notes-line unseen">{box.empty}' in notes
    handover = (WEB / "pages" / "handover" / "index.tsx").read_text(encoding="utf-8")
    assert '<details className="fold fold-bar handover-way-fold">' in handover
