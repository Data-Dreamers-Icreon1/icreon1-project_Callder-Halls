"""The week's data, for both dashboards: the data package to add, a file of one's own, what is said after a file was
added, Start again, and what went back.

A file goes through the same intake and the same build as on Open data (dashboard/open_data.py, dashboard/book.py),
with the AI off. Each added file is a data set of its own under supplied/; the demonstration files are never
touched (RULES.md rules 13, 24 and 26). Nothing here decides a stage, a step or an order.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT
from dashboard import access, book, ui
from dashboard.views.words import FILE_WORD_ONE, FILE_WORDS, a_or_an, name_list, plural, with_owner

# Said wherever data is added: a saved answer fits the records it was written from, and no others.
ASK_AGAIN = "On a company with new records, Ask answers again from them."
PACKAGE = "This week's data package"
ADD_PACKAGE = "Add the data package"
# the pressed button's words while the package is added and the list is built again
ADDING = "Adding to the list…"
ALL_ADDED = "Every data package is on the list."
OWN = "Add a file of your own"
OWN_NOTE = "A CSV or Excel export. It is read by the same rules as every other file."
OWN_BUTTON = "Add to the account list"
START_AGAIN = "Start again"
TAKE_ALL = "Take every added file off the list"
CONFIRM = "Take everything that was added off the list? This cannot be undone."
YES = "Yes, take them all off"
NO = "Keep them"
READ_LINES = "What was read, line by line"
SUFFIXES = (".csv", ".xlsx", ".xlsm")


# Said in the box, in one calm sentence each, when the settings and the folder of data packages do not agree. The
# week's work goes on: the packages they agree on are offered, and a file of one's own can still be added.
NOT_IN_FOLDER = "{weeks} {is_are} not in the folder {folder}."
NOT_A_PACKAGE = "{names} {is_are} not {a_package}, so {it_they} {is_are} not offered."
NO_FOLDER = "The folder {folder}, named in config/today.yaml, is not in the project folder, so no data package is offered."


def package_folder() -> Path:
    return PROJECT / ((load_all()["today"].get("data_packages") or {}).get("folder") or "Data packages")


def package_files() -> list[str]:
    """The data packages the settings name (data_packages > files in config/today.yaml), in the order they are added.
    Empty when the settings name none: then every CSV or Excel file at the top of the folder is a package."""
    named = (load_all()["today"].get("data_packages") or {}).get("files") or []
    return [str(name).strip() for name in named if str(name or "").strip()] if isinstance(named, list) else []


def package_state() -> dict:
    """The folder of data packages as the settings and the folder agree on it (RULES.md rule 26; the five Mondays of
    practice/make_packages.py). waiting: the packages to offer, in the settings' order, each a name and its file,
    those on the list already left out. note: "" or one calm sentence for each thing that does not agree: a package
    the settings name that is neither in the folder nor on the list, a CSV or Excel file in the folder that the
    settings do not name (a second download, "2026-11-16 Week 1 (1).xlsx"), or the folder itself. Never an error.
    Names are matched as the Mac and Windows match them, whatever the case of the letters."""
    from dashboard import open_data

    folder = package_folder()
    out = {"waiting": [], "note": "", "found": folder.is_dir(), "missing": [], "strays": []}
    if not out["found"]:
        out["note"] = NO_FOLDER.format(folder=folder.name)
        return out
    # Only data sets whose list was built: one left half-added (the program stopped, the disk was full) must not hide
    # its week for good; it is offered again, and Start again clears the leftover (clear_leftovers).
    added = {name for run in open_data.list_runs() if run["built"] for name in run["files"]}
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in SUFFIXES and not path.name.startswith((".", "~")))
    named = package_files()
    if not named:
        out["waiting"] = [(path.name, path) for path in files if open_data._safe_name(path.name) not in added]
        return out
    by_name = {path.name.casefold(): path for path in files}
    for name in named:
        path = by_name.get(name.casefold())
        if path is None:
            if open_data._safe_name(name) not in added:
                out["missing"].append(name)
        elif open_data._safe_name(path.name) not in added:
            out["waiting"].append((name, path))
    known = {name.casefold() for name in named}
    out["strays"] = [path.name for path in files if path.name.casefold() not in known]
    said = []
    if out["missing"]:
        said.append(NOT_IN_FOLDER.format(weeks=name_list([package_words(name) for name in out["missing"]]), is_are="is" if len(out["missing"]) == 1 else "are", folder=folder.name))
    if out["strays"]:
        one = len(out["strays"]) == 1
        said.append(NOT_A_PACKAGE.format(names=name_list(out["strays"]), is_are="is" if one else "are", a_package="a data package" if one else "data packages", it_they="it" if one else "they"))
    out["note"] = " ".join(said)
    return out


def packages() -> list[tuple[str, Path]]:
    """The data packages to offer, in the order they are added: those the settings and the folder agree on that are
    not on the list yet (package_state)."""
    return package_state()["waiting"]


ADD_SHORT = "Add {week}"


def package_short(name: str) -> str:
    """The package button in a few words: "2026-12-07 Week 4.xlsx" is "Add Week 4" (its accessible name stays the
    button's own words with the week's)."""
    stem = Path(name).stem
    found = re.match(r"(\d{4}-\d{2}-\d{2})[ _-]+(.+)$", stem)
    return ADD_SHORT.format(week=found.group(2) if found else stem)


def package_words(name: str) -> str:
    """A data package in words: "2026-11-16 Week 1.xlsx" is "Week 1, November 16, 2026"."""
    stem = Path(name).stem
    found = re.match(r"(\d{4}-\d{2}-\d{2})[ _-]+(.+)$", stem)
    return f"{found.group(2)}, {ui.long_date(found.group(1))}" if found else stem


def added_name(files: list[tuple[str, bytes]], folder: str = "", *_args, **_kwargs) -> str:
    """What the wait calls an add (book.busy): a data package by its week and date, "Week 1, November 16, 2026";
    a file of one's own or a folder by its name."""
    from dashboard import open_data

    names = [open_data._safe_name(name) for name, _data in files or []]
    if not names:
        return Path(folder).name if folder else ""
    if len(names) == 1 and re.match(r"\d{4}-\d{2}-\d{2}[ _-]+.+$", Path(names[0]).stem):
        return package_words(names[0])
    return open_data._label_from(names)


