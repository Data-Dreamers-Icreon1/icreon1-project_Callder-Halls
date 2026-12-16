"""Which copy a folder holds, and which copies run on this computer (server/copies.py).

On November 27, 2026 the owner's Mac ran two copies: an old git clone started by his own launcher, and the new copy
from the teammate zip, which took the next port. He kept looking at the old one, and nothing said which was which.
These tests hold that a copy says its version (from the zip's file VERSION, or from a git clone read by hand, never by
running git), that the starter's stop step stops only an earlier copy of the prototype and says so, that a newer copy
is never stopped by an older starter, and that a copy which cannot be stopped is named with its address.

The real processes here listen on a block of free ports far from the prototype's own (8760 to 8779), so no copy that
a person or another test has open is ever touched."""

from __future__ import annotations

import os
import random
import shutil
import signal
import subprocess
import sys
import textwrap
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from calder_abm.paths import PROJECT
from server import copies

OLD = ("75858065571105d7db6fcdad4f4264e8caab84ef", datetime(2026, 11, 19, 20, 44, 56, tzinfo=timezone.utc))
NEW = ("2211d7a7e9f202deef29fd213b284e8fd62e7838", datetime(2026, 11, 27, 18, 31, 44, tzinfo=timezone(timedelta(hours=-5))))


def _copy_folder(where: Path, version: tuple[str, datetime] | None, prototype: bool = True) -> Path:
    """A folder that looks like a copy of the prototype to copies.py, with a tiny stand-in for the service."""
    (where / "server").mkdir(parents=True)
    (where / "server" / "__init__.py").write_text("", encoding="utf-8")
    shutil.copy2(PROJECT / "server" / "copies.py", where / "server" / "copies.py")
    (where / "server" / "__main__.py").write_text(
        textwrap.dedent(
            """
            import http.server, signal, sys
            port = int(sys.argv[sys.argv.index("--port") + 1])
            if "--ignore-term" in sys.argv:
                signal.signal(signal.SIGTERM, signal.SIG_IGN)

            class Page(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    body = b"<!doctype html><title>Calder Hollis</title>"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, *args):
                    pass

            http.server.HTTPServer(("127.0.0.1", port), Page).serve_forever()
            """
        ),
        encoding="utf-8",
    )
    if prototype:
        (where / "calder_abm").mkdir()
    if version:
        (where / "VERSION").write_text(copies.version_text(*version), encoding="utf-8")
    return where


def _ports_far_from_the_prototype(count: int) -> int:
    """The first of count ports in a row where nothing listens, between 20000 and 29999 (the system hands out
    its own temporary ports above 32768, and the prototype's are 8741 to 8779)."""
    for _ in range(200):
        first = random.randint(20000, 29999 - count)
        if all(copies.first_free(port, port) == port for port in range(first, first + count)):
            return first
    pytest.skip("no free ports in a row on this computer")


def _wait_until(test, seconds: float = 15.0) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if test():
            return True
        time.sleep(0.1)
    return test()


@pytest.fixture
def started():
    """Start programs, and end every one of them after the test, whatever happened."""
    programs: list[subprocess.Popen] = []

    def start(args: list[str], cwd: Path, port: int) -> subprocess.Popen:
        program = subprocess.Popen(args, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        programs.append(program)
        assert _wait_until(lambda: copies.is_open(port)), f"{args} did not listen on {port}"
        return program

    yield start
    for program in programs:
        if program.poll() is None:
            program.kill()
        program.wait(timeout=10)


def _starter(folder: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "server.copies", *args], cwd=folder, capture_output=True, text=True, timeout=120, check=False)


# ----------------------------------------------------------------------------- which copy a folder holds


