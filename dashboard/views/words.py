"""Small pieces of wording that more than one page uses."""

from __future__ import annotations

import re

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def name_list(names: list[str], limit: int = 6) -> str:
    """Names in a sentence: "A, B and C", or "A, B, and 4 more" past the limit."""
    shown = names[:limit]
    more = len(names) - len(shown)
    if more > 0:
        return ", ".join(shown) + f", and {more} more"
    if len(shown) > 1:
        return ", ".join(shown[:-1]) + " and " + shown[-1]
    return shown[0] if shown else ""


def short_date(iso: str, newest: str) -> str:
    """"2026-11-30" as "Nov 30"; the year is added when it is not the year of the newest date shown with it."""
    year, month, day = (int(part) for part in iso[:10].split("-"))
    text = f"{MONTHS[month - 1]} {day}"
    return text if iso[:4] == newest[:4] else f"{text}, {year}"


# The demonstration's review dates, by the month of the practice they fall in (it launched on November 12, 2024).
REVIEW_MONTHS = {"2025-05-12": "month 6", "2025-11-11": "month 12", "2026-05-12": "month 18", "2026-11-11": "month 24"}


def day_short(iso: str | None, year: bool = True) -> str:
    """"2026-11-27" as "Nov 27, 2026" (or "Nov 27" without the year); "" for no date."""
    text = str(iso or "")[:10]
    try:
        year_, month, day = (int(part) for part in text.split("-"))
    except ValueError:
        return ""
    return f"{MONTHS[month - 1]} {day}, {year_}" if year else f"{MONTHS[month - 1]} {day}"


def initials(name: str) -> str:
    """"Elena Voss" as "EV": the first letters of the first and the last word of a person's name."""
    parts = [part for part in (name or "").replace(",", " ").split() if part[:1].isalpha()]
    if not parts:
        return ""
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


# A step names a person when its rule's who is one of these (config/action_playbook.yaml); its other whos are a role at
# the firm ("the risk partner") or a description ("a named contact, once you have one"), with no initials.
PERSON_WHO = {"{person}": ("person", "person_role"), "{gc_name}, General Counsel": ("gc_name", "")}
GC_ROLE = "General Counsel"


def person_to_call(rule: dict | None, flags: dict) -> dict:
    """{"name", "role", "initials"} of the person the step names, read from the facts the rules stored with the step
    (account_assessments.flags_json); all "" when the rule names a role at the firm or no person is on the record."""
    found = PERSON_WHO.get(str((rule or {}).get("who") or "").strip())
    if not found:
        return {"name": "", "role": "", "initials": ""}
    name = str(flags.get(found[0]) or "").strip()
    if not name:
        return {"name": "", "role": "", "initials": ""}
    role = str(flags.get(found[1]) or "").strip() if found[1] else GC_ROLE
    return {"name": name, "role": role, "initials": initials(name)}


SEP = " · "


def _fill(template: str, facts: dict) -> str:
    """A short template filled with its facts. A part (between " · ") whose fact is missing is left out whole, so a
    line never says "Last meeting" with no date."""
    import string

    parts = []
    for part in str(template or "").split(SEP):
        names = [name for _text, name, _spec, _conv in string.Formatter().parse(part) if name]
        if all(str(facts.get(name) or "").strip() for name in names):
            parts.append(part.format_map({name: facts.get(name) for name in names}).strip())
    return SEP.join(part for part in parts if part)


