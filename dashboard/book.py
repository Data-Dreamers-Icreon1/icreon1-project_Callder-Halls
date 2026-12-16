"""One account list: the demonstration list plus every data set added on the Open data page.

The dashboard shows one list. With no files added it is the demonstration database. Once files are added,
the demonstration files are copied, the rows of every added data set are put after them, and the whole
list is built once with the same rules into supplied/_book/out. The demonstration folder and the
demonstration database are never changed, so the answer key still checks the demonstration alone.

How added rows are merged, each step written down in the report and the manifest:
- A company on an added target list that is already on the list (the same name after the usual name
  normalisation, or the same web domain) is not added twice. Its records join the company already there,
  under that company's name. Its profile fields stay as they are on the list.
- A row that is already in the files with the same values is not added twice (a re-uploaded export).
- An id already used by a different record (account, deal, activity, proposal or note) gets a suffix,
  "-F1" for the first data set added, and the change is logged in data_quality_issues as SUPPLIED_ID_RENAMED.
- Deleting a data set removes its files and builds the list again without it.

The list's "today" follows the data (config/today.yaml). The demonstration ends on its own last review date.
When added records are dated later, each day on which one starts to count becomes a review date of the list,
and the last one is the day of the newest record that was added, never later than the date on this computer.
Every page is then built as of that day, and the days before it stay on the list. The manifest says so under
"today", and a record dated later still is stored and not counted.
"""

from __future__ import annotations

import csv
import functools
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from calder_abm.config_loader import load_all
from calder_abm.paths import data_root
from calder_abm.util import norm_name

BOOK_NAME = "_book"
ID_COLUMNS = {"crm_activities.csv": "activity_id", "proposals.csv": "proposal_id", "notes.csv": "note_id"}
TARGETS = "target_accounts.csv"
OPPS = "crm_opportunities.csv"
TASKS = "crm_tasks.csv"  # the firm's own tasks: no rule reads them, so they move no review date and are no new record
AI_MARK = "read_with_ai.txt"
PAGE_NAME = "Calder-Hollis-Partner-View.html"
PAGE_MARK = ".partner-page-for"  # beside the list's offline page: which build of the list it was written from
PAGE_AI = ".partner-page-ai"  # beside the list: the page's AI line as the build said it (it depends on CALDER_AI then)
_PAGE_LOCK = threading.Lock()  # one writer of the offline page at a time in this program


class BookError(Exception):
    """The list could not be built. The message is safe to show."""


# ----------------------------------------------------------------------------- what is being built (GET /api/busy)

# What the list is being built for and the step the build is on, while a change runs. It is read without the list's
# lock (busy), so a page that waits can say what is happening. A step is set when the build reaches it, never before:
# the count is never ahead of the work. "what" is empty when nothing is being built. The words are config/today.yaml.
BUILDING: dict = {"what": "", "since": "", "step": "", "steps": [0, 0], "dates": [0, 0]}
STEPS = ("reading", "matching", "rules", "placing")
_BUSY_LOCK = threading.Lock()  # a short lock of its own, never the list's
_BUSY: dict = {"owner": None, "started": 0.0, "placed": False}


class _Swap:
    """The list in place is read whole. Pages that read it share this; putting a new list in place (its database, its
    manifest, its report, together) takes it alone, for the moment of the swap, so no page reads while the files are
    replaced one by one, and no file is replaced while a page has it open (which Windows would refuse). A page waits
    at most for that moment; the swap waits for the pages reading, and new pages wait behind it."""

    def __init__(self) -> None:
        self._cond = threading.Condition(threading.Lock())
        self._readers = 0
        self._writing = False
        self._waiting = 0

    @contextmanager
    def reading(self):
        with self._cond:
            while self._writing or self._waiting:
                self._cond.wait()
            self._readers += 1
        try:
            yield
        finally:
            with self._cond:
                self._readers -= 1
                if not self._readers:
                    self._cond.notify_all()

    @contextmanager
    def swapping(self):
        with self._cond:
            self._waiting += 1
            try:
                while self._writing or self._readers:
                    self._cond.wait()
            finally:
                self._waiting -= 1
            self._writing = True
        try:
            yield
        finally:
            with self._cond:
                self._writing = False
                self._cond.notify_all()


SWAP = _Swap()


@contextmanager
def reading(shared: bool = True):
    """While the block runs, the list in place is not replaced: open its database and read its manifest inside it.
    shared=False for the change that is building the list itself (it puts the new list in place: it must not wait for
    itself)."""
    if not shared:
        yield
        return
    with SWAP.reading():
        yield


def newer_line() -> str:
    """Said on a page that was answered while a change builds the list, from the list as it was: empty when no change
    is under way, or when its new list is already in place."""
    with _BUSY_LOCK:
        waiting = bool(BUILDING["what"]) and not _BUSY["placed"]
    return str(_busy_words().get("newer") or "") if waiting else ""


def _busy_words() -> dict:
    return load_all()["today"].get("busy") or {}


@contextmanager
def building(key: str, name: str = ""):
    """While the block runs, BUILDING says what is being built (busy.what in config/today.yaml) and starts at its first
    step, "Reading the files". Only the outermost block of a thread sets it: saving a note builds the list inside, and
    the page still says "Saving your note". It is cleared when the block ends, whether the change worked or not."""
    me = threading.get_ident()
    with _BUSY_LOCK:
        mine = _BUSY["owner"] is None
        if mine:
            words = _busy_words()
            what = str((words.get("what") or {}).get(key) or key).replace("{name}", name).strip()
            _BUSY.update(owner=me, started=time.monotonic(), placed=False)
            BUILDING.update(
                what=what,
                since=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                step=str((words.get("steps") or {}).get(STEPS[0]) or ""),
                steps=[1, len(STEPS)],
                dates=[0, 0],
            )
    try:
        yield
    finally:
        if mine:
            with _BUSY_LOCK:
                BUILDING.update(what="", since="", step="", steps=[0, 0], dates=[0, 0])
                _BUSY.update(owner=None, started=0.0, placed=False)


def _placed() -> None:
    """The new list is in place (called inside the swap): a page read from now on is the new list, not an older one."""
    with _BUSY_LOCK:
        if _BUSY["owner"] == threading.get_ident():
            _BUSY["placed"] = True


def _stage(stage: str, done: int = 0, total: int = 0) -> None:
    """The build has reached this stage (one of STEPS); for "rules", done of total review dates are finished. Called at
    the stage boundaries of the build (pipeline._build, rebuild). A thread that does not own BUILDING changes nothing."""
    with _BUSY_LOCK:
        if _BUSY["owner"] != threading.get_ident():
            return
        BUILDING.update(
            step=str((_busy_words().get("steps") or {}).get(stage) or ""),
            steps=[STEPS.index(stage) + 1, len(STEPS)],
            dates=[done, total] if stage == "rules" else [0, 0],
        )


