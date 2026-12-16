"""Every settings file read strictly and checked before a start:  python -m calder_abm.check_settings

It prints one sentence for each thing it finds, then "Settings: all read." when the prototype can start, and exits 1
when it must not. The service runs the same check before it offers any page (server/__main__.py), so a setting that
matches nothing is said in the starter's window at the start, not later on a page, or never.

A stop (the start must not go on): a settings file that cannot be read, a key the tool does not read or a value that
is not of its kind (calder_abm/settings_shape.py), a date that cannot be read, a heading Today
draws, a source mapping that points at nothing or no longer reads the week's data packages, a person, role or page in
config/roles.yaml that matches nothing, built pages that are missing or incomplete. A note (the start goes on): an
account leader who owns no company on the list, the folder of data packages (a week not in it, a file in it that is
not a package, the folder itself), built pages older than their sources, a line for a switch in the key file (.env)
that was not understood and so counts as off.
"""

from __future__ import annotations

ALL_READ = "Settings: all read."
COULD_NOT = "One check of the settings could not finish ({what}: {error}). The start goes on."


def problems() -> tuple[list[str], list[str]]:
    """(stops, notes), one sentence each, in the order a person would fix them. It never raises: a check that cannot
    finish for another reason is a note, so the check itself can never stop a start that would have worked."""
    from calder_abm.config_loader import SettingsError, load_all

    try:
        load_all()  # every file, strictly: a key written twice, a tab, a file that is not there
    except SettingsError as exc:
        return [str(exc)], []  # nothing else can be checked without the settings
    stops: list[str] = []
    notes: list[str] = []
    _run("shape", lambda: _shape(notes), stops, stops, notes)
    if stops:
        return stops, notes  # a block that is not a block any more: the checks below would only fail on it
    for what, check, into in (
        ("dates", _dates, stops),
        ("today", _today, stops),
        ("mappings", _mappings, stops),
        ("roles", _roles, stops),
        ("voice", _voice, stops),
        ("look", _look, stops),
        ("trained", _trained, stops),
        ("switches", _switches, notes),
        ("packages", _packages, notes),
        ("owners", _owners, notes),
    ):
        _run(what, check, into, stops, notes)
    return stops, notes


def _run(what: str, check, into: list[str], stops: list[str], notes: list[str]) -> None:
    from calder_abm.config_loader import SettingsError
    from dashboard.book import BookError

    try:
        into.extend(check())
    except (SettingsError, BookError) as exc:  # a setting the tool cannot use: always a stop
        stops.append(str(exc))
    except Exception as exc:  # noqa: BLE001 - the check must not be what stops a start
        notes.append(COULD_NOT.format(what=what, error=f"{type(exc).__name__}: {exc}"))


def _shape(notes: list[str]) -> list[str]:
    """A key the tool does not read (a misspelt one) and a value that is not of its kind ("maybe" where true or false
    stood), in every settings file: calder_abm/settings_shape.py. A key deeper in a file is a note."""
    from calder_abm import settings_shape

    stops, more = settings_shape.problems()
    notes.extend(more)
    return stops


def _dates() -> list[str]:
    """accept_until in config/today.yaml, and CALDER_TODAY or CALDER_ACCEPT_UNTIL when they are set."""
    from dashboard.book import latest_day

    latest_day()
    return []


def _today() -> list[str]:
    """Today's headings, lines and colours (config/today.yaml, config/action_playbook.yaml)."""
    from dashboard.views.monday import words

    words()
    return []


def _switches() -> list[str]:
    """CALDER_AI_LIVE and CALDER_VOICE in the key file (.env): a line for one of them that was not understood counts
    as off, and is said here, in the window, so that it is never passed over in silence. The line is never shown."""
    from calder_abm.ai_reader import env_notes

    return env_notes()


def _voice() -> list[str]:
    """The words of the voice note in Write back (config/voice.yaml)."""
    from dashboard.views.voice import check

    check()
    return []


def _trained() -> list[str]:
    """The trained model's numbers and words (config/trained_model.yaml): a value it cannot use stops the start with one
    sentence, before a page is pressed."""
    from dashboard.trained import check

    check()
    return []


def _look() -> list[str]:
    """The theme a browser opens in (config/today.yaml, look > theme): dark or light."""
    from dashboard.views.frame import theme

    theme()
    return []


def _mappings() -> list[str]:
    from calder_abm.config_loader import load_all

    return mapping_problems(load_all()["source_mappings"]) or package_mapping_problems()


