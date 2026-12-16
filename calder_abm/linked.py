"""Files that point to each other by ID: a CRM export (HubSpot, Salesforce) is several files, and a row names its
company by the company's id, not by its name.

The intake (calder_abm/intake.py) reads the company file first and hands every other row to the Linker here. A
row is linked by its company's id, or through its contact's or its deal's id, and only by the company's name when
it carries no id. The company file's own companies are matched to the list as every company file is (the same
name, or the same website: confident only, AGENTS.md rule 7), so an id never makes a probable match.

Nothing is guessed. An id that is not in the files, and an id and a name that disagree, are counted, said in the
report and the screening, and logged (rule 10). Which wins, and what happens to a row whose id points nowhere, are
settings (config/source_mappings.yaml, intake > links). The headings, the values and the words are there too (rule 9).
"""

from __future__ import annotations

import re

from calder_abm.util import norm_name

TARGETS, CONTACTS, OPPS, REPLIES = "target_accounts.csv", "crm_contacts.csv", "crm_opportunities.csv", "client_replies.csv"
ORDER = {TARGETS: 0, CONTACTS: 1, OPPS: 2}  # the files that are looked up in, before the files that look up
_SF = re.compile(r"^[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?$")
_SF_SUFFIX = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"
SHOWN = 5  # ids or values named in one sentence


def _norm(text) -> str:
    return " ".join(str(text or "").replace("﻿", "").strip().lower().split())


def _words(text) -> str:
    """A heading with an underscore or a hyphen between its words read as a space ("engage_date" as "engage date")."""
    return _norm(str(text or "").replace("_", " ").replace("-", " "))


def _value(text) -> str:
    return " ".join(str(text or "").lower().replace("_", " ").replace("-", " ").replace("/", " ").split())


def id_key(value) -> str:
    """An id as it is compared. A Salesforce id is written with 15 characters (a report) or 18 (an export): the
    last three of the 18 are worked out from the capitals of the first 15, and only an id whose last three fit is
    cut to 15. Every other id is compared exactly as written."""
    text = str(value or "").strip()
    if len(text) == 18 and _SF.fullmatch(text):
        suffix = ""
        for start in (0, 5, 10):
            suffix += _SF_SUFFIX[sum(1 << index for index, char in enumerate(text[start : start + 5]) if char.isupper())]
        if suffix == text[15:].upper():
            return text[:15]
    return text


_SEVERAL = re.compile(r"[;,|]")


def _ids(value) -> list[str]:
    """The ids written in one cell. HubSpot writes several associated ids in one cell, separated by semicolons (a
    comma or a bar is read the same way). The same id written twice is one id."""
    out: list[str] = []
    for part in _SEVERAL.split(str(value or "")):
        part = part.strip()
        if part and id_key(part) not in {id_key(item) for item in out}:
            out.append(part)
    return out


def _one_id(value) -> str:
    """The id in a cell that holds exactly one, else "". A cell with several is never read as its first: which
    one is meant is not in the file (Linker.link counts and logs such a row)."""
    found = _ids(value)
    return found[0] if len(found) == 1 else ""


class _Lines(list):
    """The sentences about one table. first(): a sentence a person should read first. With only_first, every other
    sentence is dropped, so one pass of Linker.lines gives either list in the same order."""

    def __init__(self, only_first: bool = False):
        super().__init__()
        self.only_first = only_first

    def first(self, line: str) -> None:
        super().append(line)

    def append(self, line: str) -> None:
        if not self.only_first:
            super().append(line)

    def extend(self, lines) -> None:
        if not self.only_first:
            super().extend(lines)


def _shown(heading) -> str:
    """A heading as a sentence says it: without the spaces a file may carry around or inside it."""
    return " ".join(str(heading or "").split())


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _names(items: list[str]) -> str:
    more = f", and {len(items) - SHOWN} more" if len(items) > SHOWN else ""
    return ", ".join(items[:SHOWN]) + more


