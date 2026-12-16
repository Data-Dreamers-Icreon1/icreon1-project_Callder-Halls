"""Folders of a person's own data (December 6, 2026): after the sign-in, the existing data or a new folder that
starts empty. A folder holds only what was added in it; nothing crosses between a folder and the demonstration, or
between two people. The files used here are made up, in the shape of a plain sales export (practice/own_data)."""

from __future__ import annotations

import sqlite3
import warnings
from pathlib import Path

import pytest

from calder_abm import intake
from calder_abm.paths import FOLDER, PROJECT, data_root, elsewhere, home_root
from dashboard import access, folders
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
EXPORT = PROJECT / "practice" / "own_data" / "sales_export"


def _client(person: str, app=None) -> tuple[TestClient, dict]:
    client = TestClient(app or service.create_app(), base_url=HOME)
    signed = client.post("/api/session", json={"person": person, "passcode": access.find(person)["passcode"]}, headers=FROM_THE_PAGE)
    assert signed.status_code == 200
    return client, signed.json()


@pytest.fixture
def daniel(presenting_computer):
    client, signed = _client("daniel")
    client.signed = signed
    return client


def _files() -> list:
    return [("files", (path.name, path.read_bytes(), "text/csv")) for path in sorted(EXPORT.glob("*.csv"))]


def _post(client, url, **kw):
    return client.post(url, headers=FROM_THE_PAGE, **kw)


# ------------------------------------------------------------------ the question after the sign-in


def test_after_the_sign_in_an_account_leader_is_asked_which_data(daniel):
    assert daniel.signed["folder"]["ask"] is True and daniel.signed["folder"]["may"] is True and daniel.signed["folder"]["key"] == ""
    screen = daniel.get("/api/folders").json()
    words = folders.words()
    assert screen["title"] == words["title"] == "Which data do you want to work on?"
    assert screen["existing"]["name"] == "The existing data" and screen["new"]["name"] == "A new folder" and screen["folders"] == []
    # a page opened or loaded again later does not ask again: it goes on with the existing data
    assert daniel.get("/api/session").json()["folder"]["ask"] is False
    assert len(daniel.get("/api/pipeline").json()["rows"]) > 0


def test_management_is_not_asked_and_cannot_start_a_folder(presenting_computer):
    anne, signed = _client("anne")
    assert signed["folder"]["ask"] is False and signed["folder"]["may"] is False
    assert _post(anne, "/api/folders", json={"name": "Mine"}).status_code == 403
    assert not folders.root().exists()


# ------------------------------------------------------------------ a new folder starts empty


def test_a_new_folder_starts_empty_and_the_existing_data_is_untouched(daniel, presenting_computer):
    before = len(daniel.get("/api/pipeline").json()["rows"])
    made = _post(daniel, "/api/folders", json={"name": "Sales test"})
    assert made.status_code == 200 and made.json()["folder"] == {"key": "sales-test", "name": "Sales test", "switch": "Change the data", "label": made.json()["folder"]["label"], "ask": False, "may": True}
    folder = folders.root() / "daniel" / "sales-test"
    assert (folder / folders.MARK).is_file() and (folder / "calder_abm.db").is_file()
    assert folders.root() == presenting_computer / "folders"  # in a test, beside the test's data: never this computer's
    today = daniel.get("/api/monday").json()
    assert [week["empty"] for week in today["weeks"]] == [folders.words()["no_company"]]
    assert today["today"]["package"] is None  # the weekly packages are the demonstration's
    # a page that needs a company says there is none yet, and where to add the files
    empty = daniel.get("/api/pipeline")
    assert empty.status_code == 409 and empty.json()["problem"] == folders.words()["no_company"]
    # back to the existing data: all of it is there, and the folder is listed
    assert _post(daniel, "/api/folder", json={"key": ""}).json()["folder"]["key"] == ""
    assert len(daniel.get("/api/pipeline").json()["rows"]) == before
    listed = daniel.get("/api/folders").json()["folders"]
    assert [(one["key"], one["name"], one["count"], one["open_name"]) for one in listed] == [("sales-test", "Sales test", "No company yet", "Open Sales test")]


