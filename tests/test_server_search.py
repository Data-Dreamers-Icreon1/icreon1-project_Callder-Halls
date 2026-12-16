"""Search across a person's companies through the service (GET /api/search; dashboard/views/search.py,
config/search.yaml; asked by Prithvi on November 28, 2026). Plain word matching in the list's database: the person's
own companies only (rule 13), only records that had happened and arrived by the review date (rule 5), a probable match
marked and never a company's latest (rule 7), the words from Python (rule 31). No model is called.
No network: the test client talks to the service in this process."""

from __future__ import annotations

import time
import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book
from dashboard.views import search
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
LAST = "2026-11-11"
DANIEL = "Daniel Reyes"


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ask(client, question: str, review: str | None = None) -> dict:
    answer = client.get("/api/search", params={"q": question} | ({"review": review} if review else {}))
    assert answer.status_code == 200, answer.text
    return answer.json()


def _lines(answer: dict) -> list[dict]:
    return [line for group in answer["groups"] for line in group["results"]]


def _sql(query: str, args: tuple = ()) -> list[dict]:
    conn = connect(book.current_db())
    try:
        return [dict(row) for row in conn.execute(query, args)]
    finally:
        conn.close()


# the records of a set of companies that count on a date, as the rules count them (rule 5), with their match
COUNTED = """
    SELECT r.record_id, a.account_id, a.account_name, coalesce(a.owner, '') AS owner, m.confidence, r.person_name,
           substr(r.occurred_at, 1, 10) AS happened, substr(r.received_at, 1, 10) AS arrived
    FROM records r JOIN identity_matches m ON m.record_id = r.record_id JOIN accounts a ON a.account_id = m.account_id
    WHERE r.record_type NOT IN ('target_account', 'contact', 'firm_task')
"""


def test_the_answer_its_shape_and_its_words(built):
    daniel = _signed_in("daniel")
    found = _ask(daniel, "abc proposal")
    assert set(found) == {"review", "review_words", "query", "title", "page_title", "field", "button", "scope", "hint", "looked", "count", "none", "note", "groups", "top", "all"}
    assert (found["review"], found["query"], found["title"], found["page_title"]) == (LAST, "abc proposal", "In the records", "Search the records")
    assert found["scope"] == "The records of your 30 companies that had happened and had arrived by November 11, 2026, and your own notes."
    assert found["looked"] == "Looked for abc, proposal (also quote, rfp)."
    assert found["count"] == "4 records in 1 of your 30 companies." and found["none"] == "" and found["hint"] == ""
    assert found["all"] == {"label": "See all 4 records", "href": f"/search?q=abc+proposal&review={LAST}"}
    (group,) = found["groups"]
    abc = group["id"]
    assert {key: group[key] for key in ("name", "href", "open", "count")} == {"name": "ABC Corp", "href": f"/account/{abc}?review={LAST}", "open": "Open ABC Corp", "count": "4 records"}
    newest = group["results"][0]
    assert newest == {
        "id": newest["id"],
        "company_id": abc,
        "company": "ABC Corp",
        "date": "September 23, 2026",
        "iso": "2026-09-23",
        # the day in a few words and the record's drawing (look B, November 30)
        "date_short": "Sep 23, 2026",
        "icon": "proposal",
        "kind": "Proposal",
        "from": "From a proposal step",
        "fact": "A second quote was received on September 23, 2026.",
        "who": "",
        "words": "",
        "deal": "AI assurance review · $360,000 · Engagement letter",
        "deal_id": f"{abc}-1",
        "under": "AI assurance review · $360,000 · Engagement letter · From a proposal step",
        "tags": [],
        "href": f"/account/{abc}?review={LAST}&tab=history&record={newest['id']}",
        "company_href": f"/account/{abc}?review={LAST}",
        "record_href": f"/account/{abc}?review={LAST}&tab=history&record={newest['id']}",
        "record_label": "Open it in the company's full history",
        "record_name": "Open it in the company's full history: Proposal, ABC Corp, September 23, 2026, from a proposal step. A second quote was received on September 23, 2026.",
    }
    # newest first within the company, and the palette's few are the first of the same lines
    days = [line["iso"] for line in group["results"]]
    assert days == sorted(days, reverse=True) and found["top"] == group["results"][: load_all()["search"]["most_top"]]
    # the person and the role are found, and said on the line
    cfo = _ask(daniel, "elena voss meeting")
    assert cfo["groups"][0]["name"] == "ABC Corp" and all(line["who"] == "Elena Voss, CFO" and line["kind"] == "Meeting" for line in _lines(cfo))
    # letters are letters: case, spaces, an ending and an amount written another way find the same records
    assert _lines(_ask(daniel, "  ABC   Proposals ")) == _lines(found)
    assert [line["id"] for line in _lines(_ask(daniel, "abc $360,000 proposal"))] == [line["id"] for line in _lines(_ask(daniel, "abc 360k proposal"))] == [line["id"] for line in _lines(found)]
    # a typed word also finds a word that begins with it; a word of two letters does not
    assert [line["id"] for line in _lines(_ask(daniel, "abc propos"))] == [line["id"] for line in _lines(found)]
    # nothing asked: the hint, and nothing found; only words that are not looked for: Python's sentence
    empty = _ask(daniel, "")
    assert empty["groups"] == [] and empty["all"] is None and empty["hint"].startswith("Type a word: a kind of record") and empty["none"] == ""
    only_small = _ask(daniel, "what was the")
    assert only_small["groups"] == [] and only_small["none"] == "There is no word to look for in that. You can search companies, people, deals, contracts and notes."
    nothing = _ask(daniel, "zzzqqq")
    assert nothing["groups"] == [] and nothing["top"] == [] and nothing["count"] == ""
    assert nothing["none"] == "Nothing found in the records of your 30 companies by November 11, 2026."
    # at most fifty lines, the newest, and the sentence says how many there are
    many = _ask(daniel, "email")
    assert len(_lines(many)) == search._conf()["most"] == 50 and many["count"].endswith("of your 30 companies. The newest 50 are shown.")
    assert int(many["count"].split()[0]) > 50 and [line["iso"] for line in many["top"]] == sorted((line["iso"] for line in _lines(many)), reverse=True)[:5]
    # an earlier review date is that date's records and addresses
    earlier = _ask(daniel, "abc", "2025-05-12")
    assert earlier["review"] == "2025-05-12" and all(line["iso"] <= "2025-05-12" and "review=2025-05-12" in line["href"] for line in _lines(earlier))


