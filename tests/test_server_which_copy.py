"""Which copy of the prototype is running (server/): its sign-in, which belongs to its own port; the line that says
which copy a page is from; its folder changed under it; the other copies on this computer; what it is busy with.
No network: the test client talks to each copy inside this process, and the copies found by the check are test
clients too."""

from __future__ import annotations

import http.cookiejar
import os
import warnings
from pathlib import Path

import pytest

from dashboard import access
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


def _sign_in(client: TestClient, user_id: str):
    return client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE)


def test_two_copies_open_in_one_browser_no_longer_sign_each_other_out(built):
    """A browser keeps one set of cookies for 127.0.0.1 and sends them to every port. With one name for the sign-in,
    signing in on the second copy replaced the first copy's, and the first copy then said "Sign in first." (found
    November 26, 2026, with an old copy on 8760 and a new one on 8761)."""
    jar = http.cookiejar.CookieJar()  # one browser
    first = TestClient(service.create_app(), base_url="http://127.0.0.1:8760", cookies=jar)
    second = TestClient(service.create_app(), base_url="http://127.0.0.1:8761", cookies=jar)
    assert _sign_in(first, "daniel").status_code == 200
    assert _sign_in(second, "anne").status_code == 200
    assert first.get("/api/session").json()["person"]["id"] == "daniel" and first.get("/api/monday").status_code == 200
    assert second.get("/api/session").json()["person"]["id"] == "anne"
    # each copy's sign-in is named for its port, and stays a cookie the page's script cannot read
    assert sorted(cookie.name for cookie in jar) == ["calder_session_8760", "calder_session_8761"]
    assert all(cookie.has_nonstandard_attr("HttpOnly") for cookie in jar)
    # signing out of one copy leaves the other signed in
    assert first.delete("/api/session", headers=FROM_THE_PAGE).json()["signed_in"] is False
    assert first.get("/api/session").json()["signed_in"] is False and first.get("/api/monday").status_code == 401
    assert second.get("/api/session").json()["person"]["id"] == "anne"


def test_the_name_every_port_shared_is_still_read_and_never_set(built):
    """A browser can still hold the sign-in under the name every port shared until November 27, 2026."""
    app = service.create_app()
    client = TestClient(app, base_url=HOME)
    client.cookies.set(service.OLD_COOKIE, app.state.sessions.open("daniel"))
    assert client.get("/api/session").json()["person"]["id"] == "daniel"
    # a new sign-in is set under this port's name only: the old name may belong to an older copy on another port
    signed = _sign_in(client, "daniel")
    assert signed.headers["set-cookie"].startswith("calder_session_8760=") and "calder_session=" not in signed.headers["set-cookie"]
    assert service.COOKIE == service.cookie_name(8760) == "calder_session_8760"


# ----------------------------------------------------------------------------- which copy a page is from


def _a_version(monkeypatch, words="November 27, 2026 (2211d7a)", commit="2211d7a" + "0" * 33, committed="2026-11-27T19:02:00-05:00"):
    """The version a folder holds, as the reader of server/copies.py gives it (server.check.this_copy)."""
    from server import check

    monkeypatch.setattr(check, "this_copy", lambda folder=None: {"words": words, "commit": commit, "committed": committed, "folder": str(folder)})


def test_every_page_can_say_which_copy_it_is(built, monkeypatch):
    """Found November 27, 2026: an old copy ran for three days at 8760, a new one started at 8761, and nothing on the
    screen said which copy was being looked at. The sign-in screen and every page now get one line that says it."""
    from datetime import datetime, timedelta

    from server import check

    _a_version(monkeypatch)
    client = TestClient(service.create_app(), base_url=HOME)
    copy = client.app.state.copy
    expected = f"This copy: {check.tail(check.PROJECT)} · November 27, 2026 (2211d7a) · started {check.started_words(copy.started)}"
    # with the line, the script the page loads now: a tab that runs an earlier copy's script loads itself again
    # (December 6, 2026; server/site.py, script)
    from server import site

    said = {"line": expected, "script": site.script()}
    assert said["script"].startswith("/assets/index-")
    out = client.get("/api/session").json()
    assert out["signed_in"] is False and out["copy"] == said  # the sign-in screen
    signed = _sign_in(client, "daniel").json()
    assert signed["copy"] == said and client.get("/api/session").json()["copy"] == said
    assert client.delete("/api/session", headers=FROM_THE_PAGE).json()["copy"] == said
    # the words: the folder's last two parts, the version, and when it was started; a day other than today is named
    assert check.tail("/Users/someone/Documents/calder-hollis-abm-forecast") == "Documents/calder-hollis-abm-forecast"
    assert check.tail("C:\\Users\\someone\\Documents\\calder-hollis-abm") == "Documents/calder-hollis-abm"
    started = datetime(2026, 11, 24, 9, 2).astimezone()
    assert check.started_words(started, started + timedelta(hours=3)) == "9:02 AM"
    assert check.started_words(started, started + timedelta(days=3)) == "November 24 at 9:02 AM"
    assert check.started_words(started, started + timedelta(days=60)) == "November 24, 2026 at 9:02 AM"
    # a folder that carries no version (no VERSION file, not a git clone) names the folder and the time only
    _a_version(monkeypatch, words="", commit="", committed="")
    bare = TestClient(service.create_app(), base_url=HOME).get("/api/session").json()["copy"]["line"]
    assert bare.startswith(f"This copy: {check.tail(check.PROJECT)} · started ") and "··" not in bare.replace(" ", "")