def test_a_zip_copy_says_its_version_from_its_file_VERSION(tmp_path):
    (tmp_path / "VERSION").write_text(copies.version_text(*NEW), encoding="utf-8")
    assert (tmp_path / "VERSION").read_text(encoding="utf-8") == (
        "November 27, 2026 (2211d7a)\ncommit 2211d7a7e9f202deef29fd213b284e8fd62e7838\ncommitted 2026-11-27T18:31:44-05:00\n"
    )
    copy = copies.this_copy(tmp_path)
    assert copy == {"words": "November 27, 2026 (2211d7a)", "commit": NEW[0], "committed": "2026-11-27T18:31:44-05:00", "folder": str(tmp_path)}
    # the two lines a starter's window begins with (agreed with spf3-service, which says the same on a page)
    assert copies.said_this(copy) == ["Calder Hollis prototype, the copy of November 27, 2026 (2211d7a).", f"Its folder: {tmp_path}"]
    said = _starter(_copy_folder(tmp_path / "Calder Hollis prototype (November 27)", NEW), "this")
    assert said.returncode == 0 and said.stdout.splitlines() == [
        "Calder Hollis prototype, the copy of November 27, 2026 (2211d7a).",
        f"Its folder: {tmp_path / 'Calder Hollis prototype (November 27)'}",
    ]


def test_a_folder_with_no_version_or_a_spoilt_one_says_so_and_never_fails(tmp_path):
    copy = copies.this_copy(tmp_path)
    assert copy["words"] == copy["commit"] == copy["committed"] == ""
    assert copies.said_this(copy)[0] == "Calder Hollis prototype. (This folder carries no version: it has no VERSION file and is not a git clone.)"
    # a VERSION that is not text, a .git file that names nothing, a HEAD that is not a commit: no version, no error
    (tmp_path / "VERSION").write_bytes(b"\xff\xfe\x00garbage")
    (tmp_path / ".git").write_text("gitdir: /nowhere/at/all\n", encoding="utf-8")
    assert copies.this_copy(tmp_path)["words"] == ""
    (tmp_path / "VERSION").write_text("\n\n", encoding="utf-8")
    assert copies.this_copy(tmp_path)["words"] == ""
    # text from a file is printed in a window: one line, no control characters
    (tmp_path / "VERSION").write_text("November 27\x1b[31m, 2026\x07 (abc)\ncommit nothex\ncommitted soon\n", encoding="utf-8")
    assert copies.this_copy(tmp_path) == {"words": "November 27[31m, 2026 (abc)", "commit": "", "committed": "", "folder": str(tmp_path)}


def _git(*args: str, cwd: Path, env: dict) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


