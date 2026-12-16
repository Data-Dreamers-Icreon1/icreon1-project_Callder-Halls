"""The waits: what a build costs, and what a person can see and do while one runs.

Adding a week's data or saving a note builds the whole list again. These tests hold the speed-ups that change no
answer (each one was also proved by building the demo's four lists with and without it and comparing every table
row for row), the true progress a page can show while it waits, and the pages that are answered during a build.
No network. Each test that builds uses a folder of its own.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from calder_abm import db
from calder_abm.paths import PROJECT

WEEK_1, WEEK_2 = "2026-11-16 Week 1.xlsx", "2026-11-23 Week 2.xlsx"


@pytest.fixture(scope="module")
def demonstration(tmp_path_factory):
    """The demonstration built once for this file, the way the launcher builds it: saved AI answers, messy data only."""
    root = tmp_path_factory.mktemp("speed") / "data"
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
    """A presenting computer for one test: a copy of the demonstration with nothing added, its date before the
    data packages' days (config/today.yaml lets those days count)."""
    root = tmp_path / "data"
    shutil.copytree(demonstration, root)
    monkeypatch.setenv("CALDER_DATA_DIR", str(root))
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
    monkeypatch.setenv("CALDER_TODAY", "2026-11-14")
    monkeypatch.delenv("CALDER_ACCEPT_UNTIL")
    monkeypatch.delenv("CALDER_AI", raising=False)
    return root


def _add(name: str) -> dict:
    """Add one data package the way the page's button does (dashboard/views/today.py)."""
    from dashboard.views import today

    return today.add([(name, (PROJECT / "Data packages" / name).read_bytes())], "", "Daniel Reyes")


def test_a_new_database_is_created_in_one_commit(tmp_path, monkeypatch):
    """Run as a bare script, the schema was committed statement by statement: about 290 waits for the disk for one
    added file (two new databases), 1 to 4 seconds of every add on a busy disk. It is one transaction now, and the
    tables, the indexes and the view are exactly the ones the schema file makes."""
    seen: list[str] = []
    real = db.connect

    def watched(path):
        conn = real(path)
        conn.set_trace_callback(seen.append)
        return conn

    monkeypatch.setattr(db, "connect", watched)
    conn = db.init_db(tmp_path / "new.db")
    conn.set_trace_callback(None)
    words = [text.split()[0].upper().rstrip(";") for text in seen if text.strip()]
    assert words[0] == "BEGIN" and words[-1] == "COMMIT", words[:3] + words[-3:]
    assert words.count("COMMIT") == 1 and words.count("BEGIN") == 1 and "CREATE" in words
    assert not conn.in_transaction  # the build's own rows start a transaction of their own
    # not stamped: a build stopped after this line leaves a file the starter builds again (RULES.md rule 17)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 0 and not db.is_current(tmp_path / "new.db")
    plain = sqlite3.connect(":memory:")
    plain.executescript(db.SCHEMA.read_text(encoding="utf-8"))
    made = "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name"
    assert [tuple(row) for row in conn.execute(made)] == plain.execute(made).fetchall()
    assert len([row for row in plain.execute(made) if row[0] == "table"]) == 29  # 28, and firm_activity (the firm's own tasks, joined November 27, 2026)
    conn.close()