def test_the_health_answer_says_which_copy_answers_and_nothing_private(built, monkeypatch):
    """GET /api/health needs no sign-in, so python -m server.check and the starters can ask any copy. It says nothing a
    stranger on this computer may not see: no person, no company, no passcode, no full path."""
    from server import check

    _a_version(monkeypatch)
    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8763")
    said = client.get("/api/health")
    assert said.status_code == 200 and said.headers["cache-control"] == "no-store"
    health = said.json()
    assert health == {
        "name": "Calder Hollis",
        "words": "November 27, 2026 (2211d7a)",
        "commit": "2211d7a" + "0" * 33,
        "committed": "2026-11-27T19:02:00-05:00",
        "folder": check.tail(check.PROJECT),
        "port": 8763,
        "started": client.app.state.copy.started.isoformat(timespec="seconds"),
        "list": "current",
        "updated": False,
    }
    assert str(check.PROJECT) not in said.text and not [user["passcode"] for user in access.users() if user["passcode"] in said.text]
    # signed in or not, the same answer; another host name is refused, as everywhere
    _sign_in(client, "daniel")
    assert client.get("/api/health").json() == health
    assert TestClient(client.app, base_url="http://evil.example").get("/api/health").status_code == 400
    # a list built by an older version, or no list: said, never built here
    from dashboard import book

    monkeypatch.setattr(service, "is_current", lambda path: False)
    assert client.get("/api/health").json()["list"] == "older"
    monkeypatch.setattr(book, "current_db", lambda: check.PROJECT / "no-such-list.db")
    assert client.get("/api/health").json()["list"] == "missing"


# ----------------------------------------------------------------------------- a folder changed under a running copy


def _a_folder(tmp_path):
    """A project folder of its own: the four folders a copy reads its code and settings from."""
    folder = tmp_path / "calder-hollis-abm"
    for name, text in (("server/app.py", "# the service\n"), ("dashboard/views/words.py", "# words\n"), ("calder_abm/rules.py", "# rules\n"), ("config/today.yaml", "days_kept: 3\n")):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
    return folder


