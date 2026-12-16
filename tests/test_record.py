"""The record of what was done (dashboard/record.py): one row for each thing a person does, kept as evidence.

What is held here: every listed action adds one row with who, what, when and which company; rows are only ever
added, and Start again, taking a note back and building the list again leave them as they are; no passcode and
no key is ever in the file; a cell a spreadsheet could work out as a formula is kept as text; a person sees and
downloads their own rows only; no rule reads the file; the earlier dashboard writes to the same file; and a
record that cannot be written does not stop what the person was doing. No network: the test client talks to the
service inside this process, and no model is called.
"""

from __future__ import annotations

import csv
import io
import os
import re
import warnings
from datetime import datetime
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, book, open_data, record, write_back
from dashboard.queries import pipeline_rows, reviews
from dashboard.views import record as record_view
from dashboard.views import sign_in, today
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
OTHER = PROJECT / "Data packages" / "Other formats"
QUESTION = "What are we doing with Hart & Voss Logistics?"
TYPED = "Chased the risk partner. Conflict check cleared."


def _in(client: TestClient, person: str = "daniel") -> None:
    assert client.post("/api/session", json={"person": person, "passcode": access.find(person)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200


def _file() -> bytes:
    return record.path().read_bytes() if record.path().exists() else b""


def _rows() -> list[dict]:
    return record.rows()


def _company(client: TestClient, name: str) -> str:
    return next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == name)


def _add_package(client: TestClient) -> dict:
    name = client.get("/api/monday").json()["today"]["package"]["name"]
    said = client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE)
    assert said.status_code == 200, said.text
    return said.json()["said"]