def test_a_git_clone_is_read_by_hand_in_every_layout_and_git_is_never_run(tmp_path, monkeypatch):
    if not shutil.which("git"):
        pytest.skip("git is not on this computer (the tests make small clones with it)")
    env = {**os.environ, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "x", "GIT_AUTHOR_EMAIL": "x@x", "GIT_COMMITTER_NAME": "x", "GIT_COMMITTER_EMAIL": "x@x"}
    first = tmp_path / "first"
    first.mkdir()
    _git("init", "-q", "-b", "main", cwd=first, env=env)
    message = "A long commit message that is much the same each time, so that git stores commits as changes. " * 30
    for day in range(1, 26):
        (first / "f").write_text(str(day), encoding="utf-8")
        _git("add", "f", cwd=first, env=env)
        _git("commit", "-q", "-m", f"{message}{day}", cwd=first, env={**env, "GIT_COMMITTER_DATE": f"2026-11-{day:02d}T09:15:00+05:30"})
    loose = (first, *_git("log", "-1", "--format=%H %cI", cwd=first, env=env).split())
    layouts = {"loose objects, on a branch": loose}
    # packed, the branch in packed-refs only, commits stored as changes from another commit: by its place in the
    # pack (kind 6) or by its name (kind 7, as in a clone fetched over the network). Every commit is read.
    every: dict[str, tuple[Path, list[list[str]]]] = {}
    for name, setting, kind in (("packed, changes named by place", "true", 6), ("packed, changes named by object", "false", 7)):
        clone = tmp_path / name.replace(" ", "-").replace(",", "")
        _git("clone", "-q", "--no-local", str(first), str(clone), cwd=tmp_path, env=env)
        _git("-c", f"repack.useDeltaBaseOffset={setting}", "repack", "-a", "-d", "-f", "--depth=50", "--window=50", "-q", cwd=clone, env=env)
        _git("pack-refs", "--all", cwd=clone, env=env)
        assert not list((clone / ".git" / "objects").glob("??/*")) and not (clone / ".git" / "refs" / "heads" / "main").exists()
        layouts[name] = (clone, *_git("log", "-1", "--format=%H %cI", cwd=clone, env=env).split())
        pack = next((clone / ".git" / "objects" / "pack").glob("*.pack"))
        stored_as = []
        for line in _git("log", "--format=%H %cI", cwd=clone, env=env).splitlines():
            at = copies._place_in_pack(pack.with_suffix(".idx"), bytes.fromhex(line.split()[0]))
            with pack.open("rb") as handle:
                handle.seek(at)
                stored_as.append((handle.read(1)[0] >> 4) & 7)
        assert stored_as.count(kind) >= 10, (name, stored_as)  # most commits are stored as changes of that kind
        every[name] = (clone / ".git", [line.split() for line in _git("log", "--format=%H %cI", cwd=clone, env=env).splitlines()])
    # a second working folder of a clone (.git is a file naming the first), on an earlier commit, no branch
    _git("worktree", "add", "-q", "--detach", str(tmp_path / "worktree"), "HEAD~5", cwd=first, env=env)
    layouts["a worktree, no branch"] = (tmp_path / "worktree", *_git("log", "-1", "--format=%H %cI", cwd=tmp_path / "worktree", env=env).split())
    # and the real clone these tests run in, whatever its layout
    if (PROJECT / ".git").exists():
        layouts["this clone"] = (PROJECT, *_git("log", "-1", "--format=%H %cI", cwd=PROJECT, env=env).split())

    def no_programs(*_args, **_kwargs):
        raise AssertionError("this_copy ran a program")

    monkeypatch.setattr(subprocess, "run", no_programs)
    monkeypatch.setattr(subprocess, "Popen", no_programs)
    for name, (folder, commit, committed) in layouts.items():
        copy = copies.this_copy(folder)
        when = datetime.fromisoformat(committed)
        assert (copy["commit"], copy["committed"]) == (commit, when.isoformat()), name
        assert copy["words"] == f"{copies.MONTHS[when.month - 1]} {when.day}, {when.year} ({commit[:7]})", name
    for name, (shared, commits) in every.items():
        assert [[commit, copies._commit_time(shared, commit).isoformat()] for commit, _ in commits] == [
            [commit, datetime.fromisoformat(committed).isoformat()] for commit, committed in commits
        ], name
    assert copies.this_copy(first)["words"] == f"November 25, 2026 ({loose[1][:7]})"  # the day where it was made
    assert copies.this_copy(tmp_path / "worktree")["words"].startswith("November 20, 2026 (")


def test_two_copies_are_compared_by_when_their_version_was_made():
    old, new = ({"commit": commit, "committed": when.isoformat()} for commit, when in (OLD, NEW))
    assert copies.compare(new, old) == "older" and copies.compare(old, new) == "newer"
    assert copies.compare(new, dict(new)) == "same"
    assert copies.compare(new, {"commit": "", "committed": ""}) == "" and copies.compare({"commit": "", "committed": ""}, old) == ""
    # times in two zones are compared as moments: 18:31 at UTC-5 is after 20:44 at UTC
    assert datetime.fromisoformat(new["committed"]) > datetime.fromisoformat(old["committed"])


# ----------------------------------------------------------------------------- which copies are running


def test_the_programs_that_listen_are_read_from_lsof_and_from_netstat_in_any_language():
    mac = "p501\nf7\nn127.0.0.1:8760\np502\nf9\nn*:8761\nf10\nn[::1]:8761\np503\nf4\nn127.0.0.1:9000\n"
    assert copies.read_lsof(mac, 8760, 8779) == [(501, 8760), (502, 8761)]
    german = textwrap.dedent(
        """
        Aktive Verbindungen

          Proto  Lokale Adresse         Remoteadresse          Status           PID
          TCP    127.0.0.1:8760         0.0.0.0:0              ABHÖREN          4242
          TCP    127.0.0.1:8760         127.0.0.1:53000        HERGESTELLT      4242
          TCP    [::1]:8762             [::]:0                 ABHÖREN          77
          TCP    127.0.0.1:445          0.0.0.0:0              ABHÖREN          4
        """
    )
    assert copies.read_netstat(german, 8760, 8779) == [(4242, 8760), (77, 8762)]


