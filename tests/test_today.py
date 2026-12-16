"""The tool's "today" follows the data: when an added record is dated after the demonstration's last review
date, the one account list gets one more review date, the day of the newest record that was added, and
never a day later than the date on this computer. No network, and no model."""

from __future__ import annotations

import html
import os
import re
import shutil
import sqlite3
from pathlib import Path

import pytest
import yaml

from calder_abm.config_loader import load_all
from calder_abm.db import build_reviews, connect
from calder_abm.paths import CONFIG, PROJECT
from dashboard import access, book, open_data, write_back
from dashboard.queries import pipeline_rows, reviews

LAST = "2026-11-11"  # the demonstration's last review date
MOVED = "2026-11-17"  # the newest record in the practice workbook
BASE = ["2025-05-12", "2025-11-11", "2026-05-12", LAST]
WORKBOOK = PROJECT / "practice" / "fresh" / "November CRM export.xlsx"
DECISIONS = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
ACTIONS = "account_id, review_date, action_id, title, who, channel, reason"
MOVED_LINE = "Review date moved from November 11 to November 17, 2026 because of the records added."


def _rows(db: Path, sql: str) -> set:
    conn = sqlite3.connect(db)
    try:
        return set(conn.execute(sql).fetchall())
    finally:
        conn.close()


def _decisions(db: Path) -> set:
    return _rows(db, f"SELECT {DECISIONS} FROM account_assessments") | {("action",) + row for row in _rows(db, f"SELECT {ACTIONS} FROM recommendations")}


def _day(row: tuple) -> str:
    return row[2] if row[0] == "action" else row[1]


def _who(row: tuple) -> str:
    return row[1] if row[0] == "action" else row[0]


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))


def _mine(owner: str, review: str) -> list[dict]:
    conn = connect(book.current_db())
    try:
        return [row for row in pipeline_rows(conn, review) if row["owner"] == owner]
    finally:
        conn.close()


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


def _add_workbook() -> dict:
    inbox = open_data.save_uploads([(WORKBOOK.name, WORKBOOK.read_bytes())])
    open_data.open_folder(inbox)
    return book.rebuild()


# ----------------------------------------------------------------------------- which dates are built


def test_the_dates_follow_the_newest_added_record_and_never_pass_the_date_on_the_computer(monkeypatch):
    cfg = load_all()
    on_file = yaml.safe_load((CONFIG / "today.yaml").read_text(encoding="utf-8"))
    # the settings on file: dates follow added records, and the demonstration's practice files count up to November 20, 2026
    assert on_file["follow_added_files"] is True and on_file["accept_until"] == "2026-12-14"
    assert cfg["today"] == on_file and os.environ["CALDER_ACCEPT_UNTIL"] == ""  # the tests switch the days ahead off
    assert list(cfg["scenario"]["review_dates"]) == BASE
    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    assert book.clock() == "2026-12-01" and book.latest_day() == "2026-12-01"
    # nothing added, or only records the demonstration's dates already cover: the demonstration's own dates
    assert book.review_dates(BASE, [])[0] == BASE
    dates, said = book.review_dates(BASE, ["2026-10-31", LAST])
    assert dates == BASE and not said["moved"] and said["last"] == LAST and said["held"] == 0
    # a later record: one more date, the record's day. The four dates before it stay.
    dates, said = book.review_dates(BASE, ["2026-11-03", MOVED, MOVED])
    assert dates == [*BASE, MOVED] and said["moved"] and said["demo_last"] == LAST and said["last"] == MOVED and said["held"] == 0
    # records on several later days: each day is a date of its own, and the last is the newest record's day
    dates, said = book.review_dates(BASE, ["2026-11-03", "2026-11-13", MOVED, "2026-11-13"])
    assert dates == [*BASE, "2026-11-13", MOVED] and said["last"] == MOVED and said["held"] == 0
    # only the newest days_kept of those days are built (config/today.yaml); the demonstration's dates always are
    assert cfg["today"]["days_kept"] == 7
    many = [f"2026-11-{day}" for day in range(12, 22)]
    assert book.review_dates(BASE, many)[0] == [*BASE, *many[-7:]]
    # a record dated after the date on the computer is not followed: it waits, and it is counted as waiting
    dates, said = book.review_dates(BASE, ["2026-11-13", "2026-12-06", "2062-01-01"])
    assert dates == [*BASE, "2026-11-13"] and said["held"] == 2 and said["next_held"] == "2026-12-06"
    monkeypatch.setenv("CALDER_TODAY", LAST)
    dates, said = book.review_dates(BASE, [MOVED])
    assert dates == BASE and not said["moved"] and said["held"] == 1
    # accept_until in config/today.yaml lets a day count before it has come (the demonstration's practice files)
    monkeypatch.setenv("CALDER_ACCEPT_UNTIL", "2026-11-21")
    assert book.latest_day() == "2026-11-21" and book.review_dates(BASE, [MOVED, "2026-11-22"])[0] == [*BASE, MOVED]
    monkeypatch.setenv("CALDER_TODAY", "2026-11-26")  # and once the computer's date is later, that date is the limit
    assert book.latest_day() == "2026-11-26"
    # switched off, nothing follows
    monkeypatch.setitem(cfg["today"], "follow_added_files", False)
    dates, said = book.review_dates(BASE, [MOVED])
    assert dates == BASE and said["held"] == 1