def test_every_action_adds_one_row_and_no_row_is_ever_changed_or_removed(presenting_computer, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "key-that-must-never-be-written-0123456789")
    client = TestClient(service.create_app(), base_url=HOME)
    seen: list[bytes] = [_file()]

    def step(action: str) -> dict:
        """The file after one action: everything that was there is still there, byte for byte, and one row came."""
        now = _file()
        assert now.startswith(seen[-1]) and len(now) > len(seen[-1]), action
        added = list(csv.reader(io.StringIO(now[len(seen[-1]):].decode("utf-8-sig"), newline="")))
        added = [row for row in added if row != record.COLUMNS]
        assert len(added) == 1 and added[0][record.COLUMNS.index("Action")] == action, (action, added)
        seen.append(now)
        return dict(zip(record.COLUMNS, added[0]))

    # a wrong passcode is not a thing a person did on the pages: nothing is written, and nothing of it is kept
    assert client.post("/api/session", json={"person": "daniel", "passcode": "not-the-passcode"}, headers=FROM_THE_PAGE).status_code == 401
    assert _file() == seen[-1]

    _in(client)
    row = step(record.SIGNED_IN)
    assert (row["Person id"], row["Person"], row["Role"]) == ("daniel", "Daniel Reyes", "Account leader")
    assert row["Review date"] == "2026-11-11" and row["Company"] == "" and row["Details"] == ""
    # the date and time on the computer's clock, with its time zone
    moment = datetime.fromisoformat(row["When"])
    assert moment.tzinfo is not None and abs((datetime.now().astimezone() - moment).total_seconds()) < 120 and row["Time zone"]

    said = _add_package(client)
    row = step(record.ADDED_PACKAGE)
    assert row["Details"].startswith("File: 2026-11-16 Week 1.xlsx.") and all(line in row["Details"] for line in said["lines"])
    assert row["What changed"] == f"{said['label']} {said['after']}" and row["Review date"] == "2026-11-16"

    # a question with a saved answer: no call, and the row says so
    hv = _company(client, "Hart & Voss Logistics")
    page = client.get(f"/api/accounts/{hv}").json()
    answer = client.post(f"/api/accounts/{hv}/ask", json={"question": QUESTION, "review": page["review"], "live": False}, headers=FROM_THE_PAGE).json()
    assert answer["status"] == "answered"
    row = step(record.ASKED_AI)
    assert (row["Company id"], row["Company"], row["Review date"]) == (hv, "Hart & Voss Logistics", "2026-11-16")
    assert f"Question: “{QUESTION}”" in row["Details"] and "a saved answer, with no call" in row["Details"] and "about $" in row["Details"]

    # a note written back: the full words, the outcome, the day, and each answer before and after as the page says it
    form = page["write"]["form"]
    written = client.post(f"/api/accounts/{hv}/notes", json={"text": TYPED, "day": form["day"], "outcome": form["outcomes"][0], "review": page["review"]}, headers=FROM_THE_PAGE).json()["written"]
    row = step(record.WROTE_NOTE)
    assert f"Words typed: “{TYPED}”" in row["Details"] and "outcome picked: none" in row["Details"] and f"day of the call: {form['day']}" in row["Details"]
    assert (row["Company id"], row["Company"]) == (hv, "Hart & Voss Logistics")
    changed = [item for item in written["items"] if item["changed"]]
    assert changed and all(f"{item['what']}: {item['text']}" in row["What changed"] for item in changed)
    assert all(f"{item['what']}: {item['text']} The same as before." in row["What changed"] for item in written["items"] if not item["changed"])
    note_id = re.search(r"saved as note (\S+):", row["Details"]).group(1)

    # the note is taken back: it leaves the list, and both rows about it stay
    gone = client.delete(f"/api/accounts/{hv}/notes/{note_id}", params={"review": page["review"]}, headers=FROM_THE_PAGE)
    assert gone.status_code == 200, gone.text
    row = step(record.TOOK_NOTE_BACK)
    assert note_id in row["Details"] and f"“{TYPED}”" in row["Details"] and "Next step: was" in row["What changed"]
    assert not write_back.read()

    # a file of the person's own, then one the tool cannot read
    files = [("files", ("HubSpot meetings.csv", (OTHER / "HubSpot meetings.csv").read_bytes(), "text/csv"))]
    assert client.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).status_code == 200
    row = step(record.ADDED_FILE)
    assert row["Details"].startswith("File: HubSpot meetings.csv.")
    assert client.post("/api/monday/files", files=[("files", ("nothing.csv", b"a,b\n1,2\n", "text/csv"))], headers=FROM_THE_PAGE).status_code == 400
    row = step(record.ADD_REFUSED)
    assert row["Details"].startswith("File: nothing.csv.") and "\n" not in row["Details"]

    # the button that asks the AI how to read a file: with no key nothing is sent, and the press is still a row
    screened = client.post("/api/monday/screen", params={"ai": "true"}, files=[("files", ("My call log.csv", (OTHER / "My call log.csv").read_bytes(), "text/csv"))], headers=FROM_THE_PAGE)
    assert screened.status_code == 200
    row = step(record.ASKED_HEADINGS)
    assert "My call log.csv" in row["Details"] and "Customer" not in row["Details"]  # the file's name, never a heading or a value
    # screening without that button is looking, not doing: no row
    assert client.post("/api/monday/screen", files=[("files", ("My call log.csv", (OTHER / "My call log.csv").read_bytes(), "text/csv"))], headers=FROM_THE_PAGE).status_code == 200
    assert _file() == seen[-1]

    # Start again takes every added file off the list. The record is outside what it clears: every row stays
    before = _rows()
    assert client.post("/api/monday/start-again", json={}, headers=FROM_THE_PAGE).json()["went_back"]
    row = step(record.STARTED_AGAIN)
    assert "Taken off the list:" in row["Details"] and "taken off the list, and the list was built again" in row["What changed"]
    assert not open_data.list_runs() and _rows()[: len(before)] == before
    assert open_data.runs_root() not in record.path().parents and record.path().parent.name == "record"

    # pages that are only looked at add nothing
    for address in ("/api/monday", "/api/pipeline", "/api/partners", f"/api/accounts/{hv}", f"/api/accounts/{hv}/ask", "/api/record.csv", "/api/record.xlsx"):
        assert client.get(address).status_code == 200
    assert _file() == seen[-1]

    assert client.delete("/api/session", headers=FROM_THE_PAGE).status_code == 200
    step(record.SIGNED_OUT)

    # building the list again from nothing does not touch the record either
    book.rebuild()
    assert _file() == seen[-1]
    # never a passcode, never a key
    text = _file().decode("utf-8-sig")
    assert not [user["id"] for user in access.users() if user["passcode"] in text]
    assert "key-that-must-never-be-written" not in text and "not-the-passcode" not in text
    assert [row["Action"] for row in _rows()] == [
        record.SIGNED_IN, record.ADDED_PACKAGE, record.ASKED_AI, record.WROTE_NOTE, record.TOOK_NOTE_BACK, record.ADDED_FILE,
        record.ADD_REFUSED, record.ASKED_HEADINGS, record.STARTED_AGAIN, record.SIGNED_OUT,
    ]


