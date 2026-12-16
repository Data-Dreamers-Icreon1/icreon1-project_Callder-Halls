"""Marketing through the service (dashboard/views/marketing.py): who may read it, the same numbers and words as the
Streamlit page on each of the four review dates (the two held side by side, as tests/test_views_monday.py does), the
companies a program touched against the measures' own counts, and the association sentence said once. No network."""

from __future__ import annotations

import html
import json
import re
import warnings

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.text import COPY
from dashboard import access, book, ui
from dashboard.queries import marketing_measures, program_touches
from dashboard.views import marketing as marketing_view
from server import app as service
from server import site

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
NOT_A_CAUSE = "They do not show that a program caused a sale."
TILE = re.compile(
    r'<div class="ch-tile"><p class="label"><span>(?P<label>.*?)</span><span class="ch-tag">(?P<kind>.*?)</span></p>'
    r'(?:<p class="big">(?P<big>.*?)</p>)?<p class="value">(?P<value>.*?)</p>(?:<p class="detail" title="[^"]*">(?P<detail>.*?)</p>)?</div>',
    re.S,
)


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _review_dates() -> list[str]:
    return list(load_all()["scenario"]["review_dates"])


def _tiles(block: str) -> list[dict]:
    """The tiles of one block of the Streamlit page, read back as the view's fields."""
    return [
        {"label": html.unescape(found["label"]), "kind": html.unescape(found["kind"]), "big": html.unescape(found["big"] or ""), "value": html.unescape(found["value"]), "detail": html.unescape(found["detail"] or "")}
        for found in TILE.finditer(block)
    ]


def _without_key(tiles: list[dict]) -> list[dict]:
    # key and kind_key are for the React page to draw by; the Streamlit page shows the words
    return [{name: value for name, value in item.items() if name not in ("key", "kind_key")} for item in tiles]


def test_the_marketing_leader_and_management_read_it_and_the_others_do_not(built):
    for user_id in ("hannah", "anne"):
        client = _signed_in(user_id)
        page = client.get("/api/marketing")
        assert page.status_code == 200 and page.json()["title"] == "Marketing on November 11, 2026", user_id
        assert client.get("/api/marketing/programs/webinars").status_code == 200, user_id
    for user_id in ("daniel", "sam"):
        client = _signed_in(user_id)
        for address in ("/api/marketing", "/api/marketing/programs/webinars"):
            refused = client.get(address)
            assert refused.status_code == 403 and refused.json() == {"problem": "Marketing is not one of your pages."}, (user_id, address)
    nobody = TestClient(service.create_app(), base_url=HOME)
    assert nobody.get("/api/marketing").json() == {"problem": "Sign in first."}

    # Hannah lands on Marketing: it is her only page, and the built pages draw it instead of the "not yet" page
    session = _signed_in("hannah").get("/api/session").json()
    assert session["pages"] == [{"name": "Marketing", "slug": "marketing", "not_yet": None}]
    assert nobody.get("/marketing").text == site.INDEX.read_text(encoding="utf-8")
    script = "".join(path.read_text(encoding="utf-8") for path in site.ASSETS.glob("*.js"))
    assert "/api/marketing" in script and "/api/marketing/programs/" in script
    # a program that is not on the list, and a review date that is not one of the list's
    hannah = _signed_in("hannah")
    assert hannah.get("/api/marketing/programs/not-a-program").json() == {"problem": "That program is not on this page."}
    assert hannah.get("/api/marketing?review=1999-01-01").json()["review"] == "2026-11-11"


def test_the_page_says_it_counts_the_whole_practice(built):
    """Marketing counts every company on the target list (120, four leaders' 30 each), while an account leader's own
    pages show 30: the page says whose companies it counts, once, under its name (the owner, November 30, 2026)."""
    page = _signed_in("anne").get("/api/marketing").json()
    assert page["scope"] == "The whole practice: 120 target companies of 4 account leaders. An account leader's own pages show only their own."