def test_only_the_persons_own_companies_are_read(built):
    """Every company that is not Daniel's, asked for by its name; every person named only on another leader's
    records, asked for by name: nothing is found, counted or named. Management finds them."""
    daniel, anne = _signed_in("daniel"), _signed_in("anne")
    rows = _sql(COUNTED + " AND m.confidence IN ('confident', 'probable') AND substr(r.occurred_at, 1, 10) <= ? AND substr(r.received_at, 1, 10) <= ?", (LAST, LAST))
    his = {row["account_name"] for row in rows if row["owner"] == DANIEL}
    his_records = {row["record_id"] for row in rows if row["owner"] == DANIEL}
    others = sorted({row["account_name"] for row in rows if row["owner"] != DANIEL})
    assert len(others) > 50
    his_words = {word for name in his for word in search.tokens(name)}
    for name in others:
        answer = _ask(daniel, name)
        assert {line["id"] for line in _lines(answer)} <= his_records and name not in str(answer).replace(answer["query"], ""), name
        if not set(search.tokens(name)) <= his_words:  # a name no company of his shares every word of
            assert answer["groups"] == [] and answer["none"] == "Nothing found in the records of your 30 companies by November 11, 2026.", name
    his_people = {(row["person_name"] or "").lower() for row in rows if row["owner"] == DANIEL}
    their_people = sorted({row["person_name"] for row in rows if row["owner"] != DANIEL and row["person_name"] and row["person_name"].lower() not in his_people})
    assert len(their_people) > 50
    his_all_words = his_words | {word for person in his_people for word in search.tokens(person)}
    for person in their_people[:60]:
        answer = _ask(daniel, person)
        assert {line["id"] for line in _lines(answer)} <= his_records, person
        assert all(line["who"].split(",")[0].lower() in his_people or not line["who"] for line in _lines(answer)), person
        if not any(word in his_all_words for word in search.tokens(person)):
            assert answer["groups"] == [], person
    # a broad word: every line is a record of his, and the count is his records only
    broad = _ask(daniel, "last proposal")
    assert {line["id"] for line in _lines(broad)} <= his_records and {group["name"] for group in broad["groups"]} <= his
    everyone = _ask(anne, "last proposal")
    assert int(everyone["count"].split(": ")[1].split()[0]) > int(broad["count"].split(": ")[1].split()[0])
    assert "of the 123 companies on the list." in everyone["count"] and everyone["scope"].startswith("The records of the 123 companies on the list")
    assert _ask(anne, others[0])["groups"][0]["name"] == others[0]
    # the roles that open no company search none; signed out, nothing
    for user_id in ("hannah", "sam"):
        refused = _signed_in(user_id).get("/api/search?q=proposal")
        assert refused.status_code == 403 and refused.json() == {"problem": "Your role does not open companies one by one."}, user_id
    signed_out = TestClient(service.create_app(), base_url=HOME).get("/api/search?q=proposal")
    assert signed_out.status_code == 401 and signed_out.json() == {"problem": service.SIGN_IN_FIRST}


