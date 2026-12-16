"""Overview, as plain data: where the whole practice stands on one review date, for management. The React page and
the Streamlit page (app.py, _overview) both draw it from here, so every count, order and word is decided once.

It repeats what the rules wrote: the stage and the attention of each company (Pipeline), the firm's measures and the
programs' verdicts (Marketing), the sentences of the executive summary. It counts companies and nothing else, it
forecasts nothing (AGENTS.md rule 1), and the programs carry the sentence that they are associations, once (rule 4).
Tone is a reading of words, not evidence (rule 14). The only thing worked out here besides the counts is how long
each bar is drawn. No model is called."""

from __future__ import annotations

from collections import Counter

from calder_abm.config_loader import load_all
from calder_abm.text import COPY, stage_label
from dashboard import access, book, ui
from dashboard.queries import account_tones, marketing, marketing_measures, pipeline_rows, stage_counts_by_review, summary
from dashboard.views import deck
from dashboard.views.monday import OPEN_STAGES
from dashboard.views.pipeline import NO_OWNER, short_stage
from dashboard.views.words import day_short, review_label

TITLE = "Overview"
NO_COMPANIES = "No companies on this review date."
NOTHING_EARLIER = "This is the first review date, so there is no earlier one to compare with."
# A stage's number is written inside its part of the bar when the part is at least this share of the longest bar,
# so the number fits on a phone too. Every number is also in the table under the bars.
INSIDE_SHARE = 0.07
# The executive summary's sentences that this page already says in its own place, or that belong to another page:
# the goal and the stage and attention counts (above), each program's verdict (the table, with its sentence once),
# the credit rules (Marketing) and the data-quality and notes-reader lines (Open data).
SAID_ELSEWHERE = {"goal", "counts_note", "notes", "quality", "credit", "stage_counts", "attention"}
LEADERS_NOTE = (
    "To see one leader's companies, open Pipeline and choose the account leader. "
    "Tone cooling counts companies whose newest message reads less positive than the ones before; it is a reading of words, not evidence."
)
MARKETING_NOTE = " The evidence behind each verdict is on the Marketing page."


def goal_line() -> str:
    """The goal on file, without the sentence the page's foot already says (counts of what happened; frame.ALWAYS)."""
    return COPY["goal"].split(" The figures on this page")[0]


def _change(n: int) -> str:
    return f"{n:+d}" if n else "0"


def _width(n: int, most: int) -> float:
    """How long a bar is drawn, as a share of the longest in its group (0 to 100)."""
    return round(100 * n / most, 1) if most else 0.0


def tiles(conn, rows: list[dict], review: str) -> list[dict]:
    """The four numbers at the top, each with its help line. A measure the rules did not record on this date (the
    median pursuit before any company signed) is left out, as on the dashboard."""
    goal = load_all()["scenario"]["goal"]
    said = {item["label"]: item["text"] for item in load_all()["action_playbook"]["attention_order"]}
    act_line = said.get("Act now", "")
    measures = {m["measure_key"]: m for m in marketing_measures(conn, review) if m["scope"] == "firm" and m["window_days"] is None}
    out = [
        {
            "key": "signed",
            "label": "Signed companies",
            "value": str(sum(1 for row in rows if row["stage"] == "Signed Agreement")),
            "help": f"Companies at Signed on this date. The goal was {goal['signed_engagements']} signed engagements by {ui.long_date(goal['by_date'])}.",
        },
        {
            "key": "act_now",
            "label": "Act now",
            "value": str(sum(1 for row in rows if row["attention"] == "Act now")),
            "help": f"Companies where {act_line[:1].lower()}{act_line[1:]}" if act_line else "",
        },
    ]
    if "pipeline_value" in measures:
        found = measures["pipeline_value"]
        out.append({"key": "pipeline_value", "label": "Recorded fees on open pursuits", "value": f"${int(found['value_num'] or 0):,}", "help": found["detail"] or ""})
    if "cycle_days" in measures and measures["cycle_days"]["value_num"]:
        found = measures["cycle_days"]
        out.append({"key": "cycle_days", "label": "Median pursuit, signed companies", "value": f"{int(found['value_num'])} days", "help": found["value_text"] or ""})
    # look B: each number as a figure with a short label under it. figure: the value without its unit ("412" of
    # "412 days"); short: the label in a word or two; kind: the need's key where the number counts one (Act now)
    short = deck.words()["overview"]
    for item in out:
        item["figure"] = item["value"].removesuffix(" days")
        item["short"] = short[item["key"]]
        item["kind"] = "act" if item["key"] == "act_now" else ""
    return out


