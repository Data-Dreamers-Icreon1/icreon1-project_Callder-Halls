"""Add new data, as plain data for the page (Today): the words of the box, what the tool can read in the chosen
files before anything is added (the screening), and what the AI proposes for a table the rules do not know.

The screening is the intake's own dry run (calder_abm/intake.py, screen): the same recognition and the same row
checks as when the files are added, with nothing built and nothing written. A table the rules do not know can be
put to the model (dashboard/headings.py): it sees the headings only, answers with a choice, code checks the choice,
and the person says yes or no. Nothing here decides a stage, a step or an order.
"""

from __future__ import annotations

import re

from calder_abm import identity, intake
from calder_abm.config_loader import load_all
from calder_abm.util import norm_name
from dashboard import access, book, headings
from dashboard.views.words import name_list, plural, with_owner

TITLE = "Add new data"
CHOOSE = "Choose files"
FORMATS = "CSV or Excel"
ADD = "Add to the list"
CANCEL = "Cancel"
SCREEN_TITLE = "What the tool can read"
READ, PART, NOT_READ = "Read", "Read in part", "Not read"
ASK_NOTE = "The AI sees the headings only, never the data."
USE = "Read it this way"
NOTHING = "Nothing in these files can be read yet."
NO_HEADINGS = "Its first row looks like data, not headings. Add a row of headings and choose it again."
SHOWN = 12  # headings named on the page for a table that was not read
NOTHING_MORE = "AI: nothing more can be read from it."
NONE_OF_THEM = "AI: it is none of the exports the tool reads."
SUFFIXES = (".csv", ".xlsx", ".xlsm")
_COUNTS = re.compile(r"\d+ rows? used\. \d+ rows? not used\.")


def box() -> dict:
    """The words of the box, before a file is chosen, and what it says while it works."""
    return {
        "title": TITLE,
        "choose": CHOOSE,
        "formats": FORMATS,
        "types": list(SUFFIXES),
        "busy": {"reading": "Reading your files…", "asking": "Asking the AI…", "adding": "Adding to the list…"},
    }


def _plain(table: dict, line: str) -> str:
    """A report line without the table's name in front of it."""
    lead = f"- {table['name']}: "
    return line[len(lead) :] if line.startswith(lead) else line.lstrip("- ")


def _column_words(kind: str, columns: list[str], known: dict) -> list[str]:
    labels = (known.get(kind) or {}).get("columns") or {}
    return [(labels.get(column) or {}).get("label") or column for column in columns]


def _why_not(table: dict, known: dict) -> str:
    """One short sentence for a table the rules did not read."""
    if not table.get("table"):
        return _plain(table, table["lines"][-1]) if table.get("lines") else "It is not a table this tool reads."
    if table.get("nearest") and table.get("missing"):
        missing = name_list(_column_words(table["nearest"], table["missing"], known))
        return f"Closest to {intake._label(table['nearest'])}, but no heading says {missing}."
    if headings.first_row_is_data(table):
        return NO_HEADINGS
    if table.get("headings"):
        return "Its headings fit no export the tool knows."
    return _plain(table, table["lines"][-1]) if table.get("lines") else "It could not be read."


def _lines(table: dict) -> list[str]:
    """What the report says about a table that was read, without the lines its head already says."""
    out = []
    for line in table["lines"]:
        text = _plain(table, line)
        if text.startswith("read as ") or _COUNTS.fullmatch(text):
            continue
        out.append(_said(table, text))
    return out


_MISSING = re.compile(r"a row is missing (\w+)\. That row was not used\.")
_MISSING_MANY = re.compile(r"(\d+) rows are missing (\w+)\. Those rows were not used\.")