def test_a_record_that_had_not_happened_or_not_arrived_by_the_date_is_not_found(built):
    """Rule 5, on every review date of the list: a company asked for by name gives exactly the records that had
    happened and arrived by the date. A record dated before the date that arrived after it is among those left out
    (management is asked, so that every such record on the list is tried; Daniel's are tried with his own sign-in)."""
    daniel, anne = _signed_in("daniel"), _signed_in("anne")
    rows = _sql(COUNTED + " AND m.confidence IN ('confident', 'probable')")
    late = [row for row in rows if row["arrived"] and row["happened"] and row["arrived"] > row["happened"]]
    seen_late = 0
    for review in ("2025-05-12", "2025-11-11", "2026-05-12", LAST):
        waiting = [row for row in late if row["happened"] <= review < row["arrived"]]
        for name in sorted({row["account_name"] for row in waiting} | {"ABC Corp"}):
            owner = next(row["owner"] for row in rows if row["account_name"] == name)
            answer = _ask(daniel if owner == DANIEL else anne, name, review)
            counted = {row["record_id"] for row in rows if row["account_name"] == name and row["happened"] and row["arrived"] and row["happened"] <= review and row["arrived"] <= review}
            found = {line["id"] for line in _lines(answer) if line["company"] == name}
            if len(counted) <= 50 and len(_lines(answer)) < 50:
                assert found == counted, (name, review)
            assert found <= counted and all(line["iso"] <= review for line in _lines(answer)), (name, review)
            for row in waiting:
                assert row["record_id"] not in {line["id"] for line in _lines(answer)}
                seen_late += row["account_name"] == name
    assert seen_late  # the case was met: a record on its way on a review date
    # ABC Corp's client dinner: February 26, 2026, arrived March 3, 2026; found on the next date, said with its arrival
    dinner = next(line for line in _lines(_ask(daniel, "abc event")) if line["iso"] == "2026-02-26")
    assert dinner["fact"] == "Someone attended an event on February 26, 2026. It arrived March 3, 2026."


def test_the_synonyms_of_the_settings(built, monkeypatch):
    daniel = _signed_in("daniel")
    ids = lambda question: [line["id"] for line in _lines(_ask(daniel, question))]  # noqa: E731
    assert ids("abc quote") == ids("abc proposal") == ids("abc rfp") and ids("abc proposal")
    assert ids("abc contract") == ids("abc engagement letter") == ids("abc agreement") and ids("abc contract")
    assert _ask(daniel, "abc engagement letter")["looked"] == "Looked for abc, engagement letter (also contract, signed, agreement, statement of work)."
    # the contract's own steps answer "contract"; a meeting about the same deal does not
    assert {line["kind"] for line in _lines(_ask(daniel, "abc contract"))} == {"Proposal"}
    # CFO ~ finance
    finance = _lines(_ask(daniel, "abc finance meeting"))
    assert finance and finance == _lines(_ask(daniel, "abc cfo meeting")) and all("CFO" in line["who"] for line in finance)
    # the settings are the list: a line added there is found, with no other change
    assert ids("abc paperwork") == []
    conf = load_all()["search"]
    monkeypatch.setitem(conf, "synonyms", [*conf["synonyms"], ["paperwork", "proposal"]])
    assert ids("abc paperwork") == ids("abc proposal")


