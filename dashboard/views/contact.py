"""What a company's page offers for the people of its step: the email the step calls for, ready to send from the
person's own email app, and, for a step whose channel is a meeting, a calendar file that proposes a time (asked by
Prithvi on November 28, 2026: "such that Daniel can send the emails and stuff like this").

Python writes every word, address and date here, and the page only draws them (AGENTS.md rule 31). An email is
written from the templates in config/emails.yaml, one subject and one body for each step of
config/action_playbook.yaml, filled only with the first name of the person written to, the company, the name of the
person signed in, the firm's name and the facts the step's own reason uses, written as the reason wrote them (the
same function made both, calder_abm.recommend._context): so the email says what the step says and never invents a
fact. A template that names anything else is refused with the file and its place, and an email whose fact is not on
file is not written at all. Nothing is sent from the tool, nothing is stored, no model is called, and the record of
what was done writes nothing (looking at a page writes nothing, rule 35).

The people: the person the step names, then every other decision maker on file (the People tab's list, its order).
The address is the contacts export's own (crm_contacts.csv, email), read only from a row matched to this company with
confidence: a probable match's address is never used (rule 7). A contact the export marks as stale, or as having left,
gets no email, and the page says why. Only the person's own companies reach here (access.visible with the date, as
every address of a company's page), and only on the last review date: an earlier date's step is not today's.
"""

from __future__ import annotations

import re
import string
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

from calder_abm.config_loader import SettingsError, load_all, no_match_text, put_back
# the playbook's own: the channel as the step wrote it, and the facts its reason was written from
from calder_abm.recommend import _channel, _context

FILE = "emails"
# what every template may name, besides the facts its step's reason uses
ALWAYS = ("first_name", "company", "sender", "firm")
# an address that may follow mailto: one mailbox, and nothing a mail program would read as a second address or a header.
# No "%": a calendar or mail program decodes what follows mailto:, and "%0d%0a" would then be a line break in it.
ADDRESS = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def words() -> dict:
    """The words of the email's part and of its buttons (config/emails.yaml, words)."""
    return load_all()[FILE]["words"]


def missing_values() -> set[str]:
    """The words the reason's facts are written as when the fact is not on file, read from the functions that write
    them, never typed here: an email never says "on an unknown date"."""
    from calder_abm.text import fee_text
    from calder_abm.util import long_date

    return {"", long_date(None), fee_text(None)}


def _names(text: str, at: tuple) -> list[str]:
    """The placeholders of a template, in order. A placeholder with a format or a conversion, or a brace that is not
    closed, is refused with the file and the place: a template names facts and nothing else."""
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError:
        raise SettingsError(f"The settings file config/{FILE}.yaml has a brace that is not closed under {' > '.join(at)}. {put_back(FILE)}") from None
    out = []
    for _literal, name, spec, conversion in parsed:
        if name is None:
            continue
        if not name or spec or conversion or not name.isidentifier():
            raise SettingsError(no_match_text(FILE, at, "{" + name + (f"!{conversion}" if conversion else "") + (f":{spec}" if spec else "") + "}", "a placeholder the page can fill (a name in braces, such as {first_name})"))
        out.append(name)
    return out