def stage_rows(conn, dates: list[str]) -> dict:
    """The companies at each stage on each review date: one bar for each date, one part for each stage, and the same
    numbers as a table under the bars, where each stage's colour has its word beside it."""
    counted: dict[str, Counter] = {}
    for row in stage_counts_by_review(conn):
        counted.setdefault(row["review_date"], Counter())[row["stage"]] += row["n"]
    days = [day for day in dates if day in counted]
    last = dates[-1] if dates else ""
    longest = max((sum(counted[day].values()) for day in days), default=0)
    shown = [stage for stage in ui.STAGE_ORDER if any(counted[day].get(stage) for day in days)]
    most_cell = max((counted[day].get(stage, 0) for day in days for stage in shown), default=0)
    bars = []
    for day in days:
        total = sum(counted[day].values())
        label = review_label(day, last)
        parts = [
            {
                "stage": stage,
                "label": stage_label(stage),
                "n": counted[day][stage],
                "colour": ui.STAGE_COLORS[stage],
                "light": stage in ui.LIGHT_STAGES,
                "ink": ui.stage_ink(stage),
                "inside": str(counted[day][stage]) if longest and counted[day][stage] / longest >= INSIDE_SHARE else "",
                "said": f"{stage_label(stage)}: {counted[day][stage]}",
                "stage_key": deck.stage_key(stage),
                "short": short_stage(stage),
            }
            for stage in ui.STAGE_ORDER
            if counted[day].get(stage)
        ]
        bars.append(
            {
                "review": day,
                "label": label,
                "total": total,
                "total_words": f"{total} {'company' if total == 1 else 'companies'}",
                "review_short": day_short(day),
                "width": _width(total, longest),
                "parts": parts,
                "said": f"{label}: " + ", ".join(f"{part['label']} {part['n']}" for part in parts) + f". {total} {'company' if total == 1 else 'companies'} in all.",
            }
        )
    return {
        "title": "Companies at each stage on each review date",
        "bars": bars,
        "table": {
            "head": ["Stage", *[ui.short_date(day) for day in days]],
            # heights: each count as a bar inside the table, of the largest count in it (0 to 100)
            "rows": [
                {
                    "stage": stage, "label": stage_label(stage), "colour": ui.STAGE_COLORS[stage], "counts": [counted[day].get(stage, 0) for day in days],
                    "heights": [round(100 * counted[day].get(stage, 0) / most_cell) if most_cell else 0 for day in days],
                    "stage_key": deck.stage_key(stage), "short": short_stage(stage),
                }
                for stage in shown
            ],
            "total": {"label": "All companies", "counts": [sum(counted[day].values()) for day in days]},
        },
    }


def then_and_now(conn, dates: list[str], review: str, rows: list[dict]) -> dict:
    """The stages on this date beside an earlier one, for every earlier date the person may choose; the first is
    chosen until they choose another. Only the stages with a company on either date are listed. A later date is not
    offered: its change would read backwards in time. The first review date has nothing to compare with."""
    others = [day for day in dates if day < review]
    last = dates[-1] if dates else ""
    now = Counter(row["stage"] for row in rows)
    tables = []
    for earlier in others:
        before = Counter(row["stage"] for row in pipeline_rows(conn, earlier))
        stages = [stage for stage in ui.STAGE_ORDER if before.get(stage) or now.get(stage)]
        most = max([before.get(stage, 0) for stage in stages] + [now.get(stage, 0) for stage in stages], default=0)
        tables.append(
            {
                "earlier": earlier,
                "head": ["Stage", ui.short_date(earlier), ui.short_date(review), "Change"],
                "rows": [
                    {
                        "stage": stage,
                        "label": stage_label(stage),
                        "colour": ui.STAGE_COLORS[stage],
                        "then": before.get(stage, 0),
                        "now": now.get(stage, 0),
                        "change": _change(now.get(stage, 0) - before.get(stage, 0)),
                        "then_width": _width(before.get(stage, 0), most),
                        "now_width": _width(now.get(stage, 0), most),
                        "stage_key": deck.stage_key(stage),
                        "short": short_stage(stage),
                        # which way the count went, for its glyph: the sign of "change"
                        "change_kind": "up" if now.get(stage, 0) > before.get(stage, 0) else "down" if now.get(stage, 0) < before.get(stage, 0) else "same",
                    }
                    for stage in stages
                ],
            }
        )
    return {
        "title": "Then and now",
        "choose": "Compare with",
        "chosen": others[0] if others else "",
        "options": [{"review": day, "label": review_label(day, last)} for day in others],
        "tables": tables,
        "none": "" if others else NOTHING_EARLIER,
    }


def attention(rows: list[dict]) -> dict:
    """How many companies each attention label has on this date, in the playbook's order, with its sentence."""
    said = {item["label"]: item["text"] for item in load_all()["action_playbook"]["attention_order"]}
    counted = Counter(row["attention"] for row in rows)
    most = max((counted.get(key, 0) for key in ui.ATTENTION_ORDER), default=0)
    return {
        "title": "What each company needs now",
        # kind: the key of Today's heading the label stands under, where the label alone decides it (Act now is act,
        # Push is push, Find out is find); every other label is "rest". The page colours by it; the word stays the rules'.
        "rows": [{"label": key, "n": counted.get(key, 0), "width": _width(counted.get(key, 0), most), "line": said.get(key, ""), "kind": deck.attention_kind(key)} for key in ui.ATTENTION_ORDER],
    }


