"""The owner's own sentences, asked of the search (GET /api/search; dashboard/views/search.py, config/search.yaml).

Prithvi, November 28, 2026: "if Daniel writes, 'Hey, what was the last deal's contract or what was the information?'",
the tool should pull up the past records. The testers found that the sentence answered first with two proposals and
that the last agreement actually signed came third (finding N3). These tests ask on the list as it is after Week 3
of the demo (review date November 30, 2026), as Daniel and as the other account leaders. No model is called.
No network: the test client talks to the service in this process."""

from __future__ import annotations

import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
REVIEW = "2026-11-30"
LEADERS = {"daniel": "Daniel Reyes", "maya": "Maya Okafor", "sofia": "Sofia Lindqvist", "tom": "Tom Becker"}

# the owner's sentence, as he said it and as the testers typed it, and shorter ways to ask the same
OWNERS = (
    "Hey, what was the last deal's contract or what was the information?",
    "What was the last deal's contract?",
    "What was the last deal's contract, or what was the information?",
    "last contract",
    "the latest signed agreement",
    "newest statement of work",
)


def _on(patch, root) -> None:
    """The computer the demo is presented on, reading the list in this folder."""
    patch.setenv("CALDER_DATA_DIR", str(root))
    patch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
    patch.setenv("CALDER_TODAY", "2026-11-14")
    patch.delenv("CALDER_ACCEPT_UNTIL", raising=False)  # the setting on file: the packages' days count


@pytest.fixture(scope="module")
def _week3(tmp_path_factory):
    """The list after Weeks 1 to 3 of the demo, built once for this file in a folder of its own (as the fixture
    presenting_computer builds it, then the three data packages added by Daniel)."""
    from tests import test_demo_script as demo

    patch = pytest.MonkeyPatch()
    root = tmp_path_factory.mktemp("week3") / "data"
    root.mkdir()
    _on(patch, root)
    patch.setenv("CALDER_AI", "saved")
    from calder_abm.generate_data import generate
    from calder_abm.pipeline import run_pipeline

    generate()
    run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
    patch.delenv("CALDER_AI")
    daniel = signed_in("daniel")
    for name in (demo.WEEK1, demo.WEEK2, demo.WEEK3):
        assert daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200, name
    patch.undo()
    return root


@pytest.fixture
def week3(_week3, monkeypatch):
    _on(monkeypatch, _week3)
    return _week3


# what the tester wrote as Daniel on Nimblepath Software (finding N14), and what a colleague writes on her own company
WRITTEN = "Spoke to Grace. Finance signed off on the spend."
MINE = "Grace prefers calls before 9."
MAYAS_WRITTEN = "Walked the controller through the zebra clause."
MAYAS_MINE = "Their controller dislikes zebra clauses."


def _company(client, user_id: str, name: str | None = None) -> str:
    """The id of one of the person's own companies (by name, or their first on Pipeline)."""
    rows = sql("SELECT account_id, account_name FROM accounts WHERE owner = ? ORDER BY account_name", (LEADERS[user_id],))
    return next(row["account_id"] for row in rows if name in (None, row["account_name"]))


@pytest.fixture(scope="module")
def _noted(_week3, tmp_path_factory):
    """A copy of that list on which Daniel wrote a note back and a note of his own on Nimblepath Software, and Maya
    did the same on a company of hers. A copy, so the questions above are asked of a list nobody wrote on."""
    import shutil

    from dashboard.views.account import NO_OUTCOME

    patch = pytest.MonkeyPatch()
    root = tmp_path_factory.mktemp("noted") / "data"
    shutil.copytree(_week3, root)
    _on(patch, root)
    for user_id, name, written, mine in (("daniel", "Nimblepath Software", WRITTEN, MINE), ("maya", None, MAYAS_WRITTEN, MAYAS_MINE)):
        client = signed_in(user_id)
        company = _company(client, user_id, name)
        saved = client.post(f"/api/accounts/{company}/notes", json={"review": REVIEW, "text": written, "day": REVIEW, "outcome": NO_OUTCOME}, headers=FROM_THE_PAGE)
        assert saved.status_code == 200, saved.text
        assert client.post(f"/api/accounts/{company}/my-notes", json={"review": REVIEW, "text": mine}, headers=FROM_THE_PAGE).status_code == 200
    patch.undo()
    return root


