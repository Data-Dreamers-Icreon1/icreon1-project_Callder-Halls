"""Find a company (the frame's "Find a company", GET /api/find): the companies the person may open on the review date
whose name holds the letters typed, at most eight, in the Pipeline's order (most attention points first, then the
name), each with what it needs this week in Today's word, its stage and its next step. Another leader's company is
never named: only the companies access.visible gives the person on that date are read (AGENTS.md rules 13 and 31).
Nothing is decided here and no model is called."""

from __future__ import annotations

from dashboard import access, ui
from dashboard.queries import pipeline_rows
from dashboard.views import deck, monday
from dashboard.views.words import plural, whose, with_owner

MOST = 8
NONE_OWN = "No company of yours has these letters in its name."
NONE_ALL = "No company on the list has these letters in its name."
NOT_ONE_BY_ONE = "Your role does not open companies one by one."
NO_STEP = "No action was chosen."


def matches(conn, user: dict, review: str, query: str) -> dict:
    """The answer for the letters typed. With no letters, the first companies in the Pipeline's order."""
    rows = access.visible(user, pipeline_rows(conn, review), review)
    covered = whose(user, rows, review)
    letters = " ".join((query or "").split()).lower()
    ordered = sorted(rows, key=lambda row: (-(row["priority_score"] or 0), row["account_name"]))
    found = [row for row in ordered if letters in row["account_name"].lower()] if letters else ordered
    said = monday.words()
    everyone = access.scope(user) == "all"
    if everyone:
        of = f"of the {plural(len(rows), 'company', 'companies')} on the list"
    elif covered:
        of = f"of the {plural(len(rows), 'company', 'companies')} you look after"
    else:
        of = f"of your {plural(len(rows), 'company', 'companies')}"
    if not letters:
        foot = f"The first {min(MOST, len(rows))} {of}, most attention points first." if rows else ""
    elif len(found) > MOST:
        foot = f"{len(found)} {of}. The first {MOST} are shown, most attention points first."
    else:
        foot = f"{len(found)} {of}."
    return {
        "review": review,
        "query": letters,
        "matches": [
            {
                "id": row["account_id"],
                "name": with_owner(row["account_name"], covered.get(row["account_id"], "")),
                "need": monday.need(row, said),
                "line": f"{row['label']} · {row['title'] or NO_STEP}",
                # the line's two parts apart, with the stage's key (look B draws a mark for each)
                "stage": row["label"],
                "stage_key": deck.stage_key(row["stage"]),
                "step": row["title"] or NO_STEP,
                "href": f"/account/{row['account_id']}?review={review}",
            }
            for row in found[:MOST]
        ],
        "foot": foot,
        "none": NONE_ALL if everyone else NONE_OWN,
        "review_words": ui.long_date(review),
    }
