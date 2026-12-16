"""The service never shows a person a raw error (server/app.py). Whatever is asked, and however it goes wrong, the
answer is one calm line: {"problem": "..."} for the page's script, and one small page where the browser draws the
answer itself (the call sheet's frame, a link, an address typed in). No network: the test client talks to the
service inside this process."""

from __future__ import annotations

import asyncio
import json
import re
import warnings

import pytest

from dashboard import access
from dashboard.views import monday
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
# what a browser sends when it draws the answer itself: a frame, a link, an address typed in
AS_A_PAGE = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
REPORT = (
    "Folder: /Users/someone/Documents/calder-hollis-abm/supplied/20261128T013008Z/inbox\n"
    "Output: /Users/someone/Documents/calder-hollis-abm/supplied/20261128T013008Z/out\n"
    "This run did not use the demonstration files.\n\nFiles\n"
    "- broken.xlsx: the workbook could not be opened. It may be protected with a password, or damaged. It was not read.\n\n"
    "No usable rows were found. Nothing was built, and no missing value was filled in."
)


def _client(**options) -> TestClient:
    return TestClient(service.create_app(), base_url=HOME, **options)


def _signed_in(user_id: str = "daniel", **options) -> TestClient:
    client = _client(**options)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _calm(reply, status: int | None = None) -> str:
    """The one line a JSON problem says; fails when the answer is anything else."""
    assert reply.headers["content-type"].startswith("application/json"), reply.text[:200]
    data = reply.json()
    assert set(data) <= {"problem", "mark", "notice"} and isinstance(data.get("problem"), str), data
    said = data["problem"]
    assert said and "\n" not in said and len(said) < 700, said
    assert not re.search(r"Traceback|File \"|Error:|Exception|<html|/Users/|/home/", said), said
    if status is not None:
        assert reply.status_code == status, (reply.status_code, said)
    return said


def _a_calm_page(reply, status: int) -> str:
    """The sentence of a problem that the browser draws itself; fails when it is not the small page."""
    assert reply.status_code == status and reply.headers["content-type"].startswith("text/html"), (reply.status_code, reply.text[:200])
    # the page around the frame may show it, and nothing else may; it runs no script and fetches nothing
    assert reply.headers["content-security-policy"] == "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'"
    assert reply.headers["x-frame-options"] == "SAMEORIGIN" and reply.headers["cache-control"] == "no-store" and reply.headers["x-content-type-options"] == "nosniff"
    text = reply.text
    assert "<script" not in text and "http://" not in text and "https://" not in text and "Traceback" not in text and '{"problem"' not in text
    return re.search(r'<p role="alert">(.*?)</p>', text, re.S).group(1)


def test_a_problem_in_the_call_sheets_frame_is_a_small_page_the_frame_may_show(built):
    """After a restart, a page left open asks for the call sheet in its frame. The answer was JSON that no frame may
    show (frame-ancestors 'none'), so the browser drew its own "127.0.0.1 refused to connect" (found November 26, 2026)."""
    nobody = _client()
    for address in ("/api/accounts/ACC-001/call-sheet", "/api/partners/sheet", "/api/monday"):
        assert _a_calm_page(nobody.get(address, headers=AS_A_PAGE), 401) == service.SIGN_IN_FIRST, address
        assert service.RELOAD_AND_SIGN_IN in nobody.get(address, headers=AS_A_PAGE).text
        # the page's own script asks for JSON and still gets the sentence alone, which no frame may show
        plain = nobody.get(address)
        assert _calm(plain, 401) == service.SIGN_IN_FIRST and "frame-ancestors 'none'" in plain.headers["content-security-policy"]
    daniel = _signed_in()
    # a company that is not there, and an address that cannot be read, in the frame
    assert _a_calm_page(daniel.get("/api/accounts/NOT-A-COMPANY/call-sheet", headers=AS_A_PAGE), 404).startswith("That company is not one of yours")
    assert _a_calm_page(daniel.get("/api/accounts/ACC-001/call-sheet?download=maybe", headers=AS_A_PAGE), 422) == service.NOT_UNDERSTOOD
    assert _a_calm_page(daniel.get("/api/nothing-here", headers=AS_A_PAGE), 404) == service.NOT_HERE
    assert service.RELOAD_AND_SIGN_IN not in daniel.get("/api/nothing-here", headers=AS_A_PAGE).text
    # a request from another host name, drawn by the browser
    elsewhere = TestClient(daniel.app, base_url="http://evil.example").get("/api/session", headers=AS_A_PAGE)
    assert _a_calm_page(elsewhere, 400) == service.NOT_THIS_COMPUTER
    # the sheet itself is unchanged
    sheet = daniel.get("/api/accounts/ACC-001/call-sheet", headers=AS_A_PAGE)
    assert sheet.status_code == 200 and "Call sheet" in sheet.text