FITS_NO_MORE = "The AI's proposal does not fit these files any more. Choose the files again and ask again."


def keep_headings(inbox: Path, confirmed: dict, by: str) -> None:
    """Write the headings a person confirmed beside the files they are for (calder_abm/intake.py reads them).
    Each one must carry the seal this service put on it when it checked the model's proposal for a table with
    exactly these headings (dashboard/headings.py); anything else is refused and nothing is kept."""
    from calder_abm import intake
    from dashboard import headings, open_data

    tables = {table["name"]: table for table in intake.screen(inbox, {})}
    kept = {}
    for name, given in confirmed.items():
        table = tables.get(name)
        if table is None or not isinstance(given, dict) or not headings.sealed(name, table["headings"], given, given.get("seal")):
            raise open_data.OpenDataError(FITS_NO_MORE)
        kept[name] = {"kind": given["kind"], "columns": given["columns"], "by": by, "proposed_by": headings.model_id()}
    if kept:
        (inbox / intake.HEADINGS_FILE).write_text(json.dumps(kept, indent=1, ensure_ascii=False), encoding="utf-8")


@book.busy_while("adding", added_name)
def add(files: list[tuple[str, bytes]], folder: str, by: str, confirmed: dict | None = None) -> dict:
    """Copy the files to a data set of their own, read them with the AI off and build the one list again.
    Returns what the page shows afterwards. An add that fails leaves nothing: its folder is removed again and the
    error is raised, a full disk or a folder that cannot be written as one sentence that names the cause.
    confirmed: headings the person confirmed for tables the rules do not know, each with its seal."""
    from dashboard import disk, open_data, record

    names = [name for name, _data in files] if files else [f"the folder {folder}"]
    # a data package is one of the files the page offers by name; anything else is a file of the person's own
    offered = {path.name for _name, path in packages()}
    action = record.ADDED_PACKAGE if files and all(name in offered for name in names) else record.ADDED_FILE
    what = f"{'Files' if len(names) > 1 else 'File'}: {', '.join(names)}."
    inbox = None
    was_last = last_review()  # the review date before this add: "moved" is said only when this add moved it
    try:
        inbox = open_data.save_uploads(files, by=by) if files else open_data.copy_folder(Path(folder), by=by)
        if confirmed:
            keep_headings(inbox, confirmed, by)
        result = open_data.open_folder(inbox, ai=False)
        info = book.rebuild()
    except Exception as exc:
        # Whatever stopped it, nothing of this add stays. Its folder is new, so it is removed even when its own result
        # was built: left there, every page would ask for a build of the list that fails again (found on a full disk,
        # November 26, 2026). The list from before was not replaced, so it still fits what is on the disk.
        if inbox is not None:
            open_data.discard_new(inbox)
        told = open_data.OpenDataError(open_data.could_not_add(exc, many=len(files or []) > 1)) if disk.cause(exc) or isinstance(exc, OSError) else None
        if told is not None or isinstance(exc, (open_data.OpenDataError, book.BookError)):
            # the record of what was done: a refused file, with the sentence the person is shown (dashboard/record.py)
            record.add(by, record.ADD_REFUSED, details=f"{what} {' '.join(str(told or exc).split())}")
        if told is not None:
            raise told from exc
        raise
    stamp = Path(result["folder"]).parent.name
    out = {
        "coverage": result["coverage"],
        "label": open_data.label_for(Path(result["db"])),
        "many": len(files or []) > 1,
        "added": next((item for item in (info or {}).get("sets", []) if item["stamp"] == stamp), None),
        "by": by,
        "was_last": was_last,
    }
    # the record of what was done: the files, what was read in them line by line, and the page's own sentence
    words = said(out)
    headings = " The headings the AI proposed were confirmed for: " + ", ".join(sorted(confirmed)) + "." if confirmed else ""
    record.add(by, action, details=" ".join([what, *words["lines"]]) + headings, changed=f"{words['label']} {words['after']}")
    return out