def test_a_probable_match_is_marked_and_is_never_the_latest(built):
    """Rule 7: a record matched to a company as probable is shown marked, as the company's Full history shows it, and
    a question for the latest never gives it. A record matched to no company is not read at all."""
    anne = _signed_in("anne")
    rows = _sql(COUNTED + " AND substr(r.occurred_at, 1, 10) <= ? AND substr(r.received_at, 1, 10) <= ?", (LAST, LAST))
    probable = [row for row in rows if row["confidence"] == "probable"]
    assert probable
    for row in probable:
        answer = _ask(anne, f"{row['account_name']} {row['happened'][:4]}")
        line = next((line for line in _lines(answer) if line["id"] == row["record_id"]), None)
        if line is not None:
            assert line["tags"] == ["probable match"] and answer["note"].startswith("A probable match is a record the tool is not sure belongs to the company.")
    shown = [row for row in probable if any(line["id"] == row["record_id"] for line in _lines(_ask(anne, f'{row["account_name"]} {row["happened"][:4]}')))]
    assert shown
    for row in shown:
        latest = _ask(anne, f"latest {row['account_name']}")
        assert all(not line["tags"] for line in _lines(latest)) and row["record_id"] not in {line["id"] for line in _lines(latest)}
    # only confident and probable matches are read
    read = {row["record_id"] for row in rows if row["confidence"] in ("confident", "probable")}
    assert {line["id"] for line in _lines(_ask(anne, "meeting"))} <= read


def test_the_search_is_fast_on_the_demo_list(built):
    daniel, anne = _signed_in("daniel"), _signed_in("anne")
    for client, limit in ((daniel, 0.3), (anne, 1.0)):
        _ask(client, "proposal")  # the settings and the list are read once
        took = []
        for question in ("last contract", "What was the last deal's contract, or what was the information?", "cfo meeting", "email"):
            started = time.perf_counter()
            _ask(client, question)
            took.append(time.perf_counter() - started)
        assert max(took) < limit, took


@pytest.fixture
def cover(monkeypatch):
    """Maya covers Daniel over the demonstration's last review date (the settings in memory; the file is not touched)."""
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-01", "to": "2026-11-14", "reason": "holiday"}])


def test_a_colleague_who_covers_finds_the_covered_companies_records_with_their_owner(built, cover):
    maya = _signed_in("maya")
    found = _ask(maya, "abc proposal")
    assert [group["name"] for group in found["groups"]] == ["ABC Corp (Daniel Reyes)"] and found["count"] == "4 records in 1 of the 60 companies you look after."
    assert all(line["company"] == "ABC Corp (Daniel Reyes)" for line in found["top"])
    # outside the cover's dates, Daniel's records are not hers to find
    earlier = _ask(maya, "abc proposal", "2026-05-12")
    assert earlier["groups"] == [] and earlier["none"] == "Nothing found in the records of your 30 companies by May 12, 2026."