def test_typed_text_never_runs_as_a_formula(presenting_computer):
    risky = ["=1+1", "+1", "-2", "@SUM(A1)", "\tx", "\rx", "'quoted"]
    for text in risky:
        assert record.safe(text) == "'" + text and record.plain(record.safe(text)) == text
    for text in ["plain words", "", "1 = 1", "a-b", "Words typed: “=1+1”"]:
        assert record.safe(text) == text and record.plain(text) == text
    # a row whose every free cell begins with a risky character
    daniel = access.find("daniel")
    assert record.add(daniel, record.WROTE_NOTE, {"id": "=A1", "name": "+Corp"}, "2026-11-11", '=HYPERLINK("http://example.invalid","x")', "-1 was, now @2")
    kept = list(csv.reader(io.StringIO(record.path().read_text(encoding="utf-8-sig"), newline="")))
    assert kept[0] == record.COLUMNS
    cells = dict(zip(record.COLUMNS, kept[-1]))
    assert cells["Company id"] == "'=A1" and cells["Company"] == "'+Corp" and cells["Details"].startswith("'=HYPERLINK") and cells["What changed"].startswith("'-1")
    assert not [cell for cell in kept[-1] if cell.startswith(("=", "+", "-", "@", "\t", "\r"))]
    # the CSV to download keeps the guard; the Excel file holds every cell as text, with the words as typed
    mine = record.rows("daniel")
    down = list(csv.reader(io.StringIO(record.as_csv(mine).decode("utf-8-sig"), newline="")))
    assert down[0] == record.COLUMNS and down[-1] == kept[-1]
    from openpyxl import load_workbook

    sheet = load_workbook(io.BytesIO(record.as_xlsx(mine))).active
    assert [cell.value for cell in sheet[1]] == record.COLUMNS
    last = {name: sheet.cell(row=sheet.max_row, column=index) for index, name in enumerate(record.COLUMNS, start=1)}
    assert last["Details"].value == '=HYPERLINK("http://example.invalid","x")' and last["Company id"].value == "=A1"
    assert {cell.data_type for line in sheet.iter_rows() for cell in line if cell.value is not None} == {"s"}  # text, never a formula

    # a note a person types with a formula in it is kept word for word, inside a cell that begins with plain words
    client = TestClient(service.create_app(), base_url=HOME)
    _in(client)
    _add_package(client)
    hv = _company(client, "Hart & Voss Logistics")
    page = client.get(f"/api/accounts/{hv}").json()
    form = page["write"]["form"]
    typed = '=cmd|"/c calc"!A1 and @home'
    assert client.post(f"/api/accounts/{hv}/notes", json={"text": typed, "day": form["day"], "outcome": form["outcomes"][0], "review": page["review"]}, headers=FROM_THE_PAGE).status_code == 200
    note = record.rows("daniel")[-1]
    assert note["Action"] == record.WROTE_NOTE and f"Words typed: “{typed}”" in note["Details"]


