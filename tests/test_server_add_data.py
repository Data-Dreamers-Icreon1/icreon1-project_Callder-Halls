"""Add new data through the service: the screening before anything is added, the AI's proposal for a table the
rules do not know (only on the press that carried the cost, and with headings only), and the add with the headings
a person confirmed. Each test starts from the demonstration alone. No network: a stand-in answers for the model."""

from __future__ import annotations

import json
import warnings

import pytest

from calder_abm import intake
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, book, headings, open_data
from dashboard.views import add_data, today
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
OTHER = PROJECT / "Data packages" / "Other formats"
CALL_LOG, HUBSPOT = "My call log.csv", "HubSpot meetings.csv"
MODEL = "google:gemini-3.1-flash-lite"
GOOD = {
    "tables": [
        {
            "table": 1,
            "kind": "crm_activities.csv",
            "columns": [
                {"heading": "Customer", "column": "company_name"},
                {"heading": "Day", "column": "occurred_at"},
                {"heading": "Day", "column": "received_at"},
                {"heading": "What we did", "column": "activity_type"},
                {"heading": "Spoke to", "column": "person_name"},
                {"heading": "Their job", "column": "role"},
                {"heading": "Remarks", "column": "subject"},
            ],
        }
    ]
}


def _files() -> list:
    return [("files", (name, (OTHER / name).read_bytes(), "text/csv")) for name in (HUBSPOT, CALL_LOG)]


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")  # the setting on file: the sign-in screen offers Daniel Reyes
    # a computer with no key, whatever is on the one the tests run on
    monkeypatch.setattr(headings, "state", lambda cfg=None: {"ready": False, "model": MODEL, "why": "no key"})
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


@pytest.fixture
def model(monkeypatch):
    """A stand-in for the model, and a computer where it can be asked. It keeps what it was sent."""
    sent: list[str] = []

    def answer(_model, payload, _client, _sleeper):
        sent.append(payload)
        return json.dumps(GOOD), {"input": 900, "output": 200}, "stop"

    monkeypatch.setattr(headings, "state", lambda cfg=None: {"ready": True, "model": MODEL, "why": ""})
    monkeypatch.setattr(headings, "_key_for", lambda _model, _cfg: "a-stand-in-not-a-key")
    monkeypatch.setattr(headings, "live_client", lambda _model, _key: object())
    monkeypatch.setattr(headings, "request_for", lambda _model, _instructions, body, _schema, _tokens, _reasoning: body)
    monkeypatch.setattr(headings, "call_model", answer)
    return sent


def test_the_box_and_the_screening_say_what_can_be_read_and_store_nothing(daniel):
    page = daniel.get("/api/monday").json()
    assert page["today"]["add"] == add_data.box() and page["today"]["add"]["title"] == "Add new data"
    assert page["today"]["package"]["button"] == "Add the data package"  # the week's package is still one press
    reply = daniel.post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE)
    assert reply.status_code == 200
    screen = reply.json()["screen"]
    assert screen["title"] == "What the tool can read"
    read, not_read = screen["tables"]
    assert read == {"name": HUBSPOT, "state": "read", "word": "Read", "head": "activities · 1 row", "lines": [], "first": 0, "read_as": [], "not_yours": "", "ai": None}
    assert (not_read["name"], not_read["state"], not_read["word"], not_read["ai"]) == (CALL_LOG, "not_read", "Not read", None)
    assert not_read["head"] == "Its headings fit no export the tool knows."
    # the headings are on the page before anything is asked: they are all the AI would be sent
    assert not_read["lines"] == ["Headings: Customer, Day, What we did, Spoke to, Their job, Remarks."]
    # no key on this computer: the AI is named, and no button is offered; what the rules read can still be added
    assert screen["ask"] is None and screen["no_ai"] == "The AI can propose how to read it, but no key is on this computer."
    assert screen["add"] == {"button": "Add to the list", "cancel": "Cancel", "ready": True, "why": ""}
    # nothing was stored and the list is as it was
    assert open_data.list_runs() == [] and daniel.get("/api/monday").json()["weeks"][-1]["review"] == "2026-11-11"
    # a file that is not an export is refused before it is read; a change must come from the page
    assert daniel.post("/api/monday/screen", files=[("files", ("notes.txt", b"x", "text/plain"))], headers=FROM_THE_PAGE).status_code == 400
    assert daniel.post("/api/monday/screen", files=_files()).json() == {"problem": service.NOT_FROM_THE_PAGE}


