"""The folder that is sent to a teammate (share/): a starter to double-click, a read-me in plain words, and
a script that packs only what the prototype needs. No network."""

from __future__ import annotations

import importlib.util
import os
import subprocess

from calder_abm.paths import PROJECT
from dashboard import access
from dashboard.views import proof

SHARE = PROJECT / "share"


def _make_zip():
    spec = importlib.util.spec_from_file_location("make_zip", SHARE / "make_zip.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_read_me_is_for_one_user_and_says_nothing_about_how_it_was_built():
    text = (SHARE / "READ ME FIRST.md").read_text(encoding="utf-8")
    for word in ("Anthropic", "OpenAI", "pull request", "branch", "GitHub"):
        assert word not in text, word
    # one user: Daniel and his passcode, and nobody else who can sign in
    daniel = access.find("daniel")
    assert f"**{daniel['name']}**, passcode `{daniel['passcode']}`" in text
    assert not [user["name"] for user in access.users() if user["id"] != "daniel" and (user["name"] in text or user["passcode"] in text)]
    # the words it tells the reader to press are the page's own
    for label in ("This week's data package", "Add the data package", "Start again", "Take every added file off the list", "Yes, take them all off", "Save the note", "Write back what happened", "Ask AI", "Ask next", "Answer again from the new records", "For the partners", "Verify"):
        assert f"**{label}**" in text, label
    assert "`Data packages`" in text and "Week 1, November 16, 2026" in text
    # what is not real, and what the AI needs, are said plainly; no key is in the folder and none is written here.
    # (November 27, 2026: "No forecast." became untrue with the Forecast tab, RULES.md rule 34; the read-me now names
    # the one forecast, where it is, and that it can be wrong and decides nothing. next and spf3-launch each made this
    # change; joined into one line, and this test holds both sides' words.)
    for words in ("One forecast, on a company's page.", "it says it can be wrong, and it decides nothing", "The data is synthetic.", "It is not real security.", "This folder has no key", "no starter ever copies one", "A saved answer", "When the records change, the AI answers again."):
        assert words in text, words
    # December 1, 2026: the Forecast left Background and proof for the actions at the top (Prithvi: "take it to the top")
    assert "No forecast" not in text and "Forecast" not in proof.TABS and "the button **Forecast**, beside **Write back** at the top of a company's page" in text
    # installing a new copy beside an old one, in five steps, with no Terminal (November 27, 2026)
    steps = text.split("## How to open it, on a Mac", 1)[1].split("\n\n")[2].splitlines()  # after the line on Python
    assert [line[:3] for line in steps] == ["1. ", "2. ", "3. ", "4. ", "5. "]
    for words in ("**Unzip**", "**Double-click Open the prototype.command**", "**The old copy is stopped for you.**", "Your old folder is not touched.", "has not been tried on a Windows computer", "**Extract All**"):
        assert words in text, words
    # the sentence the read-me quotes is the one the starter says
    quoted = text.split("With no internet the first time, it says: \"", 1)[1].split("\"", 1)[0]
    assert quoted in (PROJECT / "start.sh").read_text(encoding="utf-8") and "needs the internet" in quoted
    assert "GEMINI_API_KEY=" in text and not [line for line in text.splitlines() if "GEMINI_API_KEY=" in line and line.split("GEMINI_API_KEY=", 1)[1].strip(" `.,")[:8].isalnum() and "followed" not in line]


def test_the_pack_holds_what_the_prototype_needs_and_nothing_about_the_project():
    make_zip = _make_zip()
    for name in make_zip.STARTERS:
        assert (SHARE / name).exists(), name
    keep = set(make_zip.KEEP)
    # everything the tool reads when it runs is packed, with the data packages and the saved AI answers
    for path in ("app.py", "calder_abm", "dashboard", "server", "web/dist", "config", "sql", "data", "Data packages", "requirements.txt", "start.sh", "ai_answers/ask.jsonl", "docs/demo-daniel.md", "docs/explaining-the-prototype.md"):
        assert path in keep, path
    # the built pages, not their sources: the copy runs with Python only, and the service takes the pages as they are
    assert not [path for path in keep if path.startswith("web/") and path != "web/dist"]
    for path in keep - {"ai_answers/ask.jsonl"}:
        assert (PROJECT / path).exists(), path
    # the project's own notes, its tests and any key file stay out
    assert not keep & {"RULES.md", "PLAN.md", "README.md", "docs", "tests", ".env", "ai_answers", ".git", "share"}
    # the Mac starter never asks for a name or a password and is a valid script. Since November 27, 2026 it is the
    # project folder's own starter, which runs the packed start.sh with the saved AI answers, so both start the same
    # way: a free port, the React pages, and an older copy stopped (tests/test_server.py, tests/test_copies.py)
    starter = (SHARE / "Open the prototype.command").read_text(encoding="utf-8")
    assert starter == (PROJECT / "Open Calder Hollis.command").read_text(encoding="utf-8") and "start.sh" in keep
    assert "\nCALDER_BUILD_AI=saved bash start.sh\n" in starter and "git " not in starter and "passcode" not in starter
    raw = (SHARE / "Open the prototype (Windows).bat").read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b""), "the Windows starter keeps Windows line ends"
    windows = raw.decode("utf-8")
    # Since November 27, 2026 the Windows starter takes the same steps as start.sh, through server/copies.py: which
    # copy this is, a newer copy opened instead, an older one stopped after the set-up, the first free port from 8760
    # (no longer always 8760), the browser opened once the pages answer. It could not be run here (no Windows).
    steps = ["-m server.copies this", "-m server.copies newer", "pip install -q -r requirements.txt", "calder_abm.db data\\calder_abm.db",
             "THE LEAD ADDS THEM HERE", "-m server.copies stop", "-m server.copies port 8760 8779", "open-when-ready %PORT%",
             ".venv\\Scripts\\python -m server --port %PORT%"]
    assert [windows.index(step) for step in steps] == sorted(windows.index(step) for step in steps)
    assert windows.splitlines()[1] == "set PYTHONUTF8=1" and "streamlit run" not in windows and "py -3.13" in windows and "py -3 " not in windows
    # the sentence with no internet is the Mac's; the key file is never read; no git
    assert "The packages could not be downloaded. The first start needs the internet: connect to the internet, then start this again." in windows
    assert "type .env" not in windows and "git " not in windows
    # cmd cannot be run here, so its two traps are checked by reading: every goto and call has its label, and there
    # is no block in brackets (a folder named "Calder Hollis prototype (November 27)" in %CD% would end it early)
    lines = [line.strip() for line in windows.splitlines()]
    labels = {line[1:].split()[0].lower() for line in lines if line.startswith(":")}
    import re

    targets = {name.lower() for line in lines if not line.lower().startswith("rem") for name in re.findall(r"(?:goto|call) :?([A-Za-z_]+)", line)}
    assert targets and targets <= labels, targets - labels
    assert not [line for line in lines if not line.lower().startswith("rem") and (line.endswith("(") or line.startswith(")"))]
    assert subprocess.run(["bash", "-n", str(SHARE / "Open the prototype.command")], capture_output=True, check=False).returncode == 0