def step_short_words(row: dict, details: dict | None, review: str) -> dict:
    """The step in a few words, beside the rules' own (title_short and reason_short in config/action_playbook.yaml,
    filled from the facts the rules stored with the step, the same facts as the long reason), the person it names
    (role, initials) and the days since the company's last record that restarts the quiet clock (the rules' own
    number, account_assessments.quiet_days; None when there is none). Nothing is decided here."""
    from calder_abm.config_loader import load_all
    from calder_abm.text import fee_text

    rule = next((item for item in load_all()["action_playbook"]["rules"] if item["id"] == row.get("action_id")), None)
    flags = (details or {}).get("flags") or {}
    facts = {
        "review": day_short(review),
        "stage_label": row.get("label") or "",
        "block_date": day_short(flags.get("block_date")),
        "loss_date": day_short(flags.get("loss_date")),
        "conflict_opened_date": day_short(flags.get("conflict_opened_date") or flags.get("conflict_date")),
        "proposal_date": day_short(flags.get("proposal_date")),
        "legal_date": day_short(flags.get("legal_date")),
        "warning_date": day_short(flags.get("warning_date")),
        "warning_label": flags.get("warning_label") or "",
        "verbal_date": day_short(flags.get("verbal_date")),
        "acceptance_date": day_short(flags.get("acceptance_date")),
        "fee_text": fee_text(flags.get("fee")) if flags.get("fee") else "",
        "left_date": day_short(flags.get("left_date")),
        "quiet_days": flags.get("quiet_days") or "",
        "qualified_date": day_short(flags.get("qualified_date")),
        "last_meeting_date": day_short(flags.get("last_meeting_date")),
    }
    person = person_to_call(rule, flags)
    return {
        "step_short": str((rule or {}).get("title_short") or ""),
        "reason_short": _fill((rule or {}).get("reason_short") or "", facts),
        "role": person["role"],
        "initials": person["initials"],
        "quiet": (details or {}).get("quiet_days"),
    }


def review_label(iso: str, last: str = "") -> str:
    """A review date as the date pickers name it: "May 12, 2025 (month 6)". A day later than the demonstration is one
    on which added records start to count; the last of them is the newest record's day (book.latest_day)."""
    from dashboard import ui

    extra = REVIEW_MONTHS.get(iso)
    label = ui.long_date(iso)
    if not extra and iso > max(REVIEW_MONTHS):
        extra = "newest record" if iso == last or not last else "added records"
    return f"{label} ({extra})" if extra else label


def a_or_an(words: str) -> str:
    """"a meeting or call", "an email"."""
    return ("an " if words[:1].lower() in "aeiou" else "a ") + words


def long_dates(text: str) -> str:
    """A date written as 2026-10-20 is shown as October 20, 2026. Nothing else in the text is touched."""
    from dashboard import ui

    return re.sub(r"\b\d{4}-\d{2}-\d{2}\b", lambda found: ui.long_date(found.group(0)) or found.group(0), text or "")


# What each source file is, in a partner's words.
FILE_WORDS = {
    "crm_activities.csv": "meetings and calls",
    "crm_opportunities.csv": "deal updates",
    "firm_checks.csv": "firm checks",
    "notes.csv": "notes",
    "proposals.csv": "proposal steps",
    "email_events.csv": "emails",
    "content_events.csv": "webinars and downloads",
    "web_visits.csv": "website visits",
    "ad_events.csv": "ads",
    "event_attendance.csv": "events",
    "referrals.csv": "referrals",
    "billing.csv": "billing records",
    "market_context.csv": "news items",
    "crm_contacts.csv": "contact changes",
    "client_replies.csv": "client messages",
}
# The same, for one record.
FILE_WORD_ONE = {
    "crm_activities.csv": "meeting or call",
    "crm_opportunities.csv": "deal update",
    "firm_checks.csv": "firm check",
    "notes.csv": "note",
    "proposals.csv": "proposal step",
    "email_events.csv": "email",
    "content_events.csv": "webinar or download",
    "web_visits.csv": "website visit",
    "ad_events.csv": "ad",
    "event_attendance.csv": "event",
    "referrals.csv": "referral",
    "billing.csv": "billing record",
    "market_context.csv": "news item",
    "crm_contacts.csv": "contact change",
    "client_replies.csv": "client message",
}
# What a record is called on the day-by-day card when the rules made no sentence of their own for it.
RECORD_WORDS = {
    "client_replies.csv": "A message from the client arrived.",
    "notes.csv": "A note was written at the firm. The rules count no step from it.",
}


def plural(count: int, one: str, many: str) -> str:
    """"1 record", "5 records"."""
    return f"{count} {one if count == 1 else many}"


def confidence_words(value: str | None) -> str:
    """"High confidence", or "Insufficient evidence" on its own: "Insufficient evidence confidence" read oddly on the
    call sheet and the Today panel (found by the handover-sheet build, November 26, 2026)."""
    if not value:
        return ""
    return value if value == "Insufficient evidence" else f"{value} confidence"


# ----------------------------------------------------------------------------- cover for leave (config/roles.yaml)


