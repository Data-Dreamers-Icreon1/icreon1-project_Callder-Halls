"""What start.sh says in its window when the first start cannot finish (November 27, 2026).

The first start needs the internet, a Python that can install the packages, and a folder it can write to. When one
is missing the window says so in one plain sentence, then the installer's own last error lines for whoever helps,
and names the older copy that still runs. These tests run start.sh's own lines with bash; nothing is installed and
nothing is downloaded."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from calder_abm.paths import PROJECT

START = (PROJECT / "start.sh").read_text(encoding="utf-8")
# pip's own lines with no internet (a dead proxy), as seen in scratch on November 27, 2026
OFFLINE = """WARNING: Retrying (Retry(total=1, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError("HTTPSConnection(host='127.0.0.1', port=9): Failed to establish a new connection: [Errno 111] Connection refused")': /simple/pandas/
WARNING: Retrying (Retry(total=0, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError("HTTPSConnection(host='127.0.0.1', port=9): Failed to establish a new connection: [Errno 111] Connection refused")': /simple/pandas/
ERROR: Could not find a version that satisfies the requirement pandas==2.2.3 (from versions: none)
ERROR: No matching distribution found for pandas==2.2.3
"""


def _function(name: str) -> str:
    """One function of start.sh, as it is written there."""
    return f"{name}() {{" + START.split(f"\n{name}() {{", 1)[1].split("\n}\n", 1)[0] + "\n}\n"


def _say_installer_failed(tmp_path: Path, log: str) -> list[str]:
    (tmp_path / "pip.log").write_text(log, encoding="utf-8")
    script = f'LOG="{tmp_path / "pip.log"}"\n{_function("installer_failed")}installer_failed\n'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.splitlines()


def test_no_internet_at_the_first_start_is_said_in_one_sentence_with_the_installers_errors(tmp_path):
    assert _say_installer_failed(tmp_path, OFFLINE) == [
        "",
        "The packages could not be downloaded. The first start needs the internet: connect to the internet, then start this again.",
        "The installer's last lines, for whoever helps you:",
        "  ERROR: Could not find a version that satisfies the requirement pandas==2.2.3 (from versions: none)",
        "  ERROR: No matching distribution found for pandas==2.2.3",
    ]
    # a Mac with no name server says it in its own words
    assert _say_installer_failed(tmp_path, "OSError: [Errno 8] nodename nor servname provided, or not known\n")[1].startswith("The packages could not be downloaded.")
    assert _say_installer_failed(tmp_path, "ERROR: Could not install packages due to an OSError: [Errno 28] No space left on device\n")[1] == (
        "The disk is full. Free some space, then start this again."
    )
    assert _say_installer_failed(tmp_path, "ERROR: Could not install packages due to an OSError: [Errno 13] Permission denied: '/x/.venv/lib'\n")[1] == (
        "This folder cannot be written to, so the prototype cannot set itself up here. Copy the whole folder into your Documents folder, then start the copy."
    )
    # an error no sentence fits: said as such, with the installer's last lines
    said = _say_installer_failed(tmp_path, "one\ntwo\nthree\nfour\nfive\n")
    assert said == ["", "The packages could not be installed.", "The installer's last lines, for whoever helps you:", "  two", "  three", "  four", "  five"]


def _fake_python(folder: Path, name: str, accepted: bool) -> None:
    """A stand-in that answers start.sh's version check: accepted for 3.12 or 3.13, refused otherwise."""
    path = folder / name
    path.write_text(f"#!/bin/sh\nexit {0 if accepted else 1}\n", encoding="utf-8")
    path.chmod(0o755)


def _tools(tmp_path: Path) -> Path:
    """A folder of the programs start.sh uses, without any Python."""
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("bash", "env", "dirname", "mktemp", "rm", "mkdir", "rmdir", "head", "tr", "grep", "tail", "cut", "sed", "seq", "sleep", "cat", "uname", "ls"):
        found = shutil.which(name)
        if found:
            (tools / name).symlink_to(found)
    return tools


def test_the_starter_takes_python_3_13_or_3_12_and_never_a_newer_one(tmp_path):
    tools = _tools(tmp_path)
    _fake_python(tools, "python3", accepted=False)  # python3 is 3.14 here
    _fake_python(tools, "python3.12", accepted=True)
    loop = START.split("\ngood_python() {", 1)[1].split("\n# What python3 is here", 1)[0]
    script = "good_python() {" + loop + '\necho "$PY"\n'
    found = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True, env={"PATH": str(tools)}).stdout.strip()
    assert found == str(tools / "python3.12")
    # Apple's /usr/bin/python3 is never run (without the developer tools it opens a box that asks to install them)
    assert 'if [ "$found" = /usr/bin/python3 ]; then continue; fi' in loop
    assert 'if [ "$found" = /usr/bin/python3 ]; then echo "only Apple\'s python3"' in START


def test_a_computer_with_no_python_is_told_which_one_to_install(tmp_path):
    folder = tmp_path / "Calder Hollis prototype (November 27)"
    folder.mkdir()
    # the usual places of a Mac's Python, which this computer may have too, are made places that do not exist
    loop = next(line for line in START.splitlines() if line.startswith("for name in python3.13 "))
    elsewhere = loop.replace("/Library/", f"{tmp_path}/none/Library/").replace("/opt/", f"{tmp_path}/none/opt/").replace("/usr/local/", f"{tmp_path}/none/usr/local/")
    (folder / "start.sh").write_text(START.replace(loop, elsewhere), encoding="utf-8")
    (folder / "VERSION").write_text("November 27, 2026 (2211d7a)\ncommit 2211d7a7e9f202deef29fd213b284e8fd62e7838\ncommitted 2026-11-27T18:31:44-05:00\n", encoding="utf-8")
    tools = _tools(tmp_path)
    done = subprocess.run(["bash", "start.sh"], cwd=folder, capture_output=True, text=True, timeout=120, check=False,
                          env={"PATH": str(tools), "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "HTTPS_PROXY": "http://127.0.0.1:9",
                               "HTTP_PROXY": "http://127.0.0.1:9", "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull})  # nothing may leave
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines() == [
        "",
        "Calder Hollis prototype, the copy of November 27, 2026 (2211d7a).",
        f"Its folder: {folder}",
        "",
        "This needs Python 3.13 (or 3.12). This computer has no python3.",
        # the Mac's page on a Mac, the general one elsewhere (on Linux it sent to .../downloads/macos/: the launch tester, November 28, 2026)
        f"Install Python 3.13 from https://www.python.org/downloads/{'macos/' if sys.platform == 'darwin' else ''} (not 3.14 or newer), then start this again.",
    ]
    assert not (folder / ".venv").exists() and sorted(path.name for path in folder.iterdir()) == ["VERSION", "start.sh"]
    if os.path.realpath(shutil.which("rm") or "").startswith(("/bin/", "/usr/bin/")):  # not where rm is fenced off
        assert not [path for path in tmp_path.iterdir() if path.name.startswith("calder-")]  # its two small files are gone


def test_a_settings_mistake_stops_the_start_with_its_sentence_before_anything_is_built(tmp_path):
    """Joined November 27, 2026 (spf3-settings' check in spf3-launch's starter): the settings are checked once the
    packages are there and before the account list is built. A mapping that no longer reads the data packages is
    silent in the build (76 of 76), so it is the case to try: the start stops in about a second with its one sentence,
    and nothing is built. The copy is a folder of its own, with this computer's set-up (.venv) and no list yet."""
    folder = tmp_path / "Calder Hollis prototype (November 27)"
    folder.mkdir()
    for name in ("calder_abm", "config", "dashboard", "server", "sql", "Data packages", "web/dist"):
        shutil.copytree(PROJECT / name, folder / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("start.sh", "requirements.txt"):
        shutil.copy2(PROJECT / name, folder / name)
    (folder / ".venv").symlink_to(Path(sys.prefix), target_is_directory=True)  # this computer's own set-up, as it is
    mappings = folder / "config" / "source_mappings.yaml"
    text = mappings.read_text(encoding="utf-8")
    assert "      Activity Type: activity_type\n" in text
    mappings.write_text(text.replace("      Activity Type: activity_type\n", "", 1), encoding="utf-8")
    done = subprocess.run(["bash", "start.sh"], cwd=folder, capture_output=True, text=True, timeout=600, check=False,
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "HTTPS_PROXY": "http://127.0.0.1:9",
                               "HTTP_PROXY": "http://127.0.0.1:9", "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull})  # nothing may leave
    said = done.stdout.splitlines()
    assert done.returncode == 1, done.stdout + done.stderr
    assert [line for line in said if line.startswith("The settings file config/source_mappings.yaml does not read the heading 'Activity Type' of 2026-11-16 Week 1.xlsx")], said
    assert "Building the account list. Under a minute." not in said and not (folder / "data" / "calder_abm.db").exists()


# sqlite's own last lines when the disk fills while the list is built (the launch tester's window, November 28, 2026)
FULL_DISK = """Traceback (most recent call last):
  File "/x/calder_abm/pipeline.py", line 100, in _build
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
sqlite3.OperationalError: database or disk is full
"""


def _say_build_failed(tmp_path: Path, log: str) -> list[str]:
    (tmp_path / "build.log").write_text(log, encoding="utf-8")
    script = f'LOG="{tmp_path / "build.log"}"\n{_function("build_failed")}build_failed\n'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.splitlines()


def test_a_full_disk_while_the_list_is_built_is_the_installers_sentence_not_a_traceback(tmp_path):
    """Found by the launch tester on November 28, 2026: six lines of a traceback ending "sqlite3.OperationalError:
    database or disk is full" and no plain sentence. The installer had the sentence; the build has it now."""
    assert "\n    build_failed\n    fail \"This copy cannot start until the list is built.\"\n" in START  # the build's failure goes through it
    for log in (FULL_DISK, "OSError: [Errno 28] No space left on device: 'data/calder_abm.db'\n"):
        said = _say_build_failed(tmp_path, log)
        assert said[:3] == ["", "The disk is full. Free some space, then start this again.", "The last line of the build, for whoever helps you:"]
        assert said[3:] == ["  " + log.splitlines()[-1]] and not any("Traceback" in line or "File " in line for line in said)
    assert _say_installer_failed(tmp_path, "OSError: [Errno 28] No space left on device\n")[1] == "The disk is full. Free some space, then start this again."  # the same words
    said = _say_build_failed(tmp_path, "Traceback (most recent call last):\n  File \"x.py\", line 1\nOSError: [Errno 30] Read-only file system: 'data'\n")
    assert said[1] == "This folder cannot be written to, so the account list cannot be built here. Copy the whole folder into your Documents folder, then start the copy."
    assert said[2:] == ["The last line of the build, for whoever helps you:", "  OSError: [Errno 30] Read-only file system: 'data'"]
    # any other cause keeps its last lines
    said = _say_build_failed(tmp_path, "one\ntwo\nValueError: something else\n")
    assert said == ["", "The account list could not be built. Its last lines, for whoever helps you:", "  one", "  two", "  ValueError: something else"]


def test_a_folder_that_cannot_be_written_and_has_no_list_yet_does_not_say_the_pages_open():
    """Found by the launch tester on November 28, 2026: on a folder that could not be written, with the list still to
    build, the window said "The pages open, ..." and then a traceback and "This copy cannot start". The starter now
    looks at the list first (played on a read-only disk in a private namespace: reports5/fix-launch.md). The same
    place to copy the folder to is named by the window and by the pages (dashboard/disk.py)."""
    from dashboard import disk

    check = START.split("if ! mkdir .calder-write-check 2>/dev/null; then", 1)[1].split("\nrmdir .calder-write-check", 1)[0]
    no_list = check.index('if ! .venv/bin/python -m calder_abm.db "$LIST" >/dev/null 2>&1; then')
    cannot = check.index('fail "This folder cannot be written to, and its account list is not built yet, so this copy cannot start here: $PWD"')
    opens = check.index('said "This folder cannot be written to. The pages open, but adding data and writing notes will not work."')
    assert no_list < cannot < opens
    assert START.count(disk.COPY_IT) >= 3 and "Desktop" not in START and "Desktop" not in disk.COPY_IT
