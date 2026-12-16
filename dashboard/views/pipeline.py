"""Pipeline as plain data: every company the person may open on one review date, most attention points first. The
search and the switches narrow the lines here, as on the dashboard, so the browser counts nothing. The words and
numbers are the rules'; the only things worked out here are how long the bar under the attention points is drawn and
where each company's mark sits on the week map (its stage and its heading on Today).

Two pages draw it. The React page names a view (all, needs, act) and gets its ten columns, the views and the week map
(the build specification, decisions 22 and 23). The Streamlit backup (app.py, _pipeline and _pipeline_cells) names
none and keeps its own eight columns and look until it is removed (rule 30); every line carries the cells of both."""

from __future__ import annotations

from collections import Counter

from calder_abm.config_loader import load_all
from calder_abm.text import stage_label
from dashboard import access, ui
from dashboard.views import icons
from dashboard.queries import account_tones, assessment_details, fees_on, pipeline_rows, reviews
from dashboard.views import deck, monday
from dashboard.views.words import cover_more, covering_lines, day_short, name_list, short_date, step_short_words, theirs, whose

# The React page's columns, in order (what a company needs is said in Today's word, as on every page).
COLUMNS = ("Company", "Stage", "Needs", "Points", "Trend", "Confidence", "Tone", "Days quiet", "Fee", "Next step")
# The Streamlit backup's own eight columns (tests/test_look.py holds them).
DASHBOARD_COLUMNS = ("Company", "Stage", "Attention points", "Trend", "Confidence", "Attention", "Tone", "Next step")
POINTS_HELP = "Written rules added up, to say who to look at first. Not a probability."
HELP = {
    "Tone": "How the words in recent client messages and notes read, from a written word list. A reading, not evidence: it never changes the stage, the attention points or the next step.",
    "Attention points": POINTS_HELP,
    "Points": POINTS_HELP,
    "Needs": "What the company needs this week, in the words of Today: Act, Push, Verify, Revive or Hold.",
    "Days quiet": "Days since the company's last record that restarts the rules' quiet clock: a reply, a click, an event, a meeting, "
    "a proposal step or a verbal yes. At {days} days or more, a pursuit that reached Qualified is Stalled.",
    "Fee": "The fee on file by this date for the opportunity the rules speak of.",
}
NO_OWNER = "No owner named"
EVERYONE = "Everyone"
NOT_YOURS = "No company on the list names you as its owner on this date."
NO_MATCH = "No company matches this search."
CLOSED = ("Signed Agreement", "Lost")
CLOSED_WORD = "closed"
NO_STEP_YET = "No step yet"
NO_FEE = "Not on file"
DATE = "Review date"
# The views of the React page: all the person's companies, those that need them this week, those to act on.
VIEWS = ("all", "needs", "act")
# The week map: a cell names its companies up to this many; past it, it gives the count only (management's 123).
MAP_MOST = 15
# look B draws each column by its key, never by the words of its heading
COLUMN_KEYS = {
    "Company": "company", "Stage": "stage", "Needs": "need", "Points": "points", "Trend": "trend", "Confidence": "confidence",
    "Tone": "tone", "Days quiet": "quiet", "Fee": "fee", "Next step": "step", "Account leader": "owner", "From your files": "files",
    "Attention points": "points", "Attention": "attention",
}


def quiet_days_words(days: int | None, stage: str) -> str:
    """"62 days", "1 day", "closed" for a company that signed or was lost, or "No step yet"."""
    if stage in CLOSED:
        return CLOSED_WORD
    if days is None:
        return NO_STEP_YET
    return f"{days} {'day' if days == 1 else 'days'}"


def fee_words(fee: int | None) -> str:
    return f"${fee:,}" if fee else NO_FEE


