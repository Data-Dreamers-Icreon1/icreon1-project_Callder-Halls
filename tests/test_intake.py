"""One command on a messy practice folder. The demonstration stays untouched."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from calder_abm.db import connect
from calder_abm.intake import IntakeError, run
from calder_abm.paths import PROJECT
from calder_abm.util import loads

INBOX = PROJECT / "practice" / "inbox"


def _run_practice(tmp_path: Path) -> tuple[str, Path]:
    folder = tmp_path / "inbox"
    shutil.copytree(INBOX, folder)
    out = tmp_path / "out"
    report = run(folder, out)
    return report, out


def _assessment(conn, name: str, review: str):
    row = conn.execute(
        """
        SELECT s.stage, s.priority_score, s.priority_json, s.flags_json
        FROM account_assessments s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = ? AND s.review_date = ?
        """,
        (name, review),
    ).fetchone()
    assert row is not None, (name, review)
    detail = loads(row["priority_json"])
    ids = {item["id"]: item for item in detail["components"]}
    return row, ids


def test_the_practice_folder_reports_each_problem(tmp_path):
    report, out = _run_practice(tmp_path)
    assert "This run did not use the demonstration files." in report
    assert "accounts_export.csv: read as the target list." in report
    assert "Northline Metals appeared again. The extra row was not used." in report
    assert "deals.csv: read as opportunities." in report
    assert "deals.csv: the fee column is missing. Fees were not filled in." in report
    assert "later_deals.csv: the fee column is missing. Fees were not filled in." in report
    assert 'the date "April 26, 2026" is not YYYY-MM-DD. That row was not used.' in report
    assert "notes.txt: not a supported file. Only CSV exports and Excel workbooks (.xlsx) are read." in report
    assert "mystery.csv: not recognised: none of its headings match a supported export. It was not read." in report
    assert "3 companies on the list." in report
    assert "profile fields were blank" in report
    assert "A blank field was not filled with a guess." in report
    assert "a client status was mapped, not guessed" in report
    assert "a deal row had no stage" in report
    assert "The demonstration database and the demonstration page were not changed." in report
    assert "ABC Corp" not in report
    assert (out / "run_report.txt").read_text(encoding="utf-8") == report
    page = (out / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    assert "Northline Metals" in page
    assert "Plover Glass" in page
    assert "Quarry Side Clinic" in page
    assert "ABC Corp" not in page
    assert "Stage guide: 60 (Proposal)." in page
    assert "Actively progressing" not in page
    assert "fee not recorded" in page


def test_scores_follow_the_records_that_had_arrived(tmp_path):
    _report, out = _run_practice(tmp_path)
    conn = connect(out / "calder_abm.db")
    names = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts ORDER BY account_name")]
    assert names == ["Northline Metals", "Plover Glass", "Quarry Side Clinic"]

    north_early, north_early_points = _assessment(conn, "Northline Metals", "2026-05-12")
    north_late, north_late_points = _assessment(conn, "Northline Metals", "2026-11-11")
    assert north_early["stage"] == "Active Conversation"
    assert north_late["stage"] == "Proposal / RFP"
    assert "PRI-FEE-GOAL" not in north_early_points
    assert "PRI-FEE-GOAL" not in north_late_points
    assert north_early_points["PRI-FEE-NONE"]["points"] == 0
    assert "360,000" not in north_late_points["PRI-FEE-NONE"]["text"]
    assert "%" not in north_late["priority_json"]

    quarry_early, quarry_early_points = _assessment(conn, "Quarry Side Clinic", "2026-05-12")
    quarry_late, quarry_late_points = _assessment(conn, "Quarry Side Clinic", "2026-11-11")
    assert "PRI-FEE-GOAL" not in quarry_early_points
    assert quarry_early_points["PRI-FEE-NONE"]["points"] == 0
    assert quarry_late_points["PRI-FEE-GOAL"]["points"] == 18
    assert "360,000" in quarry_late_points["PRI-FEE-GOAL"]["text"]

    plover = conn.execute(
        """
        SELECT annual_revenue, employee_count, geography, tech_budget, company_size
        FROM accounts WHERE account_name = 'Plover Glass'
        """
    ).fetchone()
    assert all(value in (None, "") for value in plover)
    blanks = conn.execute(
        "SELECT COUNT(*) AS n FROM data_quality_issues WHERE issue_code = 'MISSING_PROFILE'"
    ).fetchone()["n"]
    assert blanks == 5

    bad = conn.execute(
        """
        SELECT COUNT(*) AS n FROM signals s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Northline Metals'
          AND (s.occurred_at LIKE 'March%' OR s.occurred_at = '2026-04-26')
        """
    ).fetchone()["n"]
    assert bad == 0
    kept = conn.execute(
        """
        SELECT s.signal_type, s.occurred_at FROM signals s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Northline Metals' AND s.signal_type = 'discovery_meeting'
        ORDER BY s.occurred_at
        """
    ).fetchall()
    assert [(row["signal_type"], row["occurred_at"]) for row in kept] == [
        ("discovery_meeting", "2026-03-24"),
        ("discovery_meeting", "2026-04-12"),
        ("discovery_meeting", "2026-10-13"),
    ]

    proposal = conn.execute(
        """
        SELECT attributes_json FROM records
        WHERE record_type = 'proposal' AND account_name = 'Northline Metals'
        """
    ).fetchone()
    assert "360000" in proposal["attributes_json"]
    north_fee = conn.execute(
        "SELECT fee FROM opportunities WHERE opportunity_id = 'NL-1'"
    ).fetchone()
    assert int(north_fee["fee"] or 0) == 0
    quarry_fee = conn.execute(
        "SELECT fee, opened_at FROM opportunities WHERE opportunity_id = 'QS-1'"
    ).fetchone()
    assert quarry_fee["opened_at"] == "2026-01-12"
    assert int(quarry_fee["fee"]) == 360000
    from calder_abm.opportunity_view import lines_for

    quarry_id = conn.execute(
        "SELECT account_id FROM accounts WHERE account_name = 'Quarry Side Clinic'"
    ).fetchone()["account_id"]
    north_id = conn.execute(
        "SELECT account_id FROM accounts WHERE account_name = 'Northline Metals'"
    ).fetchone()["account_id"]
    early_lines = lines_for(conn, quarry_id, "2026-05-12")
    late_lines = lines_for(conn, quarry_id, "2026-11-11")
    assert early_lines and early_lines[0]["fee"] is None
    assert late_lines[0]["fee"] == 360000
    assert lines_for(conn, north_id, "2026-05-12") == []
    assert lines_for(conn, north_id, "2026-11-11")[0]["fee"] is None
    texts = [
        row["text"]
        for row in conn.execute(
            """
            SELECT s.text FROM statements s
            JOIN accounts a ON a.account_id = s.account_id
            WHERE a.account_name = 'Quarry Side Clinic'
            """
        )
    ]
    assert texts
    assert all("a later stage" not in text for text in texts)
    assert any(text.startswith("Unknown (UNK-CRM-STAGE).") and "no stage" in text for text in texts)
    conn.close()


def test_the_demonstration_folder_is_refused(tmp_path):
    demo = PROJECT / "data" / "raw"
    db = PROJECT / "data" / "calder_abm.db"
    page = PROJECT / "data" / "Calder-Hollis-Partner-View.html"
    before_db = db.read_bytes() if db.exists() else None
    before_page = page.read_bytes() if page.exists() else None
    with pytest.raises(IntakeError, match="This is the demonstration folder"):
        run(demo, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    if before_db is None:
        assert not db.exists()
    else:
        assert db.read_bytes() == before_db
    if before_page is None:
        assert not page.exists()
    else:
        assert page.read_bytes() == before_page


def test_an_empty_folder_builds_nothing(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(IntakeError, match="No usable rows"):
        run(empty, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    assert "generate" not in (PROJECT / "calder_abm" / "intake.py").read_text(encoding="utf-8")


def _write(folder: Path, name: str, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")


def test_a_rejected_run_keeps_the_last_database(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,First Co\n")
    run(folder, out)
    before_db = (out / "calder_abm.db").read_bytes()
    before_page = (out / "Calder-Hollis-Partner-View.html").read_bytes()
    before_report = (out / "run_report.txt").read_text(encoding="utf-8")
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,Alpha Co\nR1,Beta Co\n")
    with pytest.raises(IntakeError, match='account id "R1"'):
        run(folder, out)
    assert (out / "calder_abm.db").read_bytes() == before_db
    assert (out / "Calder-Hollis-Partner-View.html").read_bytes() == before_page
    assert (out / "run_report.txt").read_text(encoding="utf-8") == before_report
    conn = connect(out / "calder_abm.db")
    names = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts")]
    conn.close()
    assert names == ["First Co"]


def test_a_failed_build_does_not_replace_the_last_result(tmp_path, monkeypatch):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,First Co\n")
    run(folder, out)
    before_db = (out / "calder_abm.db").read_bytes()
    before_page = (out / "Calder-Hollis-Partner-View.html").read_bytes()

    def boom(*_args, **_kwargs):
        raise sqlite3.IntegrityError("UNIQUE constraint failed: accounts.account_id")

    monkeypatch.setattr("calder_abm.pipeline._build", boom)
    _write(folder, "accounts_export.csv", "Account ID,Company\nR9,Other Co\n")
    with pytest.raises(IntakeError, match="previous result was left as it was"):
        run(folder, out)
    assert (out / "calder_abm.db").read_bytes() == before_db
    assert (out / "Calder-Hollis-Partner-View.html").read_bytes() == before_page
    conn = connect(out / "calder_abm.db")
    names = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts")]
    conn.close()
    assert names == ["First Co"]


def test_a_blank_receipt_date_does_not_earn_fee_points(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,North Co\n")
    _write(
        folder,
        "deals.csv",
        "Company,Opportunity ID,Opportunity,Date,Received,Amount\nNorth Co,D1,Review,2026-04-12,,360000\n",
    )
    report = run(folder, out)
    assert "a row is missing received_at" in report
    assert "A blank field was not filled with a guess." in report
    conn = connect(out / "calder_abm.db")
    _row, points = _assessment(conn, "North Co", "2026-05-12")
    assert "PRI-FEE-GOAL" not in points
    deals = conn.execute("SELECT COUNT(*) AS n FROM records WHERE record_type = 'opportunity'").fetchone()["n"]
    conn.close()
    assert deals == 0


def test_conflicting_headings_are_not_merged(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(
        folder,
        "accounts_export.csv",
        "Account ID,Company,company_name,Website\n"
        "R1,Correct Co,Wrong Co,correct.example\n"
        "R2,Kept Co,Kept Co,kept.example\n",
    )
    report = run(folder, out)
    assert "the headings disagree" in report
    assert 'Company is "Correct Co"' in report
    assert 'company_name is "Wrong Co"' in report
    conn = connect(out / "calder_abm.db")
    names = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts ORDER BY account_name")]
    conn.close()
    assert names == ["Kept Co"]


def test_dates_must_be_exact_calendar_days(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Company\nNorth Co\n")
    _write(
        folder,
        "meetings.csv",
        "Company,Activity,When,Received\n"
        "North Co,discovery_meeting,20260301,2026-04-12\n"
        "North Co,discovery_meeting,2026-04-12trailing,2026-04-12\n"
        "North Co,discovery_meeting,2026-04-12,2026-04-12\n",
    )
    report = run(folder, out)
    assert 'the date "20260301" is not YYYY-MM-DD' in report
    assert 'the date "2026-04-12trailing" is not YYYY-MM-DD' in report
    conn = connect(out / "calder_abm.db")
    kept = conn.execute(
        """
        SELECT occurred_at FROM signals
        WHERE signal_type = 'discovery_meeting'
        ORDER BY occurred_at
        """
    ).fetchall()
    conn.close()
    assert [row["occurred_at"] for row in kept] == ["2026-04-12"]


def test_a_failed_page_replace_keeps_every_output(tmp_path, monkeypatch):
    _replace_fails_after_a_good_run(tmp_path, monkeypatch, "Calder-Hollis-Partner-View.html")


def test_a_failed_report_replace_keeps_every_output(tmp_path, monkeypatch):
    _replace_fails_after_a_good_run(tmp_path, monkeypatch, "run_report.txt")


def _replace_fails_after_a_good_run(tmp_path, monkeypatch, blocked_name: str, persistent: bool = False) -> None:
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,First Co\n")
    run(folder, out)
    before = {
        name: (out / name).read_bytes()
        for name in ("calder_abm.db", "Calder-Hollis-Partner-View.html", "run_report.txt")
    }
    _write(folder, "accounts_export.csv", "Account ID,Company\nR2,Replacement Co\n")
    real = os.replace

    def wrapped(src, dst):
        if Path(dst).name == blocked_name and (persistent or "calder-prev" not in Path(src).name):
            raise PermissionError("locked")
        return real(src, dst)

    monkeypatch.setattr("calder_abm.publish.os.replace", wrapped)
    with pytest.raises(IntakeError, match="previous result was left as it was"):
        run(folder, out)
    for name, blob in before.items():
        assert (out / name).read_bytes() == blob
    assert list(out.glob(".*.calder-prev")) == []
    conn = connect(out / "calder_abm.db")
    names = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts")]
    conn.close()
    assert names == ["First Co"]


def test_a_deal_file_without_an_opportunity_id_is_not_called_used(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,Tern Works\n")
    _write(
        folder,
        "deals.csv",
        "Company,Opportunity,Stage,Date,Received,Amount\nTern Works,Controls review,Proposal / RFP,2026-03-15,2026-03-15,410000\n",
    )
    report = run(folder, out)
    assert "Missing opportunity_id" in report
    assert "nothing was filled in" in report
    assert "deals.csv: 1 row used" not in report
    conn = connect(out / "calder_abm.db")
    deals = conn.execute("SELECT COUNT(*) AS n FROM opportunities").fetchone()["n"]
    _row, points = _assessment(conn, "Tern Works", "2026-05-12")
    conn.close()
    assert deals == 0
    assert "PRI-FEE-GOAL" not in points


def test_a_later_fee_does_not_ask_for_a_second_quote_early(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,Kestrel Bank\n")
    _write(
        folder,
        "deals.csv",
        "Company,Opportunity ID,Opportunity,Stage,Date,Received,Amount\n"
        "Kestrel Bank,KB-1,Controls review,Proposal / RFP,2026-02-21,2026-02-21,\n"
        "Kestrel Bank,KB-1,Controls review,Proposal / RFP,2026-07-13,2026-07-13,400000\n",
    )
    _write(
        folder,
        "proposals_export.csv",
        "Company,Opportunity ID,Date,Received,Event,Detail\n"
        "Kestrel Bank,KB-1,2026-03-29,2026-03-29,sent,Proposal sent.\n",
    )
    _write(
        folder,
        "meetings.csv",
        "Company,Activity,When,Received\n"
        "Kestrel Bank,discovery_meeting,2026-10-13,2026-10-13\n",
    )
    run(folder, out)
    conn = connect(out / "calder_abm.db")
    early = "\n".join(_spoken(conn, "Kestrel Bank", "2026-05-12"))
    late = "\n".join(_spoken(conn, "Kestrel Bank", "2026-11-11"))
    early_row, _points = _assessment(conn, "Kestrel Bank", "2026-05-12")
    late_row, _late_points = _assessment(conn, "Kestrel Bank", "2026-11-11")
    conn.close()
    question = "A second quote is required above $250,000. Has it been received?"
    assert question not in early
    assert "400,000" not in early
    assert "$" not in early
    assert int(loads(early_row["flags_json"]).get("fee") or 0) == 0
    assert question in late
    assert int(loads(late_row["flags_json"]).get("fee") or 0) == 400000


def _spoken(conn, name: str, review: str) -> list[str]:
    lines = [
        row["text"]
        for row in conn.execute(
            """
            SELECT s.text FROM statements s
            JOIN accounts a ON a.account_id = s.account_id
            WHERE a.account_name = ? AND s.review_date = ?
            """,
            (name, review),
        )
    ]
    lines.extend(
        row["reason"]
        for row in conn.execute(
            """
            SELECT r.reason FROM recommendations r
            JOIN accounts a ON a.account_id = r.account_id
            WHERE a.account_name = ? AND r.review_date = ?
            """,
            (name, review),
        )
    )
    lines.extend(
        row["detail"]
        for row in conn.execute(
            """
            SELECT detail FROM failure_modes
            WHERE account_name = ? AND review_date = ?
            """,
            (name, review),
        )
    )
    return lines


def test_a_discovery_fee_that_arrives_later_is_not_called_zero_or_smaller(tmp_path):
    folder = tmp_path / "inbox"
    out = tmp_path / "out"
    _write(folder, "accounts_export.csv", "Account ID,Company\nR1,Harbor Clinic\n")
    _write(
        folder,
        "deals.csv",
        "Company,Opportunity ID,Opportunity,Stage,Date,Received,Amount,signal_hint\n"
        "Harbor Clinic,HC-1,Paid discovery,Signed Agreement,2025-09-12,2025-09-12,,signed\n"
        "Harbor Clinic,HC-1,Paid discovery,Signed Agreement,2026-01-12,2026-01-12,60000,signed\n"
        "Harbor Clinic,HC-2,Follow-on review,Proposal / RFP,2025-10-13,2025-10-13,,\n",
    )
    run(folder, out)
    conn = connect(out / "calder_abm.db")
    early = _note(conn, "Harbor Clinic", "2025-11-11")
    late = _note(conn, "Harbor Clinic", "2026-05-12")
    early_total = _summary_line(conn, "2025-11-11", "signed_value")
    late_total = _summary_line(conn, "2026-05-12", "signed_value")
    conn.close()
    assert "an unrecorded fee" in early
    assert "$0" not in early
    assert "smaller discovery" not in early
    assert "$60,000" in late
    assert "The smaller discovery is not the goal-sized engagement." in late
    assert "60,000" not in early_total
    assert "60,000" not in late_total


def _note(conn, name: str, review: str) -> str:
    row = conn.execute(
        """
        SELECT s.land_expand_note
        FROM account_assessments s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = ? AND s.review_date = ?
        """,
        (name, review),
    ).fetchone()
    assert row is not None, (name, review)
    return row["land_expand_note"] or ""


def _summary_line(conn, review: str, key: str) -> str:
    row = conn.execute(
        "SELECT text FROM executive_summary WHERE review_date = ? AND item_key = ?",
        (review, key),
    ).fetchone()
    assert row is not None, (review, key)
    return row["text"]


def test_a_page_that_keeps_failing_leaves_the_old_page_in_place(tmp_path, monkeypatch):
    _replace_fails_after_a_good_run(tmp_path, monkeypatch, "Calder-Hollis-Partner-View.html", persistent=True)


def test_a_strangers_exports_are_recognised_by_their_headings(tmp_path, monkeypatch):
    """Files named as HubSpot and Salesforce name them, with their own headings, stage words and activity words."""
    import shutil

    from calder_abm import intake
    from calder_abm.db import connect

    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "exports"
    shutil.copytree(PROJECT / "practice" / "stranger", folder)
    report = intake.run(folder, tmp_path / "out")
    for name, kind in (
        ("HubSpot companies.csv", "the target list"),
        ("Salesforce opportunities.csv", "opportunities"),
        ("Activities export.csv", "activities"),
        ("Proposal tracker.csv", "proposals"),
        ("Call notes.csv", "notes"),
    ):
        assert f"{name}: read as {kind}, recognised by its headings." in report, name
    assert 'the date "06/30/2026" is not YYYY-MM-DD' in report
    assert "Brightwater Foods appeared again" in report
    # the report names what the rules did not know, in plain words, and says where to map it
    assert "an activity type the rules do not know made no signal: 'Call', 'Email'. If one should count, add it to value_aliases" in report
    assert "UNKNOWN_ACTIVITY_TYPE" not in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        types = {(row[0], row[1]) for row in conn.execute("SELECT a.account_name, s.signal_type FROM signals s JOIN accounts a ON a.account_id = s.account_id")}
        # words in other spellings became the words the rules know
        assert ("Brightwater Foods", "discovery_meeting") in types   # "Meeting - Discovery"
        assert ("Brightwater Foods", "proposal_sent") in types       # "proposal_sent" in a Status column
        assert ("Kestrel Logistics", "shortlist") in types
        assert ("Orchard Health Partners", "opportunity_lost") in types  # "Closed Lost" in a Deal Stage column
        # a stage that is not closed stays a claim and makes no outcome
        assert ("Kestrel Logistics", "agreement_signed") not in types and ("Kestrel Logistics", "opportunity_lost") not in types
        # words the rules do not know are logged, never guessed
        unknown = {row[0] for row in conn.execute("SELECT detail FROM data_quality_issues WHERE issue_code = 'UNKNOWN_ACTIVITY_TYPE'")}
        assert any("'Call'" in d for d in unknown) and any("'Email'" in d for d in unknown)
        assert not any(("Brightwater Foods", t) in types for t in ("meeting_decider", "meeting_staff"))
        # the notes were read by the phrase list and all four were missed on purpose: that is the AI reader's job
        assert conn.execute("SELECT COUNT(*) FROM notes_findings WHERE category = 'unmatched'").fetchone()[0] == 4
        assert conn.execute("SELECT COUNT(*) FROM notes_findings WHERE category = 'matched'").fetchone()[0] == 0
    finally:
        conn.close()


def test_a_file_whose_headings_fit_two_kinds_or_none_is_refused_with_a_reason(tmp_path, monkeypatch):
    from calder_abm import intake

    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "exports"
    folder.mkdir()
    (folder / "Accounts.csv").write_text("Company name,Industry\nAcme Widgets,Widgets\n", encoding="utf-8")
    (folder / "Something.csv").write_text("Company,Date,Received,Opportunity ID\nAcme Widgets,2026-02-12,2026-02-12,X-1\n", encoding="utf-8")
    (folder / "Nothing.csv").write_text("foo,bar\n1,2\n", encoding="utf-8")
    report = intake.run(folder, tmp_path / "out")
    assert "Accounts.csv: read as the target list, recognised by its headings." in report
    assert "Something.csv: its headings fit" in report and "equally well" in report and "It was not read." in report
    assert "Nothing.csv: not recognised: none of its headings match a supported export. It was not read." in report


def test_what_a_tired_person_saves_is_read_or_refused_with_its_reason(tmp_path):
    """test-intake, November 26, 2026 (H5, H10, H17, D01): each of these was read wrongly, or refused for the wrong
    reason, and nothing said so."""
    from calder_abm.intake import screen

    folder = tmp_path / "in"
    _write(folder, "Companies.csv", "Company name,Website URL,Lifecycle stage,Industry,Company owner\n"
           "Harbor Point Bank Inc,harborpoint.example,Prospect,Banking,Daniel Reyes\n"
           "Harbor Point Bank Corp,harborpoint-corp.example,Prospect,Banking,Daniel Reyes\n"
           "Acme Widgets, Inc,acmewidgets.example,Prospect,Manufacturing,Daniel Reyes\n"
           "Quiet Hill Foods,quiethill.example,Prospect,Food,Daniel Reyes\n")
    _write(folder, "Deals.csv", "Account Name;Opportunity Name;Opportunity ID;Deal Stage;Close Date;Last Modified;Amount (USD);Type\n"
           "Quiet Hill Foods;AI controls review;OPP-Q1;Proposal;2026-11-02;2026-11-02;410.000;New\n"
           "Quiet Hill Foods;AI controls review;OPP-Q2;Proposal;2026-11-03;2026-11-03;410000;New\n")
    _write(folder, "Call notes.csv", "Account,Contact,Title,Date,Entered,Note,Author\n"
           f'Quiet Hill Foods,Ann Lee,CFO,2026-11-04,2026-11-04,"{"A long note. " * 12000}",Partner\n')
    tables = {table["name"]: table for table in screen(folder)}
    companies, deals, notes = tables["Companies.csv"], tables["Deals.csv"], tables["Call notes.csv"]
    # D01: the line says which name the row was read as, not that the other name "appeared again"
    assert "- Companies.csv: 'Harbor Point Bank Corp' was read as Harbor Point Bank Inc, which came earlier in these files. The extra row was not used." in companies["lines"]
    # H10: an unquoted comma made "Inc" the website and "Manufacturing" the owner; the row is refused with the reason
    assert "- Companies.csv: a row has more values than the table has headings, so its columns would shift. A comma inside a value needs quotes. That row was not used." in companies["lines"]
    assert (companies["rows_used"], companies["rows_not_used"]) == (2, 2)
    # H5: "410.000" was read as $410; a dot before three digits is never guessed
    assert '- Deals.csv: the fee "410.000" has a dot before three digits, which may mark thousands. It was left blank: write it as 410000 or 410,000.' in deals["lines"]
    assert deals["rows_used"] == 2
    # H17: a note longer than 131,072 characters made the whole file "could not be read as CSV"
    assert notes["kind"] == "notes.csv" and notes["rows_used"] == 1


def test_a_size_written_with_a_dollar_sign_is_read_and_a_name_the_matching_cannot_read_is_said(tmp_path, monkeypatch):
    """test-intake H6 and A19 (November 26, 2026): "$1,200,000,000" and "2,400" were stored as nothing with no word,
    and a note for "АВС Corp" (Cyrillic letters) was left unlinked and not logged."""
    import sqlite3

    from calder_abm.intake import run

    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", "Company name,Website URL,Lifecycle stage,Industry,Annual Revenue (USD),Number of Employees,Tech budget,Company owner\n"
           'Quiet Hill Foods,quiethill.example,Prospect,Food,"$1,200,000,000","2,400",about 50,Daniel Reyes\n'
           "東京精密工業,tokyo-seimitsu.example,Prospect,Manufacturing,1.2B,800,,Daniel Reyes\n")
    _write(folder, "Call notes.csv", "Account,Contact,Title,Date,Entered,Note,Author\n"
           "АВС Corp,Ann Lee,CFO,2026-11-04,2026-11-04,They gave a verbal yes.,Partner\n"
           "東京精密工業,Ken Sato,CFO,2026-11-05,2026-11-05,Left a voicemail.,Partner\n")
    report = run(folder, tmp_path / "out")
    conn = sqlite3.connect(tmp_path / "out" / "calder_abm.db")
    try:
        sizes = {row[0]: row[1:] for row in conn.execute("SELECT account_name, annual_revenue, employee_count, tech_budget FROM accounts")}
        assert sizes["Quiet Hill Foods"] == (1200000000, 2400, None) and sizes["東京精密工業"][:2] == (1200000000, 800)
        issues = [row[0] for row in conn.execute("SELECT detail FROM data_quality_issues WHERE issue_code IN ('UNREADABLE_PROFILE', 'UNMATCHED') ORDER BY issue_id")]
    finally:
        conn.close()
    assert "The technology budget 'about 50' of Quiet Hill Foods could not be read as a number. It was left blank." in issues
    for name in ("АВС Corp", "東京精密工業"):
        assert f"The company name '{name}' has no letter or digit the matching reads (a to z, 0 to 9), so the row was not linked to a company." in issues
    assert "a company size on the target list could not be read as a number and was left blank" in report


def test_a_meetings_file_short_one_heading_is_not_read_as_a_list_of_companies(tmp_path):
    """test-intake A20 (November 26, 2026): without its "Logged" column, a meetings file was read as the target list,
    so its meetings were lost and its companies were added with no owner. Now it is not read, and says what it lacks."""
    from calder_abm.intake import screen

    folder = tmp_path / "in"
    _write(folder, "Meetings.csv", "Company name,Activity Type,Activity Date,Subject,Contact,Title\n"
           "Drumlin Foods,Meeting - Discovery,2026-11-12,Scoping,Lee Park,CFO\n"
           "Quarry Lane Dental,Meeting - Discovery,2026-11-12,Scoping,Ann Reed,CFO\n")
    (table,) = screen(folder)
    assert table["kind"] == "" and table["nearest"] == "crm_activities.csv" and table["missing"] == ["received_at"]
    assert "Its headings come closest to activities" in table["lines"][0]
    # a real list of companies is still a list of companies, however few its headings
    _write(folder, "Meetings.csv", "Company name,Industry\nDrumlin Foods,Food\n")
    assert screen(folder)[0]["kind"] == "target_accounts.csv"
