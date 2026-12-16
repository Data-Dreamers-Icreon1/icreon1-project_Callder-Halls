"""Each account leader's own way of working, in the made-up firm's CRM export of tasks and calls (crm_tasks.csv).

The export is written last by the generator (calder_abm/generate_data.py, _crm_tasks), from the records that already
exist, and changes none of them. The four ways, and the pattern planted so the tool has something to find, are in
config/scenario.yaml (leader_ways). The export is read into its own table, firm_activity, and no rule reads it.
"""

from __future__ import annotations

import csv
import statistics
from datetime import date, timedelta
from pathlib import Path

import pytest

from calder_abm import generate_data
from calder_abm.config_loader import load_all, read_settings
from calder_abm.paths import CONFIG, PROJECT

TASKS = "crm_tasks.csv"
COLUMNS = ["task_id", "company_name", "opportunity_id", "owner", "task_type", "done_at", "logged_at", "contact_name", "contact_role", "regarding", "subject"]
KINDS = {"call", "email", "follow_up", "meeting_prep", "client_meeting", "proposal_draft", "internal_review", "check_request", "reply"}
MEETINGS = {"meeting_decider", "discovery_meeting", "meeting_staff"}


def _read(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """The generator run twice into folders of its own: as it is, and with the tasks taken out."""
    import os

    root = tmp_path_factory.mktemp("leader-ways")
    before = os.environ.get("CALDER_DATA_DIR")
    try:
        os.environ["CALDER_DATA_DIR"] = str(root / "with")
        generate_data.generate()
        writer, mess = generate_data._crm_tasks, generate_data._mess_tasks
        generate_data._crm_tasks = lambda *args, **kwargs: None
        generate_data._mess_tasks = lambda *args, **kwargs: None
        try:
            os.environ["CALDER_DATA_DIR"] = str(root / "without")
            generate_data.generate()
        finally:
            generate_data._crm_tasks, generate_data._mess_tasks = writer, mess
    finally:
        if before is None:
            os.environ.pop("CALDER_DATA_DIR", None)
        else:
            os.environ["CALDER_DATA_DIR"] = before
    return root


# ----------------------------------------------------------------------------- the export changes nothing else


def test_writing_the_tasks_changes_no_other_file_by_a_byte(generated):
    """Every other file under data/raw, data/clean and data/answer_key is the same, byte for byte, with the tasks
    and without them; and the files that come with the project are the ones the generator writes."""
    compared = 0
    for folder in ("raw", "clean", "answer_key"):
        made = sorted(path.name for path in (generated / "with" / folder).glob("*.csv"))
        shipped = sorted(path.name for path in (PROJECT / "data" / folder).glob("*.csv"))
        assert made == shipped, folder
        for name in made:
            assert (generated / "with" / folder / name).read_bytes() == (PROJECT / "data" / folder / name).read_bytes(), f"{folder}/{name}"
            if name != TASKS:
                assert (generated / "with" / folder / name).read_bytes() == (generated / "without" / folder / name).read_bytes(), f"{folder}/{name}"
                compared += 1
    assert compared == 16 + 16 + 4  # every export but the new one, in both folders, and the four answer-key files
    assert (PROJECT / "data" / "raw" / TASKS).is_file() and (PROJECT / "data" / "clean" / TASKS).is_file()


# ----------------------------------------------------------------------------- the tasks fit the records


def _records(folder: Path) -> dict:
    tables = {path.name: _read(path) for path in folder.glob("*.csv")}
    owners = {row["company_name"]: row["account_owner"] for row in tables["target_accounts.csv"]}
    return {"tables": tables, "owners": owners}


def _company(name: str, owners: dict) -> str:
    """The company on the list a row is about: a row under a mistyped name belongs to the company it was written
    for. "" for a company that is not on the list."""
    if name in owners or not name:
        return name if name in owners else ""
    from calder_abm.util import name_score

    best = max(owners, key=lambda other: name_score(name, other))
    return best if name_score(name, best) >= 0.84 else ""


@pytest.mark.parametrize("folder", ["clean", "raw"])
def test_every_task_is_about_a_record_that_exists_and_never_before_or_after_the_company_story(folder):
    """A meeting task is about a meeting that happened, on its day; a reply answers a message that came; a check
    request asks for a check that opened; nothing comes before the company's first record or after the export, and
    nothing after a lost sale's end but a closing note. The people are the company's own contacts, the owners are
    the people of config/roles.yaml, and each task is done by the company's account leader or the partner."""
    data = _records(PROJECT / "data" / folder)
    tables, owners = data["tables"], data["owners"]
    ways = load_all()["scenario"]["leader_ways"]
    tasks = tables[TASKS]
    assert list(tasks[0]) == COLUMNS
    assert len(tasks) > 1500 and len({row["task_id"] for row in tasks}) == len(tasks)
    meetings = {row["activity_id"]: row for row in tables["crm_activities.csv"]}
    by_prefix = {
        "ACT": set(meetings),
        "PR": {row["proposal_id"] for row in tables["proposals.csv"]},
        "CK": {row["check_id"] for row in tables["firm_checks.csv"] if row["status"] == "opened"},
        "CR": {row["reply_id"] for row in tables["client_replies.csv"]},
    }
    messages = {row["reply_id"]: row for row in tables["client_replies.csv"]}
    first: dict[str, str] = {}
    for name, rows in tables.items():
        if name in (TASKS, "target_accounts.csv", "crm_contacts.csv"):
            continue
        for row in rows:
            company = _company(row.get("company_name") or "", owners)
            if company and row.get("occurred_at"):
                first[company] = min(first.get(company, row["occurred_at"]), row["occurred_at"])
    ends = {}
    for row in tables["crm_opportunities.csv"]:
        if row["outcome"]:
            ends.setdefault(row["opportunity_id"], (row["outcome"], row["occurred_at"]))
    people = {(row["company_name"], row["person_name"]) for row in tables["crm_contacts.csv"]}
    # the first day the records name each person (the contact list has no dates), and the person of each meeting
    # and message, so a person a story brings in later (ABC Corp's General Counsel) is not contacted before
    named_from: dict[tuple[str, str], str] = {}
    person_of: dict[str, str] = {}
    for name, rows in tables.items():
        if name in (TASKS, "target_accounts.csv", "crm_contacts.csv"):
            continue
        for row in rows:
            company = _company(row.get("company_name") or "", owners)
            if company and row.get("person_name") and row.get("occurred_at"):
                named_from[(company, row["person_name"])] = min(named_from.get((company, row["person_name"]), row["occurred_at"]), row["occurred_at"])
            for column in ("activity_id", "reply_id"):
                if row.get(column):
                    person_of[row[column]] = row.get("person_name") or ""
    at_firm = {user["name"] for user in load_all()["roles"]["users"]}
    for row in tasks:
        company = _company(row["company_name"], owners)
        assert company, row
        assert row["task_type"] in KINDS, row
        assert row["owner"] in at_firm and row["owner"] in (owners[company], ways["partner"]), row
        assert first[company] <= row["done_at"] <= row["logged_at"] <= ways["export_date"], row
        if row["regarding"]:
            assert row["regarding"] in by_prefix[row["regarding"].split("-")[0]], row
        if row["task_type"] == "client_meeting" and row["regarding"].startswith("ACT"):
            meeting = meetings[row["regarding"]]
            assert meeting["activity_type"] in MEETINGS and meeting["occurred_at"] == row["done_at"], row
        if row["task_type"] == "reply":
            assert messages[row["regarding"]]["occurred_at"] <= row["done_at"], row
        if row["contact_name"]:
            assert (company, row["contact_name"]) in people, row
            if person_of.get(row["regarding"]) != row["contact_name"]:
                assert named_from.get((company, row["contact_name"]), "") <= row["done_at"], row
        if row["opportunity_id"] in ends:
            outcome, end = ends[row["opportunity_id"]]
            if outcome == "lost" and row["done_at"] > end:
                assert row["subject"].startswith("Closing note") and row["task_type"] == "email", row
    # every meeting that happened with a company that has an account leader has its leader's task (one in the
    # export's last week may not have been entered yet), and no cancelled meeting has one
    led = {row["regarding"] for row in tasks if row["task_type"] == "client_meeting" and row["owner"] != ways["partner"]}
    week_before = (date.fromisoformat(ways["export_date"]) - timedelta(days=7)).isoformat()
    for meeting in meetings.values():
        company = _company(meeting["company_name"], owners)
        if meeting["activity_type"] in MEETINGS and owners.get(company) in ways["leaders"] and meeting["occurred_at"] <= week_before:
            assert meeting["activity_id"] in led, meeting
        if meeting["activity_type"] == "meeting_cancelled":
            assert meeting["activity_id"] not in {row["regarding"] for row in tasks}, meeting


def test_the_messy_export_holds_the_same_tasks_with_a_few_planted_problems():
    """The same task ids in the same order; only a few rows differ: entered weeks late after a holiday, or under a
    company name typed wrongly (config/scenario.yaml, leader_ways, messy)."""
    clean = _read(PROJECT / "data" / "clean" / TASKS)
    raw = _read(PROJECT / "data" / "raw" / TASKS)
    messy = load_all()["scenario"]["leader_ways"]["messy"]
    assert [row["task_id"] for row in raw] == [row["task_id"] for row in clean]
    late = [(a, b) for a, b in zip(clean, raw) if a["logged_at"] != b["logged_at"]]
    named = [(a, b) for a, b in zip(clean, raw) if a["company_name"] != b["company_name"]]
    assert len(late) == messy["late_entries"] and all(b["owner"] == messy["late_leader"] for _a, b in late)
    assert all((date.fromisoformat(b["logged_at"]) - date.fromisoformat(b["done_at"])).days >= 14 for _a, b in late)
    assert sorted((a["company_name"], b["company_name"]) for a, b in named) == sorted(messy["look_alikes"].items())
    for a, b in zip(clean, raw):
        assert {key: value for key, value in a.items() if key not in ("logged_at", "company_name")} == {key: value for key, value in b.items() if key not in ("logged_at", "company_name")}


# ----------------------------------------------------------------------------- the ways, in the settings


def test_each_account_leader_has_a_way_written_in_the_settings_and_the_plant_is_said_plainly():
    cfg = load_all()
    ways = cfg["scenario"]["leader_ways"]
    leaders = [user["name"] for user in cfg["roles"]["users"] if user["role"] == "account_leader"]
    assert sorted(ways["leaders"]) == sorted(leaders)
    for name, way in ways["leaders"].items():
        assert isinstance(way["way"], str) and 40 <= len(way["way"]) <= 200 and "\n" not in way["way"], name
    assert ways["partner"] in {user["name"] for user in cfg["roles"]["users"]}
    text = (CONFIG / "scenario.yaml").read_text(encoding="utf-8")
    assert "PLANTED BY THE GENERATOR, so the tool has something to find" in text
    assert "On the firm's real records the tool would find" in text
    # the settings are read strictly, like every settings file
    assert read_settings("scenario")["leader_ways"] == ways


def _follow_ups(tables: dict, owners: dict) -> dict:
    """For each finished sale with a proposal: (its leader, signed or lost, the longest stretch with no follow-up in
    the 28 days after the proposal was sent)."""
    sent: dict[str, str] = {}
    for row in tables["proposals.csv"]:
        if row["event"] == "sent":
            sent[row["opportunity_id"]] = min(sent.get(row["opportunity_id"], row["occurred_at"]), row["occurred_at"])
    company = {row["opportunity_id"]: row["company_name"] for row in tables["crm_opportunities.csv"]}
    ends = {}
    for row in tables["crm_opportunities.csv"]:
        if row["outcome"]:
            ends.setdefault(row["opportunity_id"], row["outcome"])
    out = {}
    for opp, outcome in ends.items():
        leader = owners.get(company[opp], "")
        if opp not in sent or not leader:
            continue
        start = date.fromisoformat(sent[opp])
        days = sorted(
            (date.fromisoformat(row["done_at"]) - start).days
            for row in tables[TASKS]
            if row["opportunity_id"] == opp and row["task_type"] == "follow_up" and row["regarding"].startswith("PR") and row["owner"] == leader
        )
        days = [0] + [day for day in days if 0 < day <= 28] + [28]
        out[opp] = (leader, outcome, max(later - earlier for earlier, later in zip(days, days[1:])))
    return out


def test_the_planted_thinning_shows_over_the_sales_and_is_not_certain_for_one():
    """PLANTED: after a proposal, the follow-up thins out in sales that were later lost. Over the practice's
    finished sales the longest silence in the 28 days after the proposal is longer in lost sales; and for a
    single sale it is not certain: some lost sales were followed up at the usual pace, and some signed ones thinned."""
    data = _records(PROJECT / "data" / "clean")
    sales = _follow_ups(data["tables"], data["owners"])
    signed = [silence for _leader, outcome, silence in sales.values() if outcome == "signed"]
    lost = [silence for _leader, outcome, silence in sales.values() if outcome == "lost"]
    assert len(signed) >= 15 and len(lost) >= 10
    assert statistics.median(lost) > statistics.median(signed)
    assert min(lost) <= statistics.median(signed) and max(signed) >= statistics.median(lost)
    # Daniel's way is clear on his own sales
    daniel_signed = [silence for leader, outcome, silence in sales.values() if leader == "Daniel Reyes" and outcome == "signed"]
    daniel_lost = [silence for leader, outcome, silence in sales.values() if leader == "Daniel Reyes" and outcome == "lost"]
    assert statistics.median(daniel_lost) > statistics.median(daniel_signed)


# ----------------------------------------------------------------------------- read into the list, read by no rule

TABLE = ["task_id", "account_id", "match_confidence", "opportunity_id", "owner", "kind", "happened_at", "arrived_at", "regarding", "contact_name", "contact_role", "subject", "company_name", "record_id"]
# the tables that hold the task rows themselves, the problems and aliases they log, and the summary's count of problems
HOLD_TASKS = {"firm_activity", "records", "raw_records", "identity_matches", "account_aliases", "data_quality_issues", "executive_summary", "pipeline_runs"}


def _rows(conn, sql: str, args: tuple = ()) -> list:
    return sorted(repr(tuple(row)) for row in conn.execute(sql, args).fetchall())


def test_every_task_is_read_into_firm_activity_with_the_same_company_matching(built, messy):
    """One row for each task of the export, as written; the company linked by the matching every export gets: a
    mistyped name is linked and marked probable (rule 7) and logged, and so is a task entered weeks late (rule 10)."""
    raw = _read(built / "raw" / TASKS)
    assert [row[1] for row in messy.execute("PRAGMA table_info(firm_activity)")] == TABLE
    rows = [dict(row) for row in messy.execute("SELECT * FROM firm_activity ORDER BY record_id")]
    assert [row["task_id"] for row in rows] == [row["task_id"] for row in raw]
    accounts = {row["account_name"]: row["account_id"] for row in messy.execute("SELECT account_id, account_name FROM accounts")}
    for row, source in zip(rows, raw):
        assert (row["company_name"], row["opportunity_id"], row["owner"], row["kind"], row["happened_at"], row["arrived_at"], row["contact_name"], row["contact_role"], row["regarding"], row["subject"]) == tuple(
            source[name] for name in ("company_name", "opportunity_id", "owner", "task_type", "done_at", "logged_at", "contact_name", "contact_role", "regarding", "subject")
        )
        if row["match_confidence"] == "confident":
            assert row["account_id"] == accounts[row["company_name"]], row
    ways = load_all()["scenario"]["leader_ways"]
    right = {wrong: name for name, wrong in ways["messy"]["look_alikes"].items()} | {"Fenwik Goods": "Fenwick Goods"}
    probable = [row for row in rows if row["match_confidence"] != "confident"]
    assert probable and {row["company_name"] for row in probable} == set(right)
    assert all(row["match_confidence"] == "probable" and row["account_id"] == accounts[right[row["company_name"]]] for row in probable)
    logged = dict(messy.execute("SELECT issue_code, COUNT(*) FROM data_quality_issues WHERE source_file = ? GROUP BY issue_code", (TASKS,)).fetchall())
    assert logged == {"FUZZY_NAME": len(probable), "LATE_TASK_ENTRY": ways["messy"]["late_entries"]}
    assert messy.execute("SELECT COUNT(*) FROM signals WHERE source_file = ?", (TASKS,)).fetchone()[0] == 0



def test_the_problems_the_tasks_log_are_in_every_count_of_the_problems(built, messy):
    """Found when this branch was joined (November 27, 2026): the tasks' problems were logged after every rule, so the
    summary of each review date ("The cleaner logged 299 data-quality notes") missed the 6 entered weeks late, while
    For the partners and Data health counted them (305). They are logged with the files' other problems now, before
    the rules; the table firm_activity is still filled after every rule."""
    import re

    from dashboard import partners

    logged = messy.execute("SELECT COUNT(*) FROM data_quality_issues").fetchone()[0]
    assert messy.execute("SELECT COUNT(*) FROM data_quality_issues WHERE source_file = ? AND issue_code = 'LATE_TASK_ENTRY'", (TASKS,)).fetchone()[0]
    said = [text for (text,) in messy.execute("SELECT text FROM executive_summary WHERE item_key = 'quality'")]
    assert said and all(re.search(r"The cleaner logged (\d+) data-quality notes", text).group(1) == str(logged) for text in said), (logged, said)
    assert sum(row["n"] for row in partners.quality(messy)[0]) == logged  # For the partners: "The files held N problems"


def test_no_rule_reads_the_tasks_the_list_is_the_same_without_them(built, messy, tmp_path):
    """Built again from the same files without crm_tasks.csv, every table a rule writes is the same, row for row:
    stages, trends, confidence, steps, priorities, evidence, statements, signals, contacts, marketing, tone. Only the
    task rows, the problems and aliases they log, and the summary's count of logged problems are different."""
    import shutil

    from calder_abm.db import connect
    from calder_abm.pipeline import _build

    source = tmp_path / "raw"
    source.mkdir()
    for path in (built / "raw").glob("*.csv"):
        if path.name != TASKS:
            shutil.copy(path, source / path.name)
    cfg = load_all()
    _build(source, tmp_path / "without.db", "messy", list(cfg["scenario"]["review_dates"]), cfg)
    other = connect(tmp_path / "without.db")
    try:
        from calder_abm import evaluate

        evaluate.run(other)  # as the pipeline does for the list that comes with the project
        other.commit()
        names = [row[0] for row in messy.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        assert names == [row[0] for row in other.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        rule_tables = [name for name in names if name not in HOLD_TASKS]
        assert {"account_assessments", "decision_evidence", "statements", "recommendations", "signals", "contacts", "stage_history", "marketing_measures", "tone_readings"} <= set(rule_tables)
        for name in rule_tables:
            assert _rows(messy, f"SELECT * FROM {name}") == _rows(other, f"SELECT * FROM {name}"), name
        tasks = "SELECT record_id FROM records WHERE record_type = 'firm_task'"
        assert _rows(messy, "SELECT * FROM records WHERE record_type != 'firm_task'") == _rows(other, "SELECT * FROM records")
        assert _rows(messy, "SELECT * FROM raw_records WHERE source_file != ?", (TASKS,)) == _rows(other, "SELECT * FROM raw_records")
        matched = "SELECT record_id, account_id, method, confidence, score, detail FROM identity_matches"
        assert _rows(messy, f"{matched} WHERE record_id NOT IN ({tasks})") == _rows(other, matched)
        summary = "SELECT review_date, item_key, kind, rule_id, text FROM executive_summary WHERE item_key != 'quality'"
        assert _rows(messy, summary) == _rows(other, summary)
        from collections import Counter

        issues = "SELECT issue_code, severity, detail, source_file, occurred_at FROM data_quality_issues"
        extra = Counter(_rows(messy, issues)) - Counter(_rows(other, issues))
        assert Counter(_rows(other, issues)) - Counter(_rows(messy, issues)) == Counter()
        assert extra == Counter(_rows(messy, f"{issues} WHERE source_file = ?", (TASKS,)))
        aliases = "SELECT account_id, alias, confidence FROM account_aliases"
        added = Counter(_rows(messy, aliases)) - Counter(_rows(other, aliases))
        assert Counter(_rows(other, aliases)) - Counter(_rows(messy, aliases)) == Counter()
        assert added == Counter(_rows(messy, "SELECT account_id, company_name, match_confidence FROM firm_activity WHERE match_confidence = 'probable'"))
    finally:
        other.close()


def test_no_page_lists_a_task_or_counts_one_as_a_newer_record(built, messy, tmp_path):
    """The day-by-day card lists the records that arrived, and tasks did arrive in its last 30 days; none is
    listed. A task dated after the last review date is not said to be a newer record either (rule 18 is about
    records the pages would count, and no page counts a task)."""
    import shutil

    from calder_abm import intake
    from calder_abm.db import connect
    from dashboard import queries

    ids = [row[0] for row in messy.execute("SELECT DISTINCT account_id FROM firm_activity WHERE account_id IS NOT NULL ORDER BY 1")]
    recent = messy.execute("SELECT COUNT(*) FROM firm_activity WHERE arrived_at > '2026-10-12' AND arrived_at <= '2026-11-11'").fetchone()[0]
    assert recent >= 20
    days = queries.day_by_day(messy, ids, "2026-11-11")
    assert days and all(item["file"] != TASKS for day in days for item in day["records"])
    copy = tmp_path / "later.db"
    shutil.copy(built / "calder_abm.db", copy)
    conn = connect(copy)
    try:
        account, record = conn.execute("SELECT account_id, record_id FROM firm_activity WHERE account_id = 'ACC-001' LIMIT 1").fetchone()
        before = (queries.newer_records(conn, account), intake.after_last_review(conn)["count"])
        conn.execute("UPDATE records SET occurred_at = '2026-12-01', received_at = '2026-12-02' WHERE record_id = ?", (record,))
        assert (queries.newer_records(conn, account), intake.after_last_review(conn)["count"]) == before
    finally:
        conn.close()


def _write_csv(path: Path, headings: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headings)
        writer.writerows(rows)


def test_an_added_tasks_export_is_recognised_by_its_headings_and_moves_no_date(built, tmp_path):
    """A tasks export as Salesforce writes it is recognised by its headings and read as tasks and calls; a meetings
    export with an owner column is still read as meetings. Its rows go to firm_activity, an unknown task type is
    kept and logged (rule 10), and added to the one list they move no review date and are no new record."""
    from calder_abm import intake
    from calder_abm.db import connect
    from dashboard import book

    folder = tmp_path / "inbox"
    folder.mkdir()
    _write_csv(
        folder / "Salesforce tasks.csv",
        ["Account Name", "Assigned To", "Task Subtype", "Subject", "Contact", "Title", "Due Date", "Created Date", "Task ID"],
        [
            ["ABC Corp", "Daniel Reyes", "Call", "Called the CFO about the terms", "Elena Voss", "CFO", "2026-11-10", "2026-11-10", "00T-1"],
            ["ABC Corp", "Daniel Reyes", "Email", "Sent the General Counsel the walkthrough", "Jordan Hale", "General Counsel", "2026-11-12", "2026-11-13", "00T-2"],
            ["Ivenbrook Energy", "Sofia Lindqvist", "Lunch", "Lunch with the CFO", "Marcus Ellery", "CFO", "2026-11-09", "2026-11-09", "00T-3"],
        ],
    )
    _write_csv(
        folder / "Team meetings.csv",
        ["Company", "Contact", "Title", "Activity Type", "Date", "Logged", "Subject", "Owner"],
        [["Ivenbrook Energy", "Marcus Ellery", "CFO", "Discovery meeting", "2026-11-05", "2026-11-05", "Discovery", "Sofia Lindqvist"]],
    )
    screened = {table["name"]: table for table in intake.screen(folder)}
    tasks, meetings = screened["Salesforce tasks.csv"], screened["Team meetings.csv"]
    assert (tasks["kind"], tasks["rows_used"], tasks["rows_not_used"], tasks["unused"]) == ("crm_tasks.csv", 3, 0, [])
    assert meetings["kind"] == "crm_activities.csv" and meetings["unused"] == ["Owner"]
    assert intake._label("crm_tasks.csv") == "tasks and calls"
    report = intake.run(folder, out=tmp_path / "out", keep_rows=True)
    assert "- Salesforce tasks.csv: 3 rows used. 0 rows not used." in report
    assert "a task type the tool does not know was kept as written: 'Lunch'." in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        found = conn.execute("SELECT task_id, owner, kind, happened_at, arrived_at, contact_name FROM firm_activity ORDER BY task_id").fetchall()
        assert [tuple(row) for row in found] == [
            ("00T-1", "Daniel Reyes", "call", "2026-11-10", "2026-11-10", "Elena Voss"),
            ("00T-2", "Daniel Reyes", "email", "2026-11-12", "2026-11-13", "Jordan Hale"),
            ("00T-3", "Sofia Lindqvist", "Lunch", "2026-11-09", "2026-11-09", "Marcus Ellery"),
        ]
        assert conn.execute("SELECT COUNT(*) FROM signals WHERE source_file = ?", (TASKS,)).fetchone()[0] == 0
        # the task dated after the last review date is stored, and not said to be a newer record (no page counts it)
        assert "the last review date" not in report
    finally:
        conn.close()
    staged = _read(tmp_path / "out" / "rows" / TASKS)
    merged = book.merge(built / "raw", [{"stamp": "20261113T000000Z", "label": "Salesforce tasks", "rows": {TASKS: staged}}], tmp_path / "merged")
    item = merged["sets"][0]
    assert item["added_rows"] == 3 and item["records"] == [] and item["joined"] == []
    assert len(_read(tmp_path / "merged" / TASKS)) == len(_read(built / "raw" / TASKS)) + 3


def test_an_added_tasks_export_says_its_look_alikes_and_whose_rows_they_are_and_moves_no_date(presenting_computer):
    """Joined November 27, 2026 (the new export with what an added file may change): a tasks export a leader adds is
    screened like any other table. A company name that is not exactly a name on the list is said before and after it
    is added, and logged, never merged in silence; a row about another leader's company is counted, never named; and
    a task dated after the review date moves no date."""
    import csv
    import io
    import warnings

    from calder_abm.db import connect
    from dashboard import access, book
    from server import app as service

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient

    page = {"X-Calder": "1"}
    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760")
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=page).status_code == 200
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(["Account Name", "Assigned To", "Task Subtype", "Subject", "Contact", "Title", "Due Date", "Created Date", "Task ID"])
    writer.writerow(["ABC Corporation", "Daniel Reyes", "Call", "Called the CFO about the terms", "Elena Voss", "CFO", "2026-11-13", "2026-11-13", "00T-1"])
    writer.writerow(["Quarry Health System", "Tom Becker", "Email", "Sent the agenda", "Jon Doe", "CFO", "2026-11-09", "2026-11-09", "00T-2"])
    files = [("files", ("Salesforce tasks.csv", text.getvalue().encode("utf-8"), "text/csv"))]
    before = client.get("/api/monday").json()["weeks"][-1]["review"]
    reply = client.post("/api/monday/screen", files=files, headers=page)
    (table,) = reply.json()["screen"]["tables"]
    assert table["head"].startswith("tasks and calls"), table["head"]
    assert [line.split(" in this file ")[0] for line in table["read_as"]] == ["'ABC Corporation'"] and "will be read as ABC Corp" in table["read_as"][0]
    assert table["not_yours"] == "1 row is about a company that is not yours. It will be added." and "quarry" not in reply.text.lower()
    reply = client.post("/api/monday/files", files=files, headers=page)
    assert reply.status_code == 200, reply.text
    said = reply.json()["said"]
    assert len(said["read_as"]) == 1 and said["read_as"][0].startswith("'ABC Corporation' in this file was read as ABC Corp") and said["read_as"][0] in said["after"]
    assert said["not_yours"] == "1 row was about a company that is not yours. It was added." and "quarry" not in reply.text.lower()
    assert client.get("/api/monday").json()["weeks"][-1]["review"] == before == "2026-11-11"  # a task moves no date
    conn = connect(book.book_db())
    try:
        logged = [detail for (detail,) in conn.execute("SELECT detail FROM data_quality_issues WHERE detail LIKE '%ABC Corporation%'")]
        tasks = conn.execute("SELECT company_name, account_id IS NOT NULL, owner FROM firm_activity WHERE task_id IN ('00T-1', '00T-2') ORDER BY task_id").fetchall()
    finally:
        conn.close()
    assert logged and [tuple(row) for row in tasks] == [("ABC Corporation", 1, "Daniel Reyes"), ("Quarry Health System", 1, "Tom Becker")]
