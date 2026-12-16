"""Cover for leave: between two dates one account leader opens another's companies as well as their own (cover in
config/roles.yaml, dashboard/access.py). The dates are compared with the review date the page shows. No network:
the test client talks to the service in this process."""

from __future__ import annotations

import ast
import csv
import shutil
import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, book, write_back
from dashboard.queries import pipeline_rows
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
LAST = "2026-11-11"  # the demonstration's last review date
LINE = "Covering for Daniel Reyes until November 14, 2026"
ON = {"for": "daniel", "by": "maya", "from": "2026-11-01", "to": "2026-11-14", "reason": "holiday"}


@pytest.fixture
def cover(monkeypatch):
    """Write covers into the settings for one test; the file on disk is never touched."""

    def _set(*items) -> None:
        monkeypatch.setitem(load_all()["roles"], "cover", list(items))

    return _set


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(client, review: str = "") -> dict[str, str]:
    return {item["name"]: item["id"] for item in client.get(f"/api/accounts{'?review=' + review if review else ''}").json()["companies"]}


def _owners(built) -> dict[str, str]:
    conn = connect(built / "calder_abm.db")
    try:
        return {row["account_id"]: row["owner"] for row in pipeline_rows(conn, LAST)}
    finally:
        conn.close()


def _abc(built) -> str:
    conn = connect(built / "calder_abm.db")
    try:
        return conn.execute("SELECT account_id FROM accounts WHERE account_name = 'ABC Corp'").fetchone()[0]
    finally:
        conn.close()


# ----------------------------------------------------------------------------- no cover


def test_the_setting_is_empty_by_default_and_then_nothing_changes(built):
    assert load_all()["roles"]["cover"] == [] and access.covers() == []
    text = (PROJECT / "config" / "roles.yaml").read_text()
    assert "#  - {for: daniel, by: maya, from: 2026-12-01, to: 2026-12-14, reason: holiday}" in text
    conn = connect(built / "calder_abm.db")
    try:
        rows = pipeline_rows(conn, LAST)
    finally:
        conn.close()
    for user in access.users():
        # with a date or without one, each person opens exactly what they opened before
        assert access.visible(user, rows, LAST) == access.visible(user, rows), user["id"]
        assert access.covering(user, LAST) == []
    maya = _signed_in("maya")
    assert len(_ids(maya)) == 30 and "ABC Corp" not in _ids(maya)
    page = maya.get("/api/pipeline").json()
    assert page["cover"] == [] and "Account leader" not in page["columns"] and page["title"] == "Your 30 companies on November 11, 2026"
    week = maya.get("/api/monday").json()["weeks"][-1]
    assert week["cover"] == [] and "30 companies are yours." in week["sentence"]
    assert maya.get("/api/partners").json()["cover"] == []


# ----------------------------------------------------------------------------- an active cover