def busy_while(key: str, name_of=None):
    """A change that builds the list: BUILDING says busy.what[key] while it runs. name_of(*args, **kwargs) gives the
    name in the words ("Adding {name}")."""

    def wrap(change):
        @functools.wraps(change)
        def run(*args, **kwargs):
            with building(key, name_of(*args, **kwargs) if name_of else ""):
                return change(*args, **kwargs)

        return run

    return wrap


def busy() -> dict:
    """What GET /api/busy answers, read without the list's lock: whether the list is being built, for what, since when,
    the step it is on (n of m, and the review date the rules are on), and the finished words a waiting page shows
    (rule 31). The line is given only after show_after seconds and the seconds only after count_after, so a short wait
    shows neither; a sentence for a long wait comes after slow_after and very_slow_after seconds."""
    with _BUSY_LOCK:
        state, started = {key: (list(value) if isinstance(value, list) else value) for key, value in BUILDING.items()}, _BUSY["started"]
    if not state["what"]:
        return {"busy": False}
    words = _busy_words()
    seconds = max(0, int(time.monotonic() - started))
    n, of = state["steps"]
    done, dates = state["dates"]
    on_date = min(done + 1, dates) if dates else 0
    line = str(words.get("line") or "{step}").format(n=n, of=of, step=state["step"])
    if dates:
        line += " (" + str(words.get("dates") or "{n} of {of}").format(n=on_date, of=dates) + ")"
    later = ""
    if seconds >= int(words.get("very_slow_after") or 40):
        later = str(words.get("very_slow") or "")
    elif seconds >= int(words.get("slow_after") or 15):
        later = str(words.get("slow") or "")
    return {
        "busy": True,
        "what": state["what"],
        "since": state["since"],
        "seconds": seconds,
        "step": state["step"],
        "steps": {"n": n, "of": of},
        "dates": {"n": on_date, "of": dates} if dates else None,
        "line": line if seconds >= int(words.get("show_after") or 0) else "",
        "seconds_line": str(words.get("seconds") or "{n}").format(n=seconds) if seconds >= int(words.get("count_after") or 0) else "",
        "later": later,
    }


def _runs_dir(runs_dir: Path | None) -> Path:
    if runs_dir is not None:
        return Path(runs_dir)
    from dashboard.open_data import runs_root

    return runs_root()


WORK = ".calder-book-"  # the hidden folder a build of the list works in, named with its program's number


def clear_left_work(runs_dir: Path | None = None) -> int:
    """Remove the hidden work folders a build left behind when its program was killed part-way (found by the launch
    tester on November 28, 2026: 1 to 16 MB each, kept until Start again). Called when the service starts. A folder
    is removed only when the program that made it is gone, so a build that another program is doing now is never
    touched; one with no number in its name (made by a copy from before this) only when it is an hour old. The list
    in place is never in such a folder. It never raises, and says how many it removed."""
    removed = 0
    try:
        root = book_dir(runs_dir)
        left = sorted(path for path in root.glob(f"{WORK}*") if path.is_dir() and not path.is_symlink()) if root.is_dir() else []
    except Exception:  # noqa: BLE001  (a tidy-up must never stop a start)
        return 0
    for path in left:
        try:
            number = path.name[len(WORK):].split("-", 1)[0]
            if number.isdigit():
                if int(number) == os.getpid() or _program_runs(int(number)):
                    continue
            elif time.time() - path.stat().st_mtime < 3600:
                continue
            shutil.rmtree(path)
            removed += 1
        except OSError:
            continue
    return removed


def _program_runs(number: int) -> bool:
    """Is a program with this number running on this computer? In doubt, yes."""
    if os.name == "nt":  # there, asking this way would end the program
        return True
    try:
        os.kill(number, 0)
    except ProcessLookupError:
        return False
    except Exception:  # noqa: BLE001  (not allowed to ask, or a system that cannot say)
        return True
    return True


def book_dir(runs_dir: Path | None = None) -> Path:
    return _runs_dir(runs_dir) / BOOK_NAME


def demo_db() -> Path:
    return data_root() / "calder_abm.db"


def book_db(runs_dir: Path | None = None) -> Path:
    return book_dir(runs_dir) / "out" / "calder_abm.db"


def manifest(runs_dir: Path | None = None) -> dict:
    path = book_dir(runs_dir) / "out" / "manifest.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def current_db(runs_dir: Path | None = None) -> Path:
    """The database every page reads: the one list when files were added, else the demonstration."""
    db = book_db(runs_dir)
    if db.exists() and manifest(runs_dir).get("sets"):
        return db
    return demo_db()


def page_path(runs_dir: Path | None = None) -> Path:
    """The offline partner page for the list that is showing (the export).

    The demonstration's page is the one its build wrote. The one list's page is written here, the first time it is
    asked for after a build, and kept until the next build. Only management and the data admin may download it
    (AGENTS.md rule 13) and no page reads it, yet every added file and every saved note used to wait for it: 7 to 9 MB,
    a tenth of each build (measured November 27, 2026). It is the same page, byte for byte, as the build wrote.
    When it cannot be written, the path returned is of a file that is not there, so the page of an older list is
    never offered as this one's."""
    if current_db(runs_dir) == book_db(runs_dir):
        return _list_page(runs_dir)
    from calder_abm.paths import partner_html_path

    return partner_html_path()


def _list_mark(db: Path) -> str:
    """What tells one build of the list from the next: the time, the size and the number of its file."""
    info = db.stat()
    return f"{info.st_mtime_ns} {info.st_size} {info.st_ino}"


def _list_page(runs_dir: Path | None) -> Path:
    out = book_dir(runs_dir) / "out"
    page, mark_file, db = out / PAGE_NAME, out / PAGE_MARK, out / "calder_abm.db"
    not_there = out / (PAGE_NAME + ".not-written")  # never made: what is returned when the page cannot be written
    with _PAGE_LOCK:
        try:
            # read before the list is: a list replaced while the page is written leaves a mark that is old, never new
            mark = _list_mark(db)
        except OSError:
            return not_there
        try:
            if page.exists() and mark_file.read_text(encoding="utf-8") == mark:
                return page
        except OSError:
            pass
        try:
            from calder_abm.partner_view import write_partner_view

            try:  # the AI line as the build said it; a list with none kept says it from the switch as it is now
                label = (out / PAGE_AI).read_text(encoding="utf-8")
            except OSError:
                label = None
            with tempfile.TemporaryDirectory(prefix=".calder-page-", dir=out) as temp:
                fresh, note = Path(temp) / PAGE_NAME, Path(temp) / PAGE_MARK
                write_partner_view(db, fresh, label)
                note.write_text(mark, encoding="utf-8")
                mark_file.unlink(missing_ok=True)  # between the two replaces the page carries no mark: it is not offered
                os.replace(fresh, page)
                os.replace(note, mark_file)
        except Exception as exc:  # the list itself is whole; only this download is not offered
            print(f"The offline partner page could not be written, so it is not offered for download. ({type(exc).__name__}: {exc})")
            return not_there
    return page


