"""One command for a folder of supplied files. The demonstration stays untouched."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import sqlite3
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

from calder_abm import excel, linked
from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT, data_root
from calder_abm.util import long_date, norm_name, parse_date

_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# A day followed by a time of day, as CRM exports write it: 2026-03-25 14:30:00 or 2026-03-26T09:00:00Z.
_ISO_DAY_TIME = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d{1,9})?)?(?:Z|[+-]\d{2}:?\d{2})?$")
# A fee as a person types it, in US dollars: $410,000 or 410,000.00 or 410k or 1.2m. Anything else is not
# read: another currency sign would be shown as dollars, and "about 400k" is not a number.
# A cell may hold a long note: the csv module's own limit (131,072 characters) refused the whole file. A file is
# at most 25 MB (server/app.py), so this limit is never the reason a file is not read.
csv.field_size_limit(max(csv.field_size_limit(), 64 * 1024 * 1024))
# A dot before groups of exactly three digits ("410.000") may be a thousands mark (European Excel): never guessed.
_DOT_THOUSANDS = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
_FEE = re.compile(r"^(?:usd|us\$|\$)?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*([km])?\s*(?:usd)?$", re.IGNORECASE)


class IntakeError(Exception):
    """The folder cannot be run. The message is safe to print."""


class _Unreadable(Exception):
    """The file is not text this tool can read. The message is one report line."""


class _Source:
    """One table to read: a CSV file, or one worksheet of an Excel workbook."""

    def __init__(self, name: str, lookup: str, read, kind: str = "file", hint: str = ""):
        self.name = name  # what the report calls it
        self.lookup = lookup  # the file name it is looked up by among the supported export names
        self.read = read  # () -> (headings, rows, what had to be said about how it was saved)
        self.kind = kind  # "file" or "sheet", for the report's words
        self.hint = hint  # added to the line that says it was not recognised


def run(folder: Path, out: Path | None = None, keep_rows: bool = False) -> str:
    """keep_rows=True also keeps the accepted rows, one file per kind, in <out>/rows. The Open data page adds
    those rows to the one account list (dashboard/book.py)."""
    folder = folder.expanduser().resolve()
    if not folder.is_dir():
        raise IntakeError(f"The folder is not here: {folder}")
    _refuse_demo(folder)
    out = (out.expanduser().resolve() if out else folder.parent / "out")
    if out == folder or folder in out.parents:
        raise IntakeError("The output folder must sit outside the folder of supplied files.")
    cfg = load_all()
    mappings = cfg["source_mappings"]
    intake = mappings.get("intake") or {}
    files = mappings["files"]
    lines = [
        f"Folder: {folder}",
        f"Output: {out}",
        "This run did not use the demonstration files.",
        "",
        "Files",
    ]
    tables, staged, companies, links = _read_folder(folder, intake, files, confirmed_headings(folder))
    for table in tables:
        lines.extend(table["lines"])
    used = sum(len(rows) for rows in staged.values())
    if used == 0:
        raise IntakeError("\n".join(lines + ["", "No usable rows were found. Nothing was built, and no missing value was filled in."]))
    conflict = _account_id_conflict(staged.get("target_accounts.csv") or [])
    if conflict:
        raise IntakeError("\n".join(lines + ["", conflict]))
    return _publish(out, staged, files, cfg, lines, companies, keep_rows, links)


# Beside the files of one added data set: the headings a person confirmed for a table the rules did not know
# (dashboard/headings.py asks; a person says yes). A name that starts with a dot is never read as a table.
HEADINGS_FILE = ".headings.json"
# Beside a data set's result: what its files' ids were found to be (calder_abm/linked.py, record), and the
# problems to log whenever a list is built from it.
LINKS_FILE = "links.json"
# The one pair of columns a single heading may serve: a table with one date says when a thing happened, and the
# same day is taken as the day it was logged.
ONE_DATE = ("occurred_at", "received_at")


def confirmed_headings(folder: Path) -> dict:
    """The headings a person confirmed for tables in this folder: {table name: {"kind": the export it is read as,
    "columns": [[heading, column], ...], "by": who confirmed, "proposed_by": the model that proposed, or ""}}.
    Empty when the folder has none, or when the file cannot be read."""
    path = Path(folder) / HEADINGS_FILE
    if not path.is_file():
        return {}
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def headings_problem(fieldnames: list[str], given, intake: dict, files: dict) -> str:
    """Why these confirmed headings cannot be used for a table with these headings; empty when they can.
    The same check is made when a model proposes them (dashboard/headings.py) and again here, when they are read."""
    if not isinstance(given, dict) or given.get("kind") not in (intake.get("essential") or {}) or given.get("kind") not in files:
        return "the export it should be read as is not one this tool reads"
    pairs = given.get("columns")
    if not isinstance(pairs, list) or not pairs or not all(isinstance(pair, (list, tuple)) and len(pair) == 2 and all(isinstance(item, str) for item in pair) for pair in pairs):
        return "no heading was given"
    columns = files[given["kind"]]["columns"]
    by_heading: dict[str, list[str]] = {}
    for heading, column in pairs:
        if heading not in fieldnames:
            return f"the table has no heading {heading}"
        if column not in columns:
            return f"{column} is not a column of {_label(given['kind'])}"
        by_heading.setdefault(heading, []).append(column)
    targets = [column for _heading, column in pairs]
    twice = sorted({column for column in targets if targets.count(column) > 1})
    if twice:
        return f"two headings were given for {', '.join(twice)}"
    for heading, served in by_heading.items():
        if len(served) > 1 and sorted(columns[name] for name in served) != sorted(ONE_DATE):
            return f"the heading {heading} was given for more than one column"
    kept = [name for name in fieldnames if name not in by_heading]
    clash = sorted({name for name in kept if _norm_heading(name) in {_norm_heading(column) for column in targets}})
    if clash:
        return f"the table already has a heading {', '.join(clash)}"
    present = {columns[column] for column in targets}
    header_to_source = _header_map(given["kind"], files[given["kind"]], intake)
    # a heading left as it is that the settings already read as one of the given columns: two headings would then
    # stand for one column, and every row where they differ would be refused (found December 6, 2026: a model gave
    # the day a deal was opened as the day of its stage, beside the file's own close date)
    held = sorted({name for name in kept if header_to_source.get(_as(name, header_to_source)) in targets})
    if held:
        return f"the table's heading {', '.join(held)} is already read as {', '.join(sorted({header_to_source[_as(name, header_to_source)] for name in held}))}"
    present |= {columns[header_to_source[_as(name, header_to_source)]] for name in kept if _as(name, header_to_source) in header_to_source}
    essential = list((intake.get("essential") or {}).get(given["kind"], []))
    missing = [name for name in essential if _logical_name(columns, name) not in present]
    if missing:
        return f"{', '.join(missing)} is missing"
    return ""


def _with_headings(source: _Source, pairs: list) -> _Source:
    """The same table with each confirmed heading renamed to the supported column it stands for. A heading that
    serves two columns (ONE_DATE) is written twice. Nothing else about the table changes."""
    by_heading: dict[str, list[str]] = {}
    for heading, column in pairs:
        by_heading.setdefault(heading, []).append(column)

    def read():
        fieldnames, rows, said = source.read()
        names = [target for name in fieldnames for target in by_heading.get(name, [name])]
        renamed = [{target: row.get(name) for name in fieldnames for target in by_heading.get(name, [name])} for row in rows]
        return names, renamed, said

    return _Source(source.name, source.lookup, read, source.kind, source.hint)


def _read_folder(folder: Path, intake: dict, files: dict, confirmed: dict | None = None) -> tuple[list[dict], dict[str, list[dict]], list[str], dict | None]:
    """Every table in the folder as the rules read it, in order: (tables, the accepted rows by export, the companies
    named on a target list). Each table says its report lines, the export it was read as ("" when it was not read),
    how many rows were used and not used, its headings and the ones that were not used. The fourth value is what
    the files' ids were found to be, when the files point to each other by ID (None when they do not). Nothing is
    written."""
    aliases = intake.get("file_aliases") or {}
    confirmed = confirmed or {}
    tables: list[dict] = []
    staged: dict[str, list[dict]] = {}
    companies: list[str] = []
    seen_names: dict[str, str] = {}  # a company's name as normalised -> its name as first written
    linker = linked.Linker(intake, files)
    todo: list[tuple] = []
    for path in _inputs(folder):
        for source in _sources(path, intake, files):
            if isinstance(source, str):  # a line about something that is not read at all
                tables.append({"name": source[2:].split(": ", 1)[0], "lines": [source], "kind": "", "rows_used": 0, "rows_not_used": 0, "headings": [], "unused": [], "table": False, "confirmed": False, "source": None, "nearest": "", "missing": []})
                continue
            entry = {"name": source.name, "lines": [], "kind": "", "rows_used": 0, "rows_not_used": 0, "headings": [], "unused": [], "table": True, "confirmed": False, "source": source, "nearest": "", "missing": []}
            tables.append(entry)
            try:
                entry["headings"] = list(source.read()[0])
            except (_Unreadable, OSError, UnicodeDecodeError, csv.Error):
                entry["headings"] = []
            given = confirmed.get(source.name)
            canonical = ""
            recognised = False
            if given is not None:
                problem = headings_problem(entry["headings"], given, intake, files)
                if problem:
                    entry["lines"].append(f"- {source.name}: the confirmed headings do not fit this table ({problem}). It was read by the rules alone.")
                    given = None
                else:
                    canonical = given["kind"]
                    entry["confirmed"] = True
            if given is None:
                canonical = aliases.get(source.lookup, source.lookup if source.lookup in files else "")
                if not canonical and intake.get("recognise_by_headings"):
                    closest: dict = {}
                    canonical, why = _recognise(source, intake, files, closest, linker)
                    recognised = bool(canonical)
                    entry.update(closest)
                    if why:
                        entry["lines"].append(f"- {source.name}: {why}")
                if not canonical:
                    if not intake.get("recognise_by_headings"):
                        entry["lines"].append(f"- {source.name}: not a supported export name. It was not read.")
                    continue
            todo.append((entry, source, canonical, given, recognised))
    # Files that point to each other by ID (calder_abm/linked.py): the company file is read first, then the
    # contacts and the deals, so that every other row can look its company up. Files with no such heading are
    # read in the order of their names, as before.
    linker.look([(canonical, entry["headings"]) for entry, _source, canonical, _given, _recognised in todo])
    if linker.active:
        todo.sort(key=lambda item: linked.ORDER.get(item[2], len(linked.ORDER)))
    for entry, source, canonical, given, recognised in todo:
        spec = files[canonical]
        reading = _with_headings(source, given["columns"]) if given is not None else source
        accepted, notes, info = _prepare(reading, canonical, spec, intake, seen_names, companies, linker)
        first = f"- {source.name}: read as {_label(canonical)}."
        if given is not None and notes and notes[0] == first:
            said = name_list_plain([f"{heading} as {column}" for heading, column in given["columns"]])
            who = (given.get("by") or "").strip() or "a person"
            model = (given.get("proposed_by") or "").strip()
            how = f"by headings the AI proposed ({model}) and {who} confirmed" if model else f"by the headings {who} confirmed"
            notes[0] = f"- {source.name}: read as {_label(canonical)}, {how}: {said}."
        elif recognised and notes and notes[0] == first:
            notes = notes[1:]
        entry["lines"].extend(notes)
        if not info["read"] and info.get("missing"):
            entry.update({"nearest": canonical, "missing": info["missing"]})
        if info["read"]:
            entry.update({"kind": canonical, "rows_used": len(accepted), "rows_not_used": info["refused"], "unused": info["unknown"], "about": _about(accepted, spec), "first": info.get("first") or []})
            if info.get("links") is not None:
                entry["links"] = info["links"]
        staged.setdefault(canonical, []).extend(accepted)
    return tables, staged, companies, (linker.record() if linker.active else None)


def _about(rows: list[dict], spec: dict) -> list[dict]:
    """What each accepted row is about, as the list links it (calder_abm/identity.py): its company name, website,
    email and owner as written. The screening compares them with the list; it is never sent anywhere."""
    columns = spec["columns"]
    out = []
    for row in rows:
        logical = {name: str(row.get(source) or "").strip() for source, name in columns.items()}
        out.append({
            "target": spec["record_type"] == "target_account",
            "record_type": spec["record_type"],
            "account_name": logical.get("account_name") or "",
            "domain": (logical.get("domain") or "").lower(),
            "email": logical.get("email") or "",
            "owner": logical.get("owner") or "",
            # the two days the list counts a record by (dashboard/book.py count_day); the screening says a day to come
            "occurred_at": (logical.get("occurred_at") or "")[:10],
            "received_at": (logical.get("received_at") or "")[:10],
        })
    return out


def name_list_plain(items: list[str]) -> str:
    """"a", "a and b", "a, b and c"."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def screen(folder: Path, confirmed: dict | None = None) -> list[dict]:
    """What run() would read in this folder, table by table, without building or writing anything: the same
    recognition and the same row checks. confirmed: headings a person confirmed, as confirmed_headings() gives
    them; when it is left out, the folder's own are used."""
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise IntakeError(f"The folder is not here: {folder}")
    mappings = load_all()["source_mappings"]
    intake = mappings.get("intake") or {}
    tables, staged, _companies, _links = _read_folder(folder, intake, mappings["files"], confirmed_headings(folder) if confirmed is None else confirmed)
    # the check run() makes before it builds: said on the screening, so the add is not offered and then refused
    clash = _account_id_clash(staged.get("target_accounts.csv") or [])
    if clash:
        for table in tables:
            if table.get("kind") == "target_accounts.csv":
                table["clash"] = f"{clash} Give each company its own account id, then choose the file again."
                table["lines"].append(f"- {table['name']}: {table['clash']}")
    return tables


