"""How an account leader works: what the records show about how one leader's sales were worked, where each open one
stands against that, and what the forecast said before each finished one ended.

Prithvi, November 27, 2026: "I want the model to understand what Daniel is doing, how Daniel is working and how Daniel
is making the deals ... imagine Daniel is no more, or is off ... help the other person: how it could have been
predicted." Today one person holds 30 companies and how he works them is in his head. This reads it from the records
the tool already has, for whoever takes over. docs/how-a-leader-works.md says what it shows and what it cannot.

What it is not. It is not a score of a person and it ranks no one. It decides nothing: no stage, trend, confidence,
step, priority, order of work, Today, For the partners or other page reads it. It calls no model and is stored
nowhere: it is counted from the list the first time a page needs it, and kept in memory for that list and date.

How it reads (the numbers, the kinds of record and every word are in config/way.yaml):
- A leader's companies are those whose owner on the target list is that name. No record names who at the firm did a
  thing, so every record of those companies is counted as that leader's work; the page says so.
- A sale is one opportunity, exactly as the forecast reads it (dashboard/forecast.py, history): open from the day its
  first CRM record counted until its signing or loss counted. A step of a sale (a discovery meeting, a proposal) is
  read from the forecast's own lists of kinds, so it means the same thing in both.
- Only what was on the record on the review date is read: a record counts once it had happened and had arrived
  (rule 5), a probable company match is never read (rule 7), the firm's own outreach and ads are counted as outreach
  in one line and never as contact (rule 6), no other record of a marketing program is read (rule 4), and the tone
  of messages is never read (rule 14). A client's message is not read at all.
- A number that rests on fewer than five sales is not given (rule 4): the page says "Too few to say" and, for a role
  that sees the practice's totals, shows the practice's figure beside it. Every statement is labelled Known,
  Inferred or Unknown (rule 2).
- "Could it have been seen coming?" asks the forecast what it said at earlier dates, learning only from what was on
  the record by each date (forecast.learn on that date), so nothing after a look is used, not even to learn. Where
  the list had too little history by then, it says so and gives no number.
"""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

import numpy as np

from calder_abm.config_loader import load_all
from calder_abm.util import loads
from dashboard import access, forecast, ui

KINDS = ("Known", "Inferred", "Unknown")
_KEPT: dict[tuple, dict] = {}  # what was read, by list file, its size and time, the date and the settings


def settings(cfg: dict | None = None) -> dict:
    return (cfg or load_all())["way"]


def _day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return None


def same(owner: str | None, name: str | None) -> bool:
    """Is this owner on the target list this name? As dashboard/access.py compares them."""
    return bool(owner) and bool(name) and str(owner).strip().lower() == str(name).strip().lower()


def short(leader: str) -> str:
    """The name the sentences use: the first name ("Daniel"), or the whole name when it is one word or has a comma."""
    parts = (leader or "").split()
    return parts[0] if len(parts) > 1 and "," not in leader else (leader or "").strip()


# ----------------------------------------------------------------------------- who may see it


def may_see(user: dict | None, leader: str, review: str | None = None) -> bool:
    """May this person read how this leader works? Management: any leader. An account leader: their own, and a
    leader they cover for on the review date (access.looks_after, the one test of an owner that knows the cover).
    Everyone else: no."""
    if user is None or not (leader or "").strip():
        return False
    kind = access.scope(user)
    if kind == "all":
        return True
    if kind == "own":
        return access.looks_after(user, leader, review)
    return False


def leaders(conn) -> list[dict]:
    """The owners named on the target list, by name, each with how many companies name them. Never an order of merit."""
    found = Counter((row["owner"] or "").strip() for row in conn.execute("SELECT owner FROM accounts"))
    return [{"leader": name, "companies": count} for name, count in sorted(found.items()) if name]


# ----------------------------------------------------------------------------- what was on the record, and when


def read(conn, review: str, cfg: dict | None = None) -> dict:
    """Everything this module counts from, as known on the review date. Kept in memory for this list file and date.

    {"sales": [every opportunity on the list, each {"account_id", "company", "owner", "opportunity", "number", "of",
    "start", "known", "end", "ended", "ended_on", "records": [{"id", "kind", "happened", "counted", "person", "role",
    "summary"}]}], "records": {account_id: every counted record of the company}, "accounts": {account_id: (name,
    owner)}, "notes": {account_id: [{"record_id", "author"}]}}. Nothing that happened or arrived after the date is
    read, and a probable company match is never read."""
    conf, fconf = settings(cfg), forecast.settings(cfg)
    found = conn.execute("PRAGMA database_list").fetchone()
    path = found["file"] if found is not None and found["file"] else ""
    key = None
    if path and os.path.exists(path):
        info = os.stat(path)
        key = (path, info.st_mtime_ns, info.st_size, review, json.dumps([conf, fconf], sort_keys=True, default=str))
        kept = _KEPT.get(key)
        if kept is not None:
            return kept
    on = _day(review)
    firm = _firm(conn, on, conf)
    accounts = {row["account_id"]: (row["account_name"], (row["owner"] or "").strip()) for row in conn.execute("SELECT account_id, account_name, owner FROM accounts")}
    records: dict[str, list[dict]] = defaultdict(list)
    for row in conn.execute(
        "SELECT signal_id, record_id, account_id, opportunity_id, signal_type, occurred_at, received_at, match_confidence, person_name, role, summary "
        "FROM signals WHERE account_id IS NOT NULL AND account_id != ''"
    ):
        happened, arrived = _day(row["occurred_at"]), _day(row["received_at"])
        if not happened or not arrived or happened > on or arrived > on or row["match_confidence"] == "probable":
            continue
        records[row["account_id"]].append(
            {
                "id": row["signal_id"],
                "record_id": row["record_id"],
                "kind": row["signal_type"],
                "happened": happened,
                "counted": max(happened, arrived),
                "opportunity": row["opportunity_id"] or "",
                "person": row["person_name"] or "",
                "role": row["role"] or "",
                "summary": row["summary"] or "",
            }
        )
    signed, lost = set(fconf["signed"]), set(fconf["lost"])
    sales = []
    known = forecast.history(conn, review, fconf)  # the forecast's own reading of which opportunities there are
    for account_id in sorted(known):
        mine = sorted(records[account_id], key=lambda item: (item["counted"], item["happened"], item["kind"], item["id"]))
        for index, sale in enumerate(known[account_id]):
            # as the forecast reads a sale: a record that names another opportunity is not read, and a later
            # opportunity reads only what came in after the company's earlier ones had ended
            before = [other["end"] for other in known[account_id][:index] if other["end"] is not None and other["end"] <= sale["known"]]
            after = max(before) if before else None
            own = [item for item in mine if item["opportunity"] in ("", sale["opportunity"]) and (after is None or item["counted"] > after)]
            ends = signed if sale["ended"] == "signed" else lost
            ended_on = min([item["happened"] for item in own if item["kind"] in ends and item["counted"] == sale["end"]] or [sale["end"]]) if sale["end"] else None
            name, owner = accounts.get(account_id, (account_id, ""))
            logged = {}
            if firm["there"]:
                logged = {
                    "firm": [row for row in firm["rows"].get(account_id, []) if row["opportunity"] in ("", sale["opportunity"]) and (after is None or row["counted"] > after)],
                    "messages": [item for item in firm["messages"].get(account_id, []) if after is None or item["counted"] > after],
                }
            sales.append(
                {
                    "account_id": account_id,
                    "company": name,
                    "owner": owner,
                    "opportunity": sale["opportunity"],
                    "number": index + 1,
                    "of": len(known[account_id]),
                    "start": sale["start"],
                    "known": sale["known"],
                    "end": sale["end"],
                    "ended": sale["ended"],
                    "ended_on": ended_on,
                    "records": own,
                }
                | logged
            )
    notes: dict[str, list[dict]] = defaultdict(list)
    for row in conn.execute(
        "SELECT r.record_id, r.occurred_at, r.received_at, r.attributes_json, m.account_id, m.confidence FROM records r "
        "JOIN identity_matches m ON m.record_id = r.record_id WHERE r.record_type = 'note' AND m.account_id IS NOT NULL AND m.account_id != ''"
    ):
        happened, arrived = _day(row["occurred_at"]), _day(row["received_at"] or row["occurred_at"])
        if not happened or not arrived or happened > on or arrived > on or row["confidence"] == "probable":
            continue
        notes[row["account_id"]].append({"record_id": row["record_id"], "author": str((loads(row["attributes_json"]) or {}).get("detail") or "").strip()})
    out = {"sales": sales, "records": dict(records), "accounts": accounts, "notes": dict(notes), "seen": {}, "measures": {}}
    out["firm"] = {"there": firm["there"], "why": firm["why"], "missing": firm["missing"]}
    if key is not None:
        if len(_KEPT) > 8:
            _KEPT.clear()
        _KEPT[key] = out
    return out


def _until(sale: dict, on: date) -> date:
    """The last day of a sale that is read: the day it ended, or the review date while it is open."""
    return sale["ended_on"] or on


def _first(sale: dict, kinds, until: date) -> date | None:
    days = [item["happened"] for item in sale["records"] if item["kind"] in kinds and item["happened"] <= until]
    return min(days) if days else None


def _contacts(sale: dict, kinds, until: date) -> list[date]:
    """The days of a sale with a contact on the record, from its first CRM record to its end (or the review date)."""
    return sorted({item["happened"] for item in sale["records"] if item["kind"] in kinds and sale["start"] <= item["happened"] <= until})


def _step_kinds(conf: dict, fconf: dict) -> dict[str, set]:
    kinds = {step["key"]: set(fconf[step["reads"]]) for step in conf["steps"]}
    kinds["signed"] = set(fconf["signed"])
    return kinds


# ----------------------------------------------------------------------------- the firm's own log, when the list has it


