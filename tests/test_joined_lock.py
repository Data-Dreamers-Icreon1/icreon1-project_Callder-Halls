"""The list's one lock, walked on the joined copy (November 27, 2026).

Five branches meet at server/app.py's LIST_LOCK: the service (a copy updated under it refuses every change), the speed
(GET /api/busy without the lock; Pipeline and For the partners answer from the list as it was, with "newer"; a new
list goes in whole, never while a page reads it), the state (a change that fails leaves the list as it was), the AI
(the model is asked before the lock; its own tests hold that) and the notes. Here each change that builds the list (an
add, a note, Start again) is held part-way through its build while a second tab reads: nothing waits forever, the wait
says what is being built, the pages that answer during a build show the whole list from before and say so, and Today
waits and then shows the new list, never a half-built one. Then a copy updated under it refuses every change the
pages can send. No network: the test client talks to the service in this process."""

from __future__ import annotations

import shutil
import threading
import warnings

import pytest

from calder_abm.paths import PROJECT
from dashboard import access, book, open_data
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
WEEK_1 = "2026-11-16 Week 1.xlsx"
TYPED = "Chased the risk partner. Conflict check cleared."


@pytest.fixture(scope="module")
def demonstration(tmp_path_factory):
    """The demonstration built once for this file, the way the launcher builds it: saved AI answers, messy data only."""
    root = tmp_path_factory.mktemp("lock") / "data"
    root.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CALDER_DATA_DIR", str(root))
        patch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
        patch.setenv("CALDER_AI", "saved")
        from calder_abm.generate_data import generate
        from calder_abm.pipeline import run_pipeline

        generate()
        run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
    return root


@pytest.fixture
def computer(demonstration, tmp_path, monkeypatch):
    """The presenting computer with nothing added: its own copy of the demonstration, its date before the packages'."""
    root = tmp_path / "data"
    shutil.copytree(demonstration, root)
    monkeypatch.setenv("CALDER_DATA_DIR", str(root))
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
    monkeypatch.setenv("CALDER_TODAY", "2026-11-14")
    monkeypatch.delenv("CALDER_ACCEPT_UNTIL")
    monkeypatch.delenv("CALDER_AI", raising=False)
    assert not open_data.list_runs()
    return root


def _signed_in(app) -> TestClient:
    client = TestClient(app, base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _in_a_thread(work) -> tuple[threading.Thread, dict]:
    box: dict = {}
    thread = threading.Thread(target=lambda: box.update(reply=work()), daemon=True)
    thread.start()
    return thread, box


class _Held:
    """Holds a change part-way until released, once per change: the build of the one list at its first review date
    ("build"), or the taking off of the added data sets ("taking off": Start again that takes everything off builds no
    list, the demonstration list opens again)."""

    def __init__(self, monkeypatch) -> None:
        from calder_abm import stages

        self.reached, self.release, self.armed = threading.Event(), threading.Event(), ""
        real_run, real_delete = stages.run, open_data.delete_run

        def hold(where: str) -> None:
            if self.armed == where:
                self.armed = ""
                self.reached.set()
                assert self.release.wait(120)

        def run(conn, review):
            if "/_book/" in conn.execute("PRAGMA database_list").fetchone()[2]:
                hold("build")
            return real_run(conn, review)

        def delete_run(*args, **kwargs):
            hold("taking off")
            return real_delete(*args, **kwargs)

        monkeypatch.setattr(stages, "run", run)
        monkeypatch.setattr(open_data, "delete_run", delete_run)

    def arm(self, where: str) -> None:
        self.reached.clear()
        self.release.clear()
        self.armed = where


def _hart_and_voss(client) -> tuple[str, dict]:
    found = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "Hart & Voss Logistics")
    return found, client.get(f"/api/accounts/{found}").json()