def said(result: dict) -> dict:
    """What the page says after a file was added: the data set's name, the sentence after it, and what was read,
    line by line."""
    cov = result["coverage"]
    # a company a CRM's company file names that is not on the list was not added, and neither were its rows
    kept_out = sum(1 + item["rows"] for item in (result.get("added") or {}).get("not_listed") or [])
    read = f"{plural(cov['files_read'], 'table', 'tables')} read, {plural(max(cov['rows_used'] - kept_out, 0), 'row', 'rows')} used."
    after = [f"{'were' if result.get('many') else 'was'} added: {read}"]
    # only what was left out is said: a count of nothing is not a sentence worth reading
    left_out = [
        f"{cov['files_refused']} {'table was' if cov['files_refused'] == 1 else 'tables were'} not read" if cov["files_refused"] else "",
        f"{cov['rows_not_used']} {'row was' if cov['rows_not_used'] == 1 else 'rows were'} not used" if cov["rows_not_used"] else "",
    ]
    if any(left_out):
        after.append(" and ".join(part for part in left_out if part) + ".")
    names, not_yours = read_as_lines(result)
    after += not_listed_lines(result) + off_list_lines(result) + names + ([not_yours] if not_yours else [])
    info = book.manifest() if book.current_db() == book.book_db() else {}
    # "Review date moved…" is said for the add that moved it, from the date before that add. Before, it was said
    # after every add while the date was later than the demonstration's (finding D14), and always "from November 11".
    # The dates this add made, and a date it pushed out, are said too (book.dates_line).
    after += [line for line in (book.moved_line(info, newest_add=True), book.dates_line(info), book.held_line(info)) if line]
    # the hint is its own field: the old pages say it after the sentence, the React pages say it on the company's page
    lines = list(cov["files"]) + list(cov["missing"])
    if kept_out:
        # each file's line counts its rows as the file was read; this one says what was then left out, so the lines
        # and "rows used" above them agree (asked by the final check, November 28, 2026)
        link_words = ((load_all()["source_mappings"].get("intake") or {}).get("links") or {}).get("words") or {}
        used = max(cov["rows_used"] - kept_out, 0)
        lines.append("- " + link_words["not_on_list_lines"].format(
            read=plural(cov["rows_used"], "row", "rows"), out=f"{kept_out} {'was' if kept_out == 1 else 'were'}", used=f"{plural(used, 'row', 'rows')} {'was' if used == 1 else 'were'}",
            companies=plural(len(result["added"]["not_listed"]), "company that is", "companies that are"),
        ))
    return {
        "label": result["label"], "after": " ".join(after), "hint": ASK_AGAIN, "lines_title": READ_LINES, "lines": lines,
        "read_as": names, "not_yours": not_yours,
    }


