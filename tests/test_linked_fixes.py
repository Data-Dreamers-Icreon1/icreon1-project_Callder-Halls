"""What the data tester found on November 28, 2026 in files added through Add new data (reports5/test-t-data.md),
each held by a test that fails without its fix. A small synthetic set in HubSpot's form: four of Daniel Reyes's
companies with ids C-1 to C-4. Each test starts from the demonstration alone, signed in as Daniel. No network and
no model."""

from __future__ import annotations

import copy
import csv
import io
import json
import warnings

import pytest

from calder_abm.db import connect
from dashboard import access, book, headings, open_data
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
DAY = "2026-11-22"
NAME = {kind: f"{kind}_export_{DAY}.csv" for kind in ("Company", "Contact", "Deal", "Activity", "Document", "Email")}
BRAMBLE, NIMBLEPATH, BLUE_GATE, OAK_GLEN = "ACC-017", "ACC-021", "ACC-085", "ACC-113"

MINI = {
    "Company": [
        ["Company ID", "Company name", "Domain name"],
        ["C-1", "Bramble Payments", "bramblepayments.example"],
        ["C-2", "Nimblepath Software", "nimblepathsoftware.example"],
        ["C-3", "Blue Gate Retail", "bluegateretail.example"],
        ["C-4", "Oak Glen Clinics", "oakglenclinics.example"],
    ],
    "Contact": [
        ["Contact ID", "Associated company ID", "First name", "Last name", "Job title", "Email", "Left company date"],
        ["K-1", "C-1", "Anton", "Santos", "CFO", "anton.santos@bramblepayments.example", ""],
        ["K-2", "C-2", "Grace", "Fischer", "CFO", "grace.fischer@nimblepathsoftware.example", ""],
        ["K-3", "C-3", "Mina", "Okoro", "General Counsel", "mina.okoro@bluegateretail.example", ""],
        ["K-4", "C-4", "Pavel", "Novak", "CFO", "pavel.novak@oakglenclinics.example", ""],
    ],
    "Deal": [
        ["Deal ID", "Deal name", "Company name", "Associated company ID", "Pipeline", "Deal stage", "Amount", "Currency", "Last modified date", "Expected close date"],
        ["D-1", "AI assurance review", "Bramble Payments", "C-1", "New business", "qualifiedtobuy", "150000", "USD", "2026-11-16", "2027-03-01"],
        ["D-2", "Model risk controls", "Nimblepath Software", "C-2", "New business", "presentationscheduled", "260000", "USD", "2026-11-18", "2027-01-31"],
    ],
    "Activity": [
        ["Activity ID", "Company name", "Associated company ID", "Activity date", "Logged date", "Activity type", "Outcome", "Subject", "Notes", "Contact ID"],
        ["A-1", "Bramble Payments", "C-1", "2026-11-16", "2026-11-16", "Discovery meeting", "Held", "Scoping call", "", "K-1"],
        ["A-2", "Nimblepath Software", "C-2", "2026-11-18", "2026-11-18", "Meeting with decision maker", "Held", "Terms and timing", "", "K-2"],
        ["A-3", "Blue Gate Retail", "C-3", "2026-11-17", "2026-11-17", "Meeting requested", "Open", "Asked for a meeting", "", "K-3"],
    ],
}


def mini(*kinds: str) -> dict:
    return copy.deepcopy({kind: MINI[kind] for kind in (kinds or MINI)})


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    monkeypatch.setattr(headings, "state", lambda cfg=None: {"ready": False, "model": "", "why": "no key"})
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _files(tables: dict) -> list:
    out = []
    for kind, rows in tables.items():
        text = io.StringIO()
        csv.writer(text, lineterminator="\r\n").writerows(rows)
        out.append(("files", (NAME.get(kind, kind), text.getvalue().encode("utf-8"), "text/csv")))
    return out


