"""Find a company through the service (GET /api/find; dashboard/views/find.py): the companies the person may open on
the review date whose name holds the letters typed, at most eight, in the Pipeline's order, each with what it needs in
Today's word. Another leader's company is never named (RULES.md rules 13 and 31; the build specification, 4.5).
No network: the test client talks to the service in this process."""

from __future__ import annotations

import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book
from dashboard.views import find
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
LAST = "2026-11-11"


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _names(owner: str | None = None, others: bool = False) -> list[str]:
    conn = connect(book.current_db())
    try:
        rows = [dict(row) for row in conn.execute("SELECT account_name, coalesce(owner, '') AS owner FROM accounts")]
    finally:
        conn.close()
    return [row["account_name"] for row in rows if (row["owner"] != owner if others else row["owner"] == owner)]


def test_the_letters_find_the_persons_own_companies_in_the_pipelines_order(built):
    daniel = _signed_in("daniel")
    found = daniel.get("/api/find?q=glen").json()
    assert [item["name"] for item in found["matches"]] == ["Golden Glen Clinics", "South Glen Clinics", "Silver Glen Clinics", "Blue Glen Clinics", "Red Glen Clinics", "Oak Glen Clinics"]
    assert found["matches"][0] == {
        "id": "ACC-077",
        "name": "Golden Glen Clinics",
        "need": {"kind": "find", "word": "Verify"},
        "line": "Proposal · Follow up on the proposal.",
        # the line's two parts apart, with the stage's key (look B, November 30)
        "stage": "Proposal",
        "stage_key": "proposal",
        "step": "Follow up on the proposal.",
        "href": f"/account/ACC-077?review={LAST}",
    }
    assert (found["foot"], found["none"], found["review"]) == ("6 of your 30 companies.", "No company of yours has these letters in its name.", LAST)
    # the Pipeline's order and its companies: the same lines its own search gives
    assert [item["id"] for item in found["matches"]] == [row["id"] for row in daniel.get("/api/pipeline?q=glen").json()["rows"]]
    # the need is Today's word for the company, as the Pipeline's Needs column says it
    needs = {row["id"]: row["cells"]["Needs"] for row in daniel.get("/api/pipeline").json()["rows"]}
    assert all(item["need"]["word"] == needs[item["id"]] for item in daniel.get("/api/find?q=e").json()["matches"])
    # letters are letters: case and spaces do not matter
    assert daniel.get("/api/find", params={"q": "  GLEN "}).json()["matches"] == found["matches"]
    # at most eight, and the foot says how many hold the letters
    many = daniel.get("/api/find?q=e").json()
    assert len(many["matches"]) == find.MOST == 8 and many["foot"].endswith("of your 30 companies. The first 8 are shown, most attention points first.")
    # no letters: the first eight in the Pipeline's order
    first = daniel.get("/api/find").json()
    assert [item["id"] for item in first["matches"]] == [row["id"] for row in daniel.get("/api/pipeline").json()["rows"]][:8]
    assert first["foot"] == "The first 8 of your 30 companies, most attention points first." and first["matches"][0]["name"] == "ABC Corp"
    # nothing holds these letters: no match, and the page says Python's sentence
    nothing = daniel.get("/api/find?q=zzz").json()
    assert nothing["matches"] == [] and nothing["foot"] == "0 of your 30 companies."
    # an earlier review date is that date's list and words
    earlier = daniel.get(f"/api/find?q=glen&review=2025-05-12").json()
    assert earlier["review"] == "2025-05-12" and all(item["href"].endswith("?review=2025-05-12") for item in earlier["matches"])


def test_another_leaders_company_is_never_named(built):
    """Every company on the list that is not Daniel's, asked for by its whole name and by its first word: Daniel is
    told only of his own companies, and a name that is only another leader's gives nothing."""
    daniel = _signed_in("daniel")
    his = set(_names("Daniel Reyes"))
    others = _names("Daniel Reyes", others=True)
    assert len(his) == 30 and len(others) == 93
    for name in others:
        for asked in (name, name.split()[0]):
            answer = daniel.get("/api/find", params={"q": asked}).json()
            named = {item["name"] for item in answer["matches"]}
            assert named <= his and name not in named, asked
            assert name not in answer["foot"] and name not in answer["none"], asked


def test_management_finds_every_company_and_the_roles_without_companies_find_none(built):
    anne = _signed_in("anne")
    found = anne.get("/api/find?q=glen").json()
    assert found["none"] == "No company on the list has these letters in its name." and found["foot"].endswith("of the 123 companies on the list.")
    assert {item["name"] for item in found["matches"]} >= {"Golden Glen Clinics"}
    for user_id in ("hannah", "sam"):
        refused = _signed_in(user_id).get("/api/find?q=glen")
        assert refused.status_code == 403 and refused.json() == {"problem": "Your role does not open companies one by one."}, user_id
    signed_out = TestClient(service.create_app(), base_url=HOME).get("/api/find?q=glen")
    assert signed_out.status_code == 401 and signed_out.json() == {"problem": service.SIGN_IN_FIRST}


@pytest.fixture
def cover(monkeypatch):
    """Maya covers Daniel over the demonstration's last review date (the settings in memory; the file is not touched)."""
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-01", "to": "2026-11-14", "reason": "holiday"}])


def test_a_colleague_who_covers_finds_the_covered_companies_with_their_owner(built, cover):
    maya = _signed_in("maya")
    found = maya.get("/api/find?q=glen").json()
    assert "Golden Glen Clinics (Daniel Reyes)" in {item["name"] for item in found["matches"]}
    assert found["foot"].endswith("of the 60 companies you look after.")
    # outside the cover's dates, Daniel's companies are not hers to find
    earlier = maya.get("/api/find?q=glen&review=2026-05-12").json()
    assert not [item for item in earlier["matches"] if "(Daniel Reyes)" in item["name"]] and earlier["foot"].endswith("of your 30 companies.")


def test_a_match_says_its_stage_and_its_step_apart_with_the_stages_key(built):
    """Look B draws a mark for the stage and one for the need beside each name: the line's two parts come apart, with
    the stage's key. The line itself is still sent, and says the same."""
    found = _signed_in("daniel").get("/api/find").json()
    assert found["matches"]
    for match in found["matches"]:
        assert match["line"] == f"{match['stage']} · {match['step']}" and match["stage_key"] and match["need"]["kind"] in ("act", "push", "find", "last_call", "rest")
    abc = next(match for match in found["matches"] if match["name"] == "ABC Corp")
    assert (abc["stage"], abc["stage_key"]) == ("Proposal", "proposal")
