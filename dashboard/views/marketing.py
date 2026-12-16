"""Marketing, as plain data for the React page; the Streamlit page (app.py's _marketing) is drawn from the same
functions. The measures, the programs' budgets and verdicts, the credit rules' sentence and the companies a program
touched are the rules' own (marketing_measures, budget_recommendations, queries.program_touches): this only lays
them out, in order and in words. Nothing is counted here and no model is called.

The figures are associations, never a cause (AGENTS.md rule 4): the page says so once, at the top, and the
sentence is taken out of each program's own text so it is not said twelve times."""

from __future__ import annotations

import re

from calder_abm.config_loader import load_all
from calder_abm.text import COPY, stage_label
from dashboard import book, ui
from dashboard.queries import credit_notice, marketing, marketing_measures, program_touches
from dashboard.views import deck
from dashboard.views.words import day_short

PAGE = "Marketing"
# The one number a tile leads with, by the kind of measure; a measure that does not read alone has none.
MONEY = {"campaign_cost", "pipeline_value", "average_deal_size", "primary_deal_size", "cost_per_lead", "acquisition_cost"}
COUNTS = {"leads", "mqls", "sqls", "opportunities", "probable_left_out", "deals"}
WINDOWS = (30, 330)
WINDOWS_TITLE = "Companies that first reached a stage in the last 30 and 330 days"
PROGRAMS_TITLE = "Programs: budget, verdict and companies touched in the last 30 and 330 days"
PROGRAMS_HEAD = ["Program", "Budget", "Verdict", "30 days", "330 days", "Cost per lead"]
WINDOW_HELP = "Companies the program touched in the {days} days before the review date."
EVIDENCE_TITLE = "What each program is associated with"
TOUCHED_TITLE = "Which companies a program touched"
TOUCHED_PRESS = "Press a program to see the companies it touched."
TOUCHED_HEAD = ["Company", "Stage on this date", "First touch", "Last touch", "Touches"]
TOUCH_IS = "A touch is a recorded signal for this program that had arrived by the review date. A touch is not a sale."
# The periods a program's companies can be read for. "Since the launch" has no window.
PERIODS = [
    {"key": "30", "label": "Last 30 days", "days": 30},
    {"key": "330", "label": "Last 330 days", "days": 330},
    {"key": "launch", "label": "Since the launch", "days": None},
]
DEFAULT_PERIOD = "330"
PERIODS_LABEL = "When"


def money(value) -> str:
    return f"${int(value):,}"


def big(row: dict) -> str:
    """The one number a tile leads with, when the measure has one that reads alone."""
    value = row.get("value_num")
    if value is None:
        return ""
    if row["measure_key"] in MONEY:
        return money(value)
    if row["measure_key"] in COUNTS:
        return f"{int(value):,}"
    if row["measure_key"] == "cycle_days":
        return f"{int(value)} days"
    return ""


def tile(row: dict, strip_window: bool = False) -> dict:
    """A measure as a tile: its label, the number it leads with, the rules' sentence, Known / Inferred / Unknown,
    and the line that says what the number is not. In the 30-day and 330-day columns the label loses its window,
    which the column's heading says."""
    return {
        "key": row["measure_key"],
        "label": re.sub(r",\s*\d+ days$", "", row["label"]) if strip_window else row["label"],
        "big": big(row),
        "value": row["value_text"],
        "kind": row["kind"],
        "detail": row.get("detail") or "",
        # Known, Inferred or Unknown as a key (look B draws its mark by it; the word stays beside it)
        "kind_key": deck.label_kind(row["kind"]),
    }


def firm_tiles(measures: list[dict]) -> list[dict]:
    return [tile(row) for row in measures if row["scope"] == "firm" and row["window_days"] is None]


def window_tiles(measures: list[dict], days: int) -> list[dict]:
    return [tile(row, strip_window=True) for row in measures if row["scope"] == "firm" and row["window_days"] == days]


def signed_words() -> dict:
    """The words of a program's cost per signed company (config/marketing_measures.yaml, program_cost_per_signed):
    its column's name and the line that says what it is not."""
    return load_all()["marketing_measures"]["program_cost_per_signed"]


def cost_cell(row: dict | None) -> str:
    """A program's cost figure as the table shows it: the dollars, or the measure's own words when there is no number."""
    if not row:
        return ""
    return money(row["value_num"]) if row.get("value_num") is not None else row["value_text"]


def program_head() -> list[dict]:
    """The program table's columns, each with the line said when it is pointed at."""
    signed = signed_words()
    helps = {signed["label"]: signed["detail"]}
    names = [*PROGRAMS_HEAD, signed["label"]]
    return [{"name": name, "help": WINDOW_HELP.format(days=name.split()[0]) if name.endswith(" days") else helps.get(name, "")} for name in names]