def not_listed_lines(result: dict) -> list[str]:
    """After a CRM export was added: one sentence for each company of its company file that is not on the list. It
    was not added and the rows naming it were left out (dashboard/book.py merge; the setting and the words are
    intake > links in config/source_mappings.yaml). The name is from the person's own file and is no listed company."""
    words = ((load_all()["source_mappings"].get("intake") or {}).get("links") or {}).get("words") or {}
    return [
        words["not_on_list_done"].format(name=item["name"], id=item["id"], rows=plural(item["rows"], "row", "rows"), was_were="was" if item["rows"] == 1 else "were")
        for item in (result.get("added") or {}).get("not_listed") or []
    ]


def off_list_lines(result: dict) -> list[str]:
    """After a file was added: the names in it that are on no company on the list. Each became a company off the
    list (the rules allow it for these kinds of record: off_list_record_types in config/scenario.yaml), with no
    owner; a name close to a listed one, but not close enough, is linked to no company. The names are the file's own."""
    words = load_all()["today"]["added_words"]
    added = result.get("added") or {}
    return [
        words[key].format(names=name_list([f"'{name}'" for name in names]), **_some(len(names)))
        for key, names in (("off_list", added.get("off_list") or []), ("review", added.get("review") or []))
        if names
    ]


def _some(n: int) -> dict:
    return {"is_are": "is" if n == 1 else "are", "Each": "It" if n == 1 else "Each", "Their": "Its" if n == 1 else "Their", "a_company": "a company" if n == 1 else "companies"}


def read_as_lines(result: dict) -> tuple[list[str], str]:
    """After a file was added: one sentence for each company name in it that is not exactly a name on the list but was
    read as one (dashboard/book.py, calder_abm/identity.py), and, for an account leader, how many of its rows were about
    companies that are not theirs: a count, never a name (rule 13). They were added all the same (rule 26)."""
    words = load_all()["today"]["added_words"]
    added = result.get("added") or {}
    user = next((person for person in access.users() if person.get("name") and person["name"] == result.get("by")), None)
    own = user is not None and access.scope(user) == "own"
    # Whose company is the cover's rule on the date the page shows now (access.looks_after): a leader's own, and,
    # while they cover for another leader on that date, the covered leader's, named with its owner as every page names
    # it. Joined November 27, 2026 (cover for leave with the look-alike lines).
    on = str((book.manifest().get("today") or {}).get("last") or "")
    names = [
        words["read_as_probable" if item.get("probable") else "read_as"].format(
            file_name=item["name"], list_name=with_owner(item["as"], access.covered_owner(user, {"owner": item.get("owner")}, on)) if own else item["as"]
        )
        for item in added.get("read_as") or []
        if not own or access.looks_after(user, item.get("owner"), on)  # another leader's company is counted below, never named
    ]
    rows = 0
    if own:
        rows = sum(count for owner, count in (added.get("owners") or {}).items() if not access.looks_after(user, owner, on))
    not_yours = words["not_yours_one"] if rows == 1 else words["not_yours_many"].format(rows=rows) if rows else ""
    return names, not_yours


def last_review() -> str | None:
    """The list's last review date now, before a change: what the person saw last on Today. None with no list."""
    from calder_abm.db import connect, is_current
    from dashboard.queries import reviews

    path = book.current_db()
    if not is_current(path):
        return None
    conn = connect(path)
    try:
        dates = reviews(conn)
    finally:
        conn.close()
    return dates[-1] if dates else None


# what a company's row on Today states, compared before and after an add (its reason is left out: its words move with
# the days that pass, and time passing is not news)
ROW_FIELDS = ("stage", "attention", "title", "who")


def marks(user: dict, before: str | None, package: bool = False) -> dict:
    """What is different on Today after an add, for the page to mark until the person's next action (the build
    specification, decision 32): the briefing, the data package offered, each heading whose count is different ("new"
    for a heading that had no company, "was 5" otherwise), Changed, the newest day of What changed day by day, and the
    companies whose row says something else or that are new on the list, in Today's order. It compares the person's
    Today on the last review date before the add with the last one now: an add never changes an earlier date's
    answers (rules 5 and 26), so the date before still reads as the person saw it. Nothing is judged here. The add has
    already happened: if the marks cannot be read, nothing is marked, and the add's own sentences still say what it did."""
    out = {"briefing": False, "package": package, "groups": {}, "changed": False, "day": False, "companies": []}
    try:
        return _marks(user, before, out)
    except Exception:  # noqa: BLE001  (a mark is a help to the eye, never a reason to say the add failed)
        return out


