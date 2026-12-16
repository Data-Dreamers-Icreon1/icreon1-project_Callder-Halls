"""Marketing spend on each company (dashboard/spend.py): an estimate by one written rule. Each program's whole
budget on file is shared equally among the companies it reached by the review date, so the shares add up to the
budgets of the programs that reached anyone; the company's page and the partners' page show the same figure; an
account leader is shown only their own companies; and the words never say a program caused anything."""

from __future__ import annotations

import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book, partners, spend
from dashboard.queries import pipeline_rows, program_touches, reviews
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


@pytest.fixture
def conn(built):
    found = connect(book.current_db())
    yield found
    found.close()


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def test_the_shares_add_up_to_the_budgets_of_the_programs_that_reached_a_company(conn):
    programs = {row["program_id"]: dict(row) for row in conn.execute("SELECT program_id, program_name, spend FROM programs")}
    for review in reviews(conn):
        found = spend.shares(conn, review)
        reached = {program_id: program_touches(conn, program_id, review, None) for program_id in programs}
        budgets = sum(int(programs[program_id]["spend"]) for program_id, rows in reached.items() if rows)
        assert round(sum(item["total"] for item in found.values()), 6) == pytest.approx(budgets), review
        names = {row["account_id"]: row["account_name"] for row in conn.execute("SELECT account_id, account_name FROM accounts")}
        for account_id, item in found.items():
            assert item["total"] == pytest.approx(sum(part["share"] for part in item["parts"]))
            assert [(-part["share"], part["name"]) for part in item["parts"]] == sorted((-part["share"], part["name"]) for part in item["parts"])
            for part in item["parts"]:
                # the same companies the marketing measures count as touched, and an equal share for each
                rows = reached[part["program_id"]]
                assert part["reached"] == len(rows) and names[account_id] in {row["account_name"] for row in rows}
                assert part["share"] == pytest.approx(part["budget"] / len(rows)) and part["budget"] == int(programs[part["program_id"]]["spend"])
                mine = next(row for row in rows if row["account_name"] == names[account_id])
                assert (part["touches"], part["first"], part["last"]) == (mine["touches"], mine["first_touch"][:10], mine["last_touch"][:10])
    # the whole budget is on file from the start, so an early date shares it among fewer companies; a program
    # that has reached nobody is shared out to nobody
    first, last = reviews(conn)[0], reviews(conn)[-1]
    assert sum(item["total"] for item in spend.shares(conn, last).values()) == pytest.approx(1_200_000)
    assert sum(item["total"] for item in spend.shares(conn, first).values()) == pytest.approx(1_140_000)
    assert not program_touches(conn, "client_dinners", first, None)


def test_a_record_dated_or_received_after_the_review_date_does_not_count(conn):
    review = reviews(conn)[1]
    late = conn.execute(
        "SELECT COUNT(*) FROM signals WHERE program_id != '' AND program_id IS NOT NULL AND (substr(occurred_at, 1, 10) > ? OR substr(received_at, 1, 10) > ?)", (review, review)
    ).fetchone()[0]
    assert late > 0
    for item in spend.shares(conn, review).values():
        assert all(part["first"] <= part["last"] <= review for part in item["parts"])


