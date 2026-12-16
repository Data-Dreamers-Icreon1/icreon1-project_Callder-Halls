"""The state on the disk, broken on purpose: a full disk while a data package is added or a note is saved, the notes
file of Write back saved by another program, a project folder that cannot be written, and a list that cannot be built
at all. Each test plays it through the service, as the presenting computer does, and holds what the page is told.
No network. The single-point-of-failure check of November 26, 2026 found each of these (reports2/spof-data-state.md).

A full disk is made by letting one write fail with the system's own error (ENOSPC, or SQLite's "database or disk is
full") at the place where it failed on a real 30 MB disk; a folder that cannot be written, by EACCES or EROFS."""

from __future__ import annotations

import errno
import shutil
import sqlite3
import warnings
from pathlib import Path

import pytest

from dashboard import access, book, open_data
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
WEEK_1 = "2026-11-16 Week 1.xlsx"
WEEK_2 = "2026-11-23 Week 2.xlsx"
FULL_ADD = "The disk is full, so the file could not be added. Free some space (empty the Trash), then add it again. Nothing from it was stored."


@pytest.fixture(scope="module")
def demonstration(tmp_path_factory):
    """The demonstration built once with the saved AI answers, as the launcher builds it. Each test gets a copy."""
    from calder_abm.generate_data import generate
    from calder_abm.pipeline import run_pipeline

    root = tmp_path_factory.mktemp("demonstration") / "data"
    root.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CALDER_DATA_DIR", str(root))
        patch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
        patch.setenv("CALDER_AI", "saved")
        patch.setenv("CALDER_TODAY", "2026-11-14")
        patch.delenv("CALDER_ACCEPT_UNTIL")
        generate()
        run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
    return root


@pytest.fixture
def computer(demonstration, tmp_path, monkeypatch):
    """The presenting computer with nothing added yet: its own copy of the demonstration, its date before the
    files' days, and the setting on file that lets those days count."""
    root = tmp_path / "data"
    shutil.copytree(demonstration, root)
    monkeypatch.setenv("CALDER_DATA_DIR", str(root))
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
    monkeypatch.setenv("CALDER_TODAY", "2026-11-14")
    monkeypatch.delenv("CALDER_ACCEPT_UNTIL")
    monkeypatch.delenv("CALDER_AI", raising=False)
    assert book.current_db() == root / "calder_abm.db" and not open_data.list_runs()
    return root


@pytest.fixture
def daniel(computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")  # the setting on file: the sign-in screen offers Daniel Reyes
    client = TestClient(service.create_app(), base_url=HOME)
    signed = client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE)
    assert signed.status_code == 200
    return client


def _add(client, name: str):
    return client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE)


def _on_disk() -> list[str]:
    """Every name under supplied/, as Finder would show them with hidden files on."""
    root = open_data.runs_root()
    return sorted(path.name for path in root.iterdir()) if root.exists() else []


def _no_space(*_args, **_kwargs):
    raise OSError(errno.ENOSPC, "No space left on device")


class _Database(sqlite3.Connection):
    """A database that remembers whether it was closed. (Asked from the test's own thread, a database the service
    opened says only that the thread is the wrong one, closed or not.)"""

    closed = False

    def close(self) -> None:
        self.closed = True
        super().close()


def _full_while_the_list_is_built(monkeypatch) -> list[_Database]:
    """The disk fills up while the one list is built: the data set's own small result was written, and the list's
    database, many times larger, gets SQLite's own error part-way. Returns the databases that were open then."""
    from calder_abm import pipeline

    real, opened, connect = pipeline.stages.run, [], sqlite3.connect
    monkeypatch.setattr(sqlite3, "connect", lambda *args, **kwargs: connect(*args, **{"factory": _Database, **kwargs}))

    def run(conn, review):
        if ".calder-book-" in conn.execute("PRAGMA database_list").fetchone()[2]:
            opened.append(conn)
            raise sqlite3.OperationalError("database or disk is full")
        return real(conn, review)

    monkeypatch.setattr(pipeline.stages, "run", run)
    return opened


