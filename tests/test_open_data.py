"""Open data from the dashboard: files in, a coverage report out, AI only on request. No network."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT
from dashboard import open_data

INBOX = PROJECT / "practice" / "inbox"


def _files():
    return [(path.name, path.read_bytes()) for path in sorted(INBOX.iterdir()) if path.is_file()]


def test_uploads_land_in_their_own_run_folder_and_the_report_says_what_was_read(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    inbox = open_data.save_uploads(_files(), runs_dir=tmp_path / "supplied")
    assert inbox.parent.parent == tmp_path / "supplied" and inbox.name == "inbox"
    assert sorted(p.name for p in inbox.iterdir()) == sorted(name for name, _ in _files())
    result = open_data.open_folder(inbox)
    assert result["db"].exists() and result["page"].exists()
    cov = result["coverage"]
    assert cov["files_read"] == 6 and cov["files_refused"] == 2
    assert cov["rows_used"] == 10 and cov["rows_not_used"] == 2 and cov["companies"] == 3
    assert any("left blank" in line for line in cov["missing"])
    assert any("deal row had no stage" in line for line in cov["problems"])
    assert result["ai"] is False
    # the demonstration files were not touched, and the report says so
    assert "did not use the demonstration files" in result["report"]
    assert os.environ.get("CALDER_AI") == "off"  # restored


def test_a_bad_file_name_is_kept_safe_and_an_empty_upload_is_refused(tmp_path):
    inbox = open_data.save_uploads([("../../evil.csv", b"a,b\n1,2\n")], runs_dir=tmp_path / "supplied")
    assert list(p.name for p in inbox.iterdir()) == ["evil.csv"]
    with pytest.raises(open_data.OpenDataError):
        open_data.save_uploads([], runs_dir=tmp_path / "supplied")


def test_the_demonstration_folder_is_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("CALDER_AI", "off")
    with pytest.raises(open_data.OpenDataError, match="demonstration"):
        open_data.open_folder(PROJECT / "data" / "raw")
    # refused before anything is copied, so a copy can never slip past the check
    with pytest.raises(open_data.OpenDataError, match="demonstration"):
        open_data.copy_folder(PROJECT / "data" / "raw", runs_dir=tmp_path / "supplied")
    assert not (tmp_path / "supplied").exists()


def test_a_typed_folder_is_copied_to_its_own_run_folder_and_labelled(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    first = open_data.copy_folder(PROJECT / "practice" / "stranger", runs_dir=tmp_path / "supplied")
    second = open_data.copy_folder(PROJECT / "practice" / "inbox", runs_dir=tmp_path / "supplied")
    assert first.parent != second.parent  # two opens never share an output
    one = open_data.open_folder(first)
    two = open_data.open_folder(second)
    assert one["db"] != two["db"] and one["db"].exists() and two["db"].exists()
    assert open_data.label_for(one["db"]) == "stranger" and open_data.label_for(two["db"]) == "inbox"
    assert one["coverage"]["files_read"] == 5 and one["coverage"]["rows_used"] == 17
    # the source folder itself was not written to
    assert not (PROJECT / "practice" / "stranger" / "out").exists()


def test_read_with_ai_is_offered_only_with_a_model_and_a_key(monkeypatch):
    load_all.cache_clear()
    cfg = load_all()
    try:
        cfg["ai_reader"]["reader_model"] = ""
        state = open_data.ai_state(cfg)
        assert state["ready"] is False and "No AI model has been chosen" in state["why"]
        cfg["ai_reader"]["reader_model"] = "google:gemini-3.1-flash-lite"
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.setattr("calder_abm.ai_reader._load_env_file", lambda: None)
        state = open_data.ai_state(cfg)
        assert state["ready"] is False and "GEMINI_API_KEY is not set" in state["why"]
        monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
        # a key with no provider package: no button that can only fail (found November 26, 2026)
        import importlib.util

        real = importlib.util.find_spec
        monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a, **k: None if name == "google.genai" else real(name, *a, **k))
        state = open_data.ai_state(cfg)
        assert state["ready"] is False and "requirements-ai.txt" in state["why"] and "test-key" not in str(state)
        monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a, **k: object() if name == "google.genai" else real(name, *a, **k))
        state = open_data.ai_state(cfg)
        assert state["ready"] is True and state["model"] == "google:gemini-3.1-flash-lite"
        assert "test-key" not in str(state)
    finally:
        load_all.cache_clear()


def test_the_estimate_comes_from_the_off_run_and_imports_no_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    inbox = open_data.save_uploads(_files(), runs_dir=tmp_path / "supplied")
    result = open_data.open_folder(inbox)
    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["reader_model"] = "google:gemini-3.1-flash-lite"
    before = {name for name in sys.modules if name.startswith(("anthropic", "openai", "google.genai"))}
    try:
        est = open_data.ai_estimate(result["db"], cfg)
    finally:
        load_all.cache_clear()
    assert [row["step"] for row in est["rows"]] == ["AI notes reader", "AI adviser"]
    assert est["total"] >= 0 and "Estimated total" in est["text"]
    assert {name for name in sys.modules if name.startswith(("anthropic", "openai", "google.genai"))} == before


def test_the_open_data_page_renders_for_the_data_admin(built, app_as):
    at = app_as("sam")  # the data admin: Open data is the only page
    assert not at.exception and not at.error
    assert "Open data" in "\n".join(h.value for h in at.subheader)
    assert "Add to the account list" in [b.label for b in at.button]
    assert [t.label for t in at.tabs] == ["Add files to the list", "Data health"]
    body = "\n".join(x.value for x in at.markdown)
    assert "Data quality" in body and "Failure modes" in body
    # the three companies that are not on the target list have no owner, and the page says who sees them
    assert "3 companies name no account leader, so only management sees them" in body


def test_opened_data_sets_are_listed_and_can_be_deleted_but_nothing_else_can(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    runs_dir = tmp_path / "supplied"
    a = open_data.copy_folder(PROJECT / "practice" / "stranger", runs_dir=runs_dir)
    b = open_data.copy_folder(PROJECT / "practice" / "inbox", runs_dir=runs_dir)
    open_data.open_folder(a)
    open_data.open_folder(b)
    runs = open_data.list_runs(runs_dir)
    assert [r["label"] for r in runs] == ["inbox", "stranger"]  # newest first
    assert all(r["built"] and r["db"].exists() and r["page"].exists() for r in runs)
    assert "Call notes.csv" in runs[1]["files"]
    open_data.delete_run(runs[1]["root"], runs_dir=runs_dir)
    assert [r["label"] for r in open_data.list_runs(runs_dir)] == ["inbox"]
    assert not a.parent.exists() and b.parent.exists()
    # nothing outside supplied/ can be deleted this way: not the demo data, not a parent folder, not a file
    for bad in (PROJECT / "data", runs_dir, runs_dir.parent, b.parent / "out" / "calder_abm.db"):
        with pytest.raises(open_data.OpenDataError):
            open_data.delete_run(bad, runs_dir=runs_dir)
    assert (PROJECT / "data" / "raw").exists() and b.parent.exists()
