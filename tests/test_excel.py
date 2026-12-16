"""Excel workbooks on the Open data page: every worksheet is read by the same rules as a CSV file, and the
records they bring reach the account leader's page. No network."""

from __future__ import annotations

import csv
import datetime as dt
import html
import importlib.util
import sqlite3
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

from calder_abm import excel
from calder_abm.intake import run as run_intake
from calder_abm.paths import PROJECT
from dashboard import book, open_data
from dashboard.queries import pipeline_rows

LAST = "2026-11-11"
FRESH = PROJECT / "practice" / "fresh"
WORKBOOK = "November CRM export.xlsx"
DECISIONS = "account_id, review_date, stage, trend, confidence, attention, priority_score, priority_band, icp_fit"
ACTIONS = "account_id, review_date, action_id, title, who, channel, reason"


def _workbook(path: Path, sheets: dict[str, list[list]], hidden: tuple[str, ...] = ()) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        sheet = wb.create_sheet(title)
        for row in rows:
            sheet.append(row)
        if title in hidden:
            sheet.sheet_state = "hidden"
    wb.save(path)
    return path


def _rows(db: Path, sql: str) -> set:
    conn = sqlite3.connect(db)
    try:
        return set(conn.execute(sql).fetchall())
    finally:
        conn.close()


def _decisions(db: Path, ids: set[str]) -> set:
    rows = _rows(db, f"SELECT {DECISIONS} FROM account_assessments") | {("action",) + row for row in _rows(db, f"SELECT {ACTIONS} FROM recommendations")}
    return {row for row in rows if (row[1] if row[0] == "action" else row[0]) in ids}


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))


