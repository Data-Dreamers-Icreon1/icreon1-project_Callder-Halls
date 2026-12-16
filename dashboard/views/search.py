"""Search across a person's companies (GET /api/search; asked by Prithvi on November 28, 2026: "If Daniel writes 'What
was the last deal's contract, or what was the information?', everything will be pulled out?").

Plain word matching in the list's own database, with simple stemming and the few synonyms of config/search.yaml: no
model is called and no index is kept. What is read:

- only the companies access.visible gives the person on the review date (AGENTS.md rule 13): their own, and a covered
  leader's while the cover runs, named with their owner. Another leader's record is never found, counted or named;
- only records that had happened and had arrived by the review date (rule 5);
- a probable company match is shown marked "probable match", as the company's Full history shows it, and is never
  given as a company's latest record (rule 7); a record whose company is not known is not read at all;
- the firm's own tasks (rule 36), the target list and the contact list are not records of a company and are left out,
  as on the day-by-day card;
- a note's own words are searched for two kinds of note only, by the rules of the pages that show them: a note
  written on a company's page (Write back), for whoever may open that company on the date, and the person's own
  notes (My notes), for the person who wrote them and nobody else (not a colleague who covers, not management).

What is searched in a record: the sentence the pages already show for it (the rules' own, with its dates written
out), its kind, its person and role, its deal (name, id, fee by the date; the contract type on the contract's own
steps) and the company's name. Every word asked for must be found; a word like "last" asks for each company's newest.
Nothing is decided here: the order is by date, newest first, and never by importance. One order is asked for by the
question itself: a word for the agreement (contract, agreement, signed: agreement_first in the settings) puts the
agreements that were signed before the rest, and the count's sentence says so.

A question with no word to look for ("what was the information") answers with one sentence that says what can be
searched."""

from __future__ import annotations

import re
from urllib.parse import urlencode

from calder_abm.config_loader import load_all
from calder_abm.opportunity_view import fee_as_of, load_revisions, visible_revisions
from calder_abm.util import add_days, loads, money
from dashboard import access, ui
from dashboard.queries import pipeline_rows
from dashboard.views import monday
from dashboard.views.words import FILE_WORD_ONE, RECORD_WORDS, a_or_an, day_short, long_dates, plural, whose, with_owner

# never a record of a company: the lists themselves, and the firm's own tasks (rule 36)
NOT_RECORDS = ("target_account", "contact", "firm_task")
TONE_FILE = "client_replies.csv"
MINE = "my_notes"  # the "file" of a person's own notes (dashboard/my_notes.py): not a record of the list
QUESTION_MOST = 200  # letters of a question that are read


def _conf() -> dict:
    return load_all()["search"]


# ----------------------------------------------------------------------------- words


