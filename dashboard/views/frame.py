"""What every page shares: the firm's name, the person who is signed in, their pages, and the one line that is
said on every page. The Streamlit dashboard shows the same words (app.py)."""

from __future__ import annotations

from calder_abm.config_loader import SettingsError, load_all, no_match_text
from dashboard import access
from dashboard.views.words import initials

FIRM = "Calder Hollis"
LINE = "AI Assurance and Controls · account intelligence"
# Said once on every page, instead of under every table.
ALWAYS = (
    "Counts of what happened; the one forecast, on a company's page, says so. "
    "Attention points add up written rules to say who to look at first; they are not a probability."
)
# The React pages say the first sentence; the whole of it is what the line says when it is pointed at.
ALWAYS_SHORT = "Counts of what happened; the one forecast, on a company's page, says so."
# The account leader's first page. It was called "My Monday" until November 19, 2026; the modules that build it
# keep that name (dashboard/views/monday.py, the settings key my_monday, the addresses under /api/monday).
TODAY = "Today"
# Each page's address in the React app. Every page a role can list in config/roles.yaml has one.
SLUGS = {
    TODAY: "today",
    "Pipeline": "pipeline",
    "Account": "account",
    "Overview": "overview",
    "For the partners": "partners",
    "Marketing": "marketing",
    "Open data": "open-data",
}


# A page of a role that has no React page yet: the earlier dashboard still has it. The page says so in these words
# (the specification of November 27, 2026, decision 36: they were written in React, against rule 31).
NOT_YET = {
    "Open data": {
        "say": "This page is still in the earlier dashboard while it is moved here.",
        "more": "Everything the data admin does (add a file, take one data set off the list, see what each file held) works there, "
        "on the same list. Open it from the project folder:",
        "how": "bash start.sh --old",
        "where": "It opens at http://127.0.0.1:8741.",
    },
}
NOT_YET_AS = "Sign in there as {name}."

# The words every page shares: the frame, the waits, a part that could not be drawn, the program that stopped and the
# keys card. The React pages draw them as they are; the only fallback written in the browser is the sentence for a
# program that does not answer at all (web/src/api.ts, NOT_ANSWERING), which says the same as "stopped" here.
WORDS = {
    "skip_list": "Skip to the list",
    "skip_page": "Skip to the page",
    "menu": "Pages",
    "close": "Close",
    "sign_out": "Sign out",
    # the ⓘ at the foot of every page: the line said on every page (ALWAYS) stands behind it, not on every page
    "about": "About the numbers",
    # the ⓘ beside a part's heading: the explanation stands behind it, not on the page (December 5, 2026: "too much text")
    "about_this": "About this",
    "opening": "Opening…",
    "no_pages": "This role has no pages.",
    "no_dates": "The list has no review date yet.",
    "reading_today": "Reading your companies…",
    "reading_company": "Reading the company…",
    "reading_list": "Reading the list…",
    "reading_record": "Reading the record…",
    "counting": "Counting…",
    "being_built": "The list is being built again.",
    "changed_marked": "What changed is marked like this on the page.",
    "broken": "This part could not be drawn. Nothing on the list was changed.",
    "stopped": {
        "head": "The prototype is not answering.",
        "text": "Start it again: double-click the starter you opened it with, or run bash start.sh in the project folder. "
        "Then reload this page and sign in. Nothing that was added is lost.",
    },
    "reload": "Reload this page",
    "retry": "The page tries again by itself every 5 seconds.",
    # {time} is the time of the page's last answer, as the browser shows times
    "as_of": "What you see below is the page as it was at {time}. It does not change until the prototype answers.",
    "back": "The prototype is answering again.",
    "keys_title": "Keys",
    # the button at the foot of every page that opens the keys card (for a person who cannot press ?, and the way
    # back when the single keys were switched off)
    "keys_button": "Keys",
    # the keys card's switch: "Single keys (/, j, k)" (keys_switch, per person), on or off
    "keys_on": "on",
    "keys_off": "off",
}
FIND = {"label": "Find a company", "key": "/", "how": "↑↓ to choose · Enter opens · Esc closes."}
# The look (Prithvi's decision of November 30, 2026: look B, "Command deck"): a dark deck, with a light twin for a
# projector. The switch in the frame's line changes the theme; its button is named for what a press does, and the
# result is said in a sentence. A browser shows the theme of config/today.yaml (look > theme) until its person
# chooses; the choice is then kept in that browser and never sent here.
THEMES = ("dark", "light")
THEME = {
    "to_light": "Switch to the light theme",
    "to_dark": "Switch to the dark theme",
    "light_on": "The light theme is on.",
    "dark_on": "The dark theme is on.",
}
# The keys card: what each key does. A key is listed only for a person it does something for (find_keys).
KEYS_FIND = [{"keys": ["/"], "does": "Find a company"}, {"keys": ["Ctrl", "K"], "mac": ["⌘", "K"], "does": "Find a company"}]
KEYS_ROWS = [{"keys": ["j"], "does": "The next company in the list"}, {"keys": ["k"], "does": "The company before"}]
# Today's picture of the week is one Tab stop; the arrows walk its marks (the accessibility test of November 28, 2026)
KEYS_STRIP = [{"keys": ["←", "→"], "does": "Along the picture of the week, one company at a time"}]
KEYS_ALWAYS = [{"keys": ["?"], "does": "This card"}, {"keys": ["Esc"], "does": "Close a box, or the open part"}]
# the pages on which j and k move from row to row
ROW_PAGES = (TODAY, "Pipeline")
# the keys of one letter, which the card's switch turns off, in the order the switch names them. Not "?": it always
# opens the card, or a person who switched the keys off had no way to switch them on again (the accessibility test
# of November 28, 2026). A person with none of these keys gets no switch (keys_switch is "").
SINGLE_KEYS = ("/", "j", "k")