def covering_lines(user: dict, on: str, rows: list[dict] | None = None) -> list[str]:
    """"Covering for Daniel Reyes until December 14, 2026": one line for each cover this person holds on the review
    date on (dashboard/access.py, covering). With rows, only for a leader one of whose companies is among them, so the
    line is said where a covered company appears and nowhere else."""
    from dashboard import access, ui

    out = []
    for item in access.covering(user, on):
        name = item["for"].get("name") or ""
        if rows is not None and not any(access.covered_owner(user, row, on).lower() == name.lower() for row in rows):
            continue
        out.append(f"Covering for {name} until {ui.long_date(item['to'])}")
    return list(dict.fromkeys(out))


COVER_NOTE_ONE = "{name}'s companies say so beside their names, on every page."
COVER_NOTE_MANY = "Each covered company says whose it is beside its name, on every page."
COVER_LINK = "How {first} works, and the handover sheet"


def cover_more(user: dict, on: str, rows: list[dict] | None = None) -> dict:
    """What the cover bar says beside covering_lines (the build specification, 4.6): how a covered company is shown
    ("Daniel Reyes's companies say so beside their names, on every page.") and, for each leader covered, the way to
    How they work and their handover sheet (/handover/<id>, way.may_see lets the colleague read it during the cover).
    Empty words with no cover, so the pages are as they were. rows: as covering_lines."""
    from dashboard import access

    leaders = []
    for item in access.covering(user, on):
        name = item["for"].get("name") or ""
        if rows is not None and not any(access.covered_owner(user, row, on).lower() == name.lower() for row in rows):
            continue
        if item["for"]["id"] not in [leader["id"] for leader in leaders]:
            leaders.append(item["for"])
    if not leaders:
        return {"cover_note": "", "cover_links": []}
    note = COVER_NOTE_ONE.format(name=leaders[0].get("name") or "") if len(leaders) == 1 else COVER_NOTE_MANY
    links = [{"label": COVER_LINK.format(first=(leader.get("name") or "").split(" ")[0]), "href": f"/handover/{leader['id']}?review={on}"} for leader in leaders]
    return {"cover_note": note, "cover_links": links}


def whose(user: dict, rows: list[dict], on: str) -> dict[str, str]:
    """{account_id: the owner's name} for each company in rows this person sees only through a cover on this date.
    Empty with no cover, so the pages are as they were."""
    from dashboard import access

    out = {}
    for row in rows:
        owner = access.covered_owner(user, row, on)
        if owner:
            out[row["account_id"]] = owner
    return out


def with_owner(name: str, owner: str) -> str:
    """A company's name with whose company it is, when it is seen through a cover: "ABC Corp (Daniel Reyes)"."""
    return f"{name} ({owner})" if owner else name


def owner_chip(owner: str) -> str:
    """The label on a company's card or page that says whose company it is, when it is seen through a cover."""
    return f"Account leader: {owner}"


def theirs(rows: list[dict], owners: dict[str, str]) -> list[str]:
    """"Daniel Reyes's 30" for each covered leader, in the order of the covers: how many of the companies are theirs."""
    counts: dict[str, int] = {}
    for row in rows:
        owner = owners.get(row["account_id"])
        if owner:
            counts[owner] = counts.get(owner, 0) + 1
    return [f"{owner}'s {count}" for owner, count in counts.items()]


def trend_words(row: dict) -> str:
    """The trend as a label beside the stage's label. One word, Stalled, is both a stage and a trend; side by side the
    two read as one thing said twice, so the trend then carries its name ("Trend: stalled"; config/today.yaml,
    labels). Every other trend is its bare word, and no trend is "". The rules' own word is not changed."""
    from calder_abm.config_loader import load_all

    trend = row.get("trend") or ""
    if trend and trend == (row.get("label") or ""):
        return load_all()["today"]["labels"]["trend_same_as_stage"].format(trend=trend.lower())
    return trend


def asked(texts: list[str]) -> tuple[list[str], list[str]]:
    """What is not known about a company, as two lists in the order given: the sentences that ask ("Who else is in
    the process?"), and the ones that state ("Reporting lines inside this company are not on the file. They are not
    estimated."). A statement is not a question to confirm: a page lists it apart, with no tick box. Nothing is
    dropped and no word is changed."""
    questions = [text for text in texts if "?" in text]  # "Has the conflict check been cleared? This check applies once …" asks
    return questions, [text for text in texts if text not in questions]
