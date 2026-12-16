"""A CRM export whose files point to each other by ID, read through Add new data (the service).

practice/linked/ holds two synthetic sets made by practice/linked/make_linked.py from the demonstration's own
companies: a HubSpot-style set with the headings of the six files Prithvi chose on November 24, 2026, and a
Salesforce set as the Data Loader writes it. Each test starts from the demonstration alone, signed in as Daniel
Reyes. No network and no model."""

from __future__ import annotations

import importlib.util
import json
import re
import warnings
from pathlib import Path

import pytest

from calder_abm import intake, linked
from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, book, headings, open_data
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
HUBSPOT, SALESFORCE = PROJECT / "practice" / "linked" / "hubspot", PROJECT / "practice" / "linked" / "salesforce"
DAY = "2026-11-22"
ACTIVITIES, COMPANIES, CONTACTS, DEALS, DOCUMENTS, EMAILS = (f"{kind}_export_{DAY}.csv" for kind in ("Activity", "Company", "Contact", "Deal", "Document", "Email"))
# other account leaders' companies in the two sets: counted for Daniel, never named (rule 13)
NOT_DANIELS = ("Sable Harbor", "Keswick", "Alcott", "Quarry Health")


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    monkeypatch.setattr(headings, "state", lambda cfg=None: {"ready": False, "model": "", "why": "no key"})
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _files(folder: Path) -> list:
    return [("files", (path.name, path.read_bytes(), "text/csv")) for path in sorted(folder.glob("*.csv"))]


def _all(sql: str, *args) -> list[tuple]:
    conn = connect(book.current_db())
    try:
        return [tuple(row) for row in conn.execute(sql, args)]
    finally:
        conn.close()


def _linked(source_file: str, detail: str) -> tuple:
    """(account id, how surely, the company's name on the row, person, title) of the one record with this subject."""
    rows = _all(
        """SELECT m.account_id, m.confidence, r.account_name, r.person_name, r.role FROM records r
           JOIN identity_matches m ON m.record_id = r.record_id
           WHERE r.source_file = ? AND json_extract(r.attributes_json, '$.detail') = ?""",
        source_file, detail,
    )
    assert len(rows) == 1, (detail, rows)
    return rows[0]


def _issues(code: str) -> list[str]:
    return [row[0] for row in _all("SELECT detail FROM data_quality_issues WHERE issue_code = ? ORDER BY issue_id", code)]


# ----------------------------------------------------------------------------- HubSpot


