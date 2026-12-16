"""Write back after the call: a note typed on a company's page is saved in a data set of its own and read by
the same intake and the same written rules as any other note. No network, and no model."""

from __future__ import annotations

import csv
import hashlib
import html
import shutil
import sqlite3
from pathlib import Path

import pytest

from calder_abm import notes as notes_reader
from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book, open_data, write_back
from dashboard.queries import pipeline_rows, reviews

LAST = "2026-11-11"
DECISIONS = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
ACTIONS = "account_id, review_date, action_id, title, who, channel, reason"
SAID = "Walked Jordan Hale through the terms. Legal has no more comments."
YES = "They gave a verbal yes"
# the build specification, 5.1 row 1: no sentence tells a person their work counts for nothing
NOTHING = "The rules found no step they know in this note. It is kept on the record; the rules count only the words they know."


def _rows(db: Path, sql: str) -> set:
    conn = sqlite3.connect(db)
    try:
        return set(conn.execute(sql).fetchall())
    finally:
        conn.close()


def _decisions(db: Path) -> set:
    return _rows(db, f"SELECT {DECISIONS} FROM account_assessments") | {("action",) + row for row in _rows(db, f"SELECT {ACTIONS} FROM recommendations")}


def _of(rows: set, account_id: str) -> set:
    return {row for row in rows if (row[1] if row[0] == "action" else row[0]) == account_id}


def _date(row: tuple) -> str:
    return row[2] if row[0] == "action" else row[1]


def _digest(folder: Path) -> dict:
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(folder.iterdir()) if path.is_file()}


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))


def _open(name: str = "ABC Corp", review: str = LAST):
    """The list as it is now, its review dates, and one company's row."""
    conn = connect(book.current_db())
    dates = reviews(conn)
    row = next(item for item in pipeline_rows(conn, review) if item["account_name"] == name)
    return conn, dates, row


def _save(user_id: str, text: str, outcome: str = "", day: str = LAST, name: str = "ABC Corp", review: str = LAST) -> dict:
    conn, dates, row = _open(name, review)
    try:
        return write_back.save(conn, access.find(user_id), row, dates, review, text, day, outcome)
    finally:
        conn.close()


def _delete(user_id: str, note_id: str) -> dict:
    conn, _dates, _row = _open()
    try:
        return write_back.delete(conn, access.find(user_id), note_id, LAST)
    finally:
        conn.close()