def _drop_list_page(runs_dir: Path | None) -> None:
    """A new list is in place: the page written from the list before it is removed, so that no page of an older
    list lies beside this one. The next person who may download it has it written again (page_path)."""
    out = book_dir(runs_dir) / "out"
    with _PAGE_LOCK:
        for path in (out / PAGE_MARK, out / PAGE_NAME):  # the mark first: a page without its mark is never offered
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass


def read_with_ai(runs_dir: Path | None = None) -> bool:
    return (book_dir(runs_dir) / AI_MARK).exists()


def _default_mode(runs_dir: Path | None) -> str:
    """Saved mode when the list was read with AI once, or when the demonstration was built with saved answers."""
    if read_with_ai(runs_dir):
        return "saved"
    try:
        conn = sqlite3.connect(demo_db())
        try:
            drafts = conn.execute("SELECT COUNT(*) FROM ai_drafts").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error:
        drafts = 0
    return "saved" if drafts else "off"


# ----------------------------------------------------------------------------- today follows the data


def clock() -> str:
    """The date on this computer, as YYYY-MM-DD. CALDER_TODAY replaces it (the tests set it)."""
    fixed = (os.environ.get("CALDER_TODAY") or "").strip()
    if fixed:
        return _day(fixed, "CALDER_TODAY")
    return datetime.now().astimezone().date().isoformat()  # the local date, as the person at this computer reads it


def _day(text: str, where: str) -> str:
    """A date written in a setting, as YYYY-MM-DD; a date that cannot be read is said in one sentence that names the
    setting (found November 26, 2026: "2026-12-41" stopped every page with no word of why)."""
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise BookError(f"The date {text!r} in {where} cannot be read. Write it as YYYY-MM-DD, for example 2026-12-14, and start again.") from None


def latest_day(cfg: dict | None = None) -> str:
    """The latest day a record may carry and still be counted: the date on this computer, or the later
    day written as accept_until in config/today.yaml. CALDER_ACCEPT_UNTIL replaces that setting (the tests
    set it empty, so the date on the computer is the only limit)."""
    conf = (cfg or load_all())["today"]
    until = os.environ.get("CALDER_ACCEPT_UNTIL")
    until = str(conf.get("accept_until") or "").strip() if until is None else until.strip()
    where = "CALDER_ACCEPT_UNTIL" if os.environ.get("CALDER_ACCEPT_UNTIL") is not None else "accept_until in config/today.yaml"
    return max(clock(), _day(until, where)) if until else clock()


def count_day(occurred_at: str, received_at: str = "") -> str:
    """The first day a record counts: it has happened and it has arrived. Empty when it has no readable date."""
    happened = (occurred_at or "")[:10]
    arrived = (received_at or "")[:10] or happened
    try:
        date.fromisoformat(happened)
        date.fromisoformat(arrived)
    except ValueError:
        return ""
    return max(happened, arrived)


def base_dates(cfg: dict) -> list[str]:
    """The review dates a list starts from: the demonstration's, or none in a folder of a person's own data."""
    from dashboard import folders

    return [] if folders.own() else list(cfg["scenario"]["review_dates"])


def review_dates(base: list[str], days: list[str], cfg: dict | None = None) -> tuple[list[str], dict]:
    """The review dates to build the list for, and what to say about them.

    base: the demonstration's review dates. days: the first day each added record counts.
    The dates are the demonstration's, plus every one of those days that is later than the demonstration's
    last date and not later than latest_day() (the newest days_kept of them). The last one is the day of
    the newest added record. Nothing here reads a rule or a company.
    """
    cfg = cfg or load_all()
    cap = latest_day(cfg)
    if not base:
        # a folder of a person's own data (dashboard/folders.py): there is no demonstration to start from, so the
        # review dates are the folder's own, the newest days_kept days on which a record of its files starts to
        # count, never later than the date on the computer; with no dated record yet, the date on the computer.
        # Nothing "moved": the folder has no date before its files.
        within = sorted({day for day in days if day <= cap})
        dates = within[-max(1, int(cfg["today"].get("days_kept") or 7)):] or [clock()]
        return dates, {
            "demo_last": dates[-1],
            "last": dates[-1],
            "moved": False,
            "latest_day": cap,
            "held": sum(1 for day in days if day > dates[-1]),
            "next_held": min((day for day in days if day > dates[-1]), default=""),
            "added": [],
        }
    last = base[-1]
    follow = bool(cfg["today"].get("follow_added_files", True))
    within = sorted({day for day in days if last < day <= cap}) if follow else []
    dates = list(base) + within[-max(1, int(cfg["today"].get("days_kept") or 7)):]
    return dates, {
        "demo_last": last,
        "last": dates[-1],
        "moved": dates[-1] != last,
        "latest_day": cap,
        "held": sum(1 for day in days if day > dates[-1]),
        "next_held": min((day for day in days if day > dates[-1]), default=""),
        "added": dates[len(base):],  # the review dates the added records brought, oldest first
    }


def moved_line(info: dict, newest_add: bool = False) -> str:
    """The sentence every page shows when the review date is later than the demonstration's. Empty otherwise.

    newest_add: as Today says it, for the newest add alone. The date named first is the review date before that add
    (not the demonstration's: Week 5 moved it from December 7, not from November 11), and nothing is said when
    that add left the date where it was (found by the final check, November 28, 2026)."""
    from calder_abm.util import long_date

    today = (info or {}).get("today") or {}
    if not today.get("moved"):
        return ""
    old, new = today["demo_last"], today["last"]
    if newest_add and today.get("since"):  # a list built before November 29, 2026 has no "since": said as it was
        old = today["since"]
        if old == new:
            return ""
    first = long_date(old) if old[:4] != new[:4] else long_date(old).rsplit(",", 1)[0]
    return f"Review date moved from {first} to {long_date(new)} because of the records added."


def newest_add_dates(today: dict, before: dict) -> dict:
    """What the newest add did to the review dates. today: the dates with every added set; before: the dates with
    every set but the newest. since: the last review date before it; made: the review dates it made; dropped: the
    dates it pushed out (only the newest days_kept are kept)."""
    return {
        "since": before["last"],
        "made": sorted(set(today["added"]) - set(before["added"])),
        "dropped": sorted(set(before["added"]) - set(today["added"])),
    }


def dates_line(info: dict) -> str:
    """What the newest add did to the review dates, beyond moving the last one (asked after Daniel's week, November
    28, 2026: four dates appeared without a word, and one went). Said whenever the add made a review date that
    moved_line does not name, and whenever a date was dropped. Empty for an add that only moved the last date (a
    weekly data package) or made none."""
    from calder_abm.util import long_date
    from dashboard.views.words import name_list

    today = (info or {}).get("today") or {}
    made, dropped = list(today.get("made") or []), list(today.get("dropped") or [])
    cfg = load_all()["today"]
    words, kept = cfg.get("added_words") or {}, int(cfg.get("days_kept") or 7)

    def days(found: list[str]) -> str:
        return name_list([long_date(day).rsplit(",", 1)[0] for day in found], limit=len(found))

    out = []
    if made and made != [today.get("last")]:
        out.append(str(words.get("dates_added") or "").format(dates=days(made), kept=kept))
    if dropped:
        one = len(dropped) == 1
        out.append(str(words.get("dates_dropped") or "").format(dates=days(dropped), date_dates="date" if one else "dates", is_are="is" if one else "are", kept=kept))
    return " ".join(line for line in out if line)


