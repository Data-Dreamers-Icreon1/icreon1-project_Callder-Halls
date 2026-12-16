"""The service: sign-in, the checks on every request, the pages' data, and the built pages.

Every reply to /api/ is JSON. A problem is one sentence a person can read, {"problem": "..."}, and the page shows
it as it is. What a person may see is decided here on every request, from config/roles.yaml (dashboard/access.py):
their role's pages, and for an account leader their own companies only. The browser is never trusted to decide.
"""

from __future__ import annotations

import html
import json
import re
import secrets
import sys
import tempfile
import threading
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, File, Form, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException

from calder_abm.config_loader import SettingsError, explain
from calder_abm.db import connect, is_current
from calder_abm.paths import FOLDER
from dashboard import access, book, folders
from dashboard.views import (
    account,
    add_data,
    ask_ai,
    frame,
    monday,
    partners_page,
    pipeline,
    proof,
    read_ai,
    sign_in,
    today,
)
from dashboard.views import record as record_view
from dashboard.views.words import covering_lines
from server import check, site
from server.sessions import Sessions

PORT = 8760
# The sign-in is a cookie named for the port. A browser keeps one set of cookies for 127.0.0.1 and sends them to
# every port, so with one name a sign-in on a second copy replaced the first copy's, and the first one then said
# "Sign in first." (found November 26, 2026: an old copy on 8760, a new one on 8761).
OLD_COOKIE = "calder_session"  # the name every port shared until November 27, 2026: still read, never set


def cookie_name(port: int) -> str:
    return f"{OLD_COOKIE}_{port}"


COOKIE = cookie_name(PORT)  # the name on the first port
HOSTS = {"127.0.0.1", "localhost"}
READS = {"GET", "HEAD"}
# The pages load their script, styles and typefaces from this service only, and talk to nothing else.
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    # what the browser's default already holds, said in the answer: the page itself may ask for the microphone (the
    # voice note; the browser still asks the person), no frame of another origin may, and no camera or location at all
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
}
NOT_HERE = "There is nothing at this address."
NOT_THIS_COMPUTER = "This service answers only on this computer (127.0.0.1)."
NOT_FROM_THE_PAGE = "This change did not come from the prototype's own page, so nothing was changed."
NOT_UNDERSTOOD = "The request was not understood. Nothing was changed."
SIGN_IN_FIRST = "Sign in first."
# Said when the browser holds a sign-in this copy never handed out: it was signed in before the copy started again.
RESTARTED = "Sign in again: this copy was restarted."
# Said where the browser draws a 401 itself (the call sheet's frame): the page around it still shows the earlier sign-in.
RELOAD_AND_SIGN_IN = "Reload the page, then sign in."
WENT_WRONG = "Something went wrong on this computer. The window where the prototype runs says what."
UPDATED = check.UPDATED  # "This copy was updated while it was running. Close its window and start it again."
# True while a request is answered by a copy whose folder changed under it (set by Guard): the list is then read as it
# is, never built by the older program and never measured against the newer files on disk (account_list).
HALF_NEW: ContextVar[bool] = ContextVar("calder_half_new", default=False)
TOO_MUCH = "That is more than this service takes in one go (25 MB). Nothing was changed."
TOO_MUCH_FILES = "These files are larger than 25 MB together. Nothing was stored."
# One build of the account list at a time: two pages opened together must not both start one.
LIST_LOCK = threading.Lock()
# A problem is said in a few plain sentences on one line: at most this many letters of a longer report are kept.
LONGEST = 600
# The call sheet's frame, a link and an address typed into the browser are drawn by the browser itself, not by the
# page's script, so a problem there is one small page of its own. The page may show it in its own frame.
SHOWN = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'",
    "X-Frame-Options": "SAMEORIGIN",
}
# Letters for the mark of an unexpected problem. No vowels, so four of them never spell a word.
MARK_LETTERS = "BCDFGHJKLMNPQRSTVWXZ"


_ORDINARY = re.compile(r": (read as [^:]*\.$|unused headings: |\d+ rows? used\. \d+ rows? not used\.$)")


def one_line(text: object) -> str:
    """A problem as one line a person can read. A report of several lines (the intake's, when nothing in a file could
    be read) is cut down to what it says about each file and its closing sentences: no heading, and no line that
    only names a folder on this computer. Found November 27, 2026: adding a workbook that could not be opened
    answered seven lines that began with the full path of the data folder."""
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    if len(lines) <= 1:
        return " ".join(lines)
    last = max((at for at, line in enumerate(lines) if line.startswith("- ")), default=-1)
    items = list(dict.fromkeys(line[2:].strip() for line in lines[: last + 1] if line.startswith("- ")))
    # The cause comes first: the report's ordinary lines (what a file was read as, its unused headings, its row
    # counts) say nothing about why the add was refused, and four of them stood before the cause (finding D12).
    causes = [item for item in items if not _ORDINARY.search(item)]
    items = causes or items
    closing = [line for line in lines[last + 1 :] if line.endswith((".", "!", "?"))] or ([] if items else [lines[-1]])
    if len(" ".join(items + closing)) > LONGEST:  # many files: the first of them, how many more, the closing sentences
        first: list[str] = []
        for item in items:
            if len(" ".join([*first, item, *closing])) > LONGEST:
                break
            first.append(item)
        if len(first) < len(items):
            items = [*first, f"And {len(items) - len(first)} more."]
    return " ".join(items + closing)


def clock_time(at: datetime) -> str:
    """A time of day as a person reads it on this computer: 7:31:05 PM."""
    return f"{at.hour % 12 or 12}:{at:%M:%S} {'AM' if at.hour < 12 else 'PM'}"


def wants_a_page(accept: str | None) -> bool:
    """True when the browser itself will draw the answer (the call sheet's frame, a link, an address typed in): it
    asks for HTML. The page's own script asks for JSON, and shows the sentence where the button was."""
    return "text/html" in (accept or "").lower()


def problem_page(text: str, how: str = "") -> str:
    """A problem as one small page: the sentence, and under it what to do when there is something to do. It needs no
    script and no other file, and its words are escaped."""
    more = f'<p class="how">{html.escape(how)}</p>\n' if how else ""
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(frame.FIRM)}</title>\n"
        "<style>body{margin:0;padding:24px;font:16px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;color:#1a2230;background:#fff}"
        "p{margin:0 0 8px;max-width:60ch}.how{color:#5f6b7a}</style>\n"
        f'</head>\n<body>\n<p role="alert">{html.escape(text)}</p>\n{more}</body>\n</html>\n'
    )


