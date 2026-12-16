"""The service behind the React pages (server/): who may sign in, what each person may see, the checks on every
request, and the built pages it serves. No network: the test client talks to the service inside this process."""

from __future__ import annotations

import json
import re
import warnings

import pytest

from dashboard import access
from dashboard.views import frame, sign_in
from server import app as service
from server import site

with warnings.catch_warnings():
    # Starlette 1.10 prefers a newer HTTP client package for its test client and warns once when it is imported.
    # This project pins httpx 0.28.1 (requirements.txt), which the test client still uses.
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


@pytest.fixture
def client(built):
    return TestClient(service.create_app(), base_url=HOME)


def _sign_in(client, user_id: str, passcode: str | None = None, headers: dict | None = None):
    passcode = access.find(user_id)["passcode"] if passcode is None else passcode
    return client.post("/api/session", json={"person": user_id, "passcode": passcode}, headers=FROM_THE_PAGE if headers is None else headers)


def _passcodes() -> list[str]:
    return [user["passcode"] for user in access.users()]


def test_daniel_signs_in_sees_his_monday_and_signs_out(client, monkeypatch):
    """What R0 is done with: the sign-in screen offers Daniel; he signs in, sees Today, signs out."""
    monkeypatch.delenv("CALDER_SIGN_IN")  # the setting on file: the sign-in screen offers Daniel Reyes only
    out = client.get("/api/session")
    assert out.status_code == 200 and out.json()["signed_in"] is False
    screen = out.json()["sign_in"]
    assert screen["people"] == [{"id": "daniel", "name": "Daniel Reyes", "role": "Account leader"}]
    assert screen["four"]["questions"] == list(sign_in.FOUR) and screen["note"].endswith("This is a demonstration sign-in, not real security.")
    assert not [code for code in _passcodes() if code in out.text]

    signed = _sign_in(client, "daniel")
    assert signed.status_code == 200
    session = signed.json()
    assert session["signed_in"] is True and session["person"] == {"id": "daniel", "name": "Daniel Reyes", "first_name": "Daniel", "role": "Account leader", "initials": "DR"}
    # not_yet is None for a page the React pages have (the build specification, section 4.1)
    assert session["pages"] == [
        {"name": "Today", "slug": "today", "not_yet": None},
        {"name": "Pipeline", "slug": "pipeline", "not_yet": None},
        {"name": "Account", "slug": "account", "not_yet": None},
        {"name": "For the partners", "slug": "partners", "not_yet": None},
    ]
    assert session["may"] == {"write": True, "ask": True, "add": True, "start_again": True, "export": False}
    assert session["always"] == frame.ALWAYS and "not a probability" in session["always"]
    assert session["always_short"] == frame.ALWAYS_SHORT == "Counts of what happened; the one forecast, on a company's page, says so." and frame.ALWAYS.startswith(frame.ALWAYS_SHORT)
    # the token is a cookie the page's own script cannot read, sent only by this site's own pages
    cookie = signed.headers["set-cookie"]
    assert cookie.startswith(f"{service.COOKIE}=") and "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/" in cookie
    token = client.cookies[service.COOKIE]
    assert len(token) >= 40 and token not in json.dumps(session)
    # which data? is asked once, right after the sign-in (December 6, 2026); a page loaded again does not ask
    assert session["folder"]["ask"] is True and session["folder"]["key"] == ""
    assert client.get("/api/session").json() == session | {"folder": session["folder"] | {"ask": False}}

    monday = client.get("/api/monday")
    assert monday.status_code == 200
    page = monday.json()
    assert page["greeting"] == "Good morning, Daniel." and page["weeks"][-1]["sentence"].startswith("Your briefing as of November 11, 2026. 30 companies are yours.")
    assert not [code for code in _passcodes() if code in monday.text]

    gone = client.delete("/api/session", headers=FROM_THE_PAGE)
    assert gone.status_code == 200 and gone.json()["signed_in"] is False
    assert 'calder_session=""' in gone.headers["set-cookie"] or "Max-Age=0" in gone.headers["set-cookie"]
    assert client.get("/api/monday").json() == {"problem": "Sign in first."}
    # a browser that kept the old token gets nothing with it either
    client.cookies.set(service.COOKIE, token)
    assert client.get("/api/monday").status_code == 401 and client.get("/api/session").json()["signed_in"] is False