def test_a_person_sees_and_downloads_their_own_rows_only(presenting_computer):
    daniel, maya = TestClient(service.create_app(), base_url=HOME), None
    app = service.create_app()
    daniel, maya = TestClient(app, base_url=HOME), TestClient(app, base_url=HOME)
    # nobody signed in: no record to download
    assert daniel.get("/api/record.csv").status_code == 401 and daniel.get("/api/record.xlsx").status_code == 401
    _in(daniel, "daniel")
    _in(maya, "maya")
    _add_package(maya)
    assert {row["Person id"] for row in _rows()} == {"daniel", "maya"} and len(_rows()) == 3

    box = daniel.get("/api/monday").json()["record"]
    assert box["label"] == record_view.LABEL == "Record of what was done" and box["note"] == "What you add and write here is recorded."
    assert box["count"].startswith("1 row. The newest: Signed in, ") and box["problem"] == ""
    assert box["csv"] == {"label": "Download (CSV)", "href": "/api/record.csv"} and box["xlsx"] == {"label": "Download (Excel)", "href": "/api/record.xlsx"}
    assert maya.get("/api/monday").json()["record"]["count"].startswith("2 rows. The newest: Added a data package, ")

    sent = daniel.get("/api/record.csv")
    assert sent.headers["content-type"] == "text/csv; charset=utf-8" and sent.headers["content-disposition"] == 'attachment; filename="what-was-done-daniel.csv"'
    assert sent.content.startswith("﻿".encode("utf-8"))  # a spreadsheet reads the quotation marks right
    mine = list(csv.DictReader(io.StringIO(sent.content.decode("utf-8-sig"), newline="")))
    assert [row["Action"] for row in mine] == [record.SIGNED_IN] and "Maya" not in sent.text and "maya" not in sent.text
    from openpyxl import load_workbook

    excel = daniel.get("/api/record.xlsx")
    assert excel.headers["content-disposition"] == 'attachment; filename="what-was-done-daniel.xlsx"'
    sheet = load_workbook(io.BytesIO(excel.content)).active
    assert sheet.max_row == 2 and sheet.cell(row=2, column=record.COLUMNS.index("Person") + 1).value == "Daniel Reyes"
    theirs = list(csv.DictReader(io.StringIO(maya.get("/api/record.csv").content.decode("utf-8-sig"), newline="")))
    assert [row["Action"] for row in theirs] == [record.SIGNED_IN, record.ADDED_PACKAGE] and {row["Person"] for row in theirs} == {"Maya Okafor"}
    # the time in the line is the row's own, in words
    assert record_view.when_words("2026-11-22T16:08:31-05:00") == "November 22, 2026 at 4:08 pm"
    assert record_view.when_words("2026-11-22T00:05:00-05:00") == "November 22, 2026 at 12:05 am"


def test_no_rule_reads_the_record_and_it_changes_no_answer(presenting_computer):
    def answers() -> list[tuple]:
        conn = connect(book.current_db())
        try:
            last = reviews(conn)[-1]
            return [(row["account_id"], row["label"], row["trend"], row["confidence"], row["attention"], row["priority_score"], row["title"]) for row in pipeline_rows(conn, last)]
        finally:
            conn.close()

    daniel = access.find("daniel")
    today.add([("2026-11-16 Week 1.xlsx", (PROJECT / "Data packages" / "2026-11-16 Week 1.xlsx").read_bytes())], "", daniel["name"])
    before = answers()
    # a record full of words the rules know, on a company they decide about: nothing may come of it
    for _ in range(40):
        assert record.add(daniel, record.WROTE_NOTE, {"id": "ACC-001", "name": "ABC Corp"}, "2026-11-16", "They gave a verbal yes. The agreement is signed.", "Stage: was Proposal, now Signed.")
    book.rebuild()
    assert answers() == before
    # the rules, the intake and the list-keeping never name the record; only the code that writes a row does
    readers = [path for folder in ("calder_abm", "config", "sql") for path in (PROJECT / folder).rglob("*") if path.is_file() and path.suffix in {".py", ".yaml", ".sql"}]
    readers += [PROJECT / "dashboard" / name for name in ("book.py", "open_data.py", "queries.py", "partners.py", "spend.py", "call_sheet.py")]
    assert not [path.name for path in readers if re.search(r"what-was-done|dashboard\.record|import record|record\.add", path.read_text(encoding="utf-8"))]
    # the record is not among the demonstration files, not among the added data sets, and git does not keep it
    assert "record/" in (PROJECT / ".gitignore").read_text(encoding="utf-8").split()
    assert record.path().parent != open_data.runs_root() and open_data.runs_root() not in record.path().parents