def test_the_first_free_port_skips_one_that_something_answers_on(started, tmp_path):
    first = _ports_far_from_the_prototype(3)
    started([sys.executable, "-m", "http.server", str(first), "--bind", "127.0.0.1"], tmp_path, first)
    assert copies.first_free(first, first + 2) == first + 1
    assert copies.first_free(first, first) is None


def test_the_starter_stops_only_an_earlier_copy_of_the_prototype_and_says_so(started, tmp_path):
    first = _ports_far_from_the_prototype(3)
    if copies.listeners(first, first + 2) is None:
        pytest.skip("no lsof on this computer: nothing can say which program listens where")
    old = _copy_folder(tmp_path / "calder-hollis-abm", OLD)
    new = _copy_folder(tmp_path / "Calder Hollis prototype (November 27)", NEW)
    # another program run from a prototype folder (a person serving its files to look at them): its command line
    # does not hold "-m server", so it is not a copy
    other = _copy_folder(tmp_path / "a prototype folder with another program", OLD)
    not_ours = _copy_folder(tmp_path / "a server that is not the prototype", OLD, prototype=False)
    started([sys.executable, "-m", "server", "--port", str(first)], old, first)
    started([sys.executable, "-m", "http.server", str(first + 1), "--bind", "127.0.0.1"], other, first + 1)
    started([sys.executable, "-m", "server", "--port", str(first + 2)], not_ours, first + 2)
    ports = f"{first}-{first + 2}"

    # looking touches nothing
    looked = _starter(new, "running", "--ports", ports)
    assert looked.returncode == copies.STILL_RUNNING and copies.is_open(first)
    assert looked.stdout.splitlines() == [
        "",
        f"Another copy is running at http://127.0.0.1:{first}: the copy of November 19, 2026 (7585806).",
        f"Its folder: {old}",
        "It is older than this one.",
        "It was not touched.",
    ]
    assert _starter(new, "newer", "--ports", ports).returncode == 0

    done = _starter(new, "stop", "--ports", ports)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.splitlines() == [
        "",
        f"Another copy is running at http://127.0.0.1:{first}: the copy of November 19, 2026 (7585806).",
        f"Its folder: {old}",
        "It is older than this one. Stopping it, so that only one copy runs.",
        "It is stopped. Nothing in its folder was changed.",
        "If a browser tab still shows the copy that was stopped, close that tab.",
    ]
    assert not copies.is_open(first)
    # a program that is not a copy of the prototype is never touched, even with "-m server" in its command line
    assert copies.is_open(first + 1) and copies.is_open(first + 2)
    assert _starter(new, "stop", "--ports", ports).stdout == "" and copies.is_open(first + 1) and copies.is_open(first + 2)


def test_an_older_starter_leaves_a_newer_copy_running_and_names_it(started, tmp_path):
    first = _ports_far_from_the_prototype(1)
    if copies.listeners(first, first) is None:
        pytest.skip("no lsof on this computer: nothing can say which program listens where")
    newer = _copy_folder(tmp_path / "Calder Hollis prototype (November 27)", NEW)
    older = _copy_folder(tmp_path / "calder-hollis-abm", OLD)
    started([sys.executable, "-m", "server", "--port", str(first)], newer, first)
    said = [
        "",
        f"Another copy is running at http://127.0.0.1:{first}: the copy of November 27, 2026 (2211d7a).",
        f"Its folder: {newer}",
        "It is NEWER than this one. It is left running, and this older copy is not started, so that only the newest runs.",
        f"Use the newer one: http://127.0.0.1:{first} . (To use this older copy instead, close the newer one's window, then double-click this starter again.)",
    ]
    for command in ("newer", "stop"):
        port_file = tmp_path / f"{command}.port"
        done = _starter(older, command, "--ports", f"{first}-{first}", "--port-file", str(port_file))
        assert done.returncode == copies.NEWER_RUNNING and done.stdout.splitlines() == said, command
        assert port_file.read_text(encoding="utf-8").strip() == str(first) and copies.is_open(first)