def test_the_words_of_a_problem_are_escaped_on_the_small_page():
    page = service.problem_page('<img src=x onerror=alert(1)> & "more"', "Then <b>this</b>.")
    assert "<img" not in page and "&lt;img src=x onerror=alert(1)&gt; &amp; &quot;more&quot;" in page and "Then &lt;b&gt;this&lt;/b&gt;." in page
    assert page.startswith("<!DOCTYPE html>") and "<title>Calder Hollis</title>" in page


def test_an_unexpected_problem_is_one_sentence_with_a_mark_the_window_prints_too(built, monkeypatch, capsys):
    """Anything no route expected: the sentence stays, with a short mark (four letters and the time) that the window
    prints too, so a person can match the page to the window. Never the error itself, in any form."""

    def broken(*_args, **_kwargs):
        raise RuntimeError("a secret detail from /Users/someone/Documents/calder-hollis-abm/dashboard/views/monday.py")

    monkeypatch.setattr(monday, "page", broken)
    daniel = _signed_in(raise_server_exceptions=False)
    reply = daniel.get("/api/monday")
    said = _calm(reply, 500)
    mark = reply.json()["mark"]
    assert re.fullmatch(r"[BCDFGHJKLMNPQRSTVWXZ]{4}, \d{1,2}:\d\d:\d\d [AP]M", mark)
    assert said == f"{service.WENT_WRONG} Look there for {mark}."
    assert "secret detail" not in reply.text and "RuntimeError" not in reply.text
    printed = capsys.readouterr().err
    assert mark in printed and "RuntimeError: a secret detail" in printed
    # this answer is sent from outside the guard: it brings the safety headers itself (it had none before)
    assert reply.headers["cache-control"] == "no-store" and reply.headers["x-content-type-options"] == "nosniff"
    assert reply.headers["content-security-policy"] == service.CSP and reply.headers["x-frame-options"] == "DENY"
    # each one has its own mark, and where the browser draws the answer it is the small page, never the error
    again = daniel.get("/api/monday", headers=AS_A_PAGE)
    shown = _a_calm_page(again, 500)
    assert shown.startswith(service.WENT_WRONG + " Look there for ") and "secret detail" not in again.text and "RuntimeError" not in again.text
    assert shown != said


def test_a_report_of_several_lines_is_said_on_one_line_without_a_folder_path():
    said = service.one_line(REPORT + " Nothing from it was stored.")
    assert said == (
        "broken.xlsx: the workbook could not be opened. It may be protected with a password, or damaged. It was not read. "
        "No usable rows were found. Nothing was built, and no missing value was filled in. Nothing from it was stored."
    )
    assert service.Problem(400, REPORT).text == said.removesuffix(" Nothing from it was stored.")
    # one line stays as it is
    for line in ("Sign in first.", "That passcode does not match. Nothing was opened.", ""):
        assert service.one_line(line) == line
    # many files: the first of them, how many more, and the closing sentences, within a few lines of a page
    many = REPORT.replace("- broken.xlsx", "\n".join(f"- file{at}.xlsx: the workbook could not be opened. It was not read." for at in range(40)) + "\n- broken.xlsx")
    said = service.one_line(many)
    assert len(said) <= service.LONGEST and "\n" not in said and "/Users/" not in said
    assert said.startswith("file0.xlsx: the workbook could not be opened.") and " more. No usable rows were found." in said
    shown = said.count(".xlsx:")
    assert f"And {41 - shown} more." in said


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    return _signed_in()