def test_a_folders_name_is_checked_and_never_a_path(daniel):
    for bad in ("", "   ", "x" * 41, "!!!"):
        assert _post(daniel, "/api/folders", json={"name": bad}).status_code in (400, 422), bad
    assert _post(daniel, "/api/folders", json={"name": "../../etc"}).json()["folder"]["key"] == "etc"
    assert sorted(path.name for path in (folders.root() / "daniel").iterdir()) == ["etc"]
    again = _post(daniel, "/api/folders", json={"name": "../../ETC"})
    assert again.status_code == 422 and again.json()["problem"] == folders.words()["taken"]
    for key in ("../daniel/etc", "/etc", "etc/..", "ETC"):
        assert _post(daniel, "/api/folder", json={"key": key}).status_code == 404


def test_a_folder_is_only_its_persons(daniel):
    assert _post(daniel, "/api/folders", json={"name": "Sales test"}).status_code == 200
    other, _ = _client(next(person["id"] for person in access.users() if access.can_add(person) and person["id"] != "daniel"))
    assert other.get("/api/folders").json()["folders"] == []
    assert _post(other, "/api/folder", json={"key": "sales-test"}).status_code == 404
    assert len(other.get("/api/pipeline").json()["rows"]) > 0  # still on the existing data


# ------------------------------------------------------------------ the files added in a folder are its list


@pytest.fixture
def filled(daniel):
    assert _post(daniel, "/api/folders", json={"name": "Sales test"}).status_code == 200
    screened = _post(daniel, "/api/monday/screen", files=_files())
    assert screened.status_code == 200
    daniel.screened = screened.json()["screen"]
    added = _post(daniel, "/api/monday/files", files=_files())
    assert added.status_code == 200, added.text
    return daniel


def test_the_files_added_in_a_folder_are_its_whole_list(filled, presenting_computer):
    pipeline = filled.get("/api/pipeline").json()
    names = sorted(row["cells"]["Company"] for row in pipeline["rows"])
    assert len(names) == 12  # the twelve made-up companies of the export, and none of the demonstration's thirty
    today = filled.get("/api/monday").json()
    assert "12 companies are yours" in today["weeks"][-1]["sentence"]
    # the review dates follow the folder's own records: the export ends in December 2017
    assert today["weeks"][-1]["review"].startswith("2017-12")
    # kept inside the folder
    folder = folders.root() / "daniel" / "sales-test"
    assert (folder / "supplied").is_dir() and not (presenting_computer / "supplied").exists()
    # the existing data did not gain a company
    _post(filled, "/api/folder", json={"key": ""})
    back = filled.get("/api/pipeline").json()
    assert len(back["rows"]) == 30 and not set(names) & {row["cells"]["Company"] for row in back["rows"]}
    # and the folder is as it was left
    assert _post(filled, "/api/folder", json={"key": "sales-test"}).status_code == 200
    assert len(filled.get("/api/pipeline").json()["rows"]) == 12


def test_a_company_with_no_owner_on_file_is_the_folders_person_said_and_logged(filled):
    said = " ".join(str(value) for value in _walk(filled.screened))
    assert "12 companies named no owner. In your own folder they are yours." in said
    folder = folders.root() / "daniel" / "sales-test"
    db = next(path for path in sorted(folder.rglob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True) if _has(path, "data_quality_issues"))
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM data_quality_issues WHERE issue_code = 'OWNER_FROM_FOLDER'").fetchone()[0] >= 1


def _has(db: Path, table: str) -> bool:
    with sqlite3.connect(db) as con:
        return bool(con.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone())