def test_an_active_cover_lets_maya_open_daniels_companies_on_every_page(built, cover):
    cover(ON)
    owners = _owners(built)
    maya, daniel = _signed_in("maya"), _signed_in("daniel")
    abc = _abc(built)
    # the company page, with the line and whose company it is
    choice = maya.get("/api/accounts").json()
    assert len(choice["companies"]) == 60 and choice["first"] == abc
    assert "ABC Corp (Daniel Reyes)" in {item["name"] for item in choice["companies"]}
    page = maya.get(f"/api/accounts/{abc}").json()
    assert page["name"] == "ABC Corp" and page["cover"] == [LINE]
    assert {"text": "Account leader: Daniel Reyes", "look": "outline", "part": "owner"} in page["chips"]
    assert [action["label"] for action in page["actions"]] == ["Prepare the call", "Ask AI", "Write back what happened", "Forecast", "Trained model"]
    assert page["write"]["form"]["button"] == "Save the note"
    # the named story is the rules' own and is not changed by who opens it
    assert page["next"] == daniel.get(f"/api/accounts/{abc}").json()["next"]
    assert maya.get(f"/api/accounts/{abc}/proof").status_code == 200
    # Ask, with the saved answers and no key
    box = maya.get(f"/api/accounts/{abc}/ask")
    assert box.status_code == 200 and box.json()["offered"]
    # the call sheet is prepared for Maya and says whose company it is
    sheet = maya.get(f"/api/accounts/{abc}/call-sheet")
    assert sheet.status_code == 200 and "Prepared for <b>Maya Okafor</b><br>" + LINE + "<br>" in sheet.text
    # her own company says nothing about the cover
    hers = next(key for key, owner in owners.items() if owner == "Maya Okafor")
    own = maya.get(f"/api/accounts/{hers}").json()
    assert own["cover"] == [] and not [chip for chip in own["chips"] if chip["text"].startswith("Account leader")]
    # Pipeline: every line says whose company it is, and the title says how many are whose
    table = maya.get("/api/pipeline").json()
    assert table["cover"] == [LINE] and table["title"] == "Your 30 companies and Daniel Reyes's 30 on November 11, 2026"
    assert "Account leader" in table["columns"] and table["owner"]["options"] == ["Everyone", "Daniel Reyes", "Maya Okafor"]
    leaders = {row["cells"]["Company"]: row["cells"]["Account leader"] for row in table["rows"]}
    assert len(leaders) == 60 and leaders["ABC Corp"] == "Daniel Reyes" and set(leaders.values()) == {"Maya Okafor", "Daniel Reyes"}
    only_his = maya.get("/api/pipeline?owner=Daniel%20Reyes").json()
    assert {row["cells"]["Account leader"] for row in only_his["rows"]} == {"Daniel Reyes"} and len(only_his["rows"]) == 30
    # Today: the line, the sentence, and the cards
    week = maya.get("/api/monday").json()["weeks"][-1]
    assert week["review"] == LAST and week["cover"] == [LINE]
    assert "30 companies are yours. You also have Daniel Reyes's 30." in week["sentence"]
    card = next(item for item in week["companies"] if item["id"] == abc)
    assert card["line"].startswith("ABC Corp (Daniel Reyes) · ") and {"text": "Account leader: Daniel Reyes", "part": "owner"} in card["chips"]
    assert week["tiles"][0]["line"] == "of the 60 companies you look after"
    # For the partners
    partners = maya.get("/api/partners").json()
    assert partners["cover"] == [LINE] and partners["head"]["label"].endswith("Maya Okafor's 30 companies and Daniel Reyes's 30")
    named = [item["name"] for box in partners["stage_boxes"] for item in box["items"]]
    assert "ABC Corp (Daniel Reyes)" in named and len(named) == 60
    sheet = maya.get("/api/partners/sheet").text
    assert LINE + "." in sheet
    # Daniel still sees his own, and only his own: a cover is not the other way round
    assert len(_ids(daniel)) == 30 and daniel.get(f"/api/accounts/{abc}").json()["cover"] == []
    assert daniel.get(f"/api/accounts/{hers}").status_code == 404
    # nobody else gains anything
    assert _signed_in("tom").get(f"/api/accounts/{abc}").status_code == 404
    anne = _signed_in("anne")
    assert anne.get(f"/api/accounts/{abc}").json()["cover"] == [] and len(_ids(anne)) > 100
    assert _signed_in("hannah").get("/api/accounts").json() == {"problem": "Account is not one of your pages."}


def test_the_cover_bar_says_how_a_covered_company_is_shown_and_opens_his_handover_page(built, cover):
    """The build specification, 4.6 and decision 26: beside the cover's line, how a covered company is shown and the
    way to How Daniel works and his handover sheet, on every page that says the cover; nothing without one."""
    cover(ON)
    maya, daniel = _signed_in("maya"), _signed_in("daniel")
    abc = _abc(built)
    want = {
        "cover_note": "Daniel Reyes's companies say so beside their names, on every page.",
        "cover_links": [{"label": "How Daniel works, and the handover sheet", "href": f"/handover/daniel?review={LAST}"}],
    }
    pages = [maya.get("/api/monday").json()["weeks"][-1], maya.get("/api/pipeline").json(), maya.get(f"/api/accounts/{abc}").json(), maya.get("/api/partners").json()]
    for page in pages:
        assert page["cover"] == [LINE] and {key: page[key] for key in want} == want
    # the link opens: she may read Daniel's handover page while she covers
    assert maya.get(want["cover_links"][0]["href"].replace("/handover/", "/api/handover/")).status_code == 200
    # her own company, Daniel himself, and a date outside the cover say nothing
    hers = next(key for key, owner in _owners(built).items() if owner == "Maya Okafor")
    assert maya.get(f"/api/accounts/{hers}").json()["cover_links"] == []
    for page in (daniel.get("/api/monday").json()["weeks"][-1], daniel.get("/api/pipeline").json(), maya.get("/api/pipeline?review=2026-05-12").json()):
        assert (page["cover_note"], page["cover_links"]) == ("", [])