def problem_reply(accept: str | None, status: int, text: str, headers: dict[str, str] | None = None, **more: object) -> Response:
    """The answer that says a problem: JSON for the page's script, {"problem": "..."} and nothing a person cannot read;
    one small page where the browser draws the answer itself. more: other fields of the JSON answer."""
    if wants_a_page(accept):
        how = RELOAD_AND_SIGN_IN if status == 401 else ""
        return HTMLResponse(problem_page(text, how), status_code=status, headers=(headers or {}) | SHOWN)
    return JSONResponse({"problem": text, **more}, status_code=status, headers=headers)


class Problem(Exception):
    """A reply that is a problem: the HTTP status and one sentence for the person."""

    def __init__(self, status: int, text: str) -> None:
        text = one_line(text)
        super().__init__(text)
        self.status = status
        self.text = text


class SignIn(BaseModel):
    person: str = Field(max_length=64)
    passcode: str = Field(max_length=256)


class NewFolder(BaseModel):
    name: str = Field(max_length=200)


class PickFolder(BaseModel):
    key: str = Field(max_length=60)


class Package(BaseModel):
    name: str = Field(max_length=200)


# A file of one's own: at most this much in one go. An export of a few weeks is far smaller.
MOST_BYTES = 25 * 1024 * 1024
# The whole of one request: those files and the form around them. A request that says it is larger is not read.
MOST_BODY = MOST_BYTES + 1024 * 1024
UPLOADS = {"/api/monday/screen", "/api/monday/files"}


def refused(method: str, headers: dict[str, str]) -> tuple[int, str] | None:
    """Why a request is turned away before anything reads it, or None.

    The Host must be this computer, so a web page elsewhere cannot reach the service through a name that points
    here. A change (anything but GET and HEAD) must carry the header X-Calder: 1, which only the page's own script
    sends; a form on another site cannot set it. When the browser names where the change came from, that must be
    this computer too."""
    if urlsplit("//" + headers.get("host", "")).hostname not in HOSTS:
        return 400, NOT_THIS_COMPUTER
    if method not in READS:
        if headers.get("x-calder") != "1":
            return 403, NOT_FROM_THE_PAGE
        origin = headers.get("origin")
        if origin is not None and urlsplit(origin).hostname not in HOSTS:
            return 403, NOT_FROM_THE_PAGE
    return None


def too_much(path: str, headers: dict[str, str]) -> tuple[int, str] | None:
    """Why a request is turned away for its size before any of it is read, or None. The files a person adds are 25 MB
    together at most; nothing else the pages send is near that. Before this, a file of any size was copied to this
    computer's temporary folder, and a body of any size was read into memory, before it was refused."""
    try:
        size = int(headers.get("content-length") or 0)
    except ValueError:
        return 400, NOT_UNDERSTOOD
    if size > MOST_BODY:
        return 413, TOO_MUCH_FILES if path in UPLOADS else TOO_MUCH
    return None


def with_notice(body: bytes, notice: str) -> bytes:
    """A JSON answer with the sentence the page shows as a bar added to it; any other body as it is."""
    try:
        data = json.loads(body)
    except ValueError:
        return body
    if not isinstance(data, dict) or "notice" in data:
        return body
    return json.dumps(data | {"notice": notice}, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


class Guard:
    """Checks every request (refused, too_much) and adds the safety headers to every reply. No request is logged.
    copy: this copy (server.check.ThisCopy). Once its folder has changed under it, every answer of /api/ carries the
    sentence UPDATED as "notice", and a change is refused with it: the Python already read and the files on disk are
    no longer one version (found November 26, 2026: "Prepare the call" failed with an ImportError)."""

    def __init__(self, app, copy: check.ThisCopy | None = None) -> None:
        self.app = app
        self.copy = copy

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode("latin-1").lower(): value.decode("latin-1") for key, value in scope["headers"]}
        no = refused(scope["method"], headers) or too_much(scope["path"], headers)
        if no:
            await problem_reply(headers.get("accept"), no[0], no[1], headers=HEADERS | {"Cache-Control": "no-store"})(scope, receive, send)
            return
        api = scope["path"].startswith("/api/")
        HALF_NEW.set(self.copy is not None and self.copy.updated())
        notice = UPDATED if api and HALF_NEW.get() else ""
        # signing in and out still work: they change nothing on disk, and the page then shows the sentence as well
        if notice and scope["method"] not in READS and scope["path"] != "/api/session":
            await problem_reply(headers.get("accept"), 409, UPDATED, headers=HEADERS | {"Cache-Control": "no-store"})(scope, receive, send)
            return
        held: list = []  # the start of a JSON answer, kept until its body is whole, when the notice is added to it
        parts: list[bytes] = []
        taken = 0

        async def receive_counted():
            # a body that did not say its size (sent in pieces) is counted as it arrives, and stopped at the same limit
            nonlocal taken
            message = await receive()
            if message["type"] == "http.request":
                taken += len(message.get("body") or b"")
                if taken > MOST_BODY:
                    raise HTTPException(status_code=413)
            return message

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                for key, value in HEADERS.items():
                    out.setdefault(key, value)
                if api:
                    out["Cache-Control"] = "no-store"
                if notice and out.get("content-type", "").startswith("application/json"):
                    held.append(message)
                    return
            elif held and message["type"] == "http.response.body":
                parts.append(message.get("body") or b"")
                if message.get("more_body"):
                    return
                body = with_notice(b"".join(parts), notice)
                MutableHeaders(scope=held[0])["content-length"] = str(len(body))
                await send(held[0])
                await send({"type": "http.response.body", "body": body, "more_body": False})
                return
            await send(message)

        # Which data this request works on (dashboard/folders.py): the folder the signed-in person chose, for this
        # request only. Everything kept beside the data is then read and written there (calder_abm/paths.py, FOLDER).
        folder = None
        app = scope.get("app")
        if api and app is not None:
            request = Request(scope)
            token = token_of(request)
            key = app.state.sessions.folder(token)
            user = app.state.sessions.who(token) if key else None
            folder = folders.path_of(user, key) if user else None
        marked = FOLDER.set(folder)
        try:
            await self.app(scope, receive_counted, send_with_headers)
        finally:
            FOLDER.reset(marked)


# ----------------------------------------------------------------------------- who is asking


def port_of(scope) -> int:
    """The port a request came in on: the listening port, or else the one in the address the browser used."""
    server = scope.get("server")
    if server and len(server) > 1 and server[1]:
        return int(server[1])
    host = next((value.decode("latin-1") for key, value in scope.get("headers") or [] if key.lower() == b"host"), "")
    try:
        return urlsplit("//" + host).port or PORT
    except ValueError:
        return PORT


def token_of(request: Request) -> str | None:
    """The sign-in this browser holds for this copy: the cookie named for its port, or the name every port shared."""
    return request.cookies.get(cookie_name(port_of(request.scope))) or request.cookies.get(OLD_COOKIE)