def _publish(out, staged, files, cfg, lines, companies, keep_rows: bool = False, links: dict | None = None) -> str:
    """Build beside the output folder, then replace the last result only if every step works."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".calder-intake-", dir=out.parent) as temp_name:
        temp = Path(temp_name)
        staging = temp / "in"
        built = temp / "built"
        staging.mkdir()
        built.mkdir()
        for canonical, rows in staged.items():
            _write_canonical(staging / canonical, list(files[canonical]["columns"]), rows)
        db_path = built / "calder_abm.db"
        page = built / "Calder-Hollis-Partner-View.html"
        try:
            from calder_abm.pipeline import _build
            from calder_abm.partner_view import write_partner_view

            reviews = list(cfg["scenario"]["review_dates"])
            _build(staging, db_path, "supplied", reviews, cfg, extra_issues=link_issues(links))
            write_partner_view(db_path, page)
        except Exception as exc:
            raise IntakeError(_kept_message(exc)) from exc
        final_db = out / "calder_abm.db"
        final_page = out / "Calder-Hollis-Partner-View.html"
        lines.extend(_companies(companies))
        lines.extend(_after(db_path))
        lines.extend(
            [
                "",
                "Result",
                f"- The database is {final_db}.",
                f"- The page is {final_page}.",
                "- The demonstration database and the demonstration page were not changed.",
                "- Open the page in a browser, or point the dashboard at this folder with CALDER_DATA_DIR set to the output folder.",
            ]
        )
        text = "\n".join(lines) + "\n"
        report = built / "run_report.txt"
        report.write_text(text, encoding="utf-8")
        out.mkdir(parents=True, exist_ok=True)
        try:
            from calder_abm.publish import replace_together

            pairs = [
                (db_path, final_db),
                (page, final_page),
                (report, out / "run_report.txt"),
            ]
            if keep_rows:
                pairs += [(staging / canonical, out / "rows" / canonical) for canonical in sorted(staged)]
            if links is not None:
                kept = built / LINKS_FILE
                kept.write_text(json.dumps(links, indent=1, ensure_ascii=False), encoding="utf-8")
                pairs.append((kept, out / LINKS_FILE))
            replace_together(pairs)
            if links is None and (out / LINKS_FILE).exists():
                (out / LINKS_FILE).unlink()
        except Exception as exc:
            raise IntakeError(_kept_message(exc)) from exc
        if keep_rows:
            for old in (out / "rows").glob("*.csv"):
                if old.name not in staged:
                    old.unlink()
        return text


def link_issues(links: dict | None) -> list[dict]:
    """The problems found while files were linked by ID, as rows of data_quality_issues (AGENTS.md rule 10)."""
    return [
        {"raw_id": None, "record_id": None, "issue_code": item["issue_code"], "severity": "note", "detail": item["detail"], "source_file": item.get("source_file"), "occurred_at": None}
        for item in (links or {}).get("problems") or []
    ]


def _kept_message(exc: Exception) -> str:
    if isinstance(exc, sqlite3.IntegrityError) and "account_id" in str(exc):
        detail = "Two companies use the same account id."
    else:
        detail = "The files could not be read into a new result."
    return (
        f"{detail} Nothing was replaced, and the previous result was left as it was. "
        f"({type(exc).__name__}: {exc})"
    )


def _account_id_conflict(rows: list[dict]) -> str:
    clash = _account_id_clash(rows)
    return f"{clash} Nothing was built, and the previous result was left as it was." if clash else ""


def _account_id_clash(rows: list[dict]) -> str:
    """'The account id "AB-77" is used by A and B.' for each id that two companies share, or ""."""
    names: dict[str, set[str]] = {}
    for row in rows:
        account_id = (row.get("account_id") or "").strip()
        company = (row.get("company_name") or "").strip()
        if not account_id or not company:
            continue
        names.setdefault(account_id, set()).add(company)
    problems = []
    for account_id, companies in sorted(names.items()):
        if len({norm_name(name) for name in companies}) > 1:
            shown = " and ".join(sorted(companies))
            problems.append(f'The account id "{account_id}" is used by {shown}.')
    return " ".join(problems)


def _refuse_demo(folder: Path) -> None:
    blocked = {
        (PROJECT / "data" / "raw").resolve(),
        (PROJECT / "data" / "clean").resolve(),
        (data_root() / "raw").resolve(),
        (data_root() / "clean").resolve(),
    }
    if folder in blocked:
        raise IntakeError(
            "This is the demonstration folder. Put supplied files in a different folder. "
            "The demonstration was not changed."
        )


def _inputs(folder: Path) -> list[Path]:
    return sorted(path for path in folder.iterdir() if path.is_file() and not path.name.startswith("."))


def _norm_heading(text: str) -> str:
    return " ".join(str(text or "").replace("\ufeff", "").strip().lower().split())


def _words_heading(text: str) -> str:
    """A heading with an underscore or a hyphen between its words read as a space ("close_date" as "close date")."""
    return _norm_heading(str(text or "").replace("_", " ").replace("-", " "))


def _as(name: str, table) -> str:
    """The form under which a heading is looked up in table (normalised heading -> something): as it is written or,
    when that is not there, with its underscores and hyphens read as spaces (December 6, 2026: a plain export writes
    "close_date" for "Close Date"). As written comes first, so the tool's own column names mean what they meant, and
    a heading is never read as a column only because its words are the column's name ("Activity Type" is not
    activity_type unless the settings say so)."""
    key = _norm_heading(name)
    if key in table:
        return key
    words = _words_heading(name)
    return words if words != key and words in table else key


def _header_map(canonical: str, spec: dict, intake: dict, lookup: str = "") -> dict[str, str]:
    """Normalised heading -> source column, from the canonical names and the aliases. lookup: the file's name; a
    file named under file_columns also has headings that mean a column only in a file of that name."""
    aliases = dict((intake.get("column_aliases") or {}).get(canonical, {}))
    if lookup and (intake.get("file_aliases") or {}).get(lookup) == canonical:
        aliases.update((intake.get("file_columns") or {}).get(lookup) or {})
    columns = spec["columns"]
    header_to_source = {_norm_heading(source): source for source in columns}
    for header, source in aliases.items():
        if source in columns:
            header_to_source[_norm_heading(header)] = source
    return header_to_source


def _read_table(path: Path) -> tuple[list[str], list[dict], list[str]]:
    """Headings, rows, and what had to be said about how the file was saved.

    UTF-8 is read as it is. A file that Excel on Windows saved in Windows-1252, a UTF-16 file, and a file
    whose columns are separated by semicolons or tabs are read too, and the report says so. Bytes that are
    none of these are refused with a reason instead of a crash.
    """
    raw = path.read_bytes()
    said: list[str] = []
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            text = raw.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise _Unreadable("the file is not text this tool can read. Save it as CSV UTF-8 and add it again. It was not read.") from exc
        said.append("saved as UTF-16. It was read that way.")
    elif b"\x00" in raw:
        raise _Unreadable("the file is not text this tool can read. Save it as CSV UTF-8 and add it again. It was not read.")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw.decode("cp1252")
            except UnicodeDecodeError as exc:
                raise _Unreadable("the file is not text this tool can read. Save it as CSV UTF-8 and add it again. It was not read.") from exc
            said.append("not saved as UTF-8. It was read as Windows-1252, the usual Excel format on Windows. Check any name with an accent.")
    first = text.split("\n", 1)[0]
    delimiter = ","
    if "," not in first and ";" in first:
        delimiter = ";"
        said.append("its columns are separated by semicolons. It was read that way.")
    elif "," not in first and "\t" in first:
        delimiter = "\t"
        said.append("its columns are separated by tabs. It was read that way.")
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    fieldnames = list(reader.fieldnames or [])
    return fieldnames, list(reader), said


def _sources(path: Path, intake: dict, files: dict) -> list:
    """The tables in one supplied file, in order. A CSV file is one table. An Excel workbook is one table
    for each visible worksheet. Whatever is not read at all comes back as its report line instead."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return [_Source(path.name, path.name, lambda: _read_table(path))]
    if suffix in excel.OLD_SUFFIXES:
        return [f"- {path.name}: an older Excel format. Save it as .xlsx or as CSV and add it again. It was not read."]
    if suffix not in excel.SUFFIXES:
        return [f"- {path.name}: not a supported file. Only CSV exports and Excel workbooks (.xlsx) are read. It was not read."]
    try:
        sheets = excel.read(path, int((intake.get("excel") or {}).get("max_unpacked_mb") or 200))
    except excel.WorkbookError as exc:
        return [f"- {path.name}: {exc}"]
    if not sheets:
        return [f"- {path.name}: the workbook has no worksheet. It was not read."]
    out: list = []
    for sheet in sheets:
        name = f"{path.name}, sheet {sheet['sheet']}"
        if sheet["skip"]:
            out.append(f"- {name}: {sheet['skip']}")
            continue
        table = (sheet["fieldnames"], sheet["rows"], sheet["said"])
        out.append(
            _Source(
                name,
                _sheet_lookup(sheet["sheet"], intake, files),
                lambda table=table: table,
                kind="sheet",
                hint=" On a worksheet, the headings must be in the first row that is not empty.",
            )
        )
    return out


