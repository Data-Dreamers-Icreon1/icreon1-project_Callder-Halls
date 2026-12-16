"""The handover sheet: every open company of one account leader on one page, for the colleague who covers while they
are away. It holds only what Today and each company's page show, in the Today page's order. No AI, no score, no
rule code, no judgement; text from a file stays text. No network: the test client talks to the service in this
process."""

from __future__ import annotations

import html
import re
import warnings

import pytest

from dashboard import access, handover, queries
from dashboard.views import account, monday, proof
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

LAST = "2026-11-11"
HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
ADDRESS = "/api/monday/handover"
WEEK_1 = "2026-11-16 Week 1.xlsx"
CLOSED = ("Signed Agreement", "Lost")


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(sheet: dict) -> list[str]:
    return [item["id"] for group in sheet["groups"] for item in group["companies"]]


def _text(page: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", "", page, flags=re.DOTALL)))


def _names(page: str) -> list[str]:
    return [html.unescape(name) for name in re.findall(r"<h3>(.*?)</h3>", page)]


def _today_order(conn, user: dict, review: str) -> list[str]:
    """The Today page as it is drawn: the cards under Act, Push, Verify and Revive, then the Hold list, open companies only."""
    week = monday.week(conn, queries.reviews(conn), review, user)
    stage = {row["account_id"]: row["stage"] for row in queries.pipeline_rows(conn, review)}
    drawn = [company_id for section in week["sections"] for company_id in section["ids"]]
    drawn += [item["id"] for group in (week["hold"] or {}).get("groups", []) for item in group["companies"]]
    return [company_id for company_id in drawn if stage[company_id] not in CLOSED]


def test_the_sheet_holds_his_open_companies_and_no_one_elses(messy):
    daniel = access.find("daniel")
    sheet = handover.content(messy, daniel, LAST)
    rows = {row["account_id"]: row for row in queries.pipeline_rows(messy, LAST)}
    his = {key for key, row in rows.items() if row["owner"] == "Daniel Reyes"}
    open_ones = {key for key in his if rows[key]["stage"] not in CLOSED}
    assert len(his) == 30 and len(open_ones) == 21
    assert set(_ids(sheet)) == open_ones and len(_ids(sheet)) == 21
    # the top: whose companies, the review date, how many, and the line about the record
    assert (sheet["leader"], sheet["review_words"], sheet["count"]) == ("Daniel Reyes", "November 11, 2026", 21)
    assert sheet["state"] == "21 open companies, in the order of the Today page: 1 to act, 5 to verify, 3 to revive, 12 to hold."
    assert sheet["left_out"] == "9 companies that are Signed or Closed lost are not on this sheet."
    assert sheet["on_record"] == "Everything here is on the record; open each company in the tool for the proof."
    page = handover.build(messy, daniel, LAST)
    assert "<h1>Daniel Reyes</h1>" in page and "As of <b>November 11, 2026</b>" in page and handover.ON_RECORD in _text(page)
    assert set(_names(page)) == {rows[key]["account_name"] for key in open_ones}
    # another leader's sheet names none of his companies
    mayas = handover.content(messy, access.find("maya"), LAST)
    assert _ids(mayas) and not set(_ids(mayas)) & his and {rows[key]["owner"] for key in _ids(mayas)} == {"Maya Okafor"}


@pytest.mark.parametrize("user_id", ["daniel", "maya", "sofia", "tom"])
def test_the_order_is_the_today_pages_on_every_review_date(messy, user_id):
    user = access.find(user_id)
    headings = monday.words()["headings"]
    for review in queries.reviews(messy):
        sheet = handover.content(messy, user, review)
        assert _ids(sheet) == _today_order(messy, user, review), review
        # the headings are Today's own words, numbered as Today numbers them; Hold comes last and has no number
        week = monday.week(messy, queries.reviews(messy), review, user)
        stage = {row["account_id"]: row["stage"] for row in queries.pipeline_rows(messy, review)}
        expected = [f"{section['number']}. {section['heading']}" for section in week["sections"] if any(stage[key] not in CLOSED for key in section["ids"])]
        if any(stage[item["id"]] not in CLOSED for group in (week["hold"] or {}).get("groups", []) for item in group["companies"]):
            expected.append(headings["rest"])
        assert [group["heading"] for group in sheet["groups"]] == expected, review


def test_each_company_says_what_its_page_says(messy):
    daniel = access.find("daniel")
    sheet = handover.content(messy, daniel, LAST)
    first = sheet["groups"][0]
    assert (first["heading"], first["count"]) == ("1. Act", "1 company")
    assert first["line"] == monday.words()["lines"]["act"]
    abc = first["companies"][0]
    assert abc["name"] == "ABC Corp"
    page = account.page(messy, daniel, abc["id"], LAST, {})
    # the labels, the next step, who to call and why: the company's page, word for word
    assert abc["labels"] == [chip["text"] for chip in page["chips"] if chip["text"]]
    # what it needs in Today's word, as the company's page says it (the build specification, decision 23)
    assert abc["labels"][:4] == ["Proposal", "Progressing", "High confidence", "Act"]
    assert (abc["step"], abc["who"], abc["channel"], abc["why"]) == tuple(page["next"][key] for key in ("step", "who", "channel", "why"))
    assert abc["step"] == "Offer the General Counsel a walkthrough of the terms." and abc["who"] == "Jordan Hale, General Counsel"
    # at most three questions to confirm, the ones the page shows first
    assert abc["questions"] == page["questions"]["shown"] and len(abc["questions"]) <= 3
    for item in _ids(sheet):
        shown = next(company for group in sheet["groups"] for company in group["companies"] if company["id"] == item)
        assert len(shown["questions"]) <= 3 and len(shown["messages"]) <= 2
    # the decision makers of the page's Background and proof
    assert [person["name"] for person in abc["people"]] == [person["name"] for person in proof.people(messy, abc["id"], LAST)["deciders"]]
    assert "Jordan Hale" in [person["name"] for person in abc["people"]]
    # the last two messages the client wrote, newest first, each with how its words were read
    assert [message["when"] for message in abc["messages"]] == ["October 22, 2026 · The client wrote (Elena Voss, CFO)", "August 21, 2026 · The client wrote (Elena Voss, CFO)"]
    assert [message["tone"] for message in abc["messages"]] == ["Mixed", "Positive"]
    assert abc["note"] is None and abc["no_note"] == "No note was written here on this company."
    text = _text(handover.build(messy, daniel, LAST))
    assert "Our general counsel has concerns about the indemnity wording." in text and handover.TONE_CAVEAT in text
    # Hold is listed as Today lists it, under the step the rules chose
    hold = sheet["groups"][-1]
    assert hold["heading"] == "Hold" and hold["line"] == "12 companies need nothing this week."


def test_records_dated_after_the_last_review_date_are_said_as_on_the_company_page(messy, monkeypatch):
    daniel = access.find("daniel")
    monkeypatch.setattr(handover, "newer_records", lambda conn, account_id: 2)
    abc = handover.content(messy, daniel, LAST)["groups"][0]["companies"][0]
    assert abc["newer"] == "2 records are dated after November 11, 2026. They are not counted on this sheet."
    assert abc["newer"] in _text(handover.build(messy, daniel, LAST))
    # on an earlier review date the company's page does not say it, and neither does the sheet
    assert not [item for group in handover.content(messy, daniel, "2025-11-11")["groups"] for item in group["companies"] if item["newer"]]


def test_no_rule_code_no_score_no_model_and_no_judgement(messy):
    daniel = access.find("daniel")
    page = handover.build(messy, daniel, LAST)
    text = _text(page)
    for words in ("STG-", "UNK-", "CONF-", "ATT-", "INS-", "Inferred (", "Known (", "Draft", "attention points", "priority", "score", "probability", "forecast", "likely", "chance"):
        assert words not in text, words
    # no code a rule wrote on this date, as a word of its own
    codes = {row[0] for row in messy.execute("SELECT DISTINCT rule_id FROM statements WHERE review_date = ? AND rule_id <> ''", (LAST,))}
    codes |= {row[0] for row in messy.execute("SELECT DISTINCT action_id FROM recommendations WHERE review_date = ?", (LAST,))}
    assert "A5" in codes
    assert not [code for code in codes if code and re.search(rf"(?<![\w-]){re.escape(code)}(?![\w-])", text)]
    # no number of points: the page's own order is kept, and never said
    for row in queries.pipeline_rows(messy, LAST):
        if row["owner"] == "Daniel Reyes":
            assert f"{row['priority_score']} points" not in text
    # the only script is the Print button's one line; nothing is loaded from anywhere
    assert "<script" not in page and "http" not in page and page.count("onclick=") == 1
    assert "It was put together by written rules, not by AI, and it decides nothing." in text
    assert handover.file_name("Daniel Reyes", LAST) == "Handover-sheet-Daniel-Reyes-2026-11-11.html"


def test_the_sheet_never_carries_the_forecast(messy, monkeypatch):
    """The forecast is on a company's own page only, and no other page reads it (RULES.md rule 34). The sheet and the
    forecast were built on two branches and joined on November 27, 2026. The check above looks for words such as
    "forecast" and "chance", which the forecast's own sentence ("About 7 in 10 that ABC Corp signs by May 10, 2027.")
    does not hold. So: for every account leader on every review date the sheet is made with no call into
    dashboard/forecast.py, and it holds no line of the Forecast tab of any company on it."""
    from dashboard import forecast

    real = {name: getattr(forecast, name) for name in ("learn", "history", "chances", "forward", "company")}
    called: list[str] = []
    for name, function in real.items():
        monkeypatch.setattr(forecast, name, lambda *args, _name=name, _function=function, **kwargs: called.append(_name) or _function(*args, **kwargs))
    leaders = [user["id"] for user in access.users() if access.scope(user) == "own"]
    sheets = {
        (user_id, review): (handover.content(messy, access.find(user_id), review), " ".join(_text(handover.build(messy, access.find(user_id), review)).split()))
        for user_id in leaders
        for review in queries.reviews(messy)
    }
    assert sorted(leaders) == ["daniel", "maya", "sofia", "tom"]
    assert not called, sorted(set(called))
    chances = 0
    for (user_id, review), (sheet, text) in sheets.items():
        assert not re.search(r"forecast|\bin (10|20) that\b|chances added up", text, re.IGNORECASE), (user_id, review)
        rows = {row["account_id"]: row for row in queries.pipeline_rows(messy, review)}
        for company_id in _ids(sheet):
            tab = real["company"](messy, rows[company_id], review, access.find(user_id))
            lines = [tab[key] for key in ("title", "line", "empty", "which", "moved_note", "not", "forward") if tab[key]]
            lines += [item["text"] for item in tab["moved"]] + tab["unseen"] + tab["totals"] + tab["how"]
            assert not [line for line in lines if line in text], (user_id, review, rows[company_id]["account_name"])
            chances += bool(tab["line"])
    assert chances > 50  # 96 companies on the sheets have a chance on their own page: the check is not empty


def test_text_from_a_file_stays_text(messy):
    daniel = access.find("daniel")
    sheet = handover.content(messy, daniel, LAST)
    evil = '<script>alert(1)</script> & "Co" <img src=x onerror=alert(1)>'
    item = sheet["groups"][0]["companies"][0]
    item.update(name=f"Evil {evil}", labels=[evil], step=evil, who=evil, channel=evil, why=evil, questions=[evil], newer=evil)
    item["people"] = [{"name": evil, "role": evil, "tags": evil}]
    item["messages"] = [{"when": evil, "tone": evil, "probable": evil, "body": evil}]
    item["note"] = {"head": evil, "body": evil}
    sheet["leader"] = f"<b>x</b>{evil}"
    sheet["groups"][0]["line"] = evil
    page = handover.render(sheet)
    assert "<script" not in page and "<img" not in page and "<b>x</b>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page and "<h3>Evil &lt;script&gt;" in page and "<h1>&lt;b&gt;x&lt;/b&gt;" in page
    assert page.count("onclick=") == 1
    # a name that is not a file name becomes one
    assert re.fullmatch(r"Handover-sheet-[A-Za-z0-9-]+-2026-11-11\.html", handover.file_name('../<b>x</b>"; rm', LAST))


def test_the_service_gives_each_leader_their_own_sheet_and_no_one_elses(built, monkeypatch):
    daniel, maya = _signed_in("daniel"), _signed_in("maya")
    # the foot of Today (the build specification, section 4.2): the handover page, with How Daniel works first, and the
    # sheet to download; each week carries the addresses of its own review date
    today = daniel.get("/api/monday").json()
    words = {"label": "Your handover sheet", "note": "How you work, and every open company of yours, for the colleague who covers for you.", "download": "Download it"}
    assert today["handover"] == {**words, "href": "/handover/daniel", "download_href": ""} and monday.HANDOVER == words
    for week in today["weeks"]:
        on = week["review"]
        assert week["handover"] == {**words, "href": f"/handover/daniel?review={on}", "download_href": f"{ADDRESS}?review={on}&download=true"}, on
    assert daniel.get(today["weeks"][-1]["handover"]["download_href"]).headers["content-disposition"].startswith("attachment;")
    sheet = daniel.get(ADDRESS)
    assert sheet.status_code == 200 and sheet.headers["content-type"].startswith("text/html")
    assert sheet.headers["content-disposition"] == 'inline; filename="Handover-sheet-Daniel-Reyes-2026-11-11.html"'
    assert "frame-ancestors 'self'" in sheet.headers["content-security-policy"] and "default-src 'none'" in sheet.headers["content-security-policy"]
    download = daniel.get(f"{ADDRESS}?download=true&review={LAST}")
    assert download.headers["content-disposition"] == 'attachment; filename="Handover-sheet-Daniel-Reyes-2026-11-11.html"' and download.text == sheet.text
    his = set(_names(sheet.text))
    assert "<h1>Daniel Reyes</h1>" in sheet.text and "ABC Corp" in his and len(his) == 21
    # Maya gets hers; asking for Daniel's by any name gives her her own again, never his
    hers = maya.get(ADDRESS)
    assert "<h1>Maya Okafor</h1>" in hers.text and _names(hers.text) and not set(_names(hers.text)) & his
    for asked in ("?person=daniel", "?leader=daniel", "?owner=Daniel%20Reyes", "?user=daniel&download=true"):
        again = maya.get(ADDRESS + asked)
        assert again.status_code == 200 and "Daniel Reyes" not in again.text and set(_names(again.text)) == set(_names(hers.text)), asked
    # an earlier review date is that date's sheet; a date not on the list is the last one
    assert "As of <b>November 11, 2025</b>" in daniel.get(f"{ADDRESS}?review=2025-11-11").text
    assert "As of <b>November 11, 2026</b>" in daniel.get(f"{ADDRESS}?review=2031-01-01").text
    # nobody else downloads one: management, the marketing leader and the data admin have no Today, and signed out is nothing
    for user_id in ("anne", "hannah", "sam"):
        refused = _signed_in(user_id).get(ADDRESS)
        assert refused.status_code == 403 and refused.json() == {"problem": "Today is not one of your pages."}, user_id
    signed_out = TestClient(service.create_app(), base_url=HOME).get(ADDRESS)
    assert signed_out.status_code == 401 and signed_out.json() == {"problem": service.SIGN_IN_FIRST}
    # a role that sees every company gets no sheet of everyone's: the sheet is one leader's own companies
    assert monday.handover(access.find("anne")) is None
    monkeypatch.setattr(access, "scope", lambda user: "all")
    refused = daniel.get(ADDRESS)
    assert refused.status_code == 403 and refused.json() == {"problem": handover.ONLY_OWN}


def test_the_service_refuses_it_where_it_refuses_the_call_sheet(built):
    daniel = _signed_in("daniel")
    abc = next(item["id"] for item in daniel.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    for address in (f"/api/accounts/{abc}/call-sheet", ADDRESS):
        # reading it needs no header, as for the call sheet
        assert daniel.get(address).status_code == 200, address
        # a change without the header X-Calder: 1 is refused before anything reads it
        for method in ("post", "delete"):
            refused = getattr(daniel, method)(address)
            assert refused.status_code == 403 and refused.json() == {"problem": service.NOT_FROM_THE_PAGE}, (address, method)
            # with the header it is still no change: there is nothing to change at this address
            assert getattr(daniel, method)(address, headers=FROM_THE_PAGE).status_code == 404, (address, method)
        # a browser that says the change came from another site is refused too
        assert daniel.post(address, headers={"X-Calder": "1", "Origin": "http://evil.example"}).status_code == 403, address
        # and a request addressed to another host, even a read
        elsewhere = TestClient(daniel.app, base_url="http://evil.example", cookies=dict(daniel.cookies))
        refused = elsewhere.get(address)
        assert refused.status_code == 400 and refused.json() == {"problem": service.NOT_THIS_COMPUTER}, address


def test_the_handover_page_is_how_he_works_then_his_sheet_for_him_management_and_whoever_covers(built, monkeypatch):
    """GET /api/handover/<leader> (the build specification, decision 25 and section 4.5): How the leader works
    (way.page), then each open company as the sheet holds it, with the sheet to download. way.may_see decides who may
    read it, on the review date: the leader, management, and a colleague who covers for the leader; a refusal is 403
    with one sentence."""
    from calder_abm.config_loader import load_all
    from calder_abm.db import connect
    from dashboard import book, way
    from dashboard.views import handover_page

    daniel = _signed_in("daniel")
    page = daniel.get("/api/handover/daniel").json()
    conn = connect(book.current_db())
    try:
        sheet = handover.content(conn, access.find("daniel"), LAST)
        assert page["groups"] == sheet["groups"] and page["way"] == way.page(conn, LAST, "Daniel Reyes", access.find("daniel"))
    finally:
        conn.close()
    assert (page["title"], page["leader"], page["review"], page["as_of"], page["for"]) == ("Handover sheet", "Daniel Reyes", LAST, "November 11, 2026", "")
    assert page["state"] == sheet["state"] and page["left_out"] == sheet["left_out"] and page["on_record"] == handover.ON_RECORD
    assert page["note"] == "For a colleague who covers your companies. It holds your open companies only, in the order of Today."
    assert page["back"] == {"label": "Back to Today", "href": "/today"} and page["print"] == "Print this sheet"
    assert page["summary"][0] == {"kind": "act", "word": "Act", "count": "1 company", "names": ["ABC Corp"], "companies": [{"name": "ABC Corp", "href": "#handover-co-1"}], "n": 1}
    assert [item["word"] for item in page["summary"]] == ["Act", "Verify", "Revive", "Hold"] and page["count"] == "21 open companies"
    assert page["way"]["title"] == "How Daniel works" and page["labels"]["step"] == "The next step"
    # the sheet to download: the same sheet as Daniel's own download on Today
    assert page["download"] == {"label": "Download the handover sheet", "href": f"/api/handover/daniel/sheet?review={LAST}&download=true"}
    download = daniel.get(page["download"]["href"])
    assert download.status_code == 200 and download.headers["content-disposition"] == f'attachment; filename="Handover-sheet-Daniel-Reyes-{LAST}.html"'
    assert download.text == daniel.get(f"{ADDRESS}?review={LAST}").text
    # management reads any leader's, and goes back to Overview, where the leaders' table opens it
    anne = _signed_in("anne").get("/api/handover/maya").json()
    assert anne["leader"] == "Maya Okafor" and anne["back"] == {"label": "Back to Overview", "href": "/overview"}
    assert anne["note"] == "For a colleague who covers Maya Okafor's companies. It holds Maya Okafor's open companies only, in the order of the Today page."
    assert {item["name"] for group in anne["groups"] for item in group["companies"]} <= {row["account_name"] for row in queries.pipeline_rows(connect(book.current_db()), LAST) if row["owner"] == "Maya Okafor"}
    # another leader, the marketing leader and the data admin get one sentence, for the page and for its sheet
    for user_id in ("maya", "hannah", "sam"):
        client = _signed_in(user_id)
        for address in ("/api/handover/daniel", "/api/handover/daniel/sheet"):
            refused = client.get(address)
            assert refused.status_code == 403 and refused.json() == {"problem": handover_page.REFUSED}, (user_id, address)
            assert "Daniel Reyes" not in refused.text and "ABC Corp" not in refused.text
    assert TestClient(service.create_app(), base_url=HOME).get("/api/handover/daniel").status_code == 401
    # an address that names no account leader
    for nobody in ("anne", "nobody", "../daniel"):
        missing = daniel.get(f"/api/handover/{nobody}")
        assert missing.status_code == 404 and missing.json() in ({"problem": handover_page.NO_LEADER}, {"problem": service.NOT_HERE}), nobody
    # a colleague who will cover: the page says so before the leave starts, and she reads it only from then on
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-11", "to": "2026-11-14", "reason": "holiday"}])
    assert daniel.get("/api/handover/daniel").json()["for"] == "For Maya Okafor, covering November 11 to 14, 2026"
    covering = _signed_in("maya").get("/api/handover/daniel").json()
    assert covering["leader"] == "Daniel Reyes" and covering["for"] == "For Maya Okafor, covering November 11 to 14, 2026"
    assert covering["groups"] == page["groups"] and covering["back"] == {"label": "Back to Today", "href": "/today"}
    assert _signed_in("maya").get("/api/handover/daniel?review=2026-05-12").status_code == 403
    # the cover bar on the page itself, for her and only for her: the line, the note and the link to this page
    assert covering["cover"] == ["Covering for Daniel Reyes until November 14, 2026"]
    assert covering["cover_links"] == [{"label": "How Daniel works, and the handover sheet", "href": f"/handover/daniel?review={LAST}"}]
    assert daniel.get("/api/handover/daniel").json()["cover"] == [] and page["cover"] == [] and page["cover_links"] == []
    assert handover_page.span_words("2026-11-20", "2026-12-14") == "November 20 to December 14, 2026"
    assert handover_page.span_words("2026-12-20", "2027-01-03") == "December 20, 2026 to January 3, 2027"


def test_the_handover_page_sends_the_way_to_every_company_it_names_and_the_sheet_says_where_his_way_is(built):
    """Found by the exploratory tester on November 28, 2026: the page was a placeholder and the downloaded sheet held no
    "How Daniel works" although Today promises "How you work". The page (web/src/pages/handover/) draws way.page; for
    each company it names (the open ones, and the finished sales of his way) Python sends the address of the company's
    page and the link's name. The sheet to print does not hold his way (it carries no forecast and no figure checked
    against chance, rules 19 and 34): it says in one line where it is. Today's line opens the page, on the date shown."""
    daniel = _signed_in("daniel")
    page = daniel.get("/api/handover/daniel").json()
    named = {item["id"]: item["name"] for group in page["groups"] for item in group["companies"]}
    named |= {item["id"]: item["name"] for item in [*page["way"]["open"]["companies"], *page["way"]["ended"]["sales"]]}
    assert len(named) > 21 and page["labels"]["open"] == "Open"
    assert page["links"] == {key: {"href": f"/account/{key}?review={LAST}", "name": f"Open {name}"} for key, name in named.items()}
    # every one of them is a company Daniel may open
    for key in named:
        assert daniel.get(f"/api/accounts/{key}?review={LAST}").status_code == 200, key
    # the sheet: one line, and none of his way's own words
    sheet = daniel.get(page["download"]["href"]).text
    assert "How Daniel works is on the handover page in the tool, with this sheet. It is not printed here." in _text(sheet)
    assert page["way"]["way"]["title"] not in sheet and page["way"]["ended"]["title"] not in sheet
    # the sheet names the leader as How the leader works does, by the same rule, without reading that part (rule 13)
    from dashboard import handover, way

    for name in ("Daniel Reyes", "Reyes, Daniel", "Cher", "  Ana  Maria Ruiz "):
        assert handover._first_name(name) == way.short(name), name
    assert handover._first_name("") == "the account leader"
    # Today's foot: the page on the date shown, and the sheet to download
    today = daniel.get("/api/monday").json()
    week = next(item for item in today["weeks"] if item["review"] == LAST)
    assert week["handover"]["href"] == f"/handover/daniel?review={LAST}" and week["handover"]["download_href"] == f"{ADDRESS}?review={LAST}&download=true"
    assert week["handover"]["label"] == "Your handover sheet" and week["handover"]["download"] == "Download it"


@pytest.fixture
def daniel_presenting(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")  # the setting on file: the sign-in screen offers Daniel Reyes
    return _signed_in("daniel")


def test_after_week_1_the_sheet_follows_the_list_and_shows_the_newest_note_as_text(daniel_presenting):
    from calder_abm.db import connect
    from dashboard import book

    client = daniel_presenting
    assert client.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).status_code == 200
    page = client.get(ADDRESS).text
    assert "As of <b>November 16, 2026</b>" in page and 'filename="Handover-sheet-Daniel-Reyes-2026-11-16.html"' in client.get(f"{ADDRESS}?download=true").headers["content-disposition"]
    conn = connect(book.current_db())
    try:
        daniel = access.find("daniel")
        names = {row["account_id"]: row["account_name"] for row in queries.pipeline_rows(conn, "2026-11-16")}
        assert _names(page) == [names[key] for key in _today_order(conn, daniel, "2026-11-16")]
    finally:
        conn.close()
    # two notes written here on Hart & Voss, both dated on the review date (the only day a note may carry now): the
    # one written last is the newest, and its words stay words
    hv = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "Hart & Voss Logistics")
    for text in ("An earlier call with the CFO.", "Called the risk partner. <script>alert(1)</script> Waiting on the conflict check."):
        saved = client.post(f"/api/accounts/{hv}/notes", json={"text": text, "day": "2026-11-16", "outcome": "", "review": "2026-11-16"}, headers=FROM_THE_PAGE)
        assert saved.status_code == 200, saved.json()
    page = client.get(ADDRESS).text
    part = page[page.index("<h3>Hart &amp; Voss Logistics</h3>") :]
    part = part[: part.index("</section>")]
    assert "November 16, 2026 · written at the firm by Daniel Reyes" in part and "&lt;script&gt;alert(1)&lt;/script&gt; Waiting on the conflict check." in part
    assert "An earlier call with the CFO." not in part and "<script" not in page
    # the other companies say that no note was written here
    assert page.count("No note was written here on this company.") == len(_names(page)) - 1


def test_the_names_at_the_top_of_the_handover_page_lead_to_their_own_parts(built):
    """Found by the final browser check on November 28, 2026 (NEW-6): the page is about 24 screens tall, the companies
    start about seven screens down (after How the leader works), and the names at the top were plain words. Python
    now sends, with each name, the way down to the company's part of the page, and the id of each part: one id for
    each open company, in the page's own order, each different, none made from a file's own letters. The page draws
    the name as a link to it and gives the part that id."""
    from pathlib import Path

    from dashboard.views import handover_page

    page = _signed_in("daniel").get("/api/handover/daniel").json()
    ids = [item["id"] for group in page["groups"] for item in group["companies"]]
    assert len(ids) == 21 and list(page["anchors"]) == ids
    assert list(page["anchors"].values()) == [f"handover-co-{n}" for n in range(1, 22)]
    for line, group in zip(page["summary"], page["groups"], strict=True):
        assert line["names"] == [item["name"] for item in group["companies"]]
        assert line["companies"] == [{"name": item["name"], "href": "#" + page["anchors"][item["id"]]} for item in group["companies"]]
    # a company id from a file may hold anything: the id on the page is still a plain one
    odd = handover_page.anchors([{"companies": [{"id": 'A "1" <b>'}, {"id": "ACC 2"}]}])
    assert odd == {'A "1" <b>': "handover-co-1", "ACC 2": "handover-co-2"}
    # the page: the name is a link to Python's address, and the company's part carries Python's id
    source = (Path(__file__).resolve().parent.parent / "web" / "src" / "pages" / "handover" / "index.tsx").read_text(encoding="utf-8")
    assert "<Link to={{ search: place.search, hash: company.href }} onClick={() => reach(company.href)}>" in source and "line.companies.map(" in source
    assert "const mark = data.anchors[company.id];" in source and "<h3 id={mark} tabIndex={-1}>" in source and "aria-labelledby={mark}" in source


def test_look_b_the_handover_page_has_each_companys_marks_and_the_sheet_does_not(built):
    """Look B (November 30): beside the sheet's own words (groups, unchanged), the page sends each company's marks by
    its id: what it needs, its stage as a strip, its step in a few words, the days since its last real step and its
    heartbeat line, each as Today and the company's own page say it. The sheet to download carries none of them, and
    no score or rule code is among them."""
    import json

    daniel = _signed_in("daniel")
    page = daniel.get("/api/handover/daniel").json()
    today = {company["id"]: company for company in daniel.get("/api/monday").json()["weeks"][-1]["companies"]}
    named = [item["id"] for group in page["groups"] for item in group["companies"]]
    assert list(page["marks"]) and set(page["marks"]) == set(named) == set(page["anchors"])
    for group in page["groups"]:
        for item in group["companies"]:
            mark, row = page["marks"][item["id"]], today[item["id"]]
            assert mark["need"] == {"kind": group["kind"], "word": page["summary"][[part["kind"] for part in page["summary"]].index(group["kind"])]["word"]}
            assert (mark["stage"], mark["stage_key"], mark["step_short"], mark["reason_short"], mark["role"], mark["initials"]) == (row["stage"], row["stage_key"], row["step_short"], row["reason_short"], row["role"], row["initials"])
            assert (mark["quiet"], mark["quiet_label"], mark["pulse"], mark["pulse_name"]) == (row["quiet"], row["quiet_label"], row["pulse"], row["pulse_name"])
            assert mark["stage"] == item["labels"][0] and [part["state"] for part in mark["stage_strip"]].count("now") == 1
    abc = next(key for key, company in today.items() if company["name"] == "ABC Corp")
    assert page["marks"][abc]["stage_strip"] == daniel.get(f"/api/accounts/{abc}").json()["stage_strip"]
    assert [part["n"] for part in page["summary"]] == [len(part["names"]) for part in page["summary"]] and page["review_short"] == "Nov 11, 2026"
    assert page["pulse_labels"]["quiet"] == "Quiet"
    text = json.dumps(page["marks"])
    assert not re.search(r"\b(STG|TRD|CONF|INS|UNK|INF)-[A-Z]", text) and "points" not in text and "priority" not in text and "chance" not in text
    # the sheet to download and print is as it was: no line, no strip
    sheet = daniel.get(f"{ADDRESS}?review={LAST}").text
    assert "pulse" not in sheet and "26 weeks" not in sheet and "days quiet" not in sheet


def test_look_b_the_handover_page_sends_its_figures_the_folds_words_and_the_date_steppers_words(built):
    """Look B (November 30): the top of the page draws two figures, the open companies on the sheet and those left
    off it (Signed or Closed lost), each a number with its short word, the sheet's own sentence behind its ⓘ; each
    company's questions, people and messages fold under one line; the review date steps with Today's words."""
    daniel = _signed_in("daniel")
    page = daniel.get("/api/handover/daniel").json()
    assert page["figures"] == [
        {"key": "open", "n": 21, "short": "open companies", "info": page["state"]},
        {"key": "left_out", "n": 9, "short": "signed or closed lost", "info": page["left_out"]},
    ]
    assert page["count"] == "21 open companies" and page["left_out"].startswith("9 companies that are")
    assert sum(line["n"] for line in page["summary"]) == page["figures"][0]["n"]
    assert page["labels"]["more"] == "Questions, decision makers and messages"
    labels = daniel.get("/api/monday").json()["labels"]
    assert page["date_labels"] == {"date": labels["date"], "before": labels["before"], "after": labels["after"]}
    # the sheet to download carries none of it
    sheet = daniel.get(f"{ADDRESS}?review={LAST}").text
    assert "signed or closed lost" not in sheet and "Questions, decision makers and messages" not in sheet