def test_a_folder_updated_under_a_running_copy_says_so_and_changes_nothing(built, tmp_path, monkeypatch, capsys):
    """Found November 26, 2026: the folder was updated (git checkout, a zip unpacked over it) while its copy ran. The
    old Python then served the new pages, and step 6 of the demo, Prepare the call, answered a raw
    {"problem": "Something went wrong..."} from an ImportError. Now every answer says what happened, and nothing that
    would change the list is done by a copy that is half old and half new."""
    from dashboard.views import monday

    folder = _a_folder(tmp_path)
    client = TestClient(service.create_app(folder=folder, watch=True), base_url=HOME, raise_server_exceptions=False)
    client.app.state.copy.every = 0  # look at the folder on every request (the service: at most every two seconds)
    assert _sign_in(client, "daniel").status_code == 200
    before = client.get("/api/monday")
    assert before.status_code == 200 and "notice" not in before.json()
    abc = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    # a file of the copy changes under it while it runs
    (folder / "dashboard" / "views" / "words.py").write_text("# words, a newer version\ndef confidence_words():\n    pass\n", encoding="utf-8")
    page = client.get("/api/monday")
    assert page.status_code == 200 and page.json()["notice"] == service.UPDATED == "This copy was updated while it was running. Close its window and start it again."
    assert page.json()["greeting"] == before.json()["greeting"]  # what it read is still shown, with the sentence over it
    for address in ("/api/session", f"/api/accounts/{abc}", "/api/pipeline", "/api/nothing-here"):
        assert client.get(address).json()["notice"] == service.UPDATED, address
    assert client.get("/api/health").json()["updated"] is True
    # every change is refused with the sentence, and nothing is stored
    note = {"text": "A call.", "day": "2026-11-11", "outcome": "", "review": "2026-11-11"}
    for method, address, body in (("POST", "/api/monday/package", {"name": "Week 1"}), ("POST", f"/api/accounts/{abc}/notes", note), ("POST", "/api/monday/start-again", None),
                                  ("POST", f"/api/accounts/{abc}/ask", {"question": "Why?", "review": "2026-11-11"}), ("DELETE", f"/api/accounts/{abc}/notes/N-1?review=2026-11-11", None)):
        refused = client.request(method, address, json=body, headers=FROM_THE_PAGE)
        assert refused.status_code == 409 and refused.json() == {"problem": service.UPDATED}, (address, refused.text[:200])
    assert client.post("/api/monday/files", files=[("files", ("a.csv", b"a,b\n1,2\n", "text/csv"))], headers=FROM_THE_PAGE).json() == {"problem": service.UPDATED}
    # an answer that fails because of the mix says why, also in the call sheet's frame; the window still has the mark
    def mixed(*_args, **_kwargs):
        raise ImportError("cannot import name 'confidence_words' from 'dashboard.views.words'")

    monkeypatch.setattr(monday, "page", mixed)
    failed = client.get("/api/monday")
    assert failed.status_code == 500 and failed.json()["problem"] == service.UPDATED and "confidence_words" not in failed.text
    assert failed.json()["mark"] in capsys.readouterr().err
    framed = client.get("/api/monday", headers={"Accept": "text/html"})
    assert framed.status_code == 500 and service.UPDATED in framed.text and "confidence_words" not in framed.text
    # signing out and in still work: they change nothing on disk, and the page shows the sentence there too
    assert client.delete("/api/session", headers=FROM_THE_PAGE).json()["notice"] == service.UPDATED
    assert _sign_in(client, "daniel").json()["notice"] == service.UPDATED
    # only a start again makes it whole: a new copy of the same folder says nothing
    fresh = TestClient(service.create_app(folder=folder, watch=True), base_url=HOME)
    assert "notice" not in fresh.get("/api/session").json() and fresh.get("/api/health").json()["updated"] is False


@pytest.mark.parametrize("week_added", [False, True])
def test_an_updated_copy_reads_its_list_as_it_is_and_never_builds_it_or_names_a_command(presenting_computer, tmp_path, monkeypatch, week_added):
    """Found by the launch tester, November 28, 2026. The folder was updated while its copy ran, so the files on disk
    carried a newer stamp than the list. With nothing added, Today and Pipeline answered 503 "…built by an older
    version of the tool. From the project folder run: python -m calder_abm.pipeline" under the bar (a teammate has no
    such command, and the bar already says what to do). With a week added, a GET built the list again with the older
    program still in memory (6 seconds). Now such a copy reads the list in place and builds nothing."""
    from calder_abm import db
    from dashboard import book

    folder = _a_folder(tmp_path)
    client = TestClient(service.create_app(folder=folder, watch=True), base_url=HOME, raise_server_exceptions=False)
    client.app.state.copy.every = 0
    assert _sign_in(client, "daniel").status_code == 200
    if week_added:
        name = client.get("/api/monday").json()["today"]["package"]["name"]
        assert client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200
    before = {address: client.get(address) for address in ("/api/monday", "/api/pipeline", "/api/accounts")}
    assert all(answer.status_code == 200 and "notice" not in answer.json() for answer in before.values())
    assert book.current_db() == (book.book_db() if week_added else book.demo_db())
    # the update: a file of the copy changes, and the rules on disk now carry another stamp than the list
    (folder / "calder_abm" / "rules.py").write_text("# rules, a newer version\n", encoding="utf-8")
    stamp = db.build_stamp()
    monkeypatch.setattr(db, "build_stamp", lambda: stamp + 1)
    assert not db.is_current(book.current_db())
    built: list = []
    monkeypatch.setattr(book, "rebuild", lambda *args, **kwargs: built.append(args))
    for address, was in before.items():
        answer = client.get(address)
        assert answer.status_code == 200 and answer.json()["notice"] == service.UPDATED, (address, answer.text[:300])
        assert "python -m" not in answer.text and "older version" not in answer.text
        assert {key: item for key, item in answer.json().items() if key != "notice"} == was.json(), address
    assert built == []  # no GET built the list with the older program
    if week_added:
        return
    # with no list at all there is still nothing to run by hand: the bar's own sentence, once
    book.current_db().unlink()
    gone = client.get("/api/pipeline")
    assert gone.status_code == 503 and gone.json() == {"problem": service.UPDATED, "notice": service.UPDATED} and built == []
    # a copy that was not updated keeps its sentence (the starter builds the list before it opens the pages)
    plain = TestClient(service.create_app(folder=folder), base_url=HOME, raise_server_exceptions=False)
    assert _sign_in(plain, "daniel").status_code == 200
    assert plain.get("/api/pipeline").json()["problem"].endswith("From the project folder run: python -m calder_abm.pipeline")


