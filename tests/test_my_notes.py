"""My notes: an account leader's own notes on one of their own companies (dashboard/my_notes.py), the line on their
call sheet, and "Tidy with AI" (dashboard/tidy.py). They are private to the person who wrote them, and no rule, count
or page of the list reads them. No network: the test client talks to the service in this process, and a function
stands in for the model (never a saved answer: there is none for this button)."""

from __future__ import annotations

import json
import re
import shutil
import warnings
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT
from dashboard import access, my_notes, tidy
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
LAST = "2026-11-11"
MODEL = "google:stand-in"
USAGE = {"input": 400, "output": 60, "cache_read": 0, "cache_write": 0, "thinking": 0}
SAVED_ONLY = "Saved answers only on this computer: nothing new is sent to the AI."
AFTER = "Nothing more was sent and nothing was saved; your notes are as they were."


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(client) -> dict[str, str]:
    return {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}


@pytest.fixture
def kept(built):
    """The folder of the notes, beside the test data (never the project's own), empty before and after."""
    folder = my_notes.folder()
    assert built in folder.parents and PROJECT / "my-notes" != folder
    shutil.rmtree(folder, ignore_errors=True)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def daniel(kept):
    return _signed_in("daniel")


def _add(client, company: str, text: str):
    return client.post(f"/api/accounts/{company}/my-notes", json={"text": text, "review": LAST}, headers=FROM_THE_PAGE)


def _box(client, company: str) -> dict:
    return client.get(f"/api/accounts/{company}/my-notes").json()["my_notes"]


# ----------------------------------------------------------------------------- saving, editing, deleting


def test_daniel_adds_edits_and_deletes_his_own_notes_newest_first(daniel, kept):
    abc = _ids(daniel)["ABC Corp"]
    box = _box(daniel, abc)
    # the box before any note: its words are Python's, and nothing about the AI is said where there is no note
    assert (box["title"], box["private"], box["empty"]) == ("My notes", "Only you see these. They count for nothing: no rule reads them.", "No note on this company yet.")
    assert box["notes"] == [] and box["ai"] is None and box["ai_line"] == "" and box["problem"] == ""
    assert box["form"] == {"label": "Add a note", "placeholder": "CFO prefers calls in the morning", "button": "Add", "busy": "Saving…", "max_chars": 500}
    # A7: what the box says once a change is done (shown, and said through the page's live region)
    assert box["said"] == {"add": "Your note was added.", "save": "Your note was saved.", "delete": "Your note was deleted."}
    assert not kept.exists()  # looking writes nothing

    first = _add(daniel, abc, "  CFO prefers calls\n in the morning ")
    assert first.status_code == 200
    second = _add(daniel, abc, "Ask about the audit committee date").json()["my_notes"]
    # newest first, each with its date (the date on the computer, which the tests fix), on one line
    assert [(note["text"], note["date"], note["tag"]) for note in second["notes"]] == [
        ("Ask about the audit committee date", "November 11, 2026", ""),
        ("CFO prefers calls in the morning", "November 11, 2026", ""),
    ]
    assert _box(daniel, abc) == second

    # the file: one for the person, beside the data and outside supplied/, written whole (no half-written file left)
    assert [path.name for path in kept.iterdir()] == ["daniel.json"] and "supplied" not in kept.parts
    on_disk = json.loads((kept / "daniel.json").read_text(encoding="utf-8"))
    assert on_disk["person"] == "daniel" and [note["company"] for note in on_disk["notes"]] == [abc, abc]

    # edit: other words, and the date says so
    old = second["notes"][1]["id"]
    edited = daniel.post(f"/api/accounts/{abc}/my-notes/{old}", json={"text": "CFO prefers calls before 10", "review": LAST}, headers=FROM_THE_PAGE).json()["my_notes"]
    assert edited["notes"][1] == {"id": old, "text": "CFO prefers calls before 10", "date": "November 11, 2026 · edited November 11, 2026", "tag": ""}
    # delete
    left = daniel.delete(f"/api/accounts/{abc}/my-notes/{old}", headers=FROM_THE_PAGE).json()["my_notes"]
    assert [note["text"] for note in left["notes"]] == ["Ask about the audit committee date"]
    again = daniel.delete(f"/api/accounts/{abc}/my-notes/{old}", headers=FROM_THE_PAGE)
    assert again.status_code == 400 and again.json() == {"problem": "That note is no longer there."}

    # what is refused, one sentence each, and nothing is written
    before = (kept / "daniel.json").read_bytes()
    for text, problem in (("   ", "Type a note first."), ("x" * 501, "The note is 501 characters long. Keep it under 500.")):
        refused = _add(daniel, abc, text)
        assert refused.status_code == 400 and refused.json() == {"problem": problem}
    # a change needs the page's own header, like every change
    assert daniel.post(f"/api/accounts/{abc}/my-notes", json={"text": "x", "review": LAST}).status_code == 403
    assert (kept / "daniel.json").read_bytes() == before

    # a note on one company is not on another
    other = _ids(daniel)["Golden Glen Clinics"]
    assert _box(daniel, other)["notes"] == []


