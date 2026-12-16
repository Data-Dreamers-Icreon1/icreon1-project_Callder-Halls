"""The sign-in screen's words, for both dashboards. A prototype sign-in: the people and their passcodes are in
config/roles.yaml, and the screen says it is not real security."""

from __future__ import annotations

from dashboard import access

TITLE = "Sign in"
WHO = "Who are you?"
PASSCODE = "Passcode"
BUTTON = "Sign in"
NO_MATCH = "That passcode does not match. Nothing was opened."
# Said beside the passcode while it is typed: the page knows the key's state, the words are these.
CAPS = "Caps Lock is on."
SPACE = "The passcode ends with a space."
BUSY = "Signing in…"
# Beside the form when one person is offered: the four answers the tool gives for each company.
FOUR_LEAD = "For each of your companies, every week:"
FOUR = ("Who do I call?", "What do I do next?", "Why?", "What do we still not know?")
FOUR_FOOT = "Every answer shows the record it came from."
EVERYONE = (
    "Each person sees only what their work needs: an account leader their own companies, the marketing leader the "
    "programs, management the whole picture, and the data admin the files. "
    "This is a demonstration sign-in, not real security."
)


def note(people: list[dict]) -> str:
    """The line under the form."""
    if len(people) == 1:
        return f"You sign in as {people[0]['name']}, {access.role_label(people[0]).lower()}. This is a demonstration sign-in, not real security."
    return EVERYONE


def screen() -> dict:
    """Everything the sign-in screen shows. The people are named, never their passcodes."""
    people = access.offered()
    return {
        "title": TITLE,
        "who": WHO,
        "passcode": PASSCODE,
        "button": BUTTON,
        "people": [{"id": user["id"], "name": user.get("name") or "", "role": access.role_label(user)} for user in people],
        "four": {"lead": FOUR_LEAD, "questions": list(FOUR), "foot": FOUR_FOOT} if len(people) == 1 else None,
        "note": note(people),
        "caps": CAPS,
        "space": SPACE,
        "busy": BUSY,
    }


def check(user_id: str | None, passcode: str | None) -> dict | None:
    """The person, when they are offered on the sign-in screen and the passcode matches; else None.
    A person who is not offered cannot sign in, whatever the passcode."""
    if user_id not in {user["id"] for user in access.offered()}:
        return None
    user = access.check(user_id, passcode)
    if user:
        # the record of what was done names the person and never the passcode (dashboard/record.py)
        from dashboard import record

        record.add(user, record.SIGNED_IN)
    return user


def left(user: dict | None) -> None:
    """The person pressed Sign out: one row in the record of what was done. Both dashboards call this."""
    if user:
        from dashboard import record

        record.add(user, record.SIGNED_OUT)
