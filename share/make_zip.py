"""Build the folder that is sent to a teammate: only what is needed to run the prototype, with a starter to
double-click and a read-me in plain words. No project notes, no tests, no key.

    python share/make_zip.py [where/to/write.zip]

It packs the files as they are committed (git archive of HEAD, the starters too), so commit first. The folder in the
zip is named with the date of that commit, "Calder Hollis prototype (November 27)", so a new copy unzips beside an
older one and never over it, and it carries the file VERSION: the words its window says ("November 27, 2026
(2211d7a)"), then the commit, then when it was made (server/copies.py reads it; a git clone has no VERSION and is
read from .git). A key file (.env) is never packed: it is not committed, and nothing here copies one."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from server.copies import MONTHS, VERSION, version_text  # noqa: E402  (standard library only)

NAME = "Calder Hollis prototype"
# What the tool needs to run (the service and the built React pages; app.py is the earlier dashboard), the data
# packages, the saved AI answers, and the two pages a reader wants.
KEEP = [
    "app.py",
    "calder_abm",
    "dashboard",
    "server",
    "web/dist",
    "config",
    "sql",
    "data",
    "Data packages",
    "practice/fresh",
    "requirements.txt",
    "requirements-ai.txt",
    "start.sh",
    ".streamlit",
    ".env.example",
    "ai_answers/adviser.jsonl",
    "ai_answers/adviser_redated.jsonl",
    "ai_answers/reader.jsonl",
    "ai_answers/ask.jsonl",
    "docs/demo-daniel.md",
    "docs/explaining-the-prototype.md",
    "docs/single-points-of-failure.md",
    # the plan of the talk (found November 26, 2026: the plan counted on it being on the second laptop)
    "docs/final-presentation.md",
    # the same copy in a container, for a teammate with Docker Desktop and no Python (December 6, 2026; the read-me
    # says how). No key is in the image, and a person's own files stay out of it (.dockerignore).
    "Dockerfile",
    "compose.yaml",
    ".dockerignore",
    "docker",
    "docs/docker.md",
    # one double-click instead of a command (asked December 6, 2026: "he needs to press it, and that's it")
    "Open with Docker.command",
    "Open with Docker (Windows).bat",
]
STARTERS = ["Open the prototype.command", "Open the prototype (Windows).bat", "READ ME FIRST.md"]  # share/, to the top
RUNNABLE = ["Open the prototype.command", "start.sh", "Open with Docker.command"]


def head() -> tuple[str, datetime]:
    """The commit that is packed, and when it was made."""
    said = subprocess.run(["git", "log", "-1", "--format=%H %cI", "HEAD"], cwd=PROJECT, check=True, capture_output=True, text=True).stdout.split()
    return said[0], datetime.fromisoformat(said[1])


def folder_name(when: datetime) -> str:
    """The folder in the zip: "Calder Hollis prototype (November 27)"."""
    return f"{NAME} ({MONTHS[when.month - 1]} {when.day})"


def build(target: Path) -> Path:
    tracked = set(subprocess.run(["git", "ls-files"], cwd=PROJECT, check=True, capture_output=True, text=True).stdout.splitlines())
    keep = [path for path in KEEP if path in tracked or any(name.startswith(path + "/") for name in tracked)]
    commit, when = head()
    name = folder_name(when)
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch) / name
        folder.mkdir()
        starters = [f"share/{starter}" for starter in STARTERS]
        packed = subprocess.run(["git", "archive", "HEAD", "--", *keep, *starters], cwd=PROJECT, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(folder)], input=packed, check=True)
        for starter in STARTERS:  # the starters as committed, like every other file, at the top of the folder
            (folder / "share" / starter).replace(folder / starter)
        (folder / "share").rmdir()
        (folder / VERSION).write_text(version_text(commit, when), encoding="utf-8")
        for runnable in RUNNABLE:
            if (folder / runnable).exists():
                (folder / runnable).chmod(0o755)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.unlink(missing_ok=True)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    info = zipfile.ZipInfo.from_file(path, str(Path(name) / path.relative_to(folder)))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    out.writestr(info, path.read_bytes())
    return target


if __name__ == "__main__":
    made = build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Calder-Hollis-prototype.zip")
    commit, when = head()
    print(f"Wrote {made} ({made.stat().st_size // 1024} KB): the folder \"{folder_name(when)}\", {version_text(commit, when).splitlines()[0]}.")