def test_the_model_is_asked_only_on_the_press_and_sees_headings_only(daniel, model):
    before = daniel.post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    # the button carries the cost; nothing was sent to show it
    assert before["ask"]["button"].startswith("Ask AI how to read it (about $0.00") and before["ask"]["note"] == "The AI sees the headings only, never the data."
    assert model == [] and before["tables"][1]["ai"] is None
    after = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    assert len(model) == 1
    for cell in ("Blue Gate Retail", "Oak Line Bank", "Meeting requested", "First scoping conversation", "2026-11-12", "call log"):
        assert cell not in model[0], cell
    assert '"Customer"' in model[0] and '"What we did"' in model[0]
    proposal = after["tables"][1]["ai"]
    assert proposal["head"] == "AI reads it as activities" and proposal["from"] == MODEL and proposal["use"] == "Read it this way"
    assert proposal["pairs"][:3] == [
        {"heading": "Customer", "label": "the company"},
        {"heading": "Day", "label": "the day it happened and the day it was logged"},
        {"heading": "What we did", "label": "the kind of activity"},
    ]
    # what the rules would then read: the row with its date the other way round is still refused
    assert proposal["result"] == "activities · 3 rows, 1 not used" and proposal["lines"] == ['The date "11/14/2026" is not YYYY-MM-DD. That row was not used.']
    assert proposal["given"]["kind"] == "crm_activities.csv" and len(proposal["given"]["seal"]) == 64
    assert after["ask"] is None and after["tables"][0]["ai"] is None and open_data.list_runs() == []
    # the same headings again: the saved answer, with no second call
    again = daniel.post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    assert len(model) == 1 and again["tables"][1]["ai"]["from"] == "A saved answer" and again["tables"][1]["ai"]["given"] == proposal["given"]