def template(rule: dict) -> dict:
    """The subject, the body and the closing for this step, read strictly: a step with no template names the file and
    the key (config_loader.Settings), and a placeholder that is not one of ALWAYS or a fact the step's own reason
    uses names the file, the place and what it may name."""
    entry = load_all()[FILE]["steps"][rule["id"]]
    reason = set(_names(str(rule["template"]), ("action_playbook", rule["id"], "template")))
    allowed = set(ALWAYS) | reason
    out = {}
    for key in ("subject", "body"):
        text = entry[key]
        at = ("steps", rule["id"], key)
        if not isinstance(text, str) or not text.strip():
            raise SettingsError(no_match_text(FILE, at, text, "the words of an email"))
        for name in _names(text, at):
            if name not in allowed:
                facts = ", ".join(sorted(reason)) or "none"
                raise SettingsError(no_match_text(FILE, at, "{" + name + "}", f"a fact this step's reason uses ({facts}) or one of {', '.join(ALWAYS)}"))
        out[key] = text.strip()
    closing = load_all()[FILE]["closing"]
    for name in _names(str(closing), ("closing",)):
        if name not in ALWAYS:
            raise SettingsError(no_match_text(FILE, ("closing",), "{" + name + "}", f"one of {', '.join(ALWAYS)}"))
    out["closing"] = str(closing).strip()
    out["remember"] = str(entry.get("remember") or "").strip()
    return out


def channels() -> dict[str, set[str]]:
    """{"email": the channels whose steps offer an email, "invite": those that also offer an invitation}, in lower
    case (config/emails.yaml, channels). Each must be a channel a step of config/action_playbook.yaml has."""
    known = {_channel(rule.get("channel")) for rule in load_all()["action_playbook"]["rules"]} - {""}
    block = load_all()[FILE]["channels"]
    out = {}
    for key in ("email", "invite"):
        values = block[key]
        if not isinstance(values, list):
            raise SettingsError(no_match_text(FILE, ("channels", key), values, "a list of channels, for example [Email, Call, Meeting]"))
        for value in values:
            if str(value) not in known:
                raise SettingsError(no_match_text(FILE, ("channels", key), value, f"a channel of config/action_playbook.yaml ({', '.join(sorted(known))})"))
        out[key] = {str(value).lower() for value in values}
    return out


def check() -> None:
    """Every step of the playbook has its template, and each names only what it may: read when a company's page is
    opened, so a mistake in the file is said on the first page, whatever step that company is at."""
    channels()
    for rule in load_all()["action_playbook"]["rules"]:
        template(rule)
    for key in ("email", "title", "someone", "choice", "to", "subject", "body", "open", "copy", "copied", "copy_failed", "close", "line", "kept", "again", "left", "stale", "no_address", "two_addresses", "probable", "bad_address", "missing_fact", "no_phone", "elsewhere", "invite", "no_invite", "email_short", "invite_short"):
        words()[key]  # a word that is not there names the file and the key
    invite_time()


def invite_time() -> tuple[int, int, int]:
    """(hour, minute, minutes) of the proposed time (config/emails.yaml, invite), read strictly."""
    block = load_all()[FILE]["invite"]
    start = str(block["start"])
    found = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", start)
    if not found:
        raise SettingsError(no_match_text(FILE, ("invite", "start"), start, "a time of day written as HH:MM, for example 10:00"))
    minutes = block["minutes"]
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 5 <= minutes <= 480:
        raise SettingsError(no_match_text(FILE, ("invite", "minutes"), minutes, "a number of minutes from 5 to 480"))
    return int(found.group(1)), int(found.group(2)), minutes


def first_name(name: str) -> str:
    """"Elena Voss" as "Elena": the first word of the name that starts with a letter."""
    parts = [part for part in (name or "").replace(",", " ").split() if part[:1].isalpha()]
    return parts[0] if parts else (name or "").strip()


def crm_rows(conn, account_id: str) -> dict[str, list[dict]]:
    """The contacts export's rows linked to this company, by the person's name in lower case: the address, whether the
    export marks the contact stale or gone, its own contact id, and how surely the row was matched to the company."""
    from calder_abm.util import loads

    out: dict[str, list[dict]] = {}
    for row in conn.execute(
        """
        SELECT r.record_id, r.person_name, r.email, r.attributes_json, m.confidence
        FROM records r JOIN identity_matches m ON m.record_id = r.record_id
        WHERE r.record_type = 'contact' AND m.account_id = ? AND m.confidence IN ('confident', 'probable')
        ORDER BY r.record_id
        """,
        (account_id,),
    ):
        attrs = loads(row["attributes_json"]) or {}
        name = (row["person_name"] or "").strip().lower()
        if not name:
            continue
        out.setdefault(name, []).append(
            {
                "record_id": row["record_id"],
                "email": (row["email"] or "").strip(),
                "stale": str(attrs.get("stale") or "").strip().lower() in {"1", "true", "yes"},
                "left_date": str(attrs.get("left_date") or "").strip()[:10],
                "contact_id": str(attrs.get("contact_id") or "").strip(),
                "confident": row["confidence"] == "confident",
            }
        )
    return out