def test_a_record_counts_from_the_day_it_has_happened_and_arrived():
    assert book.count_day("2026-11-13", "2026-11-16") == "2026-11-16"
    assert book.count_day("2026-11-13T09:30:00", "") == "2026-11-13"
    assert book.count_day("", "2026-11-16") == "" and book.count_day("17/11/2026", "") == ""


def test_the_sentence_names_both_dates():
    said = {"today": {"moved": True, "demo_last": LAST, "last": MOVED, "held": 0}}
    assert book.moved_line(said) == MOVED_LINE and book.held_line(said) == ""
    assert book.moved_line({"today": {"moved": True, "demo_last": "2026-12-30", "last": "2027-01-04"}}) == (
        "Review date moved from December 30, 2026 to January 4, 2027 because of the records added."
    )
    assert book.moved_line({}) == "" and book.moved_line({"today": {"moved": False, "demo_last": LAST, "last": LAST}}) == ""
    waiting = book.held_line({"today": {"moved": False, "demo_last": LAST, "last": LAST, "held": 2}})
    assert waiting.startswith("2 added records are dated after November 11, 2026, the review date.") and "stored and not counted" in waiting


# ----------------------------------------------------------------------------- the list


def test_the_practice_workbook_moves_the_review_date_and_its_later_record_counts(desk, monkeypatch, app_as):
    demo = desk / "calder_abm.db"
    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    info = _add_workbook()
    db = book.book_db()
    assert book.current_db() == db
    assert info["today"] == {"demo_last": LAST, "last": MOVED, "moved": True, "latest_day": "2026-12-01", "held": 0, "next_held": "", "added": [MOVED], "days": [MOVED], "since": LAST, "made": [MOVED], "dropped": []}
    assert book.moved_line(info) == MOVED_LINE and MOVED_LINE in book.report_text(info)
    conn = connect(db)
    try:
        assert reviews(conn) == [*BASE, MOVED] and build_reviews(conn) == [*BASE, MOVED]
        names = {row["account_id"]: row["account_name"] for row in conn.execute("SELECT account_id, account_name FROM accounts")}
    finally:
        conn.close()
    conn = connect(demo)
    try:
        assert reviews(conn) == BASE and build_reviews(conn) == BASE  # the demonstration is never built for another date
    finally:
        conn.close()

    # on the demonstration's four dates, every company the workbook does not name keeps every decision
    named = set(info["fresh"])
    old = {row for row in _decisions(db) if _day(row) <= LAST and _who(row) not in named}
    assert old == {row for row in _decisions(demo) if _who(row) not in named}
    # the record dated November 17 is counted on the new date, and nothing is left waiting
    mine = _mine("Daniel Reyes", MOVED)
    before = book.before_files(MOVED)
    assert book.before_date(MOVED) == LAST and book.before_date(LAST) == LAST and book.before_date("2026-05-12") == "2026-05-12"
    items = {item["row"]["account_name"]: item for item in book.fresh_for(info, mine, MOVED, before)}
    glen = items["Golden Glen Clinics"]
    assert glen["counted"] == [{"kind": "crm_activities.csv", "n": 1, "newest": MOVED}] and glen["later"] == 0
    assert glen["before"]["label"] == "Proposal" and glen["row"]["label"] == "Proposal"
    # time passed for every company: one of Daniel's got no record and is different all the same
    alone = book.time_alone(info, mine, before)
    assert [(item["row"]["account_name"], item["before"]["label"], item["row"]["label"]) for item in alone] == [("Hart & Voss Logistics", "Discovery", "Stalled")]
    assert "stage" in alone[0]["changed"] and not book.time_alone({"today": {"moved": False}}, mine, before)
    everyone = connect(db)
    try:
        now = {row["account_id"]: row for row in pipeline_rows(everyone, MOVED)}
        then = {row["account_id"]: row for row in pipeline_rows(everyone, LAST)}
    finally:
        everyone.close()
    moved_by_time = sorted(names[key] for key in now if key not in named and now[key]["stage"] != then[key]["stage"])
    assert moved_by_time == ["Hart & Voss Logistics"]  # six days on, one company of 123 changes stage with no new record

    # the pages say it
    at = app_as("daniel", timeout=120)
    assert html.unescape(next(iter(at.sidebar.caption)).value) == MOVED_LINE
    assert at.sidebar.selectbox[0].value == MOVED and at.sidebar.selectbox[0].options[-1] == "November 17, 2026 (newest record)"
    page = " ".join(_text(at).split())
    plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
    assert "Your briefing as of November 17, 2026." in plain and MOVED_LINE in plain
    assert "They reach 4 of your companies, and 3 of them are different from before." in plain
    assert "Each line compares the company now, as of November 17, 2026, with the list before any file was added, as of November 11, 2026." in plain
    assert "The review date moved, so time passed for every company: 1 more company is different with no new record (Hart & Voss Logistics)." in plain
    assert "1 new record: a meeting or call dated November 17, 2026. Nothing changed: it is still at Proposal" in plain
    assert "stored and not counted" not in plain
    assert "Since November 11, 2026: the companies whose stage is different now." in plain and "Hart & Voss Logistics went quiet: it was Discovery and is now Stalled." in plain
    assert "the tool read 1 new record about your companies: 1 meeting or call." in plain
    # the offline page of the list is built for the new date too
    assert MOVED in book.page_path().read_text(encoding="utf-8")

    # taking the files off the list takes the date back
    for run in open_data.list_runs():
        open_data.delete_run(run["root"])
    assert book.rebuild() is None and book.current_db() == demo
    at = app_as("daniel", timeout=120)
    assert at.sidebar.selectbox[0].value == LAST and MOVED_LINE not in " ".join(html.unescape(note.value) for note in at.sidebar.caption)