def cells(row: dict, tone: dict | None, low: int, high: int, details: dict | None = None, fee: int | None = None, threshold: int = 45) -> dict:
    """One company's line, as the words and numbers the rules wrote, and how its marks are drawn. details: its
    quiet_days on the date (queries.assessment_details); fee: the fee on file by the date (queries.fees_on)."""
    points = row["priority_score"] or 0
    needs = monday.need(row)
    days = (details or {}).get("quiet_days")
    return {
        "id": row["account_id"],
        "kind": needs["kind"],
        # the rules' quiet clock has reached its threshold (an open pursuit only)
        "quiet": row["stage"] not in CLOSED and days is not None and days >= threshold,
        "cells": {
            "Company": row["account_name"],
            "Stage": row["label"],
            "Needs": needs["word"],
            "Points": str(points),
            "Attention points": str(points),
            "Trend": row["trend"] or "",
            "Confidence": row["confidence"] or "",
            "Attention": row["attention"] or "",
            "Tone": ui.tone_words(tone),
            "Days quiet": quiet_days_words(days, row["stage"]),
            "Fee": fee_words(fee),
            "Next step": row["title"] or "",
        },
        "stage_colour": ui.STAGE_COLORS.get(row["stage"], "#aab2bd"),
        # the drawing beside a cell's word (views/icons.py), by the column's name
        "icons": {"Trend": icons.trend(row["trend"]), "Confidence": icons.confidence(row["confidence"])},
        "share": 0 if high == low else max(0, min(100, round(100 * (points - low) / (high - low)))),
        "trend_look": ui.TREND_LOOK.get(row["trend"] or "", ("", ""))[0],
        "attention_look": ui.ATTENTION_LOOK.get(row["attention"] or "", ""),
        # look B draws a line by keys, never by reading a cell: the need's word beside its kind, the stage's key, the
        # trend's glyph and direction, how many bars the confidence fills, and the two numbers as numbers (the
        # attention points; the days quiet, None when the cell says "closed" or "No step yet")
        "need": needs,
        "stage_key": deck.stage_key(row["stage"]),
        "trend_glyph": ui.TREND_LOOK.get(row["trend"] or "", ("", ""))[1],
        "trend_kind": deck.trend_kind(row["trend"]),
        "level": deck.confidence_level(row["confidence"]),
        "points": points,
        "quiet_days": None if row["stage"] in CLOSED else days,
        "quiet_label": deck.quiet_label(days),
        "quiet_short": "" if row["stage"] in CLOSED else deck.quiet_short(days),
    }


def views(rows: list[dict], chosen: str) -> list[dict]:
    """The three views over the person's companies, each with its count: All 30, Need you 9, Act 2."""
    head = monday.words()["headings"]
    kinds = Counter(monday.kind_of(row) for row in rows)
    needs = sum(kinds[key] for key in monday.NEEDED)
    # n and short: the label's count and its words apart, for a figure with its word under it
    return [
        {"key": "all", "label": f"All {len(rows)}", "on": chosen == "all", "n": len(rows), "short": "All"},
        {"key": "needs", "label": f"Need you {needs}", "on": chosen == "needs", "n": needs, "short": "Need you"},
        {"key": "act", "label": f"{head['act']} {kinds['act']}", "on": chosen == "act", "n": kinds["act"], "short": head["act"]},
    ]


def short_stage(stage: str) -> str:
    """A stage's name on the week map's narrow column: "Aware" for "Identified — aware", else its display label."""
    label = stage_label(stage)
    part = label.split(" — ", 1)[-1]
    return part[:1].upper() + part[1:]


def week_map(conn, rows: list[dict], review: str, dates: list[str], label: str, owners: dict[str, str] | None = None) -> dict:
    """Where each company stands and what it needs this week, as one picture: a column for each stage from the first to
    the last that holds a company, a line for each of Today's headings that has one, a mark for each company in the
    Pipeline's order, ringed when its stage is different from the review date before. A cell past MAP_MOST companies
    gives its count only. Everything here is also said in words: the counts, the table under it."""
    owners = owners or {}
    head = monday.words()["headings"]
    counts = Counter(row["stage"] for row in rows)
    present = [stage for stage in ui.STAGE_ORDER if counts.get(stage)]
    if not present:
        return {"label": label, "total": "", "columns": [], "rows": [], "legend": {}}
    stages = ui.STAGE_ORDER[ui.STAGE_ORDER.index(present[0]) : ui.STAGE_ORDER.index(present[-1]) + 1]
    earlier = [day for day in dates if day < review]
    before = earlier[-1] if earlier else None
    then = {row["account_id"]: row["stage"] for row in pipeline_rows(conn, before)} if before else {}
    changed = {row["account_id"] for row in rows if row["account_id"] in then and then[row["account_id"]] != row["stage"]}
    ordered = sorted(rows, key=lambda row: (-(row["priority_score"] or 0), row["account_name"]))
    lines = []
    for kind in monday.KINDS:
        members = [row for row in ordered if monday.kind_of(row) == kind]
        if not members:
            continue
        line_cells = []
        for stage in stages:
            inside = [row for row in members if row["stage"] == stage]
            named = [{"id": row["account_id"], "name": f"{row['account_name']} ({owners[row['account_id']]})" if row["account_id"] in owners else row["account_name"], "changed": row["account_id"] in changed} for row in inside]
            line_cells.append({"stage": stage, "n": len(inside), "companies": named if len(inside) <= MAP_MOST else None})
        lines.append({"kind": kind, "word": f"{len(members)} to {head[kind].lower()}", "cells": line_cells, "n": len(members), "heading": head[kind]})
    return {
        "label": label,
        "total": f"{len(rows)} {'company' if len(rows) == 1 else 'companies'}",
        "columns": [{"stage": stage, "label": short_stage(stage), "full": stage_label(stage), "n": counts.get(stage, 0), "stage_key": deck.stage_key(stage)} for stage in stages],
        "rows": lines,
        "legend": {
            "needs": "needs you this week",
            "rest": "can wait",
            "changed": f"stage is different since {ui.long_date(before)} ({len(changed)})" if before else "",
        },
    }