def _why_not(rows: list[dict], company: str) -> tuple[str, str]:
    """(address, "") when this person may be written to, else ("", the sentence that says why not)."""
    from dashboard import ui

    said = words()
    sure = [row for row in rows if row["confident"]]
    if rows and not sure:
        return "", said["probable"].format(company=company)
    left = sorted(row["left_date"] for row in sure if row["left_date"])
    if left:
        return "", said["left"].format(date=ui.long_date(left[-1]))
    if any(row["stale"] for row in sure):
        return "", said["stale"]
    found = sorted({row["email"] for row in sure if row["email"]})
    if not found:
        return "", said["no_address"]
    if len(found) > 1:
        return "", said["two_addresses"]
    if not ADDRESS.fullmatch(found[0]):
        return "", said["bad_address"]
    return found[0], ""


def person_id(rows: list[dict], fallback: int) -> str:
    """The person's id in an address (the invitation's ?person=): the contacts export's own contact id, which stays the
    same from one build to the next; else the place of the person in the page's list."""
    for row in rows:
        if row["confident"] and re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", row["contact_id"] or ""):
            return row["contact_id"]
    return f"person-{fallback}"


def facts(row: dict, details: dict | None, review: str, user: dict) -> dict:
    """The facts an email may name: those the step's own reason was written from, written the same way by the same
    function (calder_abm.recommend._context), and the four every email may name (ALWAYS, but the first name, which is
    each person's own)."""
    from dashboard.views import frame

    out = dict(_context({"account_name": row["account_name"]}, {"stage": row["stage"]}, (details or {}).get("flags") or {}, review))
    out.update({"company": row["account_name"], "sender": (user.get("name") or "").strip(), "firm": frame.FIRM})
    return out


def lacking(found: dict, known: dict) -> bool:
    """True when a fact the step's email names is not on file: the email would say "on an unknown date", so it is not
    written for anyone at the company."""
    used = (set(_names(found["subject"], ())) | set(_names(found["body"], ()))) - {"first_name"}
    gone = missing_values()
    return any(str(known.get(key, "")).strip() in gone for key in used)


def draft(found: dict, known: dict, name: str, address: str) -> dict:
    """{to, subject, body} for one person, from the step's template (template()) and the company's facts (facts())."""
    filled = {**known, "first_name": first_name(name)}
    body = found["body"].format_map(filled) + "\n\n" + found["closing"].format_map(filled)
    return {"to": address, "subject": " ".join(found["subject"].format_map(filled).split()), "body": body}


def email_action(found: dict, said: dict, name: str, written: dict) -> dict:
    """The email action of one person: its button's words, its draft, and the words of the part it opens."""
    return {
        "kind": "email",
        "label": said["email"].format(name=name),
        "title": said["title"].format(name=name),
        "draft": written,
        "to_label": said["to"],
        "subject_label": said["subject"],
        "body_label": said["body"],
        "open_label": said["open"],
        "copy_label": said["copy"],
        "copied": said["copied"],
        "copy_failed": said["copy_failed"],
        "close_label": said["close"],
        "line": said["line"],
        "kept": said["kept"],
        "again_label": said["again"].format(name=name),
        "remember": found["remember"],
    }