def test_the_same_copy_already_running_is_started_again(started, tmp_path):
    first = _ports_far_from_the_prototype(1)
    if copies.listeners(first, first) is None:
        pytest.skip("no lsof on this computer: nothing can say which program listens where")
    folder = _copy_folder(tmp_path / "Calder Hollis prototype (November 27)", NEW)
    started([sys.executable, "-m", "server", "--port", str(first)], folder, first)
    # a starter that stops before it starts (a settings mistake) names this folder's own running copy as this copy,
    # not as "the same version as this one, in another folder" (found by the launch tester on November 28, 2026)
    looked = _starter(folder, "running", "--ports", f"{first}-{first}")
    assert looked.returncode == copies.STILL_RUNNING and copies.is_open(first)
    assert looked.stdout.splitlines() == ["", f"This copy is still running at http://127.0.0.1:{first}, as it was started.", "It was not touched."]
    done = _starter(folder, "stop", "--ports", f"{first}-{first}")
    assert done.returncode == 0 and done.stdout.splitlines() == [
        "",
        f"This copy was already running at http://127.0.0.1:{first}. Stopping it, to start it again.",
        "It is stopped.",
        "If a browser tab still shows the copy that was stopped, close that tab.",
    ]
    assert not copies.is_open(first)


def test_a_copy_that_does_not_stop_when_asked_is_ended(started, tmp_path):
    first = _ports_far_from_the_prototype(1)
    folder = _copy_folder(tmp_path / "calder-hollis-abm", OLD)
    program = started([sys.executable, "-m", "server", "--port", str(first), "--ignore-term"], folder, first)
    begun = time.monotonic()
    assert copies.stop({"process": program.pid, "port": first}, wait=1.0) is True
    assert not copies.is_open(first) and time.monotonic() - begun < 10
    assert program.wait(timeout=10) == -signal.SIGKILL


def _pretend(monkeypatch, found: list[dict], stops: bool) -> list[str]:
    said: list[str] = []
    monkeypatch.setattr(copies, "running", lambda kind="pages", ports=None: (found, True))
    monkeypatch.setattr(copies, "stop", lambda copy, wait=8.0: stops)
    return said


def test_an_older_copy_that_cannot_be_stopped_is_named_with_its_address(monkeypatch, tmp_path):
    (tmp_path / "VERSION").write_text(copies.version_text(*NEW), encoding="utf-8")
    old = {"words": "November 19, 2026 (7585806)", "commit": OLD[0], "committed": OLD[1].isoformat(), "folder": "/Users/p/Documents/calder-hollis-abm", "process": 4242, "port": 8760}
    said = _pretend(monkeypatch, [old], stops=False)
    assert copies.stop_others(folder=tmp_path, say=said.append) == copies.STILL_RUNNING
    assert said == [
        "",
        "Another copy is running at http://127.0.0.1:8760: the copy of November 19, 2026 (7585806).",
        "Its folder: /Users/p/Documents/calder-hollis-abm",
        "It is older than this one. Stopping it, so that only one copy runs.",
        "It could not be stopped from this window, so it is still running at http://127.0.0.1:8760.",
        "It is the OLDER copy: do not use http://127.0.0.1:8760 . Use the address this window names below.",
        "To stop it yourself: close the window it was started from, or restart the computer.",
    ]
    # one this window cannot see (another user's): left running, and said to be the older one
    unseen = {"words": "", "commit": "", "committed": "", "folder": "", "process": None, "port": 8761}
    said = _pretend(monkeypatch, [unseen], stops=True)
    assert copies.stop_others(folder=tmp_path, say=said.append) == copies.STILL_RUNNING
    assert said == [
        "",
        "Another copy is running at http://127.0.0.1:8761.",
        "This window cannot see which program it is (it may belong to another user of this computer), so it was left running.",
        "Do not use http://127.0.0.1:8761 : use the address this window names below.",  # its version cannot be read
    ]
    # a copy made before copies said their version is stopped, and the window says why it cannot tell
    nameless = {"words": "", "commit": "", "committed": "", "folder": "/Users/p/old copy", "process": 99, "port": 8762}
    said = _pretend(monkeypatch, [nameless], stops=True)
    assert copies.stop_others(folder=tmp_path, say=said.append) == 0
    assert said[:4] == [
        "",
        "Another copy is running at http://127.0.0.1:8762.",
        "Its folder: /Users/p/old copy",
        "Its version is not on file: it was made before copies said their version. Stopping it, so that only one copy runs.",
    ]