class Linker:
    """One for each folder read. The intake reads the tables in the order of ORDER and tells the Linker each row."""

    def __init__(self, intake: dict, files: dict):
        self.rules = intake.get("links") or {}
        self.intake = intake
        self.files = files
        self.words = self.rules.get("words") or {}
        self.refs = {role: [_norm(name) for name in names or []] for role, names in (self.rules.get("refs") or {}).items()}
        # the tool's own column names (account_id, opportunity_id): never read as a CRM's heading of the same words
        self.own = {_norm(column) for spec in files.values() for column in spec.get("columns") or {}}
        self.kinds = dict(self.rules.get("kinds") or {})
        self.active = False  # do these files point to each other at all?
        self.system = ""
        # Are these a CRM's export: was a heading only a CRM writes among them (links > systems, links > refs)? The
        # tool's own contacts file and client messages file make a set "linked" too (links > kinds), and are none.
        self.crm = False
        self.has = {TARGETS: False, CONTACTS: False, OPPS: False}  # was a file of this kind read?
        self.companies: dict[str, dict] = {}  # id -> {"id", "name"}
        self.contacts: dict[str, dict] = {}  # id -> {"name", "role", "email", "company"}
        self.by_email: dict[str, str] = {}
        self.deals: dict[str, dict] = {}  # id -> {"id", "company"}
        self.tables: dict[str, dict] = {}
        self.problems: list[dict] = []  # for data_quality_issues: {"issue_code", "detail", "source_file"}

    # ------------------------------------------------------------------ what a table's headings are

    def _have(self, fieldnames) -> dict[str, str]:
        """{heading as it is compared: heading as written}. A heading written with underscores or hyphens is also found
        by its words ("close_date" by "close date"; December 6, 2026: a plain export writes its headings that way),
        unless it is one of the tool's own column names or another heading already has those words."""
        have = {_norm(name): name for name in fieldnames}
        for name in fieldnames:
            if _norm(name) not in self.own:
                have.setdefault(_words(name), name)
        return have

    def essential(self, canonical: str) -> list[str]:
        return list((self.intake.get("essential") or {}).get(canonical) or self.kinds.get(canonical) or [])

    def joined(self, canonical: str, fieldnames: list[str]) -> dict[str, list[str]]:
        """{column: [heading, heading]} for each column this table writes in two headings."""
        have = self._have(fieldnames)
        out = {}
        for column, choices in ((self.rules.get("joined") or {}).get(canonical) or {}).items():
            for parts in choices:
                if all(_norm(part) in have for part in parts):
                    out[column] = [have[_norm(part)] for part in parts]
                    break
        return out

    def ref_headings(self, canonical: str, fieldnames: list[str], mapped) -> dict[str, list[str]]:
        """The headings of this table that hold another record's id, by what they point to. A heading the table's own
        columns already use (the company file's own id) is not a reference."""
        out: dict[str, list[str]] = {"company": [], "contact": [], "deal": [], "any": []}
        own = {TARGETS: "company", CONTACTS: "contact", OPPS: "deal"}.get(canonical)
        for name in fieldnames:
            if name in mapped:
                continue
            for role, names in self.refs.items():
                if role != own and role in out and (_norm(name) in names or (_norm(name) not in self.own and _words(name) in names)):
                    out[role].append(name)
        return out

    def email_headings(self, fieldnames: list[str]) -> dict[str, str]:
        rules = self.rules.get("email") or {}
        have = self._have(fieldnames)
        out = {}
        for role in ("from", "from_name", "to", "direction"):
            for name in rules.get(role) or []:
                if _norm(name) in have:
                    out[role] = have[_norm(name)]
                    break
        return out

    def stage_day(self, canonical: str, present: set) -> bool:
        """A deals table with the day it was last changed and no day for its stage, read under the setting."""
        rule = self.intake.get("stage_date") or {}
        return canonical == OPPS and rule.get("only_last_modified") == "no_later_than" and "received_at" in present and "occurred_at" not in present

    def also_present(self, canonical: str, fieldnames: list[str], present: set, mapped) -> set:
        """The columns a table has without a heading of their own: a value written in two headings, the company
        (through an id), and the day of a stage (the day the deal was last changed, under the setting)."""
        extra = {self.files[canonical]["columns"].get(column, column) for column in self.joined(canonical, fieldnames)}
        refs = self.ref_headings(canonical, fieldnames, mapped)
        through_deal = canonical not in (TARGETS, OPPS) and "opportunity_id" in present
        if canonical != TARGETS and (any(refs.values()) or through_deal or (canonical == REPLIES and "from" in self.email_headings(fieldnames))):
            extra.add("account_name")
        if self.stage_day(canonical, present):
            extra.add("occurred_at")
        # a plain deals export (one row a deal): the day the deal was opened stands for the day of an open deal's
        # stage, and with no heading for the day a row was entered, a row counts from the day it happened
        rule = self.intake.get("stage_date") or {}
        if canonical == OPPS and self._start_heading(fieldnames, mapped):
            extra.add("occurred_at")
        if canonical == OPPS and rule.get("no_logged_day") == "same_day" and "received_at" not in present and ("occurred_at" in present or "occurred_at" in extra):
            extra.add("received_at")
        return extra

    def _start_heading(self, fieldnames: list[str], mapped) -> str:
        """The heading of a deals table that says the day a deal was opened (stage_date > start_date_headings)."""
        starts = {_norm(name) for name in (self.intake.get("stage_date") or {}).get("start_date_headings") or []}
        return next((name for name in fieldnames if name not in mapped and (_norm(name) in starts or _words(name) in starts)), "")

    def fits(self, canonical: str, fieldnames: list[str]) -> bool:
        """May a table of unknown name be read as this export at all? An email export must say who sent it."""
        if canonical == REPLIES and canonical in self.kinds:
            return "from" in self.email_headings(fieldnames)
        return True

    def look(self, tables: list[tuple[str, list[str]]]) -> None:
        """Before any row is read: do these tables point to each other, and which system wrote them."""
        for canonical, fieldnames in tables:
            names = set(self._have(fieldnames))
            pointed = any(name in listed for listed in self.refs.values() for name in names)
            if canonical in self.kinds or pointed:
                self.active = True
            for system, marks in (self.rules.get("systems") or {}).items():
                if not self.system and any(_norm(mark) in names for mark in marks or []):
                    self.system = system
            if pointed or self.system:
                self.crm = True

    # ------------------------------------------------------------------ one table

    def start(self, table: str, canonical: str, fieldnames: list[str], mapped: dict[str, str], source_of: dict, label: str) -> dict:
        """mapped: heading -> the export's column it is read as. source_of: logical name -> the export's column."""
        state = {
            "table": table, "kind": canonical, "label": label, "source_of": source_of,
            "refs": self.ref_headings(canonical, fieldnames, mapped), "joined": self.joined(canonical, fieldnames),
            "email": self.email_headings(fieldnames) if canonical == REPLIES else {},
            "stage_day": False, "closed_claims": 0, "currency": "", "used": set(),
            "rows": 0, "by_id": 0, "by_contact": 0, "by_deal": 0, "by_address": 0, "by_name": 0, "left_out": 0,
            "heading": "", "nowhere": {}, "nowhere_used": {}, "nowhere_other": {}, "several": {}, "several_other": {}, "disagree": [], "no_company": 0, "from_firm": 0,
            "no_direction": {}, "person": 0, "other_currency": {}, "values": {}, "no_file": "",
            "deal_heading": next((name for name, source in mapped.items() if source == source_of.get("opportunity_id")), ""),
            "changed_heading": next((name for name, source in mapped.items() if source == source_of.get("received_at")), ""),
            "expected_close": 0,
        }
        rule = self.intake.get("stage_date") or {}
        state["start_heading"] = self._start_heading(fieldnames, mapped) if canonical == OPPS else ""
        state["same_day"] = canonical == OPPS and rule.get("no_logged_day") == "same_day" and not state["changed_heading"]
        state["opened"] = state["same_day_rows"] = 0
        close = {_norm(name) for name in (self.intake.get("stage_date") or {}).get("close_date_headings") or []}
        # only where the export also says when the deal was last changed: without that day the row is read as before
        state["close_heading"] = next((name for name, source in mapped.items() if canonical == OPPS and state["changed_heading"] and source == source_of.get("occurred_at") and (_norm(name) in close or _words(name) in close)), "")
        have = self._have(fieldnames)
        for name in (self.rules.get("currency") or {}).get("headings") or []:
            if _norm(name) in have and have[_norm(name)] not in mapped:
                state["currency"] = have[_norm(name)]
                break
        self.tables[table] = state
        if canonical in self.has:
            self.has[canonical] = True
        return state

    def fill(self, state: dict, row: dict, values: dict, logical: dict, has_occurred: bool) -> None:
        """Before the row is checked: the values written in two headings, and the day of a stage."""
        source_of = state["source_of"]
        for column, parts in state["joined"].items():
            name = self.files[state["kind"]]["columns"].get(column, column)
            text = " ".join(str(row.get(part) or "").strip() for part in parts).strip()
            if text and not (logical.get(name) or "").strip():
                logical[name] = text
                values[source_of[name]] = text
                state["used"].update(parts)
        if state["kind"] == OPPS and state["close_heading"] and (logical.get("occurred_at") or "").strip() and not self._is_closed(logical):
            # A "Close Date" on a deal that is not won or lost is the day it is expected to close: nothing happened
            # that day, so it is not the day of the stage (and a day next year would hold the row back unseen).
            logical["occurred_at"] = ""
            values[source_of["occurred_at"]] = ""
            state["expected_close"] += 1
            has_occurred = False
        if state["kind"] == OPPS and not has_occurred and (self.intake.get("stage_date") or {}).get("only_last_modified") == "no_later_than":
            day = (logical.get("received_at") or "").strip()
            if day:
                logical["occurred_at"] = day
                values[source_of["occurred_at"]] = day
                if "date_basis" in source_of:
                    values[source_of["date_basis"]] = "last_modified"
                    logical["date_basis"] = "last_modified"
                state["stage_day"] = True
        if state["kind"] == OPPS and state.get("start_heading") and not (logical.get("occurred_at") or "").strip():
            # no day for the stage on this row (a deal not closed has no close date): it counts from the day the
            # deal was opened, which is not the day its stage began, so what it says is Inferred
            day = str(row.get(state["start_heading"]) or "").strip()
            if day:
                logical["occurred_at"] = day
                values[source_of["occurred_at"]] = day
                if "date_basis" in source_of:
                    values[source_of["date_basis"]] = "opened"
                    logical["date_basis"] = "opened"
                state["opened"] += 1
                state["used"].add(state["start_heading"])
        if state["kind"] == OPPS and state.get("same_day") and not (logical.get("received_at") or "").strip():
            # the export has no heading for the day a row was entered: the row counts from the day it happened
            day = (logical.get("occurred_at") or "").strip()
            if day:
                logical["received_at"] = day
                values[source_of["received_at"]] = day
                state["same_day_rows"] += 1

    def link(self, state: dict, row: dict, values: dict, logical: dict) -> tuple[str, list]:
        """Link one row to its company. Returns ("" when the row goes on, or why it is left out; what to count).
        The row's company name, person, title and deal id are written into it as the files say them. Nothing is
        counted here: the intake calls count() once it knows the row is used, or left out for its ids, so a row
        refused for another reason (no day) is in no count."""
        marks: list = []

        def count(key: str, n: int = 1) -> None:
            marks.append(lambda: state.__setitem__(key, state[key] + n))

        def listed(key: str, heading: str, raw: str) -> None:
            marks.append(lambda: state[key].setdefault(heading, []).append(raw))
        kind, source_of, refs = state["kind"], state["source_of"], state["refs"]
        if kind == TARGETS:
            return "", marks

        def put(name: str, text: str) -> None:
            if name in source_of:
                logical[name] = text
                values[source_of[name]] = text

        if kind == REPLIES:
            reason = self._direction(state, row, marks)
            if reason:
                return reason, marks
        if state["currency"]:
            written_currency = written = str(row.get(state["currency"]) or "").strip()
            dollars = {_norm(item) for item in (self.rules.get("currency") or {}).get("dollars") or [""]}
            if _norm(written) not in dollars and (logical.get("fee") or "").strip():
                put("fee", "")
                marks.append(lambda: state["other_currency"].__setitem__(written_currency, state["other_currency"].get(written_currency, 0) + 1))
            state["used"].add(state["currency"])

        written = (logical.get("account_name") or "").strip()
        # Several ids in one cell: which one is meant is not in the file, so none is used. A row with several
        # company ids is left out; several contact or deal ids are not used and the row is linked another way.
        # Both are counted, said and logged (LINK_SEVERAL_IDS, rule 10).
        if self.has[TARGETS]:
            for heading in refs["company"]:
                found = _ids(row.get(heading))
                if len(found) > 1:
                    state["used"].add(heading)
                    several = {
                        "issue_code": "LINK_SEVERAL_IDS", "source_file": state["table"],
                        "detail": f"In {state['table']}, a row's {heading} holds several ids ({'; '.join(found)}). Which company is meant is not in the file, so the row was not used.",
                    }
                    marks.append(lambda: (state["several"].setdefault(heading, []).append("; ".join(found)), self.problems.append(several)))
                    count("rows"), count("left_out")
                    return "several", marks
        for role in ("any", "contact", "deal"):
            for heading in refs[role]:
                found = _ids(row.get(heading))
                if len(found) > 1 and (self.has[TARGETS] or self.has[CONTACTS] or self.has[OPPS]):
                    state["used"].add(heading)
                    other = {
                        "issue_code": "LINK_SEVERAL_IDS", "source_file": state["table"],
                        "detail": f"In {state['table']}, a row's {heading} holds several ids ({'; '.join(found)}). Which one is meant is not in the file, so none was used.",
                    }
                    marks.append(lambda heading=heading, found=found, other=other: (state["several_other"].setdefault(heading, []).append("; ".join(found)), self.problems.append(other)))
        company = None  # the company file's row
        how, by = "", ""
        nowhere_company = nowhere_heading = ""
        # 1. the company's own id
        for heading in refs["company"]:
            raw = _one_id(row.get(heading))
            if not raw:
                continue
            if not self.has[TARGETS]:
                state["no_file"] = state["no_file"] or heading
                break
            state["used"].add(heading)
            found = self.companies.get(id_key(raw))
            if found:
                company, how, by = found, "by_id", heading
            else:
                nowhere_company, nowhere_heading = raw, heading  # listed below, once it is known what became of the row
            break
        # 2. an id that may be a company's, a deal's or a contact's
        person = None
        deal = None
        for heading in refs["any"]:
            raw = _one_id(row.get(heading))
            if not raw:
                continue
            key = id_key(raw)
            if key in self.companies:
                state["used"].add(heading)
                if company is None:
                    company, how, by = self.companies[key], "by_id", heading
            elif key in self.deals:
                state["used"].add(heading)
                deal = self.deals[key]
            elif key in self.contacts:
                state["used"].add(heading)
                person = self.contacts[key]
            elif self.has[TARGETS] or self.has[OPPS]:
                state["used"].add(heading)
                listed("nowhere_other", heading, raw)
        # 3. the contact's id
        for heading in refs["contact"]:
            raw = _one_id(row.get(heading))
            if not raw or not self.has[CONTACTS]:
                continue
            state["used"].add(heading)
            found = self.contacts.get(id_key(raw))
            if found:
                person = person or found
            else:
                listed("nowhere_other", heading, raw)
            break
        # 4. the deal's id: the row's own deal column, or a heading that holds one
        if kind != OPPS:
            raw, heading = (logical.get("opportunity_id") or "").strip(), ""
            if not raw:
                for name in refs["deal"]:
                    if _one_id(row.get(name)):
                        raw, heading = _one_id(row.get(name)), name
                        break
            if raw and deal is None and self.has[OPPS]:
                found = self.deals.get(id_key(raw))
                if found:
                    deal = found
                    if heading:
                        state["used"].add(heading)
                else:
                    listed("nowhere_other", heading or self._deal_heading(state), raw)
            if deal is not None and "opportunity_id" in source_of:
                put("opportunity_id", deal["id"])  # as the deal file writes it (15 or 18 characters)
        # 5. an email: the sender's address in the contacts file
        by_address = False
        if kind == REPLIES and person is None and state["email"].get("from"):
            address = _address(row.get(state["email"]["from"]))
            if address in self.by_email:
                person, by_address = self.contacts[self.by_email[address]], True
                state["used"].add(state["email"]["from"])
        if company is None and person is not None and person.get("company"):
            company, how = person["company"], "by_address" if by_address else "by_contact"
        if company is None and deal is not None and deal.get("company"):
            company, how = deal["company"], "by_deal"
        # the person's name and title, for a row that carries only the contact's id
        if person is not None:
            names = ("contact_name", "contact_role") if "contact_name" in source_of else ("person_name", "role")
            if names[0] in source_of and not (logical.get(names[0]) or "").strip():
                put(names[0], person["name"])
                if not (logical.get(names[1]) or "").strip():
                    put(names[1], person["role"])
                count("person")
        if kind == REPLIES and state["email"].get("from_name") and not (logical.get("person_name") or "").strip():
            put("person_name", str(row.get(state["email"]["from_name"]) or "").strip())
            state["used"].add(state["email"]["from_name"])

        name_wins = self.rules.get("id_or_name") == "name"
        if company is not None and nowhere_company:
            # The company's id is in no company file, and the row found its company through its contact or its deal:
            # the row is used, so it is not said to be left out. The id is said as not used, and logged (rule 10).
            listed("nowhere_used", nowhere_heading, nowhere_company)
            used = {
                "issue_code": "LINK_ID_NOWHERE", "source_file": state["table"],
                "detail": f"In {state['table']}, a row's {nowhere_heading} ({nowhere_company}) is not in the company file. The id was not used: the row was linked {self.words.get('how_' + how, 'through another id')}.",
            }
            marks.append(lambda: self.problems.append(used))
        if company is not None:
            if written and norm_name(written) != norm_name(company["name"]):
                found = {"written": written, "listed": company["name"], "id": company["id"]}
                problem = {
                    "issue_code": "LINK_NAME_DISAGREES", "source_file": state["table"],
                    "detail": f"In {state['table']}, a row names its company '{written}', but its id ({company['id']}) is {company['name']} in the company file. " + ("The name was used." if name_wins else "The id was used."),
                }
                marks.append(lambda: (state["disagree"].append(found), self.problems.append(problem)))
                if name_wins:
                    count("rows"), count("by_name")
                    return "", marks
                put("account_name", company["name"])
            elif not written:
                put("account_name", company["name"])
            count("rows"), count(how)
            if how == "by_id":
                marks.append(lambda: state.__setitem__("heading", state["heading"] or by))
            return "", marks
        if nowhere_company:
            heading = nowhere_heading
            by_name = self.rules.get("id_points_nowhere") == "by_name" and bool(written)
            problem = {
                "issue_code": "LINK_ID_NOWHERE", "source_file": state["table"],
                "detail": f"In {state['table']}, a row's {heading} ({nowhere_company}) is not in the company file. " + ("The row was linked by its company name." if by_name else "The row was not used."),
            }
            marks.append(lambda: self.problems.append(problem))
            listed("nowhere", heading, nowhere_company)
            if not by_name:
                count("rows"), count("left_out")
                return "nowhere", marks
        if written:
            count("rows"), count("by_name")
            return "", marks
        count("no_company")
        return "no_company", marks

    @staticmethod
    def count(marks: list) -> None:
        for mark in marks:
            mark()

    def _deal_heading(self, state: dict) -> str:
        return state.get("deal_heading") or "the deal's id"


    def _direction(self, state: dict, row: dict, marks: list) -> str:
        rules = self.rules.get("email") or {}
        heads = state["email"]
        if heads.get("direction"):
            state["used"].add(heads["direction"])
            word = _value(row.get(heads["direction"]))
            if word in {_value(item) for item in rules.get("incoming") or []}:
                return ""
            if word in {_value(item) for item in rules.get("outgoing") or []}:
                marks.append(lambda: state.__setitem__("from_firm", state["from_firm"] + 1))
                return "from_firm"
            written = str(row.get(heads["direction"]) or "").strip()
            marks.append(lambda: state["no_direction"].__setitem__(written, state["no_direction"].get(written, 0) + 1))
            return "no_direction"
        if heads.get("from"):
            state["used"].add(heads["from"])
            address = _address(row.get(heads["from"]))
            if address.rpartition("@")[2] in {str(item).lower() for item in rules.get("firm_domains") or []}:
                marks.append(lambda: state.__setitem__("from_firm", state["from_firm"] + 1))
                return "from_firm"
        return ""

    def keep(self, state: dict, logical: dict) -> None:
        """A row that will be used, or a company or a deal that was read: remember what other rows look up."""
        kind = state["kind"]
        if kind == TARGETS:
            raw, name = (logical.get("source_account_id") or "").strip(), (logical.get("account_name") or "").strip()
            if raw and name:
                self.companies.setdefault(id_key(raw), {"id": raw, "name": name})
        elif kind == CONTACTS:
            raw = (logical.get("contact_id") or "").strip()
            if raw:
                name = (logical.get("account_name") or "").strip()
                found = {"name": (logical.get("person_name") or "").strip(), "role": (logical.get("role") or "").strip(), "email": _address(logical.get("email")), "company": self._company_named(name)}
                self.contacts.setdefault(id_key(raw), found)
                if found["email"]:
                    self.by_email.setdefault(found["email"], id_key(raw))
        elif kind == OPPS:
            raw = (logical.get("opportunity_id") or "").strip()
            if raw:
                self.deals.setdefault(id_key(raw), {"id": raw, "company": self._company_named((logical.get("account_name") or "").strip())})

    def _company_named(self, name: str) -> dict | None:
        """The company a contact or a deal was linked to, as other rows will be told it: by the name it now carries."""
        if not name:
            return None
        for company in self.companies.values():
            if company["name"] == name:
                return company
        return {"id": "", "name": name}

    def _is_closed(self, logical: dict) -> bool:
        """Is this deal row written as won or lost (value_aliases > crm_opportunities.csv)?"""
        from calder_abm import clean, signals

        aliases = (self.intake.get("value_aliases") or {}).get(OPPS) or {}
        written = (logical.get("signal_hint") or "").strip() or (logical.get("crm_stage") or "").strip()
        return bool(written) and clean._alias_value(aliases, written) in {"signed", *signals.LOSS_HINTS}

    def closed(self, state: dict, logical: dict) -> None:
        """A used deal row written as won or lost whose only day is the day it was last changed: counted, so the
        screening says it stays a claim (calder_abm/signals.py makes no signing and no loss from it)."""
        if state["kind"] != OPPS or not (logical.get("date_basis") or "").strip():
            return
        if self._is_closed(logical):
            state["closed_claims"] += 1

    def value(self, state: dict, heading: str, written: str, where: str) -> None:
        """A value of this row that the settings do not know (the intake checks; this only counts)."""
        found = state["values"].setdefault((heading, where), {})
        found[written] = found.get(written, 0) + 1

    # ------------------------------------------------------------------ what is said

    def lines(self, state: dict, plain: bool = False, first: bool = False) -> list[str]:
        """The report's sentences about how this table was linked. They carry counts and ids, never a company's
        name: the screening names a company only to the person who looks after it (rule 13).
        plain: as the screening says them, without the place in the settings where a person adds a word.
        first: only the sentences a person should read first (a row left out, a deal kept as a claim)."""
        words, out = self.words, _Lines(first)
        if not self.active:  # the day of a stage is said for every deals file, linked by id or not
            said = self._stage_day_lines(state, only_claims=first)
            if state["no_company"]:
                # rows that name no company were left out and not said (found December 6, 2026: 18 of 27 unused rows
                # of a plain sales export had no line)
                n = state["no_company"]
                said.insert(0, words["no_company_plain"].format(rows=_plural(n, "row names", "rows name"), They_were="It was" if n == 1 else "They were"))
            return said

        def rows(n: int, verb_one: str, verb_many: str) -> dict:
            return {
                "rows_have": f"{_plural(n, 'row has', 'rows have')}" if verb_one == "has" else "",
                "rows_name": f"{_plural(n, 'row names', 'rows name')}",
                "They_were": "It was" if n == 1 else "They were",
                "their": "its" if n == 1 else "their",
            }

        if state["kind"] == TARGETS:
            with_id = len(self.companies)
            named = len({norm_name(company["name"]) for company in self.companies.values()})
            if with_id and named != with_id:  # one company under two ids: the ids are counted as ids
                out.append(words["company_file_ids"].format(ids=_plural(with_id, "id", "ids"), rows=_plural(named, "company", "companies")))
            elif with_id:
                out.append(words["company_file"].format(rows=_plural(with_id, "company", "companies")))
            return out
        parts = []
        for key in ("by_id", "by_contact", "by_deal", "by_address", "by_name", "left_out"):
            if state[key]:
                parts.append(words[key].format(n=state[key], heading=_shown(state["heading"])))
        if state["rows"] and parts:
            label = state["label"][:1].upper() + state["label"][1:]
            out.append(words["line"].format(label=label, rows=_plural(state["rows"], "row", "rows"), parts=", ".join(parts)))
        if state["no_file"]:
            out.append(words["no_company_file"].format(heading=_shown(state["no_file"])))
        by_name = self.rules.get("id_points_nowhere") == "by_name"
        for heading, ids in state["nowhere"].items():
            out.first(words["nowhere_company_by_name" if by_name else "nowhere_company"].format(heading=_shown(heading), ids=_names(sorted(set(ids))), **rows(len(ids), "has", "have")))
        for heading, ids in state["nowhere_used"].items():
            out.append(words["nowhere_company_used"].format(heading=_shown(heading), ids=_names(sorted(set(ids))), **rows(len(ids), "has", "have")))
        for heading, ids in state["several"].items():
            out.first(words["several_company"].format(heading=_shown(heading), **rows(len(ids), "has", "have")))
        for heading, ids in state["several_other"].items():
            out.append(words["several_other"].format(heading=_shown(heading), **rows(len(ids), "has", "have")))
        for heading, ids in state["nowhere_other"].items():
            out.append(words["nowhere_other"].format(heading=_shown(heading), ids=_names(sorted(set(ids))), **rows(len(ids), "has", "have")))
        if state["disagree"]:
            key = "disagree_name" if self.rules.get("id_or_name") == "name" else "disagree"
            out.append(words[key].format(**rows(len(state["disagree"]), "name", "name")))
        if state["no_company"]:
            out.first(words["no_company"].format(**rows(state["no_company"], "has", "have")))
        if state["from_firm"]:
            out.first(words["from_firm"].format(n=state["from_firm"]))
        if state["no_direction"]:
            out.first(words["no_direction"].format(n=sum(state["no_direction"].values()), values=_names([f"'{value}'" for value in state["no_direction"]])))
        if state["person"]:
            out.append(words["person"].format(n=_plural(state["person"], "row", "rows")))
        if state["other_currency"]:
            out.append(words["currency"].format(n=_plural(sum(state["other_currency"].values()), "fee", "fees"), values=_names(sorted(state["other_currency"]))))
        for line in self._stage_day_lines(state, only_claims=first):
            out.first(line) if first else out.append(line)
        for (heading, where), found in state["values"].items():
            shown = _names([f"'{value}' ({_plural(n, 'row', 'rows')})" for value, n in found.items()])
            many = len(found) > 1
            total = sum(found.values())
            out.append(words["stage_values" if where == "stage_aliases" else "task_values" if state["kind"] == "crm_tasks.csv" else "values_plain" if plain else "values"].format(
                heading=_shown(heading), values=shown, is_are="are" if many else "is", Those_rows="That row" if total == 1 else "Those rows", where=where,
            ))
        return out

    def _stage_day_lines(self, state: dict, only_claims: bool = False) -> list[str]:
        out = []
        if state["expected_close"] and not only_claims:
            n = state["expected_close"]
            out.append(self.words["expected_close"].format(rows=_plural(n, "deal is", "deals are"), heading=_shown(state["close_heading"]), changed=_shown(state["changed_heading"]) or "the day it was last changed"))
        elif state["stage_day"] and not only_claims:
            out.append(self.words["inferred_date"].format(heading=_shown(state["changed_heading"]) or "the day it was last changed"))
        if state.get("opened") and not only_claims:
            n = state["opened"]
            out.append(self.words["opened_date"].format(rows=_plural(n, "deal has", "deals have"), heading=_shown(state["start_heading"]), It_counts="It counts" if n == 1 else "Each counts"))
        if state.get("same_day_rows") and not only_claims:
            out.append(self.words["same_day"])
        n = state["closed_claims"]
        if n:
            out.append(self.words["closed_claim"].format(rows=_plural(n, "deal is", "deals are"), It_is="It is" if n == 1 else "Each is"))
        return out

    def summary(self, state: dict) -> dict:
        """The same as plain data, for a page: the counts, and each disagreement with both names (the page decides
        whom it may name them to)."""
        return {
            "rows": state["rows"], "by_id": state["by_id"], "by_contact": state["by_contact"], "by_deal": state["by_deal"],
            "by_address": state["by_address"], "by_name": state["by_name"], "left_out": state["left_out"],
            "heading": state["heading"], "disagree": list(state["disagree"]),
            "nowhere": {heading: sorted(set(ids)) for heading, ids in {**state["nowhere"], **state["nowhere_used"], **state["nowhere_other"]}.items()},
            "from_firm": state["from_firm"], "inferred_date": state["stage_day"], "lines": self.lines(state),
            # for the screening: the same sentences in the page's shorter words, and those to read first
            "plain": self.lines(state, plain=True),
            # the company file only: each company's name with its id in the CRM (the page says which are not on the list)
            # (only of a CRM's company file: the tool's own target list beside its own contacts file is none)
            "company_ids": {company["name"]: company["id"] for company in self.companies.values()} if state["kind"] == TARGETS and self.crm else {},
        }

    def record(self) -> dict:
        """What is kept beside the data set: the system, each of the CRM's company ids with the company it stands
        for in these files, and the problems to log when the list is built."""
        return {
            "system": self.system,
            "crm": self.crm,  # a heading only a CRM writes was among the files (a CRM's company file adds no company)
            "companies": [{"external_id": company["id"], "company": company["name"]} for company in self.companies.values()],
            "problems": list(self.problems),
        }


def _address(text) -> str:
    """An email address as it is compared: 'Ada Lovelace <ada@x.example>' and 'ada@x.example' are the same."""
    value = str(text or "").strip().lower()
    match = re.search(r"<([^>]+)>", value)
    return (match.group(1) if match else value).strip()