def test_the_file_is_added_with_the_headings_the_person_confirmed(daniel, model):
    screen = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    confirmed = {table["name"]: table["ai"]["given"] for table in screen["tables"] if table["ai"]}
    reply = daniel.post("/api/monday/files", files=_files(), data={"headings": json.dumps(confirmed)}, headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    said = reply.json()["said"]
    assert said["after"].startswith("were added: 2 tables read, 4 rows used. 1 row was not used. Review date moved from November 11 to November 13, 2026")
    assert said["lines"][2] == (
        f"- {CALL_LOG}: read as activities, by headings the AI proposed ({MODEL}) and Daniel Reyes confirmed: "
        "Customer as company_name, Day as occurred_at, Day as received_at, What we did as activity_type, Spoke to as person_name, Their job as role and Remarks as subject."
    )
    # the confirmed headings are kept beside the files they are for
    (run,) = open_data.list_runs()
    kept = intake.confirmed_headings(run["root"] / "inbox")
    assert list(kept) == [CALL_LOG] and kept[CALL_LOG]["by"] == "Daniel Reyes" and kept[CALL_LOG]["proposed_by"] == MODEL and "seal" not in kept[CALL_LOG]
    # and the rules read the rows: the page is built again as of the newest record
    week = daniel.get("/api/monday").json()["weeks"][-1]
    assert week["review"] == "2026-11-13"
    changed = {item["name"]: item["text"] for item in week["changed"]["items"]}
    assert changed["Oak Line Bank"] == "moved from Identified — aware to Discovery." and changed["River Peak Health"] == "moved from Identified — aware to Qualified."


def test_the_demo_script_quotes_what_the_page_is_sent(daniel, model):
    """docs/demo-daniel.md, "If they ask: what if the data is different?": every quoted line is in what the service
    sends at that point. Compared without spaces and case, as the other demo tests do."""
    import re

    block = (PROJECT / "docs" / "demo-daniel.md").read_text(encoding="utf-8").split("## If they ask: what if the data is different?", 1)[1].split("\n## ", 1)[0]
    quoted = re.findall(r"^- “(.+)”$", block, flags=re.MULTILINE)
    assert len(quoted) == 9 and all(name in block for name in (HUBSPOT, CALL_LOG, "Data packages/Other formats", add_data.CHOOSE, add_data.ADD, add_data.USE))
    assert "The AI can propose how to read it, but no key is on this computer." in block and "Ask AI how to read it" in block

    def flat(value) -> str:
        return re.sub(r"\s+", "", json.dumps(value, ensure_ascii=False).replace('\\"', '"')).casefold()

    before = daniel.post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    after = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    confirmed = {table["name"]: table["ai"]["given"] for table in after["tables"] if table["ai"]}
    said = daniel.post("/api/monday/files", files=_files(), data={"headings": json.dumps(confirmed)}, headers=FROM_THE_PAGE).json()["said"]
    week = daniel.get("/api/monday").json()["weeks"][-1]
    sent = flat([before, after, f"{said['label']} {said['after']}", [f"{item['name']} {item['text']}" for item in week["changed"]["items"]]])
    for line in quoted:
        assert re.sub(r"\s+", "", line).casefold() in sent, line


def test_without_the_proposal_only_what_the_rules_read_is_added(daniel):
    said = daniel.post("/api/monday/files", files=_files(), headers=FROM_THE_PAGE).json()["said"]
    assert said["after"].startswith("were added: 1 table read, 1 row used. 1 table was not read. Review date moved")
    (run,) = open_data.list_runs()
    assert intake.confirmed_headings(run["root"] / "inbox") == {}


def test_a_proposal_that_was_changed_on_the_way_is_refused_and_nothing_is_stored(daniel, model):
    screen = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    given = screen["tables"][1]["ai"]["given"]
    changed = {**given, "columns": [*given["columns"][:-1], ["Remarks", "activity_id"]]}
    for headings_sent in (json.dumps({CALL_LOG: changed}), json.dumps({CALL_LOG: {**given, "seal": "0" * 64}}), json.dumps({"Another file.csv": given})):
        refused = daniel.post("/api/monday/files", files=_files(), data={"headings": headings_sent}, headers=FROM_THE_PAGE)
        assert refused.status_code == 400 and refused.json() == {"problem": f"{today.FITS_NO_MORE} Nothing from it was stored."}
    for not_understood in ("not json", json.dumps(["a list"])):
        assert daniel.post("/api/monday/files", files=_files(), data={"headings": not_understood}, headers=FROM_THE_PAGE).json() == {"problem": service.NOT_UNDERSTOOD}
    assert open_data.list_runs() == [] and daniel.get("/api/monday").json()["weeks"][-1]["review"] == "2026-11-11"


def test_an_answer_that_fails_the_check_is_not_shown(daniel, model, monkeypatch):
    monkeypatch.setattr(headings, "call_model", lambda *_args: (json.dumps({"tables": [{"table": 1, "kind": "invoices.csv", "columns": []}]}), {"input": 1, "output": 1}, "stop"))
    screen = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    assert screen["problem"] == (
        "The AI's answer came back cut off or did not pass the check, so it is not used. "
        "Nothing more was sent and nothing was saved; the list is as it was, and Add to the list still adds what the rules can read."
    )
    assert screen["tables"][1]["ai"] is None and screen["ask"] is None and screen["add"]["ready"]


def test_saved_answers_only_a_hand_made_request_with_ai_sends_nothing(daniel, model, monkeypatch):
    """CALDER_AI_LIVE=off, on a computer with a key (the model fixture): the route passes ?ai=true straight through,
    and still nothing is sent; the page says saved answers only and offers no button with a cost."""
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    screen = daniel.post("/api/monday/screen?ai=true", files=_files(), headers=FROM_THE_PAGE).json()["screen"]
    assert model == [] and screen["problem"] == "Saved answers only on this computer: nothing new is sent to the AI."
    assert screen["ask"] is None and all(table["ai"] is None for table in screen["tables"]) and screen["add"]["ready"]


def test_only_a_person_who_adds_files_can_screen_them(presenting_computer):
    anne = TestClient(service.create_app(), base_url=HOME)
    anne.post("/api/session", json={"person": "anne", "passcode": access.find("anne")["passcode"]}, headers=FROM_THE_PAGE)
    assert anne.post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE).json() == {"problem": "Today is not one of your pages."}
    assert TestClient(service.create_app(), base_url=HOME).post("/api/monday/screen", files=_files(), headers=FROM_THE_PAGE).status_code == 401


