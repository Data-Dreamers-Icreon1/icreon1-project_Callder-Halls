"""The one account list: files added on the Open data page join the demonstration list. No network."""

from __future__ import annotations

import csv
import html
import shutil
import sqlite3
from pathlib import Path

import pytest
from calder_abm.paths import PROJECT
from dashboard import book, open_data

DECISIONS = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
ACTIONS = "account_id, review_date, action_id, title, who, channel, reason"
SUPPORTED = ["target_accounts.csv", "crm_opportunities.csv", "crm_activities.csv", "proposals.csv", "notes.csv"]


def _rows(db: Path, sql: str) -> set:
    conn = sqlite3.connect(db)
    try:
        return set(conn.execute(sql).fetchall())
    finally:
        conn.close()


def _decisions(db: Path, ids: set[str] | None = None) -> set:
    rows = _rows(db, f"SELECT {DECISIONS} FROM account_assessments") | {("action",) + row for row in _rows(db, f"SELECT {ACTIONS} FROM recommendations")}
    if ids is None:
        return rows
    return {row for row in rows if (row[1] if row[0] == "action" else row[0]) in ids}


def _demo_ids(built) -> set[str]:
    return {row[0] for row in _rows(built / "calder_abm.db", "SELECT account_id FROM accounts")}


def _add(runs: Path, folder: Path) -> Path:
    inbox = open_data.copy_folder(folder, runs_dir=runs)
    open_data.open_folder(inbox)
    return inbox


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def test_with_no_files_added_the_dashboard_reads_the_demonstration(built, tmp_path):
    runs = tmp_path / "supplied"
    assert book.current_db(runs) == built / "calder_abm.db"
    assert book.rebuild(runs) is None
    assert book.summary_line(runs) == "Showing the demonstration list."


def test_the_same_export_added_again_changes_nothing(built, tmp_path, monkeypatch):
    """Re-uploading the demonstration's own five files adds no row, and every decision is the demonstration's."""
    monkeypatch.setenv("CALDER_AI", "off")
    upload = tmp_path / "upload"
    upload.mkdir()
    for name in SUPPORTED:
        shutil.copy(built / "raw" / name, upload / name)
    runs = tmp_path / "supplied"
    _add(runs, upload)
    info = book.rebuild(runs)
    item = info["sets"][0]
    assert item["new"] == [] and item["added_rows"] == 0 and item["renamed"] == []
    assert len(item["matched"]) == 120
    assert book.current_db(runs) == book.book_db(runs)
    assert _decisions(book.book_db(runs)) == _decisions(built / "calder_abm.db")
    assert _rows(book.book_db(runs), "SELECT COUNT(*) FROM signals") == _rows(built / "calder_abm.db", "SELECT COUNT(*) FROM signals")
    assert _rows(book.book_db(runs), "SELECT COUNT(*) FROM data_quality_issues") == _rows(built / "calder_abm.db", "SELECT COUNT(*) FROM data_quality_issues")