def _firm(conn, on: date, conf: dict) -> dict:
    """The firm's own log (table firm_activity) as known on the date, and the client's messages it may answer.

    {"there": False, "why": "none" | "columns", "missing": [column]} when the list has no log that can be read; else
    {"there": True, "rows": {account_id: [row]}, "messages": {account_id: [message]}}. A row counts once it had
    happened and had been logged by the date (rule 5); a probable company match is never read (rule 7). Of a client's
    message only its day and its id are read, to time the answer: never its words, never its tone (rule 14)."""
    settings_ = conf["firm"]
    table = settings_["table"]
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?", (table,)).fetchone() is None:
        return {"there": False, "why": "none", "missing": []}
    # Every list has the table since the firm's tasks export was joined (sql/schema.sql); it is empty when the exports
    # held no tasks (a list built from files without crm_tasks.csv). An empty log is no log: never "0 of 47".
    if conn.execute(f'SELECT 1 FROM "{table}" LIMIT 1').fetchone() is None:
        return {"there": False, "why": "none", "missing": []}
    have = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}
    columns = {name: next((column for column in options if column in have), None) for name, options in settings_["columns"].items()}
    missing = [settings_["columns"][name][0] for name in settings_["needs"] if columns[name] is None]
    if missing:
        return {"there": False, "why": "columns", "missing": missing}
    chosen = [name for name, column in columns.items() if column]
    rows: dict[str, list[dict]] = defaultdict(list)
    for found in conn.execute("SELECT " + ", ".join(f'"{columns[name]}" AS "{name}"' for name in chosen) + f' FROM "{table}"'):
        item = dict(found)
        account = str(item.get("account") or "").strip()
        happened = _day(item.get("happened"))
        arrived = _day(item.get("arrived")) if columns["arrived"] else happened
        if not account or happened is None or arrived is None or happened > on or arrived > on:
            continue
        if str(item.get("match") or "").strip().lower() == "probable":
            continue
        rows[account].append(
            {
                "person": str(item.get("person") or "").strip(),
                "kind": str(item.get("kind") or "").strip().lower(),
                "happened": happened,
                "counted": max(happened, arrived),
                "opportunity": str(item.get("opportunity") or "").strip(),
                "answers": str(item.get("answers") or "").strip(),
                "contact": str(item.get("contact") or "").strip(),
            }
        )
    messages: dict[str, list[dict]] = defaultdict(list)
    for found in conn.execute(
        "SELECT r.record_id, r.occurred_at, r.received_at, json_extract(r.attributes_json, '$.source_id') AS source, m.account_id, m.confidence "
        "FROM records r JOIN identity_matches m ON m.record_id = r.record_id "
        "WHERE r.record_type = 'client_reply' AND m.account_id IS NOT NULL AND m.account_id != ''"
    ):
        happened, arrived = _day(found["occurred_at"]), _day(found["received_at"] or found["occurred_at"])
        if not happened or not arrived or happened > on or arrived > on or found["confidence"] == "probable":
            continue
        messages[found["account_id"]].append({"ids": {str(found["record_id"]), str(found["source"] or "")} - {""}, "happened": happened, "counted": max(happened, arrived)})
    return {"there": True, "why": "", "missing": [], "rows": dict(rows), "messages": dict(messages)}


def _kind(kind: str, words: dict) -> str:
    return words["firm_kind"].get(kind) or kind.replace("_", " ")


def _firm_sale(sale: dict, until: date, first: dict, conf: dict, fconf: dict) -> dict:
    """One sale's own counts from the firm's log, as plain numbers: its leader is the company's owner on the target
    list, and only rows inside the sale (from its first CRM record to its end, or the date) are read, except the
    preparation for its first meeting, which may come before."""
    firm = conf["firm"]
    rows, owner = sale["firm"], sale["owner"]
    mine = [row for row in rows if same(row["person"], owner)]
    inside = [row for row in mine if sale["start"] <= row["happened"] <= until]
    touch, answer, follow, prep, meeting, review, draft = (set(firm[name]) for name in ("touch", "answer", "follow_up", "prep", "meeting", "review", "draft"))
    # each of the client's messages, and the first answer to it on the log: one that names it, else one that names
    # no record, on or after its day (an answer is used once)
    replies = sorted((row for row in rows if row["kind"] in answer and sale["start"] <= row["happened"] <= until), key=lambda row: (row["happened"], row["counted"]))
    used: set[int] = set()
    answers = []
    for message in sorted((item for item in sale["messages"] if sale["start"] <= item["happened"] <= until), key=lambda item: item["happened"]):
        later = [index for index, row in enumerate(replies) if index not in used and row["happened"] >= message["happened"]]
        pick = next((index for index in later if replies[index]["answers"] in message["ids"]), None)
        if pick is None:
            pick = next((index for index in later if not replies[index]["answers"]), None)
        if pick is None:
            answers.append((message["happened"], None))
        else:
            used.add(pick)
            answers.append((message["happened"], (replies[pick]["happened"] - message["happened"]).days))
    meetings = sorted({item["happened"] for item in sale["records"] if item["kind"] in set(conf["meetings"]) and sale["start"] <= item["happened"] <= until})
    ahead = timedelta(days=int(firm["prep_days"]))
    prepared = [any(row["kind"] in prep and day - ahead <= row["happened"] <= day for row in mine) for day in meetings]
    present = []  # for each meeting the log names someone from the firm at: was anyone other than the leader there?
    for day in meetings:
        people = {row["person"].lower() for row in rows if row["kind"] in meeting and row["happened"] == day and row["person"]}
        if people:
            present.append(any(not same(person, owner) for person in people))
    days = sorted({row["happened"] for row in inside if row["kind"] in touch})
    reached = {row["contact"].lower() for row in inside if row["kind"] in touch and row["contact"]}
    proposal = first.get("proposal")
    reviewed = drafted = None
    if proposal is not None:
        reviewed = any(row["kind"] in review and sale["start"] <= row["happened"] <= proposal for row in rows)
        drafts = [row["happened"] for row in rows if row["kind"] in draft and sale["start"] <= row["happened"] <= proposal]
        drafted = (proposal - min(drafts)).days if drafts else None
    return {
        "answers": answers,
        "prepared": prepared,
        "present": present,
        "gaps": [(later - earlier).days for earlier, later in zip(days, days[1:])],
        "people": len(reached) if days else None,
        "reviewed": reviewed,
        "drafted": drafted,
        "proposals": sorted((item["happened"], item["counted"]) for item in sale["records"] if item["kind"] in set(fconf["proposal"])),
        "follows": [(row["happened"], row["counted"]) for row in mine if row["kind"] in follow],
    }


def _followups(item: dict, then: date, every: int) -> tuple[str, int] | None:
    """One sale's follow-ups by its leader in the `every` days after its first proposal, as known on `then` (only
    what had been logged by then), with how the sale stood then: signed, lost or open. None when they could not be
    counted by then: no proposal on the record by then, its days not over by then, or the sale ended before."""
    known = [happened for happened, counted in item["firm"]["proposals"] if counted <= then]
    if not known:
        return None
    start = min(known)
    stop = start + timedelta(days=every)
    if stop > then:
        return None
    ended = item["ended"] if item["end"] is not None and item["end"] <= then else ""
    if ended and item["ended_on"] < stop:
        return None
    return ended or "open", sum(1 for happened, counted in item["firm"]["follows"] if start < happened <= stop and counted <= then)


def _firm_counts(each: list[dict], on: date, conf: dict, key: tuple | None = None) -> dict:
    """The firm's log over a group of sales, leaving out the sale `key`, as plain numbers. The follow-ups after a
    proposal are as known on `on`; the rest as the group was read."""
    every = int(conf["firm"]["after_proposal_days"])
    out: dict = {"answer": [], "messages": 0, "unanswered": 0, "message_sales": 0, "prepared": [0, 0, 0], "present": [0, 0, 0], "gaps": [], "gap_sales": 0}
    out |= {"people": [], "reviewed": [0, 0], "drafted": [], "follow": {"signed": [], "lost": []}, "answer_by": {"signed": [[], 0, 0], "lost": [[], 0, 0]}}
    for item in each:
        if item["key"] == key or "firm" not in item:
            continue
        mine = item["firm"]
        if mine["answers"]:
            days = [value for _day_, value in mine["answers"] if value is not None]
            out["message_sales"] += 1
            out["messages"] += len(mine["answers"])
            out["answer"] += days
            out["unanswered"] += len(mine["answers"]) - len(days)
            if item["ended"]:
                side = out["answer_by"][item["ended"]]
                side[0] += days
                side[1] += len(mine["answers"])
                side[2] += 1
        for name in ("prepared", "present"):
            if mine[name]:
                out[name][0] += sum(mine[name])
                out[name][1] += len(mine[name])
                out[name][2] += 1
        if mine["gaps"]:
            out["gaps"] += mine["gaps"]
            out["gap_sales"] += 1
        if mine["people"] is not None:
            out["people"].append(mine["people"])
        if mine["reviewed"] is not None:
            out["reviewed"][0] += int(mine["reviewed"])
            out["reviewed"][1] += 1
        if mine["drafted"] is not None:
            out["drafted"].append(mine["drafted"])
        counted = _followups(item, on, every)
        if counted is not None and counted[0] in out["follow"]:
            out["follow"][counted[0]].append(counted[1])
    return out


def _answered(each: list[dict], key: tuple, waited: int, on: date) -> tuple[int, int, list[int], int, int]:
    """Among the client's messages in a group's other sales: how many could be followed `waited` days on (answered,
    or the sale ended, or that many days had passed), how many of those were answered within that time, the days
    every answered one took, and how many messages and sales there were."""
    n = k = messages = sales = 0
    took = []
    for item in each:
        if item["key"] == key or "firm" not in item or not item["firm"]["answers"]:
            continue
        sales += 1
        for day, value in item["firm"]["answers"]:
            messages += 1
            if value is not None:
                took.append(value)
            within = value is not None and value <= waited
            if within or value is not None or item["ended"] or (on - day).days >= waited:
                n += 1
                k += int(within)
    return n, k, took, messages, sales