def _said(table: dict, text: str) -> str:
    """One report line in the page's words: the unused headings; a missing value by the column's name on the page
    (never the settings' own word for it, "occurred_at")."""
    if text.startswith("unused headings: "):
        names = text[len("unused headings: ") :].rstrip(".")
        return f"Not used: {names}."
    missing = _MISSING.fullmatch(text)
    if missing and table.get("kind"):
        label = name_list(_column_words(table["kind"], [missing.group(1)], headings.kinds()))
        return f"A row does not say {label}. That row was not used."
    many = _MISSING_MANY.fullmatch(text)
    if many and table.get("kind"):
        label = name_list(_column_words(table["kind"], [many.group(2)], headings.kinds()))
        return f"{many.group(1)} rows do not say {label}. Those rows were not used."
    return text[:1].upper() + text[1:]


def _head(table: dict, known: dict) -> str:
    label = (known.get(table["kind"]) or {}).get("label") or intake._label(table["kind"])
    used = plural(table["rows_used"], "row", "rows")
    return f"{label} · {used}" + (f", {table['rows_not_used']} not used" if table["rows_not_used"] else "")


def _state(table: dict) -> str:
    if not table.get("kind"):
        return "not_read"
    return "part" if table["rows_not_used"] or table["unused"] else "read"


def _its_headings(table: dict) -> list[str]:
    """For a table that was not read: the headings it has, which are all the AI would be sent. None for a table
    whose first row is data: that row is not repeated on the page and is never sent."""
    names = list(table.get("headings") or [])
    if not table.get("table") or not names or headings.first_row_is_data(table):
        return []
    more = f" and {len(names) - SHOWN} more" if len(names) > SHOWN else ""
    return [f"Headings: {', '.join(names[:SHOWN])}{more}."]


def table_view(table: dict, known: dict, ahead: dict | None = None) -> dict:
    """ahead: what the list will make of the table's rows (ahead()): the names it will read as another, and the
    rows about companies that are not the person's. Said on the table's lines, and given on their own too."""
    state = _state(table)
    ahead = ahead or {"read_as": [], "not_yours": ""}
    lines = _lines(table) if table.get("kind") else _its_headings(table)
    first: list[str] = []
    if table.get("kind"):
        # The page leads with what matters (asked after Daniel's week, November 28, 2026): the rows that are not
        # used and why, a deal kept as a claim, a meeting not held, a company that will not be added, and every
        # name read as another or filed under another company. Then the rest, in the page's shorter words.
        found = table.get("links") or {}
        plain = dict(zip(found.get("lines") or [], found.get("plain") or [], strict=False))
        lines = [plain.get(line, line) for line in lines]
        key = [_said(table, _plain(table, line)) for line in table.get("first") or []]
        first = [line for line in lines if line in key] + list(ahead.get("id_names") or []) + list(ahead["read_as"])
        lines = [line for line in lines if line not in first]
    else:
        lines = lines + list(ahead.get("id_names") or []) + ahead["read_as"]
    view = {
        "name": table["name"],
        "state": state,
        "word": {"read": READ, "part": PART, "not_read": NOT_READ}[state],
        "head": _head(table, known) if table.get("kind") else _why_not(table, known),
        "lines": first + lines + ([ahead["not_yours"]] if ahead["not_yours"] else []),
        "first": len(first),  # how many of the lines, from the top, are the ones to read first
        "read_as": ahead["read_as"],
        "not_yours": ahead["not_yours"],
        "ai": None,
    }
    if table.get("links"):
        # only for files that point to each other by ID (calder_abm/linked.py): how this table's rows were linked.
        # "said" are the sentences already among the lines; "names" are the rows whose company name is not the name
        # their id has, each named only to a person who looks after that company (rule 13).
        found = table["links"]
        view["links"] = {
            **{key: found[key] for key in ("rows", "by_id", "by_contact", "by_deal", "by_address", "by_name", "left_out", "heading", "inferred_date")},
            "line": next(iter(found["lines"]), ""),
            "said": list(found["lines"]),
            "names": list(ahead.get("id_names") or []),
        }
    return view


def _the_date() -> str:
    """The review date the pages show now: the last of the list in use ("" when there is no list yet)."""
    from calder_abm.db import connect
    from dashboard.queries import reviews

    try:
        conn = connect(book.current_db())
    except Exception:  # noqa: BLE001
        return ""
    try:
        dates = reviews(conn)
        return dates[-1] if dates else ""
    except Exception:  # noqa: BLE001
        return ""
    finally:
        conn.close()