def program_rows(measures: list[dict], programs: list[dict]) -> list[dict]:
    """One row a program, the largest budget first: its budget, its verdict, the companies it touched in the last 30
    and 330 days (the measures' own counts), its cost per lead and its cost per signed company (the measures' own
    figures, or their words when there are too few)."""
    rows = []
    for program in sorted(programs, key=lambda p: (-(p["spend"] or 0), p["program_name"])):
        owned = [row for row in measures if row["scope"] == program["program_id"]]
        by_window = {row["window_days"]: int(row["value_num"] or 0) for row in owned if row["measure_key"] == "companies_touched"}
        cost = next((row for row in owned if row["measure_key"] == "cost_per_lead" and row["window_days"] is None), None)
        signed = next((row for row in owned if row["measure_key"] == "cost_per_signed" and row["window_days"] is None), None)
        rows.append(
            {
                "id": program["program_id"],
                "name": program["program_name"],
                "budget": money(program["spend"] or 0),
                "verdict": program["verdict"],
                "verdict_kind": deck.verdict_kind(program["verdict"]),
                "d30": by_window.get(30),
                "d330": by_window.get(330),
                "cost": cost_cell(cost),
                "signed": cost_cell(signed),
            }
        )
    return rows


def evidence(programs: list[dict]) -> list[dict]:
    """What each program is associated with, in the programs' own order (by name): the rules' sentence, without the
    association sentence the page says once at the top."""
    return [
        {
            "id": program["program_id"],
            "name": program["program_name"],
            "budget": money(program["spend"] or 0),
            "level": program["evidence_level"],
            "verdict": program["verdict"],
            "verdict_kind": deck.verdict_kind(program["verdict"]),
            "text": program["text"].replace(COPY["association"], "").replace("  ", " ").strip(),
        }
        for program in programs
    ]


def scope_line(conn) -> str:
    """Whose companies the page counts: the whole target list, said once under the page's name. An account leader's
    pages show their own companies only (30 for Daniel), so "120 leads" here read as a mistake without it (the owner,
    November 30, 2026)."""
    from calder_abm.config_loader import load_all

    n, leaders = conn.execute("SELECT COUNT(*), COUNT(DISTINCT NULLIF(TRIM(owner), '')) FROM accounts WHERE on_target_list = 1").fetchone()
    return load_all()["today"]["deck"]["practice_scope"].format(n=n, leaders=leaders)


def page(conn, dates: list[str], review: str, info: dict | None = None) -> dict:
    """Everything the Marketing page shows on one review date, in the order it shows it."""
    measures = marketing_measures(conn, review)
    programs = marketing(conn, review)
    out: dict = {
        "title": f"Marketing on {ui.long_date(review)}",
        "review": review,
        "dates": [{"review": day, "words": ui.long_date(day)} for day in dates],
        "date_label": "Review date",
        "review_short": day_short(review),
        "moved": book.moved_line(info or {}),
        "association": COPY["association"],
        "scope": scope_line(conn),
        "measures": None,
        "no_measures": "" if measures else "No marketing measures for this date.",
        "programs": None,
        "no_programs": "" if programs else "No marketing comparison for this date.",
    }
    if measures:
        out["measures"] = {
            "tiles": firm_tiles(measures),
            "note": COPY["measures_unweighted"] + " " + COPY["measures_illustration"],
            "windows_title": WINDOWS_TITLE,
            "windows": [
                {"days": days, "title": f"{days} days", "tiles": window_tiles(measures, days), "empty": f"No {days}-day counts for this date."}
                for days in WINDOWS
            ],
            "windows_note": COPY["measures_windows"],
        }
    if programs:
        out["programs"] = {
            "title": PROGRAMS_TITLE,
            "head": program_head(),
            "rows": program_rows(measures, programs),
            "evidence_title": EVIDENCE_TITLE,
            "evidence": evidence(programs),
            "credit": ui.plain(credit_notice(conn, review)),
            "touched_title": TOUCHED_TITLE,
            "touched_press": TOUCHED_PRESS,
            "choices": [{"id": program["program_id"], "name": program["program_name"]} for program in sorted(programs, key=lambda p: p["program_name"])],
        }
    return out


def touched_period(conn, program: dict, review: str, key: str) -> dict:
    """The companies one program touched in one period: a recorded signal for the program that had happened and had
    arrived by the review date (queries.program_touches, the test the measures count by), the latest touch first."""
    chosen = next((item for item in PERIODS if item["key"] == key), None) or next(item for item in PERIODS if item["key"] == DEFAULT_PERIOD)
    found = program_touches(conn, program["program_id"], review, chosen["days"])
    rows = [
        {
            "name": row["account_name"],
            "stage": stage_label(row["stage"]) if row["stage"] else "",
            "stage_key": deck.stage_key(row["stage"]),
            "first": ui.short_date(row["first_touch"]),
            "last": ui.short_date(row["last_touch"]),
            "touches": row["touches"],
        }
        for row in found
    ]
    count = len(rows)
    return {
        "key": chosen["key"],
        "label": chosen["label"],
        "rows": rows,
        "empty": "" if rows else f"{program['program_name']} touched no company in this period.",
        "said": f"{count} {'company' if count == 1 else 'companies'}. {TOUCH_IS}",
    }


def touched(conn, review: str, program_id: str) -> dict | None:
    """The box a chosen program opens: the companies it touched in each period, the last 330 days shown first."""
    program = next((item for item in marketing(conn, review) if item["program_id"] == program_id), None)
    if program is None:
        return None
    return {
        "title": program["program_name"],
        "head": TOUCHED_HEAD,
        "periods_label": PERIODS_LABEL,
        "period": DEFAULT_PERIOD,
        "periods": [touched_period(conn, program, review, item["key"]) for item in PERIODS],
    }
