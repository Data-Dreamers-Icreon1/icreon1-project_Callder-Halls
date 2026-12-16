"""Write back after the call: a note a person types on a company's page.

The note is saved as one row of notes.csv in a data set of its own under supplied/ ("Notes written in the
dashboard"). It is never written into the demonstration files. From there it goes the way of every other
note: the same intake reads the file, the same phrase list reads the words, and the one account list is
built again by the same rules. A stage or a next step changes only if those rules say so.

This module decides nothing. It checks who may write, saves the row, asks for the build, and reports
what the rules answered before and after. Writing a note and taking one back each add a row to the record
of what was done (dashboard/record.py), which keeps the words after the note itself is off the list.

The demonstration ends on the last review date (config/scenario.yaml). A record dated later is stored
and never counted, so a note is dated on that day or earlier, back to the day after the review date
before it, and it counts as received on the day it is dated.
"""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.util import loads, long_date
from dashboard import access, book, open_data, record

# The columns of notes.csv, as the intake knows them (config/source_mappings.yaml).
FIELDS = ["note_id", "company_name", "person_name", "role", "occurred_at", "received_at", "body", "author", "opportunity_id"]
# A day as this page writes it. Another program can rewrite it (a spreadsheet saves 2026-11-16 as 11/16/2026), and
# the intake then refuses the note (AGENTS.md rule 20), so the note would leave the list at the next build.
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
# When the notes file cannot be read: what is not done, the file, and why. Nothing in the file is ever changed then.
CANNOT_READ = "{what}: the file {file} cannot be read ({why}). Nothing in it was changed. Put it right, or use Start again on Today."
# What the rules answer for a company. These are compared before and after a note.
COMPARED = [
    ("label", "Stage"),
    ("trend", "Trend"),
    ("confidence", "Confidence"),
    ("needs", "Needs"),  # what the company needs, in Today's word (Act, Push, Verify, Revive, Hold), as on every page
    ("priority_score", "Attention points"),
    ("title", "Next step"),
    ("who", "Who"),
]


class WriteBackError(Exception):
    """The note was not saved or not deleted. The message is safe to show."""


class NotesFileError(WriteBackError):
    """The notes file cannot be read as this page writes it. The message names the file and says why."""


def settings() -> dict:
    return load_all()["write_back"]


def label() -> str:
    return settings()["data_set"]["label"]


def outcomes() -> list[str]:
    """What the picker offers, in the order of config/write_back.yaml."""
    return [item["label"] for item in settings()["outcomes"]]


def root(runs_dir: Path | None = None) -> Path:
    """The folder of the data set that holds the notes written here. Always under supplied/."""
    return (runs_dir or open_data.runs_root()) / settings()["data_set"]["folder"]


def _file(runs_dir: Path | None = None) -> Path:
    return root(runs_dir) / "inbox" / "notes.csv"


def _rows_file(runs_dir: Path | None = None) -> Path:
    """The rows the intake accepted from the notes file: what the one list is built from (dashboard/book.py, _rows_for)."""
    return root(runs_dir) / "out" / "rows" / "notes.csv"


def read(runs_dir: Path | None = None, what: str = "The notes written here are not shown") -> list[dict]:
    """Every note written here, oldest first, as the rows of its file.

    A file another program saved is read when it can be: a byte-order mark (Excel's "CSV UTF-8") is harmless. A file
    that cannot be read as this page writes it raises NotesFileError, which names the file and says why: other
    headings, a line cut short or with more values, a date rewritten by a spreadsheet, another encoding, or notes that
    are on the list and no longer in the file (it was cut or emptied). Before, a company's page stopped on it
    (KeyError), or the next Save wrote the file again without what it could not read (AGENTS.md rule 10: say it, do
    not fix it silently). what: what is not done, the start of the sentence.
    """
    path = _file(runs_dir)
    rows, why = _parse(path, runs_dir)
    if why:
        raise NotesFileError(CANNOT_READ.format(what=what, file=path, why=why))
    return rows


def problem(runs_dir: Path | None = None) -> str:
    """The sentence a company's page shows when the notes file cannot be read; empty when it can, or when there is none."""
    try:
        read(runs_dir)
    except NotesFileError as exc:
        return str(exc)
    return ""