@pytest.fixture
def noted(_noted, monkeypatch):
    _on(monkeypatch, _noted)
    return _noted


def signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def ask(client, question: str, review: str | None = None) -> dict:
    answer = client.get("/api/search", params={"q": question} | ({"review": review} if review else {}))
    assert answer.status_code == 200, answer.text
    return answer.json()


def lines(answer: dict) -> list[dict]:
    return [line for group in answer["groups"] for line in group["results"]]


def sql(query: str, args: tuple = ()) -> list[dict]:
    conn = connect(book.current_db())
    try:
        return [dict(row) for row in conn.execute(query, args)]
    finally:
        conn.close()


def signed_by(owner: str, review: str = REVIEW) -> list[dict]:
    """Each company of this owner with a signed agreement that counts on the date, and the day of its latest one,
    newest first: read from the rules' own signals, not from the search."""
    return sql(
        """
        SELECT a.account_name AS name, max(substr(s.occurred_at, 1, 10)) AS day
        FROM signals s JOIN accounts a ON a.account_id = s.account_id
        JOIN identity_matches m ON m.record_id = s.record_id AND m.account_id = s.account_id AND m.confidence = 'confident'
        WHERE s.signal_type = 'agreement_signed' AND a.owner = ? AND substr(s.occurred_at, 1, 10) <= ? AND substr(s.received_at, 1, 10) <= ?
        GROUP BY a.account_id ORDER BY day DESC, name
        """,
        (owner, review, review),
    )


def test_the_owners_sentence_answers_first_with_the_last_agreement_signed(week3):
    """N3. However he writes it, the first line is the last agreement that was signed (South Glen Clinics, January 2,
    2026), with the kind of record, the date and the kind of contract on the line; the signed agreements come before
    every proposal, the newest first in each; one line a company."""
    daniel = signed_in("daniel")
    signed = signed_by("Daniel Reyes")
    assert [(row["name"], row["day"]) for row in signed][:1] == [("South Glen Clinics", "2026-01-02")] and len(signed) >= 3
    for question in OWNERS:
        found = ask(daniel, question)
        assert found["review"] == REVIEW and found["none"] == "", question
        every = lines(found)
        first = every[0]
        assert (first["company"], first["date"], first["iso"], first["kind"]) == ("South Glen Clinics", "January 2, 2026", "2026-01-02", "Signed"), question
        assert first["fact"].startswith("An agreement was signed on January 2, 2026.")
        # the palette's line: Python's kind, date and the line under the fact, which names the kind of contract
        assert found["top"][0] == first and found["top"] == every[: load_all()["search"]["most_top"]]
        assert first["deal"] == "AI assurance review · $340,000 · Master agreement and statement of work" and first["deal"] in first["under"]
        # every company with a signed agreement, in the order of the day it signed, before any other line
        kinds = [line["kind"] for line in every]
        assert [(line["company"], line["iso"]) for line in every[: len(signed)]] == [(row["name"], row["day"]) for row in signed], question
        assert kinds[: len(signed)] == ["Signed"] * len(signed) and "Signed" not in kinds[len(signed) :] and len(every) > len(signed)
        rest = [line["iso"] for line in every[len(signed) :]]
        assert rest == sorted(rest, reverse=True) and rest[0] > first["iso"]  # a later proposal no longer comes first
        assert len({line["company"] for line in every}) == len(every) == len(found["groups"])  # one line a company
        assert [group["name"] for group in found["groups"]] == [line["company"] for line in every]
        # the sentences say what was done
        assert found["count"].startswith("The latest in each company, signed agreements first: ") and found["count"].endswith("of your 30 companies.")
        assert found["looked"].endswith("The latest in each company. Signed agreements come first, then the rest; the newest first in each.")
    assert ask(daniel, OWNERS[0])["looked"].startswith("Looked for deal (also opportunity), contract (also engagement letter, signed, agreement, statement of work).")
    # the same lines however it is asked
    assert len({tuple(line["id"] for line in lines(ask(daniel, question))) for question in OWNERS[:4]}) == 1