def test_the_lists_offline_page_is_written_when_it_is_asked_for_not_by_every_build(computer, monkeypatch, tmp_path):
    """Every added file and every saved note used to write the list's offline page (7 to 9 MB, a tenth of the build),
    which no page reads and only management and the data admin may download. It is written when it is asked for,
    once for each build, and it is byte for byte the page the build used to write."""
    from calder_abm import partner_view
    from dashboard import book

    written: list[Path] = []
    real = partner_view.write_partner_view

    def counted(db_path, html_path=None, ai_label=None):
        written.append(Path(db_path))
        return real(db_path, html_path, ai_label)

    monkeypatch.setattr(partner_view, "write_partner_view", counted)
    _add(WEEK_1)
    out = book.book_dir() / "out"
    # the added file's own small page is still written by its intake; the list's page is not
    assert len(written) == 1 and book.BOOK_NAME not in written[0].parts
    assert not (out / book.PAGE_NAME).exists()

    page = book.page_path()
    assert page == out / book.PAGE_NAME and page.exists() and written[1:] == [book.book_db()]
    # the build wrote it while the AI switch was the list's own (saved answers here); the page asked for later, with
    # the switch as the dashboard runs (off), says the same
    assert book.manifest()["ai_mode"] == "saved" and "Notes read by AI: saved answers from" in page.read_text(encoding="utf-8")
    with monkeypatch.context() as as_the_build:
        as_the_build.setenv("CALDER_AI", "saved")
        real(book.book_db(), tmp_path / "as-the-build-wrote-it.html")
    assert page.read_bytes() == (tmp_path / "as-the-build-wrote-it.html").read_bytes()
    assert '"2026-11-16"' in page.read_text(encoding="utf-8") and '"2026-11-23"' not in page.read_text(encoding="utf-8")
    assert book.page_path() == page and len(written) == 2  # asked again: the same file, not written again

    # the next build takes the page of the list before it away, and the next person who asks gets this list's page
    _add(WEEK_2)
    assert not (out / book.PAGE_NAME).exists() and len(written) == 3  # 3: Week 2's own small page
    assert '"2026-11-23"' in book.page_path().read_text(encoding="utf-8") and len(written) == 4

    # a page left with no mark, or with the mark of another build, is never taken for this list's page
    (out / book.PAGE_MARK).write_text("another build", encoding="utf-8")
    page.write_text("the page of an older list", encoding="utf-8")
    assert '"2026-11-23"' in book.page_path().read_text(encoding="utf-8") and len(written) == 5

    # it cannot be written (a full disk): the list is whole, and no older page is offered in its place
    def full(db_path, html_path=None, ai_label=None):
        raise OSError(28, "No space left on device")

    (out / book.PAGE_MARK).unlink()
    monkeypatch.setattr(partner_view, "write_partner_view", full)
    assert not book.page_path().exists() and book.current_db() == book.book_db() and db.is_current(book.book_db())


# ----------------------------------------------------------------------------- a wait that says what it is doing

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


def _where(conn) -> str:
    """Which build a connection is for: the one account list, or an added file read alone."""
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    return "list" if f"{Path(path).parent.parent.parent.name}" == "_book" or "/_book/" in path else "alone"


def _state() -> tuple:
    from dashboard import book

    return book.BUILDING["what"], book.BUILDING["step"], tuple(book.BUILDING["steps"]), tuple(book.BUILDING["dates"])


def test_a_wait_says_what_is_being_built_and_each_step_only_when_the_build_reaches_it(computer, monkeypatch):
    """book.BUILDING says what was pressed and the step the build is on, set at the real boundaries of the build (a
    callback into pipeline._build): the step is never ahead of the work. A note saved on a company's page builds the
    list inside, and the wait still says the note. Whether the change worked or not, the wait ends with it."""
    from calder_abm import identity, publish, stages
    from dashboard import access, book, open_data, write_back
    from dashboard.queries import reviews
    from dashboard.views import account

    seen: list[tuple] = []

    def watch(module, name, label, where):
        real = getattr(module, name)

        def watched(*args, **kwargs):
            seen.append((label, where(*args), _state()))
            return real(*args, **kwargs)

        monkeypatch.setattr(module, name, watched)

    watch(open_data, "run_intake", "read the workbook", lambda folder, *rest: "alone")
    watch(identity, "run", "match", lambda conn, *rest: _where(conn))
    watch(stages, "run", "rules", lambda conn, review: _where(conn))
    watch(publish, "replace_together", "put in place", lambda pairs: "list" if any(book.BOOK_NAME in dest.parts for _source, dest in pairs) else "alone")

    assert book.busy() == {"busy": False}
    _add(WEEK_1)
    adding = "Adding Week 1, November 16, 2026"
    reading = (adding, "Reading the files", (1, 4), (0, 0))
    # the added workbook and its own small build, then the list: merged, read and cleaned, all "Reading the files"
    assert [state for label, where, state in seen if where == "alone"] == [reading] * 7  # read, match, 4 dates, put in place
    assert [(label, state) for label, where, state in seen if where == "list"] == [
        ("match", (adding, "Matching companies", (2, 4), (0, 0))),
        *[("rules", (adding, "Applying the rules", (3, 4), (done, 5))) for done in range(5)],
        ("put in place", (adding, "Putting the new list in place", (4, 4), (0, 0))),
    ]
    assert book.busy() == {"busy": False} and _state() == ("", "", (0, 0), (0, 0))

    # a note: the list is built inside the note's save, and the wait says the note all through it
    seen.clear()
    daniel = access.find("daniel")
    conn = db.connect(book.current_db())
    try:
        dates = reviews(conn)
        row = next(item for item in account.rows_for(conn, daniel, dates[-1]) if item["account_name"] == "Hart & Voss Logistics")
        write_back.save(conn, daniel, row, dates, dates[-1], "Called Hart & Voss; the conflict check cleared.", dates[-1])
    finally:
        conn.close()
    assert {state[0] for _label, _where, state in seen} == {"Saving your note"}
    assert [state[1] for label, where, state in seen if where == "list"] == ["Matching companies"] + ["Applying the rules"] * 5 + ["Putting the new list in place"]
    assert book.busy() == {"busy": False}

    # a file that cannot be added: the wait ends with the add, and says nothing afterwards
    from dashboard.views import today

    with pytest.raises(open_data.OpenDataError):
        today.add([("empty.csv", b"company_name,occurred_at\n")], "", "Daniel Reyes")
    assert book.busy() == {"busy": False} and _state() == ("", "", (0, 0), (0, 0))