def restarted(request: Request) -> bool:
    """The browser holds a sign-in for this copy's port that this copy never handed out: it was handed out before the
    copy was started again. The name every port shared is not counted: it may be an older copy's on another port."""
    token = request.cookies.get(cookie_name(port_of(request.scope)))
    return bool(token) and not request.app.state.sessions.seen(token)


def person(request: Request) -> dict:
    """The person signed in on this browser; a 401 problem when nobody is, which says why when the copy restarted."""
    user = request.app.state.sessions.who(token_of(request))
    if not user:
        raise Problem(401, RESTARTED if restarted(request) else SIGN_IN_FIRST)
    return user


def page(name: str):
    """A check that the person's role has this page (config/roles.yaml)."""

    def allowed(user: Annotated[dict, Depends(person)]) -> dict:
        if name not in access.pages(user):
            raise Problem(403, f"{name} is not one of your pages.")
        return user

    return allowed


def folder_person(user: Annotated[dict, Depends(person)]) -> dict:
    """A person who may choose which data to work on: one whose role adds files (dashboard/folders.py)."""
    if not access.can_add(user):
        raise Problem(403, "Folders are for a person who adds files.")
    return user


def signed_in(user: dict, chosen: str | None = "") -> dict:
    """chosen: which data this sign-in works on ("" the existing data, a folder's key, None while not chosen yet)."""
    return {
        # which data the person is in, and whether the page asks first (an account leader, once after each sign-in)
        "folder": folders.chip(user, chosen or "") | {"ask": chosen is None and access.can_add(user), "may": access.can_add(user)},
        "signed_in": True,
        "firm": frame.firm(),
        "person": frame.person(user),
        "pages": frame.pages(user),
        "back": frame.back(user),
        "may": frame.may(user),
        "always": frame.ALWAYS,
        "always_short": frame.ALWAYS_SHORT,
        "words": frame.words(user),
        "find": frame.find(user),
        "theme": frame.theme(),
    }


def signed_out() -> dict:
    return {"signed_in": False, "firm": frame.firm(), "sign_in": sign_in.screen(), "words": frame.words(), "theme": frame.theme()}


@contextmanager
def account_list(held: bool = False, as_it_was: bool = False, shared: bool = True) -> Iterator:
    """The one account list, built first when added files and the last build disagree, as the dashboard does.
    held: the caller already holds LIST_LOCK (a change to the list is under way).
    as_it_was: a page that reads only the list's database and its manifest (Pipeline, For the partners). While a change
    holds LIST_LOCK it does not wait: it reads the list in place, which is whole, and says so (book.newer_line).
    Every page reads inside book.reading, so a new list is never put in place while a page reads the old one.
    shared=False: a request that can take long (a question sent to the AI, up to its time limit) reads as before,
    outside book.reading, so a change is never kept waiting behind it."""
    half_new = HALF_NEW.get()  # the bar says what to do (UPDATED); "run python -m ..." under it was the wrong advice
    if half_new:
        pass
    elif held:
        _ensure()
    elif not as_it_was:
        with LIST_LOCK:
            _ensure()
    elif LIST_LOCK.acquire(blocking=False):  # no change under way: the list is made current first, as for any page
        try:
            _ensure()
        finally:
            LIST_LOCK.release()
    with book.reading(shared=shared and not held):
        path = book.current_db()
        if not path.exists():
            raise Problem(503, UPDATED if half_new else "The account list is not built yet. From the project folder run: python -m calder_abm.pipeline")
        if not half_new and not is_current(path):
            raise Problem(503, "The account list on this computer was built by an older version of the tool. From the project folder run: python -m calder_abm.pipeline")
        conn = connect(path)
        try:
            yield conn
        finally:
            conn.close()


def _ensure() -> None:
    try:
        book.ensure()
    except book.BookError as exc:
        raise Problem(503, str(exc)) from exc


def _may_ask(conn, user: dict, account_id: str, review: str) -> dict:
    from dashboard import ask

    row = next((item for item in account.rows_for(conn, user, review) if item["account_id"] == account_id), None)
    if row is None:
        raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
    if not ask.may_ask(user, row, review):
        raise Problem(403, "Your role does not ask the AI about this company.")
    return row


def list_info() -> dict:
    """What the one list knows about the files added to it (book.manifest), when the list is the one with added files."""
    return book.manifest() if book.current_db() == book.book_db() else {}


def review_on(conn, review: str | None) -> str:
    """The review date asked for, when it is one of the list's; otherwise the last one."""
    from dashboard.queries import reviews

    dates = reviews(conn)
    if not dates and folders.own():
        # a folder of a person's own data that holds no company yet: said, with the way on, and no fault of the list
        raise Problem(409, folders.words()["no_company"])
    if not dates:
        raise Problem(503, "The account list has no review dates. From the project folder run: python -m calder_abm.pipeline")
    return review if review in dates else dates[-1]


class Question(BaseModel):
    question: str = Field(max_length=600)
    review: str = Field(max_length=10)
    # True only from the person's own press where the cost is shown: the box ticked, or the button with the cost on it
    live: bool = False


class MyNote(BaseModel):
    """One of the person's own notes on a company (dashboard/my_notes.py)."""

    text: str = Field(max_length=4000)
    review: str = Field(default="", max_length=10)


class TidyPress(BaseModel):
    review: str = Field(default="", max_length=10)
    # True only from the person's own press on the button that carries the cost
    live: bool = False


class TidyNote(BaseModel):
    text: str = Field(max_length=4000)
    written: str = Field(max_length=10)
    tidied: str = Field(max_length=200)


class TidyUse(BaseModel):
    """"Use this": the draft as the service made it, with its seal."""

    review: str = Field(default="", max_length=10)
    before: str = Field(max_length=64)
    seal: str = Field(max_length=64)
    notes: list[TidyNote] = Field(max_length=100)


class Note(BaseModel):
    text: str = Field(max_length=4000)
    day: str = Field(max_length=10)
    outcome: str = Field(default="", max_length=200)
    review: str = Field(max_length=10)


# ----------------------------------------------------------------------------- the service