def _marks(user: dict, before: str | None, out: dict) -> dict:
    from calder_abm.db import connect
    from dashboard.queries import reviews
    from dashboard.views import monday

    out = dict(out)
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        if not dates:
            return out
        after = dates[-1]
        new = monday.sort_out(conn, dates, after, user)
        if not before or before not in dates:
            return out | {"briefing": True, "companies": [row["account_id"] for row in new.needed]}
        old = monday.sort_out(conn, dates, before, user)
        for key in monday.KINDS:
            was, now = len(old.groups[key]), len(new.groups[key])
            if was != now:
                out["groups"][key] = "new" if not was else f"was {was}"
        then = {row["account_id"]: row for row in old.rows}
        ordered = [row for key in monday.KINDS for row in new.groups[key]]
        out["companies"] = [row["account_id"] for row in ordered if row["account_id"] not in then or any(row[name] != then[row["account_id"]][name] for name in ROW_FIELDS)]
        out["briefing"] = after != before or len(new.rows) != len(old.rows) or len(new.needed) != len(old.needed)

        def changed_items(found: monday.Sorted, on: str) -> set:
            return {(row["account_id"], monday.moved_text(row, was)) for row, was in found.moved} | {(row["account_id"], monday.FRESH) for row in found.fresh} | {("", on)}

        out["changed"] = bool(new.moved or new.fresh) and changed_items(new, after) != changed_items(old, before)

        def newest(found: monday.Sorted, on: str) -> tuple:
            days = monday.days(conn, found.rows, on, found.owners)["days"]
            return (days[0]["day"], len(days[0]["records"]), days[0]["more"]) if days else ()

        out["day"] = bool(newest(new, after)) and newest(new, after) != newest(old, before)
    finally:
        conn.close()
    return out


def added_runs() -> list[dict]:
    from dashboard import open_data

    return [run for run in open_data.list_runs() if run["built"]]


def clear_leftovers() -> int:
    """Remove the folders of data sets that were never built (an add stopped part-way). Call it holding the list's
    lock, so no add is under way. Returns how many were removed."""
    from dashboard import open_data

    return sum(open_data.discard_unbuilt(run["root"] / "inbox") for run in open_data.list_runs() if not run["built"])


def start_again_words(opens: bool = False) -> str:
    """What Start again takes off the list and what it leaves, in the words of config/today.yaml (start_again): the
    added files and the notes written back go; a person's own notes stay, and the sentence says so."""
    words = load_all()["today"]["start_again"]
    return " ".join([words["takes"], words["keeps"], *([words["opens"]] if opens else []), words["untouched"]])


def start_again_what(runs: list[dict]) -> str:
    return f"All {len(runs)} data sets were" if len(runs) > 1 else f"'{runs[0]['label']}' was"


@book.busy_while("taking_off")
def take_off(runs: list[dict], what: str, by: str | dict = "") -> dict:
    """Take data sets off the list and build it again from what is left. Returns what went back, both sides being
    the rules' own answers (book.went_back). Errors are raised to the caller, each as one sentence.

    It works whatever state the list is in, so an account leader can always get back to the demonstration alone: a
    list that cannot be read is not compared ("unread"), and the files go all the same. Before, a list that could not
    be read, or a folder that cannot be written, answered "Something went wrong" and nothing was taken off.
    by: the person who pressed, for the record of what was done (dashboard/record.py). The record itself is
    outside what is taken off, and keeps every row."""
    from dashboard import disk, open_data, record

    everything = len(runs) == len(added_runs())
    labels = ", ".join(str(run.get("label") or "") for run in runs)
    try:
        before = book.snapshot()
    except Exception:
        before = None  # nothing to compare with; what was added is taken off all the same
    for run in runs:
        try:
            open_data.delete_run(run["root"])
        except OSError as exc:
            said = disk.said(exc, "the added files could not be taken off the list", "start again")
            raise open_data.OpenDataError(said or f"The added files could not be taken off the list: {exc.strerror or type(exc).__name__}.") from exc
    book.rebuild()
    try:
        after = book.snapshot()
    except Exception as exc:
        raise book.BookError(f"{what} taken off the list, but the demonstration list on this computer cannot be read. {REBUILD_IT}") from exc
    if before is None:
        gone = {"what": what, "unread": True, "last_was": after["last"], "last_now": after["last"], "changed": [], "gone": [], "gone_rows": []}
    else:
        gone = {"what": what, **book.went_back(before, after)}
    # an account leader's own row names only the companies they may open, as the page does (RULES.md rules 13 and 27)
    back = went_back(gone, by if isinstance(by, dict) and access.scope(by) == "own" else None)
    lines = [back["text"], *[f"{item['name']}: {item['text']}" for item in back["items"]], back["more"], back["left"]]
    record.add(by, record.STARTED_AGAIN if everything else record.TOOK_OFF, details=f"Taken off the list: {labels}.", changed=" ".join(line for line in lines if line))
    return gone