def test_the_page_can_ask_what_is_being_built_while_the_build_holds_the_lists_lock(computer, monkeypatch):
    """GET /api/busy answers at once while a press holds the list's lock and builds, in finished words, and says more
    the longer the wait (the page shows what it is given: nothing at first, the step from 1 second, the seconds from
    4, a sentence from 15 and another from 40). After the build it says nothing is being built."""
    import threading
    import time
    import warnings

    from calder_abm import stages
    from dashboard import access, book
    from server import app as service

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient

    app = service.create_app()

    def signed_in():
        client = TestClient(app, base_url=HOME)
        assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
        return client

    pressing, asking = signed_in(), signed_in()
    assert TestClient(app, base_url=HOME).get("/api/busy").status_code == 401  # a person who is signed in only
    assert asking.get("/api/busy").json() == {"busy": False}

    reached, release = threading.Event(), threading.Event()
    real = stages.run

    def held(conn, review):
        if _where(conn) == "list" and review == "2026-11-16":  # the list's newest review date: the fifth of five
            reached.set()
            assert release.wait(120)
        return real(conn, review)

    monkeypatch.setattr(stages, "run", held)
    pressed: dict = {}
    press = threading.Thread(target=lambda: pressed.update(reply=pressing.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE)))
    press.start()
    try:
        assert reached.wait(120)
        assert service.LIST_LOCK.locked()  # the press holds the list's lock while it builds
        first: dict = {}
        ask = threading.Thread(target=lambda: first.update(reply=asking.get("/api/busy")))
        ask.start()
        ask.join(5)
        assert not ask.is_alive(), "GET /api/busy waited for the build"
        said = first["reply"].json()
        assert said["busy"] and said["what"] == "Adding Week 1, November 16, 2026" and said["since"].endswith("Z")
        assert (said["step"], said["steps"], said["dates"]) == ("Applying the rules", {"n": 3, "of": 4}, {"n": 5, "of": 5})

        def after(seconds: float) -> dict:
            book._BUSY["started"] = time.monotonic() - seconds  # as if the build had run this long
            return asking.get("/api/busy").json()

        assert (after(0.2)["line"], after(0.2)["seconds_line"], after(0.2)["later"]) == ("", "", "")  # nothing more yet
        assert (after(1.2)["line"], after(1.2)["seconds_line"]) == ("Step 3 of 4: Applying the rules (review date 5 of 5)", "")
        assert (after(4.5)["seconds_line"], after(4.5)["later"]) == ("4 seconds so far", "")
        assert after(15.5)["later"] == "This computer is busy, so it takes longer than usual. Nothing is lost."
        assert after(40.5)["later"] == "Still building. Do not reload or press again: the list is built once, then every page shows it."
    finally:
        release.set()
        press.join(120)
    assert pressed["reply"].status_code == 200 and "was added: 3 tables read, 5 rows used." in pressed["reply"].json()["said"]["after"]
    assert asking.get("/api/busy").json() == {"busy": False} and not service.LIST_LOCK.locked()