def _sheet_lookup(title: str, intake: dict, files: dict) -> str:
    """A worksheet named like a supported export ("Meetings", "Target accounts") is looked up as that file.
    Capital letters and spaces do not matter. Any other worksheet is recognised by its headings."""

    def plain(name: str) -> str:
        return re.sub(r"[\s_]+", "_", name.strip().lower())

    wanted = plain(title) + ".csv"
    for name in list(intake.get("file_aliases") or {}) + list(files):
        if plain(name) == wanted:
            return name
    return ""


def _recognise(source: _Source, intake: dict, files: dict, detail: dict | None = None, linker=None) -> tuple[str, str]:
    """Which export kind a table of unknown name is, judged by its headings. Returns (canonical, report line).
    detail, when given, is filled with what a table that was not recognised came closest to: {"nearest": the
    export, "missing": the columns it lacks}."""
    linker = linker or linked.Linker(intake, files)
    # the exports read only among linked files (a contacts file, an email export) are candidates too
    kinds = list((intake.get("essential") or {}).keys()) + [kind for kind in linker.kinds if kind not in (intake.get("essential") or {})]
    try:
        fieldnames = source.read()[0]
    except _Unreadable as exc:
        return "", str(exc)
    except (OSError, UnicodeDecodeError, csv.Error):
        return "", "the file could not be read as CSV. It was not read."
    if not fieldnames:
        return "", "the file has no headings. It was not read."
    scored = []
    for canonical in kinds:
        spec = files.get(canonical)
        if not spec or not linker.fits(canonical, fieldnames):
            continue
        header_to_source = _header_map(canonical, spec, intake)
        mapped = [name for name in fieldnames if _as(name, header_to_source) in header_to_source]
        present = {spec["columns"][header_to_source[_as(name, header_to_source)]] for name in mapped}
        present |= linker.also_present(canonical, fieldnames, present, mapped)
        needed = linker.essential(canonical)
        essential = [_logical_name(spec["columns"], name) for name in needed]
        missing = [name for name, logical in zip(needed, essential) if logical not in present]
        scored.append((len(mapped), -len(missing), canonical, missing))
    complete = sorted([row for row in scored if not row[3]], reverse=True)
    # A table whose headings fit another export better than the one it is complete for is not read as that one.
    # A deals or an activities export always names its company, and the target list needs nothing but a company
    # name: without this, such an export with one heading the rules do not know was taken for a list of companies,
    # and its companies were added to the target list. It is now not read, and the line says what is missing.
    closer = sorted([row for row in scored if row[3] and complete and row[0] > complete[0][0]], reverse=True)
    if closer:
        best = closer[0]
        if detail is not None:
            detail.update({"nearest": best[2], "missing": list(best[3])})
        return "", f"not recognised. Its headings come closest to {_label(best[2])}, but {', '.join(best[3])} is missing. Add that heading, or map one of its headings to it in config/source_mappings.yaml. It was not read as {_label(complete[0][2])}: only {complete[0][0]} of its headings fit that."
    if complete:
        if len(complete) > 1 and complete[0][0] == complete[1][0]:
            names = " or ".join(_label(row[2]) for row in complete[:2])
            return "", f"its headings fit {names} equally well. Rename the {source.kind} to say which, or add a heading that only one has. It was not read."
        return complete[0][2], f"read as {_label(complete[0][2])}, recognised by its headings."
    nearest = sorted(scored, reverse=True)[0] if scored else None
    if detail is not None and nearest and nearest[0] > 0:
        detail.update({"nearest": nearest[2], "missing": list(nearest[3])})
    if nearest and nearest[0] > 0:
        return "", f"not recognised. Its headings come closest to {_label(nearest[2])}, but {', '.join(nearest[3])} is missing. Add that heading, or map one of its headings to it in config/source_mappings.yaml. It was not read.{source.hint}"
    return "", f"not recognised: none of its headings match a supported export. It was not read.{source.hint}"