def _walk(value):
    if isinstance(value, dict):
        for inner in value.values():
            yield from _walk(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _walk(inner)
    else:
        yield value


# ------------------------------------------------------------------ where things are kept


def test_the_place_follows_the_folder_and_returns(tmp_path, monkeypatch):
    monkeypatch.delenv("CALDER_DATA_DIR", raising=False)
    assert data_root() == home_root() == PROJECT / "data" and not elsewhere() and not folders.own()
    token = FOLDER.set(tmp_path)
    try:
        assert data_root() == tmp_path and home_root() == PROJECT / "data" and elsewhere() and folders.own()
    finally:
        FOLDER.reset(token)
    assert data_root() == PROJECT / "data" and not folders.own() and folders.owner_when_none() == ""


def test_folders_are_not_kept_by_git_and_the_pages_sources_are():
    """A bare "folders/" in .gitignore also left web/src/pages/folders out of git: the built pages were committed,
    their source was not (found December 6, 2026, when a clean copy of the project would not build)."""
    import subprocess

    lines = (PROJECT / ".gitignore").read_text(encoding="utf-8").split()
    assert "/folders/" in lines and "folders/" not in lines
    if not (PROJECT / ".git").exists():
        pytest.skip("not a clone: git cannot say which files it keeps")
    left_out = subprocess.run(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "--", "web/src", "calder_abm", "dashboard", "server", "config", "tests"], cwd=PROJECT, capture_output=True, text=True, check=True).stdout.split("\n")
    left_out = [name for name in left_out if name and "__pycache__" not in name and not name.endswith((".pyc", ".db")) and "/shots" not in name]
    assert not left_out, left_out
    kept = subprocess.run(["git", "ls-files", "--", "web/src/pages/folders"], cwd=PROJECT, capture_output=True, text=True, check=True).stdout.split()
    assert sorted(kept) == ["web/src/pages/folders/folders.css", "web/src/pages/folders/index.tsx"]


# ------------------------------------------------------------------ a plain sales export (one row a deal)


def _table(name: str) -> dict:
    return next(table for table in intake.screen(EXPORT) if table["name"] == name)


def test_a_plain_sales_export_is_read_by_its_headings():
    deals = _table("sales_pipeline.csv")
    lines = [line.split(": ", 1)[1] for line in deals["lines"]]
    assert lines[0] == "read as opportunities, recognised by its headings."
    # a repeated gap is one line with a count, and rows that name no company are said
    assert "9 rows are missing occurred_at. Those rows were not used." in lines
    assert "18 rows name no company. They were left out." in lines
    assert not [line for line in lines if line.startswith("a row is missing")]
    # an open deal with no day for its stage counts from the day it was opened, and that is said
    assert "45 deals have no day for the stage, only engage_date, the day the deal was opened. Each counts from that day, marked Inferred." in lines
    assert "The export does not say when a row was entered. Each row counts from the day it happened." in lines
    assert lines[-1] == "213 rows used. 27 rows not used."


def test_what_the_export_holds_that_the_tool_does_not_read_is_said_not_guessed():
    for name in ("products.csv", "sales_teams.csv"):
        assert not _table(name).get("kind")  # no product list or sales team is read
    assert _table("accounts.csv")["kind"]


def test_a_heading_with_underscores_is_found_by_its_words_and_only_when_it_is_not_found_as_written():
    table = {"close date": "Close Date", "account_id": "account_id", "account id": "Account ID"}
    assert intake._as("Close_Date", table) == intake._as("close-date", table) == intake._as("Close Date", table) == "close date"
    assert intake._as("account_id", table) == "account_id"  # the tool's own column name means what it meant
    # a heading is not a column only because its words are the column's name: the settings must say so
    assert intake._as("Activity Type", {"activity_type": "activity_type"}) not in {"activity_type": 1}


def test_the_stand_in_is_made_up_and_no_outside_data_set_is_in_the_project():
    made = (PROJECT / "practice" / "own_data" / "make_sales_shape.py").read_text(encoding="utf-8")
    assert "made up" in made.lower() or "synthetic" in made.lower()
    assert sum(1 for _ in (EXPORT / "accounts.csv").open(encoding="utf-8")) == 13  # twelve made-up companies and the headings


# ------------------------------------------------------------------ found with the real export, December 6, 2026


def test_rows_whose_headings_disagree_are_said_once_with_a_count(tmp_path):
    """8,800 deals put one line a row on the page. The first row keeps its values; the rest are counted."""
    (tmp_path / "accounts_export.csv").write_text(
        "Account ID,Company,company_name,Website\n"
        "R1,Right One,Wrong One,one.example\n"
        "R2,Right Two,Wrong Two,two.example\n"
        "R3,Right Three,Wrong Three,three.example\n"
        "R4,Kept Co,Kept Co,kept.example\n",
        encoding="utf-8",
    )
    table = next(table for table in intake.screen(tmp_path) if table["name"] == "accounts_export.csv")
    said = [line.split(": ", 1)[1] for line in table["lines"] if "disagree" in line]
    assert said == ['in 3 rows the headings disagree. The first: Company is "Right One" and company_name is "Wrong One". Those rows were not used.']
    assert table["rows_used"] == 1 and table["rows_not_used"] == 3 and any("disagree" in line for line in table["first"])