def _firm_sections(own: dict, practice: dict, who: str, head: list, sees: bool, conf: dict, state: dict) -> list[dict]:
    """The way of working from the firm's own log: what the leader did, and signed against lost. When the list has
    no log, every row says "Not on the record"."""
    words, firm = conf["words"], conf["firm"]
    least = int(conf["min_group"])
    every = int(firm["after_proposal_days"])
    labels = [
        words["firm_answer_row"],
        words["firm_prep_row"].format(days=firm["prep_days"]),
        words["firm_present_row"],
        words["firm_gap_row"],
        words["firm_people_row"],
        words["firm_review_row"],
        words["firm_draft_row"],
    ]
    ends = [words["firm_follow_row"].format(days=every), words["firm_end_answer_row"]]
    if not state["there"]:
        said = words["firm_none"] if state["why"] == "none" else words["firm_columns"].format(columns=", ".join(state["missing"]))
        none = words["firm_cell_none"]
        rows = [{"text": label} | _cells(none, none, sees) for label in labels]
        groups = [{"whose": whose, "empty": "", "rows": [{"text": label, "signed": none, "lost": none} for label in ends]} for whose in ([who, words["practice"]] if sees else [who])]
        return [
            {"key": "firm", "title": words["firm_title"].format(who=who), "kind": "Unknown", "lines": [_line("Unknown", said)], "head": ["", *head], "rows": rows, "notes": []},
            {"key": "firm_end", "title": words["firm_end_title"], "kind": "Unknown", "lines": [_line("Unknown", said)], "head": ["", words["end_head_signed"], words["end_head_lost"]], "groups": groups, "notes": []},
        ]

    def middle(values, what=None) -> str:
        value = _n(median(values))
        return _count(value, words, what) if what else _days(value, words)

    def cells(found: dict) -> list[str]:
        out = []
        if found["message_sales"] < least:
            out.append(_too_few(found["message_sales"], words))
        elif not found["answer"]:
            out.append(words["firm_answer_cell"].format(days="-", messages=_count(found["messages"], words, "message"), sales=_count(found["message_sales"], words, "sale"), k=found["unanswered"]))
        else:
            out.append(words["firm_answer_cell"].format(days=middle(found["answer"]), messages=_count(found["messages"], words, "message"), sales=_count(found["message_sales"], words, "sale"), k=found["unanswered"]))
        for name, template in (("prepared", "firm_prep_cell"), ("present", "firm_present_cell")):
            k, n, sales = found[name]
            out.append(words[template].format(k=k, n=n, sales=_count(sales, words, "sale")) if sales >= least else _too_few(sales, words))
        out.append(words["firm_gap_cell"].format(days=middle(found["gaps"]), waits=_count(len(found["gaps"]), words, "wait"), sales=_count(found["gap_sales"], words, "sale")) if found["gap_sales"] >= least else _too_few(found["gap_sales"], words))
        out.append(words["firm_people_cell"].format(n=middle(found["people"], "person"), sales=_count(len(found["people"]), words, "sale")) if len(found["people"]) >= least else _too_few(len(found["people"]), words))
        k, n = found["reviewed"]
        out.append(words["firm_review_cell"].format(k=k, n=n) if n >= least else _too_few(n, words))
        out.append(words["firm_draft_cell"].format(days=middle(found["drafted"]), proposals=_count(len(found["drafted"]), words, "proposal")) if len(found["drafted"]) >= least else _too_few(len(found["drafted"]), words))
        return out

    mine, theirs = _firm_counts(own["each"], own["on"], conf), _firm_counts(practice["each"], practice["on"], conf)
    rows = [{"text": label} | _cells(a, b, sees) for label, a, b in zip(labels, cells(mine), cells(theirs))]

    def side(found: dict, outcome: str) -> tuple[str, str]:
        values = found["follow"][outcome]
        follow = words["firm_follow_cell"].format(n=middle(values, "follow"), sales=_count(len(values), words, "sale")) if len(values) >= least else _too_few(len(values), words)
        days, messages, sales = found["answer_by"][outcome]
        if sales < least or not days:
            answered = _too_few(sales, words)
        else:
            answered = words["firm_end_answer_cell"].format(days=middle(days), messages=_count(messages, words, "message"), sales=_count(sales, words, "sale"))
        return follow, answered

    groups = []
    for whose, found in [(who, mine)] + ([(words["practice"], theirs)] if sees else []):
        signed, lost = side(found, "signed"), side(found, "lost")
        groups.append({"whose": whose, "empty": "", "rows": [{"text": label, "signed": signed[index], "lost": lost[index]} for index, label in enumerate(ends)]})
    return [
        {"key": "firm", "title": words["firm_title"].format(who=who), "kind": "Known", "lines": [], "head": ["", *head], "rows": rows, "notes": [words["firm_what" if sees else "firm_what_alone"]]},
        {"key": "firm_end", "title": words["firm_end_title"], "kind": "Known", "lines": [], "head": ["", words["end_head_signed"], words["end_head_lost"]], "groups": groups, "notes": [words["firm_end_note"]]},
    ]


def _side(values: list, words: dict, least: int) -> str:
    if len(values) < least:
        return words["too_few_inline"].format(n=len(values))
    return words["firm_follow_side"].format(middle=_count(_n(median(values)), words, "follow"), sales=_count(len(values), words, "sale"))


def _firm_open(sale: dict, own: dict, practice: dict, on: date, who: str, sees: bool, conf: dict, fconf: dict, there: bool, first: dict, done: list) -> list[dict]:
    """One open sale against the leader's own way, from the firm's log: the leader's last call, email or meeting, the
    client's last message with no answer, and the follow-ups since the proposal. One line when the list has no log."""
    words, firm = conf["words"], conf["firm"]
    if not there:
        return [_line("Unknown", words["firm_open_none"].format(who=who))]
    least = int(conf["min_group"])
    key = (sale["account_id"], sale["opportunity"])
    groups = [(own, words["whose_own"].format(who=who))] + ([(practice, words["whose_practice"])] if sees else [])
    out = []
    touch = set(firm["touch"])
    days = sorted(row["happened"] for row in sale["firm"] if same(row["person"], sale["owner"]) and row["kind"] in touch and sale["start"] <= row["happened"] <= on)
    last = max(days) if days else sale["start"]
    silent = (on - last).days
    if days:
        what = next(row for row in sorted(sale["firm"], key=lambda row: (row["happened"], row["counted"], row["kind"]), reverse=True) if same(row["person"], sale["owner"]) and row["kind"] in touch and row["happened"] == last)
        out.append(_line("Known", words["firm_last"].format(who=who, what=_kind(what["kind"], words), day=ui.long_date(last.isoformat()), ago=_ago(silent, words))))
    else:
        out.append(_line("Known", words["firm_last_none"].format(who=who, day=ui.long_date(sale["start"].isoformat()), ago=_ago(silent, words))))
    found = next(((whose, counts) for group, whose in groups for counts in [_firm_counts(group["each"], on, conf, key)] if counts["gap_sales"] >= least), None)
    if found is not None:
        whose, counts = found
        gaps = counts["gaps"]
        out.append(_line("Inferred", words["firm_gap_ref"].format(whose=whose, middle=_days(median(gaps), words), waits=_count(len(gaps), words, "wait"), sales=_count(counts["gap_sales"], words, "sale"), k=sum(1 for value in gaps if value < silent), n=len(gaps))))
    else:
        out.append(_line("Unknown", words["firm_gap_too_few"].format(n=_firm_counts(own["each"], on, conf, key)["gap_sales"])))
    # the client's last message that has no answer on the log
    mine = _firm_sale(sale, on, first, conf, fconf)
    open_ = [day for day, value in mine["answers"] if value is None]
    if open_:
        day = max(open_)
        waited = (on - day).days
        out.append(_line("Known", words["firm_unanswered"].format(day=ui.long_date(day.isoformat()), ago=_ago(waited, words))))
        found = None
        for group, whose in groups:
            n, k, took, messages, sales = _answered(group["each"], key, waited, on)
            if sales >= least and took:
                found = (whose, n, k, took, messages, sales)
                break
        if found is not None:
            whose, n, k, took, messages, sales = found
            out.append(_line("Inferred", words["firm_answer_ref"].format(whose=whose, middle=_days(median(took), words), messages=_count(messages, words, "message"), sales=_count(sales, words, "sale"), n=n, k=k, waited=_days(max(waited, 0), words))))
        else:
            out.append(_line("Unknown", words["firm_answer_too_few"].format(n=_answered(own["each"], key, waited, on)[4])))
    # the follow-ups since the proposal, while the proposal is the last step
    proposal = first.get("proposal")
    if proposal is not None and done and done[-1] == "proposal":
        every = int(firm["after_proposal_days"])
        stop = proposal + timedelta(days=every)
        follows = sum(1 for happened, _counted in mine["follows"] if proposal < happened <= min(stop, on))
        if on >= stop:
            out.append(_line("Known", words["firm_after"].format(days=every, day=ui.long_date(proposal.isoformat()), who=who, follows=_count(follows, words, "follow"))))
        else:
            out.append(_line("Known", words["firm_since"].format(day=ui.long_date(proposal.isoformat()), who=who, follows=_count(follows, words, "follow"), ago=_ago((on - proposal).days, words))))
        chosen = None
        for group, whose in groups:
            counts = _firm_counts(group["each"], on, conf, key)["follow"]
            if len(counts["signed"]) >= least and len(counts["lost"]) >= least:
                chosen = (whose, counts)
                break
        whose, counts = chosen or (groups[0][1], _firm_counts(own["each"], on, conf, key)["follow"])
        kind = "Inferred" if chosen else "Unknown"
        out.append(_line(kind, words["firm_follow_ref"].format(whose=whose, days=every, signed=_side(counts["signed"], words, least), lost=_side(counts["lost"], words, least))))
    return out