def test_the_record_never_carries_the_forecast(presenting_computer, monkeypatch):
    """The forecast decides nothing and no page but the company's own Forecast tab reads it (RULES.md rule 34); a row
    says what changed in the page's own words, each compared answer before and after (rule 35). The two were built on
    two branches and joined on November 27, 2026. The rows that say what changed (a data package, a note written back
    on a company with an open opportunity, taking it back, Start again) are written with no call into
    dashboard/forecast.py, and no row holds a line of that company's Forecast tab or a word of forecast."""
    from dashboard import forecast

    real = {name: getattr(forecast, name) for name in ("learn", "history", "chances", "forward", "company")}
    called: list[str] = []
    for name, function in real.items():
        monkeypatch.setattr(forecast, name, lambda *args, _name=name, _function=function, **kwargs: called.append(_name) or _function(*args, **kwargs))
    client = TestClient(service.create_app(), base_url=HOME)
    _in(client)
    _add_package(client)
    abc = _company(client, "ABC Corp")
    page = client.get(f"/api/accounts/{abc}").json()
    form = page["write"]["form"]
    said = client.post(f"/api/accounts/{abc}/notes", json={"text": TYPED, "day": form["day"], "outcome": form["outcomes"][0], "review": page["review"]}, headers=FROM_THE_PAGE)
    assert said.status_code == 200, said.text
    assert not called, sorted(set(called))
    # ABC Corp's Forecast tab on the list as it is now, with the note on it
    conn = connect(book.current_db())
    try:
        tab = real["company"](conn, next(row for row in pipeline_rows(conn, page["review"]) if row["account_id"] == abc), page["review"], access.find("daniel"))
    finally:
        conn.close()
    called.clear()
    note_id = re.search(r"saved as note (\S+):", _rows()[-1]["Details"]).group(1)
    assert client.delete(f"/api/accounts/{abc}/notes/{note_id}", params={"review": page["review"]}, headers=FROM_THE_PAGE).status_code == 200
    assert client.post("/api/monday/start-again", json={}, headers=FROM_THE_PAGE).json()["went_back"]
    assert not called, sorted(set(called))
    found = _rows()
    assert [row["Action"] for row in found] == [record.SIGNED_IN, record.ADDED_PACKAGE, record.WROTE_NOTE, record.TOOK_NOTE_BACK, record.STARTED_AGAIN]
    assert tab["line"].endswith("that ABC Corp signs by May 15, 2027.") and tab["totals"]  # what the record must not carry
    lines = [tab[key] for key in ("title", "line", "which", "moved_note", "not", "forward") if tab[key]]
    lines += [item["text"] for item in tab["moved"]] + tab["unseen"] + tab["totals"] + tab["how"]
    text = " ".join(" ".join(row.values()) for row in found)
    assert not re.search(r"forecast|\bin (10|20) that\b|chances added up", text, re.IGNORECASE)
    assert not [line for line in lines if line in text]


def test_a_sign_out_on_any_port_is_recorded(presenting_computer):
    """The sign-in cookie is named for its port (calder_session_8761, server/app.py, November 27, 2026). The row of a
    sign-out reads that same cookie, so a copy on 8761 records who signed out, as 8760 does (found when the branch
    of the per-port cookie was joined with the record: the row read the name of 8760 only)."""
    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8761")
    _in(client)
    assert [row["Action"] for row in _rows()] == [record.SIGNED_IN]
    assert client.delete("/api/session", headers=FROM_THE_PAGE).status_code == 200
    assert [(row["Action"], row["Person id"]) for row in _rows()] == [(record.SIGNED_IN, "daniel"), (record.SIGNED_OUT, "daniel")]


