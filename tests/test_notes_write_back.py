"""Finding D5 through Write back: a note that states nothing moves no company, typed or spoken, and the page says why.

The data tester typed these on November 28, 2026, and each took its company to Verbal win: "We are far from a
verbal yes." on Bramble Payments, "Still waiting for a verbal yes." on Nimblepath Software, and five more on Silver
Gate Retail. The reader's own table is tests/test_notes_reader_cases.py; this file checks the whole way: the note
is saved, the list is built again by the same rules, and nothing about the company differs. No network, no model.
"""

from __future__ import annotations

import shutil

import pytest

from calder_abm.db import connect
from dashboard import access, book, write_back
from dashboard.queries import pipeline_rows, reviews

LAST = "2026-11-11"
DOUBTS = "names a step but doubts it, so it was not counted."
DENIES = "names a step but says it has not happened, so it was not counted."
TIES = "ties a step to a condition, so it was not counted."
NOT_COUNTED = "A note names a step but says it has not happened, or ties it to a condition. It was not counted."
OPEN_QUESTION = {DOUBTS: "A note uses a doubt word, so it does not answer the question.", DENIES: NOT_COUNTED, TIES: NOT_COUNTED}

# company, the note as typed or as a voice note writes it, the reason the page gives
HELD = [
    ("Bramble Payments", "We are far from a verbal yes.", DENIES),
    ("Nimblepath Software", "Still waiting for a verbal yes.", DOUBTS),
    ("Silver Gate Retail", "they didnt give a verbal yes", DENIES),
    ("Silver Gate Retail", "They said yes to a second meeting.", DENIES),
    ("Silver Gate Retail", "ask for a verbal yes on friday", DOUBTS),
    ("Silver Gate Retail", "They said yes but the board must still approve.", TIES),
]


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with no note written, before and after the test."""
    monkeypatch.setenv("CALDER_AI", "off")
    assert not write_back.root().exists() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    if write_back.root().exists():
        shutil.rmtree(write_back.root())
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def _save(text: str, name: str) -> dict:
    conn = connect(book.current_db())
    try:
        row = next(item for item in pipeline_rows(conn, LAST) if item["account_name"] == name)
        return write_back.save(conn, access.find("daniel"), row, reviews(conn), LAST, text, LAST, "")
    finally:
        conn.close()


def _now(account_id: str) -> tuple[dict, list[str]]:
    conn = connect(book.current_db())
    try:
        return write_back.snapshot(conn, account_id, LAST), write_back.reading_lines(write_back.notes_on(conn, account_id, LAST)[-1])
    finally:
        conn.close()


def _decisions(db) -> set:
    """Every company's answer and step on every review date, as the rules wrote them."""
    conn = connect(db)
    try:
        answers = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
        steps = "account_id, review_date, action_id, title, who, channel, reason"
        return {tuple(row) for row in conn.execute(f"SELECT {answers} FROM account_assessments")} | {
            ("action",) + tuple(row) for row in conn.execute(f"SELECT {steps} FROM recommendations")
        }
    finally:
        conn.close()


def test_a_note_that_states_nothing_moves_no_company_and_the_page_says_why(desk):
    demo = _decisions(desk / "calder_abm.db")
    for name, text, reason in HELD:
        result = _save(text, name)
        after, lines = _now(result["account_id"])
        assert after["label"] == result["before"]["label"] and after["priority_score"] == result["before"]["priority_score"], (name, text)
        assert not [item for item in write_back.changes(result["before"], after) if item["changed"]], (name, text)
        assert lines == [f"“{text}” {reason}"]
        # the open question the rules ask about a note that was not counted (asked once, however many notes)
        assert OPEN_QUESTION[reason] in after["questions"], (text, after["questions"])
        assert _decisions(book.current_db()) == demo, (name, text)
    # the plain statement, as a voice note writes it, is a verbal yes as before
    stated = _save("spoke to the cfo this morning they gave a verbal yes", "Silver Gate Retail")
    after, _lines = _now(stated["account_id"])
    assert after["label"] == "Verbal win" != stated["before"]["label"]