# ----------------------------------------------------------------------------- what an added file may change

COMPANIES = "Company name,Website URL,Lifecycle stage,Industry,Company owner\n"
NOTES = "Account,Contact,Title,Date,Entered,Note,Author\n"


def _csv(name: str, text: str) -> tuple:
    return ("files", (name, text.encode("utf-8"), "text/csv"))


def _issues(code: str) -> list[str]:
    conn = connect(book.book_db())
    try:
        return [row[0] for row in conn.execute("SELECT detail FROM data_quality_issues WHERE issue_code = ? ORDER BY issue_id", (code,))]
    finally:
        conn.close()


def test_a_look_alike_company_is_said_before_and_after_it_is_added_and_logged(daniel):
    """test-intake D03, November 26: another firm's "ABC Corporation" (its own id and website) merged into ABC Corp in
    silence. How names are matched is the owner's decision and stays; now it is said, every time (rule 10)."""
    files = [
        _csv("Lookalike targets.csv", COMPANIES + "ABC Corporation,abc-corporation.example,Prospect,Manufacturing,Daniel Reyes\n"),
        _csv("Lookalike notes.csv", NOTES + "ABC Corporation,Priya Nand,CEO,2026-11-13,2026-11-13,They gave a verbal yes.,Partner\n"),
    ]
    screen = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE).json()["screen"]
    will = "'ABC Corporation' in this file will be read as ABC Corp."
    assert [table["read_as"] for table in screen["tables"]] == [[will], [will]]
    assert all(will in table["lines"] for table in screen["tables"])  # the page draws the lines today
    assert open_data.list_runs() == []  # the screening stored nothing
    said = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).json()["said"]
    was = "'ABC Corporation' in this file was read as ABC Corp."
    assert said["read_as"] == [was] and said["after"].count(was) == 1 and said["not_yours"] == ""
    assert said["after"].index(was) < said["after"].index("Review date moved")
    assert [detail for detail in _issues("NAME_READ_AS") if "'ABC Corporation' was read as ABC Corp" in detail]


def test_a_row_that_names_a_listed_company_otherwise_is_said_and_logged(daniel):
    """No target list in the file: the row is linked by calder_abm/identity.py, which now logs it."""
    files = [_csv("Notes.csv", NOTES + "ABC CORP.,Jordan Hale,General Counsel,2026-11-13,2026-11-13,Left a voicemail.,Partner\n")]
    screen = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE).json()["screen"]
    assert screen["tables"][0]["read_as"] == ["'ABC CORP.' in this file will be read as ABC Corp."]
    said = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).json()["said"]
    assert said["read_as"] == ["'ABC CORP.' in this file was read as ABC Corp."]
    assert _issues("NAME_READ_AS") == ["'ABC CORP.' was read as ABC Corp."]
    # the exact name says nothing
    files = [_csv("Notes again.csv", NOTES + "ABC Corp,Jordan Hale,General Counsel,2026-11-12,2026-11-12,Left a voicemail.,Partner\n")]
    assert daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE).json()["screen"]["tables"][0]["read_as"] == []
    assert daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).json()["said"]["read_as"] == []