def _seen_firm(found: dict, sale: dict, own: dict, practice: dict, who: str, sees: bool, conf: dict) -> list[dict]:
    """One finished sale, from the firm's log: the follow-ups in the days after its proposal, against the leader's
    sales that had ended by the end of those days, learning only from what had been logged by then. One line when the
    list has no log; none when the sale had no proposal or ended before those days were over."""
    words, firm = conf["words"], conf["firm"]
    if not found["firm"]["there"]:
        return [_line("Unknown", words["firm_ended_none"].format(who=who))]
    least = int(conf["min_group"])
    every = int(firm["after_proposal_days"])
    key = (sale["account_id"], sale["opportunity"])
    item = next((item for item in own["each"] if item["key"] == key), None)
    if item is None or "firm" not in item or not item["firm"]["proposals"]:
        return []
    start = min(happened for happened, _counted in item["firm"]["proposals"])
    then = start + timedelta(days=every)
    if sale["ended_on"] < then:
        return []
    follows = sum(1 for happened, counted in item["firm"]["follows"] if start < happened <= then and counted <= then)
    out = [_line("Known", words["firm_after"].format(days=every, day=ui.long_date(start.isoformat()), who=who, follows=_count(follows, words, "follow")))]
    groups = [(own, words["whose_own"].format(who=who))] + ([(practice, words["whose_practice"])] if sees else [])
    chosen = None
    for group, whose in groups:
        counts = _firm_counts(group["each"], then, conf, key)["follow"]
        if len(counts["signed"]) >= least and len(counts["lost"]) >= least:
            chosen = (whose, counts)
            break
    whose, counts = chosen or (groups[0][1], _firm_counts(own["each"], then, conf, key)["follow"])
    out.append(_line("Inferred" if chosen else "Unknown", words["firm_then_ref"].format(whose=whose, then=ui.long_date(then.isoformat()), signed=_side(counts["signed"], words, least), lost=_side(counts["lost"], words, least))))
    return out


# ----------------------------------------------------------------------------- the measures, as plain numbers


def measures(group: list[dict], on: date, conf: dict, fconf: dict, there: bool = False) -> dict:
    """Every number of the way of working for one group of sales (a leader's, or the practice's), as lists of values
    with the sales they rest on. Nothing is worded or judged here."""
    steps = _step_kinds(conf, fconf)
    contact, meetings = set(conf["contact"]), set(conf["meetings"])
    out: dict = {"sales": len(group), "open": 0, "signed": 0, "lost": 0, "steps": {}, "took": {"signed": [], "lost": []}, "on": on, "there": there}
    out["gaps"], out["gap_sales"], out["quiet"], out["before_proposal"] = [], 0, {"signed": [], "lost": []}, []
    out["roles"], out["meeting_sales"], out["pairs"], out["checks"] = Counter(), 0, defaultdict(list), defaultdict(list)
    out["order"] = {item["key"]: [0, 0] for item in conf["order"]}
    out["at_end"] = {item["key"]: {"signed": 0, "lost": 0} for item in conf["at_the_end"]}
    for step in conf["steps"]:
        out["steps"][step["key"]] = []
    horizon = timedelta(days=int(fconf["horizon_days"]))
    out["after"] = {"sales": 0, "signed": 0, "lost": 0, "open": 0}
    out["each"] = []  # each sale's own dates and waits, so an open sale is set against the others, never itself
    path = list(conf["path"])
    for sale in group:
        until = _until(sale, on)
        out[sale["ended"] or "open"] += 1
        first = {key: _first(sale, kinds, until) for key, kinds in steps.items()}
        for step in conf["steps"]:
            if first[step["key"]] is not None:
                out["steps"][step["key"]].append((first[step["key"]] - sale["start"]).days)
        if sale["ended"]:
            out["took"][sale["ended"]].append((sale["ended_on"] - sale["start"]).days)
            for item in conf["at_the_end"]:
                if _first(sale, set(fconf[item["reads"]]), until) is not None:
                    out["at_end"][item["key"]][sale["ended"]] += 1
        # what became of it within the horizon, for a sale whose whole horizon had passed by the date
        if sale["known"] + horizon <= on:
            out["after"]["sales"] += 1
            within = sale["end"] is not None and sale["end"] <= sale["known"] + horizon
            out["after"][sale["ended"] if within else "open"] += 1
        # from one main step to the next, in the usual order
        dated = dict(first) | {"signed": sale["ended_on"] if sale["ended"] == "signed" else None}
        for earlier, later in zip(["opened", *path], path):
            start = sale["start"] if earlier == "opened" else dated.get(earlier)
            if start is not None and dated.get(later) is not None and dated[later] >= start:
                out["pairs"][(earlier, later)].append((dated[later] - start).days)
        for item in conf["order"]:
            then = _first(sale, set(item["then"]), until)
            if then is None or (item.get("with") and _first(sale, set(item["with"]), until) is None):
                continue
            out["order"][item["key"]][1] += 1
            came = _first(sale, set(item["first"]), until)
            out["order"][item["key"]][0] += int(came is not None and came <= then)
        days = _contacts(sale, contact, until)
        waits = [(later - earlier).days for earlier, later in zip(days, days[1:])]
        out["gaps"] += waits
        out["gap_sales"] += int(bool(waits))
        out["each"].append({"key": (sale["account_id"], sale["opportunity"]), "ended": sale["ended"], "end": sale["end"], "ended_on": sale["ended_on"], "dated": {"opened": sale["start"], **dated}, "gaps": waits})
        if there:
            out["each"][-1]["firm"] = _firm_sale(sale, until, first, conf, fconf)
        if sale["ended"]:
            out["quiet"][sale["ended"]].append((until - (days[-1] if days else sale["start"])).days)
            out["each"][-1]["quiet"] = out["quiet"][sale["ended"]][-1]
        met = [item for item in sale["records"] if item["kind"] in meetings and sale["start"] <= item["happened"] <= until]
        out["meeting_sales"] += int(bool(met))
        out["roles"].update(item["role"].strip() for item in met)
        if first.get("proposal") is not None:
            out["before_proposal"].append(sum(1 for item in sale["records"] if item["kind"] in meetings and item["happened"] <= first["proposal"]))
            out["each"][-1]["before"] = out["before_proposal"][-1]
        for opens, clears in fconf["checks"]:
            opened = _first(sale, {opens}, until)
            cleared = _first(sale, {clears}, until)
            if opened is not None and cleared is not None and cleared >= opened:
                out["checks"][opens].append((cleared - opened).days)
    return out


# ----------------------------------------------------------------------------- checked against chance


def _middle_of(values: list, least: int) -> float | None:
    return float(median(values)) if len(values) >= least else None


def _share_of(pairs: list, least: int) -> float | None:
    """k of n, pooled over the sales that have any: the sales are pairs (k, n)."""
    pairs = [(k, n) for k, n in pairs if n]
    return sum(k for k, _n in pairs) / sum(n for _k, n in pairs) if len(pairs) >= least else None


def _statistics(conf: dict, there: bool) -> list[tuple]:
    """Every figure of the way of working that is a middle value or a share, as (section, row, the figure of a group of
    sales, or None when it rests on too few). The same figures the tables show, counted from each sale's own values."""
    words, firm = conf["words"], conf["firm"]
    least = int(conf["min_group"])
    out = []
    for step in conf["steps"]:
        out.append(("time", step["row"], lambda items, key=step["key"]: _middle_of([(item["dated"][key] - item["dated"]["opened"]).days for item in items if item["dated"].get(key) is not None], least)))
    for outcome in ("signed", "lost"):
        out.append(("time", words[f"{outcome}_row"], lambda items, outcome=outcome: _middle_of([(item["ended_on"] - item["dated"]["opened"]).days for item in items if item["ended"] == outcome], least)))
    out.append(("touch", words["gap_row"], lambda items: float(median([gap for item in items for gap in item["gaps"]])) if sum(1 for item in items if item["gaps"]) >= least else None))
    for outcome in ("signed", "lost"):
        out.append(("touch", words[f"quiet_{outcome}_row"], lambda items, outcome=outcome: _middle_of([item["quiet"] for item in items if item["ended"] == outcome and "quiet" in item], least)))
    out.append(("who", words["before_proposal"], lambda items: _middle_of([item["before"] for item in items if "before" in item], least)))
    if there:
        def logged(items):
            return [item["firm"] for item in items if "firm" in item]

        out.append(("firm", words["firm_answer_row"], lambda items: float(median([value for mine in logged(items) for _day_, value in mine["answers"] if value is not None])) if sum(1 for mine in logged(items) if mine["answers"]) >= least and any(value is not None for mine in logged(items) for _day_, value in mine["answers"]) else None))
        out.append(("firm", words["firm_prep_row"].format(days=firm["prep_days"]), lambda items: _share_of([(sum(mine["prepared"]), len(mine["prepared"])) for mine in logged(items)], least)))
        out.append(("firm", words["firm_present_row"], lambda items: _share_of([(sum(mine["present"]), len(mine["present"])) for mine in logged(items)], least)))
        out.append(("firm", words["firm_gap_row"], lambda items: float(median([gap for mine in logged(items) for gap in mine["gaps"]])) if sum(1 for mine in logged(items) if mine["gaps"]) >= least else None))
        out.append(("firm", words["firm_people_row"], lambda items: _middle_of([mine["people"] for mine in logged(items) if mine["people"] is not None], least)))
        out.append(("firm", words["firm_review_row"], lambda items: _share_of([(int(mine["reviewed"]), 1) for mine in logged(items) if mine["reviewed"] is not None], least)))
        out.append(("firm", words["firm_draft_row"], lambda items: _middle_of([mine["drafted"] for mine in logged(items) if mine["drafted"] is not None], least)))
    return out