def test_adding_a_file_that_cannot_be_read_is_said_in_one_line(daniel, presenting_computer):
    """A workbook that cannot be opened, added without the screening first: the answer was the intake's whole report,
    seven lines that began with the full path of the data folder on this computer (found November 27, 2026)."""
    for name, data in (("broken.xlsx", b"this is not a workbook"), ("empty.csv", b"")):
        reply = daniel.post("/api/monday/files", files=[("files", (name, data, "application/octet-stream"))], headers=FROM_THE_PAGE)
        said = _calm(reply, 400)
        assert said.startswith(f"{name}: ") and said.endswith("Nothing from it was stored.") and str(presenting_computer) not in reply.text, said
    assert daniel.get("/api/monday").json()["today"]["start_again"] is None  # and nothing of it is on the list


def test_a_request_too_large_is_refused_before_any_of_it_is_read():
    """A body that says it is larger than the 25 MB of files a person may add is not read at all. Before, a file of
    any size was copied to this computer's temporary folder, and a JSON body of any size was read into memory."""
    seen: list[dict] = []

    async def inside(scope, receive, send):
        raise AssertionError("the request reached the service")

    async def receive():
        raise AssertionError("the body was read")

    async def send(message):
        seen.append(message)

    def ask(path: str, size: str) -> tuple[int, dict]:
        seen.clear()
        scope = {"type": "http", "method": "POST", "path": path, "headers": [(b"host", b"127.0.0.1:8760"), (b"x-calder", b"1"), (b"content-length", size.encode())]}
        asyncio.run(service.Guard(inside)(scope, receive, send))
        return seen[0]["status"], json.loads(seen[1]["body"])

    assert ask("/api/session", str(service.MOST_BODY + 1)) == (413, {"problem": service.TOO_MUCH})
    assert ask("/api/monday/files", str(10**12)) == (413, {"problem": service.TOO_MUCH_FILES})
    assert ask("/api/monday/screen", str(10**12)) == (413, {"problem": service.TOO_MUCH_FILES})
    assert ask("/api/session", "a lot") == (400, {"problem": service.NOT_UNDERSTOOD})
    # a size the service takes goes through to it
    with pytest.raises(AssertionError, match="reached the service"):
        ask("/api/monday/files", str(service.MOST_BODY))