def test_the_earlier_dashboard_writes_to_the_same_file(presenting_computer, app_as):
    at = app_as("daniel", timeout=120)
    assert [row["Action"] for row in _rows()] == [record.SIGNED_IN]
    next(button for button in at.sidebar.button if button.label == "Add the data package").click().run()
    assert not at.exception, [x.message for x in at.exception]
    assert [row["Action"] for row in _rows()] == [record.SIGNED_IN, record.ADDED_PACKAGE] and _rows()[-1]["Person"] == "Daniel Reyes"
    next(button for button in at.sidebar.button if button.label == "Sign out").click().run()
    assert [row["Action"] for row in _rows()][-1] == record.SIGNED_OUT
    # the shared functions both dashboards call are the ones that write: a note, and Start again
    daniel = access.find("daniel")
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        row = next(item for item in pipeline_rows(conn, dates[-1]) if item["account_name"] == "Hart & Voss Logistics")
        write_back.save(conn, daniel, row, dates, dates[-1], TYPED, dates[-1])
    finally:
        conn.close()
    runs = today.added_runs()
    today.take_off(runs, today.start_again_what(runs), by=daniel)
    sign_in.left(daniel)
    assert [row["Action"] for row in _rows()][-3:] == [record.WROTE_NOTE, record.STARTED_AGAIN, record.SIGNED_OUT]
    assert "Needs: was Verify, now Revive." in _rows()[-3]["What changed"]


def test_a_record_that_cannot_be_written_does_not_stop_the_person_and_the_page_says_so(presenting_computer, monkeypatch, tmp_path):
    client = TestClient(service.create_app(), base_url=HOME)
    blocked = tmp_path / "not-a-folder"
    blocked.write_text("a file stands where the folder should be", encoding="utf-8")
    monkeypatch.setenv("CALDER_RECORD_DIR", str(blocked))
    assert record.path() == blocked / record.FILE
    _in(client)  # signing in still works
    assert _add_package(client)["after"].endswith("because of the records added.")  # and so does adding the week's data
    box = client.get("/api/monday").json()["record"]
    assert box["problem"].startswith("The record of what was done could not be written on this computer") and box["count"] == record_view.NOTHING
    # the cause in words or no cause at all, never the error's name (it said "(OSError)": the launch tester, November 28, 2026)
    assert box["problem"] == "The record of what was done could not be written on this computer. What you did was still done."
    # once it can be written again, the page stops saying so
    monkeypatch.setenv("CALDER_RECORD_DIR", str(tmp_path / "kept"))
    _add_package(client)
    assert client.get("/api/monday").json()["record"]["problem"] == "" and [row["Action"] for row in _rows()] == [record.ADDED_PACKAGE]
    # a call from a script or a test with nobody signed in records nothing, and is not a problem
    assert record.add("", record.ADDED_FILE) is False and record.add(None, record.SIGNED_IN) is False and record.problem() == ""


def test_the_page_draws_the_line_and_words_nothing_itself():
    # look B: Today's foot has the button (Python's label) and draws the part under it; the part is in WeekData.tsx
    foot = (PROJECT / "web" / "src" / "Monday.tsx").read_text(encoding="utf-8")
    assert "{record.label}" in foot and "<RecordOfWhatWasDone words={record} id={recordId} />" in foot
    page = (PROJECT / "web" / "src" / "WeekData.tsx").read_text(encoding="utf-8")
    for word in ("words.note", "words.count", "words.kept", "words.csv.href", "words.csv.label", "words.xlsx.href", "words.xlsx.label", "words.problem"):
        assert word in page, word
    # Python decides the words: none of them is typed into the page
    sources = "".join(path.read_text(encoding="utf-8") for path in (PROJECT / "web" / "src").glob("*.ts*"))
    for sentence in (record_view.LABEL, record_view.NOTE, record_view.KEPT, record_view.CSV, record_view.EXCEL, record_view.NOTHING):
        assert sentence not in sources, sentence
    assert any("done-record" in path.read_text(encoding="utf-8") for path in (PROJECT / "web" / "dist" / "assets").glob("*.js"))
    # the rule is written down, and the service still keeps no log of requests
    rules = (PROJECT / "RULES.md").read_text(encoding="utf-8")
    assert "\n35. The record of what was done" in rules and "dashboard/record.py" in rules
    assert load_all()["roles"]  # the settings still load: the record has no setting of its own
    assert os.environ.get("CALDER_DATA_DIR")  # the tests never write a record into the project folder
    assert Path(record.path()).is_relative_to(Path(os.environ["CALDER_DATA_DIR"]))