def _after(result: dict) -> dict:
    conn = connect(book.current_db())
    try:
        return write_back.snapshot(conn, result["account_id"], LAST)
    finally:
        conn.close()


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with no note written, before and after each test."""
    monkeypatch.setenv("CALDER_AI", "off")
    assert not write_back.root().exists() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    if write_back.root().exists():
        shutil.rmtree(write_back.root())
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


# ----------------------------------------------------------------------------- the words


def test_every_outcome_is_a_sentence_the_phrase_list_reads_as_that_step():
    cfg = load_all()
    phrases = sorted(cfg["notes_phrases"]["phrases"], key=lambda row: len(row["phrase"]), reverse=True)
    guard = notes_reader.guard_settings(cfg)
    offered = cfg["write_back"]["outcomes"]
    assert write_back.outcomes() == [item["label"] for item in offered] and len(set(write_back.outcomes())) == len(offered) >= 6
    for item in offered:
        sentences = notes_reader._sentences(item["sentence"])
        assert len(sentences) == 1, item
        found = notes_reader._longest(sentences[0], phrases)
        # the sentence holds a phrase the list knows, the phrase means the step named, and nothing holds it back
        assert found and found["signal"] == item["signal"], item
        assert not notes_reader._doubt(sentences[0], cfg["notes_phrases"]["doubt_words"]), item
        assert notes_reader.held_back(sentences[0], found["phrase"], guard) == "", item
        assert item["signal"] in cfg["signal_by_id"], item
        # what the picker shows is the sentence it adds
        assert item["sentence"] == item["label"] + "."


def test_the_note_keeps_the_persons_words_and_adds_the_outcome_once():
    assert write_back.compose("  Walked   them through\nthe terms ", YES) == "Walked them through the terms. They gave a verbal yes."
    assert write_back.compose("Done!", YES) == "Done! They gave a verbal yes."
    # words that already say it are not said twice: one note must not look like two sources
    assert write_back.compose("They gave a verbal yes on the phone", YES) == "They gave a verbal yes on the phone"
    assert write_back.compose("", "The budget is approved") == "The budget is approved."
    assert write_back.compose("Left a voicemail", "") == "Left a voicemail"
    assert write_back.compose("a\x00b\x07 c") == "ab c"
    with pytest.raises(write_back.WriteBackError, match="not one of the words the rules know"):
        write_back.compose("x", "They signed everything")


def test_a_note_is_dated_inside_the_demonstration(desk):
    dates = load_all()["scenario"]["review_dates"]
    assert [str(day) for day in dates][-1] == LAST
    days = [str(day) for day in dates]
    # the last review date is the demonstration's today; a note may go back to the day after the review before it
    assert write_back.window(days, LAST) == ("2026-05-13", LAST)
    assert write_back.window(days, "2026-05-12") is None and write_back.window([], LAST) is None
    with pytest.raises(write_back.WriteBackError, match="This demonstration ends on November 11, 2026, and a later note would be stored but never counted"):
        _save("daniel", SAID, YES, day="2026-11-12")
    with pytest.raises(write_back.WriteBackError, match="between May 13, 2026 and November 11, 2026"):
        _save("daniel", SAID, YES, day="2026-05-12")
    with pytest.raises(write_back.WriteBackError, match="Pick the date of the call"):
        _save("daniel", SAID, YES, day="next week")
    with pytest.raises(write_back.WriteBackError, match="Notes are written on the last review date, November 11, 2026"):
        _save("daniel", SAID, YES, day="2026-05-12", review="2026-05-12")
    with pytest.raises(write_back.WriteBackError, match="Type what happened, or pick an outcome"):
        _save("daniel", "   ")
    with pytest.raises(write_back.WriteBackError, match="Keep it under 1200"):
        _save("daniel", "word " * 300)
    assert not write_back.root().exists()


def test_only_an_account_leader_writes_and_only_on_their_own_companies(desk):
    conn, _dates, abc = _open()
    conn.close()
    assert write_back.may_write(access.find("daniel"), abc)
    for user_id in ("maya", "sofia", "tom", "anne", "hannah", "sam"):
        assert not write_back.may_write(access.find(user_id), abc), user_id
        with pytest.raises(write_back.WriteBackError, match="only on a company you look after"):
            _save(user_id, SAID, YES)
    # the right is a role's, written in config/roles.yaml
    assert [name for name, role in load_all()["roles"]["roles"].items() if role.get("write_notes")] == ["account_leader"]
    assert not write_back.root().exists() and book.current_db() == desk / "calder_abm.db"


# ----------------------------------------------------------------------------- the note, the rules, the list


def test_a_note_goes_through_the_same_intake_and_rules_and_only_its_company_moves(desk):
    demo = desk / "calder_abm.db"
    raw_before, db_before = _digest(desk / "raw"), hashlib.sha256(demo.read_bytes()).hexdigest()
    result = _save("daniel", SAID, YES)
    assert result["kind"] == "saved" and result["body"] == f"{SAID} {YES}." and result["day"] == LAST

    # a data set of its own under supplied/, never the demonstration files
    root = write_back.root()
    assert root == open_data.runs_root() / "written-notes" and root.parent != desk / "raw"
    assert (root / "label.txt").read_text(encoding="utf-8") == "Notes written in the dashboard"
    with (root / "inbox" / "notes.csv").open(newline="", encoding="utf-8") as handle:
        saved = list(csv.DictReader(handle))
    assert saved == [{
        "note_id": result["note_id"], "company_name": "ABC Corp", "person_name": "", "role": "", "occurred_at": LAST, "received_at": LAST,
        "body": f"{SAID} {YES}.", "author": "Daniel Reyes", "opportunity_id": "",
    }]
    assert _digest(desk / "raw") == raw_before and hashlib.sha256(demo.read_bytes()).hexdigest() == db_before
    # the same intake read it: its own report, as for any folder added on Open data
    report = (root / "out" / "run_report.txt").read_text(encoding="utf-8")
    assert "- notes.csv: read as notes." in report and "- notes.csv: 1 row used. 0 rows not used." in report
    assert [(run["label"], run["files"]) for run in open_data.list_runs()] == [("Notes written in the dashboard", ["notes.csv"])]

    # the same rules read it: the phrase list found the step, and the rules moved the stage
    db = book.book_db()
    assert book.current_db() == db
    abc = result["account_id"]
    assert _rows(db, f"SELECT signal_type, occurred_at, received_at, source_file, counts_for_stage FROM signals WHERE account_id = '{abc}' AND occurred_at = '{LAST}'") == {
        ("verbal_yes", LAST, LAST, "notes.csv", 1)
    }
    after = _after(result)
    changed = {item["what"]: (item["was"], item["now"]) for item in write_back.changes(result["before"], after) if item["changed"]}
    same = [item["what"] for item in write_back.changes(result["before"], after) if not item["changed"]]
    assert changed["Stage"] == ("Proposal", "Verbal win") and changed["Confidence"] == ("High", "Low")
    assert changed["Next step"] == ("Offer the General Counsel a walkthrough of the terms.", "Move the verbal yes to a signature.")
    assert same == ["Trend"]
    # why the confidence fell is the rules' own sentence: one seller's note is not a second source
    assert [text for text in after["checks"] if text not in result["before"]["checks"]] == [
        "This stage rests on a single source.",
        "The step that sets this stage was read from a note, not from a structured field.",
    ]
    assert [text for text in after["questions"] if text not in result["before"]["questions"]] == ["When will this be signed?"]

    # only this company, and only on the date the note is dated
    now, then = _decisions(db), _decisions(demo)
    assert now - _of(now, abc) == then - _of(then, abc)
    assert {row for row in _of(now, abc) if _date(row) < LAST} == {row for row in _of(then, abc) if _date(row) < LAST}
    assert {row for row in _of(now, abc) if _date(row) == LAST} != {row for row in _of(then, abc) if _date(row) == LAST}

    # the note on the record, marked with who wrote it and what was read in it
    conn = connect(db)
    try:
        written = write_back.notes_on(conn, abc, LAST)
        assert write_back.notes_on(conn, abc, "2026-05-12") == []
    finally:
        conn.close()
    assert [(note["note_id"], note["day"], note["author"], note["body"]) for note in written] == [(result["note_id"], LAST, "Daniel Reyes", f"{SAID} {YES}.")]
    assert write_back.reading_lines(written[0]) == ["“They gave a verbal yes.” was read as a step the rules know: verbal yes."]

    # only the person who wrote it takes it back, and the list is built again without it
    # (management opens every company, so it is told why; it never deletes)
    with pytest.raises(write_back.WriteBackError, match="Only the person who wrote a note can delete it"):
        _delete("anne", result["note_id"])
    # a note on a company the person may not open is answered word for word as an id nobody has, so the answer
    # does not tell another leader that the note exists (the security test of November 28, 2026, finding 5)
    unknown = []
    for who, note_id in (("daniel", "WB-nothing"), ("maya", result["note_id"]), ("sofia", result["note_id"]), ("hannah", result["note_id"]), ("maya", "WB-nothing")):
        with pytest.raises(write_back.WriteBackError) as refused:
            _delete(who, note_id)
        unknown.append(str(refused.value))
    assert unknown == ["That note is not among the notes written here."] * 5
    gone = _delete("daniel", result["note_id"])
    assert gone["kind"] == "deleted" and gone["before"]["label"] == "Verbal win"
    assert not root.exists() and book.current_db() == demo and _after(gone)["label"] == "Proposal"
    assert _digest(desk / "raw") == raw_before and hashlib.sha256(demo.read_bytes()).hexdigest() == db_before


def test_a_note_the_rules_cannot_read_changes_nothing_and_says_so(desk):
    demo = desk / "calder_abm.db"
    plain = _save("daniel", "Left a voicemail for Jordan Hale. No answer yet.")
    after = _after(plain)
    assert not [item for item in write_back.changes(plain["before"], after) if item["changed"]]
    assert after["questions"] == plain["before"]["questions"] and after["checks"] == plain["before"]["checks"]
    assert _decisions(book.book_db()) == _decisions(demo)
    conn = connect(book.book_db())
    try:
        assert [write_back.reading_lines(note) for note in write_back.notes_on(conn, plain["account_id"], LAST)] == [[NOTHING]]
    finally:
        conn.close()
    # a sentence that names a step and denies it, or ties it to a condition, is not counted and the page asks
    denied = _save("daniel", "They have not given a verbal yes yet. If the budget is approved they will sign in October.")
    after = _after(denied)
    assert not [item for item in write_back.changes(denied["before"], after) if item["changed"]]
    assert [text for text in after["questions"] if text not in denied["before"]["questions"]] == [
        "A note names a step but says it has not happened, or ties it to a condition. It was not counted."
    ]
    conn = connect(book.book_db())
    try:
        lines = write_back.reading_lines(write_back.notes_on(conn, denied["account_id"], LAST)[-1])
    finally:
        conn.close()
    assert lines == [
        "“They have not given a verbal yes yet.” names a step but says it has not happened, so it was not counted.",
        "“If the budget is approved they will sign in October.” ties a step to a condition, so it was not counted.",
    ]
    now, then = _decisions(book.book_db()), _decisions(demo)
    assert now == then


def test_a_yes_with_a_condition_after_it_is_not_a_verbal_yes(desk):
    """Typed on Nimblepath Software on November 26, 2026, it made the company Verbal win (62 to 86 points), and the
    page said the note "was read as a step the rules know: verbal yes." Rule 15: a condition after the phrase counts too."""
    demo = desk / "calder_abm.db"
    held = {
        "They said yes, if the fee comes down.": "ties a step to a condition, so it was not counted.",
        "Was there a verbal yes?": "names a step but doubts it, so it was not counted.",
    }
    for text, line in held.items():
        result = _save("daniel", text, name="Nimblepath Software")
        after = _after(result)
        assert result["before"]["label"] == after["label"] == "Qualified" and after["priority_score"] == result["before"]["priority_score"]
        assert not [item for item in write_back.changes(result["before"], after) if item["changed"]], text
        conn = connect(book.book_db())
        try:
            assert write_back.reading_lines(write_back.notes_on(conn, result["account_id"], LAST)[-1]) == [f"“{text}” {line}"]
        finally:
            conn.close()
        assert _decisions(book.book_db()) == _decisions(demo)
    # the same words with nothing after them are a verbal yes, as before
    stated = _save("daniel", "They said yes.", name="Nimblepath Software")
    assert _after(stated)["label"] == "Verbal win" != stated["before"]["label"]


def test_two_notes_and_deleting_one_keeps_the_other(desk):
    first = _save("daniel", "Jordan said two other firms are bidding.", day="2026-11-09")
    assert "Who else is in the process?" in first["before"]["questions"] and "Who else is in the process?" not in _after(first)["questions"]
    second = _save("daniel", SAID, YES)
    assert first["note_id"] != second["note_id"] and [row["note_id"] for row in write_back.read()] == [first["note_id"], second["note_id"]]
    assert _after(second)["label"] == "Verbal win"
    gone = _delete("daniel", second["note_id"])
    after = _after(gone)
    assert [row["note_id"] for row in write_back.read()] == [first["note_id"]] and book.current_db() == book.book_db()
    assert after["label"] == "Proposal" and "Who else is in the process?" not in after["questions"]
    conn = connect(book.book_db())
    try:
        assert [(note["day"], note["body"]) for note in write_back.notes_on(conn, first["account_id"], LAST)] == [("2026-11-09", "Jordan said two other firms are bidding.")]
    finally:
        conn.close()


def test_a_build_that_fails_takes_the_note_back(desk, monkeypatch):
    def broken(*_args, **_kwargs):
        raise book.BookError("The list could not be built.")

    monkeypatch.setattr(book, "rebuild", broken)
    with pytest.raises(write_back.WriteBackError, match="could not be read into the list, so it was not kept"):
        _save("daniel", SAID, YES)
    monkeypatch.undo()
    monkeypatch.setenv("CALDER_AI", "off")
    assert not write_back.root().exists() and write_back.read() == []
    assert book.rebuild() is None and book.current_db() == desk / "calder_abm.db"


# ----------------------------------------------------------------------------- the page


def _open_write(at) -> None:
    """Write back is one of three actions on the company's page: press it and its card opens under the row."""
    next(button for button in at.main.button if button.label == "Write back what happened").click().run()
    assert not at.exception