def test_a_wrong_passcode_or_a_person_not_offered_opens_nothing(client, monkeypatch):
    wrong = _sign_in(client, "daniel", "not-the-passcode")
    assert wrong.status_code == 401 and wrong.json() == {"problem": sign_in.NO_MATCH} and "set-cookie" not in wrong.headers
    assert _sign_in(client, "nobody", "x").json() == {"problem": sign_in.NO_MATCH}
    # with the setting on file only Daniel is offered: Anne cannot sign in, even with her own passcode
    monkeypatch.delenv("CALDER_SIGN_IN")
    assert _sign_in(client, "anne").json() == {"problem": sign_in.NO_MATCH}
    # someone signed in while they were offered is signed out once they no longer are
    assert _sign_in(client, "daniel").status_code == 200
    monkeypatch.setenv("CALDER_SIGN_IN", "anne")
    assert client.get("/api/session").json()["signed_in"] is False and client.get("/api/monday").status_code == 401
    # what is not a sign-in is not read
    for body in ({"person": "daniel"}, {"person": "daniel", "passcode": "x" * 300}, ["daniel"], "daniel"):
        refused = client.post("/api/session", json=body, headers=FROM_THE_PAGE)
        assert refused.status_code == 422 and refused.json() == {"problem": service.NOT_UNDERSTOOD}


def test_the_frame_and_the_sign_in_screen_get_every_word_from_python(client):
    """The build specification, section 4.1 (Package P): every word of the frame (the skip links, the waits, a part
    that could not be drawn, the program that stopped, the keys card) comes with every session answer, signed in or
    out, so the pages write none (rule 31). Find a company is offered only to a person who opens companies; the keys
    card lists only the keys that do something for the person; a page with no React page says so in Python's words."""
    out = client.get("/api/session").json()
    words = out["words"]
    assert set(frame.WORDS) <= set(words) and words["back_to"] == {"label": "Back to the sign-in", "href": "/"}
    assert words["stopped"] == {"head": "The prototype is not answering.", "text": frame.WORDS["stopped"]["text"]}
    assert "{time}" in words["as_of"] and words["broken"] == "This part could not be drawn. Nothing on the list was changed."
    assert words["keys"] == [{"keys": ["?"], "does": "This card"}, {"keys": ["Esc"], "does": "Close a box, or the open part"}] and words["keys_switch"] == ""
    assert (words["keys_title"], words["keys_button"], words["keys_on"], words["keys_off"]) == ("Keys", "Keys", "on", "off")
    assert (out["sign_in"]["caps"], out["sign_in"]["space"], out["sign_in"]["busy"]) == ("Caps Lock is on.", "The passcode ends with a space.", "Signing in…")
    assert "find" not in out

    daniel = _sign_in(client, "daniel").json()
    assert daniel["words"]["back_to"] == {"label": "Back to Today", "href": "/today"} and daniel["words"]["skip_list"] == "Skip to the list"
    assert daniel["find"] == {"label": "Find a company", "key": "/", "how": "↑↓ to choose · Enter opens · Esc closes."}
    assert [item["keys"] for item in daniel["words"]["keys"]] == [["/"], ["Ctrl", "K"], ["j"], ["k"], ["←", "→"], ["?"], ["Esc"]]
    # Today's picture of the week is one Tab stop and the arrows walk it: the card says so, to a person who has Today
    assert daniel["words"]["keys"][4]["does"] == "Along the picture of the week, one company at a time"
    assert daniel["words"]["keys"][1]["mac"] == ["⌘", "K"] and daniel["words"]["keys_switch"] == "Single keys (/, j, k)"
    # "?" always opens the keys card, so the switch never names it: switched off, the keys could not be switched on again
    assert "?" not in frame.SINGLE_KEYS and all("?" not in _words["keys_switch"] for _words in (words, daniel["words"]))
    assert {page["name"]: page["not_yet"] for page in daniel["pages"]} == dict.fromkeys(["Today", "Pipeline", "Account", "For the partners"])
    # management opens every company and lands on Overview
    anne = _sign_in(client, "anne").json()
    assert anne["find"] is not None and anne["words"]["back_to"] == {"label": "Back to Overview", "href": "/overview"}
    # the marketing leader and the data admin open no company: no Find, and no / or j and k in the card
    for user_id in ("hannah", "sam"):
        other = _sign_in(client, user_id).json()
        assert other["find"] is None and [item["keys"] for item in other["words"]["keys"]] == [["?"], ["Esc"]], user_id
    # the data admin's one page is still only on the earlier dashboard, and says so in Python's words
    sam = client.get("/api/session").json()
    assert sam["pages"] == [{"name": "Open data", "slug": "open-data", "not_yet": {
        "say": "This page is still in the earlier dashboard while it is moved here.",
        "more": "Everything the data admin does (add a file, take one data set off the list, see what each file held) works there, on the same list. Open it from the project folder:",
        "how": "bash start.sh --old",
        "where": "It opens at http://127.0.0.1:8741. Sign in there as Sam Whitfield.",
    }}]


