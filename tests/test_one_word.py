"""One word for one thing (the tester's week of November 28, 2026, finding 8). What a company needs is said in Today's
word (Act, Push, Verify, Revive, Hold; config/today.yaml) on Today, on the company's page, on the call sheet and in
Write back's result. The rules' own label (Act now, Find out, Reduce spend) stays in Background and proof, named as
the rules' label, and on Overview for management."""

from __future__ import annotations

import html
import re
import warnings

import pytest

from dashboard import access, write_back
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
RULES_WORDS = ("Act now", "Find out", "Reduce spend", "Nurture")


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _need_on_the_page(client, account_id: str) -> str:
    return next(chip["text"] for chip in client.get(f"/api/accounts/{account_id}").json()["chips"] if chip.get("kind"))


def _state_on_the_sheet(client, account_id: str) -> list[str]:
    sheet = client.get(f"/api/accounts/{account_id}/call-sheet").text
    return html.unescape(re.search(r'<p class="state">(.*?)</p>', sheet, re.S).group(1)).split(" · ")


def test_what_a_company_needs_reads_the_same_on_today_its_page_the_call_sheet_and_write_back(daniel):
    assert daniel.post("/api/monday/package", json={"name": "2026-11-16 Week 1.xlsx"}, headers=FROM_THE_PAGE).status_code == 200
    today = daniel.get("/api/monday").json()
    week = today["weeks"][-1]
    headings = today["headings"]
    assert week["companies"], "Today lists no company"
    seen = set()
    for company in week["companies"]:
        word = headings[company["kind"]]  # the heading the company is under on Today
        seen.add(word)
        chips = [chip["text"] for chip in company["chips"]]
        # Today's side panel: the heading's own word, and none of the rules' labels
        assert word in chips and not set(chips) & set(RULES_WORDS), (company["name"], chips)
        if len([1 for other in week["companies"] if headings[other["kind"]] == word and other["id"] <= company["id"]]) > 2:
            continue  # two companies under each heading are opened: the pages are slow to build
        assert _need_on_the_page(daniel, company["id"]) == word, company["name"]
        state = _state_on_the_sheet(daniel, company["id"])
        assert state[-1] == word and not set(state) & set(RULES_WORDS), (company["name"], state)
    assert {"Act", "Verify", "Hold"} <= seen

    # Write back's result: the demo's step 2. The label on the page goes from Verify to Revive, and the result says so.
    hv = next(company["id"] for company in week["companies"] if company["name"] == "Hart & Voss Logistics")
    page = daniel.get(f"/api/accounts/{hv}").json()
    assert _need_on_the_page(daniel, hv) == "Verify"
    saved = daniel.post(f"/api/accounts/{hv}/notes", json={"text": "Chased the risk partner. Conflict check cleared.", "day": page["write"]["form"]["day"], "outcome": "No outcome to add", "review": page["review"]}, headers=FROM_THE_PAGE)
    written = saved.json()["written"]
    lines = [f"{item['what']}: {item['text']}" for item in written["items"]]
    assert "Needs: was Verify, now Revive." in lines
    assert not [line for line in lines if any(word in line for word in RULES_WORDS)], lines
    assert written["count"] == "4 of 7 answers changed. The written rules decided each one."
    assert _need_on_the_page(daniel, hv) == "Revive" and _state_on_the_sheet(daniel, hv)[-1] == "Revive"
    after = next(company for company in daniel.get("/api/monday").json()["weeks"][-1]["companies"] if company["id"] == hv)
    assert "Revive" in [chip["text"] for chip in after["chips"]]