def test_rows_about_another_leaders_company_are_counted_never_named_and_added(daniel):
    """test-security F2: a file Daniel adds can change Tom's Quarry Health System. It is not blocked (rule 26), but the
    screening and the result say how many rows are about companies that are not his, without naming them (rule 13):
    not even a look-alike of Tom's company is named to him; it is counted and logged. His own look-alikes are said.
    They are the first and the last row, so a row of the file read as another set's (or none) would show."""
    files = [_csv("Mixed notes.csv", NOTES
                  + "nimblepath software,Ann Lee,CFO,2026-11-10,2026-11-10,Left a voicemail.,Partner\n"
                  + "Quarry Health System,Jon Doe,CFO,2026-11-13,2026-11-13,They gave a verbal yes.,Partner\n"
                  + "QUARRY HEALTH SYSTEM,Jon Doe,CFO,2026-11-12,2026-11-12,Left a voicemail.,Partner\n"
                  + "NIMBLEPATH SOFTWARE,Ann Lee,CFO,2026-11-13,2026-11-13,Sent the agenda.,Partner\n")]
    reply = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE)
    (table,) = reply.json()["screen"]["tables"]
    mine = ["'nimblepath software' in this file {} read as Nimblepath Software.", "'NIMBLEPATH SOFTWARE' in this file {} read as Nimblepath Software."]
    assert table["read_as"] == [line.format("will be") for line in mine]
    assert table["not_yours"] == "2 rows are about companies that are not yours. They will be added." and table["not_yours"] in table["lines"]
    assert "quarry" not in reply.text.lower()
    reply = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE)
    said = reply.json()["said"]
    assert said["read_as"] == [line.format("was") for line in mine]
    assert said["not_yours"] == "2 rows were about companies that are not yours. They were added." and said["not_yours"] in said["after"]
    assert "quarry" not in reply.text.lower()
    # logged all the same, for the people who see every company (Data health)
    assert "'QUARRY HEALTH SYSTEM' was read as Quarry Health System." in _issues("NAME_READ_AS")
    # and added all the same: Tom's company has the verbal yes on the list
    conn = connect(book.book_db())
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM signals s JOIN accounts a ON a.account_id = s.account_id WHERE a.account_name = 'Quarry Health System' AND s.signal_type = 'verbal_yes' AND s.occurred_at = '2026-11-13'"
        ).fetchone()[0] == 1
    finally:
        conn.close()



def test_a_colleague_who_covers_is_told_of_the_covered_companies_as_her_own(daniel, monkeypatch):
    """Joined November 27, 2026 (cover for leave with the lines above): whose company a row is about follows the rule
    every page uses for a cover, access.looks_after with the review date the page shows. While Daniel covers for Tom,
    Tom's Quarry Health System is one of the companies Daniel looks after: its look-alike is named, with its owner as
    every page names a covered company, and no row of it is counted as not his. Outside the cover's dates, as before."""
    from calder_abm.config_loader import load_all

    files = [_csv("Mixed notes.csv", NOTES
                  + "nimblepath software,Ann Lee,CFO,2026-11-10,2026-11-10,Left a voicemail.,Partner\n"
                  + "Quarry Health System,Jon Doe,CFO,2026-11-13,2026-11-13,They gave a verbal yes.,Partner\n"
                  + "QUARRY HEALTH SYSTEM,Jon Doe,CFO,2026-11-12,2026-11-12,Left a voicemail.,Partner\n")]
    mine = "'nimblepath software' in this file {} read as Nimblepath Software."
    covered = "'QUARRY HEALTH SYSTEM' in this file {} read as Quarry Health System (Tom Becker)."
    # a cover that has not begun on the date the page shows: Tom's company is not Daniel's, counted and never named
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "tom", "by": "daniel", "from": "2026-12-01", "to": "2026-12-14", "reason": "holiday"}])
    reply = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE)
    (table,) = reply.json()["screen"]["tables"]
    assert table["read_as"] == [mine.format("will be")] and table["not_yours"] == "2 rows are about companies that are not yours. They will be added."
    assert "quarry" not in reply.text.lower()
    # the cover holds on the date the page shows, before the add and after it
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "tom", "by": "daniel", "from": "2026-11-01", "to": "2026-11-30", "reason": "holiday"}])
    (table,) = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE).json()["screen"]["tables"]
    assert table["read_as"] == [mine.format("will be"), covered.format("will be")] and table["not_yours"] == ""
    said = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).json()["said"]
    assert said["read_as"] == [mine.format("was"), covered.format("was")] and said["not_yours"] == "" and covered.format("was") in said["after"]