def test_the_zip_unpacks_beside_an_older_copy_and_says_which_copy_it_is(tmp_path):
    """November 27, 2026: the new copy came as this zip, beside an older folder, and nothing said which was which.
    The zip's folder is named with the date of the commit it packs, so it never unpacks over an older one, and it
    carries VERSION, which the starter's first lines say (server/copies.py). The starters are the committed ones."""
    import shutil
    import zipfile

    from server import copies

    if not (PROJECT / ".git").exists() or not shutil.which("git"):
        import pytest

        pytest.skip("the zip is made from a git clone")
    make_zip = _make_zip()
    made = make_zip.build(tmp_path / "Calder-Hollis-prototype.zip")
    commit, when = make_zip.head()
    name = f"Calder Hollis prototype ({copies.MONTHS[when.month - 1]} {when.day})"
    assert make_zip.folder_name(when) == name
    with zipfile.ZipFile(made) as packed:
        names = packed.namelist()
        assert {entry.split("/", 1)[0] for entry in names} == {name}
        modes = {entry.split("/", 1)[1]: packed.getinfo(entry).external_attr >> 16 for entry in names}
        packed.extractall(tmp_path / "out")
    folder = tmp_path / "out" / name
    # VERSION: the words, the commit, when it was made; the same words a git clone of that commit says
    assert (folder / "VERSION").read_text(encoding="utf-8") == copies.version_text(commit, when)
    assert copies.this_copy(folder)["words"] == copies.words_for(commit, when)
    if copies.this_copy(PROJECT)["commit"] == commit:
        assert copies.this_copy(folder)["words"] == copies.this_copy(PROJECT)["words"]
    # the starters at the top, as committed, and the ones to double-click can run
    for starter in (*make_zip.STARTERS, "start.sh", "server/copies.py"):
        assert starter in modes, starter
    for runnable in ("Open the prototype.command", "start.sh"):
        assert modes[runnable] & 0o111, runnable
    committed = subprocess.run(["git", "show", "HEAD:share/Open the prototype.command"], cwd=PROJECT, capture_output=True, check=True).stdout
    assert (folder / "Open the prototype.command").read_bytes() == committed
    # no key, no project notes, no tests, no git
    assert not [entry for entry in modes if entry == ".env" or entry.startswith((".git/", "tests/", "share/")) or entry in ("RULES.md", "PLAN.md")]


