"""The handover page (/handover/<leader>, GET /api/handover/<leader>): How the leader works (dashboard/way.py), then each
of the leader's open companies as the handover sheet holds it (dashboard/handover.py), with the sheet to download.

Who may open it is way.may_see's answer, on the review date: management, any leader; an account leader, their own,
and a leader they cover for (cover for leave, config/roles.yaml); nobody else (the build specification, decision 25).
A company of the sheet is one of the leader's own open companies on that date, never one the leader opens only
through a cover. Like the sheet it calls no model, shows no rule code or score and orders nothing itself; How the
leader works is idea-daniel's, drawn as it comes. Text from a file is sent as text (rule 16)."""

from __future__ import annotations

from dashboard import access, handover, ui, way
from dashboard.queries import assessment_details, pipeline_rows, reviews
from dashboard.views import deck, monday
from dashboard.views.words import cover_more, covering_lines, day_short, plural, short_date, step_short_words

NO_LEADER = "There is no account leader at this address."
REFUSED = "The handover page is for its account leader, for management, and for a colleague who covers for that leader on this date."
DOWNLOAD = "Download the handover sheet"
NOTE_OWN = "For a colleague who covers your companies. It holds your open companies only, in the order of Today."
NOTE_OTHER = "For a colleague who covers {leader}'s companies. It holds {leader}'s open companies only, in the order of the Today page."
FOR = "For {name}, covering {span}"
# Look B: the page's two figures, each a big number with a short label under it (the sentences stay, behind its ⓘ),
# and the words of the fold that holds a company's questions, decision makers and messages under its card
FIGURE_OPEN = ("open company", "open companies")
FIGURE_LEFT = "signed or closed lost"
MORE = "Questions, decision makers and messages"
# the review date's stepper at the top of the page: the same words as Today's (dashboard/views/monday.py, labels)
DATES = {"date": "Review date", "before": "The review date before", "after": "The review date after"}


def leader(leader_id: str) -> dict | None:
    """The account leader at this address (a user id in config/roles.yaml), or None."""
    found = access.find(leader_id)
    return found if found is not None and access.scope(found) == "own" else None


def may_read(user: dict | None, found: dict, review: str) -> bool:
    """way.may_see, the one answer to who may read a leader's way and handover page, on the review date."""
    return way.may_see(user, found.get("name") or "", review)


def span_words(start: str, end: str) -> str:
    """"December 1 to 14, 2026"; "November 20 to December 14, 2026"; "December 20, 2026 to January 3, 2027"."""
    first, last = ui.long_date(start), ui.long_date(end)
    if start[:4] != end[:4]:
        return f"{first} to {last}"
    if start[:7] != end[:7]:
        return f"{first.rsplit(',', 1)[0]} to {last}"
    return f"{first.rsplit(',', 1)[0]} to {int(end[8:10])}, {end[:4]}"


def covered_by(name: str, review: str) -> str:
    """"For Maya Okafor, covering December 1 to 14, 2026": the first cover in config/roles.yaml for this leader that has
    not ended by the review date (the sheet is made before the leave as well as during it); "" when there is none."""
    for item in access.covers():
        if way.same(item["for"].get("name"), name) and item["to"] >= review[:10]:
            return FOR.format(name=item["by"].get("name") or "", span=span_words(item["from"], item["to"]))
    return ""


def back(user: dict) -> dict:
    """The way back: Today for a leader, Overview for management (where the leaders' table opens this page)."""
    from dashboard.views.frame import SLUGS, TODAY

    names = [name for name in access.pages(user) if name in SLUGS]
    wanted = next((name for name in (TODAY, "Overview") if name in names), names[0] if names else None)
    return {"label": f"Back to {wanted}", "href": f"/{SLUGS[wanted]}"} if wanted else {"label": "", "href": "/"}


def links(groups: list[dict], leader_way: dict | None, review: str) -> dict:
    """{company id: {"href": its page on this date, "name": "Open ABC Corp"}} for each company the page names."""
    named = {item["id"]: item["name"] for group in groups for item in group["companies"]}
    if leader_way:
        named |= {item["id"]: item["name"] for item in [*leader_way["open"]["companies"], *leader_way["ended"]["sales"]]}
    return {key: {"href": f"/account/{key}?review={review}", "name": f"{monday.OPEN} {name}"} for key, name in named.items()}


def anchors(groups: list[dict]) -> dict:
    """{company id: the id of its part on the page}, numbered in the page's own order ("handover-co-1", ...). The
    names at the top of the page are links to these: the companies start many screens down, after How the leader
    works. A number and not the company's id, which comes from a file and may hold any letter."""
    ids = [item["id"] for group in groups for item in group["companies"]]
    return {key: f"handover-co-{index}" for index, key in enumerate(ids, start=1)}