def _parse(path: Path, runs_dir: Path | None) -> tuple[list[dict], str]:
    """The rows of the notes file, and why it cannot be read ("" when it can)."""
    if not path.exists():
        return [], "it is missing" if _on_the_list(runs_dir) else ""
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            header = list(reader.fieldnames or [])
            if not header:
                return [], "it is empty"
            missing = [name for name in FIELDS if name not in header]
            if missing:
                return [], f"it has no column {', '.join(missing)}" if len(missing) <= 2 else "its headings are not the ones this page writes"
            extra = [name for name in header if name not in FIELDS]
            if extra:
                return [], f"it has columns this page does not write: {', '.join(extra)}"
            if len(header) != len(FIELDS):
                return [], "it has a column twice"
            rows = []
            for row in reader:
                if None in row or None in row.values():
                    return [], f"line {reader.line_num} does not have {len(FIELDS)} values"
                wrong = next((row[name] for name in ("occurred_at", "received_at") if not DAY.fullmatch(row[name] or "")), None)
                if wrong is not None:
                    return [], f"on line {reader.line_num} the date {wrong or '(none)'} is not written as YYYY-MM-DD"
                rows.append(dict(row))
    except UnicodeDecodeError:
        return [], "it is not saved as UTF-8 text"
    except csv.Error as exc:
        return [], f"line {reader.line_num}: {exc}"
    except OSError as exc:
        return [], f"it cannot be opened: {exc.strerror or type(exc).__name__}"
    lost = sorted(_on_the_list(runs_dir) - {row["note_id"] for row in rows})
    if lost:
        return [], f"{len(lost)} {'note' if len(lost) == 1 else 'notes'} on the list {'is' if len(lost) == 1 else 'are'} no longer in it"
    return rows, ""


def _on_the_list(runs_dir: Path | None) -> set[str]:
    """The ids of the notes the one list was last built from (the rows the intake accepted)."""
    try:
        with _rows_file(runs_dir).open(newline="", encoding="utf-8-sig") as handle:
            return {row.get("note_id") or "" for row in csv.DictReader(handle)} - {""}
    except (OSError, UnicodeDecodeError, csv.Error):
        return set()


def _put(path: Path, data: bytes) -> None:
    """Write a small file whole or not at all: into a new file beside it (a dot-name, which no reader opens), which then
    takes its place. A full disk or a stop part-way leaves the file as it was. Before, the notes file was emptied first
    and then written, so a disk that filled up cut the notes already in it (found November 26, 2026)."""
    temp = path.with_name(f".{path.name}.calder-new")
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    except BaseException:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _write(rows: list[dict], runs_dir: Path | None = None) -> None:
    path = _file(runs_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name, "") or "" for name in FIELDS})
    _put(path, text.getvalue().encode("utf-8"))
    name = root(runs_dir) / "label.txt"
    if open_data._read_text(name) != label():
        _put(name, label().encode("utf-8"))


def _keep(runs_dir: Path | None) -> dict[Path, bytes | None]:
    """The two small files a save or a delete changes that the list is built from: the notes file, and the rows the
    intake accepted from it. Kept in memory, so a save that fails puts both back as they were, with nothing built again
    (the list itself is replaced only when a new one is whole, so it is still the list from before)."""
    kept = {}
    for path in (_file(runs_dir), _rows_file(runs_dir)):
        try:
            kept[path] = path.read_bytes()
        except FileNotFoundError:
            kept[path] = None  # not there: a file a failed save made in its place is removed again
        except OSError:
            pass  # there but not readable: it is left alone, whatever happens
    return kept


def _put_back(kept: dict[Path, bytes | None]) -> None:
    for path, data in kept.items():
        try:
            if data is None:
                path.unlink(missing_ok=True)
            else:
                _put(path, data)
        except OSError:
            pass  # a folder that cannot be written: the first write failed too, so nothing was changed


def _not_done(exc: BaseException, done: str) -> str:
    """Why a save or a delete did not happen, in one sentence: a full disk and a folder that cannot be written say the
    cause and what to do (dashboard/disk.py); the other causes are said as before."""
    from dashboard import disk

    said = disk.said(exc, f"the note could not be {done}", f"{'save' if done == 'saved' else 'delete'} it again")
    if said:
        return said
    detail = str(exc) if isinstance(exc, (open_data.OpenDataError, book.BookError)) else f"{type(exc).__name__}: {exc}"
    if done == "saved":
        return f"The note could not be read into the list, so it was not kept. ({detail})"
    return f"The note could not be deleted. The list was left as it was. ({detail})"