# ----------------------------------------------------------------------------- the speed-ups, each with the same answers


def _matched(raw: Path, folder: Path) -> dict:
    """The demonstration's files read and matched to companies (the build's first steps), table by table."""
    from calder_abm import clean, identity, ingest

    conn = db.init_db(folder / "matched.db")
    try:
        ingest.run(conn, raw)
        clean.run(conn)
        identity.run(conn)
        conn.commit()
        return {table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")] for table in ("accounts", "account_aliases", "identity_matches", "contacts", "data_quality_issues")}
    finally:
        conn.close()


def test_each_name_is_compared_with_the_companies_once(demonstration, tmp_path, monkeypatch):
    """A row whose company is not named exactly is compared with every company on the list (difflib), and the closest
    one and its score are kept. Every row used to be compared again, though the companies do not change while the rows
    are matched: 69 rows and 120 companies on the list after three weeks, 8,280 comparisons for 6 names. Each name is
    compared once now, and every table the matching writes is the same, row for row, as when each row is compared."""
    from calder_abm import identity

    compared: list[tuple[str, str]] = []
    real_score = identity.name_score

    def counted(left, right):
        compared.append((left, right))
        return real_score(left, right)

    monkeypatch.setattr(identity, "name_score", counted)
    (tmp_path / "now").mkdir()
    now = _matched(demonstration / "raw", tmp_path / "now")
    names, companies = {left for left, _right in compared}, {right for _left, right in compared}
    assert len(compared) == len(names) * len(companies) and len(set(compared)) == len(compared)  # each pair once

    compared.clear()
    real_find = identity._find
    monkeypatch.setattr(identity, "_find", lambda *args: real_find(*args[:6]))  # every row compared, as before
    (tmp_path / "each").mkdir()
    each = _matched(demonstration / "raw", tmp_path / "each")
    assert len(compared) > len(names) * len(companies)
    assert now == each and now["identity_matches"]


def test_a_signals_sentence_is_built_once_not_again_for_every_later_date(computer, monkeypatch, tmp_path):
    """Every signal a company has on a review date gets its sentence ("Known. ...") on that date and on every later one.
    The sentence depends on the signal alone, yet it was built again for each date: 16,642 sentences for 2,623 signals
    on the list after three weeks. It is built once now. The statements are the same as when each date builds all its
    own sentences again."""
    from calder_abm import uncertainty
    from dashboard import book

    built: list[tuple] = []
    real_sentence = uncertainty.known_sentence
    monkeypatch.setattr(uncertainty, "known_sentence", lambda *args: built.append(args) or real_sentence(*args))
    wrote: dict[str, tuple[int, int]] = {}  # the list's review date -> the statement ids uncertainty.run wrote
    real_run = uncertainty.run

    def run(conn, review):
        last = lambda: conn.execute("SELECT COALESCE(MAX(statement_id), 0) FROM statements").fetchone()[0]  # noqa: E731
        first = last()
        real_run(conn, review)
        if _where(conn) == "list":
            wrote[review] = (first, last())

    monkeypatch.setattr(uncertainty, "run", run)

    def forget() -> None:  # every sentence built again from here
        cached = getattr(uncertainty, "_signal_sentence", None)
        if cached is not None:
            cached.cache_clear()

    forget()
    _add(WEEK_1)
    conn = db.connect(book.book_db())
    try:
        known = conn.execute("SELECT COUNT(*) FROM statements WHERE kind = 'KNOWN'").fetchone()[0]
        signals = conn.execute("SELECT COUNT(DISTINCT citation) FROM statements WHERE kind = 'KNOWN'").fetchone()[0]
    finally:
        conn.close()
    assert len(wrote) == 5 and known > 3 * signals  # five review dates: most signals are visible on several of them
    assert len(built) < known / 3 and len(built) <= signals + 200  # once a signal (and the added file's own build)

    # the same statements as when every date builds all its sentences again
    copy = tmp_path / "again.db"
    shutil.copy2(book.book_db(), copy)
    conn = db.connect(copy)
    shown = "SELECT account_id, review_date, kind, rule_id, text, citation FROM statements WHERE statement_id > ? AND statement_id <= ? ORDER BY statement_id"
    try:
        for review, (first, last) in wrote.items():
            before = [tuple(row) for row in conn.execute(shown, (first, last))]
            conn.execute("DELETE FROM statements WHERE statement_id > ? AND statement_id <= ?", (first, last))
            end = conn.execute("SELECT MAX(statement_id) FROM statements").fetchone()[0]
            forget()
            real_run(conn, review)
            again = [tuple(row) for row in conn.execute(shown, (end, 10**9))]
            assert before and again == before, review
    finally:
        conn.close()


def test_whether_a_program_touched_a_company_is_worked_out_once_for_each_comparison(computer, monkeypatch):
    """The marketing comparison splits the companies into those a program touched and the others. Whether the program
    touched a company was worked out twice, once for each group: 26,910 scans of a company's signals where 13,455 give
    the same two groups (the list after three weeks). Each company is looked at once in each comparison now."""
    from calder_abm import attribution

    calls = {"now": 0}
    seen: list[tuple[int, int]] = []
    real_compare, real_touch = attribution._compare, attribution._touch_dates

    def compare(*args, **kwargs):
        calls["now"] += 1
        return real_compare(*args, **kwargs)

    def touch(item, program_id, cutoff):
        seen.append((calls["now"], id(item)))
        return real_touch(item, program_id, cutoff)

    monkeypatch.setattr(attribution, "_compare", compare)
    monkeypatch.setattr(attribution, "_touch_dates", touch)
    _add(WEEK_1)
    assert calls["now"] > 50 and len(seen) > 1000
    assert len(set(seen)) == len(seen)  # within one comparison, no company is looked at twice


# ----------------------------------------------------------------------------- pages that answer during a build


def test_a_new_list_is_put_in_place_only_when_no_page_is_reading_the_old_one(computer, monkeypatch):
    """A build writes the new list in a folder of its own and puts its files in place together at the end (book.SWAP):
    not while a page is reading the list in place, and a page that comes during the swap waits behind it. So a page
    reads one whole list, the old or the new, never the new database with the old manifest."""
    import threading
    import time

    from calder_abm import publish
    from dashboard import book

    order: list[str] = []
    real = publish.replace_together

    def swap(pairs):
        if any(book.BOOK_NAME in dest.parts for _source, dest in pairs):
            assert book.SWAP._readers == 0  # no page is reading while the list's files are replaced
            order.append("swap")
        return real(pairs)

    monkeypatch.setattr(publish, "replace_together", swap)
    reading, done_reading = threading.Event(), threading.Event()

    def page(name: str, hold: threading.Event | None = None) -> None:
        with book.reading():
            order.append(f"{name} reads")
            reading.set()
            if hold is not None:
                assert hold.wait(60)
            order.append(f"{name} done")

    first = threading.Thread(target=page, args=("first page", done_reading))
    first.start()
    assert reading.wait(60)
    build = threading.Thread(target=_add, args=(WEEK_1,))
    build.start()
    for _ in range(600):  # the build reaches its swap and waits there
        if book.SWAP._waiting:
            break
        time.sleep(0.1)
    assert book.SWAP._waiting == 1 and order == ["first page reads"]
    second = threading.Thread(target=page, args=("second page",))  # comes while the swap waits: it waits behind it
    second.start()
    time.sleep(0.5)
    assert order == ["first page reads"]
    done_reading.set()
    for thread in (first, build, second):
        thread.join(120)
    assert order == ["first page reads", "first page done", "swap", "second page reads", "second page done"]


def test_pipeline_and_the_partners_answer_from_the_list_in_place_while_a_change_builds_it(computer, monkeypatch):
    """While a week is added (here Week 2, on the list that Week 1 made), Pipeline and For the partners do not wait:
    they answer at once from the list as it was, which is whole, and say so ("newer"); afterwards they show the new
    list and say nothing. Today still waits for the change, because it reads the data sets the change is adding (the
    next data package to offer)."""
    import threading
    import warnings

    from calder_abm import stages
    from dashboard import access, book
    from server import app as service

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient

    app = service.create_app()

    def signed_in():
        client = TestClient(app, base_url=HOME)
        assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
        return client

    pressing, asking = signed_in(), signed_in()
    assert pressing.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).status_code == 200
    before = {path: asking.get(path).json() for path in ("/api/pipeline", "/api/partners")}
    assert all(answer["newer"] == "" for answer in before.values())

    reached, release = threading.Event(), threading.Event()
    real = stages.run

    def held(conn, review):
        if _where(conn) == "list" and review == "2026-11-23":
            reached.set()
            assert release.wait(120)
        return real(conn, review)

    monkeypatch.setattr(stages, "run", held)

    def in_a_thread(work) -> tuple[threading.Thread, dict]:
        box: dict = {}
        thread = threading.Thread(target=lambda: box.update(reply=work()))
        thread.start()
        return thread, box

    press, _pressed = in_a_thread(lambda: pressing.post("/api/monday/package", json={"name": WEEK_2}, headers=FROM_THE_PAGE))
    today = None
    try:
        assert reached.wait(120) and service.LIST_LOCK.locked()
        for path in ("/api/pipeline", "/api/partners"):
            ask, box = in_a_thread(lambda path=path: asking.get(path))
            ask.join(5)
            assert not ask.is_alive(), f"{path} waited for the build"
            during = box["reply"].json()
            assert during["newer"] == "The list is being built again. This page shows it as it was until the new one is ready."
            assert during | {"newer": ""} == before[path]  # the list as it was, whole
        today, today_box = in_a_thread(lambda: asking.get("/api/monday"))
        today.join(1)
        assert today.is_alive()  # Today waits for the change
    finally:
        release.set()
        press.join(120)
        if today is not None:
            today.join(120)
    assert today_box["reply"].json()["weeks"][-1]["review"] == "2026-11-23"
    after = asking.get("/api/pipeline").json()
    assert after["newer"] == "" and after != before["/api/pipeline"]
    assert book.busy() == {"busy": False}