def known_words(record_type: str) -> set[str] | None:
    """The words the rules know for an export's activity type or event (calder_abm/signals.py); None: not checked."""
    from calder_abm import signals

    return {"activity": set(signals.ACTIVITY_HINTS), "proposal": set(signals.PROPOSAL_MAP), "opportunity": {"signed", *signals.LOSS_HINTS}}.get(record_type)


def mapping_problems(mappings: dict) -> list[str]:
    """config/source_mappings.yaml against itself: every alias, essential column and fee file names an export and a
    column the tool has, and every value alias a word the rules know. An alias that points at nothing used to be
    passed over in silence ("Activity Type: activity_typ" read no meeting's type, and nothing said so)."""
    from calder_abm.config_loader import no_match_text

    files = mappings.get("files") or {}
    rules = mappings.get("intake") or {}
    out: list[str] = []

    def columns_of(at: tuple, kind) -> dict | None:
        """The columns of an export, or None (and a sentence) when the settings name an export there is not."""
        if kind in files:
            return files[kind].get("columns") or {}
        out.append(no_match_text("source_mappings", at, kind, f"an export the tool reads ({', '.join(files)})"))
        return None

    def not_a_column(at: tuple, column, kind: str, columns: dict) -> None:
        out.append(no_match_text("source_mappings", at, column, f"a column of {kind} ({', '.join(columns)})"))

    for name, kind in (rules.get("file_aliases") or {}).items():
        columns_of(("intake", "file_aliases", name), kind)
    for kind, aliases in (rules.get("column_aliases") or {}).items():
        columns = columns_of(("intake", "column_aliases"), kind)
        if columns is None:
            continue
        for heading, column in (aliases or {}).items():
            if column not in columns:
                not_a_column(("intake", "column_aliases", kind, heading), column, kind, columns)
    for kind, names in (rules.get("essential") or {}).items():
        columns = columns_of(("intake", "essential"), kind)
        if columns is None:
            continue
        for name in names or []:
            if name not in columns and name not in columns.values():
                not_a_column(("intake", "essential", kind), name, kind, columns)
    for kind, aliases in (rules.get("value_aliases") or {}).items():
        if columns_of(("intake", "value_aliases"), kind) is None:
            continue
        words = known_words(files[kind].get("record_type")) or set()
        for value, word in (aliases or {}).items() if words else ():
            if word not in words:
                out.append(no_match_text("source_mappings", ("intake", "value_aliases", kind, value), word, f"a word the rules know ({', '.join(sorted(words))})"))
    for kind in rules.get("fee_files") or []:
        columns_of(("intake", "fee_files"), kind)
    return out


def package_mapping_problems() -> list[str]:
    """The week's data packages read through config/source_mappings.yaml, as the intake reads them (its dry run, which
    writes nothing): every sheet read, every heading used, every activity type and proposal event a word the rules
    know. A heading or a value alias removed from the settings used to change the demo in silence: without "Activity
    Type: activity_type", Week 1 still said "3 tables read, 5 rows used.", and Nimblepath Software no longer moved
    from Qualified to Discovery (found November 26, 2026). One sentence for each export, naming its first table."""
    import shutil
    import tempfile
    from pathlib import Path

    from calder_abm import clean, intake
    from calder_abm.config_loader import load_all, put_back

    agreed = agreed_packages()
    if not agreed:
        return []  # no package to hold the mappings to (or no list of them in the settings: any file may be one)
    mappings = load_all()["source_mappings"]
    files, rules = mappings["files"], mappings.get("intake") or {}
    with tempfile.TemporaryDirectory(prefix="calder-check-") as scratch:
        for path in agreed:
            shutil.copy(path, Path(scratch) / path.name)
        tables = [table for table in intake.screen(Path(scratch), confirmed={}) if table["table"]]
    unread: dict[str, list[str]] = {}  # what the intake says -> [tables]
    unused: dict[str, dict] = {}  # export -> {heading: [tables]}
    unknown: dict[str, dict] = {}  # export -> {value: [tables]}
    for table in tables:
        kind = table["kind"]
        if not kind:
            why = " ".join(line.split(": ", 1)[-1] for line in table["lines"]).rstrip(".") or "it is not recognised"
            unread.setdefault(why, []).append(table["name"])
            continue
        for heading in table["unused"]:
            unused.setdefault(kind, {}).setdefault(heading, []).append(table["name"])
        words = known_words(files[kind].get("record_type"))
        if not words or table["source"] is None:
            continue
        hints = {source for source, logical in (files[kind].get("columns") or {}).items() if logical == "signal_hint"}
        to_source = intake._header_map(kind, files[kind], rules)
        headings, rows, _said = table["source"].read()
        held = [heading for heading in headings if to_source.get(intake._norm_heading(heading)) in hints]
        aliases = (rules.get("value_aliases") or {}).get(kind) or {}
        for value in sorted({str(row.get(heading) or "").strip() for row in rows for heading in held} - {""}):
            if clean._alias_value(aliases, value) not in words:
                unknown.setdefault(kind, {}).setdefault(value, []).append(table["name"])
    back = put_back("source_mappings")
    said = [f"The settings file config/source_mappings.yaml does not read {_first(names)}: {why}. {back}" for why, names in unread.items()]
    return said + _said_by_export(unused, "read the heading", "of", "column_aliases") + _said_by_export(unknown, "know the value", "in", "value_aliases")