def test_the_cover_is_read_on_the_date_the_page_shows(built, cover):
    cover(ON)
    maya = _signed_in("maya")
    abc = _abc(built)
    # on an earlier review date the cover does not hold, even while it holds on the last one
    for address in (f"/api/accounts/{abc}?review=2026-05-12", f"/api/accounts/{abc}/ask?review=2026-05-12", f"/api/accounts/{abc}/call-sheet?review=2026-05-12"):
        refused = maya.get(address)
        assert refused.status_code == 404 and refused.json()["problem"].startswith("That company is not one of yours"), address
    assert len(_ids(maya, "2026-05-12")) == 30
    earlier = maya.get("/api/pipeline?review=2026-05-12").json()
    assert earlier["cover"] == [] and earlier["title"] == "Your 30 companies on May 12, 2026"
    weeks = {week["review"]: week for week in maya.get("/api/monday").json()["weeks"]}
    assert weeks["2026-05-12"]["cover"] == [] and weeks[LAST]["cover"] == [LINE]


@pytest.mark.parametrize(
    ("start", "end"),
    [("2026-11-12", "2026-11-20"), ("2026-10-01", "2026-11-10")],
    ids=["before the start date", "after the end date"],
)
def test_before_the_start_and_after_the_end_maya_cannot(built, cover, start, end):
    cover({**ON, "from": start, "to": end})
    maya = _signed_in("maya")
    abc = _abc(built)
    assert "ABC Corp" not in _ids(maya) and len(_ids(maya)) == 30
    for address in (f"/api/accounts/{abc}", f"/api/accounts/{abc}/ask", f"/api/accounts/{abc}/call-sheet", f"/api/accounts/{abc}/proof"):
        refused = maya.get(address)
        assert refused.status_code == 404, address
    refused = maya.post(f"/api/accounts/{abc}/notes", json={"text": "A call.", "day": LAST, "outcome": "", "review": LAST}, headers=FROM_THE_PAGE)
    assert refused.status_code == 404
    assert maya.get("/api/pipeline").json()["cover"] == [] and maya.get("/api/monday").json()["weeks"][-1]["cover"] == []
    assert not write_back.root().exists()


def test_both_dates_of_a_cover_count(built, cover):
    abc = _abc(built)
    for start, end in ((LAST, "2026-11-30"), ("2026-11-01", LAST), (LAST, LAST)):
        cover({**ON, "from": start, "to": end})
        assert _signed_in("maya").get(f"/api/accounts/{abc}").status_code == 200, (start, end)


def test_a_cover_is_not_passed_on(built, cover):
    # Maya covers Daniel, and Tom covers Maya: Tom opens Maya's companies, not Daniel's
    cover(ON, {"for": "maya", "by": "tom", "from": "2026-11-01", "to": "2026-11-14"})
    owners = _owners(built)
    tom = _signed_in("tom")
    seen = {owners[key] for key in _ids(tom).values()}
    assert seen == {"Tom Becker", "Maya Okafor"}
    assert len(_ids(_signed_in("maya"))) == 60


# ----------------------------------------------------------------------------- Write back


@pytest.fixture
def desk(built, monkeypatch):
    """The demonstration list with no note written, before and after the test."""
    monkeypatch.setenv("CALDER_AI", "off")
    assert not write_back.root().exists() and book.current_db() == built / "calder_abm.db"
    yield built
    monkeypatch.undo()
    if write_back.root().exists():
        shutil.rmtree(write_back.root())
    book.rebuild()
    assert book.current_db() == built / "calder_abm.db"