def test_the_companys_page_says_the_estimate_and_never_a_cause(conn):
    review = reviews(conn)[-1]
    abc = next(row for row in pipeline_rows(conn, review) if row["account_name"] == "ABC Corp")
    page = spend.company(conn, abc["account_id"], review)
    assert (page["title"], page["tag"], page["total"]) == ("Marketing spend on this company", "Estimate", "$53,141")
    assert page["line"] == "About $53,141 of the marketing budgets, from 8 programs."
    assert page["head"] == ["Program", "Budget", "Companies reached", "Share"]
    assert page["rows"][0] == {"id": "website", "name": "Website", "budget": "$70,000", "reached": 3, "share": "$23,333"}
    assert page["rows"][-1] == {"id": "email_outreach", "name": "Email outreach", "budget": "$60,000", "reached": 118, "share": "$508"}
    words = " ".join([page["title"], page["line"], *page["notes"]]).lower()
    assert "it is an estimate by that rule" in words and "it is not what the company cost" in words and "does not show that a program caused a sale" in words
    for banned in ("forecast", "will ", "roi", "return on", "because of the program", "drove", "generated", "attribut", "worth"):
        assert banned not in words, banned
    # a company no program reached says so, and shows no table
    nobody = next(row["account_id"] for row in pipeline_rows(conn, review) if row["account_id"] not in spend.shares(conn, review))
    assert spend.company(conn, nobody, review) | {"notes": []} == {"title": spend.TITLE, "tag": "Estimate", "line": "", "head": spend.HEAD, "rows": [], "total": "", "notes": [], "empty": spend.EMPTY}


def test_only_the_written_rule_is_accepted(conn, monkeypatch):
    assert load_all()["marketing_measures"]["company_share"] == {"rule": "equal"} and spend.rule() == "equal"
    other = {"marketing_measures": {"company_share": {"rule": "by touches"}}}
    with pytest.raises(ValueError, match='the only rule written is "equal"'):
        spend.rule(other)
    monkeypatch.setattr(spend, "load_all", lambda: other)
    with pytest.raises(ValueError):
        spend.shares(conn, reviews(conn)[-1])


def test_the_partners_page_shows_each_figure_the_companys_page_shows(built, conn):
    review = reviews(conn)[-1]
    daniel = _signed_in("daniel")
    page = daniel.get("/api/partners").json()["spend"]
    mine = access.visible(access.find("daniel"), pipeline_rows(conn, review))
    assert page["title"] == "Marketing spend by company" and page["tag"] == "Estimate" and len(page["rows"]) == len(mine) == 30
    assert page["line"] == "About $277,005 of the $1,200,000 in marketing budgets is shared out to these 30 companies."
    assert page["head"] == ["Company", "Stage", "Programs", "Share"]
    assert page["rows"][0] == {"id": next(row["account_id"] for row in mine if row["account_name"] == "ABC Corp"), "name": "ABC Corp", "label": "Proposal", "programs": 8, "share": "$53,141", "stage_key": "proposal"}
    # only his own companies are named, the largest share first; each figure is the one on the company's page
    assert {row["id"] for row in page["rows"]} == {row["account_id"] for row in mine}
    shares = spend.shares(conn, review)
    assert [row["name"] for row in page["rows"]] == [row["account_name"] for row in sorted(mine, key=lambda row: (-(shares.get(row["account_id"]) or {"total": 0})["total"], row["account_name"]))]
    for row in page["rows"][:5]:
        proof = daniel.get(f"/api/accounts/{row['id']}/proof?review={review}").json()
        # the tab's place moved from 8 to 9 when the Deals tab (#54) came in before Facts; the Forecast stays last
        # (the leader's way may follow the eleven, the build specification 4.3)
        assert proof["tabs"][9] == "Marketing spend" and "Forecast" not in proof["tabs"] and proof["spend"]["total"] == row["share"] and len(proof["spend"]["rows"]) == row["programs"]
    assert "does not show that a program caused a sale" in page["notes"][0]
    # the sheet to take to the meeting carries the same table
    sheet = daniel.get("/api/partners/sheet").text
    assert "## Marketing spend by company (estimate)" in sheet and page["line"] in sheet and page["notes"][0] in sheet
    assert any([cell.strip() for cell in line.strip("|").split("|")] == ["ABC Corp", "Proposal", "8", "$53,141"] for line in sheet.splitlines())
    # management sees every company; the shares of everyone are the whole of the budgets
    made = partners.build(conn, reviews(conn), review, access.find("anne"), {}, partners.DEFAULT_PERIOD)
    assert made["spend"]["line"] == "About $1,200,000 of the $1,200,000 in marketing budgets is shared out to these 123 companies."