def test_a_company_keeps_at_most_the_settings_number_of_notes(daniel, monkeypatch):
    monkeypatch.setitem(load_all()["my_notes"], "max_notes", 2)
    abc = _ids(daniel)["ABC Corp"]
    _add(daniel, abc, "one")
    full = _add(daniel, abc, "two").json()["my_notes"]
    assert full["form"] is None and full["full"] == "This company has 2 notes of yours, which is the most kept. Delete one first."
    assert _add(daniel, abc, "three").json() == {"problem": full["full"]}


# ----------------------------------------------------------------------------- privacy


def test_nobody_else_is_handed_a_persons_notes(daniel, kept, monkeypatch):
    """Management, another account leader, a colleague who covers, and another role: none sees Daniel's notes, on
    the box or on a call sheet, and none can change them."""
    abc = _ids(daniel)["ABC Corp"]
    note = _add(daniel, abc, "CFO prefers calls in the morning").json()["my_notes"]["notes"][0]
    before = (kept / "daniel.json").read_bytes()
    assert "CFO prefers calls in the morning" in daniel.get(f"/api/accounts/{abc}/call-sheet").text
    # the same sheet as data (look B draws it as a drawer; dashboard/views/sheet.py): his notes, for him alone
    own = daniel.get(f"/api/accounts/{abc}/sheet").json()["own"]
    assert own["title"] == "Your own notes" and [item["text"] for item in own["notes"]] == ["CFO prefers calls in the morning"]

    # management opens the company and gets no box and no line on the sheet; a change is refused
    anne = _signed_in("anne")
    assert anne.get(f"/api/accounts/{abc}/my-notes").json() == {"my_notes": None}
    sheet = anne.get(f"/api/accounts/{abc}/call-sheet")
    assert sheet.status_code == 200 and "CFO prefers" not in sheet.text and "Your own notes" not in sheet.text
    as_data = anne.get(f"/api/accounts/{abc}/sheet")
    assert as_data.status_code == 200 and as_data.json()["own"] is None and "CFO prefers" not in as_data.text
    for refused in (
        _add(anne, abc, "mine"),
        anne.post(f"/api/accounts/{abc}/my-notes/{note['id']}", json={"text": "changed"}, headers=FROM_THE_PAGE),
        anne.delete(f"/api/accounts/{abc}/my-notes/{note['id']}", headers=FROM_THE_PAGE),
        anne.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE),
    ):
        assert refused.status_code == 403 and refused.json() == {"problem": "Your own notes are kept only on your own companies."}

    # another account leader: the company is not hers, as on every address of a company
    maya = _signed_in("maya")
    for answer in (
        maya.get(f"/api/accounts/{abc}/my-notes"),
        _add(maya, abc, "mine"),
        maya.delete(f"/api/accounts/{abc}/my-notes/{note['id']}", headers=FROM_THE_PAGE),
        maya.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE),
    ):
        assert answer.status_code == 404 and answer.json() == {"problem": "That company is not one of yours, or it is not on the list on this date."}

    # the same colleague while she covers for Daniel: she opens the company, and still sees and changes none of his
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-01", "to": "2026-11-30", "reason": "holiday"}])
    assert maya.get(f"/api/accounts/{abc}").status_code == 200
    assert maya.get(f"/api/accounts/{abc}/my-notes").json() == {"my_notes": None}
    covered = maya.get(f"/api/accounts/{abc}/call-sheet").text
    assert "Covering for Daniel Reyes" in covered and "CFO prefers" not in covered and "Your own notes" not in covered
    covered_data = maya.get(f"/api/accounts/{abc}/sheet")
    assert covered_data.json()["own"] is None and "CFO prefers" not in covered_data.text and covered_data.json()["cover"] == ["Covering for Daniel Reyes until November 30, 2026"]
    assert _add(maya, abc, "mine").status_code == 403
    # her own notes on her own company are hers: a file of her own, and Daniel's is as it was
    monkeypatch.setitem(load_all()["roles"], "cover", [])
    own = next(iter(_ids(maya).values()))
    assert _add(maya, own, "Mine alone").status_code == 200
    assert sorted(path.name for path in kept.iterdir()) == ["daniel.json", "maya.json"]
    assert "Mine alone" not in (kept / "daniel.json").read_text() and (kept / "daniel.json").read_bytes() == before
    assert all(note["text"] != "Mine alone" for company in _ids(daniel).values() for note in _box(daniel, company)["notes"])

    # a role without the page, and nobody signed in
    assert _signed_in("hannah").get(f"/api/accounts/{abc}/my-notes").status_code == 403
    assert TestClient(service.create_app(), base_url=HOME).get(f"/api/accounts/{abc}/my-notes").status_code == 401