def _edit_later(path: Path, text: str) -> None:
    """Write a file as a person, git or an unzip does: after the copy read it, so its time of change moves. A test writes
    within the same moment, and some filesystems keep the time in ticks of a few milliseconds: a same-size edit inside
    one tick leaves size and time alike (found by a check on another Linux machine, December 1, 2026). So the time is
    moved on by two seconds, as it is by any real edit."""
    before = path.stat().st_mtime_ns if path.exists() else 0
    path.write_text(text)
    os.utime(path, ns=(before + 2_000_000_000, before + 2_000_000_000))


def test_the_folder_is_looked_at_cheaply_and_only_what_was_read_counts(tmp_path):
    """The fingerprint is each file's path, size and time of change (code_stamp): an edit is seen when its size or its
    time moves. An edit of the same size inside one tick of the filesystem's clock would not be, and no real update is
    that fast after a copy started; the edits here are made later, as real ones are (_edit_later)."""
    from server import check

    folder = _a_folder(tmp_path)
    stamp = check.code_stamp(folder)
    # what a computer or a person adds that no copy reads changes nothing: Finder's files, Python's own, the data
    for name in (".DS_Store", "server/.DS_Store", "dashboard/__pycache__/words.cpython-313.pyc", "calder_abm/rules.cpython-313.pyc", "supplied/x.csv", "data/calder_abm.db"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b"x")
    assert check.code_stamp(folder) == stamp
    # a file changed, added or removed under server/, dashboard/, calder_abm/ or config/ is a change
    for change in (lambda: _edit_later(folder / "config" / "today.yaml", "days_kept: 4\n"), lambda: (folder / "calder_abm" / "new.py").write_text(""),
                   lambda: (folder / "server" / "app.py").unlink()):
        change()
        assert check.code_stamp(folder) != stamp
        stamp = check.code_stamp(folder)
    # a copy that is not asked to watch (a test client) never says it, and one that is looks again only after a while
    quiet = check.ThisCopy(folder)
    _edit_later(folder / "config" / "today.yaml", "days_kept: 5\n")
    assert quiet.updated() is False
    watching = check.ThisCopy(folder, watch=True, every=3600)
    _edit_later(folder / "config" / "today.yaml", "days_kept: 6\n")
    assert watching.updated() is False  # not looked at again yet
    watching.every = 0
    assert watching.updated() is True
    _edit_later(folder / "config" / "today.yaml", "days_kept: 5\n")
    assert watching.updated() is True  # it stays said: the Python that was read is still the older one


def test_python_m_server_watches_its_folder_and_names_its_copy(built, monkeypatch, capsys):
    import uvicorn

    from server import check, site
    from server.__main__ import main

    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: seen.update(app=app, **options))
    monkeypatch.setattr(site, "problem", lambda: "")
    monkeypatch.setattr(check, "others", lambda port: [])
    assert main(["--port", "8799"]) == 0
    copy = seen["app"].state.copy
    assert copy.watch is True and copy.folder == check.PROJECT and copy.every == check.EVERY == 2.0
    printed = capsys.readouterr().out.splitlines()
    assert printed[-2] == f"{copy.line()}  (http://127.0.0.1:8799)" and printed[-1].startswith("Calder Hollis: http://127.0.0.1:8799  ")


# ----------------------------------------------------------------------------- the other copies on this computer


def _older(app):
    """A copy from before November 27, 2026: the same pages and sign-in, and no /api/health."""
    from fastapi.responses import JSONResponse

    async def older(scope, receive, send):
        if scope["type"] == "http" and scope["path"] == "/api/health":
            await JSONResponse({"problem": service.NOT_HERE}, status_code=404)(scope, receive, send)
            return
        await app(scope, receive, send)

    return older