def leaders(conn, rows: list[dict], review: str, user: dict) -> dict:
    """Each account leader's companies on this date, counted; the companies with no owner last. Tone cooling is a
    column only where the tone of the messages was read for this list."""
    tones = account_tones(conn, review)
    by_owner: dict[str, list[dict]] = {}
    for row in rows:
        by_owner.setdefault(row["owner"] or NO_OWNER, []).append(row)
    head = ["Account leader", "Companies", "Act now", *(["Tone cooling"] if tones else []), "Open pursuits", "Signed"]
    lines = []
    for owner, items in sorted(by_owner.items(), key=lambda pair: (pair[0] == NO_OWNER, pair[0])):
        cells = {
            "Account leader": owner,
            "Companies": len(items),
            "Act now": sum(1 for row in items if row["attention"] == "Act now"),
            "Tone cooling": sum(1 for row in items if (tones.get(row["account_id"]) or {}).get("direction") == "Cooling"),
            "Open pursuits": sum(1 for row in items if row["stage"] in OPEN_STAGES),
            "Signed": sum(1 for row in items if row["stage"] == "Signed Agreement"),
        }
        lines.append({"owner": owner, "cells": [cells[name] for name in head], "href": handover_href(owner, review, user)})
    # head_keys: a key for each column, in the head's order, so the page styles a column without reading its word
    keys = {"Account leader": "leader", "Companies": "companies", "Act now": "act", "Tone cooling": "tone_cooling", "Open pursuits": "open", "Signed": "signed"}
    return {"title": "Account leaders", "head": head, "head_keys": [keys[name] for name in head], "rows": lines, "note": LEADERS_NOTE, "pipeline": "Pipeline" in access.pages(user)}


def handover_href(owner: str, review: str, user: dict) -> str | None:
    """The address of a leader's handover page (How they work, then each open company), for management only: the
    account leader whose name the owner is in config/roles.yaml. None for "No owner named", for a name that is no
    account leader's, and for anyone who is not management."""
    if access.scope(user) != "all" or owner == NO_OWNER:
        return None
    leader = next((item for item in access.users() if access.scope(item) == "own" and (item.get("name") or "").strip().lower() == owner.strip().lower()), None)
    return f"/handover/{leader['id']}?review={review}" if leader else None


def programs(conn, review: str, user: dict) -> dict:
    """The marketing programs with their budgets and verdicts, the largest budget first, and the sentence that the
    figures are associations, said once."""
    found = sorted(marketing(conn, review), key=lambda item: (-(item["spend"] or 0), item["program_name"]))
    return {
        "title": "Marketing programs: the verdicts",
        "head": ["Program", "Budget", "Verdict"],
        "rows": [{"id": item["program_id"], "name": item["program_name"], "budget": f"${int(item['spend'] or 0):,}", "verdict": item["verdict"], "verdict_kind": deck.verdict_kind(item["verdict"])} for item in found],
        "note": COPY["association"] + (MARKETING_NOTE if "Marketing" in access.pages(user) else ""),
    }


def words(conn, review: str) -> dict:
    """The executive summary's sentences this page does not already say, without their codes, folded at the foot."""
    lines = []
    for item in summary(conn, review):
        key = item.get("item_key") or ""
        if key in SAID_ELSEWHERE or key.startswith("budget-"):
            continue
        lines.append(ui.plain(item["text"]))
    return {"title": "The summary in words", "lines": lines}


def page(conn, dates: list[str], review: str, user: dict, info: dict | None = None) -> dict:
    last = dates[-1] if dates else review
    today = (info or {}).get("today") or {}
    out: dict = {
        "title": TITLE,
        "review": review,
        "dates": [{"review": day, "words": ui.long_date(day), "label": review_label(day, last)} for day in dates],
        "date_label": "Review date",
        "heading": f"Where the practice stands on {ui.long_date(review)}",
        "goal": goal_line(),
        # today follows the data (rule 24): the same sentence as the other pages, on a date later than the demonstration
        "moved": book.moved_line(info or {}) if today.get("moved") and review > today.get("demo_last", review) else "",
    }
    rows = pipeline_rows(conn, review)
    if not rows:
        return out | {"empty": NO_COMPANIES}
    said = deck.words()
    return out | {
        "companies": len(rows),
        # the count as a figure with its word, and the date in a few words
        "figure": deck.figure("companies", len(rows), said["companies_one"] if len(rows) == 1 else said["companies"]),
        "review_short": day_short(review),
        "tiles": tiles(conn, rows, review),
        "stages": stage_rows(conn, dates),
        "then_now": then_and_now(conn, dates, review, rows),
        "attention": attention(rows),
        "leaders": leaders(conn, rows, review, user),
        "programs": programs(conn, review, user),
        "words": words(conn, review),
    }