def test_the_hubspot_set_is_linked_by_id_through_add_new_data(daniel):
    accounts_before = _all("SELECT COUNT(*) FROM accounts")[0][0]
    reply = daniel.post("/api/monday/screen", files=_files(HUBSPOT), headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    screen = reply.json()["screen"]
    tables = {table["name"]: table for table in screen["tables"]}
    assert {name: table["head"] for name, table in tables.items()} == {
        ACTIVITIES: "activities · 11 rows, 1 not used",
        COMPANIES: "the target list · 8 rows",
        CONTACTS: "contacts · 9 rows, 1 not used",
        DEALS: "opportunities · 9 rows, 1 not used",
        DOCUMENTS: "proposals · 5 rows, 1 not used",
        EMAILS: "client messages · 5 rows, 1 not used",
    }
    # the screening says how each file was linked, in a sentence and as a field the page can draw
    assert "Opportunities: 10 rows, 8 linked by Associated company ID, 1 by name, 1 left out." in tables[DEALS]["lines"]
    assert tables[DEALS]["links"]["line"] == "Opportunities: 10 rows, 8 linked by Associated company ID, 1 by name, 1 left out."
    assert {key: tables[DEALS]["links"][key] for key in ("rows", "by_id", "by_name", "left_out", "heading", "inferred_date")} == {"rows": 10, "by_id": 8, "by_name": 1, "left_out": 1, "heading": "Associated company ID", "inferred_date": True}
    assert "Activities: 12 rows, 9 linked by Associated company ID, 1 through the contact's id, 1 by name, 1 left out." in tables[ACTIVITIES]["lines"]
    assert "Proposals: 5 rows, 3 linked by Associated company ID, 1 through the deal's id, 1 by name." in tables[DOCUMENTS]["lines"]
    assert "Client messages: 5 rows, 4 by the sender's address in the contacts file, 1 by name." in tables[EMAILS]["lines"]
    assert "1 sent by the firm: not read. Only messages from a client are read." in tables[EMAILS]["lines"]
    assert "The company file: 8 companies with an id. Every other row is linked through these ids first." in tables[COMPANIES]["lines"]
    # an id that points nowhere is said, with the id; the row is left out
    assert "1 row has Associated company ID that is not in the company file (C-8888). It was left out." in tables[ACTIVITIES]["lines"]
    assert "1 row has Contact ID that is not in these files (K-7777). The id was not used." in tables[ACTIVITIES]["lines"]
    assert "1 row has Related deal ID that is not in these files (D-9999). The id was not used." in tables[DOCUMENTS]["lines"]
    # a name that is not the id's name: the id wins, and Daniel is told which of his companies
    assert "3 rows name a company otherwise than the company file does for their id. The id was used." in tables[ACTIVITIES]["lines"]
    assert tables[ACTIVITIES]["links"]["names"] == [
        "'Bramble Pay Ltd' is Bramble Payments by its id (C-2003). The id was used.",
        "'Drumlin Foods' is Brightspan Utilities by its id (C-2001). The id was used.",
    ]
    assert all(name in tables[ACTIVITIES]["lines"] for name in tables[ACTIVITIES]["links"]["names"])
    # the company file writes one company otherwise than the list does: said once, on the company file
    assert tables[COMPANIES]["read_as"] == ["'Oakline Bank' in this file will be read as Oak Line Bank."]
    assert all(table["read_as"] == [] for name, table in tables.items() if name != COMPANIES)
    # the values the settings do not know are said before anything is added, never guessed
    assert any(line.startswith("Activity type: 'CALL' (1 row), 'EMAIL' (1 row), 'MEETING' (1 row) are not known to the tool.") for line in tables[ACTIVITIES]["lines"])
    assert "Deal stage: 'Legal review' (1 row) is not in the settings. The stage is kept as written and cannot be compared with the evidence." in tables[DEALS]["lines"]
    assert any(line.startswith("Document type + Document status: 'Engagement letter Signed' (1 row), 'NDA Sent' (1 row) are not known to the tool.") for line in tables[DOCUMENTS]["lines"])
    # the stage date decision is said
    assert "The export has no day for when a stage began, only Last modified date. Each stage counts from that day at the latest, marked Inferred." in tables[DEALS]["lines"]
    # another leader's companies are counted, never named (rule 13)
    assert tables[ACTIVITIES]["not_yours"] == "2 rows are about companies that are not yours. They will be added."
    assert tables[DEALS]["not_yours"] == "2 rows are about companies that are not yours. They will be added."
    assert not [name for name in NOT_DANIELS if name in json.dumps(screen)]
    assert screen["add"]["ready"] is True and open_data.list_runs() == []  # nothing stored yet

    reply = daniel.post("/api/monday/files", files=_files(HUBSPOT), headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    said = reply.json()["said"]
    assert not [name for name in NOT_DANIELS if name in json.dumps(said)]
    assert "Opportunities: 10 rows, 8 linked by Associated company ID, 1 by name, 1 left out." in " ".join(said["lines"])

    # no company was added: every company in the company file is one on the list, and the id that points nowhere made none
    assert _all("SELECT COUNT(*) FROM accounts")[0][0] == accounts_before
    assert _all("SELECT COUNT(*) FROM records WHERE account_name LIKE 'Harrow Vale%'") == [(0,)]
    # the right companies, by id: a row with no company name at all
    scoping = _all("SELECT m.account_id, m.confidence FROM records r JOIN identity_matches m ON m.record_id = r.record_id WHERE r.source_file = 'crm_activities.csv' AND r.occurred_at >= '2026-11-12' AND json_extract(r.attributes_json, '$.detail') = 'Scoping call' ORDER BY 1")
    assert scoping == [("ACC-006", "confident"), ("ACC-013", "confident")]  # Drumlin Foods' row carries no company name; the third row's id points nowhere
    assert _linked("crm_activities.csv", "Terms and timing")[:2] == ("ACC-009", "confident")
    # the renamed company is linked by its id, surely, and logged
    assert _linked("crm_activities.csv", "Asked for a first meeting")[:3] == ("ACC-017", "confident", "Bramble Payments")
    assert [detail for detail in _issues("LINK_NAME_DISAGREES") if "names its company 'Bramble Pay Ltd', but its id (C-2003) is Bramble Payments in the company file. The id was used." in detail]
    # a name that is another company's: the id wins
    assert _linked("crm_activities.csv", "Asked for a walkthrough")[:2] == ("ACC-009", "confident")
    # the company the company file writes otherwise is the list's company, surely: not a probable match (rule 7)
    assert _linked("crm_activities.csv", "Checked in")[:2] == ("ACC-105", "confident")
    # a row with no id falls back to its name
    assert _linked("crm_activities.csv", "Asked for a meeting")[:2] == ("ACC-085", "confident")
    # a row with only a contact's id: the company, and the person's name and title, come from the contacts file
    assert _linked("crm_activities.csv", "First scoping conversation") == ("ACC-021", "confident", "Nimblepath Software", "Grace Fischer", "CFO")
    assert _linked("crm_activities.csv", "Terms and timing")[3:] == ("Gavin Yilmaz", "CFO")
    # the id that points nowhere was not used, and is logged
    nowhere = _issues("LINK_ID_NOWHERE")
    assert len(nowhere) == 3 and [detail for detail in nowhere if "Associated company ID (C-8888) is not in the company file. The row was not used." in detail]
    # a document with only a deal's id reaches the deal's company, as a sent proposal on that deal
    assert _all("SELECT account_id, opportunity_id, occurred_at FROM signals WHERE signal_type = 'proposal_sent' AND opportunity_id = 'D-4004'") == [("ACC-021", "D-4004", "2026-11-19")]
    # an email with no company name is the sender's company; the firm's own email is not read
    replies = _all("SELECT m.account_id, r.person_name, r.role FROM records r JOIN identity_matches m ON m.record_id = r.record_id WHERE r.record_type = 'client_reply' AND r.occurred_at >= '2026-11-12' ORDER BY r.occurred_at, m.account_id")
    assert ("ACC-013", "Ingrid Joshi", "CFO") in replies and ("ACC-017", "Anton Santos", "CFO") in replies and len(replies) == 5
    assert _all("SELECT COUNT(*) FROM records WHERE attributes_json LIKE '%attached the timetable%'") == [(0,)]
    # the contact who left
    assert _all("SELECT account_id, occurred_at FROM signals WHERE signal_type = 'champion_left' AND occurred_at = '2026-11-13'") == [("ACC-021", "2026-11-13")]

    # the stage date: the deal counts from the day it was last changed, and every sentence from it is Inferred
    claim = _all("SELECT signal_id, account_id, occurred_at, received_at, json_extract(attributes_json, '$.crm_stage_read'), summary FROM signals WHERE signal_type = 'crm_stage_claim' AND opportunity_id = 'D-4001'")
    assert [row[1:5] for row in claim] == [("ACC-009", "2026-11-17", "2026-11-17", "Active Conversation")]  # presentationscheduled is shown as written and compared as this stage, from the settings
    assert claim[0][5].endswith("The export has only the day the record was last changed, so this is known no later than that day.")
    texts = {row[0] for row in _all("SELECT text FROM statements WHERE citation = ?", f"signal {claim[0][0]}")}
    assert texts and all(text.startswith("Inferred (INF-STAGE-DATE). The CRM listed the stage as presentationscheduled on November 17, 2026.") for text in texts)
    assert not [text for text in texts if text.startswith("Known")]
    assert len(_issues("INFERRED_STAGE_DATE")) == 9
    # a stage the settings do not know is kept as written and logged
    assert [detail for detail in _issues("UNKNOWN_DEAL_STAGE") if "'Legal review'" in detail]
    # what the ids were found to be is kept beside the data set
    kept = json.loads((Path(open_data.list_runs()[0]["root"]) / "out" / intake.LINKS_FILE).read_text(encoding="utf-8"))
    assert kept["system"] == "hubspot" and {"external_id": "C-2003", "company": "Bramble Payments"} in kept["companies"] and len(kept["companies"]) == 8


# ----------------------------------------------------------------------------- Salesforce


def test_the_salesforce_set_is_linked_by_id_through_add_new_data(daniel):
    accounts_before = _all("SELECT COUNT(*) FROM accounts")[0][0]
    reply = daniel.post("/api/monday/screen", files=_files(SALESFORCE), headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    screen = reply.json()["screen"]
    tables = {table["name"]: table for table in screen["tables"]}
    assert {name: table["head"] for name, table in tables.items()} == {
        "Account.csv": "the target list · 7 rows",
        "Contact.csv": "contacts · 6 rows, 1 not used",
        "EmailMessage.csv": "client messages · 4 rows, 1 not used",
        "Event.csv": "activities · 5 rows, 1 not used",
        "Opportunity.csv": "opportunities · 6 rows, 1 not used",
        "Task.csv": "tasks and calls · 4 rows, 1 not used",
    }
    assert "Opportunities: 7 rows, 6 linked by AccountId, 1 left out." in tables["Opportunity.csv"]["lines"]
    assert "Activities: 6 rows, 4 linked by AccountId, 1 through the contact's id, 1 left out." in tables["Event.csv"]["lines"]
    assert "Tasks and calls: 4 rows, 2 linked by AccountId, 2 through the contact's id." in tables["Task.csv"]["lines"]
    assert "Client messages: 4 rows, 1 linked by RelatedToId, 3 by the sender's address in the contacts file." in tables["EmailMessage.csv"]["lines"]
    assert "1 row has no id that leads to a company and no company name. It was left out." in tables["Task.csv"]["lines"]
    assert any(line.startswith("1 row has WhatId that is not in these files (006") for line in tables["Task.csv"]["lines"])
    assert any(line.startswith("1 row has AccountId that is not in the company file (001") for line in tables["Opportunity.csv"]["lines"])
    assert "StageName: 'Security Review' (1 row) is not in the settings. The stage is kept as written and cannot be compared with the evidence." in tables["Opportunity.csv"]["lines"]
    # this export says when each stage began, so nothing about the stage's day is inferred
    assert tables["Opportunity.csv"]["links"]["inferred_date"] is False
    assert tables["Account.csv"]["read_as"] == ["'Red Line Bank, Inc.' in this file will be read as Red Line Bank."]
    assert not [name for name in NOT_DANIELS if name in json.dumps(screen)]
    assert tables["Opportunity.csv"]["not_yours"] == "1 row is about a company that is not yours. It will be added."

    reply = daniel.post("/api/monday/files", files=_files(SALESFORCE), headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    assert not [name for name in NOT_DANIELS if name in json.dumps(reply.json()["said"])]
    assert _all("SELECT COUNT(*) FROM accounts")[0][0] == accounts_before

    # a meeting with only a contact's id (WhoId): the company and the person come from Contact.csv
    assert _linked("crm_activities.csv", "Scoping")[:2] == ("ACC-061", "confident") and _linked("crm_activities.csv", "Scoping")[4] == "CFO"
    # a meeting whose WhatId is the account
    assert _linked("crm_activities.csv", "First conversation")[:2] == ("ACC-077", "confident")
    # "Executive Meeting" with the CFO is a meeting with a decision maker, from the settings and the contact's title
    assert _all("SELECT account_id, role FROM signals WHERE signal_type = 'meeting_decider' AND occurred_at = '2026-11-17' AND account_id = 'ACC-045'") == [("ACC-045", "CFO")]
    # the firm's own tasks: a 15-character id finds the deal written with 18, and the task carries the deal's id as the deal file writes it
    deal = _all("SELECT DISTINCT opportunity_id FROM records WHERE record_type = 'opportunity' AND account_name = 'Silver Gate Retail' AND occurred_at = '2026-11-16'")[0][0]
    assert len(deal) == 18
    tasks = _all("SELECT m.account_id, r.opportunity_id FROM records r JOIN identity_matches m ON m.record_id = r.record_id WHERE r.record_type = 'firm_task' AND r.occurred_at = '2026-11-17' AND json_extract(r.attributes_json, '$.subject') LIKE 'Email: agenda%'")
    assert tasks == [("ACC-061", deal)]
    # the stage: Salesforce's word read as the tool's, on the day the export says, Known
    claim = _all("SELECT signal_id, account_id, occurred_at, received_at, json_extract(attributes_json, '$.crm_stage_read') FROM signals WHERE signal_type = 'crm_stage_claim' AND opportunity_id = ?", deal)
    assert [row[1:] for row in claim] == [("ACC-061", "2026-11-16", "2026-11-18", "Active Conversation")]  # Needs Analysis; changed on the 16th, exported on the 18th
    assert all(row[0].startswith("Known.") for row in _all("SELECT text FROM statements WHERE citation = ?", f"signal {claim[0][0]}"))
    assert _issues("INFERRED_STAGE_DATE") == []
    # the id that points nowhere made no company and no record
    assert _all("SELECT COUNT(*) FROM records WHERE attributes_json LIKE '%Harrow Vale%'") == [(0,)]
    assert len(_issues("LINK_ID_NOWHERE")) == 3
    kept = json.loads((Path(open_data.list_runs()[0]["root"]) / "out" / intake.LINKS_FILE).read_text(encoding="utf-8"))
    assert kept["system"] == "salesforce" and len(kept["companies"]) == 7 and all(len(item["external_id"]) == 18 for item in kept["companies"])


# ----------------------------------------------------------------------------- the settings, and small parts


def _screen_with(folder: Path, **links) -> dict[str, dict]:
    load_all.cache_clear()
    load_all()["source_mappings"]["intake"]["links"].update(links)
    try:
        return {table["name"]: table for table in intake.screen(folder, confirmed={})}
    finally:
        load_all.cache_clear()


def test_the_other_choice_for_an_id_that_points_nowhere_links_the_row_by_its_name():
    asked = _screen_with(HUBSPOT, id_points_nowhere="by_name")[ACTIVITIES]
    assert (asked["rows_used"], asked["links"]["by_name"], asked["links"]["left_out"]) == (12, 2, 0)
    assert "1 row has Associated company ID that is not in the company file (C-8888). It was linked by name." in [line.split(": ", 1)[1] for line in asked["lines"]]
    default = _screen_with(HUBSPOT)[ACTIVITIES]
    assert (default["rows_used"], default["links"]["by_name"], default["links"]["left_out"]) == (11, 1, 1)


def test_the_other_choice_for_a_name_that_disagrees_keeps_the_name():
    asked = _screen_with(HUBSPOT, id_or_name="name")[ACTIVITIES]
    assert (asked["links"]["by_id"], asked["links"]["by_name"]) == (6, 4)
    assert "3 rows name a company otherwise than the company file does for their id. The name was used." in [line.split(": ", 1)[1] for line in asked["lines"]]
    assert "Bramble Pay Ltd" in {row["account_name"] for row in asked["about"]}
    assert "Bramble Pay Ltd" not in {row["account_name"] for row in _screen_with(HUBSPOT)[ACTIVITIES]["about"]}


def test_files_with_ids_and_no_company_file_are_linked_by_name_and_say_so(tmp_path):
    (tmp_path / ACTIVITIES).write_bytes((HUBSPOT / ACTIVITIES).read_bytes())
    table = intake.screen(tmp_path, confirmed={})[0]
    lines = [line.split(": ", 1)[1] for line in table["lines"]]
    assert "It carries Associated company ID, but no company file was among these files, so the id could not be looked up. Its rows were linked by name." in lines
    # the two rows with no company name cannot be linked at all; nothing is guessed from the id
    assert table["rows_used"] == 10 and "2 rows have no id that leads to a company and no company name. They were left out." in lines
    assert "Associated company ID" in table["unused"]


def test_a_salesforce_id_is_the_same_with_15_and_with_18_characters():
    assert linked.id_key("001Hs0000000tiUIAQ") == "001Hs0000000tiU" == linked.id_key("001Hs0000000tiU")
    # 18 characters whose last three do not fit the first fifteen are not a Salesforce id: compared as written
    assert linked.id_key("001Hs0000000tiUXXX") == "001Hs0000000tiUXXX"
    assert linked.id_key(" C-2001 ") == "C-2001" and linked.id_key("c-2001") != linked.id_key("C-2001")


def test_the_sets_in_the_repo_are_what_the_generator_writes(tmp_path):
    spec = importlib.util.spec_from_file_location("make_linked", PROJECT / "practice" / "linked" / "make_linked.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.hubspot(tmp_path / "hubspot")
    module.salesforce(tmp_path / "salesforce")
    for folder in (HUBSPOT, SALESFORCE):
        names = sorted(path.name for path in folder.glob("*.csv"))
        assert len(names) == 6 and names == sorted(path.name for path in (tmp_path / folder.name).glob("*.csv"))
        for name in names:
            assert (folder / name).read_bytes() == (tmp_path / folder.name / name).read_bytes(), name
    # synthetic only: every address is at a .example domain
    for path in list(HUBSPOT.glob("*.csv")) + list(SALESFORCE.glob("*.csv")):
        domains = re.findall(r"@([A-Za-z0-9.-]+)", path.read_text(encoding="utf-8"))
        assert all(domain.endswith(".example") for domain in domains), path.name


def test_a_file_with_no_id_heading_is_read_as_before_with_no_links_field():
    tables = intake.screen(PROJECT / "practice" / "stranger", confirmed={})
    assert all("links" not in table for table in tables)
    assert not [line for table in tables for line in table["lines"] if "linked by" in line]