def test_a_rules_label_that_changes_under_the_same_word_is_named_as_the_rules_label():
    # Nurture and Reduce spend are both "Hold" on Today for a company that is not stalled: the word did not change,
    # the rules' answer did, so the line says which answer it is (the words of Background and proof) and counts it.
    before = {"needs": "Hold", "attention": "Nurture", "label": "Qualified"}
    after = {"needs": "Hold", "attention": "Reduce spend", "label": "Lost"}
    items = {item["what"]: item for item in write_back.changes(before, after)}
    assert "Needs" not in items and items["The rules' attention label"] == {"what": "The rules' attention label", "was": "Nurture", "now": "Reduce spend", "changed": True}
    same = {item["what"]: item for item in write_back.changes(before, before)}
    assert same["Needs"] == {"what": "Needs", "was": "Hold", "now": "Hold", "changed": False}


def test_a_date_inside_a_sentence_of_the_history_reads_as_every_other_date(built):
    """Full history wrote "A meeting with a decision maker was held on 2026-11-24." beside "November 24, 2026"; Deals
    and Facts write the date in words. One way everywhere a person reads a date (the tester's finding 22)."""
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    abc = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    iso = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    for tab, part in (("history", "history"), ("time_line", "time_line")):
        proof = client.get(f"/api/accounts/{abc}/proof?tab={tab}").json()
        said = [event["summary"] for event in proof[part]["events"]]
        assert len(said) > 10 and not [text for text in said if iso.search(text)], tab
        assert "Calder Hollis sent a proposal on June 1, 2026." in said, tab


def test_a_stage_and_a_trend_that_share_a_word_read_as_two_things(daniel):
    """Hart & Voss Logistics after Week 1 read "Stalled · Stalled": the stage and the trend, told apart only by a small
    drawing (the tester's finding 12). The trend then carries its name; every other trend keeps its bare word."""
    from dashboard.views.words import trend_words

    assert trend_words({"label": "Stalled", "trend": "Stalled"}) == "Trend: stalled"
    assert trend_words({"label": "Proposal", "trend": "Progressing"}) == "Progressing" and trend_words({"label": "Target", "trend": None}) == ""
    assert daniel.post("/api/monday/package", json={"name": "2026-11-16 Week 1.xlsx"}, headers=FROM_THE_PAGE).status_code == 200
    week = daniel.get("/api/monday").json()["weeks"][-1]
    hv = next(company for company in week["companies"] if company["name"] == "Hart & Voss Logistics")
    on_the_page = [chip["text"] for chip in daniel.get(f"/api/accounts/{hv['id']}").json()["chips"]]
    for labels in (on_the_page, [chip["text"] for chip in hv["chips"]], _state_on_the_sheet(daniel, hv["id"])):
        assert labels[:2] == ["Stalled", "Trend: stalled"] and labels.count("Stalled") == 1, labels
    abc = next(company for company in week["companies"] if company["name"] == "ABC Corp")
    assert [chip["text"] for chip in abc["chips"]][:2] == ["Proposal", "Progressing"] == _state_on_the_sheet(daniel, abc["id"])[:2]


def test_a_statement_of_what_is_not_on_the_file_is_not_a_question_to_confirm(built):
    """ "Reporting lines inside this company are not on the file. They are not estimated." was listed among the
    questions to confirm, with a tick box on the call sheet (the tester's finding 23). The page and the handover
    sheet list the sentences that ask; the statement is sent apart, once, under its own small heading."""
    from dashboard.views.words import asked

    stated = "Reporting lines inside this company are not on the file. They are not estimated."
    assert asked(["Who else is in the process?", stated, "Has the conflict check been cleared? This check applies once a proposal is near."]) == (
        ["Who else is in the process?", "Has the conflict check been cleared? This check applies once a proposal is near."],
        [stated],
    )
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    abc = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    questions = client.get(f"/api/accounts/{abc}").json()["questions"]
    listed = questions["shown"] + questions["more"]
    assert "Who else is in the process?" in listed and all("?" in question for question in listed)
    assert (questions["also_title"], questions["also"]) == ("Also not known", [stated])
    sheet = client.get(f"/api/accounts/{abc}/call-sheet").text
    assert html.unescape(sheet).count(stated) == 1 and stated not in html.unescape(re.search(r'<ul class="ask">(.*?)</ul>', sheet, re.S).group(1))