def _first(tables: list[str]) -> str:
    """The first table where something was seen, and how many more: "2026-11-16 Week 1.xlsx, sheet Meetings (and 3
    more data packages)"."""
    names = sorted(set(tables))
    more = len(names) - 1
    return names[0] + (f" (and {more} more data package{'s' if more > 1 else ''})" if more else "")


def _said_by_export(found: dict[str, dict], verb: str, where: str, block: str) -> list[str]:
    """One sentence for each export: what the settings no longer read, where it was seen first, and the block of
    config/source_mappings.yaml it is missing from."""
    from calder_abm.config_loader import put_back
    from calder_abm.intake import name_list_plain

    out = []
    for kind, items in found.items():
        many = len(items) > 1
        out.append(
            f"The settings file config/source_mappings.yaml does not {verb}{'s' if many else ''} {name_list_plain([repr(item) for item in items])} "
            f"{where} {_first([table for names in items.values() for table in names])}: {'they are' if many else 'it is'} not under intake > {block} > {kind}. "
            f"{put_back('source_mappings')}"
        )
    return out


def agreed_packages() -> list:
    """The file of every data package the settings and the folder agree on, those on the list already included."""
    from dashboard.views.today import package_files, package_folder

    folder = package_folder()
    by_name = {path.name.casefold(): path for path in folder.iterdir() if path.is_file()} if folder.is_dir() else {}
    return [by_name[name.casefold()] for name in package_files() if name.casefold() in by_name]


def _roles() -> list[str]:
    from dashboard import access

    return access.problems()


def _packages() -> list[str]:
    from dashboard.views.today import package_state

    note = package_state()["note"]
    return [note] if note else []


def _owners() -> list[str]:
    """The account leaders who own no company on the list as it is now. Nothing to say when there is no list yet:
    the starter builds it first."""
    from calder_abm.db import connect, is_current
    from dashboard import access, book

    path = book.current_db()
    if not is_current(path):
        return []
    conn = connect(path)
    try:
        owners = {row[0] for row in conn.execute("SELECT DISTINCT owner FROM accounts WHERE owner IS NOT NULL")}
    finally:
        conn.close()
    return access.owner_notes(owners)


def pages_problems() -> tuple[list[str], list[str]]:
    """The built pages (web/dist), as the service checks them: (stops, notes)."""
    from server import site

    said = site.problem()
    if said in (site.NOT_BUILT, site.NOT_WHOLE):
        return [said], []
    return [], [said] if said else []


def main(argv: list[str] | None = None) -> int:
    """--quiet: say only what stops the start (for a starter that runs the service next, which says the rest)."""
    import argparse

    parser = argparse.ArgumentParser(prog="python -m calder_abm.check_settings", description="Check every settings file before a start.")
    parser.add_argument("--quiet", action="store_true", help="print only what stops the start")
    parser.add_argument("--write-shape", action="store_true", help="after adding a key to a settings file on purpose: write calder_abm/settings_shape.json again")
    args = parser.parse_args(argv)
    if args.write_shape:
        from calder_abm import settings_shape

        print(f"Wrote {settings_shape.write().name}.")
        return 0
    stops, notes = problems()
    more_stops, more_notes = pages_problems()
    stops, notes = stops + more_stops, [] if args.quiet else notes + more_notes
    for line in stops + notes:
        print(line)
    if stops:
        return 1
    if not args.quiet:
        print(ALL_READ)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