def test_a_file_that_names_another_person_is_not_read_as_ones_own(daniel, kept):
    abc = _ids(daniel)["ABC Corp"]
    _add(daniel, abc, "CFO prefers calls in the morning")
    shutil.copy(kept / "daniel.json", kept / "maya.json")  # copied by hand to another person's name
    maya = _signed_in("maya")
    own = next(iter(_ids(maya).values()))
    box = _box(maya, own)
    assert box["notes"] == [] and "it names another person" in box["problem"] and "CFO prefers" not in json.dumps(box)


# ----------------------------------------------------------------------------- a damaged file


@pytest.mark.parametrize(
    ("damage", "why"),
    [
        (lambda text: text[: len(text) // 2], "is not what this page writes"),
        (lambda text: "", "it is empty"),
        (lambda text: text.replace('"version": 1', '"version": 7'), "it is not a file of notes as this page writes it"),
        (lambda text: re.sub(r'"written": "[^"]+"', '"written": "11/11/2026"', text), "note 1 has a date that is not written as YYYY-MM-DD"),
        (lambda text: text.replace('"tidied": ""', '"tidied": "", "stage": "Signed"'), "note 1 does not have the 6 values this page writes"),
    ],
)
def test_a_damaged_file_is_said_in_one_sentence_and_never_written_over(daniel, kept, damage, why):
    abc = _ids(daniel)["ABC Corp"]
    note = _add(daniel, abc, "CFO prefers calls in the morning").json()["my_notes"]["notes"][0]
    path = kept / "daniel.json"
    path.write_text(damage(path.read_text(encoding="utf-8")), encoding="utf-8")
    damaged = path.read_bytes()

    box = _box(daniel, abc)
    assert box["notes"] == [] and box["form"] is None and box["ai"] is None
    said = box["problem"]
    # the file is named by its place in the data folder; the folder's path on this computer is not on the page
    assert said.startswith("Your own notes are not shown and none is saved, because the file my-notes/daniel.json cannot be read (") and why in said
    assert str(kept) not in said and str(kept.parent) not in said and "/" not in said.replace("my-notes/daniel.json", "").replace("YYYY-MM-DD", "")
    assert said.endswith("; nothing in it was changed.") and said.count(". ") == 0  # one sentence
    # no Add, Save, Delete or Use this writes over it; each says the same sentence
    for refused in (
        _add(daniel, abc, "another"),
        daniel.post(f"/api/accounts/{abc}/my-notes/{note['id']}", json={"text": "changed"}, headers=FROM_THE_PAGE),
        daniel.delete(f"/api/accounts/{abc}/my-notes/{note['id']}", headers=FROM_THE_PAGE),
        daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE),
    ):
        assert refused.status_code == 400 and refused.json() == {"problem": said}
    assert path.read_bytes() == damaged and [item.name for item in kept.iterdir()] == ["daniel.json"]
    # the rest of the company's page, and the call sheet without the notes, work on
    assert daniel.get(f"/api/accounts/{abc}").status_code == 200
    sheet = daniel.get(f"/api/accounts/{abc}/call-sheet")
    assert sheet.status_code == 200 and "Your own notes" not in sheet.text


def test_a_write_that_fails_leaves_the_notes_as_they_were(daniel, kept, monkeypatch):
    abc = _ids(daniel)["ABC Corp"]
    _add(daniel, abc, "CFO prefers calls in the morning")
    before = (kept / "daniel.json").read_bytes()
    import os

    def full(_from, _to):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", full)
    refused = _add(daniel, abc, "another")
    assert refused.status_code == 400 and refused.json()["problem"].startswith("The disk is full, so your note was not saved.")
    monkeypatch.undo()
    assert (kept / "daniel.json").read_bytes() == before and [item.name for item in kept.iterdir()] == ["daniel.json"]


# ----------------------------------------------------------------------------- no rule reads them


def _rows(conn, sql: str) -> list:
    return sorted(repr(tuple(row)) for row in conn.execute(sql).fetchall())


def test_no_rule_reads_them_the_list_built_with_notes_is_the_same_list(built, messy, daniel, kept, tmp_path):
    """The list built again while notes are on the disk, with words the phrase list knows ("verbal yes", "signed"), is
    the list built without them, table for table and row for row: every table a build writes."""
    from calder_abm.db import connect
    from calder_abm.pipeline import _build

    ids = _ids(daniel)
    for name, text in (("ABC Corp", "They gave a verbal yes. The engagement letter is signed. The budget is frozen."), ("Golden Glen Clinics", "They declined. Legal is reviewing the terms.")):
        assert _add(daniel, ids[name], text).status_code == 200
    assert (kept / "daniel.json").exists()
    cfg = load_all()
    _build(built / "raw", tmp_path / "with.db", "messy", list(cfg["scenario"]["review_dates"]), cfg)
    other = connect(tmp_path / "with.db")
    try:
        from calder_abm import evaluate

        evaluate.run(other)  # as the pipeline does for the list that comes with the project
        other.commit()
        names = [row[0] for row in messy.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        assert names == [row[0] for row in other.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        assert {"account_assessments", "decision_evidence", "statements", "recommendations", "signals", "contacts", "stage_history", "records", "raw_records"} <= set(names)
        for name in names:
            if name == "pipeline_runs":  # when the build ran: the one thing that differs between any two builds
                runs = lambda conn: [tuple(row)[:2] + tuple(row)[3:] for row in conn.execute("SELECT * FROM pipeline_runs")]  # noqa: E731
                assert runs(messy) == runs(other)
                continue
            assert _rows(messy, f"SELECT * FROM {name}") == _rows(other, f"SELECT * FROM {name}"), name
        for table in names:  # and no word of a note is anywhere in the list
            for row in other.execute(f"SELECT * FROM {table}"):
                assert "The engagement letter is signed. The budget is frozen." not in repr(tuple(row)), table
    finally:
        other.close()


def test_no_page_of_the_list_changes_when_a_note_is_added(daniel):
    """Today, Pipeline, For the partners, the company's page, its proof (the forecast and the way of working are tabs
    of it) and Ask's box answer the same before and after a note in words the phrase list knows."""
    abc = _ids(daniel)["ABC Corp"]
    addresses = ["/api/monday", "/api/pipeline", "/api/partners", "/api/accounts", f"/api/accounts/{abc}", f"/api/accounts/{abc}/proof", f"/api/accounts/{abc}/ask"]
    before = {address: daniel.get(address).json() for address in addresses}
    assert _add(daniel, abc, "They gave a verbal yes. The engagement letter is signed.").status_code == 200
    for address in addresses:
        assert daniel.get(address).json() == before[address], address
    anne = _signed_in("anne")
    assert "verbal yes. The engagement" not in anne.get("/api/overview").text + anne.get("/api/pipeline").text


def test_nothing_of_the_rules_or_the_other_pages_names_the_notes():
    """A reading of the code: no module of calder_abm/ (the intake, the rules, the build) and no other module of the
    pages imports the notes or names their folder. The loader and the build stamp only name the settings file."""
    allowed = {
        PROJECT / "dashboard" / "my_notes.py",
        PROJECT / "dashboard" / "tidy.py",
        PROJECT / "dashboard" / "views" / "my_notes.py",
        PROJECT / "dashboard" / "call_sheet.py",  # prints what it is handed (own), and imports nothing of them
        PROJECT / "server" / "app.py",
        # the search (finding N14): it reads the notes of the person signed in only (my_notes.read, my_notes.may_keep);
        # tests/test_search_questions.py asks as the other leaders, management and a colleague who covers
        PROJECT / "dashboard" / "views" / "search.py",
    }
    for folder in ("calder_abm", "dashboard", "server"):
        for path in sorted((PROJECT / folder).rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            if path in allowed:
                continue
            if path.name in ("config_loader.py", "db.py") and folder == "calder_abm":
                text = text.replace('"my_notes",', "").replace('"my_notes.yaml"', "")
            assert "my_notes" not in text and "my-notes" not in text and "import tidy" not in text and "dashboard.tidy" not in text, path
    sheet = (PROJECT / "dashboard" / "call_sheet.py").read_text(encoding="utf-8")
    assert "import my_notes" not in sheet and "from dashboard import my_notes" not in sheet
    # the folder is a setting, never under supplied/ (which the intake reads and Start again clears)
    assert load_all()["my_notes"]["folder"] == "my-notes"
    from calder_abm.db import _NOT_IN_BUILD

    assert "my_notes.yaml" in _NOT_IN_BUILD


def test_start_again_leaves_a_persons_own_notes(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    assert _add(client, abc, "CFO prefers calls in the morning").status_code == 200
    assert client.post("/api/monday/package", json={"name": "2026-11-16 Week 1.xlsx"}, headers=FROM_THE_PAGE).status_code == 200
    # the sentence under Start again says what it does: the added files and the notes written back go, My notes stay
    # (the tester's week of November 28, 2026: it said "every note written here", and My notes were still there)
    said = client.get("/api/monday").json()["today"]["start_again"]["text"]
    assert said == (
        "1 data set was added to the list. Starting again takes every added file and every note written back on a company's page off the list. "
        "Your own notes (My notes) stay on their companies. The demonstration list is not touched."
    )
    assert load_all()["my_notes"]["words"]["title"] in said  # the sentence names the box by its own title
    from dashboard.views import today

    assert "every note written here" not in today.way_back(access.find("daniel"))["text"] and "Your own notes (My notes) stay on their companies." in today.way_back(access.find("daniel"))["text"]
    assert client.post("/api/monday/start-again", headers=FROM_THE_PAGE).status_code == 200
    assert [note["text"] for note in _box(client, abc)["notes"]] == ["CFO prefers calls in the morning"]


def test_a_note_of_ones_own_and_a_note_written_back_carry_the_same_day(presenting_computer, monkeypatch):
    """One rule for both (the tester's week of November 28, 2026: a note written back was dated November 30, the
    review date, and a note of one's own written the same minute December 2, the computer's date). Both carry the
    list's last review date, the day every page shows. Here the computer says November 14 and the list November 11."""
    monkeypatch.delenv("CALDER_SIGN_IN")
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    page = client.get(f"/api/accounts/{abc}").json()
    assert page["review"] == "2026-11-11" and page["write"]["form"]["day"] == "2026-11-11"  # the day Write back offers
    assert _add(client, abc, "CFO prefers calls in the morning").status_code == 200
    assert [note["written"] for note in my_notes.read(access.find("daniel"))] == [page["write"]["form"]["day"]]
    assert _box(client, abc)["notes"][0]["date"] == "November 11, 2026"
    # the list cannot be read: the note is still kept, dated by the computer
    monkeypatch.setattr("dashboard.book.current_db", lambda *_a, **_k: presenting_computer / "nowhere" / "none.db")
    assert my_notes._today() == "2026-11-14"


# ----------------------------------------------------------------------------- the call sheet


def test_the_call_sheet_prints_your_own_notes_after_the_step(daniel):
    abc = _ids(daniel)["ABC Corp"]
    plain = daniel.get(f"/api/accounts/{abc}/call-sheet").text
    assert "Your own notes" not in plain  # none yet: the sheet is as it was
    _add(daniel, abc, "CFO prefers calls in the morning")
    _add(daniel, abc, "Mind <b>the</b> audit committee & its date")
    sheet = daniel.get(f"/api/accounts/{abc}/call-sheet").text
    step, own, records = sheet.index('<p class="label">The next step</p>'), sheet.index("<h2>Your own notes</h2>"), sheet.index("The records behind this step")
    assert step < own < records
    assert "<li>Mind &lt;b&gt;the&lt;/b&gt; audit committee &amp; its date" in sheet and "<b>the</b>" not in sheet  # text, never markup
    assert sheet.index("Mind &lt;b&gt;") < sheet.index("CFO prefers calls in the morning")  # newest first
    assert "(November 11, 2026)" in sheet and "Only you see these; they count for nothing in the rules." in sheet
    # nothing else on the sheet is different
    lines = lambda text: [line for line in text.splitlines() if line.strip()]  # noqa: E731
    assert lines(re.sub(r'<section class="own">.*?</section>', "", sheet, flags=re.S)) == lines(plain)


# ----------------------------------------------------------------------------- Tidy with AI, with a stand-in


def _good(body: str) -> dict:
    """A tidier version of the agreed shape, written from every note given: the first two notes become one."""
    sent = re.findall(r"^(\d+)\. (.*)$", body, re.MULTILINE)
    return {"notes": [{"text": "Call the CFO in the morning, before 10.", "from": [1, 2]}, *[{"text": text, "from": [int(number)]} for number, text in sent[2:]]]}


@pytest.fixture
def model(monkeypatch):
    """A stand-in for the model behind the service: what it was sent is kept, and its answer is made by make."""
    seen: list[str] = []
    box = {"make": lambda body: json.dumps(_good(body))}

    def answer(_model, payload, _client, _sleeper=None):
        seen.append(payload)
        return box["make"](payload), dict(USAGE), "STOP"

    ready = {"ready": True, "model": MODEL, "why": ""}
    monkeypatch.setattr(tidy, "state", lambda: ready)
    monkeypatch.setattr(tidy.ask, "model_id", lambda cfg=None: MODEL)
    monkeypatch.setattr(tidy, "_key_for", lambda _model, _cfg: "a-stand-in-not-a-key")
    monkeypatch.setattr(tidy, "_model_settings", lambda _cfg, _model: {"price_per_million": {"input": 0.5, "output": 3.0}, "reasoning": {}})
    monkeypatch.setattr(tidy.ask, "_prices", lambda _cfg, _model: {"input": 0.5, "output": 3.0})
    monkeypatch.setattr(tidy, "live_client", lambda _model, _key: object())
    monkeypatch.setattr(tidy, "request_for", lambda _model, _instructions, body, _schema, _tokens, _reasoning: body)
    monkeypatch.setattr(tidy, "call_model", answer)
    box["seen"] = seen
    return box


def _three(client, abc: str) -> None:
    for text in ("Ask Jordan Hale about the audit committee date 14 Dec", "cfo likes calls b4 10", "CFO prefers calls in the morning - ABC Corp"):
        assert _add(client, abc, text).status_code == 200


def test_no_name_of_the_firms_own_people_is_sent(daniel, model, kept):
    """The leader's own name, typed in a note, and a colleague's are replaced like the names on file (the security
    test of November 28, 2026, finding 4), and the draft shows them again."""
    abc = _ids(daniel)["ABC Corp"]
    for text in ("cfo likes calls b4 10", "CFO prefers calls in the morning", "Jordan Hale of ABC Corp wants Daniel Reyes to ring before ten, or MAYA OKAFOR while he is away"):
        assert _add(daniel, abc, text).status_code == 200
    # the stand-in gives every note back as it was sent, marks and all
    model["make"] = lambda body: json.dumps({"notes": [{"text": text, "from": [int(number)]} for number, text in re.findall(r"^(\d+)\. (.*)$", body, re.MULTILINE)]})
    draft = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True, "review": LAST}, headers=FROM_THE_PAGE).json()["draft"]
    assert len(model["seen"]) == 1
    sent = model["seen"][0]
    assert not [user["name"] for user in access.users() if user["name"].lower() in sent.lower()]
    assert "Jordan Hale" not in sent and "ABC Corp" not in sent
    assert re.fullmatch(r"Notes:\n1\. \[Name \d\] of \[Name \d\] wants \[Name \d\] to ring before ten, or \[Name \d\] while he is away\n2\. CFO prefers calls in the morning\n3\. cfo likes calls b4 10", sent), sent
    assert draft["status"] == "draft" and draft["notes"][0]["text"] == "Jordan Hale of ABC Corp wants Daniel Reyes to ring before ten, or Maya Okafor while he is away"


def test_the_button_shows_its_cost_and_nothing_is_sent_before_the_press(daniel, model, kept):
    abc = _ids(daniel)["ABC Corp"]
    assert _box(daniel, abc)["ai"] is None  # no note, nothing to tidy: no button
    _three(daniel, abc)
    box = _box(daniel, abc)
    assert re.fullmatch(r"Tidy with AI \(about \$0\.\d{3}\)", box["ai"]["button"]) and box["ai_line"] == ""
    assert box["ai"]["help"] == f"Sends only these notes to {MODEL}, with the names on file replaced. Nothing is sent before you press."
    # opening the page, adding, editing and deleting sent nothing; a request without the press sends nothing either
    assert model["seen"] == []
    unpressed = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": False}, headers=FROM_THE_PAGE).json()["draft"]
    assert unpressed["status"] == "unavailable" and model["seen"] == []

    before = (kept / "daniel.json").read_bytes()
    draft = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True, "review": LAST}, headers=FROM_THE_PAGE).json()["draft"]
    # what was sent: the words of his notes on this company with the names on file replaced, and nothing else
    assert model["seen"] == ["Notes:\n1. CFO prefers calls in the morning - [Name 2]\n2. cfo likes calls b4 10\n3. Ask [Name 1] about the audit committee date 14 Dec"]
    assert "ABC Corp" not in model["seen"][0] and "Jordan Hale" not in model["seen"][0] and "Proposal" not in model["seen"][0]
    # the draft beside the original: the names put back, each note with the date of the newest note it was written from
    assert (draft["status"], draft["tag"], draft["title"], draft["use"], draft["leave"]) == ("draft", "Draft", "A tidier version", "Use this", "Leave my notes as they are")
    assert [(note["text"], note["date"], note["tag"]) for note in draft["notes"]] == [
        ("Call the CFO in the morning, before 10.", "November 11, 2026", "Tidied with AI"),
        ("Ask Jordan Hale about the audit committee date 14 Dec", "November 11, 2026", "Tidied with AI"),
    ]
    assert re.fullmatch(rf"Written by {re.escape(MODEL)} just now, for about \$0\.\d{{4}}\. Your notes are unchanged until you press Use this\.", draft["line"])
    # nothing was written: the notes are as they were, and no answer is saved anywhere
    assert (kept / "daniel.json").read_bytes() == before and not (kept.parent / "ai_answers" / "tidy.jsonl").exists()
    assert [path.name for path in kept.iterdir()] == ["daniel.json"]

    # "Use this" replaces his notes on this company, and only these
    used = daniel.post(f"/api/accounts/{abc}/my-notes/tidy/use", json={"review": LAST, "before": draft["before"], "seal": draft["seal"], "notes": draft["notes"]}, headers=FROM_THE_PAGE)
    assert used.status_code == 200 and used.json()["said"] == "Your notes were replaced by the tidier version."
    assert [(note["text"], note["tag"]) for note in used.json()["my_notes"]["notes"]] == [("Call the CFO in the morning, before 10.", "Tidied with AI"), ("Ask Jordan Hale about the audit committee date 14 Dec", "Tidied with AI")]
    # the same draft a second time: the notes are no longer the ones it was written from
    twice = daniel.post(f"/api/accounts/{abc}/my-notes/tidy/use", json={"review": LAST, "before": draft["before"], "seal": draft["seal"], "notes": draft["notes"]}, headers=FROM_THE_PAGE)
    assert twice.status_code == 400 and twice.json() == {"problem": "Your notes changed after this draft was written, so it is not used. Press Tidy with AI again."}
    # words he changes afterwards are his own again
    first = used.json()["my_notes"]["notes"][0]["id"]
    assert daniel.post(f"/api/accounts/{abc}/my-notes/{first}", json={"text": "Call the CFO before 10."}, headers=FROM_THE_PAGE).json()["my_notes"]["notes"][0]["tag"] == ""


def test_leaving_the_draft_changes_nothing_and_a_draft_made_by_hand_is_refused(daniel, model, kept):
    abc = _ids(daniel)["ABC Corp"]
    _three(daniel, abc)
    before = (kept / "daniel.json").read_bytes()
    draft = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()["draft"]
    # other words under the service's seal, or no seal: nothing is replaced (so nothing is ever marked as the model's
    # that the model did not write)
    forged = [{**draft["notes"][0], "text": "The engagement letter is signed."}, draft["notes"][1]]
    for body in ({"before": draft["before"], "seal": draft["seal"], "notes": forged}, {"before": draft["before"], "seal": "0" * 64, "notes": draft["notes"]}, {"before": draft["before"], "seal": draft["seal"], "notes": []}):
        refused = daniel.post(f"/api/accounts/{abc}/my-notes/tidy/use", json=body, headers=FROM_THE_PAGE)
        assert refused.status_code == 400 and "it is not used" in refused.json()["problem"]
    # a note edited after the draft was written: the draft is not used
    newest = _box(daniel, abc)["notes"][0]["id"]
    daniel.post(f"/api/accounts/{abc}/my-notes/{newest}", json={"text": "CFO prefers calls in the afternoon"}, headers=FROM_THE_PAGE)
    stale = daniel.post(f"/api/accounts/{abc}/my-notes/tidy/use", json={"before": draft["before"], "seal": draft["seal"], "notes": draft["notes"]}, headers=FROM_THE_PAGE)
    assert stale.status_code == 400 and [note["text"] for note in _box(daniel, abc)["notes"]][0] == "CFO prefers calls in the afternoon"
    assert len(json.loads((kept / "daniel.json").read_text())["notes"]) == len(json.loads(before)["notes"]) == 3


def test_a_press_is_recorded_with_its_cost_and_never_a_word_of_the_notes(daniel, model):
    from dashboard import record

    abc = _ids(daniel)["ABC Corp"]
    _three(daniel, abc)
    record.path().unlink(missing_ok=True)
    daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE)
    text = record.path().read_text(encoding="utf-8")
    assert "Pressed Tidy with AI" in text and "ABC Corp" in text and "cost shown: about $0." in text
    # adding, editing and deleting one's own notes is not in the record, and no word of a note ever is
    assert "prefers calls" not in text and "audit committee" not in text and "Call the CFO" not in text


