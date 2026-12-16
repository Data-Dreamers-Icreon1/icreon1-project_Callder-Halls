"""Who is signed in and what they may see. Rules live in config/roles.yaml.

This is a prototype sign-in for a demonstration: one view per kind of user. It is not real security;
the passcodes sit in the config file in plain text.
"""

from __future__ import annotations

import hmac
import re

from calder_abm.config_loader import load_all


def _cfg() -> dict:
    return load_all()["roles"]


def users() -> list[dict]:
    return list(_cfg().get("users") or [])


def _offer() -> tuple[list[str] | None, str]:
    """The ids the sign-in offers (None: everyone) and where they are written: CALDER_SIGN_IN (all, or ids with
    commas; the tests use it), else sign_in > offer in config/roles.yaml (all, one id, or a list of ids)."""
    import os

    setting = os.environ.get("CALDER_SIGN_IN")
    raw = setting.split(",") if setting else (_cfg().get("sign_in") or {}).get("offer", "all")
    items = raw if isinstance(raw, (list, tuple)) else [raw] if raw is not None else []
    ids = [str(item).strip() for item in items if str(item if item is not None else "").strip()]
    return (None if not ids or "all" in ids else ids), ("CALDER_SIGN_IN" if setting else "sign_in")


def offered() -> list[dict]:
    """The people the sign-in screen offers (sign_in.offer in config/roles.yaml): everyone, or the ids listed there.
    An id that is no one's offers no one more: a typo used to offer all seven people (found November 26, 2026). The
    starter's window names it before any page is offered (problems)."""
    ids, _where = _offer()
    if ids is None:
        return users()
    return [user for user in users() if user.get("id") in ids]


def problems() -> list[str]:
    """What in config/roles.yaml matches nothing, one sentence each; the start stops on them (calder_abm.check_settings).
    An id on the sign-in that is no one's, a person whose role is not a role, a role's page that is not a page, an id
    written twice. Before, these gave all seven people on the sign-in, "This role has no pages." after it, or a page
    left out of the menu, with no word."""
    from calder_abm.config_loader import no_match_text, put_back
    from dashboard.views.frame import SLUGS

    roles = _cfg().get("roles") or {}
    everyone = users()
    ids = [str(user.get("id") or "") for user in everyone]
    out = []
    for index, user in enumerate(everyone):
        if not ids[index]:
            out.append(f"The settings file config/roles.yaml has a person with no id under users (item {index + 1}). {put_back('roles')}")
            continue
        if ids.index(ids[index]) < index:
            out.append(f"The settings file config/roles.yaml has the id {ids[index]!r} twice under users. {put_back('roles')}")
        if user.get("role") not in roles:
            out.append(no_match_text("roles", ("users", ids[index], "role"), user.get("role"), f"one of its roles ({', '.join(map(str, roles))})"))
    for name, role in roles.items():
        listed = role.get("pages") if isinstance(role, dict) else None
        for page in [listed] if isinstance(listed, str) else listed or []:
            if page not in SLUGS:
                out.append(no_match_text("roles", ("roles", name, "pages"), page, f"a page of the tool ({', '.join(SLUGS)})"))
    offer, where = _offer()
    for wanted in [item for item in offer or [] if item not in ids]:
        if where == "CALDER_SIGN_IN":
            out.append(f"CALDER_SIGN_IN names {wanted!r}, which is not the id of a person in config/roles.yaml ({', '.join(ids)}). The sign-in offers no one by that name.")
        else:
            out.append(no_match_text("roles", ("sign_in", "offer"), wanted, f"the id of a person in the file ({', '.join(ids)})"))
    return out


def owner_notes(owners: set[str]) -> list[str]:
    """An account leader who owns no company on the list (owners: the names in its owner column): a line for the
    starter's window, not a stop. A name typed wrongly ("Danial Reyes") used to give an empty Today with no word why."""
    found = {(owner or "").strip().lower() for owner in owners}
    return [
        f"No company on the account list names {user.get('name') or user.get('id')} as its owner (users > {user.get('id')} > name in config/roles.yaml), so they see no company."
        for user in users()
        if scope(user) == "own" and (user.get("name") or "").strip().lower() not in found
    ]