def firm() -> dict:
    return {"name": FIRM, "line": LINE}


def find(user: dict | None) -> dict | None:
    """"Find a company" in the frame, for a person who opens companies one by one; None for a role that sees no
    company (the marketing leader, the data admin) and for nobody signed in. The matches come from GET /api/find."""
    if not user or access.scope(user) == "none" or "Account" not in access.pages(user):
        return None
    return dict(FIND)


def theme_default() -> str:
    """The theme a browser shows before its person has chosen one: "dark" or "light" (config/today.yaml, look >
    theme). Any other word is refused with the file and the place, before a start (calder_abm/check_settings.py)."""
    chosen = load_all()["today"]["look"]["theme"]  # a key that is not there names the file and the key
    if chosen not in THEMES:
        raise SettingsError(no_match_text("today", ("look", "theme"), chosen, "dark or light"))
    return chosen


def theme() -> dict:
    """The theme switch of the frame, signed in or out: the first default, and the switch's words."""
    return {"default": theme_default(), **THEME}


def words(user: dict | None = None) -> dict:
    """The words of the frame, signed in or out. The way back from a part that could not be drawn goes to the
    person's first page; signed out, to the sign-in. The keys card lists only the keys that do something for this
    person: / and Ctrl K when they can find a company, j and k when they have Today or Pipeline, the arrows when they
    have Today."""
    out = dict(WORDS)
    home = pages(user)[0] if user and pages(user) else None
    out["back_to"] = {"label": f"Back to {home['name']}", "href": f"/{home['slug']}"} if home else {"label": "Back to the sign-in", "href": "/"}
    keys = [*(KEYS_FIND if find(user) else []), *(KEYS_ROWS if user and any(name in access.pages(user) for name in ROW_PAGES) else []), *(KEYS_STRIP if user and TODAY in access.pages(user) else []), *KEYS_ALWAYS]
    out["keys"] = [dict(item) for item in keys]
    listed = {item["keys"][0] for item in keys if len(item["keys"]) == 1}
    switched = [key for key in SINGLE_KEYS if key in listed]
    out["keys_switch"] = f"Single keys ({', '.join(switched)})" if switched else ""
    return out


def person(user: dict) -> dict:
    """Who is signed in, as the pages name them. Never the passcode."""
    name = user.get("name") or ""
    # initials: "DR", for the round mark beside the name in the frame's line (the same rule as a step's person)
    return {"id": user["id"], "name": name, "first_name": name.split(" ")[0], "role": access.role_label(user), "initials": initials(name)}


def pages(user: dict) -> list[dict]:
    """The person's pages, in their role's order; the first is the one they land on. not_yet: for a page the React
    pages do not have yet, what that page says instead and where the earlier dashboard has it; None for every other."""
    return [{"name": name, "slug": SLUGS[name], "not_yet": not_yet(name, user)} for name in access.pages(user) if name in SLUGS]


def not_yet(name: str, user: dict) -> dict | None:
    found = NOT_YET.get(name)
    if found is None:
        return None
    who = (user.get("name") or "").strip()
    return {**found, "where": f"{found['where']} {NOT_YET_AS.format(name=who)}" if who else found["where"]}


def back(user: dict) -> dict | None:
    """The way back from a company's page: to the person's list of companies. Today when it is theirs, or else
    Pipeline, or else the first page they have."""
    theirs = [name for name in access.pages(user) if name in SLUGS]
    if not theirs:
        return None
    name = next((wanted for wanted in (TODAY, "Pipeline") if wanted in theirs), theirs[0])
    return {"label": f"Back to {name}", "slug": SLUGS[name]}


def may(user: dict) -> dict:
    """What the person may do, beyond reading their pages. The service checks these again on every request."""
    return {
        "write": access.can_write(user),
        "ask": access.can_ask(user),
        "add": access.can_add(user),
        "start_again": access.can_start_again(user),
        "export": access.can_export(user),
    }
