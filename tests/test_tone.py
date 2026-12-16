"""Tone of the words in client messages and notes: a reading from a written word list, never evidence. No network."""

from __future__ import annotations

import csv
import html
import shutil
import sqlite3
from pathlib import Path

from calder_abm import tone
from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT

DECISION_TABLES = [
    "account_assessments", "recommendations", "statements", "stage_history", "signals", "executive_summary",
    "budget_recommendations", "marketing_measures", "failure_modes", "notes_findings", "data_quality_issues",
    "decision_evidence", "measurements", "contacts", "opportunities", "accounts", "account_aliases",
]


def test_one_text_is_read_by_the_listed_words():
    cases = {
        "Thank you, very helpful. Keen to move forward.": ("Positive", 4),
        "We were disappointed with the fee and are hesitant to continue.": ("Negative", -2),
        "Thanks for the proposal. We have some concerns about the timeline.": ("Mixed", 0),
        "We received the documents and will review them next week.": ("Neutral", 0),
        "They said yes.": ("Neutral", 0),          # a fact, not a feeling
        "I am not happy with the fee.": ("Negative", -1),       # a "not" turns a positive word
        "I am not at all pleased.": ("Negative", -1),
        "We are not convinced.": ("Negative", -1),              # a listed phrase is read whole
        "We have no concerns. Looking forward to it.": ("Positive", 1),  # "no concerns" counts as nothing, and the "no" stays in its sentence
        "No. Thanks anyway.": ("Positive", 1),
    }
    for text, (label, score) in cases.items():
        result = tone.read_text(text)
        assert (result["tone"], result["score"]) == (label, score), (text, result)
    found = tone.read_text("Our general counsel has concerns about the indemnity wording. He would appreciate a walkthrough.")
    assert found["positive"] == ["appreciate"] and found["negative"] == ["concerns"]


def _text(day, score, source="client_reply", received=None):
    return {"occurred_at": day, "received_at": received or day, "score": score, "source": source,
            "tone": "Positive" if score > 0 else "Negative" if score < 0 else "Neutral"}


def test_a_company_tone_uses_only_what_had_happened_and_arrived_in_the_window():
    review = "2026-11-11"
    # too little: one text only, and a text that arrives after the review date does not count
    assert tone.assess([_text("2026-10-13", 2)], review)["tone"] == "Too little to say"
    late = tone.assess([_text("2026-10-13", 2), _text("2026-11-01", -2, received="2026-11-13")], review)
    assert late["tone"] == "Too little to say" and late["readings"] == 1
    future = tone.assess([_text("2026-10-13", 2), _text("2026-11-16", -2)], review)
    assert future["readings"] == 1
    old = tone.assess([_text("2026-02-21", -2), _text("2026-10-13", 2), _text("2026-11-01", 1)], review)
    assert (old["tone"], old["direction"], old["readings"]) == ("Positive", "Steady", 2)   # January is outside 180 days
    cooling = tone.assess([_text("2026-09-12", 2), _text("2026-10-13", 1), _text("2026-11-01", -1)], review)
    assert (cooling["tone"], cooling["direction"], cooling["basis"]) == ("Mixed", "Cooling", "client")
    warming = tone.assess([_text("2026-09-12", -1), _text("2026-11-01", 3)], review)
    assert (warming["tone"], warming["direction"]) == ("Mixed", "Warming")
    # with two client messages, our own notes are left out; with fewer, everything is used and the page says so
    mixed = tone.assess([_text("2026-09-12", 2), _text("2026-10-13", 2), _text("2026-11-06", -3, source="our_note")], review)
    assert (mixed["tone"], mixed["direction"], mixed["basis"]) == ("Positive", "Steady", "client")
    ours = tone.assess([_text("2026-09-12", 2), _text("2026-11-06", -3, source="our_note")], review)
    assert (ours["direction"], ours["basis"]) == ("Cooling", "all") and "our own notes included" in ours["summary"]


def test_the_named_stories_read_as_written(messy):
    def at(name, review):
        row = messy.execute(
            "SELECT t.tone, t.direction, t.basis FROM account_tone t JOIN accounts a USING (account_id) WHERE a.account_name = ? AND t.review_date = ?",
            (name, review),
        ).fetchone()
        return tuple(row) if row else None

    assert at("ABC Corp", "2026-11-11") == ("Positive", "Cooling", "client")       # the general counsel's concerns arrive on October 22
    assert at("Ivenbrook Energy", "2026-11-11") == ("Mixed", "Cooling", "client")  # pleased on October 18, frustrated on November 4
    assert at("Alcott Insurance", "2025-11-11") == ("Mixed", "Cooling", "client")  # before the loss on November 28, 2025
    assert at("Fenwick Goods", "2026-11-11") is None                               # nothing was written, so nothing is said
    # no reading uses a text from after its review date
    assert messy.execute(
        "SELECT COUNT(*) FROM account_tone t WHERE t.readings > (SELECT COUNT(*) FROM tone_readings r WHERE r.account_id = t.account_id AND r.occurred_at <= t.review_date AND r.received_at <= t.review_date)"
    ).fetchone()[0] == 0


def test_client_messages_make_no_signal_and_add_no_contact(messy):
    assert messy.execute("SELECT COUNT(*) FROM records WHERE record_type = 'client_reply'").fetchone()[0] == 199
    assert messy.execute("SELECT COUNT(*) FROM signals WHERE source_file = 'client_replies.csv'").fetchone()[0] == 0
    assert messy.execute("SELECT COUNT(*) FROM tone_readings WHERE source = 'client_reply'").fetchone()[0] == 199
    assert messy.execute("SELECT COUNT(*) FROM data_quality_issues WHERE source_file = 'client_replies.csv'").fetchone()[0] == 0