def test_a_contract_question_without_last_lists_the_signed_agreements_first(week3):
    daniel = signed_in("daniel")
    signed = signed_by("Daniel Reyes")
    found = ask(daniel, "contract")
    assert found["count"].startswith("Signed agreements first: ") and "The latest in each company" not in found["count"]
    assert [group["name"] for group in found["groups"]][: len(signed)] == [row["name"] for row in signed]
    for group in found["groups"]:
        kinds = [line["kind"] for line in group["results"]]
        days = [line["iso"] for line in group["results"] if line["kind"] != "Signed"]
        assert "Signed" not in kinds[1:] or kinds[: kinds.count("Signed")] == ["Signed"] * kinds.count("Signed")
        assert days == sorted(days, reverse=True)
    assert [line["kind"] for line in found["top"]][: len(signed)] == ["Signed"] * min(len(signed), len(found["top"]))
    # a company with no signed agreement: nothing is put first, and the sentence does not say so
    abc = ask(daniel, "abc contract")
    assert abc["count"] == "3 records in 1 of your 30 companies." and "Signed agreements" not in abc["looked"]
    assert [line["iso"] for line in lines(abc)] == sorted((line["iso"] for line in lines(abc)), reverse=True)


def test_a_question_that_is_not_about_the_contract_keeps_the_order_by_date(week3):
    daniel = signed_in("daniel")
    for question in ("last proposal", "last deal", "latest meeting"):
        found = ask(daniel, question)
        days = [line["iso"] for line in lines(found)]
        assert days and days == sorted(days, reverse=True), question
        assert found["count"].startswith("The latest in each company: ") and "igned agreements" not in found["count"] + found["looked"], question
    assert lines(ask(daniel, "last proposal"))[0]["company"] == "South Line Bank"


def test_a_question_with_nothing_to_look_for_says_what_can_be_searched(week3):
    """The other half of the owner's sentence, alone, and a greeting: one short sentence, never a blank."""
    daniel = signed_in("daniel")
    for question in ("what was the information", "What was the information?", "hey", "Hey, what was the last one?", "can you pull up the past records"):
        found = ask(daniel, question)
        assert found["groups"] == [] and found["top"] == [] and found["count"] == "", question
        assert found["none"] == "There is no word to look for in that. You can search companies, people, deals, contracts and notes.", question
    # the words of a sentence that are not looked for are not needed in a record
    assert [line["id"] for line in lines(ask(daniel, "hey, can you tell me about the abc proposal please"))] == [line["id"] for line in lines(ask(daniel, "abc proposal"))]


@pytest.mark.parametrize("user_id", sorted(LEADERS))
def test_the_owners_sentence_gives_each_leader_their_own_companies_only(week3, user_id):
    """Rule 13, asked as Daniel, Maya, Sofia and Tom: the sentence gives only companies whose owner on the target
    list is the person, and their first line is their own last signed agreement."""
    name = LEADERS[user_id]
    own = {row["account_name"] for row in sql("SELECT account_name FROM accounts WHERE owner = ?", (name,))}
    theirs = {row["account_name"] for row in sql("SELECT account_name FROM accounts WHERE coalesce(owner, '') != ?", (name,))}
    assert own and theirs
    client = signed_in(user_id)
    for question in (OWNERS[0], "contract", "last deal"):
        found = ask(client, question)
        named = {group["name"] for group in found["groups"]} | {line["company"] for line in found["top"]}
        assert named and named <= own, (user_id, question)
        assert not any(other in str(found) for other in theirs), (user_id, question)
    signed = signed_by(name)
    first = lines(ask(client, OWNERS[0]))[0]
    assert signed and (first["company"], first["iso"], first["kind"]) == (signed[0]["name"], signed[0]["day"], "Signed")


# ----------------------------------------------------------------------------- N14: what a person wrote themselves