async def _streamlit(scope, receive, send):
    """The earlier dashboard: its own page for every address, and "ok" at its health address."""
    from fastapi.responses import HTMLResponse, PlainTextResponse

    if scope["type"] == "http":
        reply = PlainTextResponse("ok") if scope["path"] == "/_stcore/health" else HTMLResponse("<!doctype html><title>Streamlit</title>")
        await reply(scope, receive, send)


async def _other(scope, receive, send):
    from fastapi.responses import PlainTextResponse

    if scope["type"] == "http":
        await PlainTextResponse("hello")(scope, receive, send)


def _through(copies: dict):
    """server.check.ask, answered by test clients instead of the network: each port's copy, or nothing."""

    def asking(port: int, path: str):
        found = copies.get(port)
        if found is None:
            return 0, None
        if found == "silent":
            return -1, None
        reply = TestClient(found, base_url=f"http://127.0.0.1:{port}").get(path, headers={"Accept": "application/json"})
        try:
            return reply.status_code, reply.json()
        except ValueError:
            return reply.status_code, reply.text

    return asking


def test_the_check_names_each_copy_the_newest_and_the_one_address_to_use(built, tmp_path, monkeypatch):
    """python -m server.check: which copies answer on this computer, the newest, and the one address to use. It ends
    with 0 only when exactly one copy of the pages answers and it is current."""
    from server import check

    here = {"words": "November 27, 2026 (2211d7a)", "commit": "2211d7a" + "0" * 33, "committed": "2026-11-27T19:02:00-05:00", "folder": str(check.PROJECT)}
    _a_version(monkeypatch)
    new = service.create_app()
    old = _older(service.create_app())
    ports = check.PORTS
    # the morning of the demo, as it was found: an old copy on 8760 and the new one on 8761, the earlier dashboard on
    # 8741, something else on 8762, and a port held by a program that does not answer
    lines, status = check.verdict(check.scan(ports, _through({8760: old, 8761: new, 8741: _streamlit, 8762: _other, 8763: "silent"})), here, ports)
    assert status == 2
    started = check.started_words(new.state.copy.started)
    assert lines == [
        f"This folder: {check.tail(check.PROJECT)}, the copy of November 27, 2026 (2211d7a).",
        "What answers on this computer:",
        "  http://127.0.0.1:8741: the earlier dashboard (Streamlit). This check does not look into it.",
        "  http://127.0.0.1:8760: an older copy. It does not say which copy it is: it was made before copies said their version.",
        f"  http://127.0.0.1:8761: the copy of November 27, 2026 (2211d7a), in {check.tail(check.PROJECT)}, started {started}.",
        "  http://127.0.0.1:8762: a program that is not the prototype.",
        "  http://127.0.0.1:8763: something holds this port and did not answer within 2 seconds (a copy that is stopped or busy).",
        "The newest: http://127.0.0.1:8761 (November 27, 2026 (2211d7a)).",
        "Use only http://127.0.0.1:8761, and close the window of every other copy.",
    ]
    # one copy, and the earlier dashboard beside it: all is well
    lines, status = check.verdict(check.scan(ports, _through({8761: new, 8741: _streamlit})), here, ports)
    assert status == 0 and lines[-1] == "Use http://127.0.0.1:8761."
    # none at all
    lines, status = check.verdict(check.scan(ports, _through({})), here, ports)
    assert status == 1 and lines[-1] == "No copy of the prototype answers on this computer (at ports 8741 and 8760 to 8779)."
    # only an older copy: the newest cannot be named, and nothing is current
    lines, status = check.verdict(check.scan(ports, _through({8760: old})), here, ports)
    assert status == 2 and lines[-1] == "No copy here is current. Close the window of every copy, then start the prototype once with its starter."
    # one copy, but older than the copy in this folder (the check is run from the new folder)
    _a_version(monkeypatch, words="November 24, 2026 (7585806)", commit="7585806" + "0" * 33, committed="2026-11-24T09:00:00-05:00")
    earlier = service.create_app()
    lines, status = check.verdict(check.scan(ports, _through({8760: earlier})), here, ports)
    assert status == 2 and lines[2].endswith("It is older than the copy in this folder.")
    # both: the newer one is named, whatever its port (the older one first, as on the owner's Mac)
    lines, status = check.verdict(check.scan(ports, _through({8760: earlier, 8762: new})), here, ports)
    assert status == 2 and lines[-2:] == ["The newest: http://127.0.0.1:8762 (November 27, 2026 (2211d7a)).", "Use only http://127.0.0.1:8762, and close the window of every other copy."]
    # two copies of one version (two folders): the one started last is the newest
    from datetime import timedelta

    _a_version(monkeypatch)
    later = service.create_app()
    later.state.copy.started = new.state.copy.started + timedelta(minutes=5)
    lines, status = check.verdict(check.scan(ports, _through({8760: new, 8761: later})), here, ports)
    assert status == 2 and lines[-2] == "The newest: http://127.0.0.1:8761 (November 27, 2026 (2211d7a))."
    # one copy whose folder changed while it ran
    folder = _a_folder(tmp_path)
    _a_version(monkeypatch)
    changed = service.create_app(folder=folder, watch=True)
    changed.state.copy.every = 0
    (folder / "config" / "today.yaml").write_text("days_kept: 9\n")
    lines, status = check.verdict(check.scan(ports, _through({8761: changed})), here, ports)
    assert status == 2 and lines[2].endswith("Its folder was changed while it ran: close its window and start it again.")