def role(user: dict) -> dict:
    return (_cfg().get("roles") or {}).get(user.get("role") or "", {})


def role_label(user: dict) -> str:
    return role(user).get("label") or user.get("role") or ""


def find(user_id: str | None) -> dict | None:
    return next((user for user in users() if user["id"] == user_id), None)


def check(user_id: str | None, passcode: str | None) -> dict | None:
    """The user when the passcode matches, else None. A space typed before or after it is not part of it, and a
    passcode written in the file with no capital letter is also right when typed in capitals (Caps Lock): the person
    meant it, and the sign-in is a prototype for the demonstration, not security (AGENTS.md rule 13). A passcode
    written with a capital letter must be typed exactly."""
    user = find(user_id)
    if not user:
        return None
    kept = str(user.get("passcode") or "")
    typed = str(passcode or "").strip()
    if kept == kept.lower():
        typed = typed.lower()
    if kept and kept == kept.strip() and hmac.compare_digest(typed.encode(), kept.encode()):
        return user
    return None


def pages(user: dict) -> list[str]:
    return list(role(user).get("pages") or [])


def scope(user: dict) -> str:
    """own, all or none: which companies this user sees one by one."""
    return role(user).get("accounts") or "none"


def can_export(user: dict) -> bool:
    return bool(role(user).get("export"))


def can_ask(user: dict) -> bool:
    """May this user ask the AI about a company's record? See dashboard/ask.py."""
    return bool(role(user).get("ask_ai"))


def can_write(user: dict) -> bool:
    """May this user write a note on a company's page? Only on their own companies; see write_back.may_write."""
    return bool(role(user).get("write_notes"))


def can_add(user: dict) -> bool:
    """May this user add an export to the account list from their first page? The data admin adds on Open data."""
    return bool(role(user).get("add_files"))


def sees_practice(user: dict) -> bool:
    """On "For the partners": does this user see the whole practice's totals (signed against the goal, and the
    marketing programs)? Management always does. An account leader does when the role says so; the totals
    are counts and name no company."""
    return scope(user) == "all" or bool(role(user).get("practice_totals"))


def can_start_again(user: dict) -> bool:
    """Does this user have "Start again" in the sidebar (take every added file off the list)?"""
    return bool(role(user).get("start_again"))


def _same(owner: str | None, name: str | None) -> bool:
    return bool(owner) and bool(name) and owner.strip().lower() == name.strip().lower()


def owns(user: dict, owner: str | None) -> bool:
    """Is this person the owner named on the target list? Their own companies only, never a cover's: a page asks
    may_open or looks_after instead, so it cannot forget a cover."""
    return _same(owner, user.get("name"))


# ----------------------------------------------------------------------------- cover for leave
#
# A cover lets one account leader open another's companies between two dates, for a holiday or sick leave
# (cover in config/roles.yaml). It is compared with the review date the page shows, never the computer's clock.
# Every filter by owner goes through looks_after (below), so no page can show a company without its cover.

COVER_KEYS = ("for", "by", "from", "to", "reason")
NEEDED_KEYS = ("for", "by", "from", "to")
WHERE = "config/roles.yaml"


class CoverError(ValueError):
    """A cover in config/roles.yaml that cannot be used. The message is one plain sentence, safe to show."""


def _cover_day(value, number: int, key: str) -> str:
    from datetime import date, datetime

    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise ValueError(text)
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise CoverError(f'Cover {number} in {WHERE} has "{text}" as its "{key}" date. Write a date as YYYY-MM-DD, for example 2026-12-01.') from None