def test_the_theme_switch_gets_its_words_and_its_first_default_from_python(client, monkeypatch, tmp_path):
    """Look B (Prithvi's decision of November 30, 2026) is a dark deck with a light twin for a projector. The switch
    in the frame's line is named for what a press does and says its result in a sentence, both Python's; every
    session answer carries them, signed in or out, with the theme a browser shows until its person chooses
    (config/today.yaml, look > theme). The page itself is served with that theme written on it, so the first paint
    is right: with the setting as it comes (dark) the built page goes out byte for byte."""
    from calder_abm import config_loader
    from calder_abm.config_loader import SettingsError, load_all

    out = client.get("/api/session").json()
    assert out["theme"] == {"default": "dark", "to_light": "Switch to the light theme", "to_dark": "Switch to the dark theme", "light_on": "The light theme is on.", "dark_on": "The dark theme is on."}
    assert _sign_in(client, "daniel").json()["theme"] == out["theme"] == frame.theme()
    built_page = site.INDEX.read_text(encoding="utf-8")
    assert client.get("/today").text == built_page
    # the page's source carries the dark deck on its root; the build copies it
    assert '<html lang="en" data-theme="dark">' in (site.WEB / "index.html").read_text(encoding="utf-8")
    # the settings say the light twin: the same page with that one word changed
    settings = load_all()
    monkeypatch.setitem(settings["today"]["look"], "theme", "light")
    assert frame.theme()["default"] == "light" and client.get("/api/session").json()["theme"]["default"] == "light"
    light = client.get("/today")
    assert light.status_code == 200 and light.headers["content-type"].startswith("text/html") and light.headers["cache-control"] == "no-store"
    assert light.text == built_page.replace('data-theme="dark"', 'data-theme="light"', 1)
    assert light.headers["content-security-policy"] == service.CSP and light.headers["x-frame-options"] == "DENY"
    page = tmp_path / "index.html"
    page.write_text('<!doctype html>\n<html lang="en" data-theme="dark">\n<body data-note="data-theme=&quot;dark&quot;"></body>\n</html>\n', encoding="utf-8")
    monkeypatch.setattr(site, "INDEX", page)
    assert client.get("/pipeline").text == '<!doctype html>\n<html lang="en" data-theme="light">\n<body data-note="data-theme=&quot;dark&quot;"></body>\n</html>\n'
    # any other word is one sentence that names the file and the place, and the check before a start says it
    monkeypatch.setitem(settings["today"]["look"], "theme", "sepia")
    with pytest.raises(SettingsError) as refused:
        frame.theme()
    assert str(refused.value).startswith("The settings file config/today.yaml has 'sepia' under look > theme, which is not dark or light.")
    from calder_abm import check_settings

    stops, _notes = check_settings.problems()
    assert stops == [str(refused.value)]
    assert config_loader.load_all() is settings  # the same settings, changed for this test only


def test_each_person_sees_only_their_own_pages_and_companies(client, built):
    from calder_abm.db import connect
    from dashboard import book

    conn = connect(book.current_db())
    owners = {row["account_id"]: row["owner"] for row in conn.execute("SELECT account_id, owner FROM accounts")}
    conn.close()
    _sign_in(client, "maya")
    page = client.get("/api/monday").json()
    for week in page["weeks"]:
        assert {owners[company["id"]] for company in week["companies"]} == {"Maya Okafor"}
    assert page["greeting"] == "Good morning, Maya."
    # the others have no Today: management, the marketing leader and the data admin
    for user_id in ("anne", "hannah", "sam"):
        assert _sign_in(client, user_id).status_code == 200
        assert client.get("/api/monday").json() == {"problem": "Today is not one of your pages."}
        assert [item["name"] for item in client.get("/api/session").json()["pages"]] == access.pages(access.find(user_id))
    # signing in as someone else on the same browser signs the first person out
    _sign_in(client, "daniel")
    assert client.get("/api/session").json()["person"]["id"] == "daniel" and client.app.state.sessions.count() == 1