def test_a_record_dated_after_the_date_on_the_computer_waits_for_its_day(desk, monkeypatch):
    monkeypatch.setenv("CALDER_TODAY", "2026-11-13")
    info = _add_workbook()
    assert info["today"]["last"] == LAST and not info["today"]["moved"] and info["today"]["held"] == 1 and info["today"]["next_held"] == MOVED
    assert book.moved_line(info) == "" and book.held_line(info).startswith("1 added record is dated after November 11, 2026, the review date.")
    assert book.held_line(info) in book.report_text(info)
    conn = connect(book.book_db())
    try:
        assert reviews(conn) == BASE
    finally:
        conn.close()
    assert book.ensure() is False  # nothing is due
    # its day comes: the list is built again on the next start, and the record counts
    monkeypatch.setenv("CALDER_TODAY", MOVED)
    assert book.ensure() is True
    assert book.manifest()["today"]["last"] == MOVED and book.manifest()["today"]["held"] == 0 and book.ensure() is False
    # the same with the date on the computer still early, and the day allowed in config/today.yaml
    monkeypatch.setenv("CALDER_TODAY", "2026-11-13")
    assert book.ensure() is True and book.manifest()["today"]["last"] == LAST
    monkeypatch.setenv("CALDER_ACCEPT_UNTIL", "2026-11-21")
    assert book.ensure() is True and book.manifest()["today"]["last"] == MOVED


def test_a_list_built_before_dates_followed_the_data_is_built_again(desk, monkeypatch):
    import json

    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    _add_workbook()
    path = book.book_dir() / "out" / "manifest.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    old.pop("today")
    path.write_text(json.dumps(old), encoding="utf-8")
    assert book.ensure() is True and book.manifest()["today"]["last"] == MOVED


def test_the_ai_steps_take_the_last_date_from_the_build(desk, monkeypatch):
    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    inbox = open_data.save_uploads([(WORKBOOK.name, WORKBOOK.read_bytes())])
    open_data.open_folder(inbox)
    book.rebuild(ai="saved")  # saved answers only: no call is made
    # the next-step drafts are written for the last review date of this list, which is the day that moved
    assert {row[0] for row in _rows(book.book_db(), "SELECT DISTINCT review_date FROM ai_drafts")} == {MOVED}


def test_a_note_can_be_dated_up_to_the_review_date_that_moved(desk, monkeypatch):
    monkeypatch.setenv("CALDER_TODAY", "2026-12-01")
    _add_workbook()
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        row = next(item for item in pipeline_rows(conn, MOVED) if item["account_name"] == "ABC Corp")
        assert write_back.window(dates, MOVED) == ("2026-11-12", MOVED) and write_back.window(dates, LAST) is None
        with pytest.raises(write_back.WriteBackError):
            write_back.save(conn, access.find("daniel"), row, dates, MOVED, "Spoke with Jordan Hale.", "2026-11-18")
        saved = write_back.save(conn, access.find("daniel"), row, dates, MOVED, "Spoke with Jordan Hale.", "2026-11-16", "They gave a verbal yes")
    finally:
        conn.close()
    try:
        assert saved["review"] == MOVED and book.manifest()["today"]["last"] == MOVED
        abc = next(item for item in _mine("Daniel Reyes", MOVED) if item["account_name"] == "ABC Corp")
        assert abc["label"] == "Verbal win"
        # the files leave the list and the note stays: its day is then the newest record, so it still counts
        for run in open_data.list_runs():
            if run["label"] != write_back.label():
                open_data.delete_run(run["root"])
        info = book.rebuild()
        assert info["today"]["last"] == "2026-11-16" and info["today"]["moved"]
        abc = next(item for item in _mine("Daniel Reyes", "2026-11-16") if item["account_name"] == "ABC Corp")
        assert abc["label"] == "Verbal win"
    finally:
        if write_back.root().exists():
            shutil.rmtree(write_back.root())