def _chance(found: dict, leader: str, own: dict, practice: dict, conf: dict) -> dict:
    """Is each of the leader's figures more than chance? The same figure is counted on many random draws of as many of
    the practice's sales as the leader has (the same draws each time: a fixed seed); a figure inside the middle share
    of those draws is within chance. {section: [the rows outside it]} for each section with a figure checked. Kept with
    the list's measures."""
    key = (leader or "").strip().lower()
    kept = found.setdefault("chance", {})
    if key in kept:
        return kept[key]
    least = int(conf["min_group"])
    mine, theirs = own["each"], practice["each"]
    out: dict[str, list[str]] = {}
    if least <= len(mine) < len(theirs):
        draws, share = int(conf["chance_draws"]), float(conf["chance_share"])
        rng = np.random.default_rng(int(conf["chance_seed"]))
        picks = [rng.choice(len(theirs), size=len(mine), replace=False) for _ in range(draws)]
        for section, row, figure in _statistics(conf, own["there"]):
            value = figure(mine)
            if value is None:
                continue
            drawn = [found_ for found_ in (figure([theirs[index] for index in pick]) for pick in picks) if found_ is not None]
            if len(drawn) < draws // 2:
                continue
            low, high = np.quantile(drawn, [(1 - share) / 2, 1 - (1 - share) / 2])
            out.setdefault(section, [])
            if not low - 1e-9 <= value <= high + 1e-9:
                out[section].append(row)
    kept[key] = out
    return out


def _chance_line(rows: list[str], who: str, count: int, conf: dict) -> dict:
    words = conf["words"]
    said = {"draws": f"{int(conf['chance_draws']):,}", "n": count, "who": who, "share": f"{int(float(conf['chance_share']) * 100 + 0.5)} in 100"}
    if not rows:
        return _line("Inferred", words["chance_within"].format(**said))
    named = ", ".join(f'"{row}"' for row in rows)
    return _line("Inferred", words["chance_outside_one" if len(rows) == 1 else "chance_outside_many"].format(rows=named, **said))


# ----------------------------------------------------------------------------- in words


def _n(value: float) -> int:
    """A middle value as a whole number, a half rounded away from zero."""
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)


def _days(value: float, words: dict) -> str:
    count = _n(value)
    said = words["day_one"] if abs(count) == 1 else words["day_many"].format(n=abs(count))
    return words["days_before"].format(days=said) if count < 0 else said


def _count(count: int, words: dict, what: str) -> str:
    return words[f"{what}_one"] if count == 1 else words[f"{what}_many"].format(n=count)


def _ago(days: int, words: dict) -> str:
    return words["today"] if days < 1 else words["before"].format(days=_days(days, words))


def _enough(values, conf: dict) -> bool:
    return len(values) >= int(conf["min_group"])


def _too_few(count: int, words: dict) -> str:
    return words["too_few"].format(n=count)


def _cells(own: str, practice: str, sees: bool) -> dict:
    return {"own": own, "practice": practice if sees else ""}


def _line(kind: str, text: str) -> dict:
    """One labelled statement. It starts with a capital, whatever word a setting put first ("the practice's")."""
    return {"kind": kind, "text": text[:1].upper() + text[1:]}


def _time_cell(values: list, of: int, conf: dict) -> str:
    words = conf["words"]
    if not _enough(values, conf):
        return _too_few(len(values), words)
    return words["time_cell"].format(reached=words["reached"].format(k=len(values), n=of), middle=words["middle"].format(days=_days(median(values), words)))


def _took_cell(values: list, conf: dict) -> str:
    words = conf["words"]
    if not _enough(values, conf):
        return _too_few(len(values), words)
    span = words["span"].format(low=_days(min(values), words), high=_days(max(values), words))
    return words["took_cell"].format(sales=_count(len(values), words, "sale"), middle=words["middle"].format(days=_days(median(values), words)), span=span)


def _sections(own: dict, practice: dict, leader: str, sees: bool, conf: dict, fconf: dict, book: dict, state: dict) -> list[dict]:
    """The way of working as sections of rows: the leader's figure and, for a role that sees the practice's totals,
    the practice's beside it."""
    words = conf["words"]
    who = short(leader)
    head = [who, words["practice"]] if sees else [who]
    least = int(conf["min_group"])
    months = int(int(fconf["horizon_days"]) / 30 + 0.5)
    out = []

    # the book
    lines = []
    if not book["companies"]:
        lines.append(_line("Known", words["book_no_company"].format(leader=leader)))
    elif not own["sales"]:
        lines.append(_line("Known", words["book_none"].format(leader=leader, companies=_count(book["companies"], words, "company"))))
    else:
        lines.append(
            _line(
                "Known",
                words["book"].format(leader=leader, companies=_count(book["companies"], words, "company"), opened=_count(own["sales"], words, "opened"), open=own["open"], signed=own["signed"], lost=own["lost"]),
            )
        )
    if book["companies"] and book["no_sale"]:
        lines.append(_line("Known", words["book_no_sale"].format(n=book["no_sale"])))
    # the same counts as figures, each a number with a short word under it (look B's handover page draws them)
    figures = []
    if book["companies"]:
        figures.append({"key": "companies", "n": book["companies"], "short": words["figure_company" if book["companies"] == 1 else "figure_companies"]})
    if book["companies"] and own["sales"]:
        figures.append({"key": "opened", "n": own["sales"], "short": words["figure_opened_one" if own["sales"] == 1 else "figure_opened"]})
        figures += [{"key": key, "n": own[key], "short": words[f"figure_{key}"]} for key in ("open", "signed", "lost")]
    out.append({"key": "book", "title": words["book_title"], "kind": "Known", "lines": lines, "figures": figures})

    # how long the sales take
    rows = []
    for step in conf["steps"]:
        rows.append({"text": step["row"]} | _cells(_time_cell(own["steps"][step["key"]], own["sales"], conf), _time_cell(practice["steps"][step["key"]], practice["sales"], conf), sees))
    for outcome in ("signed", "lost"):
        rows.append({"text": words[f"{outcome}_row"]} | _cells(_took_cell(own["took"][outcome], conf), _took_cell(practice["took"][outcome], conf), sees))
    out.append({"key": "time", "title": words["time_title"], "kind": "Known", "head": [words["time_head"], *head], "rows": rows, "notes": [words["time_note"], words["middle_note"].format(least=least)]})

    # what became of the sales, six months on
    def after(found: dict) -> str:
        if found["after"]["sales"] < least:
            return _too_few(found["after"]["sales"], words)
        return words["after"].format(sales=_count(found["after"]["sales"], words, "sale"), months=months, signed=found["after"]["signed"], lost=found["after"]["lost"], open=found["after"]["open"])

    out.append({"key": "after", "title": words["after_title"].format(months=months), "kind": "Known", "head": ["", *head], "rows": [{"text": words["after_row"].format(months=months)} | _cells(after(own), after(practice), sees)], "notes": []})

    # the order of things
    def order(found: dict, item: dict) -> str:
        yes, among = found["order"][item["key"]]
        return words["order_cell"].format(k=yes, n=among, among=item["among"]) if among >= least else _too_few(among, words)

    out.append(
        {
            "key": "order",
            "title": words["order_title"],
            "kind": "Known",
            "head": ["", *head],
            "rows": [{"text": item["text"]} | _cells(order(own, item), order(practice, item), sees) for item in conf["order"]],
            "notes": [],
        }
    )

    # who the meetings are with
    def roles(found: dict) -> str:
        total = sum(found["roles"].values())
        if found["meeting_sales"] < least:
            return _too_few(found["meeting_sales"], words)
        ranked = sorted(found["roles"].items(), key=lambda item: (-item[1], item[0]))
        more = len(ranked) - 3
        return "; ".join(words["who_cell"].format(role=role or words["no_role"], k=count, n=total) for role, count in ranked[:3]) + (words["who_more_one"] if more == 1 else words["who_more"].format(n=more) if more > 1 else "")

    def before(found: dict) -> str:
        values = found["before_proposal"]
        if not _enough(values, conf):
            return _too_few(len(values), words)
        return words["before_cell"].format(middle=words["middle"].format(days=_count(_n(median(values)), words, "meeting")), sales=_count(len(values), words, "sale"))

    out.append(
        {
            "key": "who",
            "title": words["who_title"],
            "kind": "Known",
            "head": ["", *head],
            "rows": [{"text": words["who_row"]} | _cells(roles(own), roles(practice), sees), {"text": words["before_proposal"]} | _cells(before(own), before(practice), sees)],
            "notes": [],
        }
    )

    # how often in touch
    def gaps(found: dict) -> str:
        if found["gap_sales"] < least:
            return _too_few(found["gap_sales"], words)
        return words["gap_cell"].format(middle=words["middle"].format(days=_days(median(found["gaps"]), words)), waits=_count(len(found["gaps"]), words, "wait"), sales=_count(found["gap_sales"], words, "sale"))

    def quiet(found: dict, outcome: str) -> str:
        values = found["quiet"][outcome]
        if not _enough(values, conf):
            return _too_few(len(values), words)
        return words["quiet_cell"].format(middle=words["middle"].format(days=_days(median(values), words)), sales=_count(len(values), words, "sale"))

    out.append(
        {
            "key": "touch",
            "title": words["touch_title"],
            "kind": "Known",
            "head": ["", *head],
            "rows": [
                {"text": words["gap_row"]} | _cells(gaps(own), gaps(practice), sees),
                {"text": words["quiet_signed_row"]} | _cells(quiet(own, "signed"), quiet(practice, "signed"), sees),
                {"text": words["quiet_lost_row"]} | _cells(quiet(own, "lost"), quiet(practice, "lost"), sees),
            ],
            "notes": [words["touch_what"], words["outreach"].format(n=_count(book["outreach"], words, "outreach"))],
        }
    )

    firm, firm_end = _firm_sections(own, practice, who, head, sees, conf, state)
    out.append(firm)

    # what the notes record
    lines = []
    if not book["notes"]:
        lines.append(_line("Known", words["notes_none"]))
    else:
        lines.append(_line("Known", words["notes"].format(n=_count(book["notes"], words, "note"))))
        lines += [_line("Known", words["notes_fact"].format(label=label, n=count)) for label, count in book["note_facts"]]
        if book["notes_no_fact"]:
            lines.append(_line("Known", words["notes_no_fact"].format(n=book["notes_no_fact"])))
        lines += [_line("Known", words["notes_writer"].format(name=name or words["no_writer"], n=count)) for name, count in book["note_writers"]]
    out.append({"key": "notes", "title": words["notes_title"], "kind": "Known", "lines": lines})

    # what was on the record when a sale ended, signed against lost
    def at_end(found: dict) -> dict:
        if found["signed"] < least or found["lost"] < least:
            return {"empty": words["end_too_few"].format(signed=found["signed"], lost=found["lost"], least=least), "rows": []}
        return {
            "empty": "",
            "rows": [
                {"text": item["text"], "signed": words["had_cell"].format(k=found["at_end"][item["key"]]["signed"], n=found["signed"]), "lost": words["had_cell"].format(k=found["at_end"][item["key"]]["lost"], n=found["lost"])}
                for item in conf["at_the_end"]
            ],
        }

    groups = [{"whose": who} | at_end(own)] + ([{"whose": words["practice"]} | at_end(practice)] if sees else [])
    out.append({"key": "end", "title": words["end_title"], "kind": "Known", "head": ["", words["end_head_signed"], words["end_head_lost"]], "groups": groups, "notes": [words["end_note"]]})
    out.append(firm_end)
    return _few(out, words)