def test_requests_from_elsewhere_are_turned_away(client):
    # a page on another name that points at this computer
    for host in ("http://evil.example", "http://127.0.0.1.evil.example:8760", "http://testserver"):
        elsewhere = TestClient(client.app, base_url=host)
        refused = elsewhere.get("/api/session")
        assert refused.status_code == 400 and refused.json() == {"problem": service.NOT_THIS_COMPUTER}
        assert elsewhere.get("/").status_code == 400
    assert TestClient(client.app, base_url="http://localhost:8760").get("/api/session").status_code == 200
    # a change that did not come from the page's own script, or that a browser says came from another site
    assert _sign_in(client, "daniel", headers={}).json() == {"problem": service.NOT_FROM_THE_PAGE}
    assert _sign_in(client, "daniel", headers={"X-Calder": "1", "Origin": "http://evil.example"}).status_code == 403
    assert _sign_in(client, "daniel", headers={"X-Calder": "1", "Origin": "null"}).status_code == 403
    assert client.get("/api/session").json()["signed_in"] is False
    # the page itself, also when it is served by the development server on another port of this computer
    assert _sign_in(client, "daniel", headers={"X-Calder": "1", "Origin": "http://localhost:5173"}).status_code == 200
    assert client.delete("/api/session").json() == {"problem": service.NOT_FROM_THE_PAGE}
    assert client.get("/api/session").json()["signed_in"] is True


def test_every_reply_carries_the_safety_headers_and_problems_are_sentences(client):
    reply = client.get("/api/session")
    assert reply.headers["content-security-policy"] == service.CSP and "connect-src 'self'" in service.CSP and "default-src 'self'" in service.CSP
    assert reply.headers["cache-control"] == "no-store" and reply.headers["x-content-type-options"] == "nosniff" and reply.headers["x-frame-options"] == "DENY"
    assert "server" not in reply.headers or "uvicorn" not in reply.headers["server"]
    assert client.get("/api/nothing-here").json() == {"problem": service.NOT_HERE}
    assert client.post("/api/nothing-here", headers=FROM_THE_PAGE).status_code == 404
    wrong_kind = client.put("/api/session", headers=FROM_THE_PAGE)
    assert wrong_kind.status_code == 405 and set(wrong_kind.json()) == {"problem"}
    # no page of addresses, which would load its script from the internet: those addresses are just pages of the app
    home = client.get("/").text
    for address in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(address).text == home, address
    assert client.get("/api/openapi.json").json() == {"problem": service.NOT_HERE}


def test_the_built_pages_are_served_for_every_page_address(client, monkeypatch):
    home = client.get("/")
    assert home.status_code == 200 and home.headers["content-type"].startswith("text/html") and home.headers["cache-control"] == "no-store"
    assert home.text == site.INDEX.read_text(encoding="utf-8")
    for address in ("/today", "/account/ACC-001", "/pipeline?review=2026-11-11"):
        assert client.get(address).text == home.text
    for name in re.findall(r'(?:src|href)="/assets/([^"]+)"', home.text):
        asset = client.get(f"/assets/{name}")
        assert asset.status_code == 200 and asset.content == (site.ASSETS / name).read_bytes()
    assert client.get("/assets/nothing.js").json() == {"problem": service.NOT_HERE}
    # no file outside the built pages is ever sent, however the address is written
    for address in ("/assets/../server/app.py", "/assets/%2e%2e/server/app.py", "/assets/..%2f..%2fconfig/roles.yaml", "/assets/%2e%2e%2f%2e%2e%2fconfig%2froles.yaml"):
        reply = client.get(address)
        assert reply.status_code == 404 or reply.text == home.text, address
        assert "def create_app" not in reply.text and "passcode:" not in reply.text, address
    # pages that are not built say so in words
    monkeypatch.setattr(site, "INDEX", site.DIST / "missing.html")
    missing = client.get("/today")
    assert missing.status_code == 503 and missing.text == site.NOT_BUILT


