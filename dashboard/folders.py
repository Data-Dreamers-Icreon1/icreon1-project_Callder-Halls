"""Folders of a person's own data (asked by Prithvi on December 6, 2026: "do you want to work on the existing data,
or a new folder? New folder, I add the data, and that's it: that data, that dashboard").

A folder starts empty: the same pages and the same rules, and no company of the demonstration. Whatever the person
adds there on Today (Add new data) is the whole list of that folder. Nothing is shared between a folder and the
demonstration, or between two folders: the list, the added files, the notes written back, My notes, the record of
what was done and the saved AI answers of a folder are all kept inside it (calder_abm/paths.py, FOLDER).

- Only the person who started a folder sees it and opens it.
- A folder is one directory, folders/<person id>/<key>/, with a mark (folder.json: its name, who started it, when).
  git does not keep it.
- What differs inside a folder is written here and nowhere else (own()):
  the review dates follow the folder's own records, since there is no demonstration to start from (book.review_dates);
  a CRM's company file is the list, where in the demonstration a company not on the list is left out (book.merge);
  a company whose file names no owner is the person's who started the folder, said and logged (OWNER_FROM_FOLDER),
  since the owner is otherwise read from the file and a company with none is seen by management only;
  the weekly data packages, which are the demonstration's, are not offered.
- It decides nothing about a company, calls no model and reads no rule.
"""

from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

from calder_abm.config_loader import load_all
from calder_abm.paths import FOLDER, PROJECT

MARK = "folder.json"
MOST = 12  # folders a person may have: a list to choose from, not an archive
_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")


class FolderError(Exception):
    """One sentence for the page."""


def words() -> dict:
    return load_all()["today"]["folders"]


def root() -> Path:
    """Where folders live: folders/ in the project, or beside the data when CALDER_DATA_DIR points elsewhere (the
    tests), so a test never sees the folders made on this computer."""
    override = os.environ.get("CALDER_DATA_DIR")
    return (Path(override) if override else PROJECT) / "folders"


def own() -> bool:
    """Whether this request works in a folder of a person's own data."""
    return FOLDER.get() is not None


def here() -> dict:
    """The mark of the folder this request works in ({} outside one, or when its mark cannot be read)."""
    folder = FOLDER.get()
    return _mark(folder) if folder is not None else {}


def owner_when_none() -> str:
    """In a folder: whose a company is when its file names no owner (the person who started the folder); "" outside
    one, where the owner is read from the file and never filled in."""
    return str(here().get("by_name") or "") if own() else ""