def test_new_companies_join_the_list_marked_from_your_files_and_nothing_else_moves(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    runs = tmp_path / "supplied"
    inbox = _add(runs, PROJECT / "practice" / "stranger")
    info = book.rebuild(runs)
    db = book.book_db(runs)
    names = {row[0]: row[1] for row in _rows(db, "SELECT account_id, account_name FROM accounts")}
    added = {names[account_id] for account_id in info["from_files"]}
    assert added == {"Brightwater Foods", "Kestrel Logistics", "Orchard Health Partners"}
    assert set(info["from_files"].values()) == {"stranger"}
    # every demonstration company keeps every decision
    demo = _demo_ids(built)
    assert _decisions(db, demo) == _decisions(built / "calder_abm.db", demo)
    # and the added companies get the same decisions as when their files are read alone
    alone = inbox.parent / "out" / "calder_abm.db"
    by_name = "SELECT a.account_name, s.review_date, s.stage, s.trend, s.confidence, s.attention, s.priority_score, r.action_id FROM account_assessments s JOIN accounts a USING (account_id) LEFT JOIN recommendations r ON r.account_id = s.account_id AND r.review_date = s.review_date WHERE a.account_name IN ('Brightwater Foods', 'Kestrel Logistics', 'Orchard Health Partners')"
    assert _rows(db, by_name) == _rows(alone, by_name)
    assert "3 new companies" in book.summary_line(runs)
    # the list's offline page is written when it is asked for, not by every build (tests/test_speed.py)
    assert book.page_path(runs) == book.book_dir(runs) / "out" / "Calder-Hollis-Partner-View.html"
    assert (book.book_dir(runs) / "out" / "Calder-Hollis-Partner-View.html").exists()


def test_a_company_already_on_the_list_gets_the_new_records_under_its_own_name(built, tmp_path, monkeypatch):
    """Matched by web domain, with another spelling: no second ABC Corp, and the note joins ABC Corp's record."""
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "abc"
    _write(folder / "accounts_export.csv", ["Account Name", "Website", "Industry"], [["ABC Corporation Holdings", "https://www.abccorp.example/about", "Software"]])
    _write(
        folder / "Call notes.csv",
        ["Account", "Contact", "Title", "Date", "Entered", "Note", "Author", "Opportunity ID"],
        [["ABC Corporation Holdings", "Elena Voss", "CFO", "2026-11-01", "2026-11-02", "They need an AI controls review before the year is out.", "Engagement partner", "ACC-001-1"]],
    )
    runs = tmp_path / "supplied"
    _add(runs, folder)
    info = book.rebuild(runs)
    item = info["sets"][0]
    assert item["new"] == [] and item["matched"] == ["ABC Corp"] and item["joined"] == ["ABC Corp"]
    db = book.book_db(runs)
    assert _rows(db, "SELECT COUNT(*) FROM accounts WHERE account_name LIKE 'ABC Corp%'") == {(1,)}
    abc = next(iter(_rows(db, "SELECT account_id FROM accounts WHERE account_name = 'ABC Corp'")))[0]
    assert info["joined"] == {abc: [item["label"]]}
    assert _rows(db, "SELECT industry FROM accounts WHERE account_id = '%s'" % abc) == _rows(built / "calder_abm.db", "SELECT industry FROM accounts WHERE account_id = '%s'" % abc)
    found = _rows(db, f"SELECT COUNT(*) FROM signals WHERE account_id = '{abc}' AND occurred_at = '2026-11-01'")
    assert found == {(1,)}


def test_an_id_already_in_use_is_kept_with_a_suffix_and_logged(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "clash"
    _write(folder / "target_accounts.csv", ["account_id", "company_name", "website_domain"], [["ACC-001", "Juniper Grain Cooperative", "junipergrain.example"]])
    _write(folder / "deals.csv", ["Company", "Opportunity ID", "Opportunity", "Stage", "Date", "Received"], [["Juniper Grain Cooperative", "ACC-001-1", "Controls review", "Qualified Lead", "2026-06-12", "2026-06-12"]])
    _write(folder / "meetings.csv", ["Company", "Activity", "When", "Received", "Subject", "Person", "Role", "Opportunity ID"], [["Juniper Grain Cooperative", "discovery_meeting", "2026-06-13", "2026-06-13", "Discovery", "Ana Ruiz", "CFO", "ACC-001-1"]])
    runs = tmp_path / "supplied"
    _add(runs, folder)
    info = book.rebuild(runs)
    changes = {(c["what"], c["old"], c["new"]) for c in info["sets"][0]["renamed"]}
    assert ("account id", "ACC-001", "ACC-001-F1") in changes
    assert ("deal id", "ACC-001-1", "ACC-001-1-F1") in changes
    db = book.book_db(runs)
    assert _rows(db, "SELECT account_name FROM accounts WHERE account_id = 'ACC-001'") == {("ABC Corp",)}
    assert _rows(db, "SELECT account_name FROM accounts WHERE account_id = 'ACC-001-F1'") == {("Juniper Grain Cooperative",)}
    logged = _rows(db, "SELECT detail FROM data_quality_issues WHERE issue_code = 'SUPPLIED_ID_RENAMED'")
    assert len(logged) == 2 and all("already used" in row[0] for row in logged)
    demo = _demo_ids(built)
    assert _decisions(db, demo) == _decisions(built / "calder_abm.db", demo)


def test_delete_takes_the_files_off_the_list_and_builds_it_again(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    runs = tmp_path / "supplied"
    first = _add(runs, PROJECT / "practice" / "stranger")
    second = _add(runs, PROJECT / "practice" / "inbox")
    info = book.rebuild(runs)
    assert len(info["sets"]) == 2 and len(info["from_files"]) == 6
    # a data set opened before the rows were kept is read again from its copied files
    shutil.rmtree(first.parent / "out" / "rows")
    open_data.delete_run(second.parent, runs_dir=runs)
    info = book.rebuild(runs)
    assert [item["label"] for item in info["sets"]] == ["stranger"] and len(info["from_files"]) == 3
    open_data.delete_run(first.parent, runs_dir=runs)
    assert book.rebuild(runs) is None
    assert not book.book_dir(runs).exists()
    assert book.current_db(runs) == built / "calder_abm.db"


def test_the_list_folder_is_not_a_data_set_and_cannot_be_deleted_as_one(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    runs = tmp_path / "supplied"
    _add(runs, PROJECT / "practice" / "stranger")
    book.rebuild(runs)
    assert [run["label"] for run in open_data.list_runs(runs)] == ["stranger"]
    with pytest.raises(open_data.OpenDataError):
        open_data.delete_run(book.book_dir(runs), runs_dir=runs)


def test_tests_never_read_the_files_added_on_this_computer(built):
    assert open_data.runs_root() == built / "supplied"
    assert open_data.runs_root() != PROJECT / "supplied"


def test_the_dashboard_shows_one_list_with_the_added_companies_marked(built, monkeypatch, app_as, pipeline_table):
    monkeypatch.setenv("CALDER_AI", "off")
    inbox = _add(open_data.runs_root(), PROJECT / "practice" / "stranger")
    try:
        book.rebuild()
        at = app_as("anne")
        sidebar = "\n".join(row.value for row in at.sidebar.caption)
        assert "your files added" in sidebar
        at.radio[0].set_value("Pipeline").run()
        table = pipeline_table(at)
        assert len(table) == 126 and not at.main.dataframe  # every column is on the page: no grid that scrolls sideways
        assert set(table.loc[table["From your files"] == "stranger", "Company"]) == {"Brightwater Foods", "Kestrel Logistics", "Orchard Health Partners"}
        at.radio[0].set_value("Account").run()
        box = next(box for box in at.selectbox if "Brightwater Foods" in list(box.options))
        box.set_value("Brightwater Foods").run()
        assert not at.exception
        body = html.unescape("\n".join(row.value for row in at.markdown))
        assert "From your files: stranger" in body
        # the owner named in the added file decides which account leader sees the company
        owners = dict(zip(table["Company"], table["Account leader"]))
        assert owners["Brightwater Foods"] == "Maya Okafor" and owners["Kestrel Logistics"] == "Tom Becker"
        assert owners["Orchard Health Partners"] == "No owner named"
        mine = pipeline_table(app_as("maya", page="Pipeline"))
        assert len(mine) == 31 and "Brightwater Foods" in set(mine["Company"])
        assert set(mine.loc[mine["From your files"] == "stranger", "Company"]) == {"Brightwater Foods"}
        theirs = pipeline_table(app_as("daniel", page="Pipeline"))
        assert len(theirs) == 30 and not {"Brightwater Foods", "Kestrel Logistics", "Orchard Health Partners"} & set(theirs["Company"])
    finally:
        open_data.delete_run(inbox.parent)
        book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def test_the_account_page_leads_with_the_step_and_keeps_codes_for_the_team(built, app_as):
    at = app_as("daniel")  # ABC Corp's account leader
    at.radio[0].set_value("Account").run()
    assert not at.exception
    blocks = [html.unescape(row.value) for row in at.main.markdown]
    body = "\n".join(blocks)
    hero = next(block for block in blocks if 'class="ch-hero"' in block)
    assert "Offer the General Counsel a walkthrough of the terms." in hero and "Jordan Hale" in hero
    assert "A5" not in hero
    ask = next(block for block in blocks if "<h3>Questions to confirm before you call" in block)
    assert "Who else is in the process?" in ask and "UNK-" not in ask
    # identical outreach lines are said once, with a count
    facts = next(block for block in blocks if "Calder Hollis sent outreach on February 19, 2025" in block)
    assert facts.count("Calder Hollis sent outreach on February 19, 2025") == 1 and "(13 times)" in facts
    # above the fold: the step, three actions and the questions. Everything else is the proof, in one folded
    # section with a tab for each part
    assert [button.label for button in at.main.button] == ["Prepare the call", "Ask AI", "Write back what happened"]
    assert [e.label for e in at.main.expander] == ["Background and proof"]
    tabs = {tab.label: tab for tab in at.main.expander[0].tabs}
    assert list(tabs) == ["Time line", "People", "Tone", "Priority and profile", "How we got here", "Full history", "Facts", "For the team", "Forecast"]
    assert ask.count("<li>") <= 3 or 'class="ch-more"' in ask  # three questions at most, the rest one press away
    # no code outside the team tab
    inside_blocks = [html.unescape(row.value) for row in tabs["For the team"].markdown]
    outside = "\n".join(block for block in blocks if block not in inside_blocks)
    for code in ("(STG-", "(AI-READ)", "(UNK-", "Inferred (", "Known. ", "Q1", " R2"):
        assert code not in outside, code
    inside = "\n".join(inside_blocks)
    assert "A5" in inside and "STG-PROPOSAL" in inside
    # the trace still says traced is not verified, and the AI label stays where AI read a note
    assert any("How we got here" in html.unescape(row.value) for row in tabs["How we got here"].markdown)
    assert "Profile: Strong fit" in body
    assert "Decision makers (7)" in body


def test_a_set_opened_before_the_list_existed_joins_it_on_the_next_start(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    runs = tmp_path / "supplied"
    assert book.ensure(runs) is False
    inbox = _add(runs, PROJECT / "practice" / "stranger")
    shutil.rmtree(inbox.parent / "out" / "rows")  # as on November 8, before rows were kept
    assert book.ensure(runs) is True
    assert len(book.manifest(runs)["from_files"]) == 3
    assert book.ensure(runs) is False
    shutil.rmtree(inbox.parent)  # removed by hand
    assert book.ensure(runs) is True
    assert book.current_db(runs) == built / "calder_abm.db"