def test_nothing_about_a_request_is_recorded_and_it_listens_on_this_computer_only(built, monkeypatch):
    # the framework's own tracing stays off, even when the environment asks for it
    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.example:4318")
    app = service.create_app()
    assert app._native_telemetry.enabled() is False  # a private name of FastAPI 0.165, pinned in requirements.txt
    assert TestClient(app, base_url=HOME).get("/api/session").status_code == 200
    # python -m server starts it on 127.0.0.1, with no log of requests
    import uvicorn

    from server.__main__ import main

    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: seen.update(options))
    monkeypatch.setattr(site, "problem", lambda: "")
    assert main(["--port", "8799"]) == 0
    assert seen == {"host": "127.0.0.1", "port": 8799, "log_level": "warning", "access_log": False, "proxy_headers": False, "server_header": False}
    # inside a container (the Dockerfile) it listens on every address of the container, whose port is published on
    # 127.0.0.1 only; no other address may be asked for, and the pages still answer only to this computer's address
    seen.clear()
    assert main(["--port", "8799", "--host", "0.0.0.0"]) == 0 and seen["host"] == "0.0.0.0"
    with pytest.raises(SystemExit):
        main(["--host", "192.168.1.20"])
    assert TestClient(app, base_url="http://192.168.1.20:8799").get("/api/session").status_code == 400


def test_the_built_pages_were_built_from_these_sources():
    """After a change in web/, run npm run build there and commit web/dist with it (web/README.md)."""
    assert site.INDEX.exists(), site.NOT_BUILT
    assert site.built_from() == site.source_hash(), site.OLDER
    assert site.problem() == ""
    names = site.source_files()
    assert "src/main.tsx" in names and "package-lock.json" in names and not [name for name in names if "/." in name or name.startswith(".")]


def test_a_stopped_service_says_how_to_start_it_again_and_a_pressed_button_brings_the_sign_in_back(client, built):
    """The one program the demo runs on can stop in the middle of it. What the page then says is read by the
    presenter in front of the room, so it names the real way to start again; and after the restart the first button
    pressed must bring the sign-in screen back, not leave a sentence on an old page."""
    web = site.WEB if hasattr(site, "WEB") else site.INDEX.parent.parent
    sentence = re.search(r'NOT_ANSWERING =\s*"([^"]+)"', (web / "src" / "api.ts").read_text(encoding="utf-8")).group(1)
    assert "bash start.sh" in sentence and "starter" in sentence and "sign in" in sentence and "python -m server" not in sentence
    assert any(sentence in path.read_text(encoding="utf-8") for path in (site.INDEX.parent / "assets").glob("*.js"))
    # a sign-in that has ended is noticed when a page reads something and when a button is pressed
    session = (web / "src" / "session.ts").read_text(encoding="utf-8")
    assert "queryCache: new QueryCache({ onError: (error) => signInAgain(client, error) })" in session
    assert "mutationCache: new MutationCache({ onError: (error) => signInAgain(client, error) })" in session
    # the service's side of it: a new service knows no earlier sign-in, and says so in one sentence with a 401
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    again = TestClient(service.create_app(), base_url=HOME, cookies=dict(client.cookies))
    assert again.get("/api/session").json()["signed_in"] is False
    refused = again.post("/api/monday/package", json={"name": "anything"}, headers=FROM_THE_PAGE)
    # since November 27, 2026 the sentence says why: the browser's sign-in is from before the restart
    assert refused.status_code == 401 and refused.json()["problem"] == service.RESTARTED