def test_a_proposed_reading_may_not_give_a_column_the_file_already_has():
    """A model gave the day a deal was opened as the day of its stage, beside the file's own close date: two headings
    for one column, and every closed deal (most of the file) would have been refused. The check now says no."""
    from calder_abm.config_loader import load_all

    cfg = load_all()["source_mappings"]
    heads = (EXPORT / "sales_pipeline.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    doubled = {"kind": "crm_opportunities.csv", "columns": [["engage_date", "occurred_at"], ["engage_date", "received_at"]]}
    assert intake.headings_problem(heads, doubled, cfg["intake"], cfg["files"]) == "the table's heading close_date is already read as occurred_at"
    # a heading the settings do not read may still be given a column
    fine = {"kind": "crm_opportunities.csv", "columns": [["engage_date", "received_at"]]}
    assert intake.headings_problem(heads, fine, cfg["intake"], cfg["files"]) == ""


def test_a_proposed_reading_that_uses_fewer_rows_is_not_offered():
    from dashboard.views import add_data

    before = {"kind": "crm_opportunities.csv", "rows_used": 7212, "rows_not_used": 1588, "unused": ["sales_agent", "product"]}
    assert not add_data._reads_more(before, before | {"rows_used": 500, "rows_not_used": 8300})
    assert not add_data._reads_more(before, dict(before))
    assert add_data._reads_more(before, before | {"unused": ["product"]})
    # a table the rules did not read at all: any reading of it is more
    assert add_data._reads_more({"kind": "", "rows_used": 0, "rows_not_used": 0, "unused": []}, before)


def test_a_folders_list_is_built_once_and_not_again_at_every_page(filled, monkeypatch):
    """Found with the real export (7,212 deals): the check "is the list still for the right date?" used the
    demonstration's dates inside a folder, so the list was built again at every request and every page took 13 s."""
    from dashboard import book

    def again(*_args, **_kwargs):
        raise AssertionError("the folder's list was built again")

    monkeypatch.setattr(book, "rebuild", again)
    for path in ("/api/monday", "/api/pipeline", "/api/accounts", "/api/partners"):
        assert filled.get(path).status_code == 200, path
    company = filled.get("/api/accounts").json()["companies"][0]["id"]
    for tail in ("", "/proof", "/forecast"):
        assert filled.get(f"/api/accounts/{company}{tail}").status_code == 200, tail


def test_many_signed_agreements_are_counted_not_said_one_by_one(filled):
    """A company with dozens of won deals had one sentence a deal at the top of its page (36 on one company of the real
    export). More than three are now a count, a span, a total and the newest in full."""
    import json
    import re

    seen = 0
    for company in filled.get("/api/accounts").json()["companies"]:
        text = json.dumps(filled.get(f"/api/accounts/{company['id']}").json())
        each = set(re.findall(r"for \$[\d,]+ was signed on [A-Z][a-z]+ \d+, \d{4}", text))
        assert len(each) <= 3, f"{company['name']}: {len(each)} agreements said one by one"
        found = re.search(r"(\d+) agreements were signed, from [A-Z][a-z]+ \d+, \d{4} to [A-Z][a-z]+ \d+, \d{4}, for \$[\d,]+ in all\. The newest: .+? was signed on [A-Z][a-z]+ \d+, \d{4}\.", text)
        if found:
            assert int(found.group(1)) > 3
            seen += 1
    assert seen >= 6  # most of the twelve made-up companies have more than three won deals


def test_every_session_answer_names_the_script_the_page_loads_now(daniel):
    """So a tab that still runs an earlier copy's script loads itself again (web/src/App.tsx, fresh): found
    December 6, 2026, when a tab from three days before drew the old pages against the new service."""
    import re

    from server import site

    named = re.search(r'src="(/assets/[^"]+\.js)"', site.INDEX.read_text(encoding="utf-8")).group(1)
    assert site.script() == named and (site.ASSETS / named.rsplit("/", 1)[1]).is_file()
    assert daniel.signed["copy"]["script"] == named
    assert daniel.get("/api/session").json()["copy"]["script"] == named
    out = daniel.delete("/api/session", headers=FROM_THE_PAGE)
    assert out.status_code == 200 and out.json()["copy"]["script"] == named
    assert daniel.get("/api/session").json()["copy"]["script"] == named  # the sign-in screen too
