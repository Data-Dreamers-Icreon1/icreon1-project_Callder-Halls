"""The window the prototype runs in stays readable (found by the launch tester on November 28, 2026): when another
starter stops a copy, the shell wrote "Terminated" alone on a line, and the build's own lines, two or three for every
week added, scrolled the address out of sight."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

import pytest

from calder_abm.paths import PROJECT
from server import __main__ as start
from server import copies


def test_the_services_builds_do_not_print_their_lines_and_a_build_by_hand_still_does(tmp_path, monkeypatch, capsys):
    from calder_abm import pipeline
    from calder_abm.config_loader import load_all

    def build() -> str:
        try:  # a folder with no files in it: the build says its first line, then stops
            pipeline._build(tmp_path / "no-files", tmp_path / "x.db", "book", [], load_all())
        except Exception:  # noqa: BLE001
            pass
        return capsys.readouterr().out

    monkeypatch.delenv("CALDER_QUIET_BUILD", raising=False)
    assert build().startswith(f"Building book database from {tmp_path / 'no-files'}\n")
    before = signal.getsignal(signal.SIGTERM)
    with start.quiet_window():  # while the service runs
        assert os.environ["CALDER_QUIET_BUILD"] == "1" and "Building" not in build()
        with pytest.raises(SystemExit) as ended:  # the stop signal ends the program by itself, with the status of a stop
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        assert ended.value.code == start.STOPPED == 143
    # and nothing of it stays afterwards (the tests call main() in their own process)
    assert "CALDER_QUIET_BUILD" not in os.environ and signal.getsignal(signal.SIGTERM) is before
    assert build().startswith("Building book database from ")


def test_a_copy_that_is_stopped_ends_by_itself_so_the_shell_writes_no_terminated(tmp_path):
    port = next((port for port in range(23110, 23160) if copies.first_free(port, port) == port), None)
    if port is None:
        pytest.skip("no free port for the test")
    env = {**os.environ, "CALDER_DATA_DIR": str(tmp_path / "data"), "CALDER_AI": "off", "CALDER_AI_LIVE": "off", "PYTHONDONTWRITEBYTECODE": "1"}
    # as the files to double-click run it: a shell that waits for the program and would write "Terminated" for it
    shell = subprocess.Popen(["bash", "-c", f'"{sys.executable}" -m server --port {port}; echo "status $?"'], cwd=PROJECT, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        until = time.monotonic() + 120
        while time.monotonic() < until and not copies.is_open(port) and shell.poll() is None:
            time.sleep(0.2)
        assert copies.is_open(port), "the service did not start"
        found = copies.listeners(port, port)
        if not found:
            pytest.skip("nothing here says which program listens on a port")
        os.kill(found[0][0], signal.SIGTERM)  # what another starter sends (server/copies.py, stop)
        out, err = shell.communicate(timeout=60)
    finally:
        if shell.poll() is None:
            os.killpg(shell.pid, signal.SIGKILL)
    assert out.splitlines()[-1] == f"status {start.STOPPED}" and "Terminated" not in err + out, (out, err)


def test_the_work_folders_a_killed_build_left_are_removed_at_the_next_start_and_no_other(tmp_path, monkeypatch):
    """Found by the launch tester on November 28, 2026: the service killed while a week was added left
    supplied/_book/.calder-book-<8 letters> (1 to 16 MB each) until Start again."""
    from dashboard import book

    monkeypatch.setenv("CALDER_DATA_DIR", str(tmp_path))
    root = book.book_dir()
    root.mkdir(parents=True)
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    here = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        made = {
            "killed": root / f"{book.WORK}{gone.pid}-abcd1234",  # its program is gone: removed
            "running": root / f"{book.WORK}{here.pid}-abcd1234",  # another program is building now: kept
            "mine": root / f"{book.WORK}{os.getpid()}-abcd1234",  # this program's own: kept
            "new": root / f"{book.WORK}abcd1234",  # an earlier copy's, with no number, made just now: kept
            "old": root / f"{book.WORK}efgh5678",  # an earlier copy's, an hour old: removed
            "list": root / "book",  # anything else in the folder is never touched
        }
        for path in made.values():
            (path / "built").mkdir(parents=True)
            (path / "built" / "x.db").write_bytes(b"x" * 100)
        long_ago = time.time() - 2 * 3600
        os.utime(made["old"], (long_ago, long_ago))
        (root / f"{book.WORK}a-file").write_text("not a folder", encoding="utf-8")
        assert book.clear_left_work() == 2
        assert sorted(name for name, path in made.items() if path.exists()) == ["list", "mine", "new", "running"]
        assert (root / f"{book.WORK}a-file").exists() and (made["list"] / "built" / "x.db").exists()
        assert book.clear_left_work() == 0
    finally:
        here.kill()
        here.wait()
    monkeypatch.setenv("CALDER_DATA_DIR", str(tmp_path / "nothing-here"))
    assert book.clear_left_work() == 0  # no folder at all: nothing to do, and no error
    # the service calls it when it starts
    assert "book.clear_left_work()" in (PROJECT / "server" / "__main__.py").read_text(encoding="utf-8")