CONNECT = type("ConnectError", (Exception,), {})
TIMEOUT = type("ReadTimeout", (Exception,), {})


class _Refused(Exception):
    status_code = 429


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (CONNECT("[Errno 111] Connection refused"), "The AI could not be reached: this computer may be offline."),
        (_Refused("RESOURCE_EXHAUSTED https://provider.example/quota key-name"), "The AI service refused the request or is busy."),
        (TIMEOUT("The read operation timed out"), "The AI did not answer within 30 seconds."),
    ],
)
def test_a_call_that_fails_is_one_calm_sentence_and_the_notes_are_as_they_were(daniel, model, kept, error, said):
    abc = _ids(daniel)["ABC Corp"]
    _three(daniel, abc)
    before = (kept / "daniel.json").read_bytes()

    def down(_body):
        raise error

    model["make"] = down
    reply = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE)
    # the words spf3-ai wrote for every AI place (config/ask.yaml, ai_failed), then what was not done here
    assert reply.status_code == 200 and reply.json() == {"draft": {"status": "failed", "why": f"{said} {AFTER}"}}
    assert type(error).__name__ not in reply.text and str(error) not in reply.text and "https://" not in reply.text
    assert (kept / "daniel.json").read_bytes() == before


def test_a_draft_that_fails_the_check_is_asked_once_more_and_then_not_shown(daniel, model, kept):
    abc = _ids(daniel)["ABC Corp"]
    _three(daniel, abc)
    before = (kept / "daniel.json").read_bytes()
    # a number that is in no note, a note that was dropped, a name mark that was not given, markup, a longer text,
    # another shape, and an answer cut off: none is shown
    bad = [
        {"notes": [{"text": "Call the CFO before 9.", "from": [1, 2, 3]}]},
        {"notes": [{"text": "Call the CFO in the morning.", "from": [1, 2]}]},
        {"notes": [{"text": "Ask [Name 9] about the date.", "from": [1, 2, 3]}]},
        {"notes": [{"text": "**Call** the CFO in the morning.", "from": [1, 2, 3]}]},
        {"notes": [{"text": "Call the CFO in the morning. " + "The client is very likely to sign soon. " * 6, "from": [1, 2, 3]}]},
        {"notes": [{"text": "Call the CFO.", "from": [1, 2, 3], "stage": "Signed"}]},
        {"notes": [{"text": "Call the CFO.", "from": [1, 2]}, {"text": "a", "from": [3]}, {"text": "b", "from": [3]}, {"text": "c", "from": [3]}]},
        '{"notes": [{"text": "Call the CFO in the mor',
    ]
    for answer in bad:
        model["seen"].clear()
        model["make"] = lambda _body, answer=answer: answer if isinstance(answer, str) else json.dumps(answer)
        reply = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()
        assert reply == {"draft": {"status": "failed", "why": f"The AI's answer came back cut off or did not pass the check, so it is not used. {AFTER}"}}, answer
        # asked once more, saying what was wrong; the cost on the button counted both tries
        assert len(model["seen"]) == 2 and "Your last answer was not accepted: " in model["seen"][1]
    assert (kept / "daniel.json").read_bytes() == before
    # a first answer that fails and a second that passes: the draft is shown
    answers = iter([json.dumps(bad[0])])
    model["make"] = lambda body: next(answers, None) or json.dumps(_good(body))
    assert daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()["draft"]["status"] == "draft"