# What to do when the demonstration list itself cannot be read: the starter checks it and builds it again.
REBUILD_IT = "Close the prototype's window and double-click the starter again: it builds the list again."


def way_back(user: dict) -> dict | None:
    """Start again, for a list that cannot be built or read at all (the service still answers /api/monday with the
    sentence and this): every added file and note is taken off, and the demonstration list opens again. None when
    the person does not start again, or when nothing was added, so Start again would change nothing."""
    from dashboard import open_data

    if not access.can_start_again(user) or not open_data.list_runs():
        return None
    return {
        "label": START_AGAIN,
        "text": start_again_words(opens=True),
        "button": TAKE_ALL,
        "confirm": CONFIRM,
        "yes": YES,
        "no": NO,
    }


def went_back(gone: dict, user: dict | None = None) -> dict:
    """What went back after data sets were taken off the list, in words. With a user, only the companies that
    person may open are named; the others are a count (RULES.md rules 13 and 27: never another leader's company
    by name). The data admin, who sees no company page, is told as on Open data, which lists what each data set held."""
    if user is not None and access.scope(user) == "own":
        # a leader covered for on the date the page now shows counts as the person's own, named with its owner
        # (dashboard/access.py, the cover in config/roles.yaml)
        on = gone["last_now"]
        mine = [{**item, "name": with_owner(item["name"], access.covered_owner(user, item, on))} for item in access.visible(user, gone["changed"], on)]
        others = len(gone["changed"]) - len(mine)
        left_mine = access.visible(user, gone.get("gone_rows") or [], on)
        gone = {**gone, "changed": mine, "gone": [with_owner(item["name"], access.covered_owner(user, item, on)) for item in left_mine], "others_changed": others}
    lines = [f"{gone['what']} taken off the list, and the list was built again from what is left."]
    if gone.get("unread"):
        # the list before could not be read (take_off): there is nothing to compare, so nothing is said about it
        lines.append(f"The review date is {ui.long_date(gone['last_now'])}. The list before could not be read, so what went back is not said.")
        return {"title": "What went back", "text": " ".join(lines), "items": [], "more": "", "left": ""}
    if not gone["last_now"]:
        # a folder of one's own whose every file was taken off: no review date is left (tester's finding T4-06)
        lines.append("No review date is left: the list holds no company now.")
    elif gone["last_was"] != gone["last_now"]:
        first = ui.long_date(gone["last_was"]) if gone["last_was"][:4] != gone["last_now"][:4] else ui.long_date(gone["last_was"]).rsplit(",", 1)[0]
        lines.append(f"The review date went back from {first} to {ui.long_date(gone['last_now'])}.")
    else:
        lines.append(f"The review date is still {ui.long_date(gone['last_now'])}.")
    changed = gone["changed"]
    others = gone.get("others_changed")
    if others is None:
        lines.append(f"{len(changed)} {'company is' if len(changed) == 1 else 'companies are'} different now:" if changed else "No company's stage, attention or next step is different.")
    elif changed and others:
        # the count of the others first, so the colon is followed by the person's own companies, named below
        lines.append(f"{len(changed) + others} companies on the firm's list are different now; {len(changed)} of them {'is' if len(changed) == 1 else 'are'} yours:")
    elif changed:
        lines.append(f"{len(changed)} of your companies {'is' if len(changed) == 1 else 'are'} different now:")
    else:
        lines.append("None of your companies' stage, attention or next step is different.")
        if others:
            lines.append(f"{others} other {'company' if others == 1 else 'companies'} on the firm's list {'is' if others == 1 else 'are'} different.")
    items = [
        {"name": item["name"], "text": f"was {item['was']}, now {item['now']}." if item["was"] != item["now"] else f"still {item['now']}; its attention or next step is different."}
        for item in changed[:12]
    ]
    left = f"{len(gone['gone'])} {'company that came' if len(gone['gone']) == 1 else 'companies that came'} from those files left the list: {name_list(gone['gone'])}." if gone["gone"] else ""
    return {"title": "What went back", "text": " ".join(lines), "items": items, "more": f"And {len(changed) - 12} more." if len(changed) > 12 else "", "left": left}