def table(
    conn,
    review: str,
    user: dict,
    info: dict,
    query: str = "",
    act_now: bool = False,
    only_files: bool = False,
    owner: str = EVERYONE,
    view: str | None = None,
    stage: str = "",
) -> dict:
    """view: the React page's view (all, needs, act); it gets the ten columns, the views and the week map. The
    Streamlit backup names no view: its own eight columns, and act_now, its switch "Act now only". stage: a stage's key
    (deck.stage_key) pressed in the strip of stages, the React page only: the table shows the companies at that stage
    (Prithvi, December 1, 2026: "if I click a stage it needs to show the stage's ones")."""
    dates = reviews(conn)
    base = {"review": review, "date_label": DATE, "dates": [{"review": day, "short": short_date(day, dates[-1]), "words": ui.long_date(day)} for day in dates]}
    rows = access.visible(user, pipeline_rows(conn, review), review)
    if not rows:
        return base | {"empty": NOT_YOURS, "cover": [], "cover_note": "", "cover_links": []}
    page = view is not None
    chosen_view = view if view in VIEWS else "act" if act_now else "all"
    everyone = access.scope(user) == "all"
    # while the person covers for a leader on this date, each line says whose company it is, as management's do
    covered = whose(user, rows, review)
    named = everyone or bool(covered)
    ids = {row["account_id"] for row in rows}
    from_files = {key: value for key, value in (info.get("from_files") or {}).items() if key in ids}
    owners = [EVERYONE, *sorted({row["owner"] for row in rows if row["owner"]}), *([NO_OWNER] if everyone else [])] if named else []
    chosen = owner if owner in owners else EVERYONE
    only_files = only_files and bool(from_files)
    # whose companies: the leader chosen, or everyone the person sees. The views and the week map count these.
    book = rows
    if chosen == NO_OWNER:
        book = [row for row in rows if not row["owner"]]
    elif chosen != EVERYONE:
        book = [row for row in rows if row["owner"] == chosen]
    shown = [row for row in book if query.lower() in row["account_name"].lower()]
    if (page and chosen_view == "act") or (not page and act_now):
        shown = [row for row in shown if row["attention"] == "Act now"]
    elif page and chosen_view == "needs":
        shown = [row for row in shown if monday.kind_of(row) in monday.NEEDED]
    if only_files:
        shown = [row for row in shown if row["account_id"] in from_files]
    # a stage pressed in the strip: only a stage that holds a company on this date, else nothing is pressed
    stage_on = stage if page and stage in {deck.stage_key(row["stage"]) for row in rows} else ""
    if stage_on:
        shown = [row for row in shown if deck.stage_key(row["stage"]) == stage_on]
    shown.sort(key=lambda row: (-(row["priority_score"] or 0), row["account_name"]))
    tones = account_tones(conn, review)
    scores = [row["priority_score"] or 0 for row in rows] or [0]
    low, high = min(0, *scores), max(scores) or 1
    counts = Counter(row["stage"] for row in rows)
    total = sum(counts.values()) or 1
    details = assessment_details(conn, review)
    fees = fees_on(conn, review, {row["account_id"]: (details.get(row["account_id"]) or {}).get("primary_opportunity_id") for row in shown})
    threshold = int(load_all()["stage_rules"]["stall_quiet_days"])

    # look B, the React page only: each line's heartbeat (deck.pulses), its step in a few words, and the stage it
    # moved from and to since the review date before (the companies the week map rings)
    pulse = deck.pulses(conn, [row["account_id"] for row in shown], review, details) if page else {}
    earlier = [day for day in dates if day < review]
    then = {row["account_id"]: row for row in pipeline_rows(conn, earlier[-1])} if page and earlier else {}

    def line(row: dict) -> dict:
        found = cells(row, tones.get(row["account_id"]), low, high, details.get(row["account_id"]), fees.get(row["account_id"]), threshold)
        if page:
            old = then.get(row["account_id"])
            found["pulse"] = pulse.get(row["account_id"], [])
            found["pulse_name"] = deck.pulse_name(found["pulse"])
            found["step_short"] = step_short_words(row, details.get(row["account_id"]), review)["step_short"]
            # the move's stages in full (for a screen reader and the tip) and short, as the strip names them, so the chip
            # fits under the name ("Interested → Discovery", not "Identified — interested → Discovery" over the stage)
            found["move"] = (
                {"from": old["label"], "to": row["label"], "from_short": short_stage(old["stage"]), "to_short": short_stage(row["stage"]), "said": f"Stage changed since {ui.long_date(earlier[-1])}: {old['label']} to {row['label']}"}
                if old is not None and old["stage"] != row["stage"]
                else None
            )
            # the accessible name of the line's Open (its visible word is labels.open), as on Today
            found["open_name"] = f"{monday.OPEN} {row['account_name']}"
        if named:
            found["cells"]["Account leader"] = row["owner"] or NO_OWNER
        if from_files:
            found["cells"]["From your files"] = from_files.get(row["account_id"], "")
        return found

    if everyone:
        title = f"{len(rows)} companies on {ui.long_date(review)}"
    elif covered:
        title = f"Your {len(rows) - len(covered)} companies and {name_list(theirs(rows, covered))} on {ui.long_date(review)}"
    else:
        title = f"Your {len(rows)} companies on {ui.long_date(review)}"
    out = base | {
        "title": title,
        "cover": covering_lines(user, review, rows),
        **cover_more(user, review, rows),
        "stages": [
            {
                "stage": stage, "label": stage_label(stage), "n": counts[stage], "inside": str(counts[stage]) if counts[stage] / total * 100 > 3 else "", "colour": ui.STAGE_COLORS[stage], "light": stage in ui.LIGHT_STAGES, "ink": ui.stage_ink(stage),
                "short": short_stage(stage), "stage_key": deck.stage_key(stage),
                # the strip's chevrons are buttons on the React page: pressed, the table shows that stage's companies
                "on": deck.stage_key(stage) == stage_on,
                "press": f"Show the {counts[stage]} {'company' if counts[stage] == 1 else 'companies'} at {stage_label(stage)}",
            }
            for stage in ui.STAGE_ORDER
            if counts.get(stage)
        ],
        # the stage pressed, in words over the table, and the way back to every stage
        "stage_filter": (
            {"words": f"{len(shown)} {'company' if len(shown) == 1 else 'companies'} at {stage_label(next(s for s in ui.STAGE_ORDER if deck.stage_key(s) == stage_on))}", "clear": "Show every stage", "key": stage_on}
            if stage_on
            else None
        ),
        "search": {"label": "Search companies", "placeholder": "Company name", "value": query},
        "act_now": {"label": "Act now only", "on": act_now},
        "files": {"label": "Only companies from your files", "on": only_files} if from_files else None,
        "owner": {"label": "Account leader", "options": owners, "chosen": chosen} if named else None,
        "columns": list(COLUMNS if page else DASHBOARD_COLUMNS) + (["Account leader"] if named else []) + (["From your files"] if from_files else []),
        "help": {**HELP, "Days quiet": HELP["Days quiet"].format(days=threshold)},
        "rows": [line(row) for row in shown],
        "shown": f"{len(shown)} shown, most attention points first." if shown else "",
        # a stage pressed and a view (or a search) that leave no company: say which, not "no match for this search"
        "none": "" if shown else NO_MATCH if query or not stage_on else f"No company at {stage_label(next(s for s in ui.STAGE_ORDER if deck.stage_key(s) == stage_on))} in this view.",
    }
    if page:
        if chosen == EVERYONE:
            whose_book = title
        elif chosen == NO_OWNER:
            whose_book = f"The {len(book)} companies with no owner named on {ui.long_date(review)}"
        else:
            whose_book = f"{chosen}'s {len(book)} companies on {ui.long_date(review)}"
        out["views"] = views(book, chosen_view)
        # the title's count as a figure, the date in a few words, and the words of the heartbeat line
        said = deck.words()
        out["figure"] = deck.figure("companies", len(book), said["companies_one"] if len(book) == 1 else said["companies"])
        out["review_short"] = day_short(review)
        out["pulse_labels"] = deck.pulse_words()
        out["map"] = week_map(conn, book, review, dates, f"{whose_book}: where each stands, and what it needs this week.", covered)
        # look B: each column's key, in the order of `columns`; the review date's arrows and a line's Open, Today's words
        out["column_keys"] = [COLUMN_KEYS.get(name, "") for name in out["columns"]]
        out["labels"] = {"before": monday.BEFORE, "after": monday.AFTER, "open": monday.OPEN}
    return out