def test_a_body_sent_in_pieces_is_stopped_at_the_same_limit(built):
    """A body that does not say its size is counted as it arrives."""

    def pieces():
        for _ in range(service.MOST_BODY // (1024 * 1024) + 2):
            yield b"x" * (1024 * 1024)

    client = _client()
    assert _calm(client.post("/api/session", content=pieces(), headers=FROM_THE_PAGE | {"Content-Type": "application/json"}), 413) == service.TOO_MUCH
    files = client.post("/api/monday/files", content=pieces(), headers=FROM_THE_PAGE | {"Content-Type": "multipart/form-data; boundary=x"})
    assert _calm(files, 413) == service.TOO_MUCH_FILES


def test_every_route_answers_bad_input_with_one_calm_line(built):
    """Each address with what a tired person, an old tab or a broken script can send it: a company that is not there, a
    date that is not on the list or is far in the future, the wrong kind of body, a missing header. Every answer is a
    2xx (the date falls back to the last one) or one calm line; never a 500, a traceback or a page of the framework's."""
    daniel = _signed_in(raise_server_exceptions=False)
    abc = next(item["id"] for item in daniel.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    note = {"text": "A call.", "day": "2026-11-11", "outcome": "", "review": "2026-11-11"}
    as_json = FROM_THE_PAGE | {"Content-Type": "application/json"}
    reads = [
        ("/api/accounts/NOT-A-COMPANY", 404), ("/api/accounts/NOT-A-COMPANY/proof", 404), ("/api/accounts/NOT-A-COMPANY/call-sheet", 404),
        ("/api/accounts/NOT-A-COMPANY/ask", 404), (f"/api/accounts/{'A' * 3000}", 404), ("/api/accounts/..%2f..%2fconfig%2froles.yaml", 404),
        (f"/api/accounts/{abc}?review=2031-01-01", 200), (f"/api/accounts/{abc}?review=9999-12-31", 200), (f"/api/accounts/{abc}?review=yesterday", 200),
        (f"/api/accounts/{abc}?review={'9' * 5000}", 200), (f"/api/accounts/{abc}/proof?review=1900-01-01", 200),
        (f"/api/accounts/{abc}/call-sheet?review=9999-12-31", 200), (f"/api/accounts/{abc}/call-sheet?download=maybe", 422),
        ("/api/accounts?review=2031-01-01", 200), ("/api/pipeline?review=9999-12-31&owner=Nobody%20At%20All&q=" + "z" * 3000, 200),
        ("/api/pipeline?act_now=perhaps", 422), ("/api/partners?review=9999-12-31&period=For%20ever", 200),
        ("/api/partners/programs/NOT-A-PROGRAM", 404), ("/api/partners/sheet?review=2031-01-01&period=x", 200),
        ("/api/nothing-here", 404), ("/api/" + "a" * 3000, 404), ("/assets/nothing.js", 404),
    ]
    for address, status in reads:
        reply = daniel.get(address)
        assert reply.status_code == status, (address[:80], reply.status_code, reply.text[:200])
        if status != 200:
            _calm(reply)
    changes = [
        ("POST", f"/api/accounts/{abc}/ask", {"question": "", "review": "2026-11-11"}, 400),
        ("POST", f"/api/accounts/{abc}/ask", {"question": "q" * 601, "review": "2026-11-11"}, 422),
        ("POST", f"/api/accounts/{abc}/ask", {"question": "Why?", "review": "9999-12-31", "live": "perhaps"}, 422),
        ("POST", "/api/accounts/NOT-A-COMPANY/ask", {"question": "Why?", "review": "2026-11-11"}, 404),
        ("POST", f"/api/accounts/{abc}/notes", note | {"day": "9999-12-31"}, 400),
        ("POST", f"/api/accounts/{abc}/notes", note | {"day": "yesterday"}, 400),
        ("POST", f"/api/accounts/{abc}/notes", note | {"day": "1066-10-14"}, 400),
        ("POST", f"/api/accounts/{abc}/notes", note | {"review": "2031-01-01"}, 404),
        ("POST", f"/api/accounts/{abc}/notes", note | {"text": "x" * 4001}, 422),
        ("POST", f"/api/accounts/{abc}/notes", note | {"outcome": "Not an outcome"}, 400),
        ("POST", f"/api/accounts/{abc}/notes", [1, 2, 3], 422),
        ("POST", "/api/accounts/NOT-A-COMPANY/notes", note, 404),
        ("DELETE", f"/api/accounts/{abc}/notes/NOT-A-NOTE?review=2026-11-11", None, 400),
        ("DELETE", f"/api/accounts/{abc}/notes/NOT-A-NOTE", None, 422),
        ("DELETE", f"/api/accounts/{abc}/notes/NOT-A-NOTE?review=9999-12-31", None, 404),
        ("POST", "/api/monday/package", {"name": "No such week.xlsx"}, 409),
        ("POST", "/api/monday/package", {"name": "../../config/roles.yaml"}, 409),
        ("POST", "/api/monday/package", {"name": "x" * 201}, 422),
        ("POST", "/api/monday/package", {}, 422),
        ("POST", "/api/monday/screen", {"files": "a.csv"}, 422),
        ("POST", "/api/monday/files", {"files": "a.csv"}, 422),
        ("POST", "/api/monday/read-with-ai", None, 409),
        ("POST", "/api/session", {"person": "daniel"}, 422),
        ("POST", "/api/session", {"person": "daniel", "passcode": "wrong"}, 401),
        ("PUT", "/api/session", {}, 405),
        ("PATCH", "/api/monday", {}, 405),
    ]
    for method, address, body, status in changes:
        reply = daniel.request(method, address, json=body, headers=FROM_THE_PAGE)
        assert reply.status_code == status, (method, address[:80], reply.status_code, reply.text[:200])
        _calm(reply)
    # the wrong content type, no content type, no body, a body that is not JSON
    for headers, content in ((FROM_THE_PAGE | {"Content-Type": "text/plain"}, json.dumps(note)), (FROM_THE_PAGE, json.dumps(note)), (as_json, ""), (as_json, "not json at all"),
                             (FROM_THE_PAGE | {"Content-Type": "application/x-www-form-urlencoded"}, "text=A+call.")):
        assert _calm(daniel.post(f"/api/accounts/{abc}/notes", content=content, headers=headers), 422) == service.NOT_UNDERSTOOD
    # a missing header: the change did not come from the page; another host name; another site
    assert _calm(daniel.post(f"/api/accounts/{abc}/notes", json=note), 403) == service.NOT_FROM_THE_PAGE
    assert _calm(daniel.post(f"/api/accounts/{abc}/notes", json=note, headers=FROM_THE_PAGE | {"Origin": "http://evil.example"}), 403) == service.NOT_FROM_THE_PAGE
    assert _calm(TestClient(daniel.app, base_url="http://evil.example").get("/api/session"), 400) == service.NOT_THIS_COMPUTER
    # files: not an export, the wrong field, no file, too many, a form cut off half way, headings that are not JSON
    csv = ("a.csv", b"a,b\n1,2\n", "text/csv")
    for files, data, status in (
        ([("files", ("notes.txt", b"hello", "text/plain"))], None, 400), ([("wrong", csv)], None, 422), ([("files", csv)], {"headings": "{not json"}, 400),
        ([("files", (f"f{at}.csv", b"a,b\n1,2\n", "text/csv")) for at in range(1200)], None, 400),
    ):
        for address in ("/api/monday/screen", "/api/monday/files"):
            if data and address.endswith("screen"):
                continue
            reply = daniel.post(address, files=files, data=data, headers=FROM_THE_PAGE)
            assert reply.status_code == status, (address, reply.status_code, reply.text[:200])
            _calm(reply)
    cut = daniel.post("/api/monday/screen", content=b'--x\r\nContent-Disposition: form-data; name="files"; filename="a.csv"\r\n\r\na,b\r\n1,', headers=FROM_THE_PAGE | {"Content-Type": "multipart/form-data; boundary=x"})
    assert cut.status_code in (400, 422) and _calm(cut)
    # nothing above was stored or changed
    assert daniel.get("/api/monday").json()["today"]["start_again"] is None


def test_after_a_restart_every_answer_says_to_sign_in_again_because_the_copy_was_restarted(built):
    """A page signed in, then its copy started again: the call sheet's frame, the partners' sheet and every page's
    script are told why the sign-in is gone. "Sign in first." stays for a browser that never signed in here, or that
    signed out: the copy was not restarted then."""
    import http.cookiejar

    browser = http.cookiejar.CookieJar()
    _signed_in(cookies=browser)
    again = _client(cookies=browser)  # the same browser; the copy was started again on the same port
    for address in ("/api/accounts/ACC-001/call-sheet", "/api/partners/sheet"):
        framed = again.get(address, headers=AS_A_PAGE)
        assert _a_calm_page(framed, 401) == service.RESTARTED == "Sign in again: this copy was restarted.", address
        assert service.RELOAD_AND_SIGN_IN in framed.text
    assert _calm(again.get("/api/monday"), 401) == service.RESTARTED
    assert _calm(again.post("/api/monday/package", json={"name": "anything"}, headers=FROM_THE_PAGE), 401) == service.RESTARTED
    # the sign-in screen the page then shows says it too, above the form
    screen = again.get("/api/session").json()
    assert screen["signed_in"] is False and screen["why"] == service.RESTARTED
    # signed in again: all is as before
    assert again.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    assert again.get("/api/monday").status_code == 200 and "why" not in again.get("/api/session").json()
    # never signed in here, or signed out here with the old token still sent: not a restart
    assert _calm(_client().get("/api/monday"), 401) == service.SIGN_IN_FIRST and "why" not in _client().get("/api/session").json()
    token = next(cookie.value for cookie in browser if cookie.name == service.COOKIE)
    assert again.delete("/api/session", headers=FROM_THE_PAGE).status_code == 200 and not list(browser)
    again.cookies.set(service.COOKIE, token)
    assert _calm(again.get("/api/monday"), 401) == service.SIGN_IN_FIRST and "why" not in again.get("/api/session").json()
    # the name every port shared until November 27 may be an older copy's on another port: it is no sign of a restart here
    older = _client()
    older.cookies.set(service.OLD_COOKIE, "a-token-of-an-older-copy")
    assert _calm(older.get("/api/monday"), 401) == service.SIGN_IN_FIRST