def box(user: dict) -> dict | None:
    """The week's data on Today, for a person whose role adds files or starts again: the box Add new data (any
    file; dashboard/views/add_data.py), the next data package, Start again, and the line that says the review
    date moved. None for anyone else."""
    if not access.can_add(user) and not access.can_start_again(user):
        return None
    out: dict = {"package": None, "all_added": "", "package_note": "", "add": None, "start_again": None}
    if access.can_add(user):
        from dashboard import folders

        # the weekly data packages are the demonstration's: in a folder of a person's own data none is offered
        state = {"waiting": [], "found": [], "missing": [], "note": ""} if folders.own() else package_state()
        waiting = state["waiting"]
        if waiting:
            out["package"] = {"label": PACKAGE, "name": waiting[0][0], "words": package_words(waiting[0][0]), "button": ADD_PACKAGE, "busy": ADDING, "short": package_short(waiting[0][0])}
        elif state["found"] and not state["missing"]:
            out["all_added"] = ALL_ADDED
        out["package_note"] = state["note"]  # a week not in the folder, a file that is not a package, or no folder
        from dashboard.views import add_data

        out["add"] = add_data.box()
    runs = added_runs() if access.can_start_again(user) else []
    if runs:
        out["start_again"] = {
            "label": START_AGAIN,
            "text": f"{len(runs)} {'data set was' if len(runs) == 1 else 'data sets were'} added to the list. {start_again_words()}",
            "button": TAKE_ALL,
            "confirm": CONFIRM,
            "yes": YES,
            "no": NO,
        }
    info = book.manifest() if book.current_db() == book.book_db() else {}
    out["moved"] = book.moved_line(info, newest_add=True)  # only while the newest add is the one that moved it
    return out


def fresh_words(names: list[str]) -> tuple[str, str]:
    """The title of the card about added files, and what its comparison is with: files added on Open data, notes
    written on a company's page, or both."""
    from dashboard import write_back

    notes = write_back.label()
    if notes in names and len(names) > 1:
        return "New records from the files that were added and the notes written here", "before any file was added or any note was written"
    if notes in names:
        return "New records from the notes written here", "before any note was written"
    return "New records from the files that were added", "before any file was added"


def fresh_line(item: dict, review: str) -> str:
    """One company's records from the added files and what is different because of them, in plain words
    (RULES.md rule 21: it never says why a company moved)."""
    row, old = item["row"], item["before"]
    said = []
    if item["new"]:
        said.append(f"New on the list, from {name_list(item['labels'])}.")
    total = sum(kind["n"] for kind in item["counted"])
    if total:
        kinds = [
            f"{a_or_an(FILE_WORD_ONE.get(kind['kind'], 'record'))} dated {ui.long_date(kind['newest'])}"
            if kind["n"] == 1
            else f"{kind['n']} {FILE_WORDS.get(kind['kind'], 'records')}, the newest dated {ui.long_date(kind['newest'])}"
            for kind in item["counted"]
        ]
        said.append(f"{total} new {'record' if total == 1 else 'records'}: {name_list(kinds)}.")
    if item["later"]:
        n = item["later"]
        said.append(f"{n} new {'record is' if n == 1 else 'records are'} dated after {ui.long_date(review)}. {'It is' if n == 1 else 'They are'} stored and not counted on this date.")
    if old is not None:
        if "stage" in item["changed"]:
            said.append(f"It moved from {old['label']} to {row['label']}.")
        if "confidence" in item["changed"]:
            said.append(f"Confidence went from {old['confidence']} to {row['confidence']}.")
        if "title" in item["changed"]:
            said.append(f"The next step is now: {row['title'] or 'No action was chosen.'}")
        elif "who" in item["changed"]:
            said.append(f"The next step is the same, and it now names {row['who'] or 'nobody'}.")
        if not [name for name in ("stage", "confidence", "title", "who") if name in item["changed"]]:
            said.append(f"Nothing changed: it is still at {row['label']}, and the next step is the same.")
    elif not item["new"]:
        said.append(f"It is at {row['label']}.")
    return " ".join(said)