def _few(sections: list[dict], words: dict) -> list[dict]:
    """Each row of a table says which of its cells rest on too few sales to give a figure ("few": the cells' keys),
    so a page can draw "Too few to say" apart without reading the words. The cells are this module's own words."""
    few = words["too_few"].split("{", 1)[0]
    for section in sections:
        for row in section.get("rows") or []:
            row["few"] = [key for key in ("own", "practice") if str(row.get(key) or "").startswith(few)]
        for group in section.get("groups") or []:
            for row in group["rows"]:
                row["few"] = [key for key in ("signed", "lost") if str(row.get(key) or "").startswith(few)]
    return sections


def _book(found: dict, leader: str, own: list[dict], cfg: dict | None, conf: dict) -> dict:
    """The counts that are about the leader's companies and not about a sale: how many, the outreach, the notes."""
    labels = (cfg or load_all())["signal_by_id"]
    mine = [account_id for account_id, (_name, owner) in found["accounts"].items() if same(owner, leader)]
    with_sale = {sale["account_id"] for sale in own}
    outreach = set(conf["outreach"])
    notes = [note for account_id in mine for note in found["notes"].get(account_id, [])]
    read = Counter()  # the facts the rules read in those notes, by kind
    made = set()
    for account_id in mine:
        written = {note["record_id"] for note in found["notes"].get(account_id, [])}
        for item in found["records"].get(account_id, []):
            if item["record_id"] in written:
                read[item["kind"]] += 1
                made.add(item["record_id"])
    facts = sorted(((labels.get(kind, {}).get("label") or kind, count) for kind, count in read.items()), key=lambda item: (-item[1], item[0]))
    writers = sorted(Counter(note["author"] for note in notes).items(), key=lambda item: (-item[1], item[0]))
    return {
        "companies": len(mine),
        "no_sale": len([account_id for account_id in mine if account_id not in with_sale]),
        "outreach": sum(1 for account_id in mine for item in found["records"].get(account_id, []) if item["kind"] in outreach),
        "notes": len(notes),
        "note_facts": facts,
        "notes_no_fact": len([note for note in notes if note["record_id"] not in made]),
        "note_writers": writers,
    }


def _own(found: dict, leader: str) -> list[dict]:
    return [sale for sale in found["sales"] if same(sale["owner"], leader)]


def _measured(found: dict, leader: str | None, on: date, conf: dict, fconf: dict) -> dict:
    """The measures of one leader's sales (or, with no leader, of the whole practice's), counted once for this list
    and date."""
    key = (leader or "").strip().lower() if leader is not None else None
    if key not in found["measures"]:
        found["measures"][key] = measures(found["sales"] if leader is None else _own(found, leader), on, conf, fconf, found["firm"]["there"])
    return found["measures"][key]


def _sees(user: dict | None) -> bool:
    """The practice's figures count every leader's sales: only for a role that sees the practice's totals."""
    return user is None or access.sees_practice(user)


def profile(conn, review: str, leader: str, user: dict | None = None, cfg: dict | None = None) -> dict:
    """Part 1: one leader's way of working, in plain words and numbers, from the records of the companies whose owner
    on the target list is that name. Nothing is stored."""
    conf, fconf = settings(cfg), forecast.settings(cfg)
    words = conf["words"]
    found = read(conn, review, cfg)
    on = _day(review)
    sees = _sees(user)
    who = short(leader)
    own, practice = _measured(found, leader, on, conf, fconf), _measured(found, None, on, conf, fconf)
    sections = _sections(own, practice, leader, sees, conf, fconf, _book(found, leader, _own(found, leader), cfg, conf), found["firm"])
    checked = _chance(found, leader, own, practice, conf) if sees else {}
    for section in sections:
        section["chance"] = _chance_line(checked[section["key"]], who, own["sales"], conf) if section["key"] in checked else None
    said = {"draws": f"{int(conf['chance_draws']):,}", "n": own["sales"], "who": who, "share": f"{int(float(conf['chance_share']) * 100 + 0.5)} in 100"}
    return {
        "title": words["way_title"].format(who=who),
        "sections": sections,
        "chance_note": words["chance_note"].format(**said) if sees and checked else "",
    }


# ----------------------------------------------------------------------------- an open company against that way


def _reference(own: list, practice: list, sees: bool, conf: dict, who: str) -> tuple[list, str]:
    """The values an open company is set against: the leader's own when they are enough, else the practice's for a
    role that sees its totals, else none. With whose they are, in words."""
    words = conf["words"]
    if _enough(own, conf):
        return own, words["whose_own"].format(who=who)
    if sees and _enough(practice, conf):
        return practice, words["whose_practice"]
    return [], ""


def _name(sale: dict, words: dict) -> str:
    return sale["company"] if sale["of"] == 1 else words["opportunity_of"].format(company=sale["company"], number=sale["number"], of=sale["of"])


def _followed(group: dict, key: tuple, earlier: str, later: str, waited: int, on: date) -> tuple[int, int, list[int]]:
    """Among a group's other sales that had `earlier` on the record (or, for "opened", every other sale): how many
    could be followed `waited` days on from it, how many of those had `later` by then, and the days `later` took in
    every one where it came. A sale can be followed when `later` came within that time, when it has ended (so it
    never will), or when that many days had passed by the date. A sale still open whose step came fewer days ago is
    left out: how it goes on is not known yet. Counting only the sales that went on to `later` would make every open
    sale look late."""
    n = k = 0
    took = []
    for other in group["each"]:
        if other["key"] == key:
            continue
        start, end = other["dated"].get(earlier), other["dated"].get(later)
        if start is None:
            continue
        if end is not None and end >= start:
            took.append((end - start).days)
        within = end is not None and end <= start + timedelta(days=waited)
        if within or other["ended"] or (on - start).days >= waited:
            n += 1
            k += int(within)
    return n, k, took