def _prepare(path: _Source, canonical, spec, intake, seen_names, companies, linker=None) -> tuple[list[dict], list[str], dict]:
    """path is the table being read; path.name is what the report calls it (a file, or a workbook and its sheet).
    Returns the accepted rows, the report lines, and {"read": whether the table was read at all, "refused": rows
    not used, "unknown": headings not used}."""
    unread = {"read": False, "refused": 0, "unknown": []}
    linker = linker or linked.Linker(intake, {canonical: spec})
    essential = linker.essential(canonical)
    columns = spec["columns"]
    header_to_source = _header_map(canonical, spec, intake, path.lookup)
    try:
        fieldnames, raw_rows, said = path.read()
    except _Unreadable as exc:
        return [], [f"- {path.name}: {exc}"], unread
    except (OSError, csv.Error):
        return [], [f"- {path.name}: the file could not be read as CSV. It was not read."], unread
    if not fieldnames:
        return [], [f"- {path.name}: the file has no headings. It was not read."], unread
    repeated = sorted({name for name in fieldnames if name and fieldnames.count(name) > 1})
    if repeated:
        named = ", ".join(repeated)
        return [], [f"- {path.name}: the heading {named} is repeated. The {path.kind} was not read."], unread
    # the rest of this function looks headings up by their normalised form
    header_to_source = {name: header_to_source[_as(name, header_to_source)] for name in fieldnames if _as(name, header_to_source) in header_to_source}
    unknown = [name for name in fieldnames if name not in header_to_source]
    present = {columns[header_to_source[name]] for name in fieldnames if name in header_to_source}
    has_occurred = "occurred_at" in present
    present |= linker.also_present(canonical, fieldnames, present, header_to_source)
    essential_logical = [_logical_name(columns, name) for name in essential]
    missing_essential = [name for name, logical in zip(essential, essential_logical) if logical not in present]
    label = _label(canonical)
    if missing_essential:
        unread = {**unread, "missing": list(missing_essential)}
        named = ", ".join(missing_essential)
        return [], [f"- {path.name}: read as {label}. Missing {named}. The {path.kind} was not used, and nothing was filled in."], unread
    fee_missing = canonical in set(intake.get("fee_files") or []) and "fee" in columns.values() and "fee" not in present
    notes = [f"- {path.name}: read as {label}."]
    notes.extend(f"- {path.name}: {line}" for line in said)
    if fee_missing:
        notes.append(f"- {path.name}: the fee column is missing. Fees were not filled in.")
    unused_at = len(notes)  # where the unused headings are said, once it is known which ids were used
    source_of = {logical_name: source for source, logical_name in columns.items()}
    link = linker.start(path.name, canonical, fieldnames, header_to_source, source_of, label)
    accepted = []
    outcomes: dict[str, dict] = {"not_held": {}, "unknown": {}}  # an activity's outcome -> {as written: rows}
    refused = 0
    gaps: dict[str, list[int]] = {}  # what a row was missing -> [where its line stands in notes, how many rows]
    clashes: dict[str, list] = {}  # the headings that disagree -> [where its line stands, how many rows, the first row's line]
    timed = 0
    fees_read = 0
    for row in raw_rows:
        if any(str(extra or "").strip() for extra in row.get(None) or []):
            refused += 1
            notes.append(f"- {path.name}: a row has more values than the table has headings, so its columns would shift. A comma inside a value needs quotes. That row was not used.")
            continue
        values = {source: "" for source in columns}
        conflict = _heading_conflict(fieldnames, header_to_source, row, values)
        if conflict:
            refused += 1
            # the first row with its values, then a count: thousands of rows said one by one bury every other line
            # (seen December 6, 2026, with a public sales export of 8,800 deals)
            which = " and ".join(re.findall(r'(?:^the headings disagree: | and )(.+?) is "', conflict))
            if which in clashes:
                clashes[which][1] += 1
            else:
                clashes[which] = [len(notes), 1, conflict]
                notes.append(f"- {path.name}: {conflict} That row was not used.")
            continue
        logical = {logical_name: values.get(source, "") for source, logical_name in columns.items()}
        linker.fill(link, row, values, logical, has_occurred)
        # A date written with a time of day keeps its day. Nothing else about a date is worked out.
        for name in DAY_COLUMNS:
            day = _day_of_timestamp(logical.get(name) or "")
            if day and name in source_of:
                values[source_of[name]] = day
                logical[name] = day
                timed += 1
        # A fee typed with a currency sign, commas or a k/m ending is read as its number. A fee that is
        # not a number is left blank, and the report says which one.
        raw_fee = (logical.get("fee") or "").strip() if "fee" in source_of else ""
        if raw_fee:
            number = _fee_number(raw_fee)
            if number is None and _DOT_THOUSANDS.fullmatch(raw_fee):
                notes.append(f'- {path.name}: the fee "{raw_fee}" has a dot before three digits, which may mark thousands. It was left blank: write it as {raw_fee.replace(".", "")} or {raw_fee.replace(".", ",")}.')
                values[source_of["fee"]] = ""
                logical["fee"] = ""
            elif number is None:
                notes.append(f'- {path.name}: the fee "{raw_fee}" could not be read as a dollar amount. It was left blank.')
                values[source_of["fee"]] = ""
                logical["fee"] = ""
            elif number != raw_fee:
                values[source_of["fee"]] = number
                logical["fee"] = number
                fees_read += 1
        if canonical == linked.TARGETS:
            linker.keep(link, logical)
        left_out, marks = linker.link(link, row, values, logical)
        if left_out:  # by its ids; the table's lines say how many and why
            refused += 1
            linker.count(marks)
            if canonical != linked.TARGETS:
                linker.keep(link, logical)  # a contact or a deal is still looked up by its id
            continue
        reason = _row_problem(logical, essential_logical, canonical, seen_names)
        if reason:
            refused += 1
            if reason.startswith("duplicate"):
                written = logical.get("account_name") or ""
                first = seen_names.get(norm_name(written)) or written
                if first != written:
                    notes.append(f"- {path.name}: '{written}' was read as {first}, which came earlier in these files. The extra row was not used.")
                else:
                    notes.append(f"- {path.name}: {written} appeared again. The extra row was not used.")
            elif reason.startswith("date"):
                notes.append(f"- {path.name}: the date \"{reason.split(':', 1)[1]}\" is not YYYY-MM-DD. That row was not used.")
                if canonical == linked.CONTACTS:
                    linker.keep(link, logical)  # the person is not added; other rows still find their company by the contact's id
            else:
                # one line for each kind of gap, with a count (December 6, 2026: a plain sales export has hundreds of
                # deals with no day yet, and the report said the same sentence once for each)
                if reason in gaps:
                    gaps[reason][1] += 1
                else:
                    gaps[reason] = [len(notes), 1]
                    notes.append(f"- {path.name}: a row is missing {reason}. That row was not used.")
            continue
        if canonical == "target_accounts.csv":
            name = logical.get("account_name") or ""
            seen_names.setdefault(norm_name(name), name)
            companies.append(name)
        else:
            linker.keep(link, logical)
        linker.count(marks)
        linker.closed(link, logical)
        if "outcome" in source_of:
            from calder_abm import signals

            found = signals.activity_outcome(intake, canonical, logical.get("signal_hint"), logical.get("outcome"))
            if found:
                written = (logical.get("outcome") or "").strip()
                outcomes[found][written] = outcomes[found].get(written, 0) + 1
        if linker.active:
            _unknown_values(linker, link, canonical, fieldnames, header_to_source, logical, intake)
        accepted.append(values)
    if timed:
        notes.append(f"- {path.name}: {timed} {'date' if timed == 1 else 'dates'} carried a time of day. The day was kept as written and the time was dropped.")
    if fees_read:
        notes.append(f"- {path.name}: {fees_read} {'fee was' if fees_read == 1 else 'fees were'} written with a currency sign, commas or a k or m ending. The number was read.")
    for which, (at, count, first_said) in clashes.items():
        if count > 1:
            notes[at] = f"- {path.name}: in {count} rows {first_said.replace('the headings disagree: ', 'the headings disagree. The first: ', 1)} Those rows were not used."
    for reason, (at, count) in gaps.items():  # before a line is put in above them: "at" is where each stands now
        if count > 1:
            notes[at] = f"- {path.name}: {count} rows are missing {reason}. Those rows were not used."
    unknown = [name for name in unknown if name not in link["used"]]  # an id that linked a row was used
    if unknown:
        notes.insert(unused_at, f"- {path.name}: unused headings: {', '.join(unknown)}.")
    # what a person should read first (the screening leads with these): a row that is not used, and why
    first = [note for note in notes if note.endswith(("row was not used.", "extra row was not used.", "rows were not used."))]
    notes.extend(f"- {path.name}: {line}" for line in linker.lines(link))
    said = [f"- {path.name}: {line}" for line in _outcome_lines(outcomes, intake, next((name for name in fieldnames if header_to_source.get(name) == source_of.get("outcome")), "Outcome"))]
    notes.extend(said)
    first.extend(f"- {path.name}: {line}" for line in linker.lines(link, first=True))  # a row left out for its ids; a deal kept as a claim
    first.extend(said)  # a meeting that was not held makes no signal
    used_word = "row" if len(accepted) == 1 else "rows"
    refused_word = "row" if refused == 1 else "rows"
    notes.append(f"- {path.name}: {len(accepted)} {used_word} used. {refused} {refused_word} not used.")
    return accepted, notes, {"read": True, "refused": refused, "unknown": unknown, "first": first, "links": linker.summary(link) if linker.active else None}