def held_line(info: dict) -> str:
    """What is said about added records dated after the review date. Empty when there are none."""
    from calder_abm.util import long_date

    today = (info or {}).get("today") or {}
    n = today.get("held") or 0
    if not n:
        return ""
    return (
        f"{n} added {'record is' if n == 1 else 'records are'} dated after {long_date(today['last'])}, the review date. "
        f"{'It is' if n == 1 else 'They are'} stored and not counted: the review date never moves past the date on this computer."
    )


# ----------------------------------------------------------------------------- reading the files


def _read(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), [dict(row) for row in reader]


def _write(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") or "" for name in header})


def _val(row: dict, name: str) -> str:
    return str(row.get(name) or "").strip()


def _domain(value: str) -> str:
    text = (value or "").strip().lower()
    for prefix in ("https://", "http://"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    if text.startswith("www."):
        text = text[4:]
    return text.split("/")[0]


def _rows_for(run: dict) -> dict[str, list[dict]]:
    """The accepted rows of one added data set, by kind. A set opened before rows were kept is read again."""
    rows_dir = Path(run["root"]) / "out" / "rows"
    if not rows_dir.is_dir() or not any(rows_dir.glob("*.csv")):
        inbox = Path(run["root"]) / "inbox"
        if not inbox.is_dir():
            return {}
        from calder_abm.intake import IntakeError
        from calder_abm.intake import run as run_intake

        previous = os.environ.get("CALDER_AI")
        os.environ["CALDER_AI"] = "off"
        try:
            with tempfile.TemporaryDirectory(prefix=".calder-rows-", dir=Path(run["root"])) as temp:
                try:
                    run_intake(inbox, Path(temp) / "out", keep_rows=True)
                except IntakeError:
                    return {}
                rows_dir.mkdir(parents=True, exist_ok=True)
                for path in (Path(temp) / "out" / "rows").glob("*.csv"):
                    shutil.copy2(path, rows_dir / path.name)
        finally:
            if previous is None:
                os.environ.pop("CALDER_AI", None)
            else:
                os.environ["CALDER_AI"] = previous
    out = {}
    for path in sorted(rows_dir.glob("*.csv")):
        _header, rows = _read(path)
        out[path.name] = rows
    return out


# ----------------------------------------------------------------------------- merging


def merge(demo_source: Path, sets: list[dict], dest: Path) -> dict:
    """Write the demonstration files plus every set's rows to dest. Returns what happened, set by set.

    sets: [{"stamp", "label", "rows": {kind: [row, ...]}}], oldest first.
    """
    dest.mkdir(parents=True, exist_ok=True)
    cfg = load_all()
    mapping = cfg["source_mappings"]["files"]
    files: dict[str, dict] = {}
    for path in sorted(demo_source.glob("*.csv")):
        header, rows = _read(path)
        files[path.name] = {"header": header, "rows": rows}
    for kind in {kind for item in sets for kind in item["rows"]}:
        if kind not in files:
            files[kind] = {"header": list(mapping[kind]["columns"]), "rows": []}
        # a column the demonstration's file does not have, and an added row fills (date_basis): it is kept
        for column in mapping[kind]["columns"]:
            if column not in files[kind]["header"] and any(_val(row, column) for item in sets for row in item["rows"].get(kind, [])):
                files[kind]["header"].append(column)

    by_name: dict[str, str] = {}
    by_domain: dict[str, str] = {}
    account_ids: set[str] = set()
    for row in files.get(TARGETS, {}).get("rows", []):
        name = _val(row, "company_name")
        if not name:
            continue
        if norm_name(name):  # a name with no letter a to z or digit is never a key: it would join every other such name
            by_name.setdefault(norm_name(name), name)
        if _domain(_val(row, "website_domain")):
            by_domain.setdefault(_domain(_val(row, "website_domain")), name)
        if _val(row, "account_id"):
            account_ids.add(_val(row, "account_id"))
    opp_owner: dict[str, str] = {}
    for row in files.get(OPPS, {}).get("rows", []):
        if _val(row, "opportunity_id"):
            opp_owner.setdefault(_val(row, "opportunity_id"), norm_name(_val(row, "company_name")))
    used_ids = {kind: {_val(row, col) for row in files.get(kind, {}).get("rows", []) if _val(row, col)} for kind, col in ID_COLUMNS.items()}
    keys: dict[str, set] = {}

    def key_of(kind: str, row: dict) -> tuple:
        columns = [name for name in mapping[kind]["columns"] if name in files[kind]["header"]]
        return tuple(_val(row, name) for name in columns)

    def seen(kind: str) -> set:
        if kind not in keys:
            keys[kind] = {key_of(kind, row) for row in files[kind]["rows"]}
        return keys[kind]

    def day_of(kind: str, row: dict, logical: str) -> str:
        """The day in the column that holds this date for this kind of file."""
        for source, name in mapping[kind]["columns"].items():
            if name == logical:
                return _val(row, source)[:10]
        return ""

    def fresh(value: str, taken: set[str], index: int) -> str:
        candidate = f"{value}-F{index}"
        extra = 2
        while candidate in taken:
            candidate = f"{value}-F{index}-{extra}"
            extra += 1
        return candidate

    added_keys: set[str] = set()  # companies that came from added files, across every set so far
    # A CRM's company file (files linked by ID) is not the firm's target list: a company in it that is not on the
    # list is not added under the default setting, and the rows that name it are left out, said and logged.
    keep_out = ((cfg["source_mappings"].get("intake") or {}).get("links") or {}).get("company_not_on_list", "left_out") == "left_out"
    # In a folder of a person's own data there is no list before the files: the files' company file is the list, and
    # a company whose file names no owner is the person's who started the folder (dashboard/folders.py).
    from dashboard import folders

    keep_out = keep_out and not folders.own()
    no_owner_to = folders.owner_when_none()
    results = []
    for index, item in enumerate(sets, start=1):
        added = skipped = owner_filled = 0
        new_companies: list[str] = []
        joined: list[str] = []
        renamed: list[dict] = []
        read_as: list[dict] = []  # a company in the file that is not exactly a name on the list, read as one
        start = {kind: len(data["rows"]) for kind, data in files.items()}
        name_map: dict[str, str] = {}
        # Only a CRM's export has a CRM's company file. The tool's own target list beside the tool's own contacts
        # file is a linked set too, and adds its companies as it always did ("crm"; a set stored before November
        # 29, 2026 has no such word and is read as it was then).
        crm_ids = {str(found.get("company") or ""): str(found.get("external_id") or "") for found in (item.get("links") or {}).get("companies") or []} if (item.get("links") or {}).get("crm", True) else {}
        not_listed: dict[str, dict] = {}  # a CRM company file's companies that are not on the list, and their rows
        target_rows = item["rows"].get(TARGETS, [])
        for row in target_rows:
            row = dict(row)
            name = _val(row, "company_name")
            if not name:
                continue
            key = norm_name(name)
            domain = _domain(_val(row, "website_domain"))
            existing = (by_name.get(key) if key else None) or (by_domain.get(domain) if domain else None)
            if existing:
                if key:
                    name_map[key] = existing
                if existing not in joined:
                    joined.append(existing)
                if name != existing and {"name": name, "as": existing, "probable": False} not in read_as:
                    read_as.append({"name": name, "as": existing, "probable": False})
                skipped += 1  # the company is on the list already; its profile there is kept
                continue
            if keep_out and crm_ids and key:
                not_listed.setdefault(key, {"name": name, "id": crm_ids.get(name) or _val(row, "account_id"), "rows": 0})
                continue
            account_id = _val(row, "account_id")
            if account_id and account_id in account_ids:
                new_id = fresh(account_id, account_ids, index)
                renamed.append({"file": TARGETS, "what": "account id", "old": account_id, "new": new_id, "company": name})
                row["account_id"] = new_id
                account_id = new_id
            if account_id:
                account_ids.add(account_id)
            if no_owner_to and not _val(row, "account_owner"):
                row["account_owner"] = no_owner_to
                owner_filled += 1
            files[TARGETS]["rows"].append(row)
            seen(TARGETS).add(key_of(TARGETS, row))
            if key:
                by_name[key] = name
            if domain:
                by_domain.setdefault(domain, name)
            new_companies.append(name)
            added_keys.add(key)
            added += 1
        opp_renames: dict[tuple[str, str], str] = {}
        touched: list[str] = []
        records: list[dict] = []  # every record this set added, with its company, its kind and its two dates
        for kind in sorted(item["rows"]):
            if kind == TARGETS:
                continue
            id_col = ID_COLUMNS.get(kind)
            for row in item["rows"][kind]:
                row = dict(row)
                company = _val(row, "company_name")
                key = norm_name(company)
                if key in name_map and company != name_map[key]:
                    row["company_name"] = name_map[key]
                    company = name_map[key]
                    key = norm_name(company)
                if key in not_listed:
                    not_listed[key]["rows"] += 1
                    continue
                if key_of(kind, row) in seen(kind):
                    skipped += 1
                    continue
                opp = _val(row, "opportunity_id")
                # A company added from files cannot share a deal with another company. Rows that name a company
                # already on the list, or no listed company, keep the deal id as written; the usual rules judge them.
                if opp and opp in opp_owner and opp_owner[opp] != key and key in added_keys:
                    pair = (opp, key)
                    if pair not in opp_renames:
                        opp_renames[pair] = fresh(opp, set(opp_owner), index)
                        opp_owner[opp_renames[pair]] = key
                        renamed.append({"file": kind, "what": "deal id", "old": opp, "new": opp_renames[pair], "company": company})
                    row["opportunity_id"] = opp_renames[pair]
                    opp = opp_renames[pair]
                if id_col and _val(row, id_col) and _val(row, id_col) in used_ids[kind]:
                    new_id = fresh(_val(row, id_col), used_ids[kind], index)
                    renamed.append({"file": kind, "what": id_col.replace("_", " "), "old": _val(row, id_col), "new": new_id, "company": company})
                    row[id_col] = new_id
                if id_col and _val(row, id_col):
                    used_ids[kind].add(_val(row, id_col))
                if kind == OPPS and opp:
                    opp_owner.setdefault(opp, key)
                files[kind]["rows"].append(row)
                seen(kind).add(key_of(kind, row))
                added += 1
                if kind == TASKS:
                    continue
                listed = by_name.get(key)
                if listed and listed not in new_companies and listed not in touched:
                    touched.append(listed)
                records.append({
                    "company": listed or company,
                    "kind": kind,
                    "occurred_at": day_of(kind, row, "occurred_at"),
                    "received_at": day_of(kind, row, "received_at"),
                })
        results.append({
            "stamp": item["stamp"],
            "label": item["label"],
            "new": new_companies,
            "matched": sorted(joined),
            "joined": sorted(name for name in touched if name not in new_companies),
            "added_rows": added,
            "skipped_rows": skipped,
            "renamed": renamed,
            "records": records,
            "read_as": read_as,
            "not_listed": list(not_listed.values()),
            "owner_filled": owner_filled,  # companies whose file named no owner, in a folder: the folder's person's
            # the lines of the merged files that hold this set's rows (as calder_abm/ingest.py numbers them)
            "rows_at": {kind: [start[kind] + 2, len(data["rows"]) + 1] for kind, data in files.items() if len(data["rows"]) > start[kind]},
        })
    for kind, data in files.items():
        _write(dest / kind, data["header"], data["rows"])
    return {"sets": results}


def _links_for(run: dict) -> dict:
    """What one added data set's ids were found to be, when its files point to each other by ID
    (calder_abm/linked.py; kept by the intake beside its result). Empty for every other data set."""
    from calder_abm.intake import LINKS_FILE

    try:
        found = json.loads((Path(run["root"]) / "out" / LINKS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _demo_off_list_ids() -> dict[str, str]:
    """The ids the demonstration gave its companies off the list, by name as the matching reads it. The one list
    keeps them, so a link to /accounts/OFF-002 is the same company before and after a file is added."""
    try:
        conn = sqlite3.connect(demo_db())
    except sqlite3.Error:
        return {}
    try:
        return {norm_name(name): account_id for account_id, name in conn.execute("SELECT account_id, account_name FROM accounts WHERE created_from = 'off_list'") if norm_name(name)}
    except sqlite3.Error:
        return {}
    finally:
        conn.close()


def _link_issues(sets: list[dict]) -> list[dict]:
    """The problems found while each set's files were linked by ID, logged again in every build (rule 10)."""
    from calder_abm.intake import link_issues

    issues = []
    for item in sets:
        for issue in link_issues(item.get("links")):
            issues.append({**issue, "detail": f"In the files added as '{item['label']}': {issue['detail']}"})
    return issues


def _renamed_issues(sets: list[dict]) -> list[dict]:
    issues = []
    for item in sets:
        for seen in item.get("read_as") or []:
            issues.append({
                "raw_id": None,
                "record_id": None,
                "issue_code": "NAME_READ_AS",
                "severity": "note",
                "detail": f"In the files added as '{item['label']}', '{seen['name']}' was read as {seen['as']}, a company on the list.",
                "source_file": TARGETS,
                "occurred_at": None,
            })
        for left in item.get("not_listed") or []:
            issues.append({
                "raw_id": None,
                "record_id": None,
                "issue_code": "LINK_COMPANY_NOT_ON_LIST",
                "severity": "note",
                "detail": (
                    f"In the files added as '{item['label']}', the company file names {left['name']} ({left['id']}), which is not on the list. "
                    f"A CRM's company file adds no company: it was not added, and {_count(left['rows'], 'row', 'rows')} naming it {'was' if left['rows'] == 1 else 'were'} left out."
                ),
                "source_file": TARGETS,
                "occurred_at": None,
            })
        if item.get("owner_filled"):
            issues.append({
                "raw_id": None,
                "record_id": None,
                "issue_code": "OWNER_FROM_FOLDER",
                "severity": "note",
                "detail": (
                    f"In the files added as '{item['label']}', {_count(item['owner_filled'], 'company names', 'companies name')} no owner. "
                    "In a person's own folder a company with no owner on file is theirs; elsewhere the owner is only ever read from the file."
                ),
                "source_file": TARGETS,
                "occurred_at": None,
            })
        for change in item["renamed"]:
            issues.append({
                "raw_id": None,
                "record_id": None,
                "issue_code": "SUPPLIED_ID_RENAMED",
                "severity": "note",
                "detail": (
                    f"In the files added as '{item['label']}', the {change['what']} {change['old']} ({change['company']}) "
                    f"was already used by another record. It was kept as {change['new']} so both records stay."
                ),
                "source_file": change["file"],
                "occurred_at": None,
            })
    return issues


# ----------------------------------------------------------------------------- building


def _in_a_sentence(build):
    """rebuild, with every failure said as a BookError in one sentence. A full disk and a folder that cannot be
    written each name the cause and what to do (dashboard/disk.py); before, a write that failed outside the build
    itself came out as the system's own error, and every page then said "Something went wrong". What the failed
    build left is put away: its half-built database is closed, so its room on the disk comes back at once, and a
    folder made for a first list that was never built is removed. The list from before is never touched here: it is
    replaced only when the new one is whole (calder_abm/publish.py)."""

    @functools.wraps(build)
    def said(*args, **kwargs):
        try:
            return build(*args, **kwargs)
        except Exception as exc:
            from dashboard import disk

            disk.close_left_open(exc)
            try:
                book_dir(args[0] if args else kwargs.get("runs_dir")).rmdir()  # only when it is empty
            except OSError:
                pass
            sentence = disk.said(exc, "the list could not be built again", "try again")
            if sentence:
                raise BookError(sentence) from exc
            if isinstance(exc, BookError):
                raise
            raise BookError(f"The list could not be built. The previous list was left as it was. ({type(exc).__name__}: {exc})") from exc

    return said


@_in_a_sentence
def rebuild(runs_dir: Path | None = None, ai: str | None = None) -> dict | None:
    """Build the one list again from the demonstration files and every added data set.

    Returns the manifest, or None when no data set is left (the dashboard then shows the demonstration).
    ai: "off", "saved" or "live". Live is only passed by the Read with AI button, after the cost was shown
    and a person confirmed. By default the list is built in saved mode once it was read with AI.
    """
    from dashboard.open_data import list_runs

    root = book_dir(runs_dir)
    runs = [run for run in reversed(list_runs(runs_dir)) if run["built"]]
    if not runs:
        if root.exists():
            with SWAP.swapping():  # the list goes whole, and not while a page reads it (reading)
                shutil.rmtree(root)
                _placed()
        return None
    demo_source = data_root() / "raw"
    if not (demo_source / TARGETS).exists():
        raise BookError("The demonstration files are not here. Run python -m calder_abm.pipeline first.")
    mode = ai or _default_mode(runs_dir)
    sets = [{"stamp": run["stamp"], "label": run["label"], "rows": _rows_for(run), "links": _links_for(run)} for run in runs]
    root.mkdir(parents=True, exist_ok=True)
    cfg = load_all()
    # a change that builds the list says what it is (busy_while); a build of its own says only that it builds
    with building("reading_with_ai" if mode == "live" else "building"), tempfile.TemporaryDirectory(prefix=f"{WORK}{os.getpid()}-", dir=root) as temp_name:
        temp = Path(temp_name)
        source = temp / "in"
        built = temp / "built"
        built.mkdir()
        merged = merge(demo_source, sets, source)
        # today follows the data: one more review date when an added record is dated after the demonstration's last
        days = sorted(day for item in merged["sets"] for record in item["records"] for day in [count_day(record["occurred_at"], record["received_at"])] if day)
        base = base_dates(cfg)
        reviews, today = review_dates(base, days, cfg)
        # the days kept with the list are the ones the dates are worked out from again (_date_is_due): those after the
        # demonstration's last date, or, in a folder of a person's own data, every day (it has no date before its files)
        today["days"] = sorted({day for day in days if day > today["demo_last"]}) if base else sorted(set(days))
        # what the newest add did to the dates: the same dates worked out from the adds before it. The notes written on
        # a company's page are a set of their own whose folder sorts after every add's: they are no add, so the newest
        # add is the last set that is not the notes', and the dates "before" it leave the notes out too (a note dated on
        # the review date would otherwise bring that date by itself, and Today would say nothing after a note).
        notes_label = cfg["write_back"]["data_set"]["label"]
        adds = [index for index, item in enumerate(merged["sets"]) if item["label"] != notes_label]
        newest = adds[-1] if adds else None
        earlier = sorted(day for index, item in enumerate(merged["sets"]) if index in adds[:-1] for record in item["records"] for day in [count_day(record["occurred_at"], record["received_at"])] if day)
        today.update(newest_add_dates(today, review_dates(base_dates(cfg), earlier, cfg)[1]))
        db_path = built / "calder_abm.db"
        previous = os.environ.get("CALDER_AI")
        os.environ["CALDER_AI"] = mode
        page_ai = built / PAGE_AI
        try:
            from calder_abm.payload import ai_label
            from calder_abm.pipeline import _build

            _build(source, db_path, "book", reviews, cfg, extra_issues=_renamed_issues(merged["sets"]) + _link_issues(sets), progress=_stage, off_list_ids=_demo_off_list_ids())
            _stage("placing")
            # The offline page is not written here any more: page_path writes it when someone asks for it. Its one
            # line that depends on the AI switch is kept now, while the switch is as this build set it.
            page_ai.write_text(ai_label(cfg), encoding="utf-8")
        except Exception as exc:  # the previous list stays as it was
            raise BookError(f"The list could not be built. The previous list was left as it was. ({type(exc).__name__}: {exc})") from exc
        finally:
            if previous is None:
                os.environ.pop("CALDER_AI", None)
            else:
                os.environ["CALDER_AI"] = previous
        info = _describe(db_path, merged["sets"], mode)
        info["today"] = today
        man = built / "manifest.json"
        man.write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
        report = built / "book_report.txt"
        report.write_text(report_text(info), encoding="utf-8")
        from calder_abm.publish import replace_together

        out = root / "out"
        with SWAP.swapping():  # the new list goes in whole, and not while a page reads the old one (reading)
            replace_together([
                (page_ai, out / PAGE_AI),  # before the list: a page written between the two is marked for the list before
                (db_path, out / "calder_abm.db"),
                (man, out / "manifest.json"),
                (report, out / "book_report.txt"),
            ])
            _drop_list_page(runs_dir)
            _placed()
    if mode == "live":
        (root / AI_MARK).write_text("This list was read with AI once. Later builds replay the saved answers.\n", encoding="utf-8")
    return info


def _describe(db_path: Path, sets: list[dict], mode: str) -> dict:
    conn = sqlite3.connect(db_path)
    try:
        ids = {}
        for account_id, name in conn.execute("SELECT account_id, account_name FROM accounts"):
            ids.setdefault(name, account_id)
        total = conn.execute("SELECT COUNT(*) FROM accounts WHERE on_target_list = 1").fetchone()[0]
        linked = conn.execute(
            """SELECT rr.source_file, rr.source_row, r.record_type, r.account_name, a.account_name, m.confidence, a.owner
               FROM records r JOIN raw_records rr ON rr.raw_id = r.raw_id JOIN identity_matches m ON m.record_id = r.record_id
               JOIN accounts a ON a.account_id = m.account_id WHERE m.confidence IN ('confident', 'probable')"""
        ).fetchall()
        # rows whose company name is on no company on the list: made a company off the list, or close to a listed
        # name and linked to none (calder_abm/identity.py). Said after an add, by the file's own names.
        unlisted = conn.execute(
            """SELECT rr.source_file, rr.source_row, r.account_name, m.method
               FROM records r JOIN raw_records rr ON rr.raw_id = r.raw_id JOIN identity_matches m ON m.record_id = r.record_id
               WHERE m.method IN ('off_list', 'review') ORDER BY r.record_id"""
        ).fetchall()
        owner_of = {name: owner or "" for name, owner in conn.execute("SELECT account_name, owner FROM accounts WHERE on_target_list = 1")}
    finally:
        conn.close()
    for item in sets:
        item["read_as"], item["owners"] = _linked(item, linked, owner_of)
        spans = item.get("rows_at") or {}
        for key in ("off_list", "review"):
            item[key] = []
        for source_file, source_row, written, method in unlisted:
            span = spans.get(source_file)
            name = (written or "").strip()
            if span and span[0] <= source_row <= span[1] and name and name not in item[method]:
                item[method].append(name)
    from_files: dict[str, str] = {}
    joined: dict[str, list[str]] = {}
    fresh: dict[str, list[dict]] = {}  # company -> the records the added files hold for it
    for item in sets:
        for name in item["new"]:
            if name in ids:
                from_files.setdefault(ids[name], item["label"])
        for name in item["joined"]:
            if name in ids and ids[name] not in from_files:
                joined.setdefault(ids[name], []).append(item["label"])
        for record in item.get("records") or []:
            if record["company"] in ids:
                fresh.setdefault(ids[record["company"]], []).append({
                    "label": item["label"],
                    "kind": record["kind"],
                    "occurred_at": record["occurred_at"],
                    "received_at": record["received_at"],
                })
    return {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "ai_mode": mode,
        "companies_on_list": total,
        "sets": [{key: value for key, value in item.items() if key not in ("records", "rows_at")} for item in sets],
        "from_files": from_files,
        "joined": joined,
        "fresh": fresh,
    }


def _linked(item: dict, linked: list, owner_of: dict) -> tuple[list[dict], dict[str, int]]:
    """For one added set, from the built list: each company name in its rows that is not exactly the name of the
    company it was linked to (calder_abm/identity.py), with that company's owner, and how many of its rows are about
    each owner's companies."""
    read_as = [{**seen, "owner": owner_of.get(seen["as"], "")} for seen in item.get("read_as") or []]
    owners: dict[str, int] = {}
    spans = item.get("rows_at") or {}
    for source_file, source_row, record_type, written, listed, confidence, owner in linked:
        span = spans.get(source_file)
        if not span or not span[0] <= source_row <= span[1]:
            continue
        owners[owner or ""] = owners.get(owner or "", 0) + 1
        seen = {"name": (written or "").strip(), "as": listed, "probable": confidence == "probable", "owner": owner or ""}
        if record_type != "target_account" and seen["name"] and seen["name"] != listed and seen not in read_as:
            read_as.append(seen)
    return read_as, owners


def report_text(info: dict) -> str:
    lines = ["The one account list", ""]
    for item in info.get("sets", []):
        lines.append(f"{item['label']}")
        lines.append(f"- {_count(len(item['new']), 'new company', 'new companies')}: {_names(item['new'])}.")
        if item.get("matched"):
            lines.append(f"- {_count(len(item['matched']), 'company was', 'companies were')} already on the list; the list's profile was kept: {_names(item['matched'])}.")
        if item["joined"]:
            lines.append(f"- New records joined {_count(len(item['joined']), 'company', 'companies')} already on the list: {_names(item['joined'])}.")
        lines.append(f"- {_count(item['added_rows'], 'row', 'rows')} added. {_count(item['skipped_rows'], 'row was', 'rows were')} already on the list and not added twice.")
        for change in item["renamed"]:
            lines.append(f"- The {change['what']} {change['old']} ({change['company']}) was already in use, so it was kept as {change['new']}.")
        for left in item.get("not_listed") or []:
            lines.append(f"- {left['name']} ({left['id']}) is in the CRM's company file and not on the list. It was not added; {_count(left['rows'], 'row', 'rows')} naming it {'was' if left['rows'] == 1 else 'were'} left out.")
        for seen in item.get("read_as") or []:
            lines.append(f"- '{seen['name']}' in these files was read as {seen['as']}" + (", marked probable." if seen["probable"] else "."))
        lines.append("")
    for line in (moved_line(info), held_line(info)):
        if line:
            lines.append(line)
    lines.append("The demonstration files and the demonstration database were not changed.")
    return "\n".join(lines) + "\n"


def ensure(runs_dir: Path | None = None) -> bool:
    """Build the list when the added data sets and the last build disagree (a set added before the list existed,
    or a folder removed by hand), or when the list was built by an older version of the rules. Returns True when it built."""
    from calder_abm.db import is_current
    from dashboard.open_data import list_runs

    stamps = sorted(run["stamp"] for run in list_runs(runs_dir) if run["built"])
    info = manifest(runs_dir)
    built = sorted(item["stamp"] for item in info.get("sets") or [])
    if stamps == built and (not stamps or (is_current(book_db(runs_dir)) and not _date_is_due(info))):
        return False
    rebuild(runs_dir)
    return True


def _date_is_due(info: dict) -> bool:
    """True when the list was built for another last review date than its records and today's date give:
    a record that was dated in the future has reached its day, or the list was built before dates followed the data."""
    today = info.get("today")
    if today is None:
        return True
    cfg = load_all()
    # the same starting dates as the build used (none in a folder of a person's own data): with the demonstration's
    # dates here, a folder's list never looked current and was built again at every request (found December 6, 2026,
    # with 7,212 deals: every page took 13 seconds)
    dates, _said = review_dates(base_dates(cfg), list(today.get("days") or []), cfg)
    return dates[-1] != today.get("last")


def before_date(review: str) -> str:
    """The review date of the demonstration list that a comparison uses: this one, or, when the review date
    moved past the demonstration's last (today follows the data), the demonstration's last date."""
    dates = base_dates(load_all())  # none in a folder of a person's own data: there is no demonstration to compare with
    earlier = [day for day in dates if day <= review]
    return earlier[-1] if earlier else review


def before_files(review: str) -> dict[str, dict]:
    """Each company's row on the demonstration list alone: what the list said before any file was added.
    On the demonstration's own review dates it is the same date; on a later one it is the demonstration's
    last date (before_date). Empty when the demonstration database is missing or was built by another version."""
    from calder_abm.db import connect, is_current
    from dashboard.queries import pipeline_rows

    path = demo_db()
    if not path.exists() or not is_current(path):
        return {}
    conn = connect(path)
    try:
        return {row["account_id"]: row for row in pipeline_rows(conn, before_date(review))}
    finally:
        conn.close()


def time_alone(info: dict, rows: list[dict], before: dict[str, dict]) -> list[dict]:
    """Companies that got no record from the added files and are different all the same, because the review
    date moved and time passed: [{"row", "before", "changed"}]. Empty when the date did not move.
    Both rows are the rules' own answers; nothing is judged here."""
    if not ((info or {}).get("today") or {}).get("moved"):
        return []
    fresh = info.get("fresh") or {}
    from_files = info.get("from_files") or {}
    out = []
    for row in rows:
        old = before.get(row["account_id"])
        if old is None or row["account_id"] in fresh or row["account_id"] in from_files:
            continue
        changed = [name for name in CHANGE_FIELDS if old.get(name) != row.get(name)]
        if changed:
            out.append({"row": row, "before": old, "changed": changed})
    return out


CHANGE_FIELDS = ("stage", "trend", "confidence", "attention", "title", "who")


def fresh_for(info: dict, rows: list[dict], review: str, before: dict[str, dict]) -> list[dict]:
    """What the added files hold for these companies on this review date, and what is different because of them.

    One item for each company in rows that got records from added files, in the order of rows:
    - "row": the company's row now, and "before": its row before any file was added (None for a new company);
    - "new": the company itself came from the files;
    - "labels": the data sets the records came from;
    - "counted": the records that had happened and arrived by this date, as [{"kind", "n", "newest"}];
    - "later": how many are dated or arrived after this date. They are stored, and not counted here;
    - "changed": which of stage, trend, confidence, attention, next step and person are different now.
    Nothing is judged here: both rows are the rules' own output. They are on the same date, unless the
    review date moved past the demonstration's last; then "before" is the demonstration on its last date.
    """
    fresh = info.get("fresh") or {}
    from_files = info.get("from_files") or {}
    out = []
    for row in rows:
        records = fresh.get(row["account_id"]) or []
        is_new = row["account_id"] in from_files
        if not records and not is_new:
            continue
        counted: dict[str, dict] = {}
        later = 0
        for record in records:
            happened = record.get("occurred_at") or ""
            arrived = record.get("received_at") or happened
            if not happened or happened > review or arrived > review:
                later += 1
                continue
            item = counted.setdefault(record["kind"], {"kind": record["kind"], "n": 0, "newest": ""})
            item["n"] += 1
            item["newest"] = max(item["newest"], happened)
        old = None if is_new else before.get(row["account_id"])
        labels = list(dict.fromkeys([record["label"] for record in records] + ([from_files[row["account_id"]]] if is_new else [])))
        out.append({
            "row": row,
            "before": old,
            "new": is_new,
            "labels": labels,
            "counted": sorted(counted.values(), key=lambda item: (-item["n"], item["kind"])),
            "later": later,
            "changed": [name for name in CHANGE_FIELDS if old is not None and old.get(name) != row.get(name)],
        })
    return out


def added_issues(runs_dir: Path | None = None) -> dict[str, int]:
    """How many more data problems of each kind the one list logged than the demonstration alone: the problems
    that came with the added files. Empty when no file is added or a database cannot be read."""
    if current_db(runs_dir) != book_db(runs_dir):
        return {}
    counts = []
    for path in (demo_db(), book_db(runs_dir)):
        try:
            conn = sqlite3.connect(path)
            try:
                counts.append(dict(conn.execute("SELECT issue_code, COUNT(*) FROM data_quality_issues GROUP BY issue_code").fetchall()))
            finally:
                conn.close()
        except sqlite3.Error:
            return {}
    before, now = counts
    return {code: n - before.get(code, 0) for code, n in now.items() if n > before.get(code, 0)}


def snapshot(runs_dir: Path | None = None) -> dict:
    """The list as it is: its last review date and each company's stage, attention and next step on it.
    Taken before and after a data set is removed, so the page can say what went back."""
    from calder_abm.db import connect
    from dashboard.queries import pipeline_rows, reviews

    conn = connect(current_db(runs_dir))
    try:
        dates = reviews(conn)
        last = dates[-1] if dates else ""
        rows = {row["account_id"]: {name: row[name] for name in ("account_name", "label", "attention", "title", "owner")} for row in pipeline_rows(conn, last)} if last else {}
    finally:
        conn.close()
    return {"last": last, "rows": rows}


def went_back(before: dict, after: dict) -> dict:
    """What is different on the list after a data set was removed: the review date, the companies that left,
    and each company whose stage, attention or next step is not what it was. Nothing is judged."""
    changed = []
    for key, old in before["rows"].items():
        new = after["rows"].get(key)
        if new is None:
            continue
        if any(old[name] != new[name] for name in ("label", "attention", "title")):
            changed.append({"name": new["account_name"], "owner": new.get("owner") or "", "was": old["label"], "now": new["label"], "step_was": old["title"], "step_now": new["title"]})
    left = sorted(({"name": old["account_name"], "owner": old.get("owner") or ""} for key, old in before["rows"].items() if key not in after["rows"]), key=lambda item: item["name"])
    gone = [item["name"] for item in left]
    return {"last_was": before["last"], "last_now": after["last"], "changed": sorted(changed, key=lambda item: item["name"]), "gone": gone, "gone_rows": left}


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _names(names: list[str], limit: int = 8) -> str:
    if not names:
        return "none"
    shown = ", ".join(names[:limit])
    return shown + (f", and {len(names) - limit} more" if len(names) > limit else "")


def summary_line(runs_dir: Path | None = None) -> str:
    """One sentence for the sidebar: what the list that is showing holds."""
    info = manifest(runs_dir) if current_db(runs_dir) == book_db(runs_dir) else {}
    if not info:
        return "Showing the demonstration list."
    # the notes written on a company's page are a data set of their own; they are not files someone added
    notes_label = load_all()["write_back"]["data_set"]["label"]
    files = [item for item in info.get("sets") or [] if item["label"] != notes_label]
    written = sum(item.get("added_rows") or 0 for item in info.get("sets") or [] if item["label"] == notes_label)
    parts = []
    if files:
        added = len(info.get("from_files") or {})
        word = "data set" if len(files) == 1 else "data sets"
        parts.append(f"your files added ({len(files)} {word}, {added} new {'company' if added == 1 else 'companies'})")
    if written:
        parts.append(f"{written} {'note' if written == 1 else 'notes'} written here")
    if not parts:
        return "Showing the demonstration list."
    return f"Showing the demonstration list with {' and '.join(parts)}."
