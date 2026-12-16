"""Background and proof, the tab "Deals" (dashboard/views/proof.py, deals): each deal of one company on the deal file
by the review date, what the CRM says of it (its claim, not evidence) and the proposals, meetings and notes that name
it, newest first, each opening to its row as it is in the file. A record counts only once it had happened and had
arrived (RULES.md rule 5). No model, no network: the test client talks to the service in this process."""

from __future__ import annotations

import csv
import shutil
import warnings
from pathlib import Path

import pytest

from dashboard import access, book, open_data
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
LAST = "2026-11-11"
REVIEWS = ["2025-05-12", "2025-11-11", "2026-05-12", LAST]
NOTES = ["note_id", "company_name", "person_name", "role", "occurred_at", "received_at", "body", "author", "opportunity_id", "note_class"]
DEAL_KEYS = {"id", "name", "facts", "crm", "records_title", "records", "records_empty"}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(client) -> dict[str, str]:
    return {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}


def _deals(client, account_id: str, review: str = LAST) -> dict:
    reply = client.get(f"/api/accounts/{account_id}/proof?review={review}")
    assert reply.status_code == 200, reply.text
    proof = reply.json()
    # merged with the forecast (November 27, 2026): the Deals tab keeps its place before Facts, and "Forecast" is the last
    # of the eleven; the leader's way follows it when it has something to say (the build specification, 4.3)
    # December 1, 2026: the Forecast is no longer a tab (an action at the top of the page), so Marketing spend is last
    assert proof["tabs"][6:8] == ["Deals", "Facts"] and proof["tabs"][9:10] == ["Marketing spend"] and proof["tabs"][10:] in ([], ["Way of working"])
    return proof["deals"]


def _records(part: dict) -> list[dict]:
    return [record for deal in part["deals"] for record in deal["records"]] + [record for group in part["others"] for record in group["records"]]