def _the_list() -> list[dict]:
    """The companies on the target list the pages show now, as the rules hold them: name, website, owner."""
    from calder_abm.db import connect

    try:
        conn = connect(book.current_db())
    except Exception:  # noqa: BLE001  (no list yet: nothing can be compared, so nothing is said)
        return []
    try:
        return [dict(row) for row in conn.execute("SELECT account_name, domain, owner FROM accounts WHERE on_target_list = 1 ORDER BY account_id")]
    except Exception:  # noqa: BLE001
        return []
    finally:
        conn.close()


def ahead(tables: list[dict], user: dict | None = None) -> dict[str, dict]:
    """Before anything is added: for each table that will be read, each company name in it that the list will read
    as another name (one sentence each), and how many of its rows are about companies that are not the person's
    (one sentence, a count: never a name, AGENTS.md rule 13). Target rows are read as dashboard/book.py merges them
    (the same name apart from Inc or Corp, or the same website); every other row as calder_abm/identity.py links it.
    The rows are added all the same (rule 26). Nothing is written."""
    cfg = load_all()
    words = cfg["today"]["added_words"]
    off_list = set(cfg["scenario"]["off_list_record_types"])
    counted = user is not None and access.scope(user) == "own"
    # whose company: the cover's rule on the date the page shows now (access.looks_after), as after the add
    on = _the_date() if counted else ""
    listed = _the_list()
    by_name = {norm_name(row["account_name"]): row for row in listed if norm_name(row["account_name"])}
    by_site = {book._domain(row["domain"]): row for row in listed if row.get("domain") and book._domain(row["domain"])}
    targets = list(listed)
    found: dict[str, dict] = {table["name"]: {"read_as": [], "others": 0, "off_list": [], "review": []} for table in tables}
    # a company the files' own company list names otherwise than the list does (the same website): the files' other
    # rows that use that name are the list's company, as dashboard/book.py merges them
    as_listed: dict[str, dict] = {}

    def read_as(table: str, written: str, target: dict, probable: bool) -> None:
        if counted and not access.looks_after(user, target.get("owner"), on):
            return  # another leader's company is counted, never named
        if written and written != target["account_name"]:
            key = "will_read_as_probable" if probable else "will_read_as"
            shown = with_owner(target["account_name"], access.covered_owner(user, target, on)) if counted else target["account_name"]
            line = words[key].format(file_name=written, list_name=shown)
            if line not in found[table]["read_as"]:
                found[table]["read_as"].append(line)

    def theirs(table: str, owner: str) -> None:
        if counted and not access.looks_after(user, owner, on):
            found[table]["others"] += 1

    link_rules = (cfg["source_mappings"].get("intake") or {}).get("links") or {}
    keep_out = link_rules.get("company_not_on_list", "left_out") == "left_out"
    # in a folder of a person's own data the files' company file is the list, and a company with no owner on file is
    # the person's who started the folder (dashboard/folders.py; book.merge does the same)
    from dashboard import folders

    keep_out = keep_out and not folders.own()
    no_owner_to = folders.owner_when_none()
    no_owner: dict[str, int] = {}
    # a CRM's company file names a company that is not on the list: not added, and its rows are left out (book.merge)
    not_listed: dict[str, dict] = {}
    for table in tables:  # the companies of the files' target lists first: one on the list already, or a new one
        for row in table.get("about") or []:
            if not row["target"]:
                continue
            site = book._domain(row["domain"])
            existing = by_name.get(norm_name(row["account_name"])) or (by_site.get(site) if site else None)
            if existing:
                read_as(table["name"], row["account_name"], existing, False)
                if norm_name(row["account_name"]):
                    as_listed[norm_name(row["account_name"])] = existing
                continue  # the list's profile is kept: the row changes nothing
            crm_id = ((table.get("links") or {}).get("company_ids") or {}).get(row["account_name"])
            if keep_out and crm_id and norm_name(row["account_name"]):
                not_listed.setdefault(norm_name(row["account_name"]), {"name": row["account_name"], "id": crm_id, "rows": 0, "table": table["name"], "row": row})
                continue
            new = {"account_name": row["account_name"], "domain": row["domain"], "owner": row["owner"] or no_owner_to}
            if no_owner_to and not row["owner"]:
                no_owner[table["name"]] = no_owner.get(table["name"], 0) + 1
            targets.append(new)
            by_name[norm_name(new["account_name"])] = new
            if site:
                by_site[site] = new
            theirs(table["name"], new["owner"])
    for table in tables:  # then every other row, linked as the build will link it
        rows = []
        for row in table.get("about") or []:
            if row["target"]:
                continue
            if norm_name(row["account_name"]) in not_listed:
                not_listed[norm_name(row["account_name"])]["rows"] += 1
                continue
            rows.append(row)
        # among files linked by ID, a row carries its company's name as the company file writes it: that name is
        # the list's company (said once, on the company file), not a name of its own to match again
        through = [norm_name(row["account_name"]) in as_listed and bool(table.get("links")) for row in rows]
        asked = [{**row, "account_name": as_listed[norm_name(row["account_name"])]["account_name"]} if known else row for row, known in zip(rows, through, strict=True)]
        for row, known, link in zip(rows, through, identity.preview(asked, targets, cfg), strict=True):
            if link["target"] is not None:
                if not known:
                    read_as(table["name"], row["account_name"], link["target"], link["confidence"] == "probable")
                theirs(table["name"], link["target"]["owner"])
            elif link["confidence"] == "unmatched" and row["record_type"] in off_list and norm_name(row["account_name"]):
                theirs(table["name"], "")  # a company off the target list: nobody's, seen by management only
                if row["account_name"].strip() not in found[table["name"]]["off_list"]:
                    found[table["name"]]["off_list"].append(row["account_name"].strip())
            elif link["confidence"] == "review" and row["account_name"].strip() and row["account_name"].strip() not in found[table["name"]]["review"]:
                found[table["name"]]["review"].append(row["account_name"].strip())
    # Files linked by ID: a row whose company name is not the name its id has in the company file. The id was used
    # (or the name, by the setting); the sentence names both, only to a person who looks after the company.
    link_words = (cfg["source_mappings"].get("intake") or {}).get("links", {}).get("words") or {}
    id_names: dict[str, list[str]] = {table["name"]: [] for table in tables}

    def mine(company: dict | None) -> bool:
        return company is not None and not (counted and not access.looks_after(user, company.get("owner"), on))

    def shown(company: dict) -> str:
        return with_owner(company["account_name"], access.covered_owner(user, company, on)) if counted else company["account_name"]

    def some(n: int) -> dict:
        return {
            "rows": f"{n} {'row' if n == 1 else 'rows'}", "is_are": "is" if n == 1 else "are", "their": "its" if n == 1 else "their",
            "carry": "carries" if n == 1 else "carry", "They_were": "It was" if n == 1 else "They were",
        }

    for table in tables:
        others: dict[tuple, int] = {}  # named for another leader's company, filed under the person's own
        elsewhere: dict[str, int] = {}  # named for the person's own company, filed under one that is not theirs
        for item in (table.get("links") or {}).get("disagree") or []:
            listed = as_listed.get(norm_name(item["listed"])) or by_name.get(norm_name(item["listed"]))
            named = as_listed.get(norm_name(item["written"])) or by_name.get(norm_name(item["written"]))
            if not mine(listed):
                # the id is another leader's company, or nobody's: it is counted in the table's own line. When the
                # row names one of the person's own companies, they are told it did not go there (never where).
                if mine(named):
                    elsewhere[shown(named)] = elsewhere.get(shown(named), 0) + 1
                continue
            if norm_name(item["written"]) == norm_name(listed["account_name"]):
                continue  # the row writes the list's own name; only the company file writes it otherwise
            if named is not None and not mine(named):
                others[(shown(listed), item["id"])] = others.get((shown(listed), item["id"]), 0) + 1
                continue  # the written name is a company the person may not see: said, never named
            line = link_words.get("disagree_one", "").format(written=item["written"], listed=shown(listed), id=item["id"])
            if line and line not in id_names[table["name"]]:
                id_names[table["name"]].append(line)
        for (name, external), n in others.items():
            id_names[table["name"]].append(link_words["disagree_other_name"].format(listed=name, id=external, **some(n)))
        for name, n in elsewhere.items():
            id_names[table["name"]].append(link_words["disagree_elsewhere"].format(written=name, **some(n)))
    # said on the company file's lines: each company that will not be added, with how many rows go with it, and the
    # closest name among the person's own companies (a probable match by the list's own test), when there is one
    left = {table["name"]: [] for table in tables}
    for item in not_listed.values():
        near = identity.preview([item["row"]], targets, cfg)[0]["target"]
        close = link_words["not_on_list_close"].format(listed=shown(near)) if near is not None and mine(near) else ""
        left[item["table"]].append(link_words["not_on_list"].format(name=item["name"], id=item["id"], rows=f"{item['rows']} {'row' if item['rows'] == 1 else 'rows'}", close=close))
    for name, lines in left.items():
        id_names[name] = lines + id_names[name]
    # rows whose day has not come: the list stores them and does not count them (rule 24, dashboard/book.py)
    from calder_abm.util import long_date

    cap = book.latest_day(cfg)
    held: dict[str, int] = {}
    for table in tables:
        if table.get("kind") in (book.TARGETS, book.TASKS):
            continue
        held[table["name"]] = sum(1 for row in table.get("about") or [] if book.count_day(row.get("occurred_at") or "", row.get("received_at") or "") > cap)
    out = {}
    for name, item in found.items():
        rows = item["others"]
        say = words["will_not_yours_one"] if rows == 1 else words["will_not_yours_many"].format(rows=rows) if rows else ""
        from dashboard.views.today import _some

        if held.get(name):  # said before the add too (it was said only after it: finding D13)
            n = held[name]
            id_names[name].append(words["will_held_one"].format(day=long_date(cap)) if n == 1 else words["will_held_many"].format(rows=n, day=long_date(cap)))
        for key in ("off_list", "review"):  # the names in the person's own file that are on no company on the list
            names = item[key]
            if names:
                said = name_list([f"'{one}'" for one in names])
                id_names[name].append(words["will_" + key].format(names=said, **_some(len(names))))
        if no_owner.get(name):
            n = no_owner[name]
            id_names[name].append(cfg["today"]["folders"]["owner_note"].format(count="1 company" if n == 1 else f"{n} companies"))
        out[name] = {"read_as": item["read_as"], "not_yours": say, "id_names": id_names[name]}
    return out