def test_the_check_runs_as_a_command(built, monkeypatch, capsys):
    import pytest

    from server import check

    asked = []

    def asking(port, path):
        asked.append(port)
        return 0, None

    monkeypatch.setattr(check, "ask", asking)
    assert check.main([]) == 1 and sorted(set(asked)) == [8741, *range(8760, 8780)]
    assert capsys.readouterr().out.splitlines()[-1] == "No copy of the prototype answers on this computer (at ports 8741 and 8760 to 8779)."
    asked.clear()
    assert check.main(["--ports", "8885-8886"]) == 1 and sorted(asked) == [8885, 8886]
    assert capsys.readouterr().out.splitlines()[-1] == "No copy of the prototype answers on this computer (at ports 8885 to 8886)."
    with pytest.raises(SystemExit):
        check.main(["--ports", "a lot"])
    assert check.read_ports("8741,8760-8762") == [8741, 8760, 8761, 8762]


def test_python_m_server_says_when_another_copy_answers(built, monkeypatch, capsys):
    """Found November 27, 2026: the new copy started at 8761 because an old one held 8760, and its window said only
    "Calder Hollis: http://127.0.0.1:8761". It now names the other copy too. It stops nothing."""
    import uvicorn

    from server import check, site
    from server.__main__ import main

    monkeypatch.setattr(uvicorn, "run", lambda app, **options: None)
    monkeypatch.setattr(site, "problem", lambda: "")
    _a_version(monkeypatch)
    copies = {8760: _older(service.create_app()), 8762: service.create_app(), 8741: _streamlit}
    asked = []
    through = _through(copies)
    monkeypatch.setattr(check, "ask", lambda port, path: asked.append(port) or through(port, path))
    assert main(["--port", "8761"]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert 8761 not in asked and 8741 not in asked  # its own port, and the earlier dashboard, are not its business
    started = check.started_words(copies[8762].state.copy.started)
    assert printed[:2] == [
        "Another copy of the prototype answers at http://127.0.0.1:8760: an older copy. It does not say which copy it is: it was made before "
        "copies said their version. The browser may show that one instead of this one: close its window.",
        f"Another copy of the prototype answers at http://127.0.0.1:8762: the copy of November 27, 2026 (2211d7a), in {check.tail(check.PROJECT)}, "
        f"started {started}. The browser may show that one instead of this one: close its window.",
    ]
    assert printed[-1].startswith("Calder Hollis: http://127.0.0.1:8761  ")
    # the ports it looks at are read when it starts, so a test run on other ports can point it there
    monkeypatch.setattr(check, "PAGE_PORTS", (8885, 8886))
    asked.clear()
    assert main(["--port", "8886"]) == 0 and sorted(set(asked)) == [8885]
    capsys.readouterr()
    # alone, it says nothing more; and a look that fails never stops the start
    monkeypatch.setattr(check, "ask", _through({}))
    assert main(["--port", "8761"]) == 0 and not [line for line in capsys.readouterr().out.splitlines() if line.startswith("Another copy")]

    def broken(port, path):
        raise RuntimeError("no look today")

    monkeypatch.setattr(check, "ask", broken)
    assert main(["--port", "8761"]) == 0 and capsys.readouterr().out.splitlines()[-1].startswith("Calder Hollis: http://127.0.0.1:8761  ")