def test_daniel_finds_the_note_he_wrote_back_and_his_own_note(noted):
    """N14, the tester's steps: the words of the note written back, then the words of his own note."""
    daniel = signed_in("daniel")
    nimble = _company(daniel, "daniel", "Nimblepath Software")
    found = ask(daniel, "Finance signed off")
    (line,) = lines(found)
    assert found["count"] == "1 record in 1 of your 30 companies." and found["none"] == ""
    assert (line["company"], line["date"], line["kind"], line["from"]) == ("Nimblepath Software", "November 30, 2026", "Note", "From a note")
    assert line["words"] == f"Daniel Reyes wrote: “{WRITTEN}”" and found["top"] == [line]
    assert isinstance(line["id"], int) and line["company_href"] == f"/account/{nimble}?review={REVIEW}"
    own = ask(daniel, "Grace prefers")
    (line,) = lines(own)
    assert (line["company"], line["kind"], line["fact"], line["from"], line["under"]) == ("Nimblepath Software", "My note", "Your own note. Only you see it.", "From My notes", "From My notes")
    assert line["words"] == f"“{MINE}”" and line["id"].startswith("MN-") and line["tags"] == []
    assert line["href"] == line["company_href"] == f"/account/{nimble}?review={REVIEW}" and line["record_href"] is None and line["record_label"] == ""
    # the sentence under the count says his own notes are read too
    assert own["scope"] == "The records of your 30 companies that had happened and had arrived by November 30, 2026, and your own notes."
    # the kind's word finds both, with the company's other notes; "last" gives the newest of them
    kinds = [line["kind"] for line in lines(ask(daniel, "nimblepath note"))]
    assert "My note" in kinds and kinds.count("Note") >= 2
    assert lines(ask(daniel, "last nimblepath note"))[0]["words"] == f"Daniel Reyes wrote: “{WRITTEN}”"
    # rule 5: on a review date before the note was written back, it is not found
    assert ask(daniel, "Finance signed off", "2026-11-23")["groups"] == []
    # a long note is cut in the palette's line, and whole on the page
    long = ask(daniel, "spoke grace spend")
    assert long["top"][0]["words"] == lines(long)[0]["words"]  # short enough: the same


@pytest.mark.parametrize("user_id", ["maya", "sofia", "tom"])
def test_another_leader_never_finds_daniels_notes(noted, user_id):
    """Rule 13, as Maya, Sofia and Tom: neither the note Daniel wrote back nor his own note is found, counted or
    quoted, whatever is asked; and Daniel finds none of Maya's."""
    client = signed_in(user_id)
    own = {row["account_name"] for row in sql("SELECT account_name FROM accounts WHERE owner = ?", (LEADERS[user_id],))}
    for question in ("Finance signed off", "Grace prefers", "Grace", "spend", "calls before 9", "nimblepath", "nimblepath note", "last note", "note", "my note"):
        found = ask(client, question)
        said = str(found).replace(found["query"], "")
        assert "Finance signed off on the spend" not in said and "prefers calls" not in said and "Nimblepath" not in said, (user_id, question)
        assert {group["name"] for group in found["groups"]} <= own, (user_id, question)
    assert ask(client, "Finance signed off")["groups"] == [] and ask(client, "Grace prefers")["groups"] == []
    daniel = signed_in("daniel")
    for question in ("zebra", "zebra clause", "controller dislikes", "note", "last note"):
        said = str(ask(daniel, question))
        assert "zebra clause" not in said.replace(question, ""), question
    assert ask(daniel, "zebra")["groups"] == []


def test_my_notes_are_found_only_by_the_person_who_wrote_them(noted, monkeypatch):
    """Maya finds her own two notes. Management opens every company, so it finds the notes written back (the
    company's page shows them to whoever may open it) and never anyone's own note. A colleague who covers finds the
    covered leader's written-back note, named with its owner, and never the leader's own note."""
    maya, anne = signed_in("maya"), signed_in("anne")
    hers = _company(maya, "maya")
    (written,) = lines(ask(maya, "zebra clause walked"))
    assert written["words"] == f"Maya Okafor wrote: “{MAYAS_WRITTEN}”" and written["company_id"] == hers
    (mine,) = lines(ask(maya, "controller dislikes"))
    assert (mine["kind"], mine["words"], mine["company_id"]) == ("My note", f"“{MAYAS_MINE}”", hers)
    # management: the written-back notes of both leaders, and nobody's own note
    assert [line["words"] for line in lines(ask(anne, "Finance signed off"))] == [f"Daniel Reyes wrote: “{WRITTEN}”"]
    assert [line["words"] for line in lines(ask(anne, "zebra"))] == [f"Maya Okafor wrote: “{MAYAS_WRITTEN}”"]
    for question in ("Grace prefers", "controller dislikes", "calls before 9", "my note", "note"):
        found = ask(anne, question)
        assert "My note" not in {line["kind"] for line in lines(found)} and "prefers calls" not in str(found) and "dislikes zebra" not in str(found), question
    assert ask(anne, "Grace prefers")["groups"] == [] and "your own notes" not in ask(anne, "note")["scope"]
    # the roles that open no company still search nothing
    for user_id in ("hannah", "sam"):
        assert signed_in(user_id).get("/api/search?q=Grace+prefers").status_code == 403
    # Maya covers for Daniel on the review date
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-24", "to": "2026-12-05", "reason": "holiday"}])
    (covered,) = lines(ask(maya, "Finance signed off"))
    assert covered["company"] == "Nimblepath Software (Daniel Reyes)" and covered["words"] == f"Daniel Reyes wrote: “{WRITTEN}”"
    for question in ("Grace prefers", "calls before 9", "nimblepath note", "my note"):
        found = ask(maya, question)
        assert "prefers calls" not in str(found) and all(line["company_id"] == hers for line in lines(found) if line["kind"] == "My note"), question
    assert ask(maya, "Grace prefers")["groups"] == []
    assert [line["words"] for line in lines(ask(maya, "controller dislikes"))] == [f"“{MAYAS_MINE}”"]  # her own are still hers