def _outcome_lines(outcomes: dict, intake: dict, heading: str) -> list[str]:
    """What the screening and the report say about activities whose outcome says they did not take place, or says
    it in a word the settings do not know. The rows are kept and make no signal (calder_abm/signals.py)."""
    words = ((intake.get("outcomes") or {}).get("words") or {})
    out = []

    def shown(found: dict) -> str:
        return linked._names([f"'{value}' ({found[value]} {'row' if found[value] == 1 else 'rows'})" for value in found])

    found = outcomes["not_held"]
    if found:
        n = sum(found.values())
        out.append(words["not_held"].format(rows=f"{n} {'row' if n == 1 else 'rows'}", values=shown(found), They_make="It makes" if n == 1 else "They make", move="moves" if n == 1 else "move"))
    found = outcomes["unknown"]
    if found:
        n = sum(found.values())
        out.append(words["unknown"].format(heading=heading, values=shown(found), is_are="are" if len(found) > 1 else "is", Those_rows="That row" if n == 1 else "Those rows"))
    return out


def _unknown_values(linker, link: dict, canonical: str, fieldnames, header_to_source, logical: dict, intake: dict) -> None:
    """Among linked files: count each value of this row that the settings do not know, so the screening says it
    before the files are added. The build logs the same rows (UNKNOWN_ACTIVITY_TYPE and the others); nothing is
    guessed in either place."""
    from calder_abm import clean, signals

    def heading_of(source: str) -> str:
        return next((name for name in fieldnames if header_to_source.get(name) == source), "") or next(iter(link["joined"].get(source, [])), source)

    aliases = (intake.get("value_aliases") or {}).get(canonical) or {}
    if canonical == "crm_opportunities.csv":
        written = (logical.get("crm_stage") or "").strip()
        stage = clean._alias_value(intake.get("stage_aliases") or {}, written)
        closed = clean._alias_value(aliases, written) in {"signed", *signals.LOSS_HINTS}
        if written and stage not in load_all()["stage_by_id"] and not closed:
            linker.value(link, heading_of("crm_stage"), written, "stage_aliases")
        return
    known = {
        "crm_activities.csv": set(signals.ACTIVITY_HINTS),
        "proposals.csv": set(signals.PROPOSAL_MAP),
        "crm_tasks.csv": set((load_all()["source_mappings"].get("firm_activity") or {}).get("kinds") or []),
    }.get(canonical)
    written = (logical.get("signal_hint") or "").strip()
    if known is None or not written or clean._alias_value(aliases, written) in known:
        return
    column = link["source_of"]["signal_hint"]
    joined = " + ".join(link["joined"].get(column, []))
    linker.value(link, joined or heading_of(column), written, f"value_aliases > {canonical}")