def test_the_read_me_says_that_speaking_a_note_needs_the_internet_too():
    """Found by the launch tester on November 28, 2026: the read-me said "Everything else works with no AI and no
    internet", and the page itself says of Speak the note that the browser sends the speech to its maker's service,
    over the internet. The read-me names the button by the page's own word, and the line that takes it away."""
    from calder_abm.config_loader import load_all

    text = (SHARE / "READ ME FIRST.md").read_text(encoding="utf-8")
    voice = load_all()["voice"]["voice"]
    assert "over the internet" in voice["privacy"]  # what the page says under the button
    line = next(line for line in text.splitlines() if line.startswith(f"- **{voice['label']}**"))
    assert "needs the internet too" in line and "its maker's speech service, over the internet" in line and "`CALDER_VOICE=off`" in line
    lines = text.splitlines()
    assert lines[lines.index(line) + 1] == "- Everything else works with no AI and no internet."  # true only after that line


def test_the_pack_runs_in_docker_too_and_a_persons_own_files_stay_out_of_the_image():
    """December 6, 2026: the copy sent to a teammate carries what `docker compose up --build` needs, and the read-me
    says how. A person's own folders of data, like a key, are never copied into the image."""
    make_zip = _make_zip()
    keep = set(make_zip.KEEP)
    for path in ("Dockerfile", "compose.yaml", ".dockerignore", "docker", "docs/docker.md"):
        assert path in keep and (PROJECT / path).exists(), path
    ignored = (PROJECT / ".dockerignore").read_text(encoding="utf-8").split()
    for path in (".env", "folders/", "supplied/", "record/", "my-notes/", ".venv"):
        assert path in ignored, path
    text = (SHARE / "READ ME FIRST.md").read_text(encoding="utf-8")
    assert "## With Docker instead" in text and "docker compose up --build" in text
    assert "## Your own data, in its own folder" in text and "**A new folder**" in text


def test_docker_starts_with_one_double_click_and_is_checked_on_a_clean_computer():
    """December 6, 2026 (Prithvi: "he needs to press it in the Docker, and that's it, and the code needs to run"):
    a starter for the Mac and one for Windows beside compose.yaml, both in the zip, and a check on GitHub that does
    what the read-me says and then signs in."""
    make_zip = _make_zip()
    mac, windows = PROJECT / "Open with Docker.command", PROJECT / "Open with Docker (Windows).bat"
    for path in (mac, windows):
        assert path.name in make_zip.KEEP, path.name
    assert mac.name in make_zip.RUNNABLE and os.access(mac, os.X_OK)
    assert subprocess.run(["bash", "-n", str(mac)], capture_output=True, check=False).returncode == 0
    said = mac.read_text(encoding="utf-8")
    # it only starts Docker with this folder's files: no git, no key read, and one sentence when Docker is not there
    assert "docker compose up --build" in said and "git " not in said.replace("never runs git", "") and "cat .env" not in said and "passcode" not in said
    for words in ("Docker Desktop is not installed.", "Docker Desktop is not running.", "already running"):
        assert words in said, words
    raw = windows.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b""), "the Windows starter keeps Windows line ends"
    assert b"docker compose up --build" in raw and b"(" not in raw.split(b"cd /d")[1].split(b"powershell")[0].replace(b"(December 6)", b"")
    check = (PROJECT / ".github" / "workflows" / "docker.yml").read_text(encoding="utf-8")
    assert "docker compose up --build -d" in check and "python3 docker/smoke.py" in check and "secrets." not in check
    smoke = (PROJECT / "docker" / "smoke.py").read_text(encoding="utf-8")
    assert "import requests" not in smoke and "import httpx" not in smoke  # Python's own library only
    for name in ("README.md", "docs/docker.md", "share/READ ME FIRST.md"):
        assert "Open with Docker.command" in (PROJECT / name).read_text(encoding="utf-8"), name


def test_the_check_on_github_is_a_file_github_can_read():
    """Found December 6, 2026: a step's name with ": " in it is not valid YAML, and GitHub then fails the check in no
    time, with no line saying why."""
    import yaml

    check = yaml.safe_load((PROJECT / ".github" / "workflows" / "docker.yml").read_text(encoding="utf-8"))
    steps = check["jobs"]["docker"]["steps"]
    assert check["name"] == "Runs in Docker" and len(steps) >= 5 and all("run" in step or "uses" in step for step in steps)