def proposal_view(table: dict, given: dict, after: dict, known: dict, saved: bool, model: str) -> dict:
    """What the model proposes for one table, in the page's words, and what the rules would then read."""
    kind = known[given["kind"]]
    by_heading: dict[str, list[str]] = {}
    for heading, column in given["columns"]:
        by_heading.setdefault(heading, []).append(column)
    pairs = [{"heading": heading, "label": name_list(_column_words(given["kind"], columns, known))} for heading, columns in by_heading.items()]
    left = [heading for heading in table["headings"] if heading not in by_heading]
    return {
        "head": f"AI reads it as {kind['label']}",
        "from": headings.settings()["words"]["saved"] if saved else model,
        "pairs": pairs,
        "unused": f"Not used: {name_list(left)}." if left else "",
        "result": _head(after, known) if after.get("kind") else _why_not(after, known),
        "lines": [line for line in _lines(after) if not line.startswith("Not used: ")] if after.get("kind") else [],
        "use": USE,
        "given": {"kind": given["kind"], "columns": given["columns"], "seal": headings.seal(table["name"], table["headings"], given)},
    }


def _reads_more(before: dict, after: dict) -> bool:
    """Does the proposal change what is read from this table? One that changes nothing is not offered, and neither
    is one that would use fewer rows of a table the rules already read (December 6, 2026: a proposal for a deals
    file of 8,800 rows would have left most of them out)."""
    if before.get("kind") and after["rows_used"] < before["rows_used"]:
        return False
    return (before.get("kind"), before["rows_used"], before["rows_not_used"], list(before["unused"])) != (after.get("kind"), after["rows_used"], after["rows_not_used"], list(after["unused"]))