def _heading_conflict(fieldnames, header_to_source, row, values) -> str:
    """Two supported headings for one field must not carry different values."""
    grouped: dict[str, list[tuple[str, str]]] = {}
    for header in fieldnames:
        if header not in header_to_source:
            continue
        source = header_to_source[header]
        grouped.setdefault(source, []).append((header, (row.get(header) or "").strip()))
    for source, pairs in grouped.items():
        distinct = []
        for _header, value in pairs:
            if value not in distinct:
                distinct.append(value)
        if len(distinct) > 1:
            shown = " and ".join(f'{header} is "{value}"' for header, value in pairs)
            return f"the headings disagree: {shown}."
        values[source] = pairs[0][1] if pairs else ""
    return ""


# Every column that holds a day is checked the same way, by the screening and by the add (they run this one
# function): the day a contact left as much as the day of a meeting. A day that is not YYYY-MM-DD refuses its row.
DAY_COLUMNS = ("occurred_at", "received_at", "left_date")


def _exact_day(raw: str) -> bool:
    text = raw.strip()
    return bool(_ISO_DAY.fullmatch(text) and parse_date(text) == text)


def _day_of_timestamp(raw: str) -> str:
    """The day of a date written as YYYY-MM-DD plus a time of day, else "".

    The day is kept exactly as written; a time zone is not applied. Every other way of writing a date
    (25/03/2026, Mar 27, 2026, 20260301) is still refused: it would have to be guessed.
    """
    match = _ISO_DAY_TIME.fullmatch(raw.strip())
    if not match:
        return ""
    day, hour, minute, second = match.group(1), int(match.group(2)), int(match.group(3)), int(match.group(4) or 0)
    if parse_date(day) != day or hour > 23 or minute > 59 or second > 59:
        return ""
    return day