def test_a_question_to_the_ai_never_keeps_a_change_waiting(computer, monkeypatch):
    """A question sent to the AI can take the AI's whole time limit (30 seconds). It reads the list as before, outside
    the swap's lock, so a change that is ready to put its new list in place never waits behind a model, and no page
    waits behind that change."""
    import threading
    import warnings

    from dashboard import access, ask
    from server import app as service

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient

    app = service.create_app()

    def signed_in():
        client = TestClient(app, base_url=HOME)
        assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
        return client

    asking, pressing = signed_in(), signed_in()
    assert pressing.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).status_code == 200
    company = next(item for item in asking.get("/api/accounts").json()["companies"] if item["name"] == "South Line Bank")

    sent, answer = threading.Event(), threading.Event()
    real = ask.ask

    def slow(conn, account_id, review, question, allow_live=False, **kwargs):  # by: the person, for the record (next)
        sent.set()  # the question is with the model
        assert answer.wait(120)
        return real(conn, account_id, review, question, allow_live=False, **kwargs)

    monkeypatch.setattr(ask, "ask", slow)
    box: dict = {}
    question = threading.Thread(target=lambda: box.update(reply=asking.post(f"/api/accounts/{company['id']}/ask", json={"question": "What should I ask next?", "review": "2026-11-16"}, headers=FROM_THE_PAGE)))
    question.start()
    try:
        assert sent.wait(60)
        added: dict = {}
        week = threading.Thread(target=lambda: added.update(reply=pressing.post("/api/monday/package", json={"name": WEEK_2}, headers=FROM_THE_PAGE)))
        week.start()
        week.join(120)
        assert not week.is_alive(), "the change waited behind the question to the AI"
        assert added["reply"].status_code == 200 and question.is_alive()  # Week 2 is in place; the model has not answered
    finally:
        answer.set()
        question.join(120)
    assert box["reply"].status_code == 200