def test_a_file_of_own_notes_that_cannot_be_read_is_said_and_the_search_goes_on(noted):
    from dashboard import my_notes

    daniel = signed_in("daniel")
    target = my_notes.path(access.find("daniel"))
    kept = target.read_bytes()
    try:
        target.write_bytes(b"{ not what this page writes")
        found = ask(daniel, "Finance signed off")
        # the sentence names the file, never the data folder's full path (S6, fix-privacy)
        assert len(lines(found)) == 1 and found["note"].startswith("Your own notes are not shown")
        assert f"my-notes/{target.name}" in found["note"] and str(target.parent.parent) not in found["note"]
        nothing = ask(daniel, "Grace prefers")
        assert nothing["groups"] == [] and nothing["note"].startswith("Your own notes are not shown")
    finally:
        target.write_bytes(kept)
    assert len(lines(ask(daniel, "Grace prefers"))) == 1


# ----------------------------------------------------------------------------- N21: one thing, one line


def test_two_records_that_say_the_same_thing_are_one_line_in_the_palette(week3):
    """N21: ABC Corp's verbal yes of November 27, 2026 is on a note and on a call log. The palette's short list said
    the same line twice; now it is one line that says it is from two records. The page /search lists every record."""
    daniel = signed_in("daniel")
    found = ask(daniel, "abc verbal")
    (line,) = found["top"]
    assert (line["company"], line["date"], line["kind"]) == ("ABC Corp", "November 27, 2026", "Verbal yes")
    assert line["from"] == "From 2 records: a note, a meeting or call" and line["under"] == "Elena Voss, CFO · From 2 records: a note, a meeting or call"
    assert found["count"] == "2 records in 1 of your 30 companies." and found["all"]["label"] == "See all 2 records"
    assert [each["from"] for each in lines(found)] == ["From a note", "From a meeting or call"]
    assert line["href"] == lines(found)[0]["record_href"]  # a press opens the first of them
    for question in ("abc", "verbal", "meeting", "note", "proposal", "elena voss"):
        top = ask(daniel, question)["top"]
        read = [(each["company"], each["date"], each["kind"], each["fact"], each["words"], each["under"]) for each in top]
        assert len(set(read)) == len(read) and 1 <= len(top) <= 5, question
    # five lines are still given when more than five different things were found
    assert len(ask(daniel, "abc")["top"]) == 5


def test_every_link_to_a_record_names_its_record(week3):
    """A22: on /search the links "Open it in the company's full history" each say which record they open."""
    daniel = signed_in("daniel")
    for question in ("abc", "proposal", "meeting", "message"):
        with_link = [line for line in lines(ask(daniel, question)) if line["record_href"]]
        names = [line["record_name"] for line in with_link]
        assert len(with_link) > 5 and len(set(names)) == len(names), question
        for line in with_link:
            assert line["record_name"].startswith(f"{line['record_label']}: {line['kind']}, {line['company']}, {line['date']}, from "), line
    # the few that still read alike (two updates of a deal on one day) are numbered
    alike = [line["record_name"] for line in lines(ask(daniel, "abc")) if line["record_name"].endswith(")")]
    assert all(name.endswith((" (1 of 2)", " (2 of 2)", " (1 of 3)", " (2 of 3)", " (3 of 3)")) for name in alike)
    # a line with no record to open has no link and no name
    assert all(bool(line["record_name"]) == bool(line["record_href"]) for question in ("abc", "note", "billing", "email") for line in lines(ask(daniel, question)))