def part(conn, row: dict, review: str, user: dict, last: str) -> dict:
    """The company page's two fields for its people:

    contact: what stands beside the person the step names: the button that opens the email ({label, person}: the
    step's person's own email, or "Email a decision maker" when only another one can be written to; None when no one
    can), that person's invitation for a meeting step, one line when there is something to say instead (why the
    step's person gets no email, that a fact the email needs is not on file, or that emails are written on the last
    review date), and a mistake in config/emails.yaml in one sentence (the rest of the page works on).

    contact_actions: the step's person, then each other decision maker on file (the People tab's order), each {id,
    name, role, email, note, step, choice, actions}: an email action with its draft and words, and, for a meeting
    step, an invitation. Empty when the step's channel does not reach the client (config/emails.yaml, channels)."""
    from dashboard import ui
    from dashboard.queries import assessment_details
    from dashboard.queries import contacts as on_file
    from dashboard.views.words import person_to_call

    empty = {"button": None, "invite": None, "note": "", "problem": ""}
    try:
        check()
        said = words()
        reach = channels()
    except SettingsError as exc:  # a mistake in config/emails.yaml: said here, and the rest of the page works on
        return {"contact": {**empty, "problem": str(exc)}, "contact_actions": []}
    rule = next((item for item in load_all()["action_playbook"]["rules"] if item["id"] == row.get("action_id")), None)
    channel = _channel(row.get("channel")).lower()
    if rule is None or channel not in reach["email"]:
        return {"contact": empty, "contact_actions": []}
    if review != last:
        return {"contact": {**empty, "note": said["elsewhere"].format(date=ui.long_date(last))}, "contact_actions": []}
    found = template(rule)
    details = assessment_details(conn, review).get(row["account_id"])
    known = facts(row, details, review, user)
    if lacking(found, known):
        return {"contact": {**empty, "note": said["missing_fact"]}, "contact_actions": []}
    named = person_to_call(rule, (details or {}).get("flags") or {})
    people = on_file(conn, row["account_id"], review)
    key = (named["name"] or "").strip().lower()
    step_person = next((person for person in people if key and (person["person_name"] or "").strip().lower() == key), None)
    chosen = ([step_person] if step_person else []) + [person for person in people if person["decision_maker"] and person is not step_person]
    crm = crm_rows(conn, row["account_id"])
    out = []
    for place, person in enumerate(chosen, start=1):
        name = (person["person_name"] or "").strip()
        role = (person["role"] or "").strip()
        rows = crm.get(name.lower(), [])
        address, note = _why_not(rows, row["account_name"])
        pid = person_id(rows, place)
        actions = []
        if address:
            actions.append(email_action(found, said, name, draft(found, known, name, address)))
            if channel in reach["invite"]:
                href = f"/api/accounts/{quote(row['account_id'], safe='')}/invite.ics?person={quote(pid, safe='')}&review={quote(review, safe='')}"
                actions.append({"kind": "invite", "label": said["invite"].format(name=name), "short": said["invite_short"], "href": href})
        out.append(
            {
                "id": pid,
                "name": name,
                "role": role,
                "email": address,
                "note": note,
                "step": person is step_person,
                "choice": said["choice"].format(name=name, role=role) if role else name,
                "actions": actions,
            }
        )
    first = out[0] if out and out[0]["step"] else None
    writable = [item for item in out if item["actions"]]
    button = None
    if first and first["actions"]:
        # short: the few words drawn on it, beside the person's name (the label stays its name)
        button = {"label": first["actions"][0]["label"], "short": said["email_short"], "person": first["id"]}
    elif writable:
        button = {"label": said["someone"], "person": writable[0]["id"]}
    invite = next((action for action in (first or {}).get("actions", []) if action["kind"] == "invite"), None)
    note = first["note"] if first else ""
    if channel == "call" and button and not note:
        note = said["no_phone"]  # a step by phone with only an email to offer: no phone number is in any export
    return {"contact": {"button": button, "invite": invite, "note": note, "problem": ""}, "contact_actions": out}