def screening(tables: list[dict], found: dict | None = None, after: list[dict] | None = None, user: dict | None = None) -> dict:
    """The page model of the screening. tables: intake.screen() of the chosen files. found: what
    headings.propose() returned, when the model was asked or a saved answer fits. after: intake.screen() of the
    same files with the proposals applied. user: the person adding, for the rows about companies not theirs."""
    known = headings.kinds()
    seen = ahead(tables, user)
    views = [table_view(table, known, seen.get(table["name"])) for table in tables]
    proposals = (found or {}).get("proposals") or {}
    by_name = {table["name"]: table for table in (after or [])}
    words = headings.settings()["words"]
    answered = set(proposals) | set((found or {}).get("none") or []) | set((found or {}).get("same") or [])
    quiet = {"from": "", "pairs": [], "unused": "", "result": "", "lines": [], "use": "", "given": None}
    for table, view in zip(tables, views, strict=True):
        then = by_name.get(table["name"], table)
        if table["name"] in proposals and _reads_more(table, then):
            view["ai"] = proposal_view(table, proposals[table["name"]], then, known, bool((found or {}).get("saved")), (found or {}).get("model") or "")
        elif table["name"] in proposals or table["name"] in ((found or {}).get("same") or []):
            view["ai"] = {"head": NOTHING_MORE, **quiet}
        elif table["name"] in ((found or {}).get("none") or []):
            view["ai"] = {"head": NONE_OF_THEM, **quiet}
    # a table read with no usable row adds nothing, and the add refuses every file when two companies share an id
    readable = [table for table in tables if table.get("kind") and table["rows_used"]]
    clash = next((table["clash"] for table in tables if table.get("clash")), "")
    usable = not clash and (bool(readable) or any(view["ai"] and view["ai"]["given"] for view in views))
    link_words = (load_all()["source_mappings"].get("intake") or {}).get("links", {}).get("words") or {}
    not_used = sum(table.get("rows_not_used") or 0 for table in tables if table.get("kind"))
    check = ""
    if any(view["first"] for view in views):
        check = link_words["check_first"].format(rows=plural(not_used, "row", "rows")) if not_used else link_words["check_first_none"]
    out: dict = {
        "title": SCREEN_TITLE,
        "check": check,  # one sentence above the files: what to read first
        "tables": views,
        "ask": None,
        "no_ai": "",
        "problem": "",
        "add": {"button": ADD, "cancel": CANCEL, "ready": usable, "why": "" if usable else clash or NOTHING},
    }
    # a call that failed, or an answer that failed the check: the one plain sentence headings.propose wrote for it
    if found is not None and found.get("status") == "failed":
        out["problem"] = found.get("why") or words["cannot"]
    elif found is not None and found.get("status") == "unavailable" and found.get("why") and (found.get("calls") or found.get("asked")):
        out["problem"] = found["why"]
    waiting = [table for table in headings.asked(tables) if table["name"] not in answered]
    if waiting and not out["problem"]:
        state = headings.state()
        if state["ready"]:
            cost = headings.estimate(waiting)["cost"]
            price = f"about ${cost:.3f}" if cost >= 0.0005 else "under $0.001"
            what = "it" if len(waiting) == 1 else f"{len(waiting)} of them"
            out["ask"] = {"button": f"Ask AI how to read {what} ({price})", "note": ASK_NOTE, "cost": price}
        else:
            from dashboard.ask import saved_only

            out["no_ai"] = saved_only() or "The AI can propose how to read " + ("it" if len(waiting) == 1 else "them") + ", but no key is on this computer."
    return out