def test_a_note_maya_writes_on_a_covered_company_keeps_her_name(desk, cover):
    cover(ON)
    maya, daniel = _signed_in("maya"), _signed_in("daniel")
    abc = _abc(desk)
    saved = maya.post(f"/api/accounts/{abc}/notes", json={"text": "Called Jordan Hale while Daniel is away. Nothing new.", "day": LAST, "outcome": "", "review": LAST}, headers=FROM_THE_PAGE)
    assert saved.status_code == 200, saved.json()
    assert saved.json()["written"]["head"] == "Your note was saved, and the list was built again."
    # the note's file keeps who wrote it
    with (write_back.root() / "inbox" / "notes.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [(row["company_name"], row["author"]) for row in rows] == [("ABC Corp", "Maya Okafor")]
    # the page says who wrote it, and that she was covering; only she may take it back
    note = maya.get(f"/api/accounts/{abc}").json()["write"]["notes"][0]
    assert note["head"] == "November 11, 2026 · written at the firm by Maya Okafor, covering for Daniel Reyes" and note["mine"]
    his = daniel.get(f"/api/accounts/{abc}").json()["write"]["notes"][0]
    assert his["head"] == note["head"] and not his["mine"]
    # N27: Daniel sees at the top of his company's page that a colleague wrote a note, without opening Write back;
    # the colleague who wrote it is told nothing of her own note
    told = "Maya Okafor wrote a note on this company, dated November 11, 2026. It is under Write back what happened."
    assert told in daniel.get(f"/api/accounts/{abc}").json()["notes"] and told not in maya.get(f"/api/accounts/{abc}").json()["notes"]
    refused = daniel.delete(f"/api/accounts/{abc}/notes/{note['id']}?review={LAST}", headers=FROM_THE_PAGE)
    assert refused.status_code == 400 and refused.json() == {"problem": "Only the person who wrote a note can delete it."}
    gone = maya.delete(f"/api/accounts/{abc}/notes/{note['id']}?review={LAST}", headers=FROM_THE_PAGE)
    assert gone.status_code == 200 and gone.json()["written"]["head"] == "Your note was deleted, and the list was built again without it."
    assert told not in daniel.get(f"/api/accounts/{abc}").json()["notes"]


def test_without_a_cover_maya_cannot_write_on_daniels_company(built):
    conn = connect(built / "calder_abm.db")
    try:
        row = next(item for item in pipeline_rows(conn, LAST) if item["account_name"] == "ABC Corp")
        with pytest.raises(write_back.WriteBackError, match="only on a company you look after"):
            write_back.save(conn, access.find("maya"), row, [LAST], LAST, "A call.", LAST)
    finally:
        conn.close()
    assert not write_back.root().exists()


# ----------------------------------------------------------------------------- bad settings


@pytest.mark.parametrize(
    ("item", "said"),
    [
        ({**ON, "for": "dan"}, 'Cover 1 in config/roles.yaml names "dan", who is not one of the users in that file.'),
        ({**ON, "by": "nobody"}, 'Cover 1 in config/roles.yaml names "nobody", who is not one of the users in that file.'),
        ({**ON, "for": "hannah"}, "Cover 1 in config/roles.yaml names Hannah Weiss, who is not an account leader."),
        ({**ON, "by": "anne"}, "Cover 1 in config/roles.yaml names Anne Calder, who is not an account leader."),
        ({**ON, "by": "sam"}, "Cover 1 in config/roles.yaml names Sam Whitfield, who is not an account leader."),
        ({**ON, "from": "2026-12-14", "to": "2026-12-01"}, "Cover 1 in config/roles.yaml ends on December 1, 2026, before it starts on December 14, 2026."),
        ({**ON, "by": "daniel"}, "Cover 1 in config/roles.yaml names Daniel Reyes twice. A person cannot cover for themselves."),
        ({**ON, "to": "14 December"}, 'Cover 1 in config/roles.yaml has "14 December" as its "to" date. Write a date as YYYY-MM-DD'),
        ({key: value for key, value in ON.items() if key != "to"}, 'Cover 1 in config/roles.yaml has no "to".'),
        ({**ON, "until": "2026-12-14"}, 'Cover 1 in config/roles.yaml has "until", which is not one of for, by, from, to and reason.'),
    ],
    ids=["unknown leader", "unknown colleague", "marketing", "management", "data admin", "ends before it starts", "the same person", "a date in words", "no end", "a word it does not know"],
)
def test_a_cover_that_cannot_be_used_is_refused_when_the_settings_are_loaded(built, cover, capsys, item, said):
    cover(ON, item)
    with pytest.raises(access.CoverError) as found:
        access.covers()
    assert str(found.value).startswith(said.replace("Cover 1", "Cover 2"))
    # the service does not start with it, and says why in the same sentence
    with pytest.raises(access.CoverError):
        service.create_app()
    from server.__main__ import main

    assert main(["--port", "8808"]) == 1
    assert capsys.readouterr().out.strip() == str(found.value)


def test_dates_as_yaml_reads_them_are_accepted(cover):
    import datetime

    import yaml

    written = yaml.safe_load("cover:\n  - {for: daniel, by: maya, from: 2026-12-01, to: 2026-12-14, reason: holiday}\n")["cover"]
    assert isinstance(written[0]["from"], datetime.date)
    cover(*written)
    found = access.covers()
    assert [(item["for"]["name"], item["by"]["name"], item["from"], item["to"], item["reason"]) for item in found] == [("Daniel Reyes", "Maya Okafor", "2026-12-01", "2026-12-14", "holiday")]
    maya = access.find("maya")
    assert [access.covering(maya, day) != [] for day in ("2026-11-30", "2026-12-01", "2026-12-14", "2026-12-15")] == [False, True, True, False]


# ----------------------------------------------------------------------------- one function


CHECKS = {"visible", "may_open", "looks_after", "covered_owner", "may_ask", "may_write"}


def test_every_filter_by_owner_goes_through_access_with_the_date():
    """No page can forget the cover: every filter by owner is access.may_open (visible, ask.may_ask) or
    access.looks_after (write_back.may_write), and every call outside access.py passes the review date."""
    files = [PROJECT / "app.py", *sorted((PROJECT / "dashboard").rglob("*.py")), *sorted((PROJECT / "server").rglob("*.py"))]
    missing, own = [], []
    for path in files:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id if isinstance(node.func, ast.Name) else ""
            where = f"{path.relative_to(PROJECT)}:{node.lineno}"
            if name in CHECKS and len(node.args) + len(node.keywords) < 3:
                missing.append(where)
            if name == "owns" and path.name != "access.py":
                own.append(where)
    assert not missing, f"called without the review date: {missing}"
    assert not own, f"a filter by owner that skips the cover: {own}"


def test_the_streamlit_pages_honour_the_cover_too(built, cover, app_as):
    cover(ON)
    at = app_as("maya", page="Account")
    assert at.session_state["account"] == "ABC Corp"
    assert LINE in [box.value for box in at.info]
    assert "Account leader: Daniel Reyes" in "\n".join(row.value for row in at.main.markdown)


# ----------------------------------------------------------------------------- with the branches merged after it


def test_a_covering_colleagues_handover_sheet_holds_only_her_own_companies(built, cover):
    """The handover sheet (#56) hands over the leader's own companies. While Maya covers Daniel, Today shows her his
    companies too, but her sheet holds only hers: a cover is never passed on, and the service says the sheet is never
    anyone else's (found when merging #56 with #57)."""
    owners = _owners(built)
    daniels = {account_id for account_id, owner in owners.items() if owner == "Daniel Reyes"}
    before = _signed_in("maya").get(f"/api/monday/handover?review={LAST}").text
    cover(ON)
    maya = _signed_in("maya")
    assert "ABC Corp" in str(maya.get("/api/accounts").json())  # the cover holds on this date
    sheet = maya.get(f"/api/monday/handover?review={LAST}").text
    assert sheet == before and "ABC Corp" not in sheet and "Daniel Reyes" not in sheet
    # Daniel's own sheet does not change while he is covered
    daniel = _signed_in("daniel").get(f"/api/monday/handover?review={LAST}").text
    assert "ABC Corp" in daniel and "Maya Okafor" not in daniel and daniels


def test_what_went_back_names_the_covered_companies_with_their_owner(built, cover):
    """Start again's "What went back" (fixed in #55 to name only the person's own companies) reads the cover on the
    date the page shows after it, like every other filter by owner (found when merging #55 with #57)."""
    from dashboard.views import today

    gone = {"what": "'Week 1' was", "last_was": "2026-11-16", "last_now": LAST, "gone": [], "gone_rows": [], "changed": [
        {"name": "ABC Corp", "owner": "Daniel Reyes", "was": "Signed", "now": "Proposal", "step_was": "a", "step_now": "b"},
        {"name": "A Company Of Tom's", "owner": "Tom Becker", "was": "Stalled", "now": "Discovery", "step_was": "a", "step_now": "b"},
    ]}
    maya = access.find("maya")
    assert [item["name"] for item in today.went_back(gone, maya)["items"]] == []
    cover(ON)
    said = today.went_back(gone, maya)
    assert [item["name"] for item in said["items"]] == ["ABC Corp (Daniel Reyes)"]
    # the sentence gives the count of the others first since the wording of November 26, 2026 (dashboard/views/today.py),
    # so the colon is followed by the named companies; before the merge with it this read "1 of your company is
    # different now ... 1 other company"
    assert said["text"].endswith("2 companies on the firm's list are different now; 1 of them is yours:") and "Tom" not in str(said)
    # on a date the cover does not hold, Daniel's company is a count again
    assert today.went_back({**gone, "last_now": "2026-11-16"}, maya)["items"] == []


def _forecast_tab(client, account_id: str, review: str = LAST) -> dict:
    # the Forecast is an action with its own address since December 1, 2026 (it was a tab of Background and proof)
    reply = client.get(f"/api/accounts/{account_id}/forecast?review={review}")
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_a_covering_colleagues_forecast_adds_up_only_her_own_companies(built, cover):
    """The forecast (rule 34) adds up "Your companies". It was built on another branch than the cover, with the one
    filter by owner that skips it (access.owns), so the one-function test above failed when the two were joined on
    November 27, 2026. The decision, the same as for the handover sheet: while Maya covers Daniel she opens his
    companies, and each one's own forecast is hers to read, but her total stays her own companies'. A covered company
    is its owner's and is always said with the owner's name; a sum cannot say that, so it is not counted as hers.
    The quick repair (access.looks_after with the date) would have added Daniel's companies to "Your ... companies"
    without a word: this test fails on it."""
    from dashboard import forecast

    owners = _owners(built)
    abc = _abc(built)
    hers = next(key for key, owner in owners.items() if owner == "Maya Okafor")
    conn = connect(built / "calder_abm.db")
    try:
        open_now = forecast.chances(conn, LAST)
        names = {row["account_id"]: row["account_name"] for row in pipeline_rows(conn, LAST)}
    finally:
        conn.close()
    own = [key for key in open_now if owners.get(key) == "Maya Okafor"]
    his = [key for key in open_now if owners.get(key) == "Daniel Reyes"]
    assert len(own) > 1 and len(his) > 1  # each has open opportunities, so the three possible sums differ
    before = _forecast_tab(_signed_in("maya"), hers)
    daniel_before = _forecast_tab(_signed_in("daniel"), abc)
    assert before["totals"][0].startswith(f"Your {len(own)} companies with an open opportunity on this date: ")
    assert daniel_before["totals"][0].startswith(f"Your {len(his)} companies with an open opportunity on this date: ")

    cover(ON)
    maya = _signed_in("maya")
    assert "ABC Corp (Daniel Reyes)" in str(maya.get("/api/accounts").json())  # the cover holds on this date
    # on her own company the tab is word for word what it was
    assert _forecast_tab(maya, hers) == before
    # on a covered company the page works: the chance and what moved it are the company's own, as Daniel reads them
    covered = _forecast_tab(maya, abc)
    daniel = _forecast_tab(_signed_in("daniel"), abc)
    assert daniel == daniel_before  # being covered changes nothing for him
    for part in ("title", "tag", "line", "empty", "moved", "moved_note", "unseen", "not", "forward", "how"):
        assert covered[part] == daniel[part], part
    assert covered["line"].endswith("that ABC Corp signs by May 10, 2027.")
    # the totals are hers alone: not his, and not the two added up under "Your"
    assert covered["totals_title"] == "Your companies" and covered["totals"] == before["totals"]
    assert covered["totals"][0] != daniel["totals"][0] and f"Your {len(own) + len(his)} companies" not in str(covered)
    # the practice's line is a count for everyone who sees the practice's totals, the same for both
    assert covered["totals"][1] == daniel["totals"][1] and covered["totals"][1].startswith("Across the practice, ")
    # no company is named but the one the page is about, so none she may not open
    said = str(covered)
    assert [name for name in names.values() if name in said] == ["ABC Corp"]
    # on a review date the cover does not hold, the covered company's tab is refused like the rest of its page
    assert maya.get(f"/api/accounts/{abc}/proof?review=2026-05-12").status_code == 404


def test_the_forecast_tab_of_a_cover_that_is_passed_on_names_nothing_of_the_third_leader(built, cover):
    """Maya covers Daniel and Tom covers Maya: Tom opens Maya's companies and never Daniel's, on the Forecast tab too."""
    cover(ON, {"for": "maya", "by": "tom", "from": "2026-11-01", "to": "2026-11-14"})
    owners = _owners(built)
    hers = next(key for key, owner in owners.items() if owner == "Maya Okafor")
    tom = _signed_in("tom")
    assert tom.get(f"/api/accounts/{_abc(built)}/proof?review={LAST}").status_code == 404
    tab = _forecast_tab(tom, hers)
    own = _forecast_tab(tom, next(key for key, owner in owners.items() if owner == "Tom Becker"))
    assert tab["totals"] == own["totals"] and tab["totals_title"] == "Your companies"