def _rows(conn, table: str) -> list:
    rows = conn.execute(f"SELECT * FROM {table}").fetchall()
    if table == "data_quality_issues":
        # The firm's own tasks (crm_tasks.csv, added November 27, 2026) are read after the client messages, so their
        # rows' ids move when the messages are taken away. Their problems are compared without those two ids.
        rows = [(row[0], None, None, *row[3:]) if row[6] == "crm_tasks.csv" else tuple(row) for row in rows]
    return [tuple(row) for row in rows]


def test_no_decision_changes_when_the_client_messages_are_taken_away(built, tmp_path, monkeypatch):
    """The same build without client_replies.csv gives the same rows in every decision table."""
    from calder_abm.pipeline import _build

    monkeypatch.setenv("CALDER_AI", "off")
    source = tmp_path / "raw"
    shutil.copytree(built / "raw", source)
    (source / "client_replies.csv").unlink()
    cfg = load_all()
    _build(source, tmp_path / "without.db", "test", list(cfg["scenario"]["review_dates"]), cfg)
    with_db, without = sqlite3.connect(built / "calder_abm.db"), sqlite3.connect(tmp_path / "without.db")
    try:
        for table in DECISION_TABLES:
            assert _rows(with_db, table) == _rows(without, table), table
        # our own notes are still read, so the tone tables exist either way
        assert without.execute("SELECT COUNT(*) FROM tone_readings WHERE source = 'client_reply'").fetchone()[0] == 0
        assert without.execute("SELECT COUNT(*) FROM tone_readings WHERE source = 'our_note'").fetchone()[0] > 0
    finally:
        with_db.close()
        without.close()


def test_no_rule_reads_the_tone_tables():
    """The stage, trend, confidence, priority, action, summary, marketing, AI and export code never mention tone."""
    for name in ("stages", "uncertainty", "recommend", "prioritize", "priority", "measurement", "marketing_measures", "attribution",
                 "summary", "failures", "ai_adviser", "ai_reader", "payload", "trace", "evaluate", "notes", "signals"):
        source = (PROJECT / "calder_abm" / f"{name}.py").read_text(encoding="utf-8")
        assert "tone_readings" not in source and "account_tone" not in source and "import tone" not in source, name


def test_a_supplied_folder_gets_tone_from_its_notes_and_from_a_client_messages_file(tmp_path, monkeypatch):
    from calder_abm import intake
    from calder_abm.db import connect

    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "exports"
    shutil.copytree(PROJECT / "practice" / "stranger", folder)
    with (folder / "client_replies.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["reply_id", "company_name", "person_name", "role", "occurred_at", "received_at", "body"])
        writer.writerow(["M-1", "Brightwater Foods", "Priya Natarajan", "Chief Financial Officer", "2026-10-01", "2026-10-01", "Thank you, the workshop was very helpful."])
        writer.writerow(["M-2", "Brightwater Foods", "Priya Natarajan", "Chief Financial Officer", "2026-11-03", "2026-11-03", "I am sorry, this is on hold. I cannot commit to a date."])
    report = intake.run(folder, tmp_path / "out")
    assert "client_replies.csv: read as client messages." in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        assert conn.execute("SELECT COUNT(*) FROM tone_readings WHERE source = 'our_note'").fetchone()[0] == 4
        row = conn.execute(
            "SELECT t.tone, t.direction, t.basis FROM account_tone t JOIN accounts a USING (account_id) WHERE a.account_name = 'Brightwater Foods' AND t.review_date = '2026-11-11'"
        ).fetchone()
        assert tuple(row) == ("Mixed", "Cooling", "client")
        assert conn.execute("SELECT COUNT(*) FROM signals WHERE source_file = 'client_replies.csv'").fetchone()[0] == 0
    finally:
        conn.close()


def test_the_dashboard_shows_tone_as_a_reading_to_those_who_see_companies(built, app_as, pipeline_table):
    caveat = load_all()["tone"]["labels"]["caveat"]
    at = app_as("daniel", page="Pipeline")  # ABC Corp's account leader
    table = pipeline_table(at)
    assert dict(zip(table["Company"], table["Tone"]))["ABC Corp"] == "Positive · cooling"
    assert "—" in set(table["Tone"])  # too little to say is a dash, not a guess
    at.radio[0].set_value("Account").run()
    blocks = [html.unescape(row.value) for row in at.main.markdown]
    head = next(block for block in blocks if 'class="ch-head"' in block)
    assert "Tone: positive, cooling" in head
    card = next(block for block in blocks if 'class="ch-card ch-tone"' in block)
    assert caveat in card and "It is read from the client's own messages." in card
    assert 'The client wrote (Elena Voss, CFO)' in card and '<b class="neg">concerns</b>' in card and '<b class="pos">appreciate</b>' in card
    # the tone sits apart from the next step: the dark panel does not mention it
    hero = next(block for block in blocks if 'class="ch-hero"' in block)
    assert "tone" not in hero.lower() and "Offer the General Counsel a walkthrough of the terms." in hero
    # management sees the count by account leader; the marketing leader and the data admin see no tone at all
    leaders = next(frame.value for frame in app_as("anne").dataframe if "Tone cooling" in frame.value.columns)
    assert dict(zip(leaders["Account leader"], leaders["Tone cooling"]))["Daniel Reyes"] == 4
    for user in ("hannah", "sam"):
        page = app_as(user)
        body = html.unescape("\n".join(row.value for row in page.main.markdown))
        assert 'class="ch-card ch-tone"' not in body and not any("Tone" in frame.value.columns for frame in page.dataframe)
