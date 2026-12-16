"""The fixes from the November 14, 2026 inspection. Each test is one thing that used to go wrong.

The built-in demonstration must read exactly as before; the tests that use it say so.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.intake import run
from calder_abm.paths import PROJECT

LAST = "2026-11-11"
COMPANIES = "Company name,Website URL,Lifecycle stage,Industry,Company owner\n"
ACTIVITIES = "Account Name,Activity Type,Activity Date,Created,Subject,Contact,Title\n"
NOTES = "Account,Contact,Title,Date,Entered,Note,Author\n"
DEALS = "Account Name,Opportunity Name,Opportunity ID,Deal Stage,Close Date,Last Modified,Amount (USD),Type\n"


def _write(folder: Path, name: str, text: str, encoding: str = "utf-8") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(text.encode(encoding))


def _stage(conn, name: str, review: str = LAST) -> str:
    return conn.execute(
        "SELECT s.stage FROM account_assessments s JOIN accounts a ON a.account_id = s.account_id WHERE a.account_name = ? AND s.review_date = ?",
        (name, review),
    ).fetchone()["stage"]


# ----------------------------------------------------------------------------- notes that say no


@pytest.mark.parametrize(
    "sentence, phrase, expected",
    [
        ("We do not have a verbal yes yet.", "verbal yes", "denied"),
        ("It is not true that they said yes.", "they said yes", "denied"),
        ("We don’t have a verbal yes.", "verbal yes", "denied"),  # a curly apostrophe is still a denial
        ("The general counsel is reviewing the terms of a competitor's offer, not ours.", "the general counsel is reviewing the terms", "denied"),
        ("If the budget is approved, they will sign in March.", "the budget is approved", "conditional"),
        ("They asked whether the budget is approved.", "the budget is approved", "conditional"),
        ("They said yes.", "they said yes", ""),
        ("Last week they said yes.", "they said yes", ""),
        # a denial word inside the phrase is part of the phrase
        ("They are not interested.", "they are not interested", ""),
        ("The CFO left and a new CFO has not started.", "a new cfo has not started", ""),
        # a semicolon starts a new statement, as in the AI reader's checker
        ("No; they said yes.", "they said yes", ""),
    ],
)
def test_a_denied_or_conditional_phrase_is_not_a_fact(sentence, phrase, expected):
    from calder_abm.notes import guard_settings, held_back

    assert held_back(sentence, phrase, guard_settings(load_all())) == expected


def test_the_denial_words_are_the_ai_readers_own_list():
    from calder_abm.notes import guard_settings

    cfg = load_all()
    assert guard_settings(cfg)["denial"] == {word.lower() for word in cfg["ai_reader"]["negation_words"]}


def test_a_note_that_denies_a_step_moves_no_stage(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", COMPANIES + "Denied Co,denied.example,Prospect,Manufacturing,\nStated Co,stated.example,Prospect,Manufacturing,\nMaybe Co,maybe.example,Prospect,Manufacturing,\n")
    _write(
        folder,
        "Activities.csv",
        ACTIVITIES
        + "Denied Co,Meeting - Discovery,2026-10-01,2026-10-01,Scoping,Tom Ellery,General Counsel\n"
        + "Stated Co,Meeting - Discovery,2026-10-01,2026-10-01,Scoping,Ann Reed,General Counsel\n"
        + "Maybe Co,Meeting - Discovery,2026-10-01,2026-10-01,Scoping,Lee Park,General Counsel\n",
    )
    _write(
        folder,
        "Call notes.csv",
        NOTES
        + "Denied Co,Tom Ellery,General Counsel,2026-10-22,2026-10-22,We do not have a verbal yes yet.,Partner\n"
        + "Stated Co,Ann Reed,General Counsel,2026-10-22,2026-10-22,They said yes.,Partner\n"
        + '"Maybe Co",Lee Park,General Counsel,2026-10-22,2026-10-22,"If the budget is approved, they said yes to a start in March.",Partner\n',
    )
    run(folder, tmp_path / "out")
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        yes = {row[0] for row in conn.execute("SELECT a.account_name FROM signals s JOIN accounts a ON a.account_id = s.account_id WHERE s.signal_type = 'verbal_yes'")}
        assert yes == {"Stated Co"}
        assert _stage(conn, "Stated Co") == "Verbal Commitment"
        assert _stage(conn, "Denied Co") == "Active Conversation"
        assert _stage(conn, "Maybe Co") == "Active Conversation"
        held = {row["category"]: row["sentence"] for row in conn.execute("SELECT category, sentence FROM notes_findings WHERE category IN ('denied', 'conditional')")}
        assert held == {
            "denied": "We do not have a verbal yes yet.",
            "conditional": "If the budget is approved, they said yes to a start in March.",
        }
        # the page says a note was not counted, as an open question, and only for the companies it concerns
        asked = {row[0] for row in conn.execute("SELECT a.account_name FROM statements s JOIN accounts a ON a.account_id = s.account_id WHERE s.rule_id = 'UNK-DENIED' AND s.review_date = ?", (LAST,))}
        assert asked == {"Denied Co", "Maybe Co"}
        # a note that had not happened yet is not mentioned on an earlier date
        assert not conn.execute("SELECT COUNT(*) FROM statements WHERE rule_id = 'UNK-DENIED' AND review_date < ?", (LAST,)).fetchone()[0]
        # a held-back note is not handed to the AI reader as "unmatched"
        assert not conn.execute("SELECT COUNT(*) FROM notes_findings WHERE category = 'unmatched'").fetchone()[0]
    finally:
        conn.close()


def test_the_demonstration_notes_read_as_before(messy):
    counts = dict(messy.execute("SELECT category, COUNT(*) FROM notes_findings GROUP BY category").fetchall())
    assert counts == {"matched": 120, "hedged": 1, "unmatched": 13}
    assert not messy.execute("SELECT COUNT(*) FROM statements WHERE rule_id = 'UNK-DENIED'").fetchone()[0]


# ----------------------------------------------------------------------------- the downloadable page


def test_text_from_a_file_cannot_run_in_the_downloaded_page(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    evil = "Evil </script><script>window.__pwned=1</script> Corp"
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", COMPANIES + f'"{evil}",evil.example,Prospect,Manufacturing,\n')
    _write(folder, "Activities.csv", ACTIVITIES + f'"{evil}",Meeting - Discovery,2026-07-01,2026-07-01,"<img src=x onerror=alert(1)>",Tom Ellery,General Counsel\n')
    run(folder, tmp_path / "out")
    page = (tmp_path / "out" / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    shell = (PROJECT / "dashboard" / "partner_view" / "shell.html").read_text(encoding="utf-8")
    script = (PROJECT / "dashboard" / "partner_view" / "app.js").read_text(encoding="utf-8")
    # the page closes only the script tags the shell and the page's own code have: the data closes none
    assert page.count("</script>") == shell.count("</script>") + script.count("</script>")
    assert "<script>window.__pwned" not in page
    # and the name is still there, as data, exactly as it was written
    data = json.loads(re.search(r"<script>const DATA = (.*?);</script>\n<script>", page, re.DOTALL).group(1))
    assert evil in {row["name"] for row in data["accounts"]}


def test_the_committed_page_holds_no_text_that_closes_its_script(built):
    page = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    data = re.search(r"<script>const DATA = (.*?);</script>\n<script>", page, re.DOTALL).group(1)
    assert "<" not in data
    assert json.loads(data)["reviews"][-1] == LAST


# ----------------------------------------------------------------------------- a database from an older version


def test_a_database_carries_the_stamp_of_the_version_that_built_it(built, tmp_path):
    import shutil

    from calder_abm.db import build_stamp, is_current

    assert is_current(built / "calder_abm.db") and is_current(built / "calder_abm_clean.db")
    old = tmp_path / "old.db"
    shutil.copy2(built / "calder_abm.db", old)
    conn = sqlite3.connect(old)
    conn.execute("PRAGMA user_version = 0")  # what every database built before the stamp carries
    conn.commit()
    conn.close()
    assert not is_current(old)
    assert not is_current(tmp_path / "missing.db")
    assert build_stamp() == build_stamp() and build_stamp() > 0


def test_the_dashboard_names_an_old_database_instead_of_failing(built, app_as):
    from calder_abm.db import build_stamp

    db = built / "calder_abm.db"

    def stamp(value: int) -> None:
        conn = sqlite3.connect(db)
        conn.execute(f"PRAGMA user_version = {value}")
        conn.commit()
        conn.close()

    stamp(0)
    try:
        at = app_as("anne")
        assert not at.exception
        said = " ".join(item.value for item in at.error)
        assert "built by an older version of the tool" in said
        assert any("python -m calder_abm.pipeline" in block.value for block in at.code)
        assert not at.radio  # no page was opened on it
    finally:
        stamp(build_stamp())
    assert not app_as("anne").error


def test_the_start_script_builds_again_when_the_rules_changed():
    text = (PROJECT / "start.sh").read_text(encoding="utf-8")
    assert "python -m calder_abm.db data/calder_abm.db" in text
    assert "if [ ! -f data/calder_abm.db ]" not in text


# ----------------------------------------------------------------------------- what the Account page shows


def _account_blocks(at, name: str, review: str | None = None) -> list[str]:
    if review:
        at.sidebar.selectbox[0].set_value(review).run()
    at.radio[0].set_value("Account").run()
    next(box for box in at.main.selectbox if box.label == "Company").set_value(name).run()
    assert not at.exception
    return [html.unescape(row.value) for row in at.main.markdown]


def test_a_step_with_nothing_to_send_shows_no_channel(messy, built, app_as):
    channels = {row[0] for row in messy.execute("SELECT DISTINCT channel FROM recommendations")}
    assert "None" not in channels and "" in channels
    signed = messy.execute(
        "SELECT a.account_name FROM account_assessments s JOIN accounts a ON a.account_id = s.account_id WHERE s.review_date = ? AND s.stage = 'Signed Agreement' ORDER BY 1",
        (LAST,),
    ).fetchone()[0]
    hero = next(block for block in _account_blocks(app_as("anne"), signed) if 'class="ch-hero"' in block)
    assert "Nothing to chase" in hero and "the relationship partner" in hero
    assert "None" not in hero and " · " not in hero
    page = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    assert '"channel":"None"' not in page


def test_call_questions_are_not_asked_about_a_signed_or_lost_company(messy, app_as):
    def first(stage: str) -> str:
        return messy.execute(
            "SELECT a.account_name FROM account_assessments s JOIN accounts a ON a.account_id = s.account_id WHERE s.review_date = ? AND s.stage = ? ORDER BY 1",
            (LAST, stage),
        ).fetchone()[0]

    at = app_as("anne")
    for name in (first("Signed Agreement"), first("Lost")):
        assert not any("<h3>Questions to confirm before you call" in block for block in _account_blocks(at, name)), name
    # a live pursuit still gets its questions
    assert any("<h3>Questions to confirm before you call" in block for block in _account_blocks(at, "ABC Corp"))


def test_a_person_is_shown_once_a_record_names_them(messy, built, app_as):
    from dashboard.queries import contacts

    abc = messy.execute("SELECT account_id FROM accounts WHERE account_name = 'ABC Corp'").fetchone()[0]
    early = {row["person_name"] for row in contacts(messy, abc, "2025-05-12")}
    late = {row["person_name"] for row in contacts(messy, abc, LAST)}
    everyone = {row["person_name"] for row in contacts(messy, abc)}
    # Jordan Hale's first dated record is October 20, 2026
    assert "Jordan Hale" not in early and "Jordan Hale" in late and late == everyone
    # the contact list has no dates, so a person with no dated record stays on every date
    undated = everyone - {
        row[0] for row in messy.execute("SELECT DISTINCT person_name FROM signals WHERE account_id = ? AND person_name IS NOT NULL", (abc,))
    }
    assert undated and undated <= early
    # the Account page and the offline page follow the same rule
    blocks = "\n".join(_account_blocks(app_as("daniel"), "ABC Corp", "2025-05-12"))
    assert "Decision makers" in blocks and "Jordan Hale" not in blocks.split("Decision makers", 1)[1].split("</ul>", 1)[0]
    page = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"<script>const DATA = (.*?);</script>\n<script>", page, re.DOTALL).group(1))
    people = {row["name"]: row["first_known"] for row in data["details"][abc]["contacts"]}
    assert people["Jordan Hale"] == "2026-10-20" and "" in people.values()
    assert "person.first_known <= state.review" in page


# ----------------------------------------------------------------------------- files in another shape


def test_a_date_with_a_time_keeps_its_day_and_other_shapes_are_still_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", COMPANIES + "Northgate Foods,northgate.example,Prospect,Food,\n")
    _write(
        folder,
        "Activities.csv",
        ACTIVITIES
        + "Northgate Foods,Meeting - Discovery,2026-03-25 14:30:00,2026-03-25 14:30:00,Scoping,Priya Natarajan,Chief Financial Officer\n"
        + "Northgate Foods,Meeting - Discovery,2026-03-26T09:00:00Z,2026-03-26T09:00:00.000+05:30,Scoping,Priya Natarajan,Chief Financial Officer\n"
        + "Northgate Foods,Meeting - Discovery,25/03/2026,25/03/2026,Scoping,Priya Natarajan,Chief Financial Officer\n"
        + 'Northgate Foods,Meeting - Discovery,"Mar 27, 2026","Mar 27, 2026",Scoping,Priya Natarajan,Chief Financial Officer\n'
        + "Northgate Foods,Meeting - Discovery,2026-02-30 10:00:00,2026-02-30 10:00:00,Scoping,Priya Natarajan,Chief Financial Officer\n",
    )
    report = run(folder, tmp_path / "out")
    assert "Activities.csv: 4 dates carried a time of day. The day was kept as written and the time was dropped." in report
    assert "Activities.csv: 2 rows used. 3 rows not used." in report
    for refused in ("25/03/2026", "Mar 27, 2026", "2026-02-30 10:00:00"):
        assert f'the date "{refused}" is not YYYY-MM-DD. That row was not used.' in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        days = [row[0] for row in conn.execute("SELECT occurred_at FROM signals WHERE signal_type = 'discovery_meeting' ORDER BY 1")]
    finally:
        conn.close()
    assert days == ["2026-03-25", "2026-03-26"]


def test_a_fee_typed_with_a_sign_is_read_and_a_fee_that_is_not_a_number_is_named(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    from calder_abm.intake import _fee_number

    assert [_fee_number(text) for text in ("410000.00", "$410,000", "410,000", "410k", "1.2m", "USD 410,000")] == [
        "410000.00", "410000", "410000", "410000", "1200000", "410000",
    ]
    assert [_fee_number(text) for text in ("about 400k", "TBD", "410,00", "£410,000", "nan")] == [None, None, None, None, None]
    folder = tmp_path / "in"
    names = ["Fee One", "Fee Two", "Fee Three", "Fee Four"]
    _write(folder, "Companies.csv", COMPANIES + "".join(f"{name},,Prospect,Food,\n" for name in names))
    _write(
        folder,
        "Deals.csv",
        DEALS
        + 'Fee One,Review,F-1,Proposal / RFP,2026-05-26,2026-05-26,"$410,000",Fixed fee\n'
        + "Fee Two,Review,F-2,Proposal / RFP,2026-05-26,2026-05-26,410k,Fixed fee\n"
        + "Fee Three,Review,F-3,Proposal / RFP,2026-05-26,2026-05-26,410000.00,Fixed fee\n"
        + "Fee Four,Review,F-4,Proposal / RFP,2026-05-26,2026-05-26,to be agreed,Fixed fee\n",
    )
    report = run(folder, tmp_path / "out")
    assert "Deals.csv: 2 fees were written with a currency sign, commas or a k or m ending. The number was read." in report
    assert 'Deals.csv: the fee "to be agreed" could not be read as a dollar amount. It was left blank.' in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        said = {}
        for row in conn.execute("SELECT a.account_name, s.priority_json FROM account_assessments s JOIN accounts a ON a.account_id = s.account_id WHERE s.review_date = ?", (LAST,)):
            said[row["account_name"]] = " ".join(item["text"] for item in json.loads(row["priority_json"])["components"] if item["id"].startswith("PRI-FEE"))
    finally:
        conn.close()
    for name in names[:3]:
        assert "$410,000" in said[name], said[name]
    assert said["Fee Four"] == "No fee is on the file."


def test_a_file_saved_another_way_is_read_and_the_report_says_how(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    row = "Café Müller GmbH,cafe.example,Prospect,Food,\n"
    cases = [
        ("cp1252", COMPANIES + row, "cp1252", "not saved as UTF-8. It was read as Windows-1252"),
        ("utf16", COMPANIES + row, "utf-16", "saved as UTF-16. It was read that way."),
        ("semicolons", (COMPANIES + row).replace(",", ";"), "utf-8", "its columns are separated by semicolons. It was read that way."),
        ("tabs", (COMPANIES + row).replace(",", "\t"), "utf-8", "its columns are separated by tabs. It was read that way."),
    ]
    for name, text, encoding, said in cases:
        folder = tmp_path / name / "in"
        _write(folder, "Firmenliste.csv", text, encoding)
        report = run(folder, tmp_path / name / "out")
        assert f"Firmenliste.csv: {said}" in report, name
        assert "- Café Müller GmbH" in report, name


def test_a_file_that_is_not_text_is_refused_with_a_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", COMPANIES + "Plain Co,plain.example,Prospect,Food,\n")
    (folder / "target_accounts.csv").write_bytes(b"PK\x03\x04\x00\x00\x00\x08\x00binary\x00\x81\x8d")  # a spreadsheet renamed to .csv
    (folder / "Other.csv").write_bytes(b"\x00\x01\x02\x03")
    report = run(folder, tmp_path / "out")
    assert "target_accounts.csv: the file is not text this tool can read. Save it as CSV UTF-8 and add it again. It was not read." in report
    assert "Other.csv: the file is not text this tool can read." in report
    assert "- Plain Co" in report


def test_an_unknown_deal_stage_is_logged_and_two_changes_on_one_day_are_both_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _write(folder, "Companies.csv", COMPANIES + "Stage Co,,Prospect,Food,\nWon Co,,Prospect,Food,\n")
    _write(
        folder,
        "Deals.csv",
        DEALS
        + "Stage Co,Review,S-1,Proposal Sent,2026-05-26,2026-05-26,410000,Fixed fee\n"
        + "Stage Co,Review,S-1,Negotiation,2026-05-26,2026-05-26,410000,Fixed fee\n"
        + "Stage Co,Review,S-1,Negotiation,2026-05-26,2026-05-26,410000,Fixed fee\n"  # this one is a true copy
        + "Won Co,Review,W-1,Closed Won,2026-07-26,2026-07-26,410000,Fixed fee\n",
    )
    report = run(folder, tmp_path / "out")
    assert "2: a deal stage the rules do not know was kept as written and could not be compared with the evidence: 'Proposal Sent', 'Negotiation'." in report
    assert "'Negotiation'. If one should count" not in report  # there is no table to add a stage word to yet
    assert "UNKNOWN_DEAL_STAGE" not in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        stages = [json.loads(row[0]).get("crm_stage") for row in conn.execute("SELECT attributes_json FROM records WHERE record_type = 'opportunity' ORDER BY record_id")]
        copies = conn.execute("SELECT COUNT(*) FROM data_quality_issues WHERE issue_code = 'DUPLICATE_ROW'").fetchone()[0]
    finally:
        conn.close()
    assert stages == ["Proposal Sent", "Negotiation", "Closed Won"] and copies == 1


def test_the_demonstration_logs_no_unknown_deal_stage(messy):
    assert not messy.execute("SELECT COUNT(*) FROM data_quality_issues WHERE issue_code = 'UNKNOWN_DEAL_STAGE'").fetchone()[0]
    assert messy.execute("SELECT COUNT(*) FROM data_quality_issues WHERE issue_code = 'DUPLICATE_ROW'").fetchone()[0] == 40


# ----------------------------------------------------------------------------- records after the last review date


def _late_folder(folder: Path) -> None:
    _write(folder, "Companies.csv", COMPANIES + "Harbor Point Logistics,harborpoint.example,Prospect,Logistics,\nQuiet Co,quiet.example,Prospect,Food,\n")
    _write(
        folder,
        "Activities.csv",
        ACTIVITIES
        + "Harbor Point Logistics,Meeting - Discovery,2026-07-01,2026-07-01,Governance workshop,Tom Ellery,General Counsel\n"
        + "Harbor Point Logistics,Meeting - Discovery,2026-12-01,2026-12-01,Second workshop,Tom Ellery,General Counsel\n"
        + "Harbor Point Logistics,Verbal yes,2026-12-17,2026-12-17,They said yes on the phone,Tom Ellery,General Counsel\n"
        + "Quiet Co,Meeting - Discovery,2026-07-01,2026-07-01,Workshop,Ann Reed,General Counsel\n",
    )


def test_records_after_the_last_review_date_are_said_not_dropped_in_silence(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    from calder_abm.intake import after_last_review
    from dashboard.queries import newer_records

    _late_folder(tmp_path / "in")
    report = run(tmp_path / "in", tmp_path / "out")
    assert (
        "- 2 records are dated, or arrived, after November 11, 2026, the last review date: Harbor Point Logistics (2). "
        "They were stored but are not counted on any page"
    ) in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        late = after_last_review(conn)
        assert late["count"] == 2 and late["companies"] == [("Harbor Point Logistics", 2)]
        ids = dict(conn.execute("SELECT account_name, account_id FROM accounts").fetchall())
        assert newer_records(conn, ids["Harbor Point Logistics"]) == 2 and newer_records(conn, ids["Quiet Co"]) == 0
        # the rule itself is unchanged: nothing after the review date is counted
        assert _stage(conn, "Harbor Point Logistics") == "Stalled"
    finally:
        conn.close()


def test_the_demonstration_has_no_record_after_its_last_review_date(messy):
    from calder_abm.intake import after_last_review

    assert after_last_review(messy) == {"count": 0, "last": LAST, "companies": [], "line": ""}


def test_the_account_page_says_when_newer_records_are_on_file(built, app_as, tmp_path):
    from dashboard import book, open_data

    _late_folder(tmp_path / "late")
    inbox = open_data.copy_folder(tmp_path / "late")
    try:
        open_data.open_folder(inbox)
        book.rebuild()
        at = app_as("anne")  # a company with no owner is seen by management only
        blocks = "\n".join(_account_blocks(at, "Harbor Point Logistics"))
        assert "<h3>Newer records are on file</h3>" in blocks
        assert "2 records are dated after November 11, 2026, the last review date." in blocks
        assert "Read the newer records before you act." in blocks
        # not on a company with nothing newer, and not on an earlier review date
        assert "Newer records are on file" not in "\n".join(_account_blocks(at, "Quiet Co"))
        assert "Newer records are on file" not in "\n".join(_account_blocks(at, "Harbor Point Logistics", "2026-05-12"))
    finally:
        open_data.delete_run(inbox.parent)
        book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


# ----------------------------------------------------------------------------- Open data leaves nothing behind


def test_a_folder_with_no_csv_file_copies_nothing(tmp_path):
    from dashboard import open_data

    source = tmp_path / "etc"
    source.mkdir()
    (source / "passwd").write_text("root:x:0:0\n", encoding="utf-8")
    (source / "hosts.txt").write_text("127.0.0.1 localhost\n", encoding="utf-8")
    runs = tmp_path / "supplied"
    with pytest.raises(open_data.OpenDataError, match="has no CSV files and no Excel workbooks in it. Nothing was copied."):
        open_data.copy_folder(source, runs_dir=runs)
    assert not runs.exists() or not any(runs.iterdir())


def test_a_file_that_is_not_a_csv_is_listed_by_name_without_its_content(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    from dashboard import open_data

    source = tmp_path / "exports"
    _write(source, "Companies.csv", COMPANIES + "Plain Co,plain.example,Prospect,Food,\n")
    (source / "secrets.txt").write_text("a private line\n", encoding="utf-8")
    inbox = open_data.copy_folder(source, runs_dir=tmp_path / "supplied")
    assert (inbox / "secrets.txt").read_bytes() == b""
    assert (inbox / "Companies.csv").read_text(encoding="utf-8").endswith("Plain Co,plain.example,Prospect,Food,\n")
    result = open_data.open_folder(inbox)
    assert "secrets.txt: not a supported file. Only CSV exports and Excel workbooks (.xlsx) are read. It was not read." in result["report"]


def test_files_that_build_nothing_are_not_left_behind(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    from dashboard import open_data

    runs = tmp_path / "supplied"
    bad = open_data.save_uploads([("mystery.csv", b"foo,bar\n1,2\n")], runs_dir=runs)
    with pytest.raises(open_data.OpenDataError):
        open_data.open_folder(bad)
    assert open_data.discard_unbuilt(bad, runs_dir=runs) and not bad.parent.exists()
    # a data set that did build is never removed this way
    good = open_data.save_uploads([("Companies.csv", (COMPANIES + "Plain Co,plain.example,Prospect,Food,\n").encode())], runs_dir=runs)
    open_data.open_folder(good)
    assert not open_data.discard_unbuilt(good, runs_dir=runs) and (good.parent / "out" / "calder_abm.db").exists()
    # and nothing outside supplied/ is touched
    assert not open_data.discard_unbuilt(tmp_path / "elsewhere" / "inbox", runs_dir=runs)


def test_a_build_stopped_part_way_carries_no_stamp_so_it_is_built_again(tmp_path):
    """The stamp is written when the build has finished. A file left by a build that stopped part-way (the window
    closed, the laptop slept, a setting failed) is refused by is_current, so start.sh builds it again instead of
    serving an empty list. Found by the single-point-of-failure test of November 26, 2026."""
    from calder_abm.db import build_stamp, init_db, is_current, mark_built

    path = tmp_path / "half.db"
    conn = init_db(path)
    conn.commit()
    conn.close()
    assert not is_current(path)
    conn = sqlite3.connect(path)
    mark_built(conn)
    conn.commit()
    conn.close()
    assert is_current(path) and sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == build_stamp()
