"""Phase 4: the AI drafts an explanation of the playbook's step, and code checks it. No network."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from calder_abm import ai_adviser
from calder_abm.ai_adapters import AIReaderError
from calder_abm.config_loader import load_all
from calder_abm.db import connect

LATEST = "2026-11-11"


def _usage():
    return {"input": 900, "output": 80, "cache_read": 0, "cache_write": 0, "thinking": 0}


@pytest.fixture
def db(built, tmp_path):
    """A private copy of the built messy database, so writes never touch the shared one."""
    copy = tmp_path / "calder_abm.db"
    shutil.copy(built / "calder_abm.db", copy)
    conn = connect(copy)
    yield conn
    conn.close()


def _account(conn, name):
    return conn.execute("SELECT account_id FROM accounts WHERE account_name = ?", (name,)).fetchone()["account_id"]


def _ids(ptext):
    return re.findall(r"^- (R\d+) \|", ptext, re.M), re.findall(r"^- (Q\d+) \|", ptext, re.M), re.search(r"Chosen action (\S+):", ptext).group(1)


def _good(ptext):
    records, questions, action = _ids(ptext)
    return {
        "action_id": action,
        "summary": "The records show the company is moving, so the chosen step follows.",
        "reasons": [{"text": "The latest records support the step.", "record_ids": records[-2:]}],
        "open_question_ids": questions[:1],
    }


def _sender_from(make):
    calls = {"n": 0}

    def sender(ptext):
        calls["n"] += 1
        answer = make(ptext)
        return (answer if isinstance(answer, str) else json.dumps(answer)), _usage(), "stop"

    sender.calls = calls
    return sender


def _with_model(monkeypatch, mode="live"):
    monkeypatch.setenv("CALDER_AI", mode)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-used")
    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    return cfg


def test_off_builds_no_drafts_and_no_ai_statements(built):
    conn = connect(built / "calder_abm.db")
    try:
        assert conn.execute("SELECT COUNT(*) AS n FROM ai_drafts").fetchone()["n"] == 0
        assert conn.execute("SELECT COUNT(*) AS n FROM statements WHERE rule_id = 'AI-DRAFT'").fetchone()["n"] == 0
    finally:
        conn.close()


def test_packet_carries_ids_dates_and_rule_text_but_no_names(db):
    cfg = load_all()
    abc = _account(db, "ABC Corp")
    packet = ai_adviser.build_packet(db, cfg, abc, LATEST)
    text = ai_adviser.packet_text(packet)
    assert packet["action"]["action_id"] == "A5"
    assert "ABC Corp" not in text and "Jordan Hale" not in text and "Hale" not in text
    for row in db.execute("SELECT person_name FROM contacts WHERE account_id = ?", (abc,)):
        if row["person_name"]:
            assert row["person_name"] not in text
    assert "the General Counsel" in text
    assert all(row["id"].startswith("R") for row in packet["records"])
    assert all(row["date"] <= LATEST for row in packet["records"])
    assert len(packet["records"]) <= cfg["ai_adviser"]["max_records_sent"]
    # a note's own words are never sent: only rule-written summaries
    assert "note_body" not in text


def test_a_good_draft_is_stored_as_inferred_and_the_playbook_action_is_untouched(db, monkeypatch, tmp_path):
    _with_model(monkeypatch)
    try:
        sender = _sender_from(_good)
        before = db.execute("SELECT account_id, action_id FROM recommendations WHERE review_date = ? ORDER BY account_id", (LATEST,)).fetchall()
        result = ai_adviser.run(db, LATEST, sender=sender, answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        after = db.execute("SELECT account_id, action_id FROM recommendations WHERE review_date = ? ORDER BY account_id", (LATEST,)).fetchall()
        assert [tuple(r) for r in before] == [tuple(r) for r in after]
        assert result["drafts"] == len(before) == sender.calls["n"]
        abc = _account(db, "ABC Corp")
        row = db.execute("SELECT * FROM ai_drafts WHERE account_id = ? AND review_date = ?", (abc, LATEST)).fetchone()
        assert row["status"] == "draft" and row["action_id"] == "A5" and row["label"].startswith("Draft: needs the account owner's approval")
        statement = db.execute("SELECT text, citation FROM statements WHERE account_id = ? AND review_date = ? AND rule_id = 'AI-DRAFT'", (abc, LATEST)).fetchone()
        assert statement["text"].startswith("Inferred (AI-DRAFT).") and statement["citation"].startswith("R")
        saved = (tmp_path / "adviser.jsonl").read_text(encoding="utf-8").splitlines()
        assert len(saved) == len(before) and json.loads(saved[0])["raw_text"]
        page = ai_adviser.drafts_for_review(db, LATEST)[abc]
        assert page["records"] and page["records"][0]["summary"] and page["status"] == "draft"
    finally:
        load_all.cache_clear()


@pytest.mark.parametrize(
    "tweak, expected",
    [
        (lambda a, p: a.update(action_id="A1"), "the action was changed"),
        (lambda a, p: a["reasons"][0]["record_ids"].append("R999999"), "is not on this company's file"),
        (lambda a, p: a["reasons"][0].update(record_ids=[]), "cites no record"),
        (lambda a, p: a.update(summary="They agreed on December 25, 2031 to proceed."), "the date December 25, 2031 is not"),
        (lambda a, p: a.update(summary="The fee is $999,999 and approved."), "the amount $999,999 is not"),
        (lambda a, p: a.update(summary="Jordan Hale will review the draft."), "a name appears"),
        (lambda a, p: a.update(summary="The CRM stage is {crm_stage}."), "unfilled {token}"),
        (lambda a, p: a.update(open_question_ids=["Q1"]), "open question Q1 is not"),
        (lambda a, p: a.update(reasons=a["reasons"] * 5), "reasons; the limit is 4"),
        (lambda a, p: a.update(summary=" ".join(["word"] * 41)), "words; the limit is 40"),
    ],
)
def test_each_failed_check_hides_the_draft_and_keeps_the_playbook_step(db, monkeypatch, tmp_path, tweak, expected):
    _with_model(monkeypatch)
    try:
        abc = _account(db, "ABC Corp")

        def make(ptext):
            answer = _good(ptext)
            if "Chosen action A5:" in ptext:
                tweak(answer, ptext)
            return answer

        ai_adviser.run(db, LATEST, sender=_sender_from(make), answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        row = db.execute("SELECT * FROM ai_drafts WHERE account_id = ? AND review_date = ?", (abc, LATEST)).fetchone()
        assert row["status"] == "rejected", row["problems"]
        assert expected in row["problems"]
        assert db.execute("SELECT COUNT(*) AS n FROM statements WHERE account_id = ? AND review_date = ? AND rule_id = 'AI-DRAFT'", (abc, LATEST)).fetchone()["n"] == 0
        rec = db.execute("SELECT action_id FROM recommendations WHERE account_id = ? AND review_date = ?", (abc, LATEST)).fetchone()
        assert rec["action_id"] == "A5"
    finally:
        load_all.cache_clear()


def test_a_record_from_another_company_is_refused(db, monkeypatch, tmp_path):
    _with_model(monkeypatch)
    try:
        abc = _account(db, "ABC Corp")
        other = db.execute("SELECT signal_id FROM signals WHERE account_id <> ? AND occurred_at <= ? AND received_at <= ? LIMIT 1", (abc, LATEST, LATEST)).fetchone()["signal_id"]

        def make(ptext):
            answer = _good(ptext)
            if "Chosen action A5:" in ptext:
                answer["reasons"][0]["record_ids"] = [f"R{other}"]
            return answer

        ai_adviser.run(db, LATEST, sender=_sender_from(make), answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        row = db.execute("SELECT status, problems FROM ai_drafts WHERE account_id = ? AND review_date = ?", (abc, LATEST)).fetchone()
        assert row["status"] == "rejected" and f"record R{other} is not on this company's file" in row["problems"]
    finally:
        load_all.cache_clear()


def test_invalid_answers_are_marked_invalid(db, monkeypatch, tmp_path):
    _with_model(monkeypatch)
    try:
        abc = _account(db, "ABC Corp")

        def make(ptext):
            if "Chosen action A5:" in ptext:
                return "not json {"
            answer = _good(ptext)
            answer["extra"] = "field"  # schema says no
            return answer

        ai_adviser.run(db, LATEST, sender=_sender_from(make), answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        statuses = {row["status"] for row in db.execute("SELECT status FROM ai_drafts WHERE review_date = ?", (LATEST,))}
        assert statuses == {"invalid"}
        assert db.execute("SELECT problems FROM ai_drafts WHERE account_id = ?", (abc,)).fetchone()["problems"] == "not valid JSON"
        assert db.execute("SELECT COUNT(*) AS n FROM statements WHERE rule_id = 'AI-DRAFT'").fetchone()["n"] == 0
    finally:
        load_all.cache_clear()


def test_saved_mode_with_no_answers_calls_nothing_and_records_missing(db, monkeypatch, tmp_path):
    _with_model(monkeypatch, mode="saved")
    try:
        sender = _sender_from(_good)
        result = ai_adviser.run(db, LATEST, sender=sender, answers_path=tmp_path / "none.jsonl", sleeper=lambda _s: None)
        assert sender.calls["n"] == 0 and result["calls"] == 0
        statuses = {row["status"] for row in db.execute("SELECT status FROM ai_drafts")}
        assert statuses == {"missing"}
    finally:
        load_all.cache_clear()


def test_with_no_saved_draft_for_the_date_the_missing_rows_are_the_same_without_building_packets(db, monkeypatch, tmp_path):
    """Saved mode on a review date that no saved draft carries (every date after a data package): the rows are
    written straight from the recommendations, word for word the rows the packet loop writes (found November 26,
    2026: building 123 packets that cannot match was a quarter of every wait)."""
    _with_model(monkeypatch, mode="saved")
    try:
        columns = "account_id, review_date, action_id, model, prompt_version, status, summary, reasons_json, open_question_ids, cited_ids, problems, label"
        built = []
        monkeypatch.setattr(ai_adviser, "build_packet", lambda *a, **k: built.append(a[2]) or None)
        ai_adviser.run(db, LATEST, answers_path=tmp_path / "none.jsonl", sleeper=lambda _s: None)
        quick = [tuple(row) for row in db.execute(f"SELECT {columns} FROM ai_drafts ORDER BY account_id")]
        assert built == [] and len(quick) > 100 and {row[5] for row in quick} == {"missing"}
        monkeypatch.undo()
        _with_model(monkeypatch, mode="saved")
        db.execute("DELETE FROM ai_drafts")
        # a saved draft on this date that fits no packet: the loop runs, as before
        other = tmp_path / "other.jsonl"
        other.write_text(json.dumps({"account_id": "X", "review_date": LATEST, "packet_sha256": "0" * 64, "model": ai_adviser._model_id(load_all()), "prompt_version": load_all()["ai_adviser"]["prompt_version"], "raw_text": "{}"}) + "\n", encoding="utf-8")
        ai_adviser.run(db, LATEST, answers_path=other, sleeper=lambda _s: None)
        slow = [tuple(row) for row in db.execute(f"SELECT {columns} FROM ai_drafts ORDER BY account_id")]
        assert slow == quick
    finally:
        load_all.cache_clear()


def test_saved_answers_replay_without_a_call(db, monkeypatch, tmp_path):
    _with_model(monkeypatch)
    try:
        path = tmp_path / "adviser.jsonl"
        ai_adviser.run(db, LATEST, sender=_sender_from(_good), answers_path=path, sleeper=lambda _s: None)
        db.execute("DELETE FROM ai_drafts")
        db.execute("DELETE FROM statements WHERE rule_id = 'AI-DRAFT'")
        monkeypatch.setenv("CALDER_AI", "saved")
        sender = _sender_from(_good)
        result = ai_adviser.run(db, LATEST, sender=sender, answers_path=path, sleeper=lambda _s: None)
        assert sender.calls["n"] == 0 and result["drafts"] > 100
    finally:
        load_all.cache_clear()


def test_live_without_a_key_writes_nothing(db, monkeypatch, tmp_path):
    monkeypatch.setenv("CALDER_AI", "live")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_all.cache_clear()
    load_all()["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    try:
        with pytest.raises(AIReaderError, match="OPENAI_API_KEY"):
            ai_adviser.run(db, LATEST, answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        assert db.execute("SELECT COUNT(*) AS n FROM ai_drafts").fetchone()["n"] == 0
    finally:
        load_all.cache_clear()


def test_only_the_latest_review_date_is_drafted_by_default(db, monkeypatch, tmp_path):
    _with_model(monkeypatch)
    try:
        sender = _sender_from(_good)
        result = ai_adviser.run(db, "2025-05-12", sender=sender, answers_path=tmp_path / "adviser.jsonl", sleeper=lambda _s: None)
        assert sender.calls["n"] == 0 and result["drafts"] == 0
    finally:
        load_all.cache_clear()


def test_off_and_saved_modes_import_no_provider_package(db, monkeypatch, tmp_path):
    import sys

    def loaded():
        return {name for name in sys.modules if name.startswith(("anthropic", "openai", "google.genai"))}

    before = loaded()
    monkeypatch.setenv("CALDER_AI", "off")
    ai_adviser.run(db, LATEST)
    _with_model(monkeypatch, mode="saved")
    try:
        ai_adviser.run(db, LATEST, answers_path=tmp_path / "none.jsonl", sleeper=lambda _s: None)
    finally:
        load_all.cache_clear()
    assert loaded() == before


def test_the_redated_answers_are_in_a_file_of_their_own_and_are_replayed():
    """The demonstration's dates moved 42 days. The saved answers of November 8, 2026 were re-dated by a script,
    not asked again, and each row says so. The answers file itself is as it was."""
    import json

    from calder_abm.config_loader import load_all
    from calder_abm.paths import PROJECT

    settings = load_all()["ai_adviser"]
    assert settings["answers_file"] == "ai_answers/adviser.jsonl"
    kept = [json.loads(line) for line in (PROJECT / settings["answers_file"]).read_text(encoding="utf-8").splitlines() if line.strip()]
    moved = [json.loads(line) for line in (PROJECT / "ai_answers" / "adviser_redated.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert not [row for row in kept if "redated" in row]
    assert len(moved) == 123 and {row["review_date"] for row in moved} == {load_all()["scenario"]["review_dates"][-1]}
    assert all(row["redated"]["days"] == 42 and "no model was called" in row["redated"]["note"] and row["redated"]["from_packet_sha256"] != row["packet_sha256"] for row in moved)
    assert {row["redated"]["from_packet_sha256"] for row in moved} <= {row["packet_sha256"] for row in kept}
    assert len([row for row in moved if "months_named_without_a_day" in row["redated"]]) == 5