def _fee_number(raw: str) -> str | None:
    """The fee as a plain number, the text unchanged when it already is one, or None when it is not a number."""
    text = raw.strip()
    if _DOT_THOUSANDS.fullmatch(text):
        return None
    try:
        if math.isfinite(float(text)):
            return text
        return None
    except ValueError:
        pass
    match = _FEE.fullmatch(text)
    if not match:
        return None
    try:
        amount = Decimal(match.group(1).replace(",", "") + (match.group(2) or ""))
    except InvalidOperation:
        return None
    amount *= {"k": 1000, "m": 1000000}.get((match.group(3) or "").lower(), 1)
    if amount == amount.to_integral_value():
        return str(int(amount))
    return format(amount.normalize(), "f")


def _logical_name(columns: dict, name: str) -> str | None:
    """Essential names in the config are source column names."""
    if name in columns:
        return columns[name]
    if name in columns.values():
        return name
    return None


def _row_problem(logical: dict, essential: list[str], canonical: str, seen_names: dict[str, str]) -> str:
    for name in essential:
        if not (logical.get(name) or "").strip():
            return name
    for name in DAY_COLUMNS:
        raw = (logical.get(name) or "").strip()
        if raw and not _exact_day(raw):
            return f"date:{raw}"
    if canonical == "target_accounts.csv":
        key = norm_name(logical.get("account_name"))
        if key and key in seen_names:
            return "duplicate"
    return ""


def _label(canonical: str) -> str:
    return {
        "target_accounts.csv": "the target list",
        "crm_opportunities.csv": "opportunities",
        "crm_activities.csv": "activities",
        "proposals.csv": "proposals",
        "notes.csv": "notes",
        "client_replies.csv": "client messages",
        "crm_tasks.csv": "tasks and calls",
        "crm_contacts.csv": "contacts",
    }.get(canonical, canonical)