def _standing(sale: dict, own: dict, practice: dict, on: date, leader: str, sees: bool, conf: dict, fconf: dict, there: bool = False) -> dict:
    """One open sale against the leader's own way: what is on its record (Known), and how that sits among the
    leader's sales (Inferred). It says how long, never whether that is good or bad."""
    words = conf["words"]
    who = short(leader)
    steps = _step_kinds(conf, fconf)
    named = {step["key"]: step for step in conf["steps"]}
    lines = []
    age = (on - sale["start"]).days
    lines.append(_line("Known", words["age"].format(age=_days(age, words), day=ui.long_date(sale["start"].isoformat()))))
    values, whose = _reference(own["took"]["signed"], practice["took"]["signed"], sees, conf, who)
    if values:
        lines.append(_line("Inferred", words["age_ref"].format(whose=whose, n=len(values), middle=_days(median(values), words), high=_days(max(values), words), k=sum(1 for value in values if value < age))))
    else:
        lines.append(_line("Unknown", words["age_too_few"].format(n=len(own["took"]["signed"]))))

    # the last main step on the record, and the one after it in the usual order
    path = [key for key in conf["path"] if key != "signed"]
    first = {key: _first(sale, steps[key], on) for key in path}
    done = [key for key in path if first[key] is not None]
    last = done[-1] if done else "opened"
    after = conf["path"][conf["path"].index(last) + 1] if done else conf["path"][0]
    last_day = first[last] if done else sale["start"]
    waited = (on - last_day).days
    the_last = named[last]["the"] if done else words["opened_word"]
    a_next = words["signed_a"] if after == "signed" else named[after]["a"]
    if not done:
        lines.append(_line("Known", words["step_none"].format(day=ui.long_date(last_day.isoformat()), ago=_ago(waited, words))))
    else:
        lines.append(_line("Known", words["step"].format(last=the_last, day=ui.long_date(last_day.isoformat()), ago=_ago(waited, words), next=a_next[0].upper() + a_next[1:])))
    key = (sale["account_id"], sale["opportunity"])
    least = int(conf["min_group"])
    found = None
    for group, whose in ((own, words["whose_own"].format(who=who)), (practice, words["whose_practice"])):
        if group is practice and not sees:
            break
        n, k, took = _followed(group, key, last, after, waited, on)
        if n >= least:
            found = (whose, n, k, took)
            break
    if found is None:
        n = _followed(own, key, last, after, waited, on)[0]
        lines.append(_line("Unknown", words["step_too_few_opened" if not done else "step_too_few"].format(last=named[last]["a"] if done else the_last, n=n)))
    else:
        whose, n, k, took = found
        said = []
        if waited >= 1:
            said.append(words["step_by_opened" if not done else "step_by"].format(whose=whose, n=n, k=k, last=named[last]["a"] if done else the_last, next=a_next, waited=_days(waited, words)))
        if len(took) >= least:
            said.append(words["step_ref"].format(middle=_days(median(took), words), m=len(took)))
        if said:
            lines.append(_line("Inferred", " ".join(said)))

    # the last contact
    days = _contacts(sale, set(conf["contact"]), on)
    silent = (on - (days[-1] if days else sale["start"])).days
    if days:
        lines.append(_line("Known", words["contact"].format(day=ui.long_date(days[-1].isoformat()), ago=_ago(silent, words))))
    else:
        lines.append(_line("Known", words["contact_none"].format(day=ui.long_date(sale["start"].isoformat()), ago=_ago(silent, words))))
    found = None
    for group, whose in ((own, words["whose_own"].format(who=who)), (practice, words["whose_practice"])):
        if group is practice and not sees:
            break
        others = [other for other in group["each"] if other["key"] != key]
        gaps, with_gaps = [gap for other in others for gap in other["gaps"]], sum(1 for other in others if other["gaps"])
        if with_gaps >= least:
            found = (whose, gaps, with_gaps)
            break
    if found is not None:
        whose, gaps, with_gaps = found
        lines.append(
            _line(
                "Inferred",
                words["contact_ref"].format(
                    whose=whose, middle=_days(median(gaps), words), waits=_count(len(gaps), words, "wait"), sales=_count(with_gaps, words, "sale"), k=sum(1 for value in gaps if value < silent), n=len(gaps)
                ),
            )
        )
    else:
        lines.append(_line("Unknown", words["contact_too_few"].format(n=sum(1 for other in own["each"] if other["key"] != key and other["gaps"]))))

    # a check that was opened and is not cleared
    for opens, clears in fconf["checks"]:
        opened = _first(sale, {opens}, on)
        if opened is None or _first(sale, {clears}, on) is not None:
            continue
        check = conf["checks"].get(opens, opens)
        open_for = (on - opened).days
        lines.append(_line("Known", words["check"].format(check=check, day=ui.long_date(opened.isoformat()), ago=_ago(open_for, words))))
        values, whose = _reference(own["checks"].get(opens, []), practice["checks"].get(opens, []), sees, conf, who)
        if values:
            lines.append(_line("Inferred", words["check_ref"].format(whose=whose, check=check, middle=_days(median(values), words), n=len(values), k=sum(1 for value in values if value < open_for))))
        else:
            lines.append(_line("Unknown", words["check_too_few"].format(n=len(own["checks"].get(opens, [])))))
    lines += _firm_open(sale, own, practice, on, who, sees, conf, fconf, there, first, done)
    lines.append(_line("Unknown", words["not_theirs"].format(who=who)))
    return {"id": sale["account_id"], "opportunity": sale["opportunity"], "name": _name(sale, words), "lines": lines}


def standing(conn, review: str, account_id: str, user: dict | None = None, cfg: dict | None = None) -> list[dict]:
    """Part 2 for one company: each of its open opportunities against its leader's own way. [] when it has none."""
    conf, fconf = settings(cfg), forecast.settings(cfg)
    found = read(conn, review, cfg)
    on = _day(review)
    leader = found["accounts"].get(account_id, ("", ""))[1]
    own, practice = _measured(found, leader, on, conf, fconf), _measured(found, None, on, conf, fconf)
    return [_standing(sale, own, practice, on, leader, _sees(user), conf, fconf, found["firm"]["there"]) for sale in found["sales"] if sale["account_id"] == account_id and not sale["ended"]]


# ----------------------------------------------------------------------------- could it have been seen coming?


def _band(value: float, fconf: dict) -> str:
    low, high = fconf["bands"]
    return "low" if value < low else "high" if value >= high else "mid"


def _said(value: float | None, words: dict) -> str:
    if value is None:
        return words["said_none"]
    if value < 0.05:
        return words["said_low"]
    if value > 0.95:
        return words["said_high"]
    return words["said"].format(n=max(1, min(9, int(value * 10 + 0.5))))


def _look(conn, sale: dict, then: date, cfg: dict | None) -> dict:
    """What the forecast said about this opportunity on one earlier date, learning only from what was on the record
    by that date: {"chance": a number or None, "why": "" | "little" | "other", "learned", "inputs"}."""
    fconf = forecast.settings(cfg)
    learned = forecast.learn(conn, then.isoformat(), cfg)
    if not learned["enough"]:
        return {"chance": None, "why": "little", "signed": learned["signed"]}
    then_sale = next((other for other in learned["sales"].get(sale["account_id"], []) if other["opportunity"] == sale["opportunity"]), None)
    if then_sale is None or then_sale["end"] is not None:
        return {"chance": None, "why": "other", "signed": learned["signed"]}
    here = forecast.inputs(then_sale, then, fconf)
    return {"chance": float(forecast.chance(learned["weights"], np.array([here]))[0]), "why": "", "learned": learned, "inputs": here, "sale": then_sale}


def _moved(conn, sale: dict, before: dict | None, at: dict, cfg: dict | None, conf: dict) -> dict:
    """What changed between the look before and the look at which the forecast first pointed to the end, by the
    forecast as it was at the later look: the inputs that differ, in the forecast's own words, and the records of this
    sale that counted between the two. When no input differs, the forecast itself had learned from more history."""
    words, fconf = conf["words"], forecast.settings(cfg)
    day = ui.long_date(at["date"].isoformat())
    if before is None:
        return {"title": "", "text": words["moved_first"].format(day=day), "items": [], "records_title": "", "records": []}
    gone = ui.long_date(before["date"].isoformat())
    if before["chance"] is None:
        return {"title": "", "text": words["moved_no_before"].format(before=gone), "items": [], "records_title": "", "records": []}
    learned, then_sale = at["learned"], at["sale"]
    earlier = np.array(forecast.inputs(then_sale, before["date"], fconf))
    effects = learned["weights"][1:] * (np.array(at["inputs"]) - earlier)
    # the same records, read by the later look's forecast: was it already across the line? then the forecast moved
    already = float(forecast.chance(learned["weights"], np.array([earlier]))[0])
    if _band(already, fconf) == _band(at["chance"], fconf):
        return {"title": "", "text": words["moved_model"].format(before=gone, day=day), "items": [], "records_title": "", "records": []}
    order = sorted(range(len(forecast.INPUTS)), key=lambda index: (-abs(effects[index]), index))
    items = [
        {"text": forecast._reason(forecast.INPUTS[index], then_sale, at["date"], fconf), "effect": words["raises"] if effects[index] > 0 else words["lowers"]}
        for index in order
        if abs(effects[index]) > 1e-9
    ][: int(fconf["shown_reasons"])]
    read_kinds = _forecast_kinds(fconf)
    records = [
        _record(item)
        for item in sale["records"]
        if before["date"] < item["counted"] <= at["date"] and item["kind"] in read_kinds
    ]
    return {
        "title": words["moved_title"].format(before=gone),
        "text": "",
        "items": items,
        "records_title": words["moved_records"] if records else "",
        "records": records,
        "no_record": "" if records else words["moved_no_record"],
    }


def _forecast_kinds(fconf: dict) -> set:
    """Every kind of record the forecast reads."""
    read = set().union(*[set(fconf[group]) for group in ("step_forward", "client_took_part", "discovery", "decision_maker", "need", "proposal", "verbal", "setbacks", "bills")])
    return read | {kind for pair in fconf["checks"] for kind in pair} | set(fconf["signed"]) | set(fconf["lost"])


def _record(item: dict) -> dict:
    """One record as its own sentence, the one the time line shows, with its date in words."""
    from dashboard.views.words import long_dates

    return {"date": ui.long_date(item["happened"].isoformat()), "summary": long_dates(item["summary"])}