def test_daniel_writes_back_and_the_page_says_what_changed_and_what_did_not(desk, app_as):
    at = app_as("daniel", page="Account", timeout=120)
    assert at.session_state["account"] == "ABC Corp"
    # Write back is one of the three actions; pressed, its card opens under the row with one line of words
    assert not at.text_area
    _open_write(at)
    assert "Your note is read by the same rules as every other record. Date it on or before November 11, 2026." in _text(at)
    day = at.date_input[0]
    assert (str(day.value), str(day.min), str(day.max)) == (LAST, "2026-05-13", LAST)
    picker = next(box for box in at.selectbox if box.label.startswith("Outcome"))
    assert list(picker.options) == ["No outcome to add", *write_back.outcomes()]

    # nothing typed: nothing is saved, and the page says what to do
    next(button for button in at.main.button if button.label == "Save the note").click().run()
    assert [error.value for error in at.error] == ["Type what happened, or pick an outcome."] and not write_back.root().exists()

    at.text_area[0].set_value(SAID)
    next(box for box in at.selectbox if box.label.startswith("Outcome")).set_value(YES)
    next(button for button in at.main.button if button.label == "Save the note").click().run()
    assert not at.exception and not at.error
    body = _text(at)
    assert "Your note was saved, and the list was built again." in body
    assert "6 of 7 answers changed. The written rules decided each one." in body
    assert "<li><b>Stage</b>: was Proposal, now <b>Verbal win</b>.</li>" in body
    assert '<li><b>Trend</b>: Progressing. <span class="n">The same as before.</span></li>' in body
    assert "<li><b>Confidence</b>: was High, now <b>Low</b>.</li>" in body
    assert "<li><b>Next step</b>: was Offer the General Counsel a walkthrough of the terms, now <b>Move the verbal yes to a signature</b>.</li>" in body
    assert "<b>What the rules read in your note.</b> “They gave a verbal yes.” was read as a step the rules know: verbal yes." in body
    assert "<b>Why the confidence is what it is now.</b> This stage rests on a single source." in body
    assert "<b>A new open question.</b> When will this be signed?" in body
    # the page itself now shows the rules' new answer
    hero = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value)
    assert "Move the verbal yes to a signature." in hero
    # the note is on the record, marked as written at the firm, on the time line and in the history
    assert "November 11, 2026 · written at the firm by Daniel Reyes" in body and f"“{SAID} {YES}.”" in body
    assert "a note written at the firm by Daniel Reyes" in body and "A diamond is a note written at the firm on this page (1)." in body
    assert "from a note written at the firm on this page" in body
    assert "A note written here" in body and "Records from your files" not in body
    # plain words: no rule code and no field name in what the page says about the note
    card = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-card ch-written"' in row.value)
    listed = next(html.unescape(row.value) for row in at.main.markdown if "written at the firm by Daniel Reyes</span>" in row.value)
    for words in ("STG-", "CONF-", "UNK-", "A9", "A5", "verbal_yes", "priority_score"):
        assert words not in card and words not in listed, words
    # the form is empty again for the next note
    assert at.text_area[0].value == ""

    # his first page says it too; management reads the note and cannot write or delete
    monday = _text(app_as("daniel"))
    assert "New records from the notes written here" in monday
    assert "Each line compares the company with the list before any note was written, as of November 11, 2026." in monday
    assert "1 new record: a note dated November 11, 2026. It moved from Proposal to Verbal win." in monday
    anne = app_as("anne", page="Account")
    next(button for button in anne.main.button if button.label == "Notes written at the firm").click().run()
    assert "written at the firm by Daniel Reyes" in _text(anne)
    assert not anne.text_area and not [button for button in anne.main.button if button.label in ("Save the note", "Delete")]

    # on an earlier review date the note does not exist yet, and none can be written
    early = app_as("daniel", page="Account", timeout=120)
    early.sidebar.selectbox[0].set_value("2026-05-12").run()
    _open_write(early)
    assert not early.exception and not early.text_area
    assert "Notes are written on the last review date, November 11, 2026. Choose it in the sidebar to write one." in _text(early)
    assert "written at the firm by Daniel Reyes" not in _text(early)

    # he takes it back, and the page is as it was
    at = app_as("daniel", page="Account", timeout=120)
    _open_write(at)
    next(button for button in at.main.button if button.label == "Delete").click().run()
    assert not at.exception and not at.error
    body = _text(at)
    assert "Your note was deleted, and the list was built again without it." in body
    assert "<li><b>Stage</b>: was Verbal win, now <b>Proposal</b>.</li>" in body
    hero = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value)
    assert "Offer the General Counsel a walkthrough of the terms." in hero
    assert not write_back.root().exists() and book.current_db() == desk / "calder_abm.db"
    # opened again, nothing of the note is left on the page
    body = _text(app_as("daniel", page="Account", timeout=120))
    assert "A diamond is a note written" not in body and "written at the firm by Daniel Reyes" not in body
    assert "Your note was" not in body and "A note written here" not in body