def _facts(deal: dict) -> dict[str, str]:
    return {fact["label"]: fact["value"] for fact in deal["facts"]}


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with nothing added, before and after each test."""
    monkeypatch.setenv("CALDER_AI", "off")
    assert not open_data.list_runs() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    for run in open_data.list_runs():
        shutil.rmtree(run["root"])
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def test_lantern_and_coe_shows_its_two_deals_each_with_its_own_records(desk):
    anne = _signed_in("anne")
    lantern = _ids(anne)["Lantern & Coe"]
    part = _deals(anne, lantern)
    assert part["title"] == "Deal by deal" and part["lede"] == "Each deal on the deal file by November 11, 2026, with the records that name it, newest first."
    assert [deal["name"] for deal in part["deals"]] == ["Follow-on assurance review", "Paid discovery"]  # the newest opened first
    follow_on, discovery = part["deals"]
    assert _facts(follow_on) == {"Fee on file": "$355,000", "Contract": "Master agreement and statement of work", "Opened": "September 25, 2025"}
    assert _facts(discovery) == {"Fee on file": "$72,000", "Contract": "Engagement letter", "Opened": "April 3, 2025"}
    for deal in part["deals"]:
        assert set(deal) == DEAL_KEYS  # no stage of the rules' own for a deal: only what the CRM says
        assert deal["crm"]["label"] == "The CRM says" and deal["crm"]["stage"] == "Signed Agreement"
        assert deal["crm"]["source"].startswith("crm_opportunities.csv, row ") and ["opportunity_id", deal["id"]] in deal["crm"]["fields"]
    # each record is under the deal it names, and only there
    assert follow_on["records_title"] == "7 records name this deal" and discovery["records_title"] == "3 records name this deal"
    assert all(["opportunity_id", "LANTERN-2"] in record["fields"] for record in follow_on["records"])
    assert all(["opportunity_id", "LANTERN-1"] in record["fields"] for record in discovery["records"])
    assert [record["kind"] for record in discovery["records"]] == ["Proposal step", "Note", "Meeting or call"]
    assert discovery["records"][0] == {
        "date": "June 3, 2025",
        "kind": "Proposal step",
        "icon": "proposal",
        "said": "Calder Hollis sent a proposal on June 3, 2025.",
        "tags": [],
        "source": "proposals.csv, row 150 (PR-00980).",
        "fields": discovery["records"][0]["fields"],
    }
    assert part["others"] == [] and part["others_title"] == ""
    # earlier, the deal file had one deal, and the second deal's CRM stage was the one on its row of that time
    early = _deals(anne, lantern, "2025-05-12")
    assert [deal["name"] for deal in early["deals"]] == ["Paid discovery"] and early["deals"][0]["crm"]["stage"] == "Active Conversation"
    autumn = _deals(anne, lantern, "2025-11-11")
    assert [(deal["name"], deal["crm"]["stage"], deal["crm"]["when"]) for deal in autumn["deals"]] == [
        ("Follow-on assurance review", "Qualified Lead", "on its latest row, dated October 30, 2025"),
        ("Paid discovery", "Signed Agreement", "on its latest row, dated July 24, 2025"),
    ]


def test_the_forecast_says_which_deal_it_speaks_of_when_a_company_has_two(desk):
    """The Deals tab and the Forecast tab were built on two branches and joined on November 27, 2026. On November 11,
    2025 Lantern & Coe's first deal was signed and its second was open. The Deals tab showed both, and the Forecast tab
    said only "About 1 in 10 that Lantern & Coe signs by May 10, 2026" and "The client's need is not confirmed yet":
    beside a deal the CRM says is signed, and a note under it that says the company needs the work. Both were right,
    each about another deal, and nothing said so. Now the Forecast tab names the opportunity it speaks of, as the Deals
    tab names it, and says that a record that names another one is not read."""
    from calder_abm.db import connect
    from dashboard import forecast

    anne = _signed_in("anne")
    lantern = _ids(anne)["Lantern & Coe"]
    proof = anne.get(f"/api/accounts/{lantern}/proof?review=2025-11-11").json()
    deals = {deal["id"]: deal for deal in proof["deals"]["deals"]}
    tab = anne.get(f"/api/accounts/{lantern}/forecast?review=2025-11-11").json()
    assert list(deals) == ["LANTERN-2", "LANTERN-1"] and deals["LANTERN-1"]["crm"]["stage"] == "Signed Agreement"
    assert tab["line"].endswith("that Lantern & Coe signs by May 10, 2026.")
    assert tab["which"] == "This is about its open opportunity, Follow-on assurance review (LANTERN-2). A record that names another opportunity is not read."
    assert f"{deals['LANTERN-2']['name']} ({deals['LANTERN-2']['id']})" in tab["which"]  # the Deals tab's own name for it
    # what the forecast read is what the Deals tab lists under that deal, and nothing it lists under the other
    said = {key: [record["said"] for record in deal["records"]] for key, deal in deals.items()}
    conn = connect(book.current_db())
    try:
        conf = forecast.settings()
        sale = forecast.open_sale(forecast.learn(conn, "2025-11-11")["sales"][lantern])
        read = dict(zip(forecast.INPUTS, forecast.inputs(sale, forecast._day("2025-11-11"), conf)))
        assert sale["opportunity"] == "LANTERN-2"
        assert read["need"] == 0.0 and not [line for line in said["LANTERN-2"] if "needs this work" in line] and [line for line in said["LANTERN-1"] if "needs this work" in line]
        assert read["discovery"] == 1.0 and len([line for line in said["LANTERN-2"] if "discovery meeting" in line]) == 1
        assert read["deciders"] == len([line for line in said["LANTERN-2"] if "meeting with a decision maker" in line]) / conf["deciders_cap"] == 1 / 3
        assert read["proposal"] == 0.0 and [line for line in said["LANTERN-1"] if "sent a proposal" in line] and not [line for line in said["LANTERN-2"] if "sent a proposal" in line]
        # on every review date, for every company: the forecast's opportunities are the Deals tab's deals, each as
        # the CRM's own row says it ended; and only a company with more than one is told which one is spoken of
        from dashboard.queries import pipeline_rows
        from dashboard.views import proof as proof_view

        ended = {"signed": "Signed Agreement", "lost": "Lost"}
        told = []
        for review in REVIEWS:
            sales = forecast.learn(conn, review)["sales"]
            for row in pipeline_rows(conn, review):
                mine = sales.get(row["account_id"]) or []
                shown = {deal["id"]: deal["crm"]["stage"] for deal in proof_view.deals(conn, row["account_id"], review)["deals"]}
                assert {sale["opportunity"] for sale in mine} == set(shown), (review, row["account_name"])
                for sale in mine:
                    assert (shown[sale["opportunity"]] == ended[sale["ended"]]) if sale["ended"] else (shown[sale["opportunity"]] not in ended.values()), (review, row["account_name"])
                which = forecast.company(conn, row, review)["which"]
                assert bool(which) == (len(mine) > 1), (review, row["account_name"])
                if which:
                    told.append((review, row["account_name"], which))
    finally:
        conn.close()
    assert told == [
        ("2025-11-11", "Lantern & Coe", tab["which"]),
        ("2026-05-12", "Lantern & Coe", "This is about its latest opportunity, Follow-on assurance review (LANTERN-2)."),
        (LAST, "Lantern & Coe", "This is about its latest opportunity, Follow-on assurance review (LANTERN-2)."),
    ]
    # Daniel's companies have one deal each or none, so his pages say nothing new
    daniel = _signed_in("daniel")
    assert daniel.get(f"/api/accounts/{_ids(daniel)['ABC Corp']}/forecast?review={LAST}").json()["which"] == ""


def test_abc_corp_shows_one_deal_with_its_fee_and_the_proposal(desk):
    daniel = _signed_in("daniel")
    abc = _ids(daniel)["ABC Corp"]
    page = daniel.get(f"/api/accounts/{abc}").json()
    assert [chip["text"] for chip in page["chips"]][:1] == ["Proposal"]  # the company's own stage stays at the top
    part = _deals(daniel, abc)
    assert len(part["deals"]) == 1
    deal = part["deals"][0]
    assert (deal["id"], deal["name"]) == ("ACC-001-1", "AI assurance review")
    assert _facts(deal) == {"Fee on file": "$360,000", "Contract": "Engagement letter", "Opened": "July 30, 2025"}
    # the CRM's word on its latest row, said as the CRM's claim: it is not the rules' stage, and the tab gives none
    assert deal["crm"]["label"] == "The CRM says" and deal["crm"]["stage"] == "Qualified Lead" and deal["crm"]["when"] == "on its latest row, dated October 20, 2026"
    assert part["crm_note"] == "What the CRM says is its claim, not evidence. The company's stage is at the top of the page."
    assert set(deal) == DEAL_KEYS
    sent = next(record for record in deal["records"] if record["source"].endswith("(PR-00019)."))
    assert sent["date"] == "June 1, 2026" and sent["kind"] == "Proposal step" and sent["said"] == "Calder Hollis sent a proposal on June 1, 2026."
    assert sent["source"].startswith("proposals.csv, row ") and ["proposal_id", "PR-00019"] in sent["fields"] and ["fee", "360000"] in sent["fields"]
    # every line names this deal, newest first
    assert deal["records_title"] == f"{len(deal['records'])} records name this deal"
    days = [dict(record["fields"])["occurred_at"] for record in deal["records"]]
    assert days == sorted(days, reverse=True) and all(["opportunity_id", "ACC-001-1"] in record["fields"] for record in deal["records"])
    # a record that names no deal is not in the tab: ABC Corp's emails and web visits name none
    assert {record["kind"] for record in deal["records"]} <= {"Proposal step", "Meeting or call", "Note"}
    # a company whose records name a deal the deal file does not have lists them apart
    bramble = _deals(daniel, _ids(daniel)["Bramble Payments"])
    assert bramble["deals"] == [] and bramble["empty"] == "No deal on the deal file for this company by November 11, 2026."
    assert bramble["others_title"] == "Records that name a deal not in the deal file"
    assert [(group["id"], group["line"], len(group["records"])) for group in bramble["others"]] == [("ACC-017-1", "The deal file has no deal ACC-017-1.", 2)]


def test_nothing_dated_or_received_after_the_review_date_appears(desk, tmp_path):
    anne = _signed_in("anne")
    ids = _ids(anne)
    for name in ("ABC Corp", "Lantern & Coe", "Hart & Voss Logistics", "Ivenbrook Energy", "Bramble Payments"):
        for review in REVIEWS:
            part = _deals(anne, ids[name], review)
            for record in _records(part) + [deal["crm"] for deal in part["deals"]]:
                row = dict(record["fields"])
                assert row["occurred_at"] <= review and row["received_at"] <= review, (name, review, row)
    # ABC Corp before its deal opened, and before the proposal was sent
    assert _deals(anne, ids["ABC Corp"], "2025-05-12")["deals"] == []
    autumn = _deals(anne, ids["ABC Corp"], "2025-11-11")["deals"][0]
    assert autumn["crm"]["stage"] == "Active Conversation" and not [record for record in autumn["records"] if record["kind"] == "Proposal step"]
    # a note naming a deal whose first row arrives later: the deal is not shown early, and the note says why it is apart
    spring = _deals(anne, ids["Hart & Voss Logistics"], "2026-05-12")
    assert spring["deals"] == [] and [group["line"] for group in spring["others"]] == ["The deal file has no row for deal ACC-005-1 by May 12, 2026."]
    assert [deal["id"] for deal in _deals(anne, ids["Hart & Voss Logistics"])["deals"]] == ["ACC-005-1"]

    # added notes: one that counts, one that happened in time but arrived late, one dated later, one with no deal
    folder = tmp_path / "notes"
    folder.mkdir()
    rows = [
        ["NOTE-T1", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-10", "2026-11-10", "Late note one.", "Engagement partner", "ACC-001-1", "known"],
        ["NOTE-T2", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-05", "2026-11-20", "Arrived after the review date.", "Engagement partner", "ACC-001-1", "known"],
        ["NOTE-T3", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-20", "2026-11-20", "Dated after the review date.", "Engagement partner", "ACC-001-1", "known"],
        ["NOTE-T4", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-10", "2026-11-10", "Names no deal.", "Engagement partner", "", "known"],
    ]
    _add(folder, rows)
    part = _deals(_signed_in("daniel"), ids["ABC Corp"])
    shown = [dict(record["fields"]).get("note_id") for record in _records(part)]
    assert "NOTE-T1" in shown and not {"NOTE-T2", "NOTE-T3", "NOTE-T4"} & set(shown)
    assert part["deals"][0]["records"][0]["date"] == "November 10, 2026"  # the newest first


def test_text_from_a_file_is_data_and_is_drawn_as_text(desk, tmp_path):
    words = "Spoke with <b>Jordan</b> Hale <script>x()</script> & <img src=x onerror=alert(1)>."
    folder = tmp_path / "notes"
    folder.mkdir()
    _add(
        folder,
        [
            ["NOTE-T5", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-10", "2026-11-10", words, "Engagement partner", "ACC-001-1", "known"],
            ["NOTE-T6", "ABC Corp", "Jordan Hale", "General Counsel", "2026-11-09", "2026-11-09", "Deal of <i>no</i> file.", "Engagement partner", "ACC-001-<b>9</b>", "known"],
        ],
    )
    daniel = _signed_in("daniel")
    part = _deals(daniel, _ids(daniel)["ABC Corp"])
    note = next(record for record in part["deals"][0]["records"] if ["note_id", "NOTE-T5"] in record["fields"])
    # the row's own words arrive as they are in the file, as a value, never turned into markup or changed
    assert ["body", words] in note["fields"] and note["said"] == "A note was written at the firm. The rules count no step from it."
    # a deal id that is not in the deal file is shown as the record has it, apart from the deals
    assert part["others_title"] == "Records that name a deal not in the deal file" and part["others_note"] == "Each id is shown as the record has it."
    other = part["others"][0]
    assert other["id"] == "ACC-001-<b>9</b>" and other["line"] == "The deal file has no deal ACC-001-<b>9</b>."
    assert ["body", "Deal of <i>no</i> file."] in other["records"][0]["fields"]
    # the page draws every one of these as text: the tab's source writes no HTML
    source = (Path(__file__).resolve().parents[1] / "web" / "src" / "Proof.tsx").read_text(encoding="utf-8")
    assert "dangerouslySetInnerHTML" not in source and "innerHTML" not in source and "<Deals data={data.deals} />" in source


def test_the_tab_is_shown_only_to_who_may_see_the_company(desk):
    daniel, maya, anne, hannah = _signed_in("daniel"), _signed_in("maya"), _signed_in("anne"), _signed_in("hannah")
    everyone = _ids(anne)
    lantern, abc = everyone["Lantern & Coe"], everyone["ABC Corp"]
    # Lantern & Coe names no owner on the target list, so only management opens it; ABC Corp is Daniel's
    assert "Lantern & Coe" not in _ids(daniel) and "ABC Corp" not in _ids(maya)
    for client, account_id in ((daniel, lantern), (maya, abc)):
        refused = client.get(f"/api/accounts/{account_id}/proof")
        assert refused.status_code == 404 and refused.json() == {"problem": "That company is not one of yours, or it is not on the list on this date."}
        assert "deals" not in refused.json()
    assert hannah.get(f"/api/accounts/{abc}/proof").json() == {"problem": "Account is not one of your pages."}
    signed_out = TestClient(service.create_app(), base_url=HOME).get(f"/api/accounts/{abc}/proof")
    assert signed_out.status_code == 401 and set(signed_out.json()) == {"problem"}
    assert len(_deals(anne, lantern)["deals"]) == 2 and len(_deals(anne, abc)["deals"]) == 1
    assert _deals(daniel, abc) == _deals(anne, abc)


def _add(folder: Path, rows: list[list[str]]) -> None:
    """Add a notes export to the one list, as a person does on Open data, and build the list again."""
    with (folder / "notes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(NOTES)
        writer.writerows(rows)
    open_data.open_folder(open_data.copy_folder(folder))
    book.rebuild()
    assert book.current_db() == book.book_db()