def test_every_number_and_word_is_the_streamlit_pages_on_each_review_date(built, app_as):
    """Held side by side, date by date: the tiles, the 30-day and 330-day counts, the program table, the evidence of
    each program, the credit rules' sentence and the companies the first program touched in the last 330 days."""
    client = _signed_in("hannah")
    at = app_as("hannah")
    conn = connect(book.current_db())
    try:
        for review in _review_dates():
            page = client.get(f"/api/marketing?review={review}").json()
            at.sidebar.selectbox[0].set_value(review).run()
            assert not at.exception, review
            blocks = [html.unescape(row.value) for row in at.main.markdown]
            assert page["title"] == f"Marketing on {ui.long_date(review)}" and page["review"] == review
            assert page["title"] in [row.value for row in at.main.subheader]
            # the tiles: the firm's, then the 30-day and the 330-day columns, each tile the same on both pages
            drawn = [_tiles(block) for block in blocks if 'class="ch-tiles"' in block]
            measures = page["measures"]
            assert drawn == [_without_key(measures["tiles"]), *[_without_key(window["tiles"]) for window in measures["windows"]]], review
            assert [window["title"] for window in measures["windows"]] == ["30 days", "330 days"]
            # and each tile is the rules' own measure, read from the database without the view
            rows = marketing_measures(conn, review)
            firm = [row for row in rows if row["scope"] == "firm" and row["window_days"] is None]
            assert [(item["key"], item["value"], item["kind"]) for item in measures["tiles"]] == [(row["measure_key"], row["value_text"], row["kind"]) for row in firm]
            for window in measures["windows"]:
                counted = [row for row in rows if row["scope"] == "firm" and row["window_days"] == window["days"]]
                assert [(item["key"], item["value"]) for item in window["tiles"]] == [(row["measure_key"], row["value_text"]) for row in counted]
                assert [item["big"] for item in window["tiles"]] == [f"{int(row['value_num']):,}" for row in counted]
            for item, row in zip(measures["tiles"], firm, strict=True):
                if row["measure_key"] in marketing_view.MONEY and row["value_num"] is not None:
                    assert item["big"] == f"${int(row['value_num']):,}"
            # the program table: the same rows, cell by cell, the largest budget first
            programs = page["programs"]
            table = at.dataframe[0].value
            assert list(table.columns) == [item["name"] for item in programs["head"]]
            shown = [[row["Program"], row["Budget"], row["Verdict"], int(row["30 days"]), int(row["330 days"]), row["Cost per lead"], row["Cost per signed company"]] for row in table.to_dict("records")]
            assert shown == [[row["name"], row["budget"], row["verdict"], row["d30"], row["d330"], row["cost"], row["signed"]] for row in programs["rows"]], review
            budgets = [int(row["budget"].strip("$").replace(",", "")) for row in programs["rows"]]
            assert budgets == sorted(budgets, reverse=True)
            for row in programs["rows"]:
                for days, cell in ((30, row["d30"]), (330, row["d330"])):
                    expected = next(item["value_num"] for item in rows if item["scope"] == row["id"] and item["measure_key"] == "companies_touched" and item["window_days"] == days)
                    assert cell == int(expected), (review, row["name"], days)
            # what each program is associated with: the same lines, folded; the credit rules' sentence, with no rule code
            folded = next(expander for expander in at.main.expander if expander.label == programs["evidence_title"])
            said = [html.unescape(row.value) for row in folded.markdown]
            expected = []
            for item in programs["evidence"]:
                expected += [f"<strong>{item['name']}</strong> · {item['budget']} · {item['level']} · <strong>{item['verdict']}</strong>", item["text"]]
            assert said == expected, review
            captions = [html.unescape(row.value) for row in at.main.caption]
            assert programs["credit"] in captions and "(CREDIT)" not in programs["credit"] and programs["credit"]
            # the companies the first program touched in the last 330 days: what Streamlit opens with
            first = programs["choices"][0]
            assert [item["name"] for item in programs["choices"]] == sorted(item["name"] for item in programs["choices"])
            box = client.get(f"/api/marketing/programs/{first['id']}?review={review}").json()
            period = next(item for item in box["periods"] if item["key"] == box["period"] == "330")
            if period["rows"]:
                streamlit = at.dataframe[1].value
                assert list(streamlit.columns) == box["head"]
                assert [list(row.values()) for row in streamlit.to_dict("records")] == [[row["name"], row["stage"], row["first"], row["last"], row["touches"]] for row in period["rows"]]
            else:
                assert len(at.dataframe) == 1 and period["empty"] in [row.value for row in at.main.info]
            assert period["said"] in captions
            # the association sentence: once on each page
            assert json.dumps(page).count(NOT_A_CAUSE) == 1 and page["association"] == COPY["association"], review
            assert sum(text.count(NOT_A_CAUSE) for text in blocks + captions) == 1, review
    finally:
        conn.close()