def marks(conn, groups: list[dict], review: str) -> dict:
    """Look B's marks for each company the page names, by company id, beside the sheet's own words (groups, which
    stay as the sheet holds them): what it needs (Today's word and kind), its stage as a strip and a key, its step
    and reason in a few words with the person's role and initials, the days since its last real step and its
    heartbeat line (deck.pulses), as Today and the company's own page say them. Nothing is judged here: every word
    and number is one those pages show. The sheet to download does not carry them."""
    from dashboard.views import account

    kinds = {item["id"]: group["kind"] for group in groups for item in group["companies"]}
    rows = {row["account_id"]: row for row in pipeline_rows(conn, review) if row["account_id"] in kinds}
    details = assessment_details(conn, review)
    lines = deck.pulses(conn, list(rows), review, details)
    head = monday.words()["headings"]
    out = {}
    for key, row in rows.items():
        short = step_short_words(row, details.get(key), review)
        out[key] = {
            "need": {"kind": kinds[key], "word": head[kinds[key]]},
            "stage": row["label"],
            "stage_key": deck.stage_key(row["stage"]),
            "stage_strip": account.stage_strip(conn, row, review),
            "step_short": short["step_short"],
            "reason_short": short["reason_short"],
            "role": short["role"],
            "initials": short["initials"],
            "quiet": short["quiet"],
            "quiet_label": deck.quiet_label(short["quiet"]),
            "pulse": lines.get(key, []),
            "pulse_name": deck.pulse_name(lines.get(key, [])),
        }
    return out


def figures(sheet: dict) -> list[dict]:
    """Look B's figures at the top of the page: the open companies on the sheet, and the companies left off it
    because they are Signed or Closed lost (only when there are any), each {key, n, short, info}. The sheet's own
    sentences are the info; nothing is counted here that the sheet does not count."""
    count = sheet["count"]
    out = [{"key": "open", "n": count, "short": FIGURE_OPEN[0] if count == 1 else FIGURE_OPEN[1], "info": sheet["state"]}]
    if sheet["left_out_n"]:
        out.append({"key": "left_out", "n": sheet["left_out_n"], "short": FIGURE_LEFT, "info": sheet["left_out"]})
    return out


def page(conn, user: dict, found: dict, review: str, info: dict | None = None) -> dict | None:
    """The handover page of the leader found (a user) on the review date, for the person signed in; None when way.may_see
    refuses this person."""
    name = found.get("name") or ""
    if not may_read(user, found, review):
        return None
    dates = reviews(conn)
    sheet = handover.content(conn, found, review, info)
    head = monday.words()["headings"]
    marks_ = anchors(sheet["groups"])
    # the leader reading their own page: the note speaks to them
    own = access.scope(user) == "own" and way.same(user.get("name"), name)
    return {
        "title": handover.TITLE,
        "leader": name,
        "leader_id": found["id"],
        "review": review,
        "dates": [{"review": day, "short": short_date(day, dates[-1]), "words": ui.long_date(day)} for day in dates],
        "as_of": sheet["review_words"],
        "as_of_label": handover.AS_OF,
        "firm": handover.FIRM_LINE,
        "leader_label": handover.LEADER_LABEL,
        "for": covered_by(name, review),
        "note": NOTE_OWN if own else NOTE_OTHER.format(leader=name),
        "back": back(user),
        # the cover bar, for the colleague who reads this page because she covers this leader on this date
        "cover": covering_lines(user, review, [{"owner": name}]),
        **cover_more(user, review, [{"owner": name}]),
        "download": {"label": DOWNLOAD, "href": f"/api/handover/{found['id']}/sheet?review={review}&download=true"},
        "print": handover.PRINT,
        "state": sheet["state"],
        "on_record": sheet["on_record"],
        "left_out": sheet["left_out"],
        "summary": [
            {
                "kind": group["kind"],
                "word": head[group["kind"]],
                "count": group["count"],
                "names": [item["name"] for item in group["companies"]],
                # each name with the way down to its own part of this page
                "companies": [{"name": item["name"], "href": f"#{marks_[item['id']]}"} for item in group["companies"]],
                # the count as a number, beside its words ("2 companies")
                "n": len(group["companies"]),
            }
            for group in sheet["groups"]
        ],
        # the id of each company's part on the page, which the names above lead to
        "anchors": marks_,
        # look B: each company's marks by its id (its need, stage strip, short step, days quiet and heartbeat line),
        # the words of the line, and the date in a few words
        "marks": marks(conn, sheet["groups"], review),
        "pulse_labels": deck.pulse_words(),
        # look B: the open companies and those left off, as figures
        "figures": figures(sheet),
        "date_labels": dict(DATES),
        "review_short": day_short(review),
        # How the leader works (idea-daniel's dashboard/way.py), drawn as it comes, before the companies
        "way": (leader_way := way.page(conn, review, name, user)),
        # each heading of Today with the leader's open companies under it, as the sheet holds them
        "groups": sheet["groups"],
        "labels": {
            "step": handover.STEP,
            "who": handover.WHO,
            "why": handover.WHY,
            "no_why": handover.NO_WHY,
            "questions": handover.QUESTIONS,
            "no_questions": handover.NO_QUESTIONS,
            "people": handover.PEOPLE,
            "no_people": handover.NO_PEOPLE,
            "messages": handover.MESSAGES,
            "tone_caveat": handover.TONE_CAVEAT,
            "note": handover.NOTE,
            "open": monday.OPEN,
            # look B: the fold under each company's card that holds its questions, people and last messages
            "more": MORE,
        },
        # the way to each company's own page, for every company named here (the open ones and the finished sales);
        # the person may open each of them (way.may_see let them read this page)
        "links": links(sheet["groups"], leader_way, review),
        "count": plural(sheet["count"], "open company", "open companies"),
        "foot": handover.FOOT,
    }