# ----------------------------------------------------------------------------- a full disk while a package is added


def test_a_full_disk_while_a_package_is_added_says_so_and_the_list_from_before_still_opens(daniel, monkeypatch):
    """Before: "The list could not be built. … (OperationalError: database or disk is full) Nothing from it was
    stored." (untrue: the week's folder stayed), then every page, Today included, answered 503 with the same words,
    so Start again could not be reached."""
    assert "said" in _add(daniel, WEEK_1).json()
    before = _on_disk()
    with monkeypatch.context() as full:
        opened = _full_while_the_list_is_built(full)
        refused = _add(daniel, WEEK_2)
        assert refused.status_code == 400 and refused.json() == {"problem": FULL_ADD}
        # nothing of the week stays, and nothing half-written: the sentence is true
        assert _on_disk() == before and [run["files"] for run in open_data.list_runs()] == [[WEEK_1]]
        assert sorted(path.name for path in book.book_dir().iterdir()) == ["out"]
        # the half-built database is closed, so its room on the disk came back (a deleted file still open keeps it)
        assert [conn.closed for conn in opened] == [True]
        # the disk is still full: every page opens on the list from before, and Start again can be reached
        page = daniel.get("/api/monday")
        assert page.status_code == 200 and page.json()["weeks"][-1]["review"] == "2026-11-16"
        assert page.json()["today"]["package"]["name"] == WEEK_2 and page.json()["today"]["start_again"]["button"]
        for address in ("/api/accounts", "/api/pipeline", "/api/partners"):
            assert daniel.get(address).status_code == 200, address
        assert len(opened) == 1  # and no page tried to build the list again
    # room was made: the same week is added, with nothing left over from the try that failed
    said = _add(daniel, WEEK_2).json()["said"]
    assert said["after"].startswith("was added: ") and daniel.get("/api/monday").json()["weeks"][-1]["review"] == "2026-11-23"