def test_choosing_a_program_and_a_period_shows_what_streamlit_shows(built, app_as):
    """The Streamlit page's two boxes, Program and When, against the period buttons in the React box."""
    client = _signed_in("hannah")
    at = app_as("hannah")
    for name, program_id, label in (("Research reports", "research_reports", "Since the launch"), ("Email outreach", "email_outreach", "Last 30 days")):
        next(box for box in at.main.selectbox if box.label == "Program").set_value(name).run()
        next(box for box in at.main.selectbox if box.label == marketing_view.PERIODS_LABEL).set_value(label).run()
        box = client.get(f"/api/marketing/programs/{program_id}").json()
        assert box["title"] == name and [item["label"] for item in box["periods"]] == ["Last 30 days", "Last 330 days", "Since the launch"]
        period = next(item for item in box["periods"] if item["label"] == label)
        assert period["rows"], (name, label)
        streamlit = at.dataframe[1].value
        assert [list(row.values()) for row in streamlit.to_dict("records")] == [[row["name"], row["stage"], row["first"], row["last"], row["touches"]] for row in period["rows"]]
        count = len(period["rows"])
        assert period["said"] == f"{count} {'company' if count == 1 else 'companies'}. {marketing_view.TOUCH_IS}"
        assert period["said"] in [html.unescape(row.value) for row in at.main.caption]


def test_the_touched_lists_match_the_companies_touched_on_every_date(built):
    """Each program's list in the last 30 and 330 days has as many companies as the measure companies_touched counts,
    and since the launch it is queries.program_touches with no window: the same companies, latest touch first."""
    client = _signed_in("anne")
    conn = connect(book.current_db())
    try:
        for review in _review_dates():
            rows = marketing_measures(conn, review)
            page = client.get(f"/api/marketing?review={review}").json()
            for choice in page["programs"]["choices"]:
                box = client.get(f"/api/marketing/programs/{choice['id']}?review={review}").json()
                assert json.dumps(box).count(NOT_A_CAUSE) == 0
                periods = {item["key"]: item for item in box["periods"]}
                for key, days in (("30", 30), ("330", 330)):
                    counted = next(item["value_num"] for item in rows if item["scope"] == choice["id"] and item["measure_key"] == "companies_touched" and item["window_days"] == days)
                    assert len(periods[key]["rows"]) == int(counted), (review, choice["name"], days)
                for key, days in (("30", 30), ("330", 330), ("launch", None)):
                    found = program_touches(conn, choice["id"], review, days)
                    assert [(row["name"], row["touches"], row["first"], row["last"]) for row in periods[key]["rows"]] == [
                        (row["account_name"], row["touches"], ui.short_date(row["first_touch"]), ui.short_date(row["last_touch"])) for row in found
                    ]
                    assert bool(periods[key]["empty"]) == (not found)
                    if not found:
                        assert periods[key]["empty"] == f"{choice['name']} touched no company in this period."
    finally:
        conn.close()


def test_look_b_each_tile_and_each_verdict_has_its_key(built):
    """Look B (November 30): Known, Inferred or Unknown as a key beside the word, each verdict with its key, and each
    touched company with its stage's key. The words stay; a colour is never alone (rule 29)."""
    client = _signed_in("anne")
    for review in _review_dates():
        page = client.get(f"/api/marketing?review={review}").json()
        assert page["review_short"].endswith(review[:4])
        tiles = [*page["measures"]["tiles"], *[tile for window in page["measures"]["windows"] for tile in window["tiles"]]]
        assert tiles and all(tile["kind_key"] == tile["kind"].lower() and tile["kind_key"] in ("known", "inferred", "unknown") for tile in tiles)
        rows = page["programs"]["rows"]
        assert all(row["verdict_kind"] in ("increase", "continue", "reduce", "stop", "insufficient") for row in [*rows, *page["programs"]["evidence"]])
        assert {row["id"]: row["verdict_kind"] for row in rows} == {row["id"]: row["verdict_kind"] for row in page["programs"]["evidence"]}
    box = client.get(f"/api/marketing/programs/{rows[0]['id']}").json()
    touched = [row for period in box["periods"] for row in period["rows"]]
    assert touched and all(bool(row["stage_key"]) == bool(row["stage"]) for row in touched)
