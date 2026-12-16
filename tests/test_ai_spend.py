"""The live pipeline prints a cost estimate and waits for yes before the first model call. No network."""

from __future__ import annotations

import shutil
import sys

import pytest

from calder_abm import ai_spend
from calder_abm.ai_adapters import AIReaderError
from calder_abm.config_loader import load_all
from calder_abm.db import connect


@pytest.fixture
def db(built, tmp_path):
    copy = tmp_path / "calder_abm.db"
    shutil.copy(built / "calder_abm.db", copy)
    conn = connect(copy)
    yield conn
    conn.close()


def _with_model(monkeypatch, mode="live"):
    monkeypatch.setenv("CALDER_AI", mode)
    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    return cfg


def _provider_modules():
    return {name for name in sys.modules if name.startswith(("anthropic", "openai", "google.genai"))}


def test_estimate_counts_unread_notes_and_every_company(db, monkeypatch):
    cfg = _with_model(monkeypatch)
    try:
        rows = ai_spend.estimate(db, cfg, builds=2)
    finally:
        load_all.cache_clear()
    reader, adviser = rows
    unmatched = db.execute("SELECT COUNT(*) FROM notes_findings WHERE category = 'unmatched'").fetchone()[0]
    companies = db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
    assert reader["step"] == "AI notes reader" and reader["count"] == unmatched and reader["calls"] == unmatched * 2
    assert adviser["step"] == "AI adviser" and adviser["count"] == companies and adviser["calls"] == companies * 2
    assert reader["cost"] > 0 and adviser["cost"] > 0
    text = ai_spend.render(rows, builds=2)
    assert "Estimated total: about $" in text and "spending limits still apply" in text and "2 databases" in text


def test_estimate_refuses_when_no_model_is_chosen(db, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["reader_model"] = ""  # as the config was before the comparison picked a model
    try:
        with pytest.raises(AIReaderError, match="No model has been chosen yet"):
            ai_spend.estimate(db, cfg)
    finally:
        load_all.cache_clear()


def test_no_stops_before_any_call_and_yes_flag_skips_the_question(db, monkeypatch, capsys):
    cfg = _with_model(monkeypatch)
    asked = []

    def say_no(prompt):
        asked.append(prompt)
        return "no"

    try:
        assert ai_spend.confirm(db, cfg, builds=1, ask=say_no) is False
        assert asked == ["Type yes to start: "]
        assert ai_spend.confirm(db, cfg, builds=1, skip=True, ask=lambda _p: pytest.fail("asked despite --yes")) is True
        assert ai_spend.confirm(db, cfg, builds=1, ask=lambda _p: " YES ") is True
    finally:
        load_all.cache_clear()
    out = capsys.readouterr().out
    assert out.count("Estimated total") == 3


def test_live_pipeline_with_no_answer_calls_no_model_and_writes_no_answer(built, tmp_path, monkeypatch, capsys):
    """The whole pipeline in live mode, answered "no": no key, no provider import, no answer file, pages still built."""
    from calder_abm.pipeline import run_pipeline

    root = tmp_path / "data"
    shutil.copytree(built / "raw", root / "raw")
    shutil.copytree(built / "clean", root / "clean")
    monkeypatch.setenv("CALDER_DATA_DIR", str(root))
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(tmp_path / "partner.html"))
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CALDER_AI", "live")
    load_all.cache_clear()
    load_all()["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    load_all()["ai_reader"]["answers_file"] = str(tmp_path / "reader.jsonl")
    load_all()["ai_adviser"]["answers_file"] = str(tmp_path / "adviser.jsonl")
    before = _provider_modules()
    try:
        run_pipeline(write_partner=True, write_docs=False, do_evaluate=False, ask=lambda _p: "no")
    finally:
        load_all.cache_clear()
        monkeypatch.setenv("CALDER_AI", "off")
    out = capsys.readouterr().out
    assert "Type yes" not in out  # the question goes through ask(), not print
    assert out.count("Estimated total") == 1, "asked once for both databases"
    assert ai_spend.STOPPED in out
    assert _provider_modules() == before
    assert not (tmp_path / "reader.jsonl").exists() and not (tmp_path / "adviser.jsonl").exists()
    conn = connect(root / "calder_abm.db")
    try:
        assert conn.execute("SELECT COUNT(*) FROM account_assessments").fetchone()[0] > 0
        assert conn.execute("SELECT COUNT(*) FROM notes_findings WHERE category = 'ai_missing'").fetchone()[0] > 0
        assert conn.execute("SELECT COUNT(*) FROM ai_drafts WHERE status = 'missing'").fetchone()[0] > 0
    finally:
        conn.close()


def test_off_and_saved_modes_never_estimate(built, monkeypatch, capsys):
    from calder_abm.pipeline import _build

    for mode in ("off", "saved"):
        monkeypatch.setenv("CALDER_AI", mode)
        load_all.cache_clear()
        cfg = load_all()
        cfg["ai_reader"]["reader_model"] = "openai:gpt-6-luna" if mode == "saved" else ""
        spend = {"asked": False, "yes": False, "ask": lambda _p: pytest.fail(f"asked in {mode} mode"), "builds": 1}
        try:
            _build(built / "raw", built / f"spend-{mode}.db", "messy", cfg["scenario"]["review_dates"], cfg, spend)
        finally:
            load_all.cache_clear()
        assert spend["asked"] is False
    assert "Estimated total" not in capsys.readouterr().out
