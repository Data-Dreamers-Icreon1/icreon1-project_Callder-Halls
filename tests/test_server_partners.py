"""For the partners through the service: the same counts and sentences as dashboard/partners.py builds for the
Streamlit page, the boxes behind each count, and the sheet to download. No network."""

from __future__ import annotations

import warnings

from calder_abm.db import connect
from dashboard import access, book, partners
from dashboard.queries import reviews
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def test_the_partner_page_repeats_the_counts_the_builder_made(built):
    client = _signed_in("daniel")
    page = client.get("/api/partners").json()
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        made = partners.build(conn, dates, dates[-1], access.find("daniel"), {}, partners.DEFAULT_PERIOD)
    finally:
        conn.close()
    assert page["title"] == "For the partners" and page["period"] == partners.DEFAULT_PERIOD
    assert (page["head"]["headline"], page["head"]["more"], page["head"]["aside"]) == (made["headline"], made["more"], made["aside"])
    # the headline's companies as squares, the same counts as the headline (the build specification, section 4.4)
    assert page["head"]["squares"] == {"signed": 4, "yes": 0, "other": 26, "legend": ["signed", "said yes, not yet signed", "the other companies"]}
    assert made["headline"].startswith("4 of your 30 companies are signed.") and made["more"].startswith("0 more have said yes")
    assert (page["period_label"], page["date_label"]) == ("Period", "Review date")
    whole = _signed_in("anne").get("/api/partners").json()["head"]["squares"]
    assert (whole["signed"], whole["yes"], whole["signed"] + whole["yes"] + whole["other"]) == (21, 8, 123)
    assert page["period_note"] == made["period"]["note"] and [row["n"] for row in page["stages"]] == [row["n"] for row in made["stages"]]
    # each stage's bar, of the largest count (P2): Identified — interested has 7, the most
    most = max(row["n"] for row in page["stages"])
    assert [row["share"] for row in page["stages"]] == [round(100 * row["n"] / most) for row in page["stages"]] and max(row["share"] for row in page["stages"]) == 100
    assert [row["change"] for row in page["stages"]] == [partners.change_words(row["change"]) for row in made["stages"]]
    # each count opens to its companies: as many as the count says
    for box in page["stage_boxes"]:
        row = next(item for item in page["stages"] if item["stage"] == box["stage"])
        assert len(box["items"]) == row["n"] and box["title"].startswith(f"{row['label']}: {row['n']} ")
    forward = page["changed"][0]
    assert [f"{item['name']} {item['text']}" for item in forward["shown"] + forward["more"]] == [f"{item['name']} {item['text']}" for item in made["forward"]]
    # the programs: the whole practice's counts, never another leader's companies by name
    assert page["programs"]["title"] == made["programs_title"] and page["programs"]["note"].startswith("These figures are associations.")
    first = page["programs"]["rows"][0]
    box = client.get(f"/api/partners/programs/{first['id']}").json()
    assert box["title"] == first["name"] and "it is not a sale" in box["said"] and box["said"].endswith("of them are yours.") or box["said"].endswith("of them is yours.")
    mine = {item["id"] for item in client.get("/api/accounts").json()["companies"]}
    assert {item["id"] for item in box["items"]} <= mine
    assert client.get("/api/partners/programs/not-a-program").status_code == 404
    # the periods move with the review date; a period that does not exist opens the default one
    assert client.get("/api/partners?period=12").json()["period_note"].startswith("Counted from November 11, 2025")
    assert client.get("/api/partners?period=forever").json()["period"] == partners.DEFAULT_PERIOD


def test_the_sheet_is_the_same_words_to_take_to_the_meeting(built):
    client = _signed_in("daniel")
    page = client.get("/api/partners").json()
    sheet = client.get("/api/partners/sheet")
    assert sheet.status_code == 200 and sheet.headers["content-type"].startswith("text/markdown") and sheet.headers["content-disposition"].startswith("attachment;")
    assert page["head"]["headline"] in sheet.text and page["period_note"] in sheet.text


def test_only_the_roles_with_the_page_see_it(built):
    for user_id in ("hannah", "sam"):
        refused = _signed_in(user_id).get("/api/partners")
        assert refused.status_code == 403 and refused.json() == {"problem": "For the partners is not one of your pages."}
    whole = _signed_in("anne").get("/api/partners").json()
    assert whole["head"]["label"] == "As of November 11, 2026 · Every company on the list" and "your" not in whole["head"]["headline"]


def test_look_b_the_headline_as_figures_and_a_key_for_each_stage_and_verdict(built):
    """Look B (November 30): the headline's counts as figures with a short label (the squares' own counts), each stage
    with its key and which way its count went, each line under "What else changed" with the two stages of its own
    sentence, and each program's verdict with its key. Counts only, the ones the page already says (rule 27): no
    word of forecast and nothing worked out."""
    import json

    from calder_abm.config_loader import load_all

    for user_id in ("daniel", "anne"):
        client = _signed_in(user_id)
        for period in ("6", "12", "launch"):
            page = client.get(f"/api/partners?period={period}").json()
            squares = page["head"]["squares"]
            assert page["labels"] == {"before": "The review date before", "after": "The review date after"}
            signed, yes = page["head"]["figures"]
            assert signed == {"key": "signed", "n": squares["signed"], "short": "signed", "of": squares["signed"] + squares["yes"] + squares["other"]}
            assert yes == {"key": "yes", "n": squares["yes"], "short": "said yes"} and page["review_short"] == "Nov 11, 2026"
            assert str(signed["n"]) in page["head"]["headline"] or signed["n"] == 0
            for stage in page["stages"]:
                assert stage["stage_key"] and stage["change_kind"] == ("up" if stage["change"].startswith("+") else "down" if stage["change"].startswith("-") else "same")
            for box in page["stage_boxes"]:
                assert box["button"] == f"{box['short']} · {box['n']}" and box["n"] == len(box["items"]) and box["stage_key"]
                assert all(item["text"].endswith(f"Next step: {item['step']}") for item in box["items"])
            lines = [*page["signed"]["shown"], *page["signed"]["more"], *[item for group in page["changed"] for item in (*group["shown"], *group["more"])]]
            for line in lines:
                move = line["move"]
                assert move["to"] and move["to_key"] and bool(move["from"]) == bool(move["from_key"]) and move["from"] != move["to"]
                # the sentence names the stage the company is at now, or says what happened to it there
                assert move["to"] in line["text"] or any(word in line["text"] for word in ("signed", "lost", "quiet")), line
            if page["programs"]:
                assert {row["verdict_kind"] for row in page["programs"]["rows"]} <= {"increase", "continue", "reduce", "stop", "insufficient"}
                assert all(row["verdict_kind"] for row in page["programs"]["rows"])
            if page["spend"]:
                assert all(row["stage_key"] for row in page["spend"]["rows"])
            text = json.dumps(page).lower()
            assert "forecast" not in text and "chance" not in text and "pulse" not in text
    # every verdict the rules may write has a key
    from dashboard.views import deck

    assert all(deck.verdict_kind(verdict) for verdict in load_all()["budget_rules"]["verdicts"])