def test_with_no_key_or_saved_answers_only_the_button_is_not_drawn_and_nothing_is_sent(daniel, model, kept, monkeypatch):
    abc = _ids(daniel)["ABC Corp"]
    _three(daniel, abc)
    assert _box(daniel, abc)["ai"] is not None
    # CALDER_AI_LIVE=off on a computer with a key: no button, the one sentence, and a request made by hand sends nothing
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    monkeypatch.setattr(tidy, "state", lambda: tidy.ask.state())
    box = _box(daniel, abc)
    # (N10: with no button the box says nothing of AI; it said Ask AI's sentence, which read as unrelated)
    assert box["ai"] is None and box["ai_line"] == "" and "Tidy" not in json.dumps(box) and "AI" not in json.dumps(box | {"notes": []})
    by_hand = daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()["draft"]
    assert by_hand["status"] == "unavailable" and model["seen"] == []
    monkeypatch.setattr(tidy, "state", lambda: {"ready": True, "model": MODEL, "why": ""})  # even past the service's own check
    assert daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()["draft"] == {"status": "unavailable", "why": SAVED_ONLY}
    assert model["seen"] == []
    # no key on this computer (live calls allowed): the same
    monkeypatch.delenv("CALDER_AI_LIVE")
    monkeypatch.setattr(tidy, "state", lambda: {"ready": False, "model": MODEL, "why": "no key"})
    monkeypatch.setattr(tidy, "_key_for", lambda _model, _cfg: "")
    box = _box(daniel, abc)
    assert box["ai"] is None and box["ai_line"] == ""
    assert daniel.post(f"/api/accounts/{abc}/my-notes/tidy", json={"live": True}, headers=FROM_THE_PAGE).json()["draft"]["status"] == "unavailable"
    assert model["seen"] == []