# ----------------------------------------------------------------------------- the invitation (.ics)


def next_working_day(review: str, today: str | None = None) -> date:
    """The first Monday to Friday after the later of the review date and the date on this computer (today, as
    YYYY-MM-DD; book.clock when it is not given): an invitation leaves for a real calendar, so it never proposes a
    day already past. No holiday is known to the tool, so none is guessed."""
    if today is None:
        from dashboard.book import clock

        today = clock()
    day = max(date.fromisoformat(review[:10]), date.fromisoformat(today[:10])) + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _text(value: str) -> str:
    """A TEXT value of a calendar file (RFC 5545, 3.3.11): backslash, semicolon, comma and line breaks escaped."""
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")


def _fold(line: str) -> str:
    """A content line folded at 75 octets (RFC 5545, 3.1), never inside a letter written in several bytes."""
    out, chunk, size, limit = [], [], 0, 75
    for letter in line:
        width = len(letter.encode("utf-8"))
        if size + width > limit:
            out.append("".join(chunk))
            chunk, size, limit = [], 0, 74  # a continued line starts with one space
        chunk.append(letter)
        size += width
    out.append("".join(chunk))
    return "\r\n ".join(out)


def _param(value: str) -> str:
    """A parameter value (the attendee's name), quoted; a quote mark or a control letter cannot be in one."""
    return '"' + "".join(letter for letter in value if letter != '"' and letter >= " ") + '"'


def invite(conn, row: dict, review: str, user: dict, person: str, last: str, now: datetime | None = None) -> tuple[str, str] | None:
    """(file name, the calendar file) inviting this person to the step's meeting, or None when the step is not a
    meeting, the person is not one the page offers an invitation to, or the date is not the last review date. The
    title is the step's email subject, the description the proposal line and the email; the time is the next working
    day after the later of the review date and the computer's date, at the settings' hour, said in the file to be a proposal to move."""
    from dashboard import ui

    found = part(conn, row, review, user, last)
    if found["contact"]["problem"]:
        raise SettingsError(found["contact"]["problem"])
    entry = next((item for item in found["contact_actions"] if item["id"] == person), None)
    if entry is None or not any(action["kind"] == "invite" for action in entry["actions"]):
        return None
    email = next(action for action in entry["actions"] if action["kind"] == "email")
    hour, minute, minutes = invite_time()
    day = next_working_day(review)
    start = datetime(day.year, day.month, day.day, hour, minute)
    end = start + timedelta(minutes=minutes)
    block = load_all()[FILE]["invite"]
    when = f"{WEEKDAYS[day.weekday()]}, {ui.long_date(day.isoformat())}, {start:%H:%M} to {end:%H:%M}"
    proposal = str(block["proposal"]).format(when=when)
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    uid = re.sub(r"[^A-Za-z0-9.-]+", "-", f"{row['account_id']}-{entry['id']}-{review}-{row.get('action_id') or 'step'}")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Calder Hollis//Prototype//EN",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}@calder-hollis.invalid",
        f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
        # the person's own clock (no time zone): the time is a proposal they move in their calendar
        f"DTSTART:{start:%Y%m%dT%H%M%S}",
        f"DTEND:{end:%Y%m%dT%H%M%S}",
        f"SUMMARY:{_text(email['draft']['subject'])}",
        f"DESCRIPTION:{_text(proposal + chr(10) + chr(10) + email['draft']['body'])}",
        f"ATTENDEE;CN={_param(entry['name'])};ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:{entry['email']}",
        "STATUS:TENTATIVE",
        "TRANSP:OPAQUE",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    name = re.sub(r"[^A-Za-z0-9]+", "-", str(block["file"]).format(company=row["account_name"], name=entry["name"])).strip("-") or "Meeting"
    return f"{name}.ics", "".join(_fold(line) + "\r\n" for line in lines)