def test_the_last_contract_after_week_3(presenting_computer, monkeypatch):
    """The owner's question, on the list as it is after Week 3 of the demo: "the last contract" is each company's
    signed agreement when it has one, and else its latest proposal record; the signed agreements come first
    (tests/test_search_questions.py holds the order). ABC Corp's is the second quote of September 23, 2026 (its
    proposal went on June 1, 2026); South Line Bank's is the proposal of November 19, 2026 that Week 2 brought."""
    from tests import test_demo_script as demo

    monkeypatch.delenv("CALDER_SIGN_IN")
    daniel = _signed_in("daniel")
    for name in (demo.WEEK1, demo.WEEK2, demo.WEEK3):
        assert daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200, name
    for question in ("last contract", "What was the last deal's contract, or what was the information?"):
        found = _ask(daniel, question)
        assert found["review"] == "2026-11-30" and "The latest in each company." in found["looked"]
        assert found["count"].startswith("The latest in each company, signed agreements first: ") and found["count"].endswith("of your 30 companies.")
        by_name = {group["name"]: group["results"] for group in found["groups"]}
        assert all(len(lines) == 1 and lines[0]["kind"] in ("Proposal", "Signed") for lines in by_name.values())
        (abc,) = by_name["ABC Corp"]
        assert (abc["date"], abc["kind"], abc["fact"], abc["deal"]) == ("September 23, 2026", "Proposal", "A second quote was received on September 23, 2026.", "AI assurance review · $360,000 · Engagement letter")
        (slb,) = by_name["South Line Bank"]
        assert (slb["date"], slb["kind"], slb["fact"]) == ("November 19, 2026", "Proposal", "Calder Hollis sent a proposal on November 19, 2026. It arrived November 23, 2026.")
        # the signed agreements first, then the rest, the newest first in each
        for kind in ("Signed", "Proposal"):
            days = [lines[0]["iso"] for lines in by_name.values() if lines[0]["kind"] == kind]
            assert days and days == sorted(days, reverse=True)
        kinds = [lines[0]["kind"] for lines in by_name.values()]
        assert kinds == sorted(kinds, reverse=True) and found["groups"][0]["name"] == "South Glen Clinics"
    # without "last": every contract step of ABC Corp, newest first, the proposal of June 1, 2026 among them
    every = _ask(daniel, "abc contract")
    assert "Calder Hollis sent a proposal on June 1, 2026." in [line["fact"] for line in _lines(every)]
    # Week 3's verbal yes is found on the day it counts, and not on the date before it arrived
    assert [line["date"] for line in _lines(_ask(daniel, "abc verbal yes"))][:1] == ["November 27, 2026"]
    assert _ask(daniel, "abc verbal yes", "2026-11-23")["groups"] == []


def test_a_records_address_is_a_line_of_the_companys_full_history(built):
    """Each record found names its place on the company's page (?tab=history&record=): the tab is one of Background
    and proof's keys, and the record is a line of "Every record, newest first" there, with the same sentence. A client
    message has no line there: inside the tone's window it opens the Tone tab, and before it only the company."""
    daniel = _signed_in("daniel")
    found = _ask(daniel, "abc proposal")
    abc = found["groups"][0]["id"]
    proof = daniel.get(f"/api/accounts/{abc}/proof?review={LAST}").json()
    assert "history" in proof["keys"] and "tone" in proof["keys"]
    lines = {}
    for event in proof["history"]["events"]:
        lines.setdefault(event["record_id"], []).append(event["summary"])
    for line in _lines(found):
        assert line["record_href"] == f"/account/{abc}?review={LAST}&tab=history&record={line['id']}"
        assert line["fact"].split(" It arrived ")[0] == " ".join(dict.fromkeys(search.long_dates(text) for text in lines[line["id"]]))
    messages = _lines(_ask(daniel, "abc client message"))
    assert messages and {line["kind"] for line in messages} == {"Client message"}
    assert all(line["fact"].startswith("A message from the client arrived") for line in messages)
    assert {line["record_href"] for line in messages} <= {f"/account/{abc}?review={LAST}&tab=tone", None}
    assert all((line["record_href"] is None) == (line["iso"] <= "2026-05-15") for line in messages)  # the tone reads 180 days
    assert all(line["href"] == (line["record_href"] or line["company_href"]) for line in messages)


def test_a_found_record_has_its_day_in_a_few_words_and_its_drawing_and_its_company_its_need(built):
    """Look B (November 30): each record found says its day short and names the drawing the day-by-day card draws for
    such a record, and each company found says what it needs in Today's word with its kind, as Find a company does.
    The long date, the kind's word and every sentence stay."""
    from dashboard.views import icons

    client = _signed_in("daniel")
    answer = _ask(client, "meeting")
    lines = _lines(answer)
    assert lines and {line["icon"] for line in lines} <= set(icons.RECORD.values())
    for line in [*lines, *answer["top"]]:
        month, day, year = line["date_short"].replace(",", "").split()
        assert line["date"].startswith(month) and f" {day}, {year}" in line["date"] and line["iso"].startswith(year)
    found = {match["id"]: match["need"] for match in client.get("/api/find?q=a").json()["matches"]}
    assert all(group["need"]["kind"] in ("act", "push", "find", "last_call", "rest") and group["need"]["word"] for group in answer["groups"])
    assert all(group["need"] == found[group["id"]] for group in answer["groups"] if group["id"] in found)
    assert any(line["icon"] == "verbal-yes" for line in _lines(_ask(client, "verbal yes")))
