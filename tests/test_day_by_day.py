"""Today, "What changed, day by day": the records that arrived about the account leader's own companies,
newest day first, each line opening the row it came from. No model, no judgement, no network."""

from __future__ import annotations

import csv
import html
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book, open_data, write_back
from dashboard.queries import day_by_day, pipeline_rows, reviews

LAST = "2026-11-11"
BASE = ["2025-05-12", "2025-11-11", "2026-05-12", LAST]
TITLE = "What changed, day by day"
MEETINGS = ["Company", "Activity", "When", "Received", "Subject", "Person", "Role"]


def _plain(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _card(at) -> str:
    """The card as the page holds it (HTML)."""
    return next(row.value for row in at.main.markdown if 'class="ch-card ch-days"' in row.value)


def _ids(owner: str, review: str = LAST) -> list[str]:
    conn = connect(book.current_db())
    try:
        return [row["account_id"] for row in pipeline_rows(conn, review) if row["owner"] == owner]
    finally:
        conn.close()


def _days(owner: str, review: str = LAST, **kwargs) -> list[dict]:
    conn = connect(book.current_db())
    try:
        return day_by_day(conn, _ids(owner, review), review, **kwargs)
    finally:
        conn.close()


def _add(name: str, header: list[str], rows: list[list[str]], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    open_data.open_folder(open_data.copy_folder(folder))


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with nothing added, before and after each test."""
    monkeypatch.setenv("CALDER_AI", "off")
    assert not open_data.list_runs() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    for run in open_data.list_runs():
        shutil.rmtree(run["root"])
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def test_records_are_listed_by_the_day_they_arrived_newest_day_first(desk):
    mine = set(_ids("Daniel Reyes"))
    assert len(mine) == 30
    days = _days("Daniel Reyes")
    # the newest seven days that have records, inside the thirty days before the review date
    assert [day["day"] for day in days] == ["2026-11-02", "2026-10-30", "2026-10-27", "2026-10-24", "2026-10-22", "2026-10-20", "2026-10-14"]
    first = (date.fromisoformat(LAST) - timedelta(days=30)).isoformat()
    for day in days:
        assert first < day["day"] <= LAST and day["records"]
        names = [item["account_name"] for item in day["records"]]
        assert names == sorted(names)  # by company name, never by importance
        for item in day["records"]:
            assert item["account_id"] in mine  # only his own companies
            assert item["arrived"] == day["day"] and item["happened"] <= day["day"]
            assert item["file"] and item["row"] and item["fields"]
    # a record the rules read is said in the rules' own sentence; a client message makes no signal and says none
    legal = next(item for item in days[5]["records"] if item["kind"] == "notes.csv")
    assert legal["account_name"] == "ABC Corp" and legal["said"] == ["Legal was reviewing the terms on 2026-10-20."] and legal["types"] == ["legal_review"]
    assert legal["reference"] == "NOTE-00025" and legal["row"] == 5 and legal["fields"]["company_name"] == "ABC Corp"
    reply = next(item for item in days[0]["records"] if item["account_name"] == "South Line Bank")
    assert reply["kind"] == "client_replies.csv" and reply["said"] == [] and reply["person"] == "Carlos Rossi"
    # fewer days, a shorter look back, an earlier review date, and nobody's companies
    assert [day["day"] for day in _days("Daniel Reyes", days_shown=2)] == ["2026-11-02", "2026-10-30"]
    assert [day["day"] for day in _days("Daniel Reyes", look_back_days=10)] == ["2026-11-02"]
    early = _days("Daniel Reyes", "2026-05-12")
    assert early and all(day["day"] <= "2026-05-12" for day in early)
    conn = connect(book.current_db())
    try:
        assert day_by_day(conn, [], LAST) == []
    finally:
        conn.close()
    # another account leader's card holds none of his companies
    theirs = {item["account_id"] for day in _days("Sofia Lindqvist") for item in day["records"]}
    assert theirs and not theirs & mine
    assert load_all()["today"]["day_by_day"] == {"days_shown": 7, "look_back_days": 30, "max_lines_per_day": 12}


def test_the_card_is_on_my_monday_and_each_line_opens_its_record(desk, app_as):
    at = app_as("daniel", timeout=120)
    card = _card(at)
    text = _plain(card)
    assert text.startswith(f"{TITLE} The last 7 days with records about your companies, as of November 11, 2026.")
    assert "A record is listed on the day it arrived. Open a line to see the row as it is in the file." in text
    # the newest day is open, the days before it are folded, and no day is called today when nothing arrived today
    assert card.count('<details class="ch-day"') == 7 and card.count('<details class="ch-day" open>') == 1
    assert card.index("November 2, 2026") < card.index("October 30, 2026") < card.index("October 20, 2026") and "Today," not in text
    assert "November 2, 2026 · 3 records about 3 companies" in text and "October 20, 2026 · 3 records about 1 company" in text
    # each line is the rules' own sentence with the date written out, and opens to the row of the file
    assert "<summary><b>ABC Corp</b> · Legal was reviewing the terms on October 20, 2026.</summary>" in card
    assert "notes.csv, row 5 (NOTE-00025)" in text and "client_replies.csv, row 102 (CR-00101)" in text
    assert "South Line Bank · A message from the client arrived, from Carlos Rossi, CFO." in text
    assert "I have passed the proposal to the committee." in text  # the row's own words, inside the opened line
    # it is below the list of what to do (first the steps, then what arrived), and nothing in it is a rule code,
    # a score or a model's words
    page = [row.value for row in at.main.markdown]
    assert next(i for i, value in enumerate(page) if 'class="ch-card ch-days"' in value) > max(i for i, value in enumerate(page) if 'class="ch-kind-h"' in value)
    for words in ("STG-", "CONF-", "attention points", "Read by AI", "AI-DRAFT", "Draft:", "probab", "forecast"):
        assert words not in text, words
    # only account leaders have the page; management reads every company elsewhere
    assert "Today" not in access.pages(access.find("anne")) and "Today" not in access.pages(access.find("hannah"))
    # another leader's card is their own
    other = _plain(_card(app_as("sofia", timeout=120)))
    assert "ABC Corp" not in other and "Ivenbrook Energy" in other


def test_each_day_with_added_records_is_a_day_of_its_own(desk, monkeypatch, tmp_path, app_as):
    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    _add("meetings.csv", MEETINGS, [["South Line Bank", "meeting_decider", "2026-11-13", "2026-11-13", "Committee follow-up", "Carlos Rossi", "CFO"]], tmp_path / "friday")
    info = book.rebuild()
    assert info["today"]["last"] == "2026-11-13"
    _add(
        "meetings.csv",
        MEETINGS,
        [
            ["South Line Bank", "meeting_decider", "2026-11-16", "2026-11-16", "Fee discussion", "Carlos Rossi", "CFO"],
            ["Nimblepath Software", "discovery_meeting", "2026-11-12", "2026-11-16", "Discovery meeting, logged late", "Grace Fischer", "CFO"],
        ],
        tmp_path / "monday",
    )
    info = book.rebuild()
    # everything loaded stays: the second file is built on top of the first, and both days are on the list
    assert info["today"]["last"] == "2026-11-16" and info["today"]["days"] == ["2026-11-13", "2026-11-16"]
    assert book.moved_line(info) == "Review date moved from November 11 to November 16, 2026 because of the records added."
    conn = connect(book.current_db())
    try:
        assert reviews(conn) == [*BASE, "2026-11-13", "2026-11-16"]
    finally:
        conn.close()
    days = _days("Daniel Reyes", "2026-11-16")
    assert [day["day"] for day in days][:3] == ["2026-11-16", "2026-11-13", "2026-11-02"]
    # a record is listed on the day it arrived, not the day it happened
    late = next(item for item in days[0]["records"] if item["account_name"] == "Nimblepath Software")
    assert late["happened"] == "2026-11-12" and late["arrived"] == "2026-11-16"
    # yesterday's answers are still there: on Friday's date the Monday records are not counted
    assert [day["day"] for day in _days("Daniel Reyes", "2026-11-13")][:2] == ["2026-11-13", "2026-11-02"]

    at = app_as("daniel", timeout=120)
    assert at.sidebar.selectbox[0].options[-2:] == ["November 13, 2026 (added records)", "November 16, 2026 (newest record)"]
    text = _plain(_card(at))
    assert "Today, November 16, 2026 · 2 records about 2 companies" in text and "November 13, 2026 · 1 record about 1 company" in text
    assert "South Line Bank · A meeting with a decision maker was held on November 16, 2026." in text
    assert "Nimblepath Software · A discovery meeting was held on November 12, 2026." in text
    assert "crm_activities.csv, row" in text  # the row in the one list's own file of meetings and calls
    whole = _plain(" ".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))
    assert "Since November 13, 2026: the companies whose stage is different now." in whole  # the day before on the list, not the demonstration's last date

    # taking Monday's file off again takes its day off: the list is built from what is left
    newest = max(open_data.list_runs(), key=lambda run: run["stamp"])
    open_data.delete_run(newest["root"])
    info = book.rebuild()
    assert info["today"]["last"] == "2026-11-13" and [day["day"] for day in _days("Daniel Reyes", "2026-11-13")][:2] == ["2026-11-13", "2026-11-02"]


def test_text_from_a_file_is_shown_as_text(desk, app_as):
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        row = next(item for item in pipeline_rows(conn, LAST) if item["account_name"] == "ABC Corp")
        write_back.save(conn, access.find("daniel"), row, dates, LAST, "Spoke with <b>Jordan</b> Hale <script>x()</script>.", LAST)
    finally:
        conn.close()
    try:
        card = _card(app_as("daniel", timeout=120))
        assert "&lt;b&gt;Jordan&lt;/b&gt;" in card and "<b>Jordan</b>" not in card and "<script>" not in card
        text = _plain(card)
        assert "Today, November 11, 2026 · 1 record about 1 company" in text
        assert "ABC Corp · A note was written at the firm. The rules count no step from it" in text
    finally:
        if write_back.root().exists():
            shutil.rmtree(write_back.root())