def test_the_lock_walked_with_a_reader_during_each_change(computer, monkeypatch):
    app = service.create_app()
    pressing, asking = _signed_in(app), _signed_in(app)
    held = _Held(monkeypatch)

    def add():
        return pressing.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE)

    def note():
        found, page = _hart_and_voss(pressing)
        form = page["write"]["form"]
        return pressing.post(f"/api/accounts/{found}/notes", json={"text": TYPED, "day": form["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)

    def start_again():
        return pressing.post("/api/monday/start-again", headers=FROM_THE_PAGE)

    walked = []
    for change, what, where, after in (
        (add, "Adding Week 1, November 16, 2026", "build", "2026-11-16"),
        (note, "Saving your note", "build", "2026-11-16"),
        (start_again, "Taking the added data off", "taking off", "2026-11-11"),
    ):
        before = asking.get("/api/pipeline").json()
        assert before["newer"] == ""
        held.arm(where)
        press, pressed = _in_a_thread(change)
        try:
            assert held.reached.wait(120), what
            assert service.LIST_LOCK.locked()
            # the wait says what is being built, at once, without the list's lock
            busy = asking.get("/api/busy").json()
            assert busy["busy"] is True and busy["what"] == what, busy
            # Pipeline and For the partners answer at once from the whole list as it was, and say so
            during = asking.get("/api/pipeline").json()
            assert during["newer"] and during["review"] == before["review"] and len(during["rows"]) == len(before["rows"])
            assert asking.get("/api/partners").json()["newer"] == during["newer"]
            # Today reads what the change writes first (the data sets, the notes file): it waits, never half-built
            today, shown = _in_a_thread(lambda: asking.get("/api/monday"))
            today.join(1.0)
            assert today.is_alive(), what
        finally:
            held.release.set()
        press.join(120)
        today.join(120)
        assert not press.is_alive() and not today.is_alive(), f"{what}: something waited for ever"
        assert pressed["reply"].status_code == 200, pressed["reply"].text
        assert shown["reply"].status_code == 200 and shown["reply"].json()["weeks"][-1]["review"] == after, what
        assert asking.get("/api/busy").json() == {"busy": False} and asking.get("/api/pipeline").json()["newer"] == ""
        walked.append(what)
    assert walked == ["Adding Week 1, November 16, 2026", "Saving your note", "Taking the added data off"]
    assert not open_data.list_runs() and book.current_db() == computer / "calder_abm.db"  # Start again took all of it off


def test_a_copy_updated_under_it_refuses_every_change_the_pages_can_send(computer, monkeypatch):
    """The service's "updated while it was running" (a folder changed under a running copy) holds for every change
    route of the joined copy: the packages, a file of one's own and its screening, Start again, Read with AI, a note
    and taking it back, and Ask. Nothing is added; the pages still read, with the notice."""
    app = service.create_app()
    client = _signed_in(app)
    found, page = _hart_and_voss(client)
    monkeypatch.setattr(app.state.copy, "updated", lambda: True)
    files = [("files", ("HubSpot meetings.csv", (PROJECT / "Data packages" / "Other formats" / "HubSpot meetings.csv").read_bytes(), "text/csv"))]
    changes = [
        ("POST", "/api/monday/package", {"json": {"name": WEEK_1}}),
        ("POST", "/api/monday/files", {"files": files}),
        ("POST", "/api/monday/screen", {"files": files}),
        ("POST", "/api/monday/start-again", {}),
        ("POST", "/api/monday/read-with-ai", {}),
        ("POST", f"/api/accounts/{found}/notes", {"json": {"text": TYPED, "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}}),
        ("DELETE", f"/api/accounts/{found}/notes/WB-1", {"params": {"review": page["review"]}}),
        ("POST", f"/api/accounts/{found}/ask", {"json": {"question": "What should I ask next?", "review": page["review"]}}),
    ]
    for method, path, kwargs in changes:
        reply = client.request(method, path, headers=FROM_THE_PAGE, **kwargs)
        assert reply.status_code == 409 and reply.json()["problem"] == service.UPDATED, (path, reply.status_code, reply.text[:200])
    assert not open_data.list_runs() and not any((computer / "supplied").rglob("*.csv"))  # nothing was added or written
    for path in ("/api/monday", "/api/pipeline", "/api/partners", f"/api/accounts/{found}", "/api/busy"):
        reply = client.get(path)
        assert reply.status_code == 200 and reply.json()["notice"] == service.UPDATED, path
    # signing out still works
    assert client.delete("/api/session", headers=FROM_THE_PAGE).status_code == 200