def may_write(user: dict, row: dict, on: str | None = None) -> bool:
    """An account leader writes only on a company whose owner on the target list is them, or, while they cover for
    that owner on the review date on, the covered leader (config/roles.yaml, cover). The note keeps its author's name."""
    return access.can_write(user) and access.looks_after(user, row.get("owner"), on)


def window(dates: list[str], review: str) -> tuple[str, str] | None:
    """The first and the last day a note may carry, or None when notes cannot be written on this review date.

    Notes are written on the last review date only: that is the demonstration's "today".
    """
    if not dates or review != dates[-1]:
        return None
    first = (date.fromisoformat(dates[-2]) + timedelta(days=1)).isoformat() if len(dates) > 1 else review
    return first, review


def compose(text: str, outcome: str = "") -> str:
    """The note as it is saved: the person's own words on one line, then the outcome's sentence if one was
    picked and the words do not already say it."""
    body = " ".join("".join(ch for ch in (text or "") if ch.isprintable() or ch.isspace()).split())
    if outcome:
        sentence = next((item["sentence"] for item in settings()["outcomes"] if item["label"] == outcome), "")
        if not sentence:
            raise WriteBackError("That outcome is not one of the words the rules know.")
        if sentence.rstrip(".").lower() not in body.lower():
            if body and body[-1] not in ".!?":
                body += "."
            body = f"{body} {sentence}".strip()
    return body


def snapshot(conn, account_id: str, review: str) -> dict:
    """What the rules say about one company on one review date: the answers that are compared, the
    confidence checks that apply, and the questions still open. Read from the database, nothing added."""
    from dashboard import ui
    from dashboard.queries import pipeline_rows, statements

    row = next((item for item in pipeline_rows(conn, review) if item["account_id"] == account_id), None)
    if row is None:
        return {}
    said = statements(conn, account_id, review)
    from dashboard.views import monday

    shot = {name: row.get(name) for name, _words in COMPARED}
    # one word for one thing: Today's word, as the label on the page says it; the rules' own label is kept beside it
    shot["needs"], shot["attention"] = monday.need(row)["word"], row.get("attention")
    shot["checks"] = [ui.plain(item["text"]) for item in said if (item.get("rule_id") or "").startswith(("CONF-", "INS-"))]
    shot["questions"] = list(dict.fromkeys(ui.plain(item["text"]) for item in said if item["kind"] == "UNKNOWN"))
    return shot


def changes(before: dict, after: dict) -> list[dict]:
    """Each compared answer, as it was and as it is now. Nothing is left out because it stayed the same. What the
    company needs is said in Today's word; when that word stayed and only the rules' own label under it changed (two
    labels share the word Hold), the line names the rules' label, in the words of Background and proof."""
    words = settings()["result_words"]
    out = []
    for name, what in COMPARED:
        if name == "needs":
            what = words["needs"]
            if before.get("needs") == after.get("needs") and before.get("attention") != after.get("attention"):
                name, what = "attention", words["rules_label"]
        out.append({"what": what, "was": before.get(name), "now": after.get(name), "changed": before.get(name) != after.get(name)})
    return out


def _build(runs_dir: Path | None) -> None:
    """The same two steps as adding a file on Open data: the intake reads the folder with the AI off,
    then the one list is built again. No model is called: the list is never built live from here."""
    open_data.open_folder(_file(runs_dir).parent, ai=False)
    book.rebuild(runs_dir)