def stem(word: str) -> str:
    """A word without its ending: signed, signing and signs are sign; proposals is proposal. Simple on purpose."""
    for ending in ("ing", "ed"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[: -len(ending)]
            break
    if word.endswith("s") and not word.endswith("ss") and len(word) >= 4:
        word = word[:-1]
    return word


def _number(word: str) -> str:
    """$360,000, 360,000 and 360k are 360000."""
    bare = word.replace("$", "").replace(",", "")
    if re.fullmatch(r"\d+(\.\d+)?k", bare):
        return str(int(float(bare[:-1]) * 1000))
    return bare if bare.isdigit() else word


def tokens(text: str) -> list[str]:
    """The words of a text, lower case, without endings; an amount as its digits."""
    out = []
    for word in re.findall(r"\$?\d[\d,]*(?:\.\d+)?k?\b|[a-z0-9]+(?:-[a-z0-9]+)*", (text or "").lower().replace("’", "'").replace("'s", " ")):
        word = _number(word)
        out.extend(stem(part) for part in word.split("-") if part)
    return out


def _flat(text: str) -> str:
    return " " + " ".join(tokens(text)) + " "


def read_question(question: str) -> dict:
    """What a question asks for: {"wants": [{"word", "terms": [(flat, prefix)], "others": [words]}], "latest", "first"}.
    A word of a synonym line also looks for the line's other words; a typed word of min_prefix letters or more also
    finds a word that begins with it. "first": the question holds a word that asks for the agreement itself
    (agreement_first in the settings), so signed agreements are given before the rest."""
    conf = _conf()
    min_prefix = int(conf["min_prefix"])
    groups = [[str(word) for word in line] for line in conf["synonyms"]]
    phrases: dict[tuple[str, ...], list[int]] = {}
    for index, line in enumerate(groups):
        for word in line:
            phrases.setdefault(tuple(tokens(word)), []).append(index)
    latest_words = {tuple(tokens(str(word))) for word in conf["latest"]}
    ignored = {stem(str(word).lower()) for word in conf["ignored"]}
    first_words = {tuple(tokens(str(word))) for word in conf["agreement_first"]["words"]}
    longest = max((len(key) for key in [*phrases, *latest_words]), default=1)

    asked = tokens(question[:QUESTION_MOST])
    first = any(tuple(asked[at : at + len(words)]) == words for words in first_words for at in range(len(asked)))
    wants, latest, at = [], False, 0
    while at < len(asked):
        for size in range(min(longest, len(asked) - at), 0, -1):
            piece = tuple(asked[at : at + size])
            if piece in latest_words:
                latest = True
                break
            if piece in phrases:
                typed = " ".join(piece)
                others = list(dict.fromkeys(word for index in phrases[piece] for word in groups[index] if tuple(tokens(word)) != piece))
                shown = next(word for index in phrases[piece] for word in groups[index] if tuple(tokens(word)) == piece)
                terms = [(typed, size == 1 and len(typed) >= min_prefix), *[(" ".join(tokens(word)), False) for word in others]]
                wants.append({"word": shown, "terms": terms, "others": others})
                break
        else:
            size = 1
            word = asked[at]
            if word not in ignored:
                wants.append({"word": word, "terms": [(word, len(word) >= min_prefix and not word.isdigit())], "others": []})
        at += size
    seen, kept = set(), []
    for want in wants:
        if want["word"] not in seen:
            seen.add(want["word"])
            kept.append(want)
    return {"wants": kept, "latest": latest, "first": first}


def _holds(flat: str, term: str, prefix: bool) -> bool:
    return (f" {term}" in flat) if prefix else (f" {term} " in flat)


# ----------------------------------------------------------------------------- the records


def _kind(types: list[str], file: str) -> dict:
    """The record's kind: the first line of kinds in the settings that names one of its signal types, or its file."""
    lines = _conf()["kinds"]
    for line in lines:
        if any(kind in (line.get("types") or []) for kind in types):
            return line
    for line in lines:
        if file in (line.get("files") or []):
            return line
    return {"word": FILE_WORD_ONE.get(file, "record").capitalize(), "words": []}


def _deals(conn, account_ids: set[str], review: str) -> dict[str, dict]:
    """{deal id: its company, name, fee by the date and contract type} for the deals on the deal file by the review
    date (rule 5: the fee is the one on file by then, as the Deals tab says it)."""
    revisions = load_revisions(conn)
    out = {}
    for row in conn.execute("SELECT opportunity_id, account_id, opportunity_name, contract_type FROM opportunities"):
        history = revisions.get(row["opportunity_id"], [])
        if row["account_id"] in account_ids and visible_revisions(history, review):
            out[row["opportunity_id"]] = {"account_id": row["account_id"], "name": row["opportunity_name"] or f"Deal {row['opportunity_id']}", "fee": fee_as_of(history, review), "contract": row["contract_type"] or ""}
    return out


def records(conn, account_ids: list[str], review: str) -> list[dict]:
    """Every record of these companies that had happened and had arrived by the review date, with the sentences the
    rules wrote for it. Confident and probable matches only; a probable one says so."""
    if not account_ids:
        return []
    marks = ", ".join("?" for _ in account_ids)
    rows = conn.execute(
        f"""
        SELECT r.record_id, r.source_file, substr(r.occurred_at, 1, 10) AS happened, substr(r.received_at, 1, 10) AS arrived,
               r.person_name, r.role, r.opportunity_id, m.account_id, m.confidence
        FROM records r
        JOIN identity_matches m ON m.record_id = r.record_id
        WHERE m.account_id IN ({marks}) AND m.confidence IN ('confident', 'probable')
          AND r.record_type NOT IN ({", ".join("?" for _ in NOT_RECORDS)})
          AND r.occurred_at IS NOT NULL AND r.occurred_at != '' AND r.received_at IS NOT NULL AND r.received_at != ''
          AND substr(r.occurred_at, 1, 10) <= ? AND substr(r.received_at, 1, 10) <= ?
        """,
        (*account_ids, *NOT_RECORDS, review, review),
    ).fetchall()
    said: dict[int, list[dict]] = {}
    for item in conn.execute(
        f"""
        SELECT record_id, signal_type, summary, person_name, role, opportunity_id FROM signals
        WHERE account_id IN ({marks}) AND occurred_at <= ? AND received_at <= ? ORDER BY signal_id
        """,
        (*account_ids, review, review),
    ):
        said.setdefault(item["record_id"], []).append(dict(item))
    out = []
    for row in rows:
        signals = said.get(row["record_id"]) or []
        out.append(
            {
                "record_id": row["record_id"],
                "account_id": row["account_id"],
                "file": row["source_file"],
                "happened": row["happened"],
                "arrived": row["arrived"],
                "probable": row["confidence"] == "probable",
                "person": row["person_name"] or next((item["person_name"] for item in signals if item["person_name"]), "") or "",
                "role": row["role"] or next((item["role"] for item in signals if item["role"]), "") or "",
                "deal": (row["opportunity_id"] or next((item["opportunity_id"] for item in signals if item["opportunity_id"]), "") or "").strip(),
                "types": [item["signal_type"] for item in signals],
                "said": list(dict.fromkeys(long_dates(item["summary"]) for item in signals if item["summary"])),
            }
        )
    return out


def written_here(conn, account_ids: list[str]) -> dict[int, dict]:
    """{record id: {"words", "author"}} for the notes written on a company's page (Write back, dashboard/write_back.py)
    about these companies: their own words, as the company's page shows them to whoever may open the company. Read
    from the list's database, so it is what the rules saw. A note of the demonstration files is not among them (its
    words are on no page). Empty when the notes file cannot be read: the company's page says why."""
    from dashboard import write_back

    try:
        written = {item["note_id"]: item for item in write_back.read()}
    except write_back.WriteBackError:
        return {}
    if not written or not account_ids:
        return {}
    marks = ", ".join("?" for _ in account_ids)
    out = {}
    for row in conn.execute(
        f"""
        SELECT r.record_id, r.attributes_json FROM records r JOIN identity_matches m ON m.record_id = r.record_id
        WHERE r.record_type = 'note' AND m.account_id IN ({marks})
        """,
        tuple(account_ids),
    ):
        attrs = loads(row["attributes_json"]) or {}
        note = written.get(attrs.get("source_id") or "")
        if note is not None and (attrs.get("note_body") or "").strip():
            out[row["record_id"]] = {"words": " ".join(str(attrs["note_body"]).split()), "author": (attrs.get("detail") or note.get("author") or "").strip()}
    return out


def own_notes(user: dict, rows: list[dict]) -> tuple[list[dict], str]:
    """The person's own notes (My notes, dashboard/my_notes.py) as lines to search, and the sentence to say when
    their file cannot be read. Only the person who wrote them: my_notes.read opens the file of the person signed in
    and no other, and a note counts only on a company they may keep notes on (my_notes.may_keep: their own, never
    through a cover, never management). Like the company's page, they are shown whatever the review date."""
    from dashboard import my_notes

    if access.scope(user) != "own":
        return [], ""
    keeps = {row["account_id"] for row in rows if my_notes.may_keep(user, row)}
    if not keeps:
        return [], ""
    try:
        kept = my_notes.read(user)
    except my_notes.MyNotesFileError as exc:
        return [], str(exc)
    except my_notes.MyNotesError:
        return [], ""
    out = []
    for note in kept:
        if note["company"] in keeps:
            out.append({"record_id": note["id"], "account_id": note["company"], "file": MINE, "happened": note["written"], "arrived": note["written"], "probable": False, "person": "", "role": "", "deal": "", "types": [], "said": [], "words": note["text"], "mine": True})
    return out, ""


def _short(text: str, most: int) -> str:
    """The first words of a text, for the palette's short line."""
    if len(text) <= most:
        return text
    return text[:most].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def _fact(item: dict) -> str:
    """The record in one line: the rules' own sentences for it, or what the day-by-day card calls a record the rules
    made no sentence for."""
    if item.get("mine"):
        return _conf()["words"]["my_note"]
    if item["said"]:
        return " ".join(item["said"])
    said = RECORD_WORDS.get(item["file"]) or f"{a_or_an(FILE_WORD_ONE.get(item['file'], 'record')).capitalize()} is on file."
    if item["person"]:
        said = said.rstrip(".") + f", from {item['person']}{', ' + item['role'] if item['role'] else ''}."
    return said


def _one_line_each(found: list[dict]) -> list[tuple[dict, list[dict]]]:
    """For the palette's short list: the records in their order, with those that say the very same thing as an
    earlier one (the same company, day, kind, sentence, person and deal, and no words of their own: a note and a
    call log of one verbal yes) put with it, so that one thing is one line. [(the record, the others like it)]."""
    lines: dict[tuple, tuple[dict, list[dict]]] = {}
    for item in found:
        alike = (item["account_id"], item["happened"], item["arrived"], item["kind"]["word"], _fact(item), item["person"], item["role"], item["deal"], item["probable"])
        key = alike if not item["words"] and not item.get("mine") else ("alone", str(item["record_id"]))
        if key in lines:
            lines[key][1].append(item)
        else:
            lines[key] = (item, [])
    return list(lines.values())


# ----------------------------------------------------------------------------- the answer


def _of(user: dict, rows: list[dict], covered: dict) -> str:
    if access.scope(user) == "all":
        return f"of the {plural(len(rows), 'company', 'companies')} on the list"
    if covered:
        return f"of the {plural(len(rows), 'company', 'companies')} you look after"
    return f"of your {plural(len(rows), 'company', 'companies')}"


def _address(path: str, **query: str) -> str:
    return f"{path}?{urlencode(query)}"


def search(conn, user: dict, review: str, question: str) -> dict:
    """The answer to a question: the records found, grouped by company (the company with the newest found record
    first, then by name), newest first within each; at most `most`; the count in a sentence. For a question about
    the contract, the signed agreements and their companies come before the rest."""
    conf = _conf()
    say = conf["words"]
    most, most_top = int(conf["most"]), int(conf["most_top"])
    rows = access.visible(user, pipeline_rows(conn, review), review)
    covered = whose(user, rows, review)
    names = {row["account_id"]: row["account_name"] for row in rows}
    # what each company needs this week, in Today's word with its kind, beside its name (as Find a company says it)
    heads = monday.words()
    needs = {row["account_id"]: monday.need(row, heads) for row in rows}
    of = _of(user, rows, covered)
    date = ui.long_date(review)
    asked = " ".join((question or "").split())[:QUESTION_MOST]
    read = read_question(asked)
    wants, latest = read["wants"], read["latest"]

    looked = ""
    if wants:
        terms = ", ".join(say["also"].format(word=want["word"], others=", ".join(want["others"])) if want["others"] else want["word"] for want in wants)
        looked = say["looked"].format(terms=terms) + (f" {say['latest']}" if latest else "")
    out = {
        "review": review,
        "review_words": date,
        "query": asked,
        "title": say["title"],
        "page_title": say["page_title"],
        "field": say["field"],
        "button": say["button"],
        "scope": say["scope_mine" if access.scope(user) == "own" else "scope"].format(of=of, date=date),
        "hint": say["hint"] if not asked else "",
        "looked": looked,
        "count": "",
        "none": "",
        "note": "",
        "groups": [],
        "top": [],
        "all": None,
    }
    if not asked:
        return out
    if not wants:
        out["none"] = say["no_word"]
        return out

    deals = _deals(conn, set(names), review)
    tone_from = add_days(review, -int(load_all()["tone"]["window_days"]))
    found = []
    written = written_here(conn, list(names))
    mine, mine_problem = own_notes(user, rows)
    for item in [*records(conn, list(names), review), *mine]:
        if "words" not in item:
            item |= {"words": (written.get(item["record_id"]) or {}).get("words", ""), "author": (written.get(item["record_id"]) or {}).get("author", "")}
        if latest and item["probable"]:
            continue  # never a company's latest record (rule 7)
        kind = _kind(item["types"], item["file"])
        deal = deals.get(item["deal"])
        if deal and deal["account_id"] != item["account_id"]:
            deal = None  # a deal of another company's file is not this record's to name
        labels = " ".join(str((load_all()["signal_by_id"].get(name) or {}).get("label") or "") for name in item["types"])
        fields = [
            _fact(item),
            f"{kind['word']} {' '.join(map(str, kind.get('words') or []))} {labels} {FILE_WORD_ONE.get(item['file'], '')}",
            f"{item['person']} . {item['role']}",
            (f"deal opportunity {deal['name']} . {item['deal']} . {deal['fee'] or ''} . {deal['contract'] if kind.get('contract') else ''}" if deal else ""),
            names[item["account_id"]],
            item["words"],  # a note's own words: only a note written here, or the person's own note
        ]
        flats = [_flat(field) for field in fields]
        if all(any(_holds(flat, term, prefix) for flat in flats for term, prefix in want["terms"]) for want in wants):
            found.append(item | {"kind": kind, "deal_on_file": deal})

    # a record's id is a number and a person's own note's is text: never compared with each other
    newest_first = lambda item: (item["happened"], item["arrived"], 0 if item.get("mine") else item["record_id"], str(item["record_id"]))  # noqa: E731
    found.sort(key=newest_first, reverse=True)
    # a question about the contract: the agreements that were signed come before the rest (the settings say which
    # kinds), the newest first in each; with "last", a company's latest signed agreement is its one line
    first_kinds = {str(word) for word in conf["agreement_first"]["kinds"]} if read["first"] else set()
    rank = lambda item: 0 if item["kind"]["word"] in first_kinds else 1  # noqa: E731
    signed_first = any(rank(item) == 0 for item in found)
    if signed_first:
        found.sort(key=rank)
    if latest:
        first: dict[str, dict] = {}
        for item in found:
            first.setdefault(item["account_id"], item)
        found = list(first.values())
    total, companies = len(found), len({item["account_id"] for item in found})
    out["note"] = mine_problem
    if not total:
        out["none"] = say["none"].format(of=of, date=date)
        return out
    shown = found[:most]

    def line(item: dict, short: bool = False, same: list[dict] | None = None) -> dict:
        account, deal, kind = item["account_id"], item["deal_on_file"], item["kind"]
        company = _address(f"/account/{account}", review=review)
        if item["said"]:
            record, record_label = _address(f"/account/{account}", review=review, tab="history", record=str(item["record_id"])), say["open_record"]
        elif item["file"] == TONE_FILE and item["happened"] > tone_from:
            record, record_label = _address(f"/account/{account}", review=review, tab="tone"), say["open_message"]
        else:
            record, record_label = None, ""
        deal_line = ""
        if deal:
            parts = [deal["name"], money(deal["fee"]) if deal["fee"] else say["deal_fee_none"], deal["contract"] if kind.get("contract") else ""]
            deal_line = " · ".join(part for part in parts if part)
        who = ", ".join(part for part in (item["person"], item["role"]) if part)
        source = say["from_mine"] if item.get("mine") else say["from"].format(what=a_or_an(FILE_WORD_ONE.get(item["file"], "record")))
        if same:  # the palette's one line for records that say the same thing: how many, and the files they are from
            files = list(dict.fromkeys(a_or_an(FILE_WORD_ONE.get(other["file"], "record")) for other in (item, *same)))
            source = say["from_several"].format(count=len(same) + 1, what=", ".join(files))
        words = _short(item["words"], int(conf["words_top"])) if short else item["words"]
        if words:
            words = say["words_mine" if item.get("mine") or not item.get("author") else "words_written"].format(words=words, author=item.get("author", ""))
        late = f" It arrived {ui.long_date(item['arrived'])}." if item["arrived"] != item["happened"] else ""
        shown_as = with_owner(names[account], covered.get(account, ""))
        return {
            "id": item["record_id"],
            "company_id": account,
            "company": shown_as,
            "date": ui.long_date(item["happened"]),
            "iso": item["happened"],
            # the day in a few words, and the drawing for the record (the day-by-day card's own, views/monday.py; a
            # person's own note is a note)
            "date_short": day_short(item["happened"]),
            "icon": "note" if item.get("mine") else monday.record_icon({"types": item["types"], "kind": item["file"]}),
            "kind": kind["word"],
            "from": source,
            "fact": _fact(item) + late,
            "who": who,
            # a note's own words, in Python's sentence: text from a file, drawn as text (rule 16)
            "words": words,
            "deal": deal_line,
            "deal_id": item["deal"] if deal else "",
            # the line under the fact: the person, the deal and the file the record is from
            "under": " · ".join(part for part in (who, deal_line, source) if part),
            "tags": [say["probable"]] if item["probable"] else [],
            "href": record or company,
            "company_href": company,
            "record_href": record,
            "record_label": record_label,
            # the link's name for a screen reader: its words, then which record it opens (fifty links, fifty names)
            "record_name": say["open_named"].format(label=record_label, kind=kind["word"], company=shown_as, date=ui.long_date(item["happened"]), source=source[:1].lower() + source[1:], fact=_fact(item)) if record else "",
        }

    groups: dict[str, dict] = {}
    for item in shown:
        account = item["account_id"]
        name = with_owner(names[account], covered.get(account, ""))
        group = groups.setdefault(account, {"id": account, "name": name, "href": _address(f"/account/{account}", review=review), "open": say["open_company"].format(company=name), "need": needs.get(account), "newest": newest_first(item)[0], "rank": rank(item), "results": []})
        group["results"].append(line(item))
    # two links of the page never have the same name: records that read alike are numbered ("… (2 of 3)")
    named: dict[str, list[dict]] = {}
    for group in groups.values():
        for each in group["results"]:
            if each["record_name"]:
                named.setdefault(each["record_name"], []).append(each)
    for name, alike in named.items():
        if len(alike) > 1:
            for at, each in enumerate(alike, start=1):
                each["record_name"] = say["open_named_nth"].format(name=name, n=at, count=len(alike))
    ordered = sorted(groups.values(), key=lambda group: group["name"])
    ordered.sort(key=lambda group: group["newest"], reverse=True)
    ordered.sort(key=lambda group: group.pop("rank"))  # a company's first line is its signed agreement when one is asked for first
    for group in ordered:
        del group["newest"]
        group["count"] = plural(len(group["results"]), "record", "records")

    records_words, companies_words = plural(total, "record", "records"), str(companies)
    count = say[("count_latest" if latest else "count") + ("_first" if signed_first else "")].format(records=records_words, companies=companies_words, of=of)
    if total > most:
        count += " " + say["capped_first" if signed_first else "capped"].format(most=most)
    out |= {
        "looked": looked + (f" {say['first']}" if signed_first else ""),
        "count": count,
        "note": " ".join(part for part in (say["probable_note"] if any(item["probable"] for item in shown) else "", mine_problem) if part),
        "groups": ordered,
        "top": [line(item, short=True, same=same) for item, same in _one_line_each(shown)[:most_top]],
        "all": {"label": say["see_all"].format(count=records_words), "href": _address("/search", q=asked, review=review)},
    }
    return out