def test_the_demo_computer_draws_no_button(daniel, kept, monkeypatch):
    """As the demo is played: no key. The real state, with no stand-in: the box offers nothing that costs."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    abc = _ids(daniel)["ABC Corp"]
    _add(daniel, abc, "CFO prefers calls in the morning")
    box = _box(daniel, abc)
    assert box["ai"] is None and box["ai_line"] == ""


def test_the_names_on_file_are_replaced_and_put_back():
    sent, back = tidy.hide(["Elena Voss said ABC Corp will call; elena voss again", "Not Elena Vossberg. See [Name 1]."], ["ABC Corp", "Elena Voss", "Nobody Here"])
    assert sent == ["[Name 2] said [Name 3] will call; [Name 2] again", "Not Elena Vossberg. See [Name 1]."]
    assert back == {"[Name 1]": "[Name 1]", "[Name 3]": "ABC Corp", "[Name 2]": "Elena Voss"}
    assert tidy.show("[Name 2] at [Name 3], see [Name 1] and [Name 7]", back) == "Elena Voss at ABC Corp, see [Name 1] and [Name 7]"


def test_the_settings_file_is_read_and_is_not_part_of_the_build_stamp():
    conf = load_all()["my_notes"]
    assert conf["tidy"]["retries"] == 1 and "Add nothing" in conf["tidy"]["instructions"]
    assert Path(PROJECT / "config" / "my_notes.yaml").exists()
    assert "my-notes/" in (PROJECT / ".gitignore").read_text().split()