@book.busy_while("saving")
def save(conn, user: dict, row: dict, dates: list[str], review: str, text: str, day: str, outcome: str = "", runs_dir: Path | None = None) -> dict:
    """Save one note on the company in row, then have the rules read it. Returns what to show afterwards.

    conn is the list as it is now; the company's answers are read from it before anything is written.
    """
    if not may_write(user, row, review):
        raise WriteBackError("You can write a note only on a company you look after.")
    span = window(dates, review)
    if span is None:
        raise WriteBackError(f"Notes are written on the last review date, {long_date(dates[-1]) if dates else 'which is not set'}. Choose it in the sidebar first.")
    day = str(day or "")[:10]
    try:
        date.fromisoformat(day)
    except ValueError as exc:
        raise WriteBackError("Pick the date of the call.") from exc
    if not span[0] <= day <= span[1]:
        raise WriteBackError(
            f"The date has to be between {long_date(span[0])} and {long_date(span[1])}. "
            f"This demonstration ends on {long_date(span[1])}, and a later note would be stored but never counted."
        )
    body = compose(text, outcome)
    if not body:
        raise WriteBackError("Type what happened, or pick an outcome.")
    limit = int(settings().get("max_chars") or 1200)
    if len(body) > limit:
        raise WriteBackError(f"The note is {len(body)} characters long. Keep it under {limit}.")
    rows = read(runs_dir, what="The note was not saved")
    author = user.get("name") or ""
    if any(item.get("company_name") == row["account_name"] and item.get("occurred_at") == day and item.get("body") == body and item.get("author") == author for item in rows):
        # a second press, a refresh or a second tab: the same note is not stored twice (browser test, November 26, 2026)
        raise WriteBackError("This note is already saved on this company for that day, so it was not saved a second time.")
    taken = {item["note_id"] for item in rows}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    note_id = f"{settings()['note_id_prefix']}-{stamp}"
    extra = 2
    while note_id in taken:
        note_id = f"{settings()['note_id_prefix']}-{stamp}-{extra}"
        extra += 1
    before = snapshot(conn, row["account_id"], review)
    new = {
        "note_id": note_id,
        "company_name": row["account_name"],
        "person_name": "",
        "role": "",
        "occurred_at": day,
        "received_at": day,
        "body": body,
        "author": author,
        "opportunity_id": "",
    }
    folder = root(runs_dir)
    existed = folder.is_dir()
    kept = _keep(runs_dir)
    try:
        _write(rows + [new], runs_dir)
        _build(runs_dir)
    except Exception as exc:
        # Whatever stopped it, the note is taken back. The list was not replaced (a new list replaces it only when it
        # is whole), so putting back the notes' own small files is enough: nothing is built again. Before, a full disk
        # here raised the system's error past this point, and the note stayed in the file but not on the list.
        if existed:
            _put_back(kept)
        else:
            shutil.rmtree(folder, ignore_errors=True)  # made by this save: nothing of it is on the list
        raise WriteBackError(_not_done(exc, "saved")) from exc
    _record(user, record.WROTE_NOTE, row["account_id"], row["account_name"], review, before, runs_dir,
            f"Words typed: {record.quoted(text)}; outcome picked: {outcome or 'none'}; day of the call: {day}; saved as note {note_id}: {record.quoted(body)}")
    return {"kind": "saved", "account_id": row["account_id"], "note_id": note_id, "day": day, "body": body, "review": review, "before": before}


NOT_AMONG = "That note is not among the notes written here."


@book.busy_while("deleting")
def delete(conn, user: dict, note_id: str, review: str, runs_dir: Path | None = None) -> dict:
    """Take one note back, then build the list again without it. Only the person who wrote it may."""
    rows = read(runs_dir, what="The note was not deleted")
    mine = next((item for item in rows if item["note_id"] == note_id), None)
    found = conn.execute("SELECT account_id, owner FROM accounts WHERE account_name = ?", (mine["company_name"],)).fetchone() if mine else None
    # A note on a company this person may not open (another leader's) is answered exactly as an id nobody has:
    # the other sentence would say that a note with this id exists (an id is the second it was saved).
    if mine is None or not access.may_open(user, {"owner": found["owner"] if found else None}, review):
        raise WriteBackError(NOT_AMONG)
    if not access.can_write(user) or (mine.get("author") or "") != (user.get("name") or ""):
        raise WriteBackError("Only the person who wrote a note can delete it.")
    account_id = found[0] if found else ""
    before = snapshot(conn, account_id, review) if account_id else {}
    left = [item for item in rows if item["note_id"] != note_id]
    folder = root(runs_dir)
    kept = _keep(runs_dir)
    aside = None
    try:
        if left:
            _write(left, runs_dir)
            _build(runs_dir)
        else:
            # The last note: its data set goes. It is moved aside first (a dot-name, which open_data.list_runs skips),
            # because a rename needs no room on the disk: a build that fails then puts it back exactly as it was.
            aside = folder.with_name(f".{folder.name}.calder-deleting")
            shutil.rmtree(aside, ignore_errors=True)
            os.replace(folder, aside)
            book.rebuild(runs_dir)
            shutil.rmtree(aside, ignore_errors=True)
    except Exception as exc:
        if aside is not None and aside.is_dir() and not folder.exists():
            try:
                os.replace(aside, folder)
            except OSError:
                pass
        elif left:
            _put_back(kept)
        raise WriteBackError(_not_done(exc, "deleted")) from exc
    _record(user, record.TOOK_NOTE_BACK, account_id, mine["company_name"], review, before, runs_dir,
            f"Note {note_id}, written for {mine['occurred_at']}: {record.quoted(mine['body'])}; it is off the list, and this row and the row of when it was written stay")
    return {"kind": "deleted", "account_id": account_id, "note_id": note_id, "day": mine["occurred_at"], "body": mine["body"], "review": review, "before": before}