def _write_canonical(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _companies(names: list[str]) -> list[str]:
    lines = ["", "Companies", f"- {len(names)} companies on the list."]
    for name in names:
        lines.append(f"- {name}")
    if not names:
        lines.append("- No company was on the target list.")
    return lines


_ISSUE_LABELS = {
    "NONSTANDARD_STATUS": "a client status was mapped, not guessed",
    "MISSING_OPPORTUNITY_ID": "a deal row had no opportunity id",
    "MISSING_CRM_STAGE": "a deal row had no stage",
    "MISSING_DATE": "a row had no usable date",
    "MISSING_LOSS_REASON": "a loss was recorded without a reason",
    "DUPLICATE_ROW": "a repeated row was not used",
    "UNRECOGNIZED_GEOGRAPHY": "a location was not a recognized country",
    "BOT_OPEN": "an email open came from a mail app or a bot, and is not counted as interest",
    "LATE_EVENT_LIST": "an event list arrived five or more days after the event",
    "UNKNOWN_COMPANY_WEB": "a website visit had no company name",
    "UNMATCHED": "a row could not be linked to a company",
    "UNMATCHED_ISP": "an internet-provider email was left unmatched",
    "UNMATCHED_PERSONAL_EMAIL": "a personal email was left unmatched",
    "FUZZY_NAME": "a company name was matched by a close spelling and marked probable",
    "NAME_READ_AS": "a company name that is not exactly a name on the list was read as that company",
    "UNREADABLE_PROFILE": "a company size on the target list could not be read as a number and was left blank",
    "NEEDS_REVIEW": "a company name was close to one on the list but not linked",
    "STALE_CONTACT": "a CRM contact is stale or has left",
    "UNKNOWN_FILE": "a file had no column map",
    "UNKNOWN_OPPORTUNITY_ID": "a record named a deal id that is not in the deal file",
    "UNKNOWN_ACTIVITY_TYPE": "an activity type the rules do not know made no signal",
    "UNKNOWN_PROPOSAL_EVENT": "a proposal event the rules do not know made no signal",
    "UNKNOWN_DEAL_STAGE": "a deal stage the rules do not know was kept as written and could not be compared with the evidence",
    "UNKNOWN_TASK_TYPE": "a task type the tool does not know was kept as written",
    "MISSING_TASK_OWNER": "a task named no one at the firm who did it",
    "LATE_TASK_ENTRY": "a task was entered two weeks or more after it was done",
    "LINK_ID_NOWHERE": "a row's company id was not in the company file",
    "LINK_COMPANY_NOT_ON_LIST": "a company in a CRM's company file was not on the list, so it was not added and its rows were left out",
    "LINK_SEVERAL_IDS": "a row held several ids in one cell, so none of them was used",
    "LINK_NAME_DISAGREES": "a row's company name was not the name its id has in the company file",
    "INFERRED_STAGE_DATE": "a deal's day is the day its record was last changed, because the export has no other",
    "MEETING_NOT_HELD": "an activity's outcome said it did not take place, so it made no signal",
    "UNKNOWN_ACTIVITY_OUTCOME": "an activity's outcome was a word the settings do not know, so it made no signal",
    "CLOSED_STAGE_NO_DAY": "a deal written as won or lost had no day for it, so it was kept as what the CRM says and moved no stage",
}
# For these, the run report also names the values, so a person knows what to map in value_aliases.
_ISSUE_VALUES = {
    "UNKNOWN_ACTIVITY_TYPE": r"The value '(.*?)' is not",
    "UNKNOWN_PROPOSAL_EVENT": r"The value '(.*?)' is not",
    "UNKNOWN_DEAL_STAGE": r"The value '(.*?)' is not",
    "UNKNOWN_OPPORTUNITY_ID": r"names deal (.*?), which",
    "UNKNOWN_TASK_TYPE": r"The value '(.*?)' is not",
}
# Only these have a place in the settings where a person can add the word.
_ISSUE_HAS_ALIAS = {"UNKNOWN_ACTIVITY_TYPE", "UNKNOWN_PROPOSAL_EVENT"}


def _after(db_path: Path) -> list[str]:
    from calder_abm.db import connect

    conn = connect(db_path)
    blanks = conn.execute(
        """
        SELECT COUNT(*) AS n FROM data_quality_issues
        WHERE issue_code = 'MISSING_PROFILE'
        """
    ).fetchone()["n"]
    counted = conn.execute(
        """
        SELECT issue_code, COUNT(*) AS n
        FROM data_quality_issues
        WHERE issue_code != 'MISSING_PROFILE'
        GROUP BY issue_code
        ORDER BY issue_code
        """
    ).fetchall()
    values: dict[str, list[str]] = {}
    for code, pattern in _ISSUE_VALUES.items():
        found = []
        for (detail,) in conn.execute("SELECT detail FROM data_quality_issues WHERE issue_code = ? ORDER BY issue_id", (code,)):
            match = re.search(pattern, detail or "")
            if match and match.group(1) not in found:
                found.append(match.group(1))
        values[code] = found
    late = after_last_review(conn)
    conn.close()
    lines = [
        "",
        "Missing",
        f"- {blanks} profile fields were blank on the target list. They were left blank.",
        "- A blank field was not filled with a guess.",
        "",
        "Logged problems",
    ]
    if late["count"]:
        lines.append(late["line"])
    if not counted:
        if not late["count"]:
            lines.append("- No other problem was logged.")
        return lines
    for row in counted:
        label = _ISSUE_LABELS.get(row["issue_code"], row["issue_code"])
        shown = values.get(row["issue_code"]) or []
        if shown:
            more = f", and {len(shown) - 5} more" if len(shown) > 5 else ""
            quoted = ", ".join(f"'{value}'" for value in shown[:5])
            hint = " If one should count, add it to value_aliases in config/source_mappings.yaml." if row["issue_code"] in _ISSUE_HAS_ALIAS else ""
            lines.append(f"- {row['n']}: {label}: {quoted}{more}.{hint}")
        else:
            lines.append(f"- {row['n']}: {label}.")
    return lines


def after_last_review(conn) -> dict:
    """Records that are dated, or arrived, after the last review date. They are stored but no page counts them:
    every page answers for one of the review dates in config/scenario.yaml, and nothing later is looked at."""
    last = conn.execute("SELECT MAX(review_date) FROM account_assessments").fetchone()[0]
    if not last:
        return {"count": 0, "last": "", "companies": [], "line": ""}
    rows = conn.execute(
        """
        SELECT COALESCE(a.account_name, r.account_name, '') AS name, COUNT(*) AS n
        FROM records r
        LEFT JOIN identity_matches m ON m.record_id = r.record_id
        LEFT JOIN accounts a ON a.account_id = m.account_id
        WHERE r.record_type NOT IN ('target_account', 'contact', 'firm_task')
          AND (substr(r.occurred_at, 1, 10) > ? OR substr(COALESCE(r.received_at, r.occurred_at), 1, 10) > ?)
        GROUP BY 1
        ORDER BY n DESC, name
        """,
        (last, last),
    ).fetchall()
    count = sum(row["n"] for row in rows)
    companies = [(row["name"] or "no company named", row["n"]) for row in rows]
    shown = ", ".join(f"{name} ({n})" for name, n in companies[:8]) + (f", and {len(companies) - 8} more" if len(companies) > 8 else "")
    line = ""
    if count:
        line = (
            f"- {count} {'record is' if count == 1 else 'records are'} dated, or arrived, after {long_date(last)}, the last review date: {shown}. "
            f"{'It was' if count == 1 else 'They were'} stored but {'is' if count == 1 else 'are'} not counted on any page, so a company can look quieter than it is. "
            "The review dates are set in config/scenario.yaml."
        )
    return {"count": count, "last": last, "companies": companies, "line": line}


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if folder is None:
        print("Usage: python -m calder_abm.intake <folder>")
        print("Example: python -m calder_abm.intake practice/inbox")
        sys.exit(1)
    try:
        print(run(folder), end="")
    except IntakeError as exc:
        print(exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