def covers() -> list[dict]:
    """Every cover written in config/roles.yaml, checked, in the file's order:
    [{"for": the leader who is away (a user), "by": the colleague who covers (a user), "from", "to", "reason"}].

    A cover that names an unknown person, names someone who is not an account leader, names one person twice, or
    ends before it starts is refused here with a CoverError that says which cover and why. The service and the
    Streamlit dashboard check this when they start, so a bad setting is said at once and never half-used."""
    from calder_abm.util import long_date

    written = _cfg().get("cover")
    if written in (None, [], ""):
        return []
    if not isinstance(written, list):
        raise CoverError(f"The cover setting in {WHERE} must be a list, one line for each cover, or left empty.")
    out = []
    for number, item in enumerate(written, start=1):
        if not isinstance(item, dict):
            raise CoverError(f"Cover {number} in {WHERE} is not written as {{for: …, by: …, from: …, to: …, reason: …}}.")
        unknown = [str(key) for key in item if key not in COVER_KEYS]
        if unknown:
            raise CoverError(f'Cover {number} in {WHERE} has "{unknown[0]}", which is not one of for, by, from, to and reason.')
        missing = [key for key in NEEDED_KEYS if item.get(key) in (None, "")]
        if missing:
            raise CoverError(f'Cover {number} in {WHERE} has no "{missing[0]}". Each cover needs for, by, from and to.')
        people = {}
        for key in ("for", "by"):
            person = find(str(item[key]).strip())
            if person is None:
                raise CoverError(f'Cover {number} in {WHERE} names "{item[key]}", who is not one of the users in that file. Use a user id, such as daniel.')
            if scope(person) != "own":
                raise CoverError(f"Cover {number} in {WHERE} names {person.get('name') or person['id']}, who is not an account leader. Only an account leader can cover or be covered.")
            people[key] = person
        if people["for"]["id"] == people["by"]["id"]:
            raise CoverError(f"Cover {number} in {WHERE} names {people['for'].get('name')} twice. A person cannot cover for themselves.")
        start, end = _cover_day(item["from"], number, "from"), _cover_day(item["to"], number, "to")
        if end < start:
            raise CoverError(f"Cover {number} in {WHERE} ends on {long_date(end)}, before it starts on {long_date(start)}.")
        out.append({"for": people["for"], "by": people["by"], "from": start, "to": end, "reason": str(item.get("reason") or "")})
    return out


def covering(user: dict, on: str | None) -> list[dict]:
    """The covers this person holds on the review date on: the leaders whose companies they may open as well as
    their own. No date, no cover. A cover is for its own two people only: it is never passed on to a third."""
    if not on or scope(user) != "own":
        return []
    day = str(on)[:10]
    return [item for item in covers() if item["by"]["id"] == user.get("id") and item["from"] <= day <= item["to"]]


def _leaders(user: dict, on: str | None) -> list[str]:
    """The names whose companies this person looks after on this date: their own, then each leader they cover for."""
    return [user.get("name") or "", *[item["for"].get("name") or "" for item in covering(user, on)]]


def looks_after(user: dict, owner: str | None, on: str | None = None) -> bool:
    """The one test of an owner on the target list: is it this person, or a leader this person covers for on the
    review date on? Every page that filters by owner comes here, through may_open, visible or write_back.may_write."""
    return any(_same(owner, name) for name in _leaders(user, on))


def covered_owner(user: dict, row: dict, on: str | None = None) -> str:
    """The owner's name when this person sees the company only because they cover for that owner on this date;
    "" for their own companies and for everyone who sees every company. The pages show it beside the company."""
    owner = row.get("owner")
    if scope(user) != "own" or owns(user, owner) or not looks_after(user, owner, on):
        return ""
    return (owner or "").strip()


def may_open(user: dict, row: dict, on: str | None = None) -> bool:
    """May this person open this company on the review date on? Management: every company. An account leader:
    their own, and those of a leader they cover for on that date. Everyone else: none."""
    kind = scope(user)
    if kind == "all":
        return True
    if kind == "own":
        return looks_after(user, row.get("owner"), on)
    return False


def visible(user: dict, rows: list[dict], on: str | None = None) -> list[dict]:
    """The companies this user may open on the review date on (see may_open). An account leader gets the ones whose
    owner is them, and, while a cover is on that date, the ones of the leader they cover for. Without a date no
    cover counts."""
    return [row for row in rows if may_open(user, row, on)]