def _kept(out: Path, name: str) -> list[dict]:
    with (out / "rows" / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# ----------------------------------------------------------------------------- reading a workbook


def test_a_cell_is_read_as_the_text_a_csv_export_would_hold():
    assert excel.cell_text(None) == ""
    assert excel.cell_text("  kept as typed ") == "  kept as typed "
    # a date cell is its day; a time of day is kept so the report can say it was dropped
    assert excel.cell_text(dt.datetime(2026, 11, 5)) == "2026-11-05"  # noqa: DTZ001 (an Excel cell has no time zone)
    assert excel.cell_text(dt.datetime(2026, 11, 5, 14, 30)) == "2026-11-05 14:30:00"  # noqa: DTZ001
    assert excel.cell_text(dt.date(2026, 11, 5)) == "2026-11-05"
    assert excel.cell_text(dt.time(9, 5)) == "09:05:00"
    # Excel keeps every number as a decimal; a whole number is read without ".0"
    assert excel.cell_text(340000) == "340000" and excel.cell_text(340000.0) == "340000" and excel.cell_text(1234.5) == "1234.5"
    assert excel.cell_text(True) == "TRUE" and excel.cell_text(False) == "FALSE"
    assert excel.cell_text(float("nan")) == "" and excel.cell_text(float("inf")) == ""


def test_every_visible_worksheet_is_read_as_one_table(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _workbook(
        folder / "Export.xlsx",
        {
            "Cover": [["Quarterly export"], ["Prepared by the CRM team"]],
            "Companies": [["Company name", "Website", "Industry", "Owner"], ["Plain Co", "plain.example", "Food", "Maya Okafor"]],
            # the table does not have to start in the first row or the first column
            "Meetings": [
                [],
                [None, "Company", "Contact", "Title", "Activity Type", "Date", "Logged", "Subject"],
                [None, "Plain Co", "Ann Lee", "CFO", "Discovery meeting", dt.date(2026, 10, 13), dt.datetime(2026, 10, 14, 16, 45), "First call."],  # noqa: DTZ001
                [None, None, None, None, None, None, None, None],
            ],
            "Old": [["Company", "Date", "Logged"], ["Plain Co", dt.date(2026, 9, 12), dt.date(2026, 9, 12)]],
            "Blank": [],
        },
        hidden=("Old",),
    )
    out = tmp_path / "out"
    report = run_intake(folder, out, keep_rows=True)
    assert (
        "- Export.xlsx, sheet Cover: not recognised: none of its headings match a supported export. It was not read. "
        "On a worksheet, the headings must be in the first row that is not empty."
    ) in report
    assert "- Export.xlsx, sheet Companies: read as the target list, recognised by its headings." in report
    # a worksheet named like a supported export is read as that export, as meetings.csv would be
    assert "- Export.xlsx, sheet Meetings: read as activities." in report
    assert "- Export.xlsx, sheet Meetings: 1 date carried a time of day. The day was kept as written and the time was dropped." in report
    assert "- Export.xlsx, sheet Meetings: 1 row used. 0 rows not used." in report
    assert "- Export.xlsx, sheet Old: the sheet is hidden. It was not read." in report
    assert "- Export.xlsx, sheet Blank: the sheet is empty. Nothing to read." in report
    meetings = _kept(out, "crm_activities.csv")
    assert [(row["company_name"], row["person_name"], row["role"], row["occurred_at"], row["received_at"]) for row in meetings] == [
        ("Plain Co", "Ann Lee", "CFO", "2026-10-13", "2026-10-14")
    ]
    assert not (out / "rows" / "notes.csv").exists()
    cov = open_data.coverage(report)
    # the cover sheet and the hidden sheet were not read; an empty sheet is nothing to refuse
    assert (cov["files_read"], cov["files_refused"], cov["rows_used"], cov["companies"]) == (2, 2, 2, 1)


def test_a_workbook_gives_the_same_rows_and_the_same_decisions_as_the_same_csv_files(tmp_path, monkeypatch):
    """The stranger's five CSV exports, put into one workbook as five worksheets, cell for cell."""
    monkeypatch.setenv("CALDER_AI", "off")
    stranger = PROJECT / "practice" / "stranger"
    sheets = {}
    for path in sorted(stranger.glob("*.csv")):
        with path.open(newline="", encoding="utf-8-sig") as handle:
            sheets[path.stem] = list(csv.reader(handle))
    assert len(sheets) == 5
    _workbook(tmp_path / "xl" / "Stranger.xlsx", sheets)
    from_csv = run_intake(stranger, tmp_path / "csv-out", keep_rows=True)
    from_xlsx = run_intake(tmp_path / "xl", tmp_path / "xl-out", keep_rows=True)
    kinds = sorted(path.name for path in (tmp_path / "csv-out" / "rows").glob("*.csv"))
    assert len(kinds) == 5 and kinds == sorted(path.name for path in (tmp_path / "xl-out" / "rows").glob("*.csv"))
    for name in kinds:
        assert (tmp_path / "xl-out" / "rows" / name).read_text(encoding="utf-8") == (tmp_path / "csv-out" / "rows" / name).read_text(encoding="utf-8"), name

    def after_files(report: str) -> str:
        return report[report.index("\nCompanies\n") : report.index("\nResult\n")]

    assert after_files(from_xlsx) == after_files(from_csv)
    # each sheet gets the lines its CSV file got, under the workbook's name and the sheet's
    for path in sorted(stranger.glob("*.csv")):
        mine = [line.split(": ", 1)[1] for line in from_csv.splitlines() if line.startswith(f"- {path.name}: ")]
        theirs = [line.split(": ", 1)[1] for line in from_xlsx.splitlines() if line.startswith(f"- Stranger.xlsx, sheet {path.stem}: ")]
        assert mine and theirs == mine, path.name
    for sql in (f"SELECT {DECISIONS} FROM account_assessments", f"SELECT {ACTIONS} FROM recommendations", "SELECT account_id, signal_type, occurred_at, received_at, counts_for_stage FROM signals"):
        assert _rows(tmp_path / "xl-out" / "calder_abm.db", sql) == _rows(tmp_path / "csv-out" / "calder_abm.db", sql), sql


def test_an_excel_date_is_read_and_a_date_typed_another_way_is_still_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _workbook(
        folder / "Deals.xlsx",
        {
            "Companies": [["Company name"], ["Plain Co"]],
            "Proposal tracker": [
                ["Company", "Sent on", "Logged", "Amount (USD)", "Status"],
                ["Plain Co", dt.date(2026, 10, 31), dt.date(2026, 11, 3), 410000, "Proposal sent"],
                ["Plain Co", dt.date(2026, 11, 1), dt.date(2026, 11, 1), "$410,000", "Shortlisted"],
                ["Plain Co", dt.date(2026, 11, 2), dt.date(2026, 11, 2), "to be agreed", "Oral presentation"],
                ["Plain Co", "05/11/2026", "05/11/2026", 410000, "Proposal sent"],
                ["Plain Co", 46289, 46289, 410000, "Proposal sent"],
            ],
        },
    )
    out = tmp_path / "out"
    report = run_intake(folder, out, keep_rows=True)
    name = "- Deals.xlsx, sheet Proposal tracker"
    assert f"{name}: read as proposals, recognised by its headings." in report
    # the tool does not guess which number is the day, and a bare number is not taken for a date
    assert f'{name}: the date "05/11/2026" is not YYYY-MM-DD. That row was not used.' in report
    assert f'{name}: the date "46289" is not YYYY-MM-DD. That row was not used.' in report
    assert f'{name}: the fee "to be agreed" could not be read as a dollar amount. It was left blank.' in report
    assert f"{name}: 1 fee was written with a currency sign, commas or a k or m ending. The number was read." in report
    assert f"{name}: 3 rows used. 2 rows not used." in report
    kept = _kept(out, "proposals.csv")
    assert [(row["occurred_at"], row["received_at"], row["fee"]) for row in kept] == [
        ("2026-10-31", "2026-11-03", "410000"),
        ("2026-11-01", "2026-11-01", "410000"),
        ("2026-11-02", "2026-11-02", ""),
    ]


def test_what_excel_did_not_work_out_is_read_as_blank_and_said(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    _workbook(
        folder / "Odd.xlsx",
        {
            "Companies": [["Company name"], ["Plain Co"]],
            "Call notes": [
                ["Company", "Date", "Entered", "Note", None, "Written by"],
                ["Plain Co", dt.date(2026, 10, 13), dt.date(2026, 10, 13), "They need this work.", "a stray remark", "Partner"],
                ["Plain Co", "=TODAY()", dt.date(2026, 10, 14), "The budget is approved.", None, "Partner"],
                ["Plain Co", dt.date(2026, 10, 15), dt.date(2026, 10, 15), "#N/A", None, "Partner"],
            ],
        },
    )
    out = tmp_path / "out"
    report = run_intake(folder, out, keep_rows=True)
    name = "- Odd.xlsx, sheet Call notes"
    assert f"{name}: read as notes, recognised by its headings." in report
    assert f"{name}: 1 cell holds an Excel error such as #N/A. It was read as blank." in report
    assert f"{name}: 1 cell holds a formula with no saved result. It was read as blank. Open the workbook in Excel, save it, and add it again." in report
    assert f"{name}: 1 column has values but no heading. It was not read." in report
    # a blank is never filled in: the two rows that lost a field they need are not used
    assert f"{name}: 1 row used. 2 rows not used." in report
    assert [row["body"] for row in _kept(out, "notes.csv")] == ["They need this work."]
    assert "a stray remark" not in report and "TODAY" not in (out / "rows" / "notes.csv").read_text(encoding="utf-8")


def test_a_file_excel_cannot_open_is_refused_with_a_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    good = _workbook(folder / "Good.xlsx", {"Companies": [["Company name"], ["Plain Co"]]})
    (folder / "Locked.xlsx").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 a protected workbook is not a zip file")
    with zipfile.ZipFile(folder / "Other.xlsx", "w") as packed:
        packed.writestr("hello.txt", "not a workbook")
    (folder / "Old.xls").write_bytes(b"\xd0\xcf\x11\xe0")
    (folder / "Binary.xlsb").write_bytes(b"PK")
    (folder / "Budget.numbers").write_bytes(b"PK")
    report = run_intake(folder, tmp_path / "out")
    assert "- Good.xlsx, sheet Companies: read as the target list, recognised by its headings." in report
    refused = "the workbook could not be opened. It may be protected with a password, or damaged. It was not read."
    assert f"- Locked.xlsx: {refused}" in report and f"- Other.xlsx: {refused}" in report
    assert "- Old.xls: an older Excel format. Save it as .xlsx or as CSV and add it again. It was not read." in report
    assert "- Binary.xlsb: an older Excel format. Save it as .xlsx or as CSV and add it again. It was not read." in report
    assert "- Budget.numbers: not a supported file. Only CSV exports and Excel workbooks (.xlsx) are read. It was not read." in report
    # a workbook that would unpack to more than the limit in config/source_mappings.yaml is not opened at all
    with pytest.raises(excel.WorkbookError, match="larger than 0 MB when unpacked"):
        excel.read(good, max_unpacked_mb=0)


# ----------------------------------------------------------------------------- the practice workbook


def test_the_practice_workbook_holds_what_its_script_says():
    spec = importlib.util.spec_from_file_location("make_fresh", PROJECT / "practice" / "make_fresh.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    assert script.NAME == WORKBOOK
    sheets = excel.read(FRESH / WORKBOOK)
    assert [sheet["sheet"] for sheet in sheets] == list(script.SHEETS)
    for sheet in sheets:
        rows = script.SHEETS[sheet["sheet"]]
        head = [excel.cell_text(value) for value in rows[0]]
        assert sheet["fieldnames"] == head and not sheet["skip"] and not sheet["said"]
        assert [[row[name] for name in head] for row in sheet["rows"]] == [[excel.cell_text(value) for value in row] for row in rows[1:]]
    # synthetic companies only, and none of the rows is about ABC Corp: its story stays as the demonstration tells it
    named = {row[0] for title, rows in script.SHEETS.items() if title != "About this export" for row in rows[1:]}
    assert named == {"Nimblepath Software", "Drumlin Foods", "Golden Glen Clinics", "Silver Gate Retail", "South Line Bank", "South Peak Health"}
    assert sorted(path.name for path in FRESH.iterdir()) == [WORKBOOK]


def test_a_typed_folder_and_an_upload_both_take_a_workbook(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    inbox = open_data.copy_folder(FRESH, runs_dir=tmp_path / "typed")
    assert [path.name for path in inbox.iterdir()] == [WORKBOOK]
    assert (inbox / WORKBOOK).read_bytes() == (FRESH / WORKBOOK).read_bytes()
    cov = open_data.open_folder(inbox)["coverage"]
    # read: three sheets. Refused: the cover sheet and one row. Left blank: one fee.
    assert (cov["files_read"], cov["files_refused"], cov["rows_used"], cov["rows_not_used"]) == (3, 1, 6, 1)
    assert any("sheet About this export: not recognised" in line for line in cov["files"])
    assert any('sheet Meetings: the date "05/11/2026" is not YYYY-MM-DD. That row was not used.' in line for line in cov["files"])
    assert any('sheet Proposals: the fee "to be agreed" could not be read as a dollar amount. It was left blank.' in line for line in cov["files"])
    assert any("1 record is dated, or arrived, after November 11, 2026, the last review date: Golden Glen Clinics (1)." in line for line in cov["problems"])
    # a folder with a workbook and no CSV file is a folder to read; a file of another kind still comes by name only
    mixed = tmp_path / "mixed"
    mixed.mkdir()
    (mixed / WORKBOOK).write_bytes((FRESH / WORKBOOK).read_bytes())
    (mixed / "private.txt").write_text("a private line\n", encoding="utf-8")
    copied = open_data.copy_folder(mixed, runs_dir=tmp_path / "typed")
    assert (copied / "private.txt").read_bytes() == b"" and (copied / WORKBOOK).stat().st_size > 0
    # uploaded files are called by their own names on the pages
    one = open_data.save_uploads([(WORKBOOK, (FRESH / WORKBOOK).read_bytes())], runs_dir=tmp_path / "up")
    assert open_data.label_for(one.parent / "out" / "calder_abm.db") == WORKBOOK
    two = open_data.save_uploads([("deals.csv", b"a\n"), ("notes.csv", b"a\n")], runs_dir=tmp_path / "up")
    assert open_data.label_for(two.parent / "out" / "calder_abm.db") == "deals.csv and notes.csv"
    four = open_data.save_uploads([(f"{n}.csv", b"a\n") for n in "abcd"], runs_dir=tmp_path / "up")
    assert open_data.label_for(four.parent / "out" / "calder_abm.db") == "a.csv, b.csv and 2 more"


# ----------------------------------------------------------------------------- the records reach the account leader


def test_fresh_records_from_a_workbook_reach_the_account_leader(built, monkeypatch, app_as):
    monkeypatch.setenv("CALDER_AI", "off")
    demo = built / "calder_abm.db"
    title = "New records from the files that were added"
    # with nothing added, nobody is told about added files
    assert title not in _text(app_as("daniel"))
    inbox = open_data.save_uploads([(WORKBOOK, (FRESH / WORKBOOK).read_bytes())])
    try:
        open_data.open_folder(inbox)
        info = book.rebuild()
        db = book.book_db()
        assert book.current_db() == db and "records" not in info["sets"][0]
        names = {row[0]: row[1] for row in _rows(db, "SELECT account_id, account_name FROM accounts")}
        # which records the workbook brought, company by company, with their two dates
        assert {names[key]: [(item["label"], item["kind"], item["occurred_at"], item["received_at"]) for item in value] for key, value in info["fresh"].items()} == {
            "Nimblepath Software": [(WORKBOOK, "crm_activities.csv", "2026-11-05", "2026-11-06"), (WORKBOOK, "notes.csv", "2026-11-05", "2026-11-06")],
            "Drumlin Foods": [(WORKBOOK, "crm_activities.csv", "2026-11-03", "2026-11-04")],
            "Golden Glen Clinics": [(WORKBOOK, "crm_activities.csv", "2026-11-17", "2026-11-17")],
            "South Line Bank": [(WORKBOOK, "proposals.csv", "2026-10-31", "2026-11-03")],
            "South Peak Health": [(WORKBOOK, "proposals.csv", "2026-11-06", "2026-11-06")],
        }
        # every company the workbook does not name keeps every decision on every review date; ABC Corp is one of them
        others = set(names) - set(info["fresh"])
        assert len(others) == len(names) - 5 and "ABC Corp" in {names[key] for key in others}
        assert _decisions(db, others) == _decisions(demo, others)
        # and the companies it names keep every decision on the dates before the records happened
        before_september = {row for row in _decisions(db, set(info["fresh"])) if (row[2] if row[0] == "action" else row[1]) < LAST}
        assert before_september == {row for row in _decisions(demo, set(info["fresh"])) if (row[2] if row[0] == "action" else row[1]) < LAST}

        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        try:
            mine = [row for row in pipeline_rows(conn, LAST) if row["owner"] == "Daniel Reyes"]
            early = [row for row in pipeline_rows(conn, "2026-05-12") if row["owner"] == "Daniel Reyes"]
        finally:
            conn.close()
        items = {item["row"]["account_name"]: item for item in book.fresh_for(info, mine, LAST, book.before_files(LAST))}
        assert set(items) == {"South Line Bank", "Drumlin Foods", "Nimblepath Software", "Golden Glen Clinics"}
        bank = items["South Line Bank"]
        assert (bank["before"]["stage"], bank["row"]["stage"]) == ("Active Conversation", "Proposal / RFP")
        assert bank["counted"] == [{"kind": "proposals.csv", "n": 1, "newest": "2026-10-31"}] and bank["later"] == 0
        assert {"stage", "attention", "title"} <= set(bank["changed"])
        assert (items["Drumlin Foods"]["before"]["stage"], items["Drumlin Foods"]["row"]["stage"]) == ("Stalled", "Active Conversation")
        assert [kind["kind"] for kind in items["Nimblepath Software"]["counted"]] == ["crm_activities.csv", "notes.csv"]
        assert items["Nimblepath Software"]["row"]["who"] == "Grace Fischer"
        # a record dated after the review date is stored, never counted, and changes nothing
        clinics = items["Golden Glen Clinics"]
        assert clinics["counted"] == [] and clinics["later"] == 1 and clinics["changed"] == []
        # on the review date before, none of the records had happened yet
        for item in book.fresh_for(info, early, "2026-05-12", book.before_files("2026-05-12")):
            assert item["counted"] == [] and item["later"] >= 1 and item["changed"] == []

        # Daniel's first page says it, in plain words, and only for his companies
        body = _text(app_as("daniel"))
        assert title in body
        assert f"From {WORKBOOK}. They reach 4 of your companies, and 3 of them are different from before." in body
        assert "Each line compares the company with the list before any file was added, as of November 11, 2026." in body
        assert "1 new record: a proposal step dated October 31, 2026. It moved from Discovery to Proposal." in body
        assert "The next step is now: Follow up on the proposal." in body
        assert "2 new records: a meeting or call dated November 5, 2026 and a note dated November 5, 2026. It moved from Qualified to Discovery." in body
        assert "1 new record: a meeting or call dated November 3, 2026. It moved from Stalled to Discovery." in body
        assert "1 new record is dated after November 11, 2026. It is stored and not counted on this date. Nothing changed: it is still at Proposal, and the next step is the same." in body
        assert "South Peak Health" not in body
        assert "Your briefing as of November 11, 2026. 30 companies are yours." in body
        for words in ("A15", "A16", "STG-", "attention points"):
            assert words not in body, words
        theirs = _text(app_as("maya"))
        assert "They reach 1 of your companies, and 1 of them is different from before." in theirs
        assert "South Peak Health" in theirs and "South Line Bank" not in theirs
        # the company's own page says it too, and ABC Corp's page says nothing of the kind
        at = app_as("daniel", page="Account")
        assert at.session_state["account"] == "ABC Corp" and "From the files that were added" not in _text(at)
        next(box for box in at.main.selectbox if box.label == "Company").set_value("South Line Bank").run()
        assert not at.exception
        page = _text(at)
        assert f"<b>From the files that were added</b> ({WORKBOOK}). 1 new record: a proposal step dated October 31, 2026." in page
        assert "Compared with the list before any file was added." in page
        # when the demonstration list cannot be compared with, the card says so instead of saying nothing changed
        monkeypatch.setattr(book, "before_files", lambda review: {})
        stale = _text(app_as("daniel"))
        assert "What they changed cannot be shown until the demonstration list is built again" in stale and "different from before" not in stale
        monkeypatch.undo()
        monkeypatch.setenv("CALDER_AI", "off")
    finally:
        open_data.delete_run(inbox.parent)
        book.rebuild()
    assert book.current_db() == demo
    assert title not in _text(app_as("daniel"))