def _record(user: dict, action: str, account_id: str, name: str, review: str, before: dict, runs_dir: Path | None, details: str) -> None:
    """One row in the record of what was done (dashboard/record.py): the words, and each compared answer before
    and after, read from the list that was just built again. It is written after the rules have answered and
    changes nothing they said."""
    changed = ""
    try:
        if before and account_id:
            fresh = connect(book.current_db(runs_dir))
            try:
                changed = record.change_lines(changes(before, snapshot(fresh, account_id, review)))
            finally:
                fresh.close()
    except Exception:  # noqa: BLE001  (the note is saved; the row is written without the comparison)
        changed = ""
    record.add(user, action, {"id": account_id, "name": name}, review, details, changed)


def notes_on(conn, account_id: str, review: str, runs_dir: Path | None = None) -> list[dict]:
    """The notes written here about one company that had been written by the review date, oldest first,
    each with what the phrase list read in it. Read from the list's own database, so it is what the rules saw.
    Empty when the notes file cannot be read: the page says why instead (problem), and everything else on it works."""
    try:
        written = {item["note_id"]: item for item in read(runs_dir)}
    except NotesFileError:
        return []
    if not written:
        return []
    model = load_all()["signal_by_id"]
    out = []
    for row in conn.execute(
        """
        SELECT r.record_id, substr(r.occurred_at, 1, 10) AS day, r.attributes_json
        FROM records r
        JOIN identity_matches m ON m.record_id = r.record_id
        WHERE r.record_type = 'note' AND m.account_id = ?
          AND substr(r.occurred_at, 1, 10) <= ? AND substr(COALESCE(r.received_at, r.occurred_at), 1, 10) <= ?
        ORDER BY r.occurred_at, r.record_id
        """,
        (account_id, review, review),
    ):
        attrs = loads(row["attributes_json"]) or {}
        note_id = attrs.get("source_id") or ""
        if note_id not in written:
            continue
        read_as = []
        for finding in conn.execute("SELECT category, signal_type, sentence FROM notes_findings WHERE record_id = ? ORDER BY finding_id", (row["record_id"],)):
            read_as.append({
                "category": finding["category"],
                "sentence": finding["sentence"] or "",
                "step": (model.get(finding["signal_type"]) or {}).get("label") or "",
            })
        out.append({
            "note_id": note_id,
            "record_id": row["record_id"],
            "day": row["day"],
            "author": attrs.get("detail") or written[note_id].get("author") or "",
            "body": attrs.get("note_body") or "",
            "read_as": read_as,
        })
    return out


def reading_lines(note: dict) -> list[str]:
    """What the readers did with a note, in plain words: one line for each sentence they stopped at."""
    nothing = "The rules found no step they know in this note. It is kept on the record; the rules count only the words they know."
    lines = []
    for item in note.get("read_as") or []:
        quote = f"“{item['sentence']}”"
        kind = item["category"]
        if kind == "matched":
            lines.append(f"{quote} was read as a step the rules know: {item['step'].lower() or 'a known step'}.")
        elif kind == "ai_matched":
            lines.append(f"{quote} was read by AI as a step the rules know: {item['step'].lower() or 'a known step'}. It needs review.")
        elif kind in ("hedged", "ai_hedged"):
            lines.append(f"{quote} names a step but doubts it, so it was not counted.")
        elif kind in ("denied", "ai_negated"):
            lines.append(f"{quote} names a step but says it has not happened, so it was not counted.")
        elif kind == "conditional":
            lines.append(f"{quote} ties a step to a condition, so it was not counted.")
        # "unmatched", and the AI reader's own bookkeeping (no saved answer, an answer that failed its check), say nothing here
    return list(dict.fromkeys(lines)) or [nothing]