def _seen(conn, sale: dict, review: str, cfg: dict | None) -> dict:
    """One finished sale: what the forecast said at each look while it was open, and what that comes to."""
    conf, fconf = settings(cfg), forecast.settings(cfg)
    words = conf["words"]
    end, ended_on, outcome = sale["end"], sale["ended_on"], sale["ended"]
    months = int(int(fconf["horizon_days"]) / 30 + 0.5)
    every = int(fconf["snapshot_every_days"])
    out: dict = {
        "id": sale["account_id"],
        "opportunity": sale["opportunity"],
        "name": _name(sale, words),
        "outcome": outcome,
        "ended": _line("Known", words[outcome].format(day=ui.long_date(ended_on.isoformat()), days=_days((ended_on - sale["start"]).days, words))),
    }
    # the two looks at a fixed time before the end
    looks = []
    for days in conf["looks_days"]:
        then = ended_on - timedelta(days=int(days))
        label = conf["words"]["look_words"].get(int(days)) or words["look_days"].format(n=days)
        item = {"days": int(days), "head": words["look_head"].format(label=label, day=ui.long_date(then.isoformat())), "moved": [], "moved_note": ""}
        if then < sale["known"]:
            looks.append(item | _line("Known", words["look_not_open"]) | {"state": "not_open"})
            continue
        found = _look(conn, sale, then, cfg)
        if found["why"] == "little":
            looks.append(item | _line("Known", words["look_too_little"].format(need=fconf["min_signed"], months=months, signed=found["signed"])) | {"state": "little"})
            continue
        if found["why"] == "other":
            looks.append(item | _line("Unknown", words["look_other"]) | {"state": "other"})
            continue
        value = found["chance"]
        fwords = fconf["words"]
        by = ui.long_date((then + timedelta(days=int(fconf["horizon_days"]))).isoformat())
        key = "chance_low" if value < 0.05 else "chance_high" if value > 0.95 else "chance"
        line = fwords[key].format(n=max(1, min(9, int(value * 10 + 0.5))), company=sale["company"], day=by)
        learned = found["learned"]
        effects = learned["weights"][1:] * (np.array(found["inputs"]) - learned["average"])
        order = sorted(range(len(forecast.INPUTS)), key=lambda index: (-abs(effects[index]), index))
        moved = [
            {"text": forecast._reason(forecast.INPUTS[index], found["sale"], then, fconf), "effect": fwords["raises"] if effects[index] > 0 else fwords["lowers"]}
            for index in [index for index in order if abs(effects[index]) >= float(fconf["min_effect"])][: int(fconf["shown_reasons"])]
        ]
        looks.append(item | _line("Inferred", words["look_said"].format(line=line)) | {"state": "said", "band": _band(value, fconf), "moved": moved, "moved_note": fwords["moved_note"] if moved else ""})
    out["looks"] = looks

    # every look while it was open: the forecast's own moments, every 14 days from the day its first CRM record counted
    path = []
    moment = sale["known"]
    while moment < end:
        found = _look(conn, sale, moment, cfg)
        path.append({"date": moment} | found)
        moment += timedelta(days=every)
    out["path_title"], out["path_head"] = words["path_title"], list(words["path_head"])
    out["path"] = [
        {"date": ui.long_date(item["date"].isoformat()), "said": _said(item["chance"], words), "band": words[f"band_{_band(item['chance'], fconf)}"] if item["chance"] is not None else ""}
        for item in path
    ]
    could = [item for item in path if item["chance"] is not None]
    right, wrong = ("high", "low") if outcome == "signed" else ("low", "high")
    low, high = fconf["bands"]
    cut = int(high * 10 + 0.5 + 1e-9) if outcome == "signed" else int(low * 10 - 0.5 + 1e-9)  # the forecast's own rounded words
    out["moved"] = None
    out["history"] = ""
    if not path:
        out["verdict"], out["says"] = "no_looks", _line("Known", words["no_looks"].format(every=every))
        return out
    if not could:
        out["verdict"], out["says"] = "no_history", _line("Known", words["no_history"].format(looks=_count(len(path), words, "look")))
        return out
    if len(could) < len(path):
        out["history"] = words["part_history"].format(could=len(could), looks=_count(len(path), words, "look"), day=ui.long_date(could[0]["date"].isoformat()))
    # the last look at which the forecast could say anything
    at = max(index for index, item in enumerate(path) if item["chance"] is not None)
    last = path[at]
    last_day = ui.long_date(last["date"].isoformat())
    last_days = _days((ended_on - last["date"]).days, words)
    band = _band(last["chance"], fconf)
    if band == right:
        # the first look of the last unbroken run in that band: from then on it stayed there until the end
        index = at
        while index > 0 and path[index - 1]["chance"] is not None and _band(path[index - 1]["chance"], fconf) == right:
            index -= 1
        first = path[index]
        out["verdict"] = "pointed"
        out["says"] = _line("Inferred", words[f"pointed_{outcome}"].format(day=ui.long_date(first["date"].isoformat()), days=_days((ended_on - first["date"]).days, words), n=cut))
        out["moved"] = _moved(conn, sale, path[index - 1] if index > 0 else None, first, cfg, conf)
    elif band == wrong:
        out["verdict"] = "other"
        out["says"] = _line("Inferred", words[f"other_{outcome}"].format(day=last_day, days=last_days, said=_said(last["chance"], words)))
    else:
        out["verdict"] = "either"
        out["says"] = _line("Inferred", words[f"either_{outcome}"].format(day=last_day, days=last_days, said=_said(last["chance"], words)))
    return out


def _seen_kept(conn, found: dict, sale: dict, review: str, cfg: dict | None) -> dict:
    key = (sale["account_id"], sale["opportunity"])
    if key not in found["seen"]:
        found["seen"][key] = _seen(conn, sale, review, cfg)
    return found["seen"][key]


def seen_coming(conn, review: str, account_id: str, user: dict | None = None, cfg: dict | None = None) -> list[dict]:
    """Part 3 for one company: each of its finished opportunities, with what the forecast said before it ended,
    learning only from what was on the record at each look. [] when it has none."""
    found = read(conn, review, cfg)
    return [_seen_kept(conn, found, sale, review, cfg) for sale in found["sales"] if sale["account_id"] == account_id and sale["ended"]]


def _tally(seen: list[dict], whose: str, conf: dict) -> str:
    words = conf["words"]
    counts = Counter(item["verdict"] for item in seen)
    none = counts["no_history"] + counts["no_looks"]
    total = _count(len(seen), words, "finished")
    if none == len(seen):
        return words["tally_all_none"].format(whose=whose, n=total)
    return words["tally"].format(whose=whose, n=total, none=none, rest=len(seen) - none, pointed=counts["pointed"], either=counts["either"], other=counts["other"])


# ----------------------------------------------------------------------------- everything a page needs


def page(conn, review: str, leader: str, user: dict | None = None, cfg: dict | None = None) -> dict | None:
    """Everything the page "How <leader> works" shows, as plain data: titles, sentences and rows, each statement
    labelled Known, Inferred or Unknown. None when this person may not read this leader's way (a signed-in person is
    checked; with no person, as in a test or a script, nothing is checked). Nothing is stored."""
    if user is not None and not may_see(user, leader, review):
        return None
    conf, fconf = settings(cfg), forecast.settings(cfg)
    words = conf["words"]
    found = read(conn, review, cfg)
    on = _day(review)
    who = short(leader)
    sees = _sees(user)
    mine = _own(found, leader)
    there = found["firm"]["there"]
    own, practice = _measured(found, leader, on, conf, fconf), _measured(found, None, on, conf, fconf)
    opened = sorted((sale for sale in mine if not sale["ended"]), key=lambda sale: (sale["company"].lower(), sale["number"]))
    ended = sorted((sale for sale in mine if sale["ended"]), key=lambda sale: (sale["company"].lower(), sale["number"]))
    seen = [_seen_kept(conn, found, sale, review, cfg) | {"firm": _seen_firm(found, sale, own, practice, who, sees, conf)} for sale in ended]
    tally = [_tally(seen, words["whose_own"].format(who=who), conf)] if seen else []
    if seen and sees:
        everyone = [_seen_kept(conn, found, sale, review, cfg) for sale in found["sales"] if sale["ended"]]
        tally.append(_tally(everyone, words["whose_practice"], conf))
    return {
        "name": words["name"],
        "title": words["title"].format(who=who),
        "leader": leader,
        "review": review,
        "basis": _line("Known", words["basis_log" if there else "basis"].format(leader=leader, who=who, day=ui.long_date(review))),
        "labels": dict(words["labels"]),
        "way": profile(conn, review, leader, user, cfg),
        "open": {
            "title": words["open_title"],
            "lede": words["open_lede" if sees else "open_lede_alone"].format(who=who),
            "note": words["open_note"],
            "count": words["open_count"].format(n=_count(len(opened), words, "company")) if opened else "",
            "companies": [_standing(sale, own, practice, on, leader, sees, conf, fconf, found["firm"]["there"]) for sale in opened],
            "empty": "" if opened else words["open_none"].format(who=who),
        },
        "ended": {
            "title": words["ended_title"],
            "lede": words["ended_lede"],
            "low": words["ended_low"],
            "tally_title": words["tally_title"] if tally else "",
            "tally": [_line("Known", text) for text in tally],
            "sales": seen,
            "empty": "" if seen else words["ended_none"].format(who=who),
        },
        "unknown": {"title": words["unknown_title"], "lines": [_line("Unknown", text.format(who=who)) for text in [*words["unknown_log" if there else "unknown_no_log"], *words["unknown"]]]},
        "how": {"title": words["how_title"], "lines": [*words["how"], words["how_made_log" if there else "how_made"], words["how_log" if there else "how_no_log"]]},
        "not": words["not"],
    }


def company(conn, row: dict, review: str, user: dict | None = None, cfg: dict | None = None) -> dict:
    """For one company's page (a tab under Background and proof): its open opportunity against
    its leader's way, and each of its finished ones with what the forecast said before it ended."""
    conf = settings(cfg)
    words = conf["words"]
    found = read(conn, review, cfg)
    leader = found["accounts"].get(row["account_id"], ("", (row.get("owner") or "").strip()))[1]
    who = short(leader)
    out = {
        "name": words["name"],
        "title": words["title"].format(who=who) if leader else words["name"],
        "labels": dict(words["labels"]),
        "empty": "",
        "open_title": "",
        "open": [],
        "ended_title": "",
        "ended_lede": "",
        "ended": [],
        "not": words["not"],
    }
    if not leader:
        return out | {"empty": words["no_leader"]}
    opened = standing(conn, review, row["account_id"], user, cfg)
    on, fconf = _day(review), forecast.settings(cfg)
    own, practice = _measured(found, leader, on, conf, fconf), _measured(found, None, on, conf, fconf)
    sales = {(sale["account_id"], sale["opportunity"]): sale for sale in found["sales"]}
    ended = [item | {"firm": _seen_firm(found, sales[(item["id"], item["opportunity"])], own, practice, who, _sees(user), conf)} for item in seen_coming(conn, review, row["account_id"], user, cfg)]
    if not opened and not ended:
        return out | {"empty": words["company_none"].format(company=row["account_name"], who=who)}
    if opened:
        out["open_title"], out["open"] = words["open_title_one"].format(who=who), opened
    if ended:
        out["ended_title"], out["ended_lede"], out["ended"] = words["ended_title"], words["ended_lede"], ended
    return out
