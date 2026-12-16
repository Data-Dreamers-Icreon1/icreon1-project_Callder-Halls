"""My notes: an account leader's own jottings about one of their own companies ("CFO prefers calls in the morning").

These are not the notes of Write back (dashboard/write_back.py), which the intake and the rules read. Nothing reads
these but the page that shows them to the person who wrote them, that person's own call sheet, and, after that
person's own press, the button "Tidy with AI" (dashboard/tidy.py). No rule, stage, step, attention word, forecast
input, count or AI reading ever reads them (AGENTS.md rule 38): no code of calder_abm/ imports this module, and the
file is outside supplied/ and outside the demonstration files, so no intake finds it.

- One file for each person: my-notes/<person id>.json in the project (beside the data when CALDER_DATA_DIR points
  elsewhere, as in the tests). A person's notes are read only from that person's own file, so nobody is ever handed
  another person's: not management, and not a colleague who covers for them.
- Only on their own companies (the owner on the target list is them): a company opened through a cover has no box.
- A write is whole or not at all (write_back._put: a new file beside it, which then takes its place).
- The file is read only as this page writes it. A file that cannot be read is said in one sentence that names it and
  says why, and no Add, Save or Delete writes over it (rule 10: say it, do not fix it silently).
- Start again and building the list do not touch it: these are the person's own, not part of the list.
- A note is dated by the list's last review date, as a note written back is (one rule for both; _today).

Nothing here decides anything, and nothing here calls a model.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from datetime import date
from pathlib import Path

from calder_abm.config_loader import load_all
from calder_abm.paths import elsewhere as _elsewhere
from calder_abm.paths import PROJECT, data_root
from dashboard import access

FILE = "my_notes"
WHAT = "My notes (Calder Hollis prototype). Private to the person named; no rule reads this file."
VERSION = 1
# what one note holds, exactly: its id, the company, the words, the day written, the day last edited ("" for never),
# and the model that tidied it ("" when the words are the person's own)
KEYS = ("id", "company", "text", "written", "edited", "tidied")
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
NOTE_ID = re.compile(r"MN-[0-9a-f]{12}")

_LOCK = threading.Lock()


class MyNotesError(Exception):
    """The note was not saved, changed or deleted. The message is safe to show."""


class MyNotesFileError(MyNotesError):
    """The person's file cannot be read as this page writes it. The message names the file and says why."""


def settings() -> dict:
    return load_all()[FILE]


def words() -> dict:
    return settings()["words"]


def folder() -> Path:
    """Where the notes are kept: my-notes/ in the project, or beside the data when CALDER_DATA_DIR points elsewhere
    (the tests). Never under supplied/, which the intake reads and Start again clears."""
    name = str(settings()["folder"])
    if _elsewhere():
        return data_root() / name
    return PROJECT / name


def path(user: dict) -> Path:
    """This person's own file. The id is the one in config/roles.yaml; an id that could name another folder has none."""
    person = str(user.get("id") or "")
    if not SAFE_ID.fullmatch(person):
        raise MyNotesError(words()["not_yours"])
    return folder() / f"{person}.json"


def may_keep(user: dict, row: dict) -> bool:
    """An account leader keeps notes only on a company whose owner on the target list is them. Not through a cover,
    and not management: the notes are one person's own about their own company. The test of the owner is the one
    every page uses (access.looks_after), asked with no date on purpose: with no date no cover counts."""
    return access.scope(user) == "own" and access.looks_after(user, row.get("owner"), None)


def clean(text: str) -> str:
    """The words as they are kept: on one line, nothing that does not print. Empty and too long are refused."""
    said = " ".join("".join(ch for ch in str(text or "") if ch.isprintable() or ch.isspace()).split())
    if not said:
        raise MyNotesError(words()["no_text"])
    limit = int(settings()["max_chars"])
    if len(said) > limit:
        raise MyNotesError(words()["too_long"].format(count=len(said), limit=limit))
    return said


# ----------------------------------------------------------------------------- the file


def _day(value) -> bool:
    try:
        return isinstance(value, str) and len(value) == 10 and bool(date.fromisoformat(value))
    except ValueError:
        return False


def _parse(target: Path, person: str) -> tuple[list[dict], str]:
    """The notes of the file, oldest first, and why it cannot be read ("" when it can, or when there is none)."""
    try:
        raw = target.read_bytes()
    except FileNotFoundError:
        return [], ""
    except OSError as exc:
        return [], f"it cannot be opened: {exc.strerror or type(exc).__name__}"
    try:
        found = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return [], "it is not saved as UTF-8 text"
    except json.JSONDecodeError as exc:
        return [], "it is empty" if not raw.strip() else f"line {exc.lineno} is not what this page writes"
    if not isinstance(found, dict) or found.get("version") != VERSION or not isinstance(found.get("notes"), list):
        return [], "it is not a file of notes as this page writes it"
    if found.get("person") != person:
        return [], "it names another person"
    seen = set()
    for number, note in enumerate(found["notes"], start=1):
        if not isinstance(note, dict) or set(note) != set(KEYS) or not all(isinstance(note[key], str) for key in KEYS):
            return [], f"note {number} does not have the {len(KEYS)} values this page writes"
        if not NOTE_ID.fullmatch(note["id"]) or note["id"] in seen:
            return [], f"note {number} has an id this page did not write, or one written twice"
        seen.add(note["id"])
        if not note["company"] or not note["text"].strip():
            return [], f"note {number} has no company or no words"
        if not _day(note["written"]) or (note["edited"] and not _day(note["edited"])):
            return [], f"note {number} has a date that is not written as YYYY-MM-DD"
    return [dict(note) for note in found["notes"]], ""