def test_the_launchers_open_the_react_pages_and_keep_a_way_back():
    """start.sh (and the files to double-click, which run it) opens the React pages; bash start.sh --old opens the
    earlier dashboard. An environment made before the service gets its packages once; nothing is asked."""
    import os
    import subprocess

    from calder_abm.paths import PROJECT

    text = (PROJECT / "start.sh").read_text(encoding="utf-8")
    assert subprocess.run(["bash", "-n", str(PROJECT / "start.sh")], capture_output=True, check=False).returncode == 0
    assert 'import yaml, pandas, openpyxl, fastapi, uvicorn, python_multipart' in text and "pip install -q -r requirements.txt" in text
    assert "python -m calder_abm.db data/calder_abm.db" in text  # an older database is built again first
    assert 'PORT=$(free_port 8741 8759)' in text and 'exec .venv/bin/streamlit run app.py --server.port "$PORT"' in text
    assert text.rstrip().endswith('exec .venv/bin/python -m server --port "$PORT"') and "PORT=$(free_port 8760 8779)" in text
    assert "--server.address 127.0.0.1" in text and "git " not in text and "read -r" not in text
    # Exactly one copy runs afterwards, the newest (November 27, 2026: the owner's Mac ran an old copy on 8760 and
    # the new one on 8761, and he kept looking at the old one). The window says which copy it is first; a newer copy
    # that runs is found before anything is set up; the settings are checked once the packages are there and before
    # the list is built (joined November 27, 2026: a settings mistake stops the start with its sentence before anything
    # is built); an older copy is stopped only after the set-up, the check and the build, so a step that fails leaves
    # the older copy working; then the first free port is taken.
    steps = ["copies this", "copies newer", "pip install -q -r requirements.txt", ".venv/bin/python -m calder_abm.check_settings --quiet || fail",
             "python -m calder_abm.db data/calder_abm.db", "copies stop", "PORT=$(free_port 8760 8779)"]
    assert [text.index(step) for step in steps] == sorted(text.index(step) for step in steps)
    assert text.count("newer_is_running; fi") == 2 and "exit 4" in text  # a newer copy is opened, and this one ends
    # The files to double-click (November 27, 2026: Start dashboard.command, which only ran start.sh, became
    # Open Calder Hollis.command, and the earlier dashboard got its own) only run start.sh, the one script, with the
    # saved AI answers, and keep the window open when it failed. The teammate zip's starter is the same file.
    assert not (PROJECT / "Start dashboard.command").exists()
    pages = (PROJECT / "Open Calder Hollis.command").read_text(encoding="utf-8")
    assert (PROJECT / "share" / "Open the prototype.command").read_text(encoding="utf-8") == pages
    assert "\nCALDER_BUILD_AI=saved bash start.sh\n" in pages
    # December 13, 2026: one file to double-click without Docker; the earlier dashboard is `bash start.sh --old`
    assert not (PROJECT / "Open the earlier dashboard.command").exists()
    for name in ("Open Calder Hollis.command",):
        starter = (PROJECT / name).read_text(encoding="utf-8")
        assert starter.startswith("#!/usr/bin/env bash\n") and "git " not in starter and os.access(PROJECT / name, os.X_OK), name
        assert "0 | 130 | 143)" in starter and 'read -r -p "Press Enter to close this window. "' in starter, name
        assert subprocess.run(["bash", "-n", str(PROJECT / name)], capture_output=True, check=False).returncode == 0, name


def test_the_starter_skips_a_port_something_answers_on():
    """start.sh takes the first free port: one where nothing answers and that can be bound. An old copy still running
    on 8760 sends the new one to 8761 (and the window names it), for the pages and for the earlier dashboard."""
    import shlex
    import socket
    import subprocess
    import sys

    from calder_abm.paths import PROJECT

    text = (PROJECT / "start.sh").read_text(encoding="utf-8")
    # November 27, 2026: the test of a free port is server/copies.py's (first_free, tests/test_copies.py), and the
    # starter's free_port runs it with the folder's own Python; here it runs with this one.
    function = "free_port() {" + text.split("free_port() {", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    assert ".venv/bin/python -m server.copies port" in function
    function = function.replace(".venv/bin/python", shlex.quote(sys.executable))
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        held.listen()
        port = held.getsockname()[1]
        found = subprocess.run(["bash", "-c", f"{function}free_port {port} {port + 5}"], cwd=PROJECT, capture_output=True, text=True, check=True)
    assert found.stdout.strip() and int(found.stdout) != port and port < int(found.stdout) <= port + 5


# a sentence in JSX text: a capital letter, three words or more, and a full stop (or ? or !)
SENTENCE = re.compile(r"[A-Z][\w'’,;:—()-]*(?:\s+[\w'’,;:—()-]+){2,}[.?!]")


def test_the_rebuilt_pages_write_no_sentence_of_their_own():
    """Rule 31 and the build specification's risk list (7.2, "Words drift into React again"): the words come only
    from Python. The rebuilt pages under web/src/pages hold no sentence of their own in JSX text; the one fallback the
    browser writes is web/src/ui/fallback.ts, outside them. Comments are not read."""
    folder = site.WEB / "src" / "pages"
    if not folder.is_dir():
        pytest.skip("web/src/pages comes with the foundation package (F)")
    found = []
    for path in sorted(folder.rglob("*.tsx")):
        code = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
        code = re.sub(r"(?m)^\s*//.*$", "", code)
        for text in re.findall(r">([^<>{}]+)<", code):
            text = " ".join(text.split())
            if SENTENCE.search(text):
                found.append(f"{path.relative_to(site.PROJECT)}: {text}")
    assert not found, found


def test_the_sentence_finder_finds_sentences_and_nothing_else():
    assert SENTENCE.search("The list is being built again.") and SENTENCE.search("Nothing that was added is lost.")
    for text in ("Open", "Back to Today", "2 to act", "Proposal · 3", "Open ABC Corp", "e.g.", "(x) => x.name"):
        assert not SENTENCE.search(text), text