def create_app(folder: Path | None = None, watch: bool = False) -> FastAPI:
    """folder: the project folder this copy runs from (its version, and the files watched). watch: look at that
    folder every few seconds and say when it changed under this copy; python -m server does."""
    # a cover in config/roles.yaml that cannot be used is refused here, before the service takes a request
    access.covers()
    # No page of addresses (it would load its script from the internet), and no tracing: nothing about a request
    # is recorded anywhere.
    app = FastAPI(
        title="Calder Hollis",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        telemetry={"tracing": False, "metrics": False, "logs": False, "operation_spans": False, "auto_configure": False},
    )
    app.state.sessions = Sessions()
    app.state.copy = check.ThisCopy(folder, watch=watch)
    app.add_middleware(Guard, copy=app.state.copy)

    @app.exception_handler(Problem)
    async def _problem(request: Request, exc: Problem) -> Response:
        return problem_reply(request.headers.get("accept"), exc.status, exc.text)

    @app.exception_handler(RequestValidationError)
    async def _not_understood(request: Request, _exc: RequestValidationError) -> Response:
        return problem_reply(request.headers.get("accept"), 422, NOT_UNDERSTOOD)

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException) -> Response:
        too_large = TOO_MUCH_FILES if request.url.path in UPLOADS else TOO_MUCH
        text = {404: NOT_HERE, 405: "This address does not take that kind of request.", 413: too_large}.get(exc.status_code, NOT_UNDERSTOOD)
        return problem_reply(request.headers.get("accept"), exc.status_code, text)

    @app.exception_handler(SettingsError)
    async def _settings(request: Request, exc: SettingsError) -> JSONResponse:
        # a settings file that lacks a key a page needs: that page says which file and which key, the others go on
        return await _problem(request, Problem(503, str(exc)))

    @app.exception_handler(TypeError)
    @app.exception_handler(ValueError)
    async def _wrong_value(request: Request, exc: Exception) -> JSONResponse:
        # a value from a settings file that a page cannot use ("thirty" for a number): the file and the place; any
        # other TypeError or ValueError is a fault of the code and goes on to the service's own answer for one
        said = explain(exc)
        if said is None:
            raise exc
        return await _problem(request, Problem(503, said))

    def went_wrong(request: Request, exc: Exception, trace: bool = False) -> tuple[str, str]:
        """The sentence and the mark for anything no route expected. The window prints the same mark just before what
        went wrong (trace: and the traceback, for an error a route caught and answered itself, which uvicorn does not
        print)."""
        mark = f"{''.join(secrets.choice(MARK_LETTERS) for _ in range(4))}, {clock_time(datetime.now().astimezone())}"
        print(f"Calder Hollis: something went wrong ({mark}). What follows says what: {type(exc).__name__}: {one_line(exc)[:300]}", file=sys.stderr, flush=True)
        if trace:
            traceback.print_exception(exc, file=sys.stderr)
        # a copy whose folder changed under it fails because of that (an ImportError, a name that moved): say that
        return (UPDATED if request.app.state.copy.updated() else f"{WENT_WRONG} Look there for {mark}."), mark

    @app.exception_handler(Exception)
    async def _went_wrong(request: Request, exc: Exception) -> Response:
        # Anything no route expected. The answer stays one sentence and never shows the error itself; it carries a
        # short mark (four letters and the time) that the window prints too, just before what went wrong, so a
        # person can match the page to the window. This answer is sent from outside the guard, so it brings the
        # safety headers itself (found November 27, 2026: it had none, and the call sheet's frame showed it raw).
        text, mark = went_wrong(request, exc)
        return problem_reply(request.headers.get("accept"), 500, text, headers=HEADERS | {"Cache-Control": "no-store"}, mark=mark)

    # -- which copy this is: on the sign-in screen and at the foot of every page, and for the check and the starters

    def this_copy(request: Request) -> dict:
        # script: the built page's own script, so a tab that still runs an earlier copy's script loads itself again
        return {"copy": {"line": request.app.state.copy.line(), "script": site.script()}}

    @app.get("/api/health")
    def get_health(request: Request) -> dict:
        """No sign-in, and nothing a stranger on this computer may not see: the version, the end of the folder's
        path, the port, when it was started, whether the account list is current, whether its folder changed."""
        try:
            path = book.current_db()
            listed = ("current" if is_current(path) else "older") if path.exists() else "missing"
        except Exception:  # the list is being replaced, or cannot be read: the health answer never fails for it
            listed = "unknown"
        return request.app.state.copy.health(port_of(request.scope), listed)

    # -- sign-in

    @app.get("/api/session")
    def get_session(request: Request) -> dict:
        user = request.app.state.sessions.who(token_of(request))
        if user:
            # which data was chosen on this sign-in; the page asks only right after a sign-in (post_session), so a
            # page opened or loaded again later goes on with the existing data until the person chooses otherwise
            return signed_in(user, request.app.state.sessions.folder(token_of(request)) or "") | this_copy(request)
        # the sign-in screen says why it is shown again, when the copy was started again under the page
        return signed_out() | ({"why": RESTARTED} if restarted(request) else {}) | this_copy(request)

    @app.post("/api/session")
    def post_session(body: SignIn, request: Request, response: Response) -> dict:
        user = sign_in.check(body.person, body.passcode)
        if not user:
            raise Problem(401, sign_in.NO_MATCH)
        sessions = request.app.state.sessions
        sessions.close(token_of(request))  # whoever was signed in on this browser is signed out first
        # only this port's name is set: the old shared name may be an older copy's on another port, so it is left alone
        response.set_cookie(cookie_name(port_of(request.scope)), sessions.open(user["id"]), httponly=True, samesite="strict", path="/")
        return signed_in(user, None) | this_copy(request)

    # -- which data: the existing data, or a folder of the person's own (dashboard/folders.py)

    @app.get("/api/folders")
    def get_folders(request: Request, user: Annotated[dict, Depends(folder_person)]) -> dict:
        return folders.screen(user, request.app.state.sessions.folder(token_of(request)) or "")

    @app.post("/api/folders")
    def post_folders(body: NewFolder, request: Request, user: Annotated[dict, Depends(folder_person)]) -> dict:
        """Start an empty folder and work in it."""
        try:
            key = folders.create(user, body.name)
        except folders.FolderError as exc:
            raise Problem(422, str(exc)) from None
        request.app.state.sessions.choose(token_of(request), key)
        return signed_in(user, key) | this_copy(request)

    @app.post("/api/folder")
    def post_folder(body: PickFolder, request: Request, user: Annotated[dict, Depends(folder_person)]) -> dict:
        """Work on the existing data (key "") or in one of the person's own folders."""
        if body.key:
            folder = folders.path_of(user, body.key)
            if folder is None:
                raise Problem(404, folders.words()["not_yours"])
            folders.ready(folder)
        request.app.state.sessions.choose(token_of(request), body.key)
        return signed_in(user, body.key) | this_copy(request)

    @app.delete("/api/session")
    def delete_session(request: Request, response: Response) -> dict:
        sign_in.left(request.app.state.sessions.who(token_of(request)))  # the record's row: who signed out
        request.app.state.sessions.close(token_of(request))
        response.delete_cookie(cookie_name(port_of(request.scope)), path="/", httponly=True, samesite="strict")
        return signed_out() | this_copy(request)

    # -- the pages' data

    @app.get("/api/monday")
    def get_monday(request: Request, user: Annotated[dict, Depends(page(frame.TODAY))]) -> dict:
        try:
            with account_list() as conn:
                return monday.page(conn, user) | {"today": today.box(user), "read_ai": read_ai.box(user), "record": record_view.box(user)}
        except Exception as exc:
            # The list cannot be built or read: the sentence, and Start again, the way back to the demonstration
            # (spf3-state). A settings mistake keeps its own sentence (Start again cannot mend a settings file), and a
            # copy whose folder changed under it says so (a change would be refused): both go to the service's own
            # answers. Anything else unexpected gets the service's sentence with its mark, printed in the window too.
            if isinstance(exc, SettingsError) or (isinstance(exc, (TypeError, ValueError)) and explain(exc) is not None) or request.app.state.copy.updated():
                raise
            status = exc.status if isinstance(exc, Problem) else 500
            try:
                back = today.way_back(user) if status in (500, 503) else None
            except Exception:
                back = None
            if back is None:
                raise
            if isinstance(exc, Problem):
                return JSONResponse({"problem": exc.text, "start_again": back}, status_code=status)
            text, mark = went_wrong(request, exc, trace=True)
            return JSONResponse({"problem": text, "mark": mark, "start_again": back}, status_code=500)

    # -- the record of what was done: the person's own rows, as a file to keep (dashboard/record.py)

    @app.get("/api/record.csv")
    def get_record_csv(user: Annotated[dict, Depends(page(frame.TODAY))]) -> Response:
        from dashboard import record

        data = record.as_csv(record.rows(user["id"]))
        return Response(data, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{record_view.file_name(user, "csv")}"'})

    @app.get("/api/record.xlsx")
    def get_record_xlsx(user: Annotated[dict, Depends(page(frame.TODAY))]) -> Response:
        from dashboard import record

        data = record.as_xlsx(record.rows(user["id"]))
        kind = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{record_view.file_name(user, "xlsx")}"'})

    @app.get("/api/monday/handover")
    def get_handover(user: Annotated[dict, Depends(page(frame.TODAY))], review: str | None = None, download: bool = False) -> Response:
        """The handover sheet: the open companies of the person signed in, and never anyone else's. No person is
        named in the request: an account leader gets their own companies only (dashboard/access.py)."""
        from dashboard import handover

        if access.scope(user) != "own":
            raise Problem(403, handover.ONLY_OWN)
        with account_list() as conn:
            on = review_on(conn, review)
            sheet = handover.build(conn, user, on, list_info())
            name = handover.file_name(user.get("name") or "", on)
        # like the call sheet: one page made here from escaped text; its only script is its own Print button
        headers = {
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'",
            "X-Frame-Options": "SAMEORIGIN",
            "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{name}"',
        }
        return Response(sheet, media_type="text/html; charset=utf-8", headers=headers)

    # -- Overview: where the whole practice stands, for management; counts only, each one its own page shows

    @app.get("/api/overview")
    def get_overview(user: Annotated[dict, Depends(page("Overview"))], review: str | None = None) -> dict:
        from dashboard.queries import reviews
        from dashboard.views import overview

        with account_list() as conn:
            return overview.page(conn, reviews(conn), review_on(conn, review), user, list_info())

    @app.get("/api/busy")
    def get_busy(user: Annotated[dict, Depends(person)]) -> dict:
        """What the list is being built for and the step it is on, in words (dashboard/book.py, busy). It never waits
        for the list's lock, so a page can ask while its own request waits for a build."""
        return book.busy()

    # -- a company's page: its labels, the next step, the call sheet, and Write back

    @app.get("/api/accounts")
    def get_accounts(user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        with account_list() as conn:
            return account.choose(conn, user, review_on(conn, review))

    @app.get("/api/accounts/{account_id}")
    def get_account(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        with account_list() as conn:
            found = account.page(conn, user, account_id, review_on(conn, review), list_info())
        if found is None:
            raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
        return found

    @app.get("/api/accounts/{account_id}/proof")
    def get_proof(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            return proof.proof(conn, row, on, list_info(), user)

    @app.get("/api/accounts/{account_id}/forecast")
    def get_forecast(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        """The Forecast action of a company's page, read only when it is opened (the forecast learns on first use)."""
        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            return proof.forecast_tab(conn, row, on, user)

    @app.get("/api/accounts/{account_id}/trained")
    def get_trained(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        """The Trained model action of a company's page (dashboard/trained.py), read only when it is opened."""
        from dashboard import trained

        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            return trained.company(conn, row, on, user)

    @app.get("/api/accounts/{account_id}/call-sheet")
    def get_call_sheet(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None, download: bool = False) -> Response:
        from dashboard import call_sheet

        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            from dashboard.views import my_notes as my_notes_view  # the person's own notes, on their own sheet only

            sheet = call_sheet.build(conn, row, on, prepared_for=user.get("name") or "", cover=covering_lines(user, on, [row]), own=my_notes_view.for_sheet(user, row))
            name = call_sheet.file_name(row["account_name"], on)
        # the sheet is one page made here from escaped text; its only script is its own Print button
        headers = {
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'",
            "X-Frame-Options": "SAMEORIGIN",
            "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{name}"',
        }
        # in the page's frame the sheet also tells the page its height, so the frame is as tall as the sheet
        return Response(sheet if download else call_sheet.framed(sheet), media_type="text/html; charset=utf-8", headers=headers)

    @app.get("/api/accounts/{account_id}/sheet")
    def get_sheet(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        """The call sheet as data, for a page that draws it itself (dashboard/views/sheet.py): what the sheet that
        prints holds, for the same person, by the same check."""
        from dashboard.views import my_notes as my_notes_view
        from dashboard.views import sheet

        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            return sheet.page(conn, row, on, prepared_for=user.get("name") or "", cover=covering_lines(user, on, [row]), own=my_notes_view.for_sheet(user, row))

    @app.get("/api/accounts/{account_id}/invite.ics")
    def get_invite(account_id: str, user: Annotated[dict, Depends(page("Account"))], person: str = "", review: str | None = None) -> Response:
        """A calendar file inviting one of the step's people to its meeting, at a time the file says is a proposal
        (dashboard/views/contact.py). Made here from the list; nothing is sent and nothing is stored."""
        from dashboard.queries import reviews
        from dashboard.views import contact

        with account_list() as conn:
            on = review_on(conn, review)
            row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
            if row is None:
                raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
            made = contact.invite(conn, row, on, user, person[:64], reviews(conn)[-1])
        if made is None:
            raise Problem(404, contact.words()["no_invite"])
        name, text = made
        return Response(text, media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/accounts/{account_id}/ask")
    def get_ask(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        with account_list() as conn:
            on = review_on(conn, review)
            row = _may_ask(conn, user, account_id, on)
            return ask_ai.box(conn, row, on, user)

    @app.post("/api/accounts/{account_id}/ask")
    def post_ask(account_id: str, body: Question, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        from dashboard import ask

        with account_list(shared=False) as conn:  # a live question can take the AI's whole time limit
            on = review_on(conn, body.review)
            row = _may_ask(conn, user, account_id, on)
            ready = bool(ask.state()["ready"])
            try:
                # a new question is sent only with the person's yes, and only where a key is on this computer
                result = ask.ask(conn, account_id, on, body.question, allow_live=bool(body.live and ready), by=user)
            except ask.AskError as exc:
                raise Problem(400, str(exc)) from exc
            cost = ask.estimate(conn, account_id, on)
            return ask_ai.answer(result, row, ready, f"about ${cost['cost']:.3f}")

    @app.post("/api/accounts/{account_id}/notes")
    def post_note(account_id: str, body: Note, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        from dashboard import write_back
        from dashboard.queries import reviews

        with LIST_LOCK:
            with account_list(held=True) as conn:
                dates = reviews(conn)
                row = next((item for item in account.rows_for(conn, user, body.review) if item["account_id"] == account_id), None) if body.review in dates else None
                if row is None:
                    raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
                if not account.outcome_ok(body.outcome):
                    raise Problem(400, "That outcome is not one of the words the rules know.")
                try:
                    saved = write_back.save(conn, user, row, dates, body.review, body.text, body.day, "" if body.outcome == account.NO_OUTCOME else body.outcome)
                except write_back.WriteBackError as exc:
                    raise Problem(400, str(exc)) from exc
            with account_list(held=True) as conn:
                written = account.written(conn, row, body.review, saved)
            # a note in words the rules do not know: the page offers to read it with AI (the card Today shows)
            return {"written": written, "read_ai": read_ai.box(user) if access.can_add(user) else None}

    @app.delete("/api/accounts/{account_id}/notes/{note_id}")
    def delete_note(account_id: str, note_id: str, review: str, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        from dashboard import write_back

        with LIST_LOCK:
            with account_list(held=True) as conn:
                row = next((item for item in account.rows_for(conn, user, review) if item["account_id"] == account_id), None)
                if row is None:
                    raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
                try:
                    gone = write_back.delete(conn, user, note_id, review)
                except write_back.WriteBackError as exc:
                    raise Problem(400, str(exc)) from exc
            with account_list(held=True) as conn:
                return {"written": account.written(conn, row, review, gone)}

    # -- Pipeline: every company the person may open, most attention points first

    @app.get("/api/pipeline")
    def get_pipeline(
        user: Annotated[dict, Depends(page("Pipeline"))],
        review: str | None = None,
        q: str = "",
        act_now: bool = False,
        files: bool = False,
        owner: str = pipeline.EVERYONE,
        view: str = "",
        stage: str = "",
    ) -> dict:
        # view: all, needs or act (the page's views); an older address's act_now=true is the view act. stage: a stage's
        # key pressed in the strip (Python checks it is one that holds a company)
        chosen = view if view in pipeline.VIEWS else "act" if act_now else "all"
        with account_list(as_it_was=True) as conn:
            shown = pipeline.table(conn, review_on(conn, review), user, list_info(), query=q[:200], act_now=act_now, only_files=files, owner=owner, view=chosen, stage=stage[:40])
            return shown | {"newer": book.newer_line()}

    # -- For the partners: counts only, each one its own page shows

    @app.get("/api/partners")
    def get_partners(user: Annotated[dict, Depends(page("For the partners"))], review: str | None = None, period: str = "") -> dict:
        from dashboard.queries import reviews

        with account_list(as_it_was=True) as conn:
            on = review_on(conn, review)
            return partners_page.page(conn, reviews(conn), on, user, list_info(), period) | {"newer": book.newer_line()}

    @app.get("/api/partners/programs/{program_id}")
    def get_program(program_id: str, user: Annotated[dict, Depends(page("For the partners"))], review: str | None = None) -> dict:
        from dashboard.queries import reviews

        with account_list(as_it_was=True) as conn:
            on = review_on(conn, review)
            found = partners_page.program(conn, on, user, program_id, list_info(), reviews(conn))
            newer = book.newer_line()
        if found is None:
            raise Problem(404, "That program is not on this page.")
        return found | {"newer": newer}

    @app.get("/api/partners/sheet")
    def get_partner_sheet(user: Annotated[dict, Depends(page("For the partners"))], review: str | None = None, period: str = "") -> Response:
        from dashboard.queries import reviews

        with account_list(as_it_was=True) as conn:
            on = review_on(conn, review)
            text, name = partners_page.sheet(conn, reviews(conn), on, user, list_info(), period)
        return Response(text, media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    # -- Marketing: the measures, the programs and the companies a program touched (the marketing leader, management)

    @app.get("/api/marketing")
    def get_marketing(user: Annotated[dict, Depends(page("Marketing"))], review: str | None = None) -> dict:
        from dashboard.queries import reviews
        from dashboard.views import marketing as marketing_view

        with account_list() as conn:
            return marketing_view.page(conn, reviews(conn), review_on(conn, review), list_info())

    @app.get("/api/marketing/programs/{program_id}")
    def get_marketing_program(program_id: str, user: Annotated[dict, Depends(page("Marketing"))], review: str | None = None) -> dict:
        from dashboard.views import marketing as marketing_view

        with account_list() as conn:
            found = marketing_view.touched(conn, review_on(conn, review), program_id)
        if found is None:
            raise Problem(404, "That program is not on this page.")
        return found

    # -- the week's data: one data package, a file of one's own, or Start again. One change at a time.

    @app.post("/api/monday/package")
    def add_package(body: Package, user: Annotated[dict, Depends(page(frame.TODAY))]) -> dict:
        from dashboard import open_data

        if not access.can_add(user):
            raise Problem(403, "Your role does not add files to the list.")
        with LIST_LOCK:
            found = next((path for name, path in today.packages() if name == body.name), None)
            if found is None:
                raise Problem(409, "That data package is already on the list, or it is not in the folder.")
            before = today.last_review()
            try:
                result = today.add([(found.name, found.read_bytes())], "", user.get("name") or "")
            except (OSError, open_data.OpenDataError, book.BookError) as exc:
                raise Problem(400, f"{exc} Nothing from it was stored.") from exc
            return {"said": today.said(result) | {"marks": today.marks(user, before, package=True)}}

    def chosen_files(files: list[UploadFile]) -> list[tuple[str, bytes]]:
        """The files a person chose, by name: only CSV exports and Excel workbooks, 25 MB together at most."""
        chosen, size = [], 0
        for item in files:
            name = Path(item.filename or "").name
            if not name.lower().endswith(today.SUFFIXES):
                raise Problem(400, f"{name or 'That file'} is not a CSV or Excel export. Nothing was stored.")
            data = item.file.read(MOST_BYTES + 1)
            size += len(data)
            if size > MOST_BYTES:
                raise Problem(413, TOO_MUCH_FILES)
            chosen.append((name, data))
        if not chosen:
            raise Problem(400, "No files were chosen.")
        return chosen

    @app.post("/api/monday/screen")
    def screen_files(user: Annotated[dict, Depends(page(frame.TODAY))], files: Annotated[list[UploadFile], File()], ai: bool = False) -> dict:
        """What the tool can read in the chosen files, before anything is added: the intake's own dry run. Nothing
        is stored and no list is built. ai: the person pressed the button that carried the cost, so the model is
        asked how to read the tables the rules do not know; it is sent their headings only, never a value."""
        from calder_abm import intake
        from dashboard import headings, open_data

        if not access.can_add(user):
            raise Problem(403, "Your role does not add files to the list.")
        chosen = chosen_files(files)
        with tempfile.TemporaryDirectory(prefix="calder-screen-") as scratch:
            folder = Path(scratch)
            for name, data in chosen:
                (folder / open_data._safe_name(name)).write_bytes(data)
            tables = intake.screen(folder, {})
            found = headings.propose(tables, allow_live=ai)
            found["asked"] = ai
            if ai:
                # the press that carried the cost: one row in the record of what was done, with no heading in it
                from dashboard import record

                how = "a saved answer, with no call" if found.get("saved") else f"{found.get('calls') or 0} live {'call' if found.get('calls') == 1 else 'calls'} to {found.get('model') or 'the model'}"
                result = {"proposed": "The AI proposed how to read them.", "failed": "The AI's answer failed the check and is not used.", "nothing": "No table needed it.", "unavailable": f"Nothing was sent: {found.get('why') or 'the AI is not available here.'}"}.get(found["status"], found["status"])
                record.add(user, record.ASKED_HEADINGS, details=f"Files: {', '.join(name for name, _data in chosen)}. Headings only were to be sent, never a row. {result} ({how}.)")
            after = intake.screen(folder, dict(found["proposals"])) if found["proposals"] else None
            shown = found if ai or found["status"] in {"proposed", "failed"} else None
            return {"screen": add_data.screening(tables, shown, after, user)}

    @app.post("/api/monday/files")
    def add_own_files(user: Annotated[dict, Depends(page(frame.TODAY))], files: Annotated[list[UploadFile], File()], headings: Annotated[str, Form()] = "") -> dict:
        """Add the chosen files to the list. headings: the proposals of the model the person said yes to, as the
        screening sent them (each with its seal); a table without one is read by the rules alone."""
        from dashboard import open_data

        if not access.can_add(user):
            raise Problem(403, "Your role does not add files to the list.")
        chosen = chosen_files(files)
        confirmed = None
        if headings.strip():
            try:
                confirmed = json.loads(headings)
            except ValueError as exc:
                raise Problem(400, NOT_UNDERSTOOD) from exc
            if not isinstance(confirmed, dict) or len(headings) > 200_000:
                raise Problem(400, NOT_UNDERSTOOD)
        with LIST_LOCK:
            before = today.last_review()
            try:
                result = today.add(chosen, "", user.get("name") or "", confirmed)
            except (open_data.OpenDataError, book.BookError) as exc:
                raise Problem(400, f"{exc} Nothing from it was stored.") from exc
            return {"said": today.said(result) | {"marks": today.marks(user, before)}}

    @app.post("/api/monday/start-again")
    def start_again(user: Annotated[dict, Depends(page(frame.TODAY))]) -> dict:
        from dashboard import open_data

        if not access.can_start_again(user):
            raise Problem(403, "Your role does not start the list again.")
        with LIST_LOCK:
            today.clear_leftovers()  # an add stopped part-way: nothing of it is on the list, so nothing goes back
            runs = today.added_runs()
            if not runs:
                return {"went_back": None}
            try:
                gone = today.take_off(runs, today.start_again_what(runs), by=user)
            except (open_data.OpenDataError, book.BookError) as exc:
                raise Problem(400, str(exc)) from exc
            return {"went_back": today.went_back(gone, user)}

    @app.post("/api/monday/read-with-ai")
    def read_with_ai(user: Annotated[dict, Depends(page(frame.TODAY))]) -> dict:
        """The one live call the page makes besides Ask: the notes reader, after the person pressed the button that
        carried the cost. The model is asked before LIST_LOCK is taken, and the lock is held only to build the list
        from the saved readings (dashboard/views/read_ai.py, read), so every other page answers while it waits. A
        failure is one plain sentence. Never a key."""
        if not access.can_add(user):
            raise Problem(403, "Your role does not add files to the list.")
        from dashboard import record

        # the line and the cost the card showed, for the record of what was done (dashboard/record.py); read with no
        # lock, as read_ai.read reads it
        offered = read_ai.box(user)
        asked = f"{offered['line']} Cost shown: {offered['cost']}." if offered and offered.get("button") else ""
        try:
            said = read_ai.read(user, LIST_LOCK)
        except read_ai.NotRead as exc:
            if asked and exc.status != 409:  # the read began and did not finish (the AI failed, or the list was not built)
                record.add(user, record.READ_NOTES_AI, details=f"{asked} The read did not finish: {exc.text}")
            raise Problem(exc.status, exc.text) from exc
        record.add(user, record.READ_NOTES_AI, details=asked, changed=f"{said['label']} {said['after']}")
        return {"said": said}

    # -- the rebuilt pages' own addresses (the build specification, section 4.5; Package P)

    @app.get("/api/find")
    def get_find(user: Annotated[dict, Depends(person)], q: str = "", review: str | None = None) -> dict:
        """Find a company: the companies this person may open on the date whose name holds the letters, at most eight."""
        from dashboard.views import find

        if frame.find(user) is None:
            raise Problem(403, find.NOT_ONE_BY_ONE)
        with account_list() as conn:
            return find.matches(conn, user, review_on(conn, review), q[:100])

    def handover_of(leader_id: str, user: dict, review: str | None) -> tuple[dict, str]:
        """The account leader at this address and the review date, once way.may_see lets this person read them."""
        from dashboard.views import handover_page

        found = handover_page.leader(leader_id)
        if found is None:
            raise Problem(404, handover_page.NO_LEADER)
        with account_list() as conn:
            on = review_on(conn, review)
        if not handover_page.may_read(user, found, on):
            raise Problem(403, handover_page.REFUSED)
        return found, on

    @app.get("/api/handover/{leader_id}")
    def get_handover_page(leader_id: str, user: Annotated[dict, Depends(person)], review: str | None = None) -> dict:
        """The handover page: How the leader works, then each of their open companies, for whoever may read it."""
        from dashboard.views import handover_page

        found, on = handover_of(leader_id, user, review)
        with account_list() as conn:
            return handover_page.page(conn, user, found, on, list_info())

    @app.get("/api/handover/{leader_id}/sheet")
    def get_handover_sheet(leader_id: str, user: Annotated[dict, Depends(person)], review: str | None = None, download: bool = False) -> Response:
        """That leader's handover sheet, to print or download, for the same people: the leader's own open companies."""
        from dashboard import handover

        found, on = handover_of(leader_id, user, review)
        with account_list() as conn:
            sheet = handover.build(conn, found, on, list_info())
        headers = {
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'",
            "X-Frame-Options": "SAMEORIGIN",
            "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{handover.file_name(found.get("name") or "", on)}"',
        }
        return Response(sheet, media_type="text/html; charset=utf-8", headers=headers)

    # -- My notes (ui-mynotes): a person's own notes on one of their own companies, and "Tidy with AI". Every address
    #    asks first, as every address of a company does, whether the person may open the company on the date; the
    #    notes come only from that person's own file (dashboard/my_notes.py). No rule reads them (AGENTS.md rule 38).

    def my_company(conn, user: dict, account_id: str, review: str | None) -> tuple[dict, str]:
        on = review_on(conn, review or None)
        row = next((item for item in account.rows_for(conn, user, on) if item["account_id"] == account_id), None)
        if row is None:
            raise Problem(404, "That company is not one of yours, or it is not on the list on this date.")
        return row, on

    def my_change(account_id: str, user: dict, review: str, change) -> dict:
        """One change to the person's own notes, then the box as it is now. A refusal is its one sentence."""
        from dashboard import my_notes
        from dashboard.views import my_notes as view

        with account_list() as conn:
            row, _on = my_company(conn, user, account_id, review)
        try:
            change(my_notes, row)
        except my_notes.MyNotesError as exc:
            raise Problem(403 if not my_notes.may_keep(user, row) else 400, str(exc)) from exc
        return {"my_notes": view.box(user, row)}

    @app.get("/api/accounts/{account_id}/my-notes")
    def get_my_notes(account_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        """The box, or {"my_notes": null} for a person who keeps no notes on this company (the page draws nothing)."""
        from dashboard.views import my_notes as view

        with account_list() as conn:
            row, _on = my_company(conn, user, account_id, review)
        return {"my_notes": view.box(user, row)}

    @app.post("/api/accounts/{account_id}/my-notes")
    def post_my_note(account_id: str, body: MyNote, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        return my_change(account_id, user, body.review, lambda notes, row: notes.add(user, row, body.text))

    @app.post("/api/accounts/{account_id}/my-notes/tidy")
    def post_tidy(account_id: str, body: TidyPress, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        """The press on "Tidy with AI (about $…)": the one call this box makes. The list is read (for the names to
        replace) before the model is asked, and nothing waits behind the call. Nothing is written."""
        from dashboard import my_notes, tidy
        from dashboard.views import my_notes as view

        with account_list(shared=False) as conn:
            row, on = my_company(conn, user, account_id, body.review)
            try:
                # sent only with the person's press, and only where a key is on this computer
                result = tidy.tidy(conn, user, row, allow_live=bool(body.live and tidy.state()["ready"]), review=on)
            except my_notes.MyNotesError as exc:
                raise Problem(403 if not my_notes.may_keep(user, row) else 400, str(exc)) from exc
        return {"draft": view.draft(result)}

    @app.post("/api/accounts/{account_id}/my-notes/tidy/use")
    def post_tidy_use(account_id: str, body: TidyUse, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        from dashboard import tidy

        notes = [note.model_dump() for note in body.notes]
        said = my_change(account_id, user, body.review, lambda _notes, row: tidy.use(user, row, body.before, notes, body.seal))
        return said | {"said": tidy.words()["used"]}

    @app.post("/api/accounts/{account_id}/my-notes/{note_id}")
    def post_my_note_edit(account_id: str, note_id: str, body: MyNote, user: Annotated[dict, Depends(page("Account"))]) -> dict:
        return my_change(account_id, user, body.review, lambda notes, row: notes.edit(user, row, note_id[:64], body.text))

    @app.delete("/api/accounts/{account_id}/my-notes/{note_id}")
    def delete_my_note(account_id: str, note_id: str, user: Annotated[dict, Depends(page("Account"))], review: str | None = None) -> dict:
        return my_change(account_id, user, review or "", lambda notes, row: notes.delete(user, row, note_id[:64]))

    # -- the end of My notes

    # -- search across the person's companies (dashboard/views/search.py; the owner's ask of November 28, 2026)

    @app.get("/api/search")
    def get_search(user: Annotated[dict, Depends(person)], q: str = "", review: str | None = None) -> dict:
        """The records of the companies this person may open on the date that hold the words asked for, grouped by
        company, newest first. Plain word matching in the list's database: no model is called, nothing is written."""
        from dashboard.views import find, search

        if frame.find(user) is None:
            raise Problem(403, find.NOT_ONE_BY_ONE)
        with account_list() as conn:
            return search.search(conn, user, review_on(conn, review), q[: search.QUESTION_MOST])

    # the kinds of request the pages send; any other kind is answered "does not take that kind of request"
    @app.api_route("/api/{rest:path}", methods=["GET", "HEAD", "POST", "DELETE"], include_in_schema=False)
    def no_such_address(rest: str) -> None:
        raise Problem(404, NOT_HERE)

    # -- the built pages: their files, and for every other address the one page that draws them all

    if site.ASSETS.is_dir():
        app.mount("/assets", StaticFiles(directory=site.ASSETS), name="assets")
    else:

        @app.get("/assets/{rest:path}", include_in_schema=False)
        def no_assets(rest: str) -> None:
            raise Problem(404, NOT_HERE)

    @app.get("/{path:path}", include_in_schema=False)
    def pages(path: str) -> Response:
        if not site.INDEX.exists():
            return PlainTextResponse(site.NOT_BUILT, status_code=503)
        if site.missing():  # a page whose script is not there would be blank: the sentence is shown instead
            return PlainTextResponse(site.NOT_WHOLE, status_code=503)
        # no-store: a tab the browser restores after a quit, or Back, fetches the page again, so it never runs the
        # script of an earlier copy against this one (found November 26, 2026). The scripts' names carry their content.
        # The page comes with the dark deck written on it (web/index.html). When the settings say the light twin, that
        # one word is changed on the way out, so the first paint is already right (config/today.yaml, look > theme).
        if frame.theme_default() != frame.THEMES[0]:
            return HTMLResponse(site.themed(frame.theme_default()), headers={"Cache-Control": "no-store"})
        return FileResponse(site.INDEX, media_type="text/html", headers={"Cache-Control": "no-store"})

    return app