def read(user: dict) -> list[dict]:
    """Every note of this person, oldest first. MyNotesFileError when their file cannot be read."""
    target = path(user)
    notes, why = _parse(target, str(user.get("id")))
    if why:
        # the file by its name in the data folder (my-notes/<id>.json), never the folder's whole path on this computer
        raise MyNotesFileError(words()["cannot_read"].format(file=f"{target.parent.name}/{target.name}", why=why))
    return notes


def problem(user: dict) -> str:
    """The sentence the box shows when this person's file cannot be read; "" when it can, or when there is none."""
    try:
        read(user)
    except MyNotesFileError as exc:
        return str(exc)
    return ""


def _write(user: dict, notes: list[dict]) -> None:
    from dashboard import disk
    from dashboard.write_back import _put  # whole or not at all

    target = path(user)
    body = {"what": WHAT, "version": VERSION, "person": str(user.get("id")), "notes": [{key: note[key] for key in KEYS} for note in notes]}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        _put(target, (json.dumps(body, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    except OSError as exc:
        raise MyNotesError(disk.said(exc, "your note was not saved", "save it again") or words()["not_saved"]) from exc


# ----------------------------------------------------------------------------- what the person does


def notes(user: dict, row: dict) -> list[dict]:
    """This person's notes on this company, newest first (the one added last is first). None for anyone else."""
    if not may_keep(user, row):
        return []
    return [note for note in reversed(read(user)) if note["company"] == row["account_id"]]


def _today() -> str:
    """The day a note carries: the list's last review date, the day every page shows and the day a note written back
    carries (write_back.window), so two notes written the same minute read the same day. The date on the computer
    only when the list cannot be read: the person's own note is kept all the same."""
    from calder_abm.db import connect
    from dashboard import book
    from dashboard.queries import reviews

    try:
        with book.reading():
            conn = connect(book.current_db())
            try:
                dates = reviews(conn)
            finally:
                conn.close()
    except Exception:  # noqa: BLE001 - no list, an older list, a list being replaced: the note is still dated
        dates = []
    return dates[-1] if dates else book.clock()


def _mine(user: dict, row: dict) -> None:
    if not may_keep(user, row):
        raise MyNotesError(words()["not_yours"])


def add(user: dict, row: dict, text: str) -> dict:
    _mine(user, row)
    said = clean(text)
    with _LOCK:
        kept = read(user)  # a file that cannot be read stops here: nothing is written over it
        limit = int(settings()["max_notes"])
        if sum(1 for note in kept if note["company"] == row["account_id"]) >= limit:
            raise MyNotesError(words()["too_many"].format(limit=limit))
        note = {"id": f"MN-{secrets.token_hex(6)}", "company": row["account_id"], "text": said, "written": _today(), "edited": "", "tidied": ""}
        _write(user, [*kept, note])
    return note


def _find(kept: list[dict], row: dict, note_id: str) -> dict:
    found = next((note for note in kept if note["id"] == note_id and note["company"] == row["account_id"]), None)
    if found is None:
        raise MyNotesError(words()["gone"])
    return found


def edit(user: dict, row: dict, note_id: str, text: str) -> dict:
    """Other words for one note. The words are then the person's own again, so a tidied note loses that mark."""
    _mine(user, row)
    said = clean(text)
    with _LOCK:
        kept = read(user)
        note = _find(kept, row, note_id)
        if said != note["text"]:
            note.update({"text": said, "edited": _today(), "tidied": ""})
            _write(user, kept)
    return note


def delete(user: dict, row: dict, note_id: str) -> None:
    _mine(user, row)
    with _LOCK:
        kept = read(user)
        note = _find(kept, row, note_id)
        _write(user, [item for item in kept if item is not note])


def stamp(shown: list[dict]) -> str:
    """One mark for a company's notes as they are now (their ids and words, in the order shown): a tidier version is
    used only on the notes it was written from."""
    import hashlib

    return hashlib.sha256(json.dumps([[note["id"], note["text"]] for note in shown], ensure_ascii=False).encode("utf-8")).hexdigest()


def replace(user: dict, row: dict, before: str, after: list[dict]) -> None:
    """Put a tidier version in place of this person's notes on this company (dashboard/tidy.py, use, after the
    person pressed "Use this"). before: the stamp of the notes the version was written from; when the notes are no
    longer those, nothing is changed and the sentence says so (MyNotesError).
    after: [{"text", "written", "tidied"}], the first to be shown first."""
    _mine(user, row)
    with _LOCK:
        kept = read(user)
        if stamp([note for note in reversed(kept) if note["company"] == row["account_id"]]) != before:
            raise MyNotesError(settings()["tidy"]["words"]["changed"])
        fresh = [
            {"id": f"MN-{secrets.token_hex(6)}", "company": row["account_id"], "text": clean(item["text"]), "written": item["written"], "edited": "", "tidied": item["tidied"]}
            for item in reversed(after)
        ]
        _write(user, [note for note in kept if note["company"] != row["account_id"]] + fresh)
