"""The five weekly files in "Data packages": one Monday's export each, added one after the other.
Everything loaded stays, each week is built on top of the weeks before, and a wrong file can be taken off again.
No model, no network."""

from __future__ import annotations

import datetime as dt
import html
import importlib.util
import itertools
import re
import shutil
import sqlite3
from pathlib import Path

import pytest
from openpyxl import load_workbook

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, book, open_data
from dashboard.queries import pipeline_rows, reviews

LAST = "2026-11-11"
BASE = ["2025-05-12", "2025-11-11", "2026-05-12", LAST]
DAILY = PROJECT / "Data packages"
DAYS = ["2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]  # the Monday each week's export is made
DECISIONS = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
ACTIONS = "account_id, review_date, action_id, title, who, channel, reason"


def _script():
    spec = importlib.util.spec_from_file_location("make_packages", PROJECT / "practice" / "make_packages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _files() -> list[Path]:
    return sorted(DAILY.glob("*.xlsx"))


def _decisions(db: Path) -> set:
    conn = sqlite3.connect(db)
    try:
        return set(conn.execute(f"SELECT {DECISIONS} FROM account_assessments").fetchall()) | {("action",) + row for row in conn.execute(f"SELECT {ACTIONS} FROM recommendations")}
    finally:
        conn.close()


def _day(row: tuple) -> str:
    return row[2] if row[0] == "action" else row[1]


def _add(path: Path, by: str = "Daniel Reyes") -> dict:
    inbox = open_data.save_uploads([(path.name, path.read_bytes())], by=by)
    result = open_data.open_folder(inbox, ai=False)
    return {"coverage": result["coverage"], "info": book.rebuild(), "root": inbox.parent}


def _mine(review: str, owner: str = "Daniel Reyes") -> dict[str, dict]:
    conn = connect(book.current_db())
    try:
        return {row["account_name"]: row for row in pipeline_rows(conn, review) if row["owner"] == owner}
    finally:
        conn.close()


def _plain(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with nothing added, on a computer whose date is before the files' days."""
    monkeypatch.setenv("CALDER_AI", "off")
    monkeypatch.setenv("CALDER_TODAY", "2026-11-14")
    monkeypatch.delenv("CALDER_ACCEPT_UNTIL")  # the setting on file lets the weekly files count: accept_until 2026-12-14
    assert not open_data.list_runs() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    for run in open_data.list_runs():
        shutil.rmtree(run["root"])
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def test_the_weekly_workbooks_hold_what_their_script_says():
    script = _script()
    assert [path.name for path in _files()] == list(script.WEEKS) == [f"{day} Week {number}.xlsx" for number, day in enumerate(DAYS, start=1)]
    assert all(dt.date.fromisoformat(day).weekday() == 0 for day in DAYS)  # each export is made on a Monday, a week apart
    assert [(dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days for a, b in itertools.pairwise(DAYS)] == [7, 7, 7, 7]
    for path in _files():
        book_ = load_workbook(path)
        want = script.WEEKS[path.name]
        assert book_.sheetnames == list(want)
        day = dt.date.fromisoformat(path.name[:10])
        for title, rows in want.items():
            got = [[cell.date() if isinstance(cell, dt.datetime) else cell for cell in row] for row in book_[title].iter_rows(values_only=True)]
            assert got == rows, (path.name, title)
            # a week's file holds the week before its Monday: every record happened in those seven days,
            # and every record was logged or received on the Monday itself, which is the day it starts to count
            dates = [[cell for cell in row if isinstance(cell, dt.date)] for row in rows[1:]]
            assert all(len(pair) == 2 and pair[1] == day and day - dt.timedelta(days=6) <= pair[0] <= day for pair in dates), (path.name, title)


def test_each_week_is_built_on_top_of_the_weeks_before(desk):
    demo = _decisions(desk / "calder_abm.db")
    mine_before = _mine(LAST)
    moved = {}
    seen = demo
    for index, path in enumerate(_files()):
        day = DAYS[index]
        added = _add(path)
        cov = added["coverage"]
        # every sheet is read and every row is used: nothing in these files is refused or left out
        assert cov["files_refused"] == 0 and cov["rows_not_used"] == 0 and cov["files_read"] == 3, path.name
        today = added["info"]["today"]
        assert today["last"] == day and today["held"] == 0 and today["days"] == DAYS[: index + 1]
        conn = connect(book.current_db())
        try:
            assert reviews(conn) == [*BASE, *DAYS[: index + 1]]
        finally:
            conn.close()
        now = _decisions(book.book_db())
        # everything loaded stays: every answer on every earlier date is exactly what it was before this file
        assert {row for row in now if _day(row) < day} == seen, path.name
        seen = now
        after = _mine(day)
        moved[day] = {name: (mine_before[name]["label"], row["label"]) for name, row in after.items() if mine_before[name]["label"] != row["label"]}
        mine_before = after
    # the demonstration's own dates never change, whatever is added
    assert {row for row in seen if _day(row) <= LAST} == demo
    # the planted five weeks, as the rules read them. In Week 5 Golden Glen Clinics goes quiet: its last
    # real step is 45 days old by then, and a client message is not a step
    assert moved == {
        "2026-11-16": {"Hart & Voss Logistics": ("Discovery", "Stalled"), "Nimblepath Software": ("Qualified", "Discovery")},
        "2026-11-23": {"South Line Bank": ("Discovery", "Proposal")},
        "2026-11-30": {"ABC Corp": ("Proposal", "Verbal win"), "Drumlin Foods": ("Stalled", "Discovery")},
        "2026-12-07": {"Hart & Voss Logistics": ("Stalled", "Discovery")},
        "2026-12-14": {"ABC Corp": ("Verbal win", "Signed"), "Golden Glen Clinics": ("Proposal", "Stalled")},
    }
    friday = _mine("2026-12-14")
    assert friday["ABC Corp"]["attention"] == "Won" and friday["Blue Gate Retail"]["attention"] == "Push"
    # Hart & Voss Logistics got no record in Week 1: it went quiet because time passed, and the list says so
    info = book.manifest()
    assert "Hart & Voss Logistics" not in {row["account_name"] for row in _mine("2026-11-16").values() if row["account_id"] in info["fresh"] and any(item["occurred_at"] <= "2026-11-16" for item in info["fresh"][row["account_id"]])}
    # no other account leader's company is in the files, so nobody else's answers move because of a record
    named = set(info["fresh"])
    conn = connect(book.current_db())
    try:
        owners = {row["owner"] for row in pipeline_rows(conn, "2026-12-14") if row["account_id"] in named}
    finally:
        conn.close()
    assert owners == {"Daniel Reyes"}
    # the client messages reach their companies on the one list, so no row is left without a company
    assert not book.added_issues().get("UNMATCHED")


def test_a_wrong_file_is_taken_off_and_the_list_is_built_from_what_is_left(desk):
    monday, tuesday, wednesday = _files()[:3]
    _add(monday)
    wrong = _add(tuesday)
    _add(wednesday)
    before = book.snapshot()
    assert before["last"] == "2026-11-30"
    with_all = _decisions(book.book_db())
    # Week 2's file was the wrong one: it leaves, and Week 1 and Week 3 stay
    open_data.delete_run(wrong["root"])
    info = book.rebuild()
    after = book.snapshot()
    assert info["today"]["days"] == ["2026-11-16", "2026-11-30"] and after["last"] == "2026-11-30"
    assert [item["label"] for item in info["sets"]] == ["2026-11-16 Week 1.xlsx", "2026-11-30 Week 3.xlsx"]
    back = book.went_back(before, after)
    assert back["last_was"] == back["last_now"] == "2026-11-30" and back["gone"] == []
    assert [(item["name"], item["was"], item["now"]) for item in back["changed"]] == [("South Line Bank", "Proposal", "Discovery")]
    # nothing else moved: Week 1's answers are what they were, and the demonstration files were never touched
    assert {row for row in _decisions(book.book_db()) if _day(row) <= "2026-11-16"} == {row for row in with_all if _day(row) <= "2026-11-16"}
    # taking the newest file off takes the review date back with it
    newest = max(open_data.list_runs(), key=lambda run: run["stamp"])
    assert newest["label"] == "2026-11-30 Week 3.xlsx"
    open_data.delete_run(newest["root"])
    book.rebuild()
    back = book.went_back(after, book.snapshot())
    assert (back["last_was"], back["last_now"]) == ("2026-11-30", "2026-11-16")
    changed = {item["name"] for item in back["changed"]}
    assert {"ABC Corp", "Drumlin Foods"} <= changed
    # two weeks went back with the file, so time went back for every company: the ones that had changed
    # in those two weeks with no record of their own are as they were on November 16 again
    assert changed - {"ABC Corp", "Drumlin Foods"} == {"South Bay Energy", "Golden Peak Health", "South Park Foods", "Golden Field Systems", "Marrow Street Holdings"}
    # and with the last one gone the list is the demonstration alone again
    for run in open_data.list_runs():
        open_data.delete_run(run["root"])
    assert book.rebuild() is None and book.current_db() == desk / "calder_abm.db"


def test_a_file_that_cannot_be_read_is_refused_and_nothing_from_it_is_stored(desk):
    before = _decisions(desk / "calder_abm.db")
    for name, data in (("2026-11-16 Week 1.xlsx", b"this is not a workbook"), ("monday.csv", b"foo,bar\n1,2\n"), ("monday.pdf", b"%PDF-1.4")):
        inbox = open_data.save_uploads([(name, data)], by="Daniel Reyes")
        with pytest.raises(open_data.OpenDataError):
            open_data.open_folder(inbox, ai=False)
        assert open_data.discard_unbuilt(inbox) and not inbox.parent.exists()  # as the page does when a file builds nothing
    assert not open_data.list_runs() and book.rebuild() is None
    assert book.current_db() == desk / "calder_abm.db" and _decisions(desk / "calder_abm.db") == before


def test_an_account_leader_adds_the_file_and_the_data_admin_takes_it_off(desk, app_as):
    # who may add: account leaders from their first page, the data admin on Open data; nobody else
    assert [user["id"] for user in access.users() if access.can_add(user)] == ["maya", "daniel", "sofia", "tom"]
    assert "Open data" in access.pages(access.find("sam")) and "Open data" not in access.pages(access.find("daniel"))
    for user_id, has in (("daniel", True), ("anne", False), ("hannah", False), ("sam", False)):
        at = app_as(user_id, timeout=120)
        assert bool(at.sidebar.get("file_uploader")) is has, user_id
        assert [button.label for button in at.sidebar.button if button.label == "Add to the account list"] == (["Add to the account list"] if has else []), user_id
    monday, tuesday = _files()[:2]
    _add(monday)
    _add(tuesday)
    # Open data says who added each file and when, and what it holds
    at = app_as("sam", timeout=120)
    page = _plain(" ".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))
    assert "Everything that was added stays on the list, each in a data set of its own." in page
    assert "by Daniel Reyes · 4 rows on the list · records for ABC Corp, Blue Gate Retail, Silver Gate Retail and South Line Bank" in page
    assert "by Daniel Reyes · 5 rows on the list · records for ABC Corp, Golden Glen Clinics, Nimblepath Software and South Line Bank" in page
    assert [button.label for button in at.main.button if button.label in ("Delete", "Take every added file off the list")] == ["Delete", "Delete", "Take every added file off the list"]
    # he takes Week 2's file off (it asks first), and the page says what went back
    next(button for button in at.main.button if button.label == "Delete").click().run()
    assert "Delete '2026-11-23 Week 2.xlsx'?" in " ".join(item.value for item in at.main.warning)
    next(button for button in at.main.button if button.label == "Yes, delete it").click().run()
    assert not at.exception and not at.error
    card = _plain(next(row.value for row in at.main.markdown if "What went back" in row.value))
    assert "'2026-11-23 Week 2.xlsx' was taken off the list, and the list was built again from what is left." in card
    assert "The review date went back from November 23 to November 16, 2026." in card
    assert "1 company is different now:" in card and "South Line Bank : was Proposal, now Discovery." in card
    assert [run["label"] for run in open_data.list_runs()] == ["2026-11-16 Week 1.xlsx"] and book.manifest()["today"]["last"] == "2026-11-16"
    # the account leader's page follows
    text = _plain(" ".join(row.value for row in app_as("daniel", timeout=120).main.markdown))
    assert "Your briefing as of November 16, 2026." in text and "November 23, 2026" not in text


def test_the_explainer_is_in_plain_words_and_says_nothing_about_how_it_was_built():
    text = (PROJECT / "docs" / "explaining-the-prototype.md").read_text(encoding="utf-8")
    # for a teammate or an outsider: no tool names, no model names, nothing about who built what
    for word in ("Anthropic", "OpenAI", "Gemini", "gemini", "prompt", "pull request", "branch"):
        assert word not in text, word
    # the facts it gives are the tool's own
    cfg = load_all()
    assert cfg["scenario"]["review_dates"][-1] == LAST and "The demonstration ends on November 11, 2026." in text
    assert "76 of 76" in text and "123 companies" in text and "30 for each account leader" in text
    assert f'the tag "{cfg["ask"]["words"]["tag"]}"' in text and cfg["ask"]["words"]["tag"] == "Draft"
    # one user is shown: Daniel is named, and nobody else who can sign in
    assert "Daniel Reyes" in text and not [user["name"] for user in access.users() if user["id"] != "daniel" and user["name"] in text]
    # one user is shown, and only his passcode is written here
    assert f"`{access.find('daniel')['passcode']}`" in text and not [user["id"] for user in access.users() if user["id"] != "daniel" and user["passcode"] in text]
    assert "**Start again**" in text and "**Take every added file off the list**" in text and "`Data packages`" in text and "practice/daily" not in text
    for word in load_all()["today"]["my_monday"]["headings"].values():
        assert f"**{word}**" in text, word
    # what it does not do is said plainly
    for words in ("No forecast and no win probability", "No live connection", "No real security", "Tone is a reading, not evidence", "synthetic"):
        assert words in text, words
    # the week in its table is the week the files make (tested above)
    for line in ("Nimblepath Software moves to Discovery", "South Line Bank moves to Proposal", "ABC Corp moves to Verbal win", "ABC Corp is Signed", "Hart & Voss Logistics is back at Discovery"):
        assert line in text, line