def test_a_full_disk_during_an_add_on_the_joined_copy_leaves_every_page_open_and_says_so_once(daniel, monkeypatch):
    """Joined November 27, 2026: this file's full disk during an add, with spf3-speed's one transaction, swap and wait,
    and the record of what was done. Afterwards the wait says nothing is being built, the pages that answer during a
    build say no newer list is coming, every page Daniel has opens on the list from before, and the record holds one
    row for the refused add, with the sentence the page said."""
    from dashboard import record

    assert "said" in _add(daniel, WEEK_1).json()
    with monkeypatch.context() as full:
        _full_while_the_list_is_built(full)
        refused = _add(daniel, WEEK_2)
        assert refused.status_code == 400 and refused.json() == {"problem": FULL_ADD}
        assert daniel.get("/api/busy").json() == {"busy": False}
        abc = next(item["id"] for item in daniel.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
        for address in ("/api/monday", "/api/accounts", f"/api/accounts/{abc}", f"/api/accounts/{abc}/proof", f"/api/accounts/{abc}/ask",
                        f"/api/accounts/{abc}/call-sheet", "/api/pipeline", "/api/partners", "/api/partners/sheet", "/api/monday/handover",
                        "/api/record.csv", "/api/record.xlsx"):
            reply = daniel.get(address)
            assert reply.status_code == 200, (address, reply.text[:300])
        assert daniel.get("/api/monday").json()["weeks"][-1]["review"] == "2026-11-16"
        assert daniel.get("/api/pipeline").json()["newer"] == "" and daniel.get("/api/partners").json()["newer"] == ""
    refusals = [row for row in record.rows() if row["Action"] == record.ADD_REFUSED]
    assert len(refusals) == 1 and refusals[0]["Details"].startswith(f"File: {WEEK_2}. The disk is full, so the file could not be added."), refusals


def test_a_full_disk_at_the_first_package_leaves_the_demonstration_and_nothing_else(daniel, monkeypatch):
    """Before: "[Errno 28] No space left on device Nothing from it was stored.", the week's folder stayed, and every
    page said "Something went wrong on this computer." (the error came from outside the build's own net)."""
    with monkeypatch.context() as full:
        full.setattr(book, "_write", _no_space)  # the list's files are written first, and that is where it stopped
        refused = _add(daniel, WEEK_1)
        assert refused.status_code == 400 and refused.json() == {"problem": FULL_ADD}
        assert _on_disk() == []  # no folder for the week, and none for a list that was never built
        page = daniel.get("/api/monday")
        assert page.status_code == 200 and page.json()["weeks"][-1]["review"] == "2026-11-11"
        assert page.json()["today"]["package"]["name"] == WEEK_1 and page.json()["today"]["start_again"] is None
        assert daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json() == {"went_back": None}
    assert "said" in _add(daniel, WEEK_1).json()


def test_a_full_disk_while_the_file_is_copied_in_leaves_no_half_written_file(daniel, monkeypatch):
    """Before: a file of one's own answered "Something went wrong on this computer.", and a 0-byte copy of the week
    stayed in a folder that no page showed."""
    from calder_abm.paths import PROJECT

    data = (PROJECT / "Data packages" / WEEK_1).read_bytes()
    real = Path.write_bytes

    def cut_short(path, content):
        if "supplied" in path.parts:
            real(path, content[: len(content) // 2])
            _no_space()
        return real(path, content)

    with monkeypatch.context() as full:
        full.setattr(Path, "write_bytes", cut_short)
        own = daniel.post("/api/monday/files", files=[("files", (WEEK_1, data, "application/octet-stream"))], headers=FROM_THE_PAGE)
        assert own.status_code == 400 and own.json() == {"problem": FULL_ADD}
        both = [("files", (WEEK_1, data, "application/octet-stream")), ("files", (WEEK_2, data, "application/octet-stream"))]
        many = daniel.post("/api/monday/files", files=both, headers=FROM_THE_PAGE)
        assert many.json() == {"problem": "The disk is full, so the files could not be added. Free some space (empty the Trash), then add them again. Nothing from it was stored."}
        package = _add(daniel, WEEK_1)
        assert package.status_code == 400 and package.json() == {"problem": FULL_ADD}
        assert _on_disk() == [] and daniel.get("/api/monday").json()["today"]["package"]["name"] == WEEK_1
    assert "said" in _add(daniel, WEEK_1).json()


def test_a_copy_of_the_list_cut_short_is_not_left_behind(tmp_path, monkeypatch):
    """The list from before is copied aside while the new one is put in its place. Before, a copy that the full disk
    cut short stayed beside the list (up to the list's own size), so the disk stayed full after the try was over."""
    from calder_abm import publish

    old, new = tmp_path / "out" / "calder_abm.db", tmp_path / "built" / "calder_abm.db"
    for path, text in ((old, "the list from before"), (new, "the new list")):
        path.parent.mkdir()
        path.write_text(text, encoding="utf-8")

    def cut_short(source, dest):
        Path(dest).write_bytes(Path(source).read_bytes()[:5])
        _no_space()

    monkeypatch.setattr(publish.shutil, "copy2", cut_short)
    with pytest.raises(OSError):
        publish.replace_together([(new, old)])
    assert sorted(path.name for path in old.parent.iterdir()) == ["calder_abm.db"] and old.read_text(encoding="utf-8") == "the list from before"


# ----------------------------------------------------------------------------- a full disk while a note is saved

HV = "Hart & Voss Logistics"
FIRST_NOTE = "Chased the risk partner. Conflict check cleared."
SECOND_NOTE = "Called the CFO. They need this work."
FULL_NOTE = "The disk is full, so the note could not be saved. Free some space (empty the Trash), then save it again."


def _company(client, name: str = HV) -> str:
    return next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == name)


def _note(client, text: str, name: str = HV):
    account = _company(client, name)
    page = client.get(f"/api/accounts/{account}").json()
    return client.post(f"/api/accounts/{account}/notes", json={"text": text, "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)


def _notes_file() -> Path:
    from dashboard import write_back

    return write_back.root() / "inbox" / "notes.csv"


def _what_the_list_reads() -> dict[str, bytes]:
    """The notes file and the rows of it that the one list is built from, byte for byte."""
    from dashboard import write_back

    return {path.name + " in " + path.parent.name: path.read_bytes() for path in (_notes_file(), write_back.root() / "out" / "rows" / "notes.csv")}


class _Filling:
    """A file on a disk that has room for so many more bytes: what is written past that is refused with the system's
    own error, after the part that fitted was written (as a real disk does)."""

    def __init__(self, handle, room: list[int]):
        self.handle, self.room = handle, room

    def write(self, data):
        if len(data) > self.room[0]:
            self.handle.write(data[: self.room[0]])
            self.room[0] = 0
            self.handle.flush()
            _no_space()
        self.room[0] -= len(data)
        return self.handle.write(data)

    def __getattr__(self, name):
        return getattr(self.handle, name)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.handle.close()


def _room_left(monkeypatch, room: int) -> None:
    """The disk has room for this many more bytes in the files written under supplied/."""
    real, left = Path.open, [room]

    def open_(self, mode="r", *args, **kwargs):
        handle = real(self, mode, *args, **kwargs)
        return _Filling(handle, left) if any(flag in mode for flag in "wax") and "supplied" in self.parts else handle

    monkeypatch.setattr(Path, "open", open_)


def test_a_full_disk_while_a_note_is_saved_takes_it_back_and_says_so(daniel, monkeypatch):
    """Before: "The note could not be read into the list, so it was not kept. (The disk is full, so the list could not
    be built again. ...)", a sentence inside a sentence, after the whole list was built a second time to take the note
    back (and on a full disk that build failed too)."""
    assert _note(daniel, FIRST_NOTE).status_code == 200
    before = _what_the_list_reads()
    with monkeypatch.context() as full:
        opened = _full_while_the_list_is_built(full)
        refused = _note(daniel, SECOND_NOTE)
        assert refused.status_code == 400 and refused.json() == {"problem": FULL_NOTE}
        # the note is taken back: the notes file and the rows the list is built from are as they were, byte for byte
        assert _what_the_list_reads() == before
        # nothing was built again to take it back, and the half-built list was closed, so its room came back
        assert [conn.closed for conn in opened] == [True]
        page = daniel.get(f"/api/accounts/{_company(daniel)}").json()
        assert [note["body"] for note in page["write"]["notes"]] == [FIRST_NOTE] and page["write"]["problem"] == ""
        assert daniel.get("/api/monday").status_code == 200
    # room was made: the same note is saved, and it is not refused as one that is "already saved"
    assert _note(daniel, SECOND_NOTE).status_code == 200
    assert [note["body"] for note in daniel.get(f"/api/accounts/{_company(daniel)}").json()["write"]["notes"]] == [FIRST_NOTE, SECOND_NOTE]


def test_a_full_disk_while_the_notes_file_is_written_keeps_the_notes_already_in_it(daniel, monkeypatch):
    """Before: the notes file was emptied first and then written, so the disk filling up cut the notes already in it
    (the Hart & Voss note became "Chased the risk pa" at the next build), and the page said "Something went wrong"."""
    from dashboard import write_back

    assert _note(daniel, FIRST_NOTE).status_code == 200
    before = _what_the_list_reads()
    with monkeypatch.context() as full:
        _room_left(full, len(write_back.label()) + 40)  # the label fits, the notes file does not
        refused = _note(daniel, SECOND_NOTE)
        assert refused.status_code == 400 and refused.json() == {"problem": FULL_NOTE}
    assert _what_the_list_reads() == before
    assert sorted(path.name for path in _notes_file().parent.iterdir()) == ["notes.csv"]  # nothing half-written beside it
    assert [note["body"] for note in daniel.get(f"/api/accounts/{_company(daniel)}").json()["write"]["notes"]] == [FIRST_NOTE]
    assert _note(daniel, SECOND_NOTE).status_code == 200



def test_a_full_disk_while_the_last_note_is_deleted_puts_it_back_as_it_was(daniel, monkeypatch):
    """Before: the notes' data set was deleted first; when the list then could not be built, it was written again and
    read again by the intake on the full disk, and the page said "The note could not be deleted. The list was left as
    it was. (The disk is full, so the list could not be built again. ...)"."""
    from dashboard import write_back

    assert "said" in _add(daniel, WEEK_1).json()  # with a week on the list, taking the notes off builds the list again
    assert _note(daniel, FIRST_NOTE).status_code == 200
    account = _company(daniel)
    page = daniel.get(f"/api/accounts/{account}").json()
    note = page["write"]["notes"][0]["id"]
    week = _on_disk()
    before = {path.relative_to(write_back.root()): path.read_bytes() for path in sorted(write_back.root().rglob("*")) if path.is_file()}
    with monkeypatch.context() as full:
        _full_while_the_list_is_built(full)
        refused = daniel.delete(f"/api/accounts/{account}/notes/{note}?review={page['review']}", headers=FROM_THE_PAGE)
        assert refused.status_code == 400
        assert refused.json() == {"problem": "The disk is full, so the note could not be deleted. Free some space (empty the Trash), then delete it again."}
    assert {path.relative_to(write_back.root()): path.read_bytes() for path in sorted(write_back.root().rglob("*")) if path.is_file()} == before
    assert _on_disk() == week  # and nothing left beside it
    assert [item["body"] for item in daniel.get(f"/api/accounts/{account}").json()["write"]["notes"]] == [FIRST_NOTE]
    gone = daniel.delete(f"/api/accounts/{account}/notes/{note}?review={page['review']}", headers=FROM_THE_PAGE)
    assert gone.status_code == 200 and write_back.root().name not in _on_disk() and len(_on_disk()) == len(week) - 1


# ----------------------------------------------------------------------------- the notes file saved by another program


def test_the_notes_file_saved_by_excel_is_read(daniel):
    """Before: Excel's "CSV UTF-8" puts a byte-order mark in front of the first heading, and every company page then
    answered "Something went wrong on this computer." (KeyError: 'note_id')."""
    assert _note(daniel, FIRST_NOTE).status_code == 200
    path = _notes_file()
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    page = daniel.get(f"/api/accounts/{_company(daniel)}")
    assert page.status_code == 200 and [note["body"] for note in page.json()["write"]["notes"]] == [FIRST_NOTE] and page.json()["write"]["problem"] == ""
    assert _note(daniel, SECOND_NOTE).status_code == 200
    assert [note["body"] for note in daniel.get(f"/api/accounts/{_company(daniel)}").json()["write"]["notes"]] == [FIRST_NOTE, SECOND_NOTE]


DAMAGED = {
    # what another program or a cut-short write leaves, and what the page then says is wrong with the file
    "other headings": (lambda text: text.replace("note_id", "Note ID", 1), "it has no column note_id"),
    "a line cut short": (lambda text: text[: text.index(",Daniel Reyes")], "line 2 does not have 9 values"),
    "a line with more values": (lambda text: text.rstrip("\r\n") + ",more\r\n", "line 2 does not have 9 values"),
    "dates rewritten by a spreadsheet": (lambda text: text.replace("2026-11-11", "11/11/2026"), "on line 2 the date 11/11/2026 is not written as YYYY-MM-DD"),
    "commas made semicolons": (lambda text: text.replace(",", ";"), "its headings are not the ones this page writes"),
    "a heading written twice": (lambda text: text.replace(",author,", ",author,body,", 1), "it has a column twice"),
    "emptied": (lambda text: "", "it is empty"),
    "its notes cut off": (lambda text: text.splitlines(keepends=True)[0], "1 note on the list is no longer in it"),
}


@pytest.mark.parametrize("damage", list(DAMAGED))
def test_a_notes_file_that_cannot_be_read_is_said_and_never_written_over(daniel, damage):
    """Before: other headings stopped every company page ("Something went wrong", KeyError); a line cut short, or a
    file emptied, was read on in silence, and the next Save wrote the file again without the notes it lost."""
    assert _note(daniel, FIRST_NOTE).status_code == 200
    path = _notes_file()
    change, why = DAMAGED[damage]
    path.write_bytes(change(path.read_bytes().decode("utf-8")).encode("utf-8"))
    damaged = path.read_bytes()
    said = f"the file {path} cannot be read ({why}). Nothing in it was changed. Put it right, or use Start again on Today."
    page = daniel.get(f"/api/accounts/{_company(daniel)}")
    assert page.status_code == 200, page.json()
    assert page.json()["write"]["problem"] == f"The notes written here are not shown: {said}" and page.json()["write"]["notes"] == []
    assert page.json()["next"] and page.json()["chips"]  # everything else on the page works
    refused = _note(daniel, SECOND_NOTE)
    assert refused.status_code == 400 and refused.json() == {"problem": f"The note was not saved: {said}"}
    for address in ("/api/monday", f"/api/accounts/{_company(daniel, 'ABC Corp')}", "/api/pipeline"):
        assert daniel.get(address).status_code == 200, address
    assert path.read_bytes() == damaged  # nothing deleted, nothing written over


def test_a_notes_file_saved_in_another_encoding_is_said(daniel):
    """A spreadsheet that saves "CSV" in the computer's own encoding writes a curly quote as one byte UTF-8 cannot read."""
    assert _note(daniel, "Chased the risk partner. Conflict check cleared, it’s done.").status_code == 200
    path = _notes_file()
    path.write_bytes(path.read_bytes().decode("utf-8").encode("cp1252"))
    page = daniel.get(f"/api/accounts/{_company(daniel)}").json()
    assert page["write"]["problem"] == f"The notes written here are not shown: the file {path} cannot be read (it is not saved as UTF-8 text). Nothing in it was changed. Put it right, or use Start again on Today."


# ----------------------------------------------------------------------------- Start again, whatever state the list is in

FULL_LIST = "The disk is full, so the list could not be built again. Free some space (empty the Trash), then try again."


def _stopped_in_the_later_part_of_an_add(name: str) -> None:
    """What a stop (the window closed) leaves in the later part of an add: the week's own result is built, and the list
    is not built with it yet. The next page builds the list with it."""
    from calder_abm.paths import PROJECT

    inbox = open_data.save_uploads([(name, (PROJECT / "Data packages" / name).read_bytes())], by="Daniel Reyes")
    open_data.open_folder(inbox, ai=False)


def test_start_again_is_offered_when_the_list_cannot_be_built_and_brings_the_demonstration_back(daniel, monkeypatch):
    """Before: a list that could not be built made every page, Today included, answer with the sentence alone, and
    Start again is on Today: the way back could not be reached from the page."""
    assert "said" in _add(daniel, WEEK_1).json()
    _stopped_in_the_later_part_of_an_add(WEEK_2)
    with monkeypatch.context() as full:
        _full_while_the_list_is_built(full)
        broken = daniel.get("/api/monday")
        assert broken.status_code == 503 and broken.json()["problem"] == FULL_LIST
        offer = broken.json()["start_again"]
        assert offer["button"] == "Take every added file off the list" and offer["yes"] == "Yes, take them all off"
        assert daniel.get("/api/accounts").json() == {"problem": FULL_LIST}  # the other pages say the same
        went = daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE)
        assert went.status_code == 200, went.json()
        assert went.json()["went_back"]["text"].startswith("All 2 data sets were taken off the list, and the list was built again from what is left. The review date went back from November 16 to November 11, 2026.")
        page = daniel.get("/api/monday")
        assert page.status_code == 200 and page.json()["weeks"][-1]["review"] == "2026-11-11" and page.json()["today"]["package"]["name"] == WEEK_1
        assert _on_disk() == []


def test_start_again_works_when_the_list_cannot_even_be_read(daniel, monkeypatch):
    """Before: Start again read the list first, to say what went back; a list that could not be read answered
    "Something went wrong on this computer." and nothing was taken off."""
    assert "said" in _add(daniel, WEEK_1).json()
    book.book_db().write_bytes(b"not a database")
    with monkeypatch.context() as full:
        _full_while_the_list_is_built(full)  # and it cannot be built again either
        broken = daniel.get("/api/monday")
        assert broken.status_code == 503 and broken.json()["problem"] == FULL_LIST and broken.json()["start_again"]
        went = daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE)
        assert went.status_code == 200, went.json()
        assert went.json()["went_back"]["text"] == (
            "'2026-11-16 Week 1.xlsx' was taken off the list, and the list was built again from what is left. "
            "The review date is November 11, 2026. The list before could not be read, so what went back is not said."
        )
        assert daniel.get("/api/monday").json()["weeks"][-1]["review"] == "2026-11-11" and _on_disk() == []


def test_nothing_added_and_a_list_that_cannot_be_read_offers_no_start_again(daniel, monkeypatch):
    """Start again is offered only where it changes something: with nothing added there is nothing to take off."""
    monkeypatch.setattr(book, "ensure", lambda *_args: (_ for _ in ()).throw(book.BookError("The list could not be built.")))
    broken = daniel.get("/api/monday")
    assert broken.status_code == 503 and broken.json() == {"problem": "The list could not be built."}



# ----------------------------------------------------------------------------- Today's way back beside the service's answers
# Joined November 27, 2026: Start again on a Today that cannot be built (this file) with the service's answer for a
# fault (a sentence with a mark the window prints too; "updated while it was running") and the settings' sentences.


def _today_fails(monkeypatch, exc: Exception) -> None:
    from dashboard.views import monday

    def broken(*_args, **_kwargs):
        raise exc

    monkeypatch.setattr(monday, "page", broken)


def test_a_settings_mistake_on_today_keeps_its_sentence_and_offers_no_start_again(daniel, tmp_path):
    """Start again cannot mend a settings file. With something added, Today still names the file and the place, as
    it does with nothing added, and offers no Start again (before the join: "Something went wrong" with Start again)."""
    from calder_abm import config_loader as loader
    from calder_abm.paths import CONFIG

    assert "said" in _add(daniel, WEEK_1).json()
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    text = (folder / "today.yaml").read_text(encoding="utf-8")
    assert "look_back_days: 30" in text
    (folder / "today.yaml").write_text(text.replace("look_back_days: 30", "look_back_days: thirty", 1), encoding="utf-8")
    with pytest.MonkeyPatch.context() as mistake:
        mistake.setattr(loader, "CONFIG", folder)
        loader.load_all.cache_clear()
        try:
            broken = daniel.get("/api/monday")
        finally:
            loader.load_all.cache_clear()  # the real settings again, once the copy is no longer named
    assert broken.status_code == 503 and broken.json() == {
        "problem": "The settings file config/today.yaml has 'thirty' under day_by_day > look_back_days, which is not a number. "
        "Put the file back as it was (git checkout config/today.yaml) and start again."
    }


def test_a_fault_on_today_has_the_services_mark_and_the_way_back(daniel, monkeypatch, capsys):
    """Anything no route expected: the service's sentence with its mark, the same mark in the window (with what went
    wrong), and Start again beside it, since something was added (before the join: the sentence without a mark, and
    nothing in the window)."""
    assert "said" in _add(daniel, WEEK_1).json()
    capsys.readouterr()
    _today_fails(monkeypatch, RuntimeError("a fault of the code"))
    broken = daniel.get("/api/monday")
    body = broken.json()
    assert broken.status_code == 500 and body["start_again"]["button"] == "Take every added file off the list"
    assert body["mark"] and body["problem"] == f"{service.WENT_WRONG} Look there for {body['mark']}."
    window = capsys.readouterr().err
    assert f"something went wrong ({body['mark']})" in window and "RuntimeError: a fault of the code" in window


def test_a_copy_updated_under_it_says_so_on_today_and_offers_no_change(computer, monkeypatch):
    """A copy whose folder changed while it ran refuses every change (409), so Today offers no Start again then: it
    says what to do instead (before the join: "Something went wrong" with a Start again that would be refused)."""
    monkeypatch.delenv("CALDER_SIGN_IN")
    app = service.create_app()
    client = TestClient(app, base_url=HOME, raise_server_exceptions=False)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    assert "said" in _add(client, WEEK_1).json()
    _today_fails(monkeypatch, ImportError("cannot import name 'confidence_words'"))
    monkeypatch.setattr(app.state.copy, "updated", lambda: True)
    broken = client.get("/api/monday")
    assert broken.status_code == 500 and broken.json()["problem"] == service.UPDATED and "start_again" not in broken.json()
    assert client.post("/api/monday/start-again", headers=FROM_THE_PAGE).status_code == 409


# ----------------------------------------------------------------------------- a project folder that cannot be written


def _cannot_be_written(monkeypatch, folder: Path) -> None:
    """The folder only reads (a memory stick, a disk image, a disk that only reads): every write under it is refused
    with the system's own error, as a read-only disk refuses it. Reading works. (The tests run as root, which a file's
    own modes do not stop, so the refusal is made here.)"""
    import os

    folder = folder.resolve()

    def under(path) -> bool:
        try:
            return Path(os.fsdecode(path)).resolve().is_relative_to(folder)
        except (TypeError, ValueError):
            return False

    def refuse(path):
        raise OSError(errno.EROFS, "Read-only file system", os.fsdecode(path))

    def guard(real, *, both=False):
        def call(*args, **kwargs):
            paths = args[:2] if both else args[:1]
            if kwargs.get("dir_fd") is not None or kwargs.get("src_dir_fd") is not None or any(under(path) for path in paths):
                refuse(args[0])
            return real(*args, **kwargs)

        return call

    real_mkdir = os.mkdir

    def mkdir(path, *args, **kwargs):
        if kwargs.get("dir_fd") is not None or under(path):
            if Path(os.fsdecode(path)).exists():
                raise FileExistsError(errno.EEXIST, "File exists", os.fsdecode(path))
            refuse(path)
        return real_mkdir(path, *args, **kwargs)

    monkeypatch.setattr(os, "mkdir", mkdir)
    for name in ("unlink", "remove", "rmdir"):
        monkeypatch.setattr(os, name, guard(getattr(os, name)))
    for name in ("replace", "rename"):
        monkeypatch.setattr(os, name, guard(getattr(os, name), both=True))
    real_open = Path.open

    def open_(self, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+") and under(self):
            refuse(self)
        return real_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_)


def _every_file(folder: Path) -> dict[str, bytes]:
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def test_a_folder_that_cannot_be_written_is_said_at_the_first_write_and_the_pages_still_read(daniel, computer, monkeypatch):
    """Before: "[Errno 13] Permission denied: '/…/supplied/20261126T203513Z' Nothing from it was stored." for an add,
    and "Something went wrong on this computer." for Save the note and for Start again."""
    assert "said" in _add(daniel, WEEK_1).json()
    assert _note(daniel, FIRST_NOTE).status_code == 200
    before = _every_file(computer)
    said = f"The folder {computer} cannot be written, so {{}}. Copy the whole folder into your Documents folder, then start the copy."
    account = _company(daniel)
    with monkeypatch.context() as stick:
        _cannot_be_written(stick, computer)
        assert _add(daniel, WEEK_2).json() == {"problem": said.format("the file could not be added") + " Nothing from it was stored."}
        assert _note(daniel, SECOND_NOTE).json() == {"problem": said.format("the note could not be saved")}
        page = daniel.get(f"/api/accounts/{account}").json()
        note = page["write"]["notes"][0]["id"]
        assert daniel.delete(f"/api/accounts/{account}/notes/{note}?review={page['review']}", headers=FROM_THE_PAGE).json() == {"problem": said.format("the note could not be deleted")}
        assert daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json() == {"problem": said.format("the added files could not be taken off the list")}
        # every page still reads, on the list as it was
        monday = daniel.get("/api/monday")
        assert monday.status_code == 200 and monday.json()["weeks"][-1]["review"] == "2026-11-16" and monday.json()["today"]["start_again"]
        for address in (f"/api/accounts/{account}", "/api/pipeline", "/api/partners"):
            assert daniel.get(address).status_code == 200, address
    assert _every_file(computer) == before  # nothing was changed or half-written
    went = daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE)  # copied where it can be written: it works
    assert went.status_code == 200 and _on_disk() == []