def test_the_windows_starter_opens_the_browser_once_the_pages_answer(started, tmp_path):
    first = _ports_far_from_the_prototype(1)
    wait = f"from server import copies; import sys; sys.exit(0 if copies.open_when_ready({first}, {{seconds}}, opener=lambda port: print('open', port)) else 1)"
    nothing = subprocess.run([sys.executable, "-c", wait.format(seconds=1.0)], cwd=PROJECT, capture_output=True, text=True, timeout=60, check=False)
    assert nothing.returncode == 1 and nothing.stdout == ""
    started([sys.executable, "-m", "server", "--port", str(first)], _copy_folder(tmp_path / "copy", NEW), first)
    opened = subprocess.run([sys.executable, "-c", wait.format(seconds=20.0)], cwd=PROJECT, capture_output=True, text=True, timeout=60, check=False)
    assert opened.returncode == 0 and opened.stdout == f"open {first}\n"


def test_on_windows_a_copy_is_found_by_netstat_and_its_command_line_and_ended_with_taskkill(monkeypatch, tmp_path):
    """No Windows computer here: its three commands are stood in for, with what they print there."""
    (tmp_path / "VERSION").write_text(copies.version_text(*NEW), encoding="utf-8")
    netstat = "\n  Proto  Local Address          Foreign Address        State           PID\n  TCP    127.0.0.1:8760         0.0.0.0:0              LISTENING       4242\n  TCP    127.0.0.1:8761         0.0.0.0:0              LISTENING       777\n"
    lines = {"4242": r"C:\Users\p\Documents\calder\.venv\Scripts\python.exe -m server --port 8760", "777": r"C:\Python313\python.exe -m http.server 8761"}
    ran, closed = [], set()

    def run(args, timeout=15.0):
        ran.append(args)
        if args[0] == "netstat":
            return netstat
        if args[0] == "powershell":
            return lines[args[-1].split("ProcessId = ")[1].split("'")[0]] + "\r\n"
        if args[0] == "taskkill":
            closed.add(8760)
            return "SUCCESS: The process with PID 4242 has been terminated.\r\n"
        raise AssertionError(args)

    monkeypatch.setattr(copies, "WINDOWS", True)
    monkeypatch.setattr(copies, "_run", run)
    monkeypatch.setattr(copies, "is_open", lambda port: port not in closed)
    monkeypatch.setattr(copies, "shows_the_pages", lambda port: False)
    monkeypatch.setattr(copies, "health", lambda port: {})
    said: list[str] = []
    assert copies.stop_others(ports=(8760, 8761), folder=tmp_path, say=said.append) == 0
    assert ["taskkill", "/PID", "4242", "/F"] in ran and not [args for args in ran if "777" in args and args[0] == "taskkill"]
    # its folder cannot be read on Windows, so its version is not guessed
    assert said == [
        "",
        "Another copy is running at http://127.0.0.1:8760.",
        "This window cannot tell which version it is. Stopping it, so that only one copy runs.",
        "It is stopped. Nothing in its folder was changed.",
        "If a browser tab still shows the copy that was stopped, close that tab.",
    ]


def test_a_copy_is_known_by_its_command_line_and_nothing_else_is():
    pages, old = copies.KINDS["pages"]["command"], copies.KINDS["old"]["command"]
    for line in (
        ".venv/bin/python -m server --port 8760",  # start.sh, the zip's starter
        "/Library/Frameworks/Python.framework/Versions/3.13/Resources/Python.app/Contents/MacOS/Python -m server --port 8760",
        r"C:\Users\p\calder\.venv\Scripts\python.exe -m server --port 8761",
        "python -m server",
    ):
        assert pages.search(line) and not old.search(line), line
    for line in (
        "/Users/p/calder/.venv/bin/python3 /Users/p/calder/.venv/bin/streamlit run app.py --server.port 8741 --server.address 127.0.0.1",
        r'"C:\Users\p\calder\.venv\Scripts\streamlit.exe" run app.py --server.port 8741',
    ):
        assert old.search(line) and not pages.search(line), line
    for line in ("python -m http.server 8762", "python -m server.copies stop", "python -m serverless", "node server.js --port 8760", "streamlit run other.py"):
        assert not pages.search(line) and not old.search(line), line