def test_start_again_in_the_record_names_only_the_persons_own_companies(monkeypatch):
    """The page's "What went back" names only the person's own companies (demo-fixes, #55). Their row in the
    record, which they download, must not name another leader's company either (found when merging #46 with #55)."""
    daniel, maya = access.find("daniel"), access.find("maya")
    gone = {"last_was": "2026-12-14", "last_now": "2026-11-11", "gone": [], "gone_rows": [], "changed": [
        {"name": "Mine Ltd", "owner": daniel["name"], "was": "Signed", "now": "Proposal", "step_was": "a", "step_now": "b"},
        {"name": "Not Mine Ltd", "owner": maya["name"], "was": "Stalled", "now": "Verbal win", "step_was": "a", "step_now": "b"},
    ]}
    written: list[dict] = []
    monkeypatch.setattr(today, "added_runs", lambda: [{"root": "x", "label": "Week 1"}])
    monkeypatch.setattr(open_data, "delete_run", lambda _root: None)
    monkeypatch.setattr(book, "snapshot", lambda: {})
    monkeypatch.setattr(book, "rebuild", lambda: None)
    monkeypatch.setattr(book, "went_back", lambda _before, _after: dict(gone))
    monkeypatch.setattr(record, "add", lambda *args, **kwargs: written.append({"args": args, **kwargs}) or True)
    today.take_off([{"root": "x", "label": "Week 1"}], "'Week 1' was", by=daniel)
    said = written[-1]["changed"]
    # joined with next on November 27, 2026: the sentence of November 26 gives the count of the others first, so the
    # colon is followed by the person's own companies (it said "... 1 other company" before); the other is still a count
    assert "Not Mine Ltd" not in said and said.endswith("2 companies on the firm's list are different now; 1 of them is yours: Mine Ltd: was Signed, now Proposal.")
    # the data admin, who sees every company, still gets every name
    today.take_off([{"root": "x", "label": "Week 1"}], "'Week 1' was", by=access.find("sam"))
    assert "Not Mine Ltd" in written[-1]["changed"]


def test_the_record_says_a_full_disk_and_a_folder_that_cannot_be_written_in_words(monkeypatch, tmp_path):
    """Found by the launch tester on November 28, 2026: on a folder that could not be written the page said "The
    record of what was done could not be written on this computer (OSError)." Now the two causes a person can put
    right are said in words (dashboard/disk.py), and no error's name is shown."""
    import errno

    monkeypatch.setenv("CALDER_RECORD_DIR", str(tmp_path / "kept"))
    for number, why in ((errno.EROFS, ": its folder cannot be written"), (errno.EACCES, ": its folder cannot be written"), (errno.ENOSPC, ": the disk is full"), (errno.EIO, "")):
        def no(*args, _number=number, **kwargs):
            raise OSError(_number, os.strerror(_number))

        with monkeypatch.context() as broken:
            broken.setattr(Path, "mkdir", no)
            assert record.add("Daniel Reyes", record.SIGNED_IN, review="2026-11-11") is False
        assert record.problem() == f"The record of what was done could not be written on this computer{why}. What you did was still done."
    assert record.add("Daniel Reyes", record.SIGNED_IN, review="2026-11-11") is True and record.problem() == ""