def _screen(client, tables: dict) -> dict[str, dict]:
    reply = client.post("/api/monday/screen", files=_files(tables), headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    found = {table["name"]: table for table in reply.json()["screen"]["tables"]}
    found["add"] = reply.json()["screen"]["add"]
    return found


def _add(client, tables: dict):
    return client.post("/api/monday/files", files=_files(tables), headers=FROM_THE_PAGE)


def _all(sql: str, *args) -> list[tuple]:
    conn = connect(book.current_db())
    try:
        return [tuple(row) for row in conn.execute(sql, args)]
    finally:
        conn.close()


def _stage(account_id: str) -> tuple:
    """(stage, confidence) on the last review date."""
    return _all("SELECT stage, confidence FROM account_assessments WHERE account_id = ? ORDER BY review_date DESC LIMIT 1", account_id)[0]


def _issues(code: str) -> list[str]:
    return [row[0] for row in _all("SELECT detail FROM data_quality_issues WHERE issue_code = ? ORDER BY issue_id", code)]


# ----------------------------------------------------------------------------- D1: a closed stage with no day of its own


CLOSED_SAID = "1 deal is written as won or lost, with no day for it. It is kept as what the CRM says and moves no stage."


@pytest.mark.parametrize("word", ["closedwon", "closedlost"])
def test_a_deal_closed_with_only_the_day_it_was_last_changed_is_a_claim_and_moves_no_stage(daniel, word):
    """One row in a deals file added alone took Oak Glen Clinics from Aware to Signed Agreement, Won, High."""
    before = _stage(OAK_GLEN)
    assert before[0] == "Aware"
    deals = {"Deal": [MINI["Deal"][0], ["D-7", "AI assurance review", "Oak Glen Clinics", "C-4", "New business", word, "500000", "USD", "2026-11-19", ""]]}
    table = _screen(daniel, deals)[NAME["Deal"]]
    assert CLOSED_SAID in table["lines"]  # said before anything is added
    reply = _add(daniel, deals)
    assert reply.status_code == 200, reply.text
    assert CLOSED_SAID in " ".join(reply.json()["said"]["lines"])
    assert _stage(OAK_GLEN)[0] == "Aware" and _stage(OAK_GLEN)[1] != "High"
    made = _all("SELECT signal_type, counts_for_stage FROM signals WHERE opportunity_id = 'D-7'")
    assert made == [("crm_stage_claim", 0)]  # no signing, no loss
    assert len(_issues("CLOSED_STAGE_NO_DAY")) == 1 and f"'{word}'" in _issues("CLOSED_STAGE_NO_DAY")[0]
    texts = [row[0] for row in _all("SELECT text FROM statements WHERE account_id = ? AND text LIKE '%November 19, 2026%'", OAK_GLEN)]
    assert texts and not [text for text in texts if "was signed" in text or text.startswith("Known")]


def test_a_deal_closed_on_a_day_the_export_gives_is_still_a_signing(daniel):
    """The other side: with a day for the stage, a won deal signs as before."""
    head = [name if name != "Expected close date" else "Last stage change date" for name in MINI["Deal"][0]]
    deals = {"Deal": [head, ["D-7", "AI assurance review", "Oak Glen Clinics", "C-4", "New business", "closedwon", "500000", "USD", "2026-11-19", "2026-11-18"]]}
    assert CLOSED_SAID not in _screen(daniel, deals)[NAME["Deal"]]["lines"]
    assert _add(daniel, deals).status_code == 200
    assert ("agreement_signed", 1) in _all("SELECT signal_type, counts_for_stage FROM signals WHERE opportunity_id = 'D-7'")
    assert _stage(OAK_GLEN)[0] == "Signed Agreement" and _issues("CLOSED_STAGE_NO_DAY") == []


# ----------------------------------------------------------------------------- D2: a meeting that did not take place


def test_a_meeting_whose_outcome_says_it_was_not_held_makes_no_signal_and_is_said(daniel):
    """"Canceled", "No show" and "Scheduled" were each "A discovery meeting was held", Known, and moved the stage."""
    before = {account: _stage(account)[0] for account in (BRAMBLE, NIMBLEPATH)}
    tables = mini("Company", "Contact", "Activity")
    tables["Activity"][1][6], tables["Activity"][2][6] = "Canceled", "No show"
    tables["Activity"].append(["A-4", "Oak Glen Clinics", "C-4", "2026-11-17", "2026-11-17", "Discovery meeting", "scheduled", "Next week", "", "K-4"])
    tables["Activity"].append(["A-5", "Oak Glen Clinics", "C-4", "2026-11-18", "2026-11-18", "Discovery meeting", "Went well", "Scoping", "", "K-4"])
    table = _screen(daniel, tables)[NAME["Activity"]]
    said = "3 rows with an outcome that says the meeting did not take place ('Canceled' (1 row), 'No show' (1 row), 'scheduled' (1 row)). They make no signal and move no stage."
    unknown = "Outcome: 'Went well' (1 row) is not in the settings. That row will make no signal until a person adds the word under outcomes in config/source_mappings.yaml."
    assert said in table["lines"] and unknown in table["lines"]
    assert not [line for line in table["lines"] if line.startswith("Not used") and "Outcome" in line]  # the heading is read now
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    assert said in " ".join(reply.json()["said"]["lines"])
    made = _all("SELECT signal_type, account_id FROM signals WHERE source_file = 'crm_activities.csv' AND occurred_at BETWEEN '2026-11-16' AND '2026-11-18' ORDER BY 2")
    assert made == [("meeting_requested", BLUE_GATE)]  # "Open" on a request for a meeting is still a request
    assert {account: _stage(account)[0] for account in (BRAMBLE, NIMBLEPATH)} == before
    assert len(_issues("MEETING_NOT_HELD")) == 3 and len(_issues("UNKNOWN_ACTIVITY_OUTCOME")) == 1


def test_a_meeting_whose_outcome_says_it_was_held_is_read_as_before(daniel):
    tables = mini("Company", "Contact", "Activity")
    tables["Activity"][2][6] = ""  # nothing said: read as before
    table = _screen(daniel, tables)[NAME["Activity"]]
    assert not [line for line in table["lines"] if "did not take place" in line or "under outcomes" in line]
    assert _add(daniel, tables).status_code == 200
    made = _all("SELECT signal_type, account_id FROM signals WHERE source_file = 'crm_activities.csv' AND occurred_at BETWEEN '2026-11-16' AND '2026-11-18' ORDER BY 2")
    assert made == [("discovery_meeting", BRAMBLE), ("meeting_decider", NIMBLEPATH), ("meeting_requested", BLUE_GATE)]
    assert _stage(BRAMBLE)[0] == "Active Conversation" and _issues("MEETING_NOT_HELD") == []


# ----------------------------------------------------------------------------- D3: several ids in one cell


def test_a_row_with_several_company_ids_in_one_cell_is_left_out_said_and_logged(daniel):
    """"C-3;C-1" was read as C-3: Blue Gate Retail got Bramble Payments' meeting and its stage moved, with no word."""
    before = _stage(BLUE_GATE)[0]
    tables = mini("Company", "Contact", "Deal", "Activity")
    tables["Activity"][1][1:3] = ["", "C-3;C-1"]  # the discovery meeting, no company name
    tables["Activity"][2][2] = "C-2, C-4"  # a comma is read the same way
    tables["Activity"][3][9] = "K-3; K-1"  # several contacts: the row keeps its one company id
    tables["Deal"][1][3] = "C-1; C-4"
    screen = _screen(daniel, tables)
    said = "2 rows have several ids in Associated company ID. Which company is meant is not in the file. They were left out."
    assert said in screen[NAME["Activity"]]["lines"]
    assert "Activities: 3 rows, 1 linked by Associated company ID, 2 left out." in screen[NAME["Activity"]]["lines"]
    assert "1 row has several ids in Contact ID. Which one is meant is not in the file, so none was used." in screen[NAME["Activity"]]["lines"]
    assert "1 row has several ids in Associated company ID. Which company is meant is not in the file. It was left out." in screen[NAME["Deal"]]["lines"]
    assert screen[NAME["Activity"]]["head"] == "activities · 1 row, 2 not used"
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    assert said in " ".join(reply.json()["said"]["lines"])
    assert _all("SELECT COUNT(*) FROM signals WHERE signal_type IN ('discovery_meeting', 'meeting_decider') AND occurred_at BETWEEN '2026-11-16' AND '2026-11-18' AND source_file = 'crm_activities.csv'") == [(0,)]
    assert _all("SELECT COUNT(*) FROM signals WHERE opportunity_id = 'D-1'") == [(0,)]
    assert _stage(BLUE_GATE)[0] == before
    logged = _issues("LINK_SEVERAL_IDS")
    assert len(logged) == 4 and len([detail for detail in logged if "the row was not used" in detail]) == 3
    assert [detail for detail in logged if "Associated company ID holds several ids (C-3; C-1)" in detail]


def test_one_id_written_twice_or_with_a_mark_after_it_is_one_id():
    from calder_abm import linked

    assert linked._ids("C-1; C-1") == ["C-1"] and linked._one_id("C-1;") == "C-1" and linked._one_id(" C-1 ") == "C-1"
    assert linked._ids("C-3;C-1") == ["C-3", "C-1"] and linked._one_id("C-3;C-1") == ""


# ----------------------------------------------------------------------------- D4: the day a contact left


@pytest.mark.parametrize("written", ["12/31/2026", "31/10/2026"])
def test_a_leaving_day_that_cannot_be_read_refuses_its_row_in_the_screening_and_in_the_add(daniel, written):
    """12/31/2026 passed the screening ("Read") and the add answered 400 with a ValueError; 31/10/2026 was stored as
    a day and never said. The screening and the add now make the same check, and say the same sentence."""
    tables = mini("Company", "Contact", "Activity")
    tables["Contact"][2][6] = written  # Grace Fischer, Nimblepath Software
    tables["Activity"][2][1:3] = ["", ""]  # her meeting carries only her contact id
    said = f'the date "{written}" is not YYYY-MM-DD. That row was not used.'
    table = _screen(daniel, tables)[NAME["Contact"]]
    assert table["word"] == "Read in part" and table["head"] == "contacts · 3 rows, 1 not used"
    assert [line for line in table["lines"] if line.lower().endswith(said.lower())], table["lines"]
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text  # the rest is added; nothing answers with an error's name
    assert said.lower() in " ".join(reply.json()["said"]["lines"]).lower() and "ValueError" not in reply.text
    assert _all("SELECT COUNT(*) FROM signals WHERE signal_type = 'champion_left' AND (occurred_at = ? OR occurred_at > '2026-11-01')", written) == [(0,)]
    assert _all("SELECT COUNT(*) FROM records WHERE attributes_json LIKE ?", f"%{written}%") == [(0,)]
    # the refused contact still leads her meeting to her company, by her id
    assert _all("SELECT account_id FROM signals WHERE signal_type = 'meeting_decider' AND occurred_at = '2026-11-18' AND source_file = 'crm_activities.csv'") == [(NIMBLEPATH,)]


def test_a_leaving_day_written_as_a_day_is_read_as_before(daniel):
    tables = mini("Company", "Contact")
    tables["Contact"][2][6] = "2026-11-13"
    assert _screen(daniel, tables)[NAME["Contact"]]["head"] == "contacts · 4 rows"
    assert _add(daniel, tables).status_code == 200
    assert _all("SELECT account_id, occurred_at FROM signals WHERE signal_type = 'champion_left' AND occurred_at = '2026-11-13'") == [(NIMBLEPATH, "2026-11-13")]


# ----------------------------------------------------------------------------- N6: a CRM file and a signed client


def test_a_new_deal_the_crm_only_claims_does_not_take_a_signed_companys_signature_away(daniel):
    """After practice/linked/hubspot/ was added, "4 of your 30 companies are signed" became 3: Brightspan Utilities,
    signed in 2025, read "Qualified Lead, Insufficient evidence" because the export lists a new deal there."""
    from calder_abm.paths import PROJECT

    def signed() -> set:
        last = _all("SELECT MAX(review_date) FROM account_assessments")[0][0]
        return {row[0] for row in _all("SELECT account_id FROM account_assessments WHERE review_date = ? AND stage = 'Signed Agreement'", last)}

    before = signed()
    assert "ACC-009" in before  # Brightspan Utilities
    folder = PROJECT / "practice" / "linked" / "hubspot"
    files = [("files", (path.name, path.read_bytes(), "text/csv")) for path in sorted(folder.glob("*.csv"))]
    reply = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    assert before <= signed()  # no company that was signed stopped being signed
    note = _all("SELECT a.stage, a.primary_opportunity_id FROM account_assessments a WHERE a.account_id = 'ACC-009' ORDER BY review_date DESC LIMIT 1")[0]
    assert note[0] == "Signed Agreement" and note[1] != "D-4001"
    assert _all("SELECT COUNT(*) FROM signals WHERE opportunity_id = 'D-4001' AND signal_type != 'crm_stage_claim'") == [(0,)]


# ----------------------------------------------------------------------------- D8: another leader's company is never named


def test_the_screening_never_names_another_leaders_company_and_says_when_a_row_went_elsewhere(daniel):
    """An activity with Nimblepath's id and the name "Sable Harbor Bank" (Sofia Lindqvist's) was said to Daniel
    with both names. And a row named for his Oak Glen Clinics with Sable Harbor Bank's id went there without a
    word to him."""
    tables = mini()
    tables["Company"].append(["C-7", "Sable Harbor Bank", "sableharborbank.example"])
    tables["Activity"][1][1] = "Blue Gate Retail"  # the id is Bramble Payments: both are Daniel's, both are named
    tables["Activity"][2][1] = "Sable Harbor Bank"  # the id is Nimblepath (Daniel's), the name is Sofia's company
    tables["Activity"].append(["A-9", "Oak Glen Clinics", "C-7", "2026-11-18", "2026-11-18", "Discovery meeting", "Held", "Scoping", "", ""])
    reply = daniel.post("/api/monday/screen", files=_files(tables), headers=FROM_THE_PAGE)
    assert reply.status_code == 200 and "Sable" not in reply.text
    lines = _screen(daniel, tables)[NAME["Activity"]]["lines"]
    assert "'Blue Gate Retail' is Bramble Payments by its id (C-1). The id was used." in lines
    assert "1 row named for another company is Nimblepath Software by its id (C-2). The id was used." in lines
    assert "1 row named for Oak Glen Clinics carries another company's id. It was filed under that company, not under Oak Glen Clinics." in lines
    added = _add(daniel, tables)
    assert added.status_code == 200 and "Sable" not in added.text


# ----------------------------------------------------------------------------- D7: an id that points nowhere, on a row that is used


def test_a_row_with_a_company_id_that_points_nowhere_is_said_left_out_only_when_it_is(daniel):
    """Rows whose company id is in no company file and that found their company through the contact's id were
    said to be "left out" while they were used, and were not logged."""
    tables = mini()
    for row in tables["Activity"][1:]:
        row[2] = row[2].lower()  # "c-1": not the company file's id; the contact's id still leads to the company
    tables["Deal"][1][3] = "c-1"  # a deal has no other id: this row is left out
    said = _screen(daniel, tables)
    lines = said[NAME["Activity"]]["lines"]
    assert "Activities: 3 rows, 3 through the contact's id." in lines
    assert "3 rows have Associated company ID that is not in the company file (c-1, c-2, c-3). The id was not used. They were linked through another id." in lines
    assert not [line for line in lines if "left out" in line]
    assert "1 row has Associated company ID that is not in the company file (c-1). It was left out." in said[NAME["Deal"]]["lines"]
    assert _add(daniel, tables).status_code == 200
    logged = _issues("LINK_ID_NOWHERE")
    assert len(logged) == 4
    assert len([text for text in logged if "The id was not used: the row was linked through its contact's id." in text]) == 3
    assert len([text for text in logged if "The row was not used." in text]) == 1
    # what is said is what was done: the three meetings are on the list, the deal is not
    assert _all("SELECT COUNT(*) FROM records WHERE source_file = 'crm_activities.csv' AND occurred_at >= '2026-11-16'")[0][0] == 3
    assert _all("SELECT COUNT(*) FROM opportunities WHERE opportunity_id = 'D-1'") == [(0,)]


# ----------------------------------------------------------------------------- D6: a CRM's company file adds no company


def test_a_company_in_a_crms_company_file_that_is_not_on_the_list_is_not_added_and_its_rows_are_left_out(daniel):
    """Bramble Payments renamed in the CRM, with no website in the export: it became a new company on the target
    list with no owner (Active Conversation, Push), seen by management only, and Daniel was told only "1 row is
    about a company that is not yours"."""
    tables = mini()
    tables["Company"][1] = ["C-1", "Bramble Pay Group", ""]
    tables["Deal"][1][2] = "Bramble Pay Group"
    tables["Activity"][1][1] = "Bramble Pay Group"
    before = _all("SELECT COUNT(*) FROM accounts")
    said = _screen(daniel, tables)
    sentence = "Bramble Pay Group (C-1) is not on the list. A CRM's company file adds no company, so it will not be added and 3 rows naming it will be left out."
    assert sentence in said[NAME["Company"]]["lines"]
    assert not [line for table in said.values() for line in table.get("lines", []) if "not yours" in line]
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    after = reply.json()["said"]["after"]
    assert "Bramble Pay Group (C-1) is not on the list. A CRM's company file adds no company, so it was not added and 3 rows naming it were left out." in after
    assert "9 rows used" in after  # 13 rows were read; the company and its contact, deal and meeting are not counted as used
    assert _all("SELECT COUNT(*) FROM accounts") == before
    assert _all("SELECT COUNT(*) FROM accounts WHERE account_name LIKE 'Bramble Pay Group%'") == [(0,)]
    assert _all("SELECT COUNT(*) FROM records WHERE account_name LIKE 'Bramble Pay Group%'") == [(0,)]
    assert _stage(BRAMBLE)[0] == "Interested"  # nothing moved on a guess
    assert len(_issues("LINK_COMPANY_NOT_ON_LIST")) == 1


def test_the_other_choice_adds_a_crm_company_that_is_not_on_the_list(daniel, monkeypatch):
    from calder_abm import config_loader

    real = config_loader.load_all

    def changed():
        cfg = copy.deepcopy(real())
        cfg["source_mappings"]["intake"]["links"]["company_not_on_list"] = "added"
        return cfg

    for module in (config_loader, book):
        monkeypatch.setattr(module, "load_all", changed)
    tables = mini()
    tables["Company"][1] = ["C-1", "Bramble Pay Group", ""]
    assert _add(daniel, tables).status_code == 200
    assert _all("SELECT on_target_list, owner FROM accounts WHERE account_name = 'Bramble Pay Group'") == [(1, "")]


# ----------------------------------------------------------------------------- D10: names that are on no company are said


def test_names_that_are_on_no_company_on_the_list_are_said_before_and_after_the_add(daniel):
    """A row naming "Bramble Pay" made a new company off the list, and one naming "Bramble Payments (UK)" was
    linked to none; the screening's only word was a count of rows "about companies that are not yours"."""
    head = ["Company name", "Activity date", "Logged date", "Activity type", "Subject"]
    rows = [head] + [[name, "2026-11-17", "2026-11-17", "Meeting requested", "Asked"] for name in ("Bramble Pay", "Golden Gate", "Bramble Payments (UK)", "Bramble Payments")]
    tables = {"Activity": rows}
    lines = _screen(daniel, tables)[NAME["Activity"]]["lines"]
    assert "'Bramble Pay' and 'Golden Gate' are on no company on the list. Each will be added as a company off the list, with no owner. Check the spelling if you meant one of your companies." in lines
    assert "'Bramble Payments (UK)' is close to a company on the list, but not close enough to link. Its rows will be kept and linked to no company." in lines
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    after = reply.json()["said"]["after"]
    assert "'Bramble Pay' and 'Golden Gate' are on no company on the list. Each was added as a company off the list, with no owner." in after
    assert "'Bramble Payments (UK)' is close to a company on the list, but not close enough to link. Its rows were kept and linked to no company." in after
    assert _all("SELECT on_target_list, owner FROM accounts WHERE account_name IN ('Bramble Pay', 'Golden Gate') ORDER BY account_name") == [(0, ""), (0, "")]


# ----------------------------------------------------------------------------- N15: the screening leads with what matters


def test_the_screening_of_a_crm_export_leads_with_what_matters_in_plain_words(daniel):
    """Daniel's week: about 50 lines with settings words; the row named for one company and filed under another
    was one grey line among them; four new review dates appeared without a word."""
    from calder_abm.paths import PROJECT

    folder = PROJECT / "practice" / "linked" / "hubspot"
    files = [("files", (path.name, path.read_bytes(), "text/csv")) for path in sorted(folder.glob("*.csv"))]
    reply = daniel.post("/api/monday/screen", files=files, headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text
    screen = reply.json()["screen"]
    assert screen["check"] == "5 rows will not be used. The first lines under each file say which rows, and what was read another way than the file writes it."
    tables = {table["name"]: table for table in screen["tables"]}
    activities = tables["Activity_export_2026-11-22.csv"]
    assert activities["lines"][: activities["first"]] == [
        "1 row has Associated company ID that is not in the company file (C-8888). It was left out.",
        "'Bramble Pay Ltd' is Bramble Payments by its id (C-2003). The id was used.",
        "'Drumlin Foods' is Brightspan Utilities by its id (C-2001). The id was used.",
    ]
    deals = tables["Deal_export_2026-11-22.csv"]
    assert "2 deals are written as won or lost, with no day for it. Each is kept as what the CRM says and moves no stage." in deals["lines"][: deals["first"]]
    documents = tables["Document_export_2026-11-22.csv"]
    assert documents["lines"][: documents["first"]] == ["A row does not say the day it happened. That row was not used."]
    emails = tables["Email_export_2026-11-22.csv"]
    assert "1 sent by the firm: not read. Only messages from a client are read." in emails["lines"][: emails["first"]]
    # no settings word on the page: not the file, not a key, not a column's own name
    for table in screen["tables"]:
        for line in table["lines"]:
            assert "config/" not in line and "value_aliases" not in line and "occurred_at" not in line, line
    assert "Activity type: 'CALL' (1 row), 'EMAIL' (1 row), 'MEETING' (1 row) are not known to the tool. Those rows will make no signal." in activities["lines"]
    # a file with nothing to check has no first lines, and a screening with none has no sentence
    plain = daniel.post("/api/monday/screen", files=_files(mini("Company", "Contact")), headers=FROM_THE_PAGE).json()["screen"]
    assert plain["check"] == "" and [table["first"] for table in plain["tables"]] == [0, 0]
    # after the add, the new review dates are explained (rule 24 makes one for each day a record starts to count)
    said = daniel.post("/api/monday/files", files=files, headers=FROM_THE_PAGE)
    assert said.status_code == 200, said.text
    assert "The list has a review date for each day a new record starts to count (November 12, November 16, November 17, November 18, November 19 and November 20), so each day can be looked at as it stood. At most the newest 7 are kept." in said.json()["said"]["after"]
    # the report after the add still says where a person adds the word
    assert "value_aliases > crm_activities.csv in config/source_mappings.yaml" in " ".join(said.json()["said"]["lines"])


# ----------------------------------------------------------------------------- D11: HubSpot's own deal headings


def test_hubspots_own_deals_export_is_read_and_an_open_deals_close_date_is_not_its_stage_day(daniel):
    """A deals export with HubSpot's own headings was "Not read: no heading says the deal's id". Read now; and
    "Close Date" on a deal that is not won or lost is the day it is expected to close, so that row counts from the
    day it was last changed (Inferred), not from a day next year."""
    tables = {
        "hubspot-crm-exports-all-companies-2026-11-22.csv": [
            ["Record ID", "Company name", "Company Domain Name", "Company owner"],
            ["18234567801", "Bramble Payments", "bramblepayments.example", "Daniel Reyes"],
            ["18234567802", "Nimblepath Software", "nimblepathsoftware.example", "Daniel Reyes"],
        ],
        "hubspot-crm-exports-all-deals-2026-11-22.csv": [
            ["Record ID", "Deal Name", "Deal Stage", "Amount", "Close Date", "Deal owner", "Associated Company IDs", "Associated Company", "Last Modified Date", "Create Date"],
            ["9002", "Model risk", "Appointment Scheduled", "260000", "2027-01-31 00:00", "Daniel Reyes", "18234567802", "Nimblepath Software", "2026-11-18 16:40", "2026-10-03 09:00"],
        ],
    }
    deals = _screen(daniel, tables)["hubspot-crm-exports-all-deals-2026-11-22.csv"]
    assert deals["head"] == "opportunities · 1 row" and deals["word"] != "Not read"
    assert "Opportunities: 1 row, 1 linked by Associated Company IDs." in deals["lines"]
    assert "Not used: Deal owner, Create Date." in deals["lines"]
    said = "1 deal is not won or lost: for these, Close Date is the day the deal is expected to close, not a day something happened. Each counts from Last Modified Date at the latest, marked Inferred."
    assert said in deals["lines"]
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    assert "dated after" not in reply.json()["said"]["after"]  # the row is not held back until January 31, 2027
    assert _all("SELECT account_id, opportunity_name, fee FROM opportunities WHERE opportunity_id = '9002'") == [(NIMBLEPATH, "Model risk", 260000)]
    assert _all("SELECT signal_type, occurred_at FROM signals WHERE opportunity_id = '9002'") == [("crm_stage_claim", "2026-11-18")]


# ----------------------------------------------------------------------------- D9: a company off the list keeps its id


def test_a_company_off_the_list_keeps_its_id_when_files_are_added(daniel):
    """Companies off the list were numbered again at every build, in the order of their names: /accounts/OFF-002
    was Lantern & Coe, and "Bramble" once a file naming Bramble was added."""
    def off() -> dict:
        return dict(_all("SELECT account_name, account_id FROM accounts WHERE created_from = 'off_list'"))

    before = off()
    assert before["Lantern & Coe"] == "OFF-002"
    head = ["Company name", "Activity date", "Logged date", "Activity type", "Subject"]
    assert _add(daniel, {"Activity": [head, ["Bramble", "2026-11-17", "2026-11-17", "Meeting requested", "Asked"]]}).status_code == 200
    first = off()
    assert {name: first[name] for name in before} == before  # the demonstration's companies keep their ids
    assert first["Bramble"] not in before.values() and first["Bramble"].startswith("OFF-")
    # a second file whose company's name sorts before every other: nothing that had an id gets another
    later = {"later.csv": [head, ["Aardvark Co", "2026-11-18", "2026-11-18", "Meeting requested", "Asked"]]}
    assert _add(daniel, later).status_code == 200
    second = off()
    assert {name: second[name] for name in first} == first and "Aardvark Co" in second
    assert len(set(second.values())) == len(second)


def test_an_id_worked_out_from_a_name_is_the_same_each_time_and_never_one_already_taken():
    from calder_abm import identity

    one = identity.off_list_id("bramble", set())
    assert one == identity.off_list_id("bramble", {"OFF-001"}) and one != identity.off_list_id("brambles", set())
    assert identity.off_list_id("bramble", {one}) not in {one, ""} and identity.off_list_id("bramble", {one}).startswith(one)


# ----------------------------------------------------------------------------- D12: a refused add says the cause first


def test_a_refused_add_says_the_cause_and_not_the_reports_ordinary_lines(daniel):
    """Files with ids and no names, and no company file: the 400 opened with "read as activities, recognised by
    its headings", the unused headings and "And 24 more." before the cause."""
    tables = mini("Deal", "Activity")
    for kind in tables:
        for row in tables[kind][1:]:
            row[tables[kind][0].index("Company name")] = ""
    reply = _add(daniel, tables)
    assert reply.status_code == 400
    problem = reply.json()["problem"]
    assert "read as" not in problem and "unused headings" not in problem and "rows used" not in problem, problem
    assert "no company file was among these files" in problem
    assert problem.endswith("No usable rows were found. Nothing was built, and no missing value was filled in. Nothing from it was stored.")


# ----------------------------------------------------------------------------- D14, D16: small words


def test_the_review_date_is_said_to_move_only_by_the_add_that_moved_it(daniel):
    head = ["Company name", "Activity date", "Logged date", "Activity type", "Subject"]
    first = _add(daniel, {"Activity": [head, ["Bramble Payments", "2026-11-13", "2026-11-13", "Meeting requested", "Asked"]]})
    assert "Review date moved from November 11 to November 13, 2026 because of the records added." in first.json()["said"]["after"]
    # a second file with an earlier day leaves the date where it is: nothing is said to have moved
    second = _add(daniel, {"earlier.csv": [head, ["Blue Gate Retail", "2026-11-12", "2026-11-12", "Meeting requested", "Asked"]]})
    assert second.status_code == 200 and "Review date moved" not in second.json()["said"]["after"], second.json()["said"]["after"]
    assert _all("SELECT MAX(review_date) FROM account_assessments") == [("2026-11-13",)]


def test_a_heading_is_said_without_its_spaces_and_two_ids_of_one_company_are_counted_as_ids(daniel):
    tables = mini("Company", "Activity")
    tables["Activity"][0][2] = "ASSOCIATED COMPANY  ID "  # as a file may write it: capitals, two spaces, one at the end
    tables["Company"].append(["C-5", "Bramble Payments", "bramblepayments.example"])  # one company under two ids
    said = _screen(daniel, tables)
    assert "Activities: 3 rows, 3 linked by ASSOCIATED COMPANY ID." in said[NAME["Activity"]]["lines"]
    assert "The company file: 5 ids for 4 companies. Every other row is linked through these ids first." in said[NAME["Company"]]["lines"]


# ----------------------------------------------------------------------------- D13: a day to come is said before the add


def test_a_row_dated_after_the_latest_day_is_said_in_the_screening(daniel):
    """A meeting dated 2062 was said only after the add ("stored and not counted"); the screening was silent."""
    tables = mini("Company", "Activity")
    tables["Activity"][1][3] = tables["Activity"][1][4] = "2062-11-18"
    activities = _screen(daniel, tables)[NAME["Activity"]]
    said = "1 row is dated after December 14, 2026. It will be stored and not counted until that day has come."
    assert said in activities["lines"][: activities["first"]]
    assert not [line for line in _screen(daniel, mini("Company", "Activity"))[NAME["Activity"]]["lines"] if "dated after" in line]


# ----------------------------------------------------------------------------- NEW-2: the tool's own files are no CRM export


OWN = {
    "target_accounts.csv": [
        ["account_id", "company_name", "website_domain", "tier", "client_status", "industry", "annual_revenue", "employee_count", "geography", "tech_budget", "company_size", "account_owner"],
        ["ACC-900", "Harrow Quay Foods", "harrowquayfoods.example", "Strategic", "Prospect", "Manufacturing", "303000000", "697", "United States", "1680000", "Medium", "Daniel Reyes"],
    ],
    "crm_contacts.csv": [
        ["contact_id", "company_name", "person_name", "role", "email", "stale", "left_date", "influential", "marketing_visible"],
        ["XP-1", "Harrow Quay Foods", "Jordan Hale", "CFO", "jordan.hale@harrowquayfoods.example", "0", "", "1", "0"],
    ],
    "client_replies.csv": [
        ["reply_id", "company_name", "person_name", "role", "occurred_at", "received_at", "body"],
        ["XCR-1", "Harrow Quay Foods", "Jordan Hale", "CFO", "2026-11-10", "2026-11-10", "Thank you. Please send the outline."],
    ],
    "crm_activities.csv": [
        ["activity_id", "company_name", "person_name", "role", "activity_type", "occurred_at", "received_at", "program_id", "opportunity_id", "subject"],
        ["XACT-1", "Harrow Quay Foods", "Jordan Hale", "CFO", "meeting_decider", "2026-11-10", "2026-11-10", "", "", "Meeting with the CFO."],
    ],
}


@pytest.mark.parametrize("beside", ["crm_contacts.csv", "client_replies.csv"])
def test_the_tools_own_target_list_adds_its_company_beside_the_tools_own_contacts_or_messages(daniel, beside):
    """The tool's own contacts file and client messages file are kinds read "only among linked files", so their
    presence gave the tool's own target list the part of "a CRM's company file": the new company was not added and
    every row naming it was left out, while each file's line said its rows were used (found by the final check)."""
    tables = {name: copy.deepcopy(OWN[name]) for name in ("target_accounts.csv", beside, "crm_activities.csv")}
    said = _screen(daniel, tables)
    assert not [line for table in said.values() for line in table.get("lines", []) if "CRM's company file" in line]
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    after = reply.json()["said"]["after"]
    assert "CRM's company file" not in after and "3 tables read, 3 rows used." in after, after
    assert _all("SELECT on_target_list, owner FROM accounts WHERE account_name = 'Harrow Quay Foods'") == [(1, "Daniel Reyes")]
    assert _all("SELECT COUNT(*) FROM records WHERE account_name = 'Harrow Quay Foods' AND record_type != 'target_account'")[0][0] >= 1
    assert not _issues("LINK_COMPANY_NOT_ON_LIST")


def test_what_was_kept_out_with_a_crm_company_is_said_among_the_lines_so_they_agree_with_the_head(daniel):
    """After a CRM export with a company that is not on the list, the head said "9 rows used" while the files'
    lines said 13 rows were used and none was not."""
    tables = mini()
    tables["Company"][1] = ["C-1", "Bramble Pay Group", ""]
    tables["Deal"][1][2] = "Bramble Pay Group"
    tables["Activity"][1][1] = "Bramble Pay Group"
    said = _add(daniel, tables).json()["said"]
    assert "9 rows used" in said["after"]
    used = sum(int(line.split(": ")[1].split(" ")[0]) for line in said["lines"] if " used. " in line and "not used." in line)
    assert used == 13
    assert "- Of the 13 rows counted as used above, 4 were then left out with 1 company that is not on the list (the company's own row and the rows naming it). 9 rows were used." in said["lines"]


@pytest.mark.parametrize("folder, company", [("hubspot", "Company_export_2026-11-22.csv"), ("salesforce", "Account.csv")])
def test_a_company_file_of_a_practice_crm_export_still_adds_no_company(daniel, folder, company):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "practice" / "linked" / folder
    tables = {}
    for path in sorted(root.glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            tables[path.name] = list(csv.reader(handle))
    new = list(tables[company][1])
    head = [name.lower() for name in tables[company][0]]
    new[0] = "C-9999" if folder == "hubspot" else "001Hs0000000zzZIAQ"
    new[1] = "Harrow Quay Foods"
    for at, name in enumerate(head):
        if "domain" in name or "website" in name:
            new[at] = ""
    tables[company].append(new)
    before = _all("SELECT COUNT(*) FROM accounts")
    lines = _screen(daniel, tables)[company]["lines"]
    assert [line for line in lines if line.startswith(f"Harrow Quay Foods ({new[0]}) is not on the list. A CRM's company file adds no company")], lines
    reply = _add(daniel, tables)
    assert reply.status_code == 200, reply.text
    assert f"Harrow Quay Foods ({new[0]}) is not on the list. A CRM's company file adds no company, so it was not added" in reply.json()["said"]["after"]
    assert _all("SELECT COUNT(*) FROM accounts") == before


# ----------------------------------------------------------------------------- NEW-3, NEW-4: what an add did to the review dates


ASKED = ["Company name", "Activity date", "Logged date", "Activity type", "Subject"]


def _asked(*days: str) -> list:
    return [ASKED] + [["Bramble Payments", f"2026-11-{day}", f"2026-11-{day}", "Meeting requested", f"Asked on the {day}th"] for day in days]


def _moved_on_today(client) -> str:
    return client.get("/api/monday").json()["today"]["moved"]


def test_the_review_date_is_said_to_move_from_the_date_before_this_add_and_only_while_that_add_is_the_newest(daniel):
    """Every weekly add said "moved from November 11" (Week 5 moved it from December 7), and the line under the
    dates on Today stayed after an add that moved nothing."""
    first = _add(daniel, {"one.csv": _asked("13")}).json()["said"]["after"]
    assert "Review date moved from November 11 to November 13, 2026 because of the records added." in first
    assert _moved_on_today(daniel) == "Review date moved from November 11 to November 13, 2026 because of the records added."
    second = _add(daniel, {"two.csv": _asked("16")}).json()["said"]["after"]
    assert "Review date moved from November 13 to November 16, 2026 because of the records added." in second, second
    assert _moved_on_today(daniel) == "Review date moved from November 13 to November 16, 2026 because of the records added."
    third = _add(daniel, {"three.csv": _asked("12")}).json()["said"]["after"]
    assert "Review date moved" not in third, third
    assert _moved_on_today(daniel) == ""
    # every other page still says where the date stands against the demonstration's
    assert book.moved_line(book.manifest()) == "Review date moved from November 11 to November 16, 2026 because of the records added."


def test_an_add_that_makes_a_review_date_without_moving_the_newest_says_so_and_names_a_date_that_was_dropped(daniel):
    """After five weeks, the HubSpot practice set put November 18 to 20 among the review dates and November 16
    went, without a word: the sentence about new dates came only with an add that moved the newest one."""
    kept = "At most the newest 7 are kept."
    first = _add(daniel, {"one.csv": _asked("12", "14", "15", "16", "17", "18", "19")}).json()["said"]["after"]
    assert "(November 12, November 14, November 15, November 16, November 17, November 18 and November 19)" in first and "no longer kept" not in first
    second = _add(daniel, {"two.csv": _asked("13")}).json()["said"]["after"]
    assert "Review date moved" not in second
    assert f"The list has a review date for each day a new record starts to count (November 13), so each day can be looked at as it stood. {kept}" in second, second
    assert "The review date November 12 is no longer kept: the list keeps the newest 7 of the dates that added records brought." in second
    assert [row[0] for row in _all("SELECT DISTINCT review_date FROM account_assessments WHERE review_date > '2026-11-11' ORDER BY 1")] == [f"2026-11-{day}" for day in range(13, 20)]
    # an add that makes no review date says nothing about them
    third = _add(daniel, {"three.csv": [ASKED, ["Blue Gate Retail", "2026-11-14", "2026-11-14", "Meeting requested", "Asked again"]]}).json()["said"]["after"]
    assert "review date" not in third.lower(), third
    # one new last date, as a weekly package brings: only "moved" is said
    fourth = _add(daniel, {"four.csv": _asked("20")}).json()["said"]["after"]
    assert "Review date moved from November 19 to November 20, 2026 because of the records added." in fourth
    assert "The list has a review date" not in fourth
    assert "The review date November 13 is no longer kept: the list keeps the newest 7 of the dates that added records brought." in fourth