def test_companies_whose_names_the_matching_cannot_read_are_never_joined_together(daniel):
    """test-intake D06: four companies with their own websites, named in letters the matching does not read, became
    one: each name normalises to nothing, and book.merge joined them on that empty key. They stay four now."""
    names = ["東京精密工業", "大阪ガス販売", "Ωμέγα Συστήματα", "🚀🚀"]
    rows = "".join(f"{name},site-{index}.example,Prospect,Manufacturing,Daniel Reyes\n" for index, name in enumerate(names))
    reply = daniel.post("/api/monday/files", files=[_csv("Far targets.csv", COMPANIES + rows)], headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    (added,) = book.manifest()["sets"]
    assert added["new"] == names and added["matched"] == [] and added["read_as"] == []
    conn = connect(book.book_db())
    try:
        assert {row[0] for row in conn.execute("SELECT account_name FROM accounts WHERE on_target_list = 1")} >= set(names)
    finally:
        conn.close()


def test_the_screening_offers_no_add_that_would_be_refused(daniel):
    """test-intake H14: a table of headings only was "Read · activities · 0 rows" with the button on, and a target
    list where two companies share an account id was "Read"; each add then failed with the whole run report."""
    empty = [_csv("Headings only.csv", "Company name,Activity Type,Activity Date,Logged,Subject,Contact,Title\n")]
    screen = daniel.post("/api/monday/screen", files=empty, headers=FROM_THE_PAGE).json()["screen"]
    assert screen["add"] == {"button": "Add to the list", "cancel": "Cancel", "ready": False, "why": "Nothing in these files can be read yet."}
    shared = [_csv("Shared id.csv", "Account ID,Company name,Website URL,Lifecycle stage,Industry,Company owner\n"
                   "AB-77,Quiet Hill Foods,quiethill.example,Prospect,Food,Daniel Reyes\n"
                   "AB-77,Zephyr Mills,zephyr.example,Prospect,Textiles,Daniel Reyes\n")]
    screen = daniel.post("/api/monday/screen", files=shared, headers=FROM_THE_PAGE).json()["screen"]
    said = 'The account id "AB-77" is used by Quiet Hill Foods and Zephyr Mills. Give each company its own account id, then choose the file again.'
    assert said in screen["tables"][0]["lines"] and screen["add"]["ready"] is False and screen["add"]["why"] == said


def test_a_company_joined_by_its_website_is_said_like_one_joined_by_its_name(daniel):
    """test-intake D07: companies that share a website (a Facebook page) were joined in silence. Joining by website is
    the owner's rule and stays; now it is said, before and after, like a joined name."""
    files = [_csv("Same website.csv", COMPANIES + "Elm Row Dental,abccorp.example,Prospect,Health,Daniel Reyes\n")]
    screen = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE).json()["screen"]
    assert screen["tables"][0]["read_as"] == ["'Elm Row Dental' in this file will be read as ABC Corp."]
    said = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE).json()["said"]
    assert said["read_as"] == ["'Elm Row Dental' in this file was read as ABC Corp."]