def _mark(folder: Path) -> dict:
    try:
        found = json.loads((folder / MARK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def path_of(user: dict, key: str) -> Path | None:
    """The folder of this person with this key, or None: a key is never a path, and never another person's."""
    if not key or not _KEY.match(key):
        return None
    folder = root() / str(user["id"]) / key
    return folder if (folder / MARK).is_file() else None


def _count(n: int) -> str:
    said = words()
    return said["empty"] if not n else said["companies_one"] if n == 1 else said["companies_many"].format(n=n)


def _companies(folder: Path) -> int:
    """How many companies the folder's list holds now (0 when it cannot be read)."""
    from calder_abm.db import connect
    from dashboard import book

    token = FOLDER.set(folder)
    try:
        db = book.current_db()
        if not db.exists():
            return 0
        conn = connect(db)
        try:
            return int(conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0])
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - a folder that cannot be read is listed as empty; opening it says why
        return 0
    finally:
        FOLDER.reset(token)


def listing(user: dict) -> list[dict]:
    """The person's folders, the newest first: key, name, the day it was started and how many companies it holds."""
    home = root() / str(user["id"])
    out = []
    for folder in sorted(home.iterdir()) if home.is_dir() else []:
        mark = _mark(folder)
        if not mark or not _KEY.match(folder.name):
            continue
        out.append({"key": folder.name, "name": str(mark.get("name") or folder.name), "made": str(mark.get("made") or ""), "count": _count(_companies(folder))})
    return sorted(out, key=lambda item: item["made"], reverse=True)


def create(user: dict, name: str) -> str:
    """Start an empty folder for this person and return its key. The name is the person's own words: it is kept as
    typed (spaces made one) and shown as text; the key is made from its letters and digits."""
    said = words()
    name = " ".join(str(name or "").split())
    if not name or len(name) > 40 or not re.search(r"[A-Za-z0-9]", name):
        raise FolderError(said["bad_name"])
    have = listing(user)
    if any(item["name"].casefold() == name.casefold() for item in have):
        raise FolderError(said["taken"])
    if len(have) >= MOST:
        raise FolderError(said["too_many"].format(n=MOST))
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "folder"
    home = root() / str(user["id"])
    key, extra = base, 2
    while (home / key).exists():
        key, extra = f"{base}-{extra}", extra + 1
    folder = home / key
    try:
        (folder / "raw").mkdir(parents=True)
        # every export the tool reads, with its headings and no row: there is no demonstration in a folder
        for kind, spec in load_all()["source_mappings"]["files"].items():
            with (folder / "raw" / kind).open("w", newline="", encoding="utf-8") as handle:
                csv.writer(handle, lineterminator="\n").writerow(list(spec["columns"]))
        (folder / MARK).write_text(json.dumps({"name": name, "by": user["id"], "by_name": user["name"], "made": datetime.now().astimezone().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False), encoding="utf-8")
        build(folder)
    except OSError as exc:
        raise FolderError(said["not_made"]) from exc
    return key


def build(folder: Path) -> None:
    """Build the folder's empty list (its starting point, as the demonstration's list is elsewhere): no company, the
    rules' tables, and the stamp of the rules that built it."""
    from calder_abm.pipeline import _build
    from dashboard import book

    token = FOLDER.set(folder)
    quiet, ai = os.environ.get("CALDER_QUIET_BUILD"), os.environ.get("CALDER_AI")
    os.environ["CALDER_QUIET_BUILD"], os.environ["CALDER_AI"] = "1", "off"
    try:
        db = folder / "calder_abm.db"
        for old in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
            old.unlink(missing_ok=True)
        _build(folder / "raw", db, "own", [book.clock()], load_all())
    finally:
        for name, before in (("CALDER_QUIET_BUILD", quiet), ("CALDER_AI", ai)):
            if before is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = before
        FOLDER.reset(token)


def ready(folder: Path) -> None:
    """Before a folder is opened: its empty list is built again when the rules changed since it was built (the stamp of
    calder_abm/db.py), as the starter does for the demonstration. The added files are built again by book.ensure."""
    from calder_abm.db import is_current

    if not is_current(folder / "calder_abm.db"):
        build(folder)


def screen(user: dict, chosen: str = "") -> dict:
    """What the page that asks "which data?" shows: Python's words, the demonstration, and the person's folders."""
    said = words()
    return {
        "title": said["title"],
        "existing": {"key": "", "name": said["existing"], "line": said["existing_line"], "open": said["open"], "open_name": f"{said['open']} {said['existing'][0].lower()}{said['existing'][1:]}"},
        "new": {"name": said["new"], "line": said["new_line"], "label": said["name"], "create": said["create"]},
        "yours": said["yours"],
        "folders": [item | {"made": said["made"].format(day=_long(item["made"])) if item["made"] else "", "open": said["open"], "open_name": f"{said['open']} {item['name']}"} for item in listing(user)],
        "chosen": chosen,
    }


def _long(stamp: str) -> str:
    from dashboard.ui import long_date

    return long_date(stamp[:10])


def chip(user: dict, key: str) -> dict:
    """What the frame says about where the person is: the name of the folder (or of the demonstration) and the words
    of the link back to the choice."""
    said = words()
    folder = path_of(user, key) if key else None
    name = str(_mark(folder).get("name") or key) if folder else said["existing"]
    return {"key": key if folder else "", "name": name, "switch": said["switch"], "label": f"{name}. {said['switch']}."}
