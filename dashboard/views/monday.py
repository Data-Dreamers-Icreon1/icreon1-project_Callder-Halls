"""Today as plain data: one person's companies in the order to work on them, grouped by what each needs this
week, what changed since the review date before, and what can wait.

The Streamlit page (app.py, _monday) is drawn from sort_out(), tiles(), moved_text(), cooling_line() and hold();
the React page gets page() as JSON from the service (server/). So the two show the same companies in the same
groups and order, in the same words (tests/test_views_monday.py holds them side by side).

Nothing is decided here that the rules did not write: the groups are the rules' attention labels, the order inside
a group is the rules' attention points and then the name, and every sentence repeats a rule's own words (AGENTS.md
rule 13). Read-only: this module never writes.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from calder_abm.config_loader import Settings, load_all
from calder_abm.text import stage_label
from dashboard import access, ui
from dashboard.views import deck
from dashboard.queries import (
    account_tones,
    assessment_details,
    day_by_day,
    new_records,
    pipeline_rows,
    reviews,
)
from dashboard.views.words import (
    FILE_WORD_ONE,
    FILE_WORDS,
    RECORD_WORDS,
    a_or_an,
    confidence_words,
    cover_more,
    covering_lines,
    day_short,
    long_dates,
    name_list,
    owner_chip,
    plural,
    short_date,
    step_short_words,
    theirs,
    trend_words,
    whose,
    with_owner,
)

NEEDS_YOU = ("Act now", "Push", "Find out")
OPEN_STAGES = {"Qualified Lead", "Active Conversation", "Proposal / RFP", "Verbal Commitment", "Stalled"}
KINDS = ("act", "push", "find", "last_call", "rest")
NEEDED = ("act", "push", "find", "last_call")
GREY = "#6b7482"
NONE_OF_YOURS = "No company on the list names you as its owner on this date."
NONE_AT_ALL = "No companies on this review date."


def words() -> dict:
    """The one-word headings, the line under each and each one's colour, from config/today.yaml and the playbook:
    for Act, Push and Verify the line is the playbook's own sentence for that attention label."""
    cfg = load_all()
    conf = cfg["today"].get("my_monday") or {}
    said = Settings({item["label"]: item["text"] for item in cfg["action_playbook"]["attention_order"]})
    said.file, said.at = "action_playbook", ("attention_order",)  # a label Today needs that is not there is named with its file
    colours = {key: value if re.fullmatch(r"#[0-9a-fA-F]{6}", str(value or "")) else GREY for key, value in (conf.get("colours") or {}).items()}
    _ = [conf["headings"][key] for key in (*KINDS, "changed")]  # every heading the page draws: a missing one is named with its file
    return {
        "headings": conf["headings"],  # as read (not a copy): a heading missing from the file is named with its file
        "lines": {"act": said["Act now"], "push": said["Push"], "find": said["Find out"], "last_call": conf["last_call_line"]},
        "colours": {key: colours.get(key, GREY) for key in conf["headings"]},
    }


def by_points(rows: list[dict]) -> list[dict]:
    """Most attention points first, then by name: the rules' own order."""
    return sorted(rows, key=lambda row: (-(row["priority_score"] or 0), row["account_name"]))


def kind_of(row: dict) -> str:
    """Which of Today's headings a company is under: its attention label for Act, Push and Verify; Revive for a stalled
    company that needs none of those; Hold for every other. sort_out groups by it, and every page that says what a
    company needs (a company's page, Pipeline, Find a company, the handover page) says it with the same word."""
    attention = row.get("attention")
    if attention == "Act now":
        return "act"
    if attention == "Push":
        return "push"
    if attention == "Find out":
        return "find"
    if row.get("stage") == "Stalled":
        return "last_call"
    return "rest"


def need(row: dict, said: dict | None = None) -> dict:
    """What a company needs this week, as Today says it: {"kind": "find", "word": "Verify"}."""
    kind = kind_of(row)
    return {"kind": kind, "word": (said or words())["headings"][kind]}


@dataclass
class Sorted:
    """One person's companies on one review date, sorted out the way Today shows them."""

    rows: list[dict]  # every company of theirs, in the list's own order
    groups: dict[str, list[dict]]  # act, push, find, last_call: most points first; rest: in the list's own order
    before: str | None  # the review date before this one, if there is one
    moved: list[tuple[dict, dict]]  # (now, then) for each company whose stage is different now: most points first
    fresh: list[dict]  # companies of theirs that were not on the list on the date before
    owners: dict[str, str] = field(default_factory=dict)  # {account_id: owner} for each company seen through a cover

    @property
    def needed(self) -> list[dict]:
        return [row for key in NEEDED for row in self.groups[key]]


def sort_out(conn, dates: list[str], review: str, user: dict) -> Sorted:
    """Which of the person's companies need them this week, under which heading, and what changed. While the person
    covers for a leader on this review date, that leader's companies are among them (dashboard/access.py)."""
    rows = access.visible(user, pipeline_rows(conn, review), review)
    groups = {key: by_points([row for row in rows if kind_of(row) == key]) for key in NEEDED}
    needed_ids = {row["account_id"] for key in NEEDED for row in groups[key]}
    groups["rest"] = [row for row in rows if row["account_id"] not in needed_ids]
    earlier = [day for day in dates if day < review]
    before = earlier[-1] if earlier else None
    then = {row["account_id"]: row for row in pipeline_rows(conn, before)} if before else {}
    moved = [(row, then[row["account_id"]]) for row in rows if row["account_id"] in then and then[row["account_id"]]["stage"] != row["stage"]]
    moved.sort(key=lambda pair: (-(pair[0]["priority_score"] or 0), pair[0]["account_name"]))
    fresh = [row for row in rows if before and row["account_id"] not in then]
    return Sorted(rows=rows, groups=groups, before=before, moved=moved, fresh=fresh, owners=whose(user, rows, review))


def briefing(review: str, found: Sorted) -> str:
    """The sentence under the greeting: the date, how many companies are the person's, and how many need them. While
    they cover for a leader, it says how many are that leader's."""
    rows, owners = found.rows, found.owners
    if owners:
        own = len(rows) - len(owners)
        yours = f"{plural(own, 'company is', 'companies are')} yours. You also have {name_list(theirs(rows, owners))}."
    else:
        yours = f"{len(rows)} companies are yours."
    return f"Your briefing as of {ui.long_date(review)}. {yours} {len(found.needed)} need you this week."


def both_line(pursuits: int, both: int, needed: int | None = None) -> str:
    """How many of the open pursuits also need the person this week: a count of the two tiles' companies.
    needed: the first tile's count. When every open pursuit needs the person and other companies do too, the
    sentence says how many others, so "Need you this week 13" beside "All 10 need you this week" is not read as two
    counts that disagree (Daniel's week, November 28, 2026, finding 25)."""
    if not pursuits:
        return ""
    others = max((needed or 0) - both, 0)
    also = f" So {'does' if others == 1 else 'do'} {others} other {'company' if others == 1 else 'companies'}." if others else ""
    if pursuits == 1:
        return "It needs you this week." + also if both else "It does not need you this week."
    if both == pursuits:
        return f"All {pursuits} need you this week." + also
    if not both:
        return "None of them needs you this week."
    return f"{both} of them {'needs' if both == 1 else 'need'} you this week."


def tiles(found: Sorted, said: dict | None = None) -> list[dict]:
    """The four counts at the top: label, number, and the line under the number. The first two count different
    things and each shows what it is made of: what the person does this week (the headings' words, in their colours)
    and where the open pursuits stand (their stages), with how many of those need the person this week."""
    said = said or words()
    head, colour = said["headings"], said["colours"]
    rows, before = found.rows, found.before
    needed = {row["account_id"] for row in found.needed}
    pursuits = [row for row in rows if row["stage"] in OPEN_STAGES]
    stages = Counter(row["stage"] for row in pursuits)
    return [
        {
            "label": "Need you this week",
            "value": len(found.needed),
            "line": f"of the {len(rows)} companies you look after" if found.owners else f"of your {len(rows)} companies",
            "parts": [{"text": f"{len(found.groups[key])} to {head[key].lower()}", "colour": colour[key]} for key in NEEDED if found.groups[key]],
        },
        {
            "label": "Open pursuits",
            "value": len(pursuits),
            "line": "Qualified to Verbal win, and Stalled",
            "stages": [{"text": stage_label(stage), "n": stages[stage], "dot": ui.STAGE_COLORS[stage]} for stage in ui.STAGE_ORDER if stages.get(stage)],
            "both": both_line(len(pursuits), sum(1 for row in pursuits if row["account_id"] in needed), len(needed)),
        },
        {
            "label": f"Changed since {ui.long_date(before)}" if before else "Changed",
            "value": len(found.moved) if before else "–",
            "line": "Stage is different now" if before else "This is the first review date",
        },
        {"label": "Signed", "value": sum(1 for row in rows if row["stage"] == "Signed Agreement"), "line": "Nothing to chase"},
    ]


def moved_text(row: dict, old: dict) -> str:
    """What the page says about a company whose stage is different now, after the company's name."""
    if row["stage"] == "Stalled":
        return f"went quiet: it was {old['label']} and is now Stalled."
    if row["stage"] == "Lost":
        return f"was lost. It was {old['label']}."
    if row["stage"] == "Signed Agreement":
        return f"signed. It was {old['label']}."
    return f"moved from {old['label']} to {row['label']}."


FRESH = "is new on your list."
FRESH_NEWS = "New on your list"


def news_line(text: str) -> str:
    """What changed, said on the company's own row: moved_text's words as a line of their own ("Moved from Proposal to
    Verbal win"), without the full stop."""
    if text == FRESH:
        return FRESH_NEWS
    text = text.strip().rstrip(".")
    return text[:1].upper() + text[1:]


def cooling_line(conn, review: str, rows: list[dict]) -> str:
    """The one line about tone under what changed: a reading of the words, never evidence (AGENTS.md rule 14)."""
    tones = account_tones(conn, review)
    cooling = [row["account_name"] for row in rows if (tones.get(row["account_id"]) or {}).get("direction") == "Cooling"]
    return f"The tone of recent messages is cooling at {name_list(cooling)}. That is a reading of the words, not evidence." if cooling else ""


def hold(rows: list[dict], owners: dict[str, str] | None = None) -> list[dict]:
    """The companies that need nothing this week, under the step the rules chose for each: the steps in the order
    of their companies' attention points, and the companies in that order too. owners: whose company each one seen
    through a cover is, said after its name."""
    owners = owners or {}
    steps: dict[str, list[dict]] = {}
    for row in by_points(rows):
        steps.setdefault(row["title"] or "No step chosen", []).append({"id": row["account_id"], "name": with_owner(row["account_name"], owners.get(row["account_id"], ""))})
    return [{"step": step, "companies": companies} for step, companies in steps.items()]


def _short_stage(stage: str) -> str:
    from dashboard.views.pipeline import short_stage

    return short_stage(stage)


def hold_summary(heading: str, count: int) -> str:
    return f"{heading}: {count} {'company needs' if count == 1 else 'companies need'} nothing this week"


DAYS_TITLE = "What changed, day by day"


# A record's kind on the day-by-day card, for its icon (the build specification after November 28: the owner's
# "pictures instead of sentences"), and its few words. A verbal yes wins over the file it came in.
RECORD_KINDS = {"crm_activities.csv": "meeting", "notes.csv": "note", "client_replies.csv": "message", "proposals.csv": "proposal"}
RECORD_SHORT = {"message": "Message", "note": "Note", "proposal": "Proposal step", "meeting": "Meeting or call"}
DAY_SHORT = "new records"


def record_kind(item: dict) -> str:
    """meeting, verbal_yes, note, message, proposal, or record for any other kind of file."""
    if "verbal_yes" in (item.get("types") or []):
        return "verbal_yes"
    if "proposal_sent" in (item.get("types") or []):
        return "proposal"
    return RECORD_KINDS.get(item.get("kind") or "", "record")


def record_icon(item: dict) -> str:
    """The drawing for a record of the day-by-day card (views/icons.py), by its kind."""
    from dashboard.views import icons

    return icons.record(record_kind(item))


def record_short(item: dict) -> str:
    """A record in a few words: the signal model's own label of what the rules read in it ("Verbal yes", "Discovery
    meeting"), or what it is when they read nothing ("Message", "Note")."""
    model = load_all()["signal_by_id"]
    types = list(item.get("types") or [])
    chosen = "verbal_yes" if "verbal_yes" in types else types[0] if types else ""
    label = str((model.get(chosen) or {}).get("label") or "")
    return label or RECORD_SHORT.get(record_kind(item)) or FILE_WORD_ONE.get(item.get("kind") or "", "record").capitalize()


def day_line(item: dict, owner: str = "") -> dict:
    """One record on the day-by-day card: the company, what the rules read in it, when it is dated if that is not the
    day it arrived, and the row it came from, as it is in the file."""
    said = " ".join(dict.fromkeys(long_dates(text) for text in item["said"]))
    if not said:
        said = RECORD_WORDS.get(item["kind"]) or f"{a_or_an(FILE_WORD_ONE.get(item['kind'], 'record')).capitalize()} is on file."
        if item["person"]:
            said = said.rstrip(".") + f", from {item['person']}{', ' + item['role'] if item['role'] else ''}."
    when = f" It is dated {ui.long_date(item['happened'])}." if item["happened"] != item["arrived"] and ui.long_date(item["happened"]) not in said else ""
    row = f", row {item['row']}" if item["row"] else ""
    ref = f" ({item['reference']})" if item["reference"] else ""
    return {
        "id": item["account_id"],
        "company": with_owner(item["account_name"], owner),
        "said": said + when,
        "source": f"{item['file']}{row}{ref}",
        "fields": [[str(name), str(value)] for name, value in item["fields"].items()],
        # the same record in a few words, for a page that draws an icon and a short line (the full sentence is "said")
        "date_short": short_date(item["happened"], item["arrived"]),
        "kind": record_kind(item),
        "icon": record_icon(item),
        "short": record_short(item),
        "role": item.get("role") or "",
        # who the record names, beside their role ("Elena Voss", "CFO"); "" when it names no one
        "person": item.get("person") or "",
    }


WHERE_LEAD = "Where this comes from."


def _told_apart(lines: list[dict], records: list[dict]) -> list[dict]:
    """Two records about one company that the rules read in the same words (a deal update and a note saying the same
    thing) would be two lines word for word alike. Each then says which kind of record it is, after its own sentence,
    which is kept as it is (found November 26, 2026: "A verbal yes was recorded" twice in step 5 of the demo)."""
    seen: dict[tuple[str, str], int] = {}
    for line in lines:
        seen[(line["id"], line["said"])] = seen.get((line["id"], line["said"]), 0) + 1
    out = []
    for line, item in zip(lines, records):
        if seen[(line["id"], line["said"])] > 1:
            kind = FILE_WORD_ONE.get(item["kind"], "record")
            line = {**line, "said": f"{line['said']} From {a_or_an(kind)}."}
        out.append(line)
    return out


def days(conn, rows: list[dict], review: str, owners: dict[str, str] | None = None) -> dict:
    """What changed, day by day: the records that arrived about these companies, newest day first, each in the
    sentence the rules already wrote for it. Ordered by the day and then the company's name, never by importance
    (AGENTS.md rule 25). Nothing is judged and no model is called."""
    conf = load_all()["today"].get("day_by_day") or {}
    look_back = int(conf.get("look_back_days") or 30)
    cap = int(conf.get("max_lines_per_day") or 12)
    found = day_by_day(conn, [row["account_id"] for row in rows], review, look_back, int(conf.get("days_shown") or 7))
    if not found:
        return {"title": DAYS_TITLE, "title_short": deck.words()["new_records_title"], "note": "", "empty": f"No record about your companies arrived in the {look_back} days before {ui.long_date(review)}.", "days": []}
    out = []
    for index, day in enumerate(found):
        records = day["records"]
        companies = len({item["account_id"] for item in records})
        more = len(records) - cap
        out.append(
            {
                "day": day["day"],
                "head": f"{'Today, ' if day['day'] == review else ''}{ui.long_date(day['day'])}",
                "count": f"{plural(len(records), 'record', 'records')} about {plural(companies, 'company', 'companies')}",
                # the same as a figure with its short label, the day short, and how many companies
                "n": len(records),
                "short": DAY_SHORT,
                "day_short": day_short(day["day"], year=False),
                "companies": companies,
                # under the figure: the day and how many companies its records are about ("Nov 30 · 3 companies")
                "companies_short": plural(companies, "company", "companies"),
                "sub": f"{day_short(day['day'], year=False)} · {plural(companies, 'company', 'companies')}",
                "open": index == 0,
                "records": _told_apart([day_line(item, (owners or {}).get(item["account_id"], "")) for item in records[:cap]], records[:cap]),
                "more": f"And {more} more {'record' if more == 1 else 'records'} that day." if more > 0 else "",
            }
        )
    return {
        "title": DAYS_TITLE,
        # the title of the newest day's records in a drawer ("New records")
        "title_short": deck.words()["new_records_title"],
        "note": f"The last {plural(len(out), 'day', 'days')} with records about your companies, as of {ui.long_date(review)}. "
        "A record is listed on the day it arrived. Open a line to see the row as it is in the file.",
        "empty": "",
        "days": out,
        # the React page shows the newest day and folds the days before it under these words
        "earlier": plural(len(out) - 1, "earlier day", "earlier days") if len(out) > 1 else "",
    }


def where(conn, rows: list[dict], before: str | None, review: str) -> str:
    """Where this comes from: how many new records about the person's companies the tool read since the review date
    before, by kind, and the newest one's date."""
    arrived = new_records(conn, [row["account_id"] for row in rows], before, review)
    total = sum(item["n"] for item in arrived)
    if not total:
        return ""
    kinds = ", ".join(f"{item['n']} {(FILE_WORD_ONE if item['n'] == 1 else FILE_WORDS).get(item['source_file'], item['source_file'])}" for item in arrived)
    newest = max(item["newest"] for item in arrived)
    since = f"Since {ui.long_date(before)} the" if before else "The"
    return (
        f"{WHERE_LEAD} {since} tool read {total} new {'record' if total == 1 else 'records'} about your companies: {kinds}. "
        f"The newest is dated {ui.long_date(newest)}. A record counts only once it had happened and had arrived by the review date."
    )


OPEN = "Open"
# the review date's two arrows (Today, and Pipeline and For the partners in look B)
BEFORE = "The review date before"
AFTER = "The review date after"
SINCE = "On this step since {day}"
NEW_STEP = "New step this week"
NEW_STEP_SINCE = "A new step since {day}"
NOTED = "Your note of {day}"
WEEK_DAYS = 7


def month_day(iso: str, review: str) -> str:
    """"November 23", with the year when it is not the review date's own year."""
    words = ui.long_date(iso)
    return words.rsplit(",", 1)[0] if iso[:4] == review[:4] else words


def since_lines(conn, rows: list[dict], dates: list[str], review: str) -> dict[str, str]:
    """{account_id: "On this step since November 23"}: the first review date of the run of dates, up to this one, on
    which the company's next step stood in the same words, as the rules stored them (queries.steps_by_review). A step
    first chosen on this date is "New step this week" (or "A new step since May 12" when the date before is more than a
    week earlier); on the list's first date there is nothing to say. Nothing is judged: it is the stored steps' dates."""
    from datetime import date

    from dashboard.queries import steps_by_review

    upto = [day for day in dates if day <= review]
    steps = steps_by_review(conn, [row["account_id"] for row in rows], upto)
    before = upto[-2] if len(upto) > 1 else None
    out = {}
    for row in rows:
        stored = steps.get(row["account_id"], {})
        now = stored.get(review, row["title"] or "")
        start = review
        for day in reversed(upto[:-1]):
            if stored.get(day) != now:
                break
            start = day
        if start != review:
            out[row["account_id"]] = SINCE.format(day=month_day(start, review))
        elif before is None:
            out[row["account_id"]] = ""
        elif (date.fromisoformat(review) - date.fromisoformat(before)).days <= WEEK_DAYS:
            out[row["account_id"]] = NEW_STEP
        else:
            out[row["account_id"]] = NEW_STEP_SINCE.format(day=month_day(before, review))
    return out


def own_notes(conn, rows: list[dict], last: str, user: dict, kept: dict | None = None) -> dict[str, list[str]]:
    """{account_id: the days of the notes this person wrote here on the company, oldest first}, read on the list's last
    review date (write_back.notes_on). A note written here arrives on its own day, so one date's notes are those dated
    on or before it. kept: what was read already for another date of the same page (page() shares it). Empty when the
    person wrote no note here, which is the usual case."""
    from dashboard import write_back

    kept = {} if kept is None else kept
    name = (user.get("name") or "").strip().lower()
    if "" not in kept:  # read the notes' file once: did this person write any note here?
        try:
            written = write_back.read()
        except write_back.NotesFileError:
            # A notes file that cannot be read is said on the company's page (account.write_back_part), and Today
            # opens without the "Your note of" lines: Today must never fail on it (tests/test_state_on_disk.py).
            written = []
        kept[""] = bool(name) and any((item.get("author") or "").strip().lower() == name for item in written)
    if not kept[""]:
        return {}
    out = {}
    for row in rows:
        if row["account_id"] not in kept:
            kept[row["account_id"]] = [note["day"] for note in write_back.notes_on(conn, row["account_id"], last) if (note["author"] or "").strip().lower() == name]
        if kept[row["account_id"]]:
            out[row["account_id"]] = kept[row["account_id"]]
    return out


def noted_line(days: list[str], review: str) -> str:
    """"Your note of November 24": the newest note the person wrote here on the company, on or before the date."""
    shown = [day for day in days if day <= review]
    return NOTED.format(day=month_day(shown[-1], review)) if shown else ""


def company(row: dict, kind: str, colour: str, owner: str = "", news: str = "", since: str = "", noted: str = "", short: dict | None = None, move: dict | None = None, pulse: list | None = None) -> dict:
    """One company as the cards and the panel show it, in the words the rules wrote. owner: whose company it is, when
    the person sees it through a cover; it is said on the card and in the panel. news: what changed since the review
    date before, in the words of "Changed" (news_line), or "". since and noted: since_lines and noted_line, or "".
    short: words.step_short_words (step_short, reason_short, role, initials, quiet). move: {"from", "to"} when its
    stage is different from the review date before, or None. pulse: its heartbeat line (deck.pulses), or None.

    Each chip says which label it is (part: stage, trend, confidence, need, owner) and carries a key to draw it by,
    so the page never reads the word: the stage's key, the trend's glyph and direction, how many of the three bars
    the confidence fills (level), and the need's kind."""
    from dashboard.views import icons

    short = short or {}
    chips = [{"text": row["label"], "dot": ui.STAGE_COLORS.get(row["stage"], "#aab2bd"), "part": "stage", "stage_key": deck.stage_key(row["stage"])}]
    # icon: the drawing that stands for the label (views/icons.py); the label's words stay beside it
    if row["trend"]:
        look, glyph = ui.TREND_LOOK.get(row["trend"], ("", "·"))
        chips.append({"text": trend_words(row), "icon": icons.trend(row["trend"]), "part": "trend", "glyph": glyph, "look": look, "trend_kind": deck.trend_kind(row["trend"])})
    if row["confidence"]:
        chips.append(
            {"text": confidence_words(row["confidence"]), "icon": icons.confidence(row["confidence"])}
            | ({} if row["confidence"] == "Insufficient evidence" else {"short": row["confidence"]})
            | {"part": "confidence", "level": deck.confidence_level(row["confidence"])}
        )
    # what the company needs, in Today's own word (need): the word of the heading, the company's page and the call sheet
    chips.append({"text": need(row)["word"], "colour": colour, "part": "need", "kind": kind})
    if owner:
        chips.append({"text": owner_chip(owner), "part": "owner"})
    return {
        "id": row["account_id"],
        "name": row["account_name"],
        "kind": kind,
        "line": f"{with_owner(row['account_name'], owner)} · {row['label']} · {confidence_words(row['confidence'])}",
        "stage": row["label"],
        "chips": chips,
        "step": row["title"] or "No action was chosen.",
        "who": row["who"] or "Not named",
        "channel": row["channel"] if row["channel"] and row["channel"] != "None" else "",
        # the drawing that stands for the channel; its word is the drawing's name and tooltip
        "channel_icon": icons.channel(row["channel"]),
        "why": row["reason"] or "",
        # the lead's one solid button, and the accessible name of a row's "Open" (labels.open is the word it shows)
        "open_label": f"{OPEN} {row['account_name']}",
        "open_name": f"{OPEN} {row['account_name']}",
        "news": news,
        "since": since,
        "noted": noted,
        # the step and its reason in a few words, and the person it names (the playbook's title_short and reason_short)
        "step_short": short.get("step_short") or "",
        "reason_short": short.get("reason_short") or "",
        "role": short.get("role") or "",
        "initials": short.get("initials") or "",
        # days since its last record that restarts the rules' quiet clock (None: there is none)
        "quiet": short.get("quiet"),
        "move": move,
        # the label under that number ("days quiet"), the stage's key, and the heartbeat line: the company's records
        # of the last 26 weeks as [days before the review date, how many records, restarts the quiet clock], nearest
        # first (deck.pulses), with the same line in words
        "quiet_label": deck.quiet_label(short.get("quiet")),
        "quiet_short": deck.quiet_short(short.get("quiet")),
        "stage_key": deck.stage_key(row["stage"]),
        "pulse": pulse or [],
        "pulse_name": deck.pulse_name(pulse or []),
    }


NUMBER_WORDS = {"need": "need you", "changed": "changed", "records": "new records", "signed": "signed"}


def numbers(conn, found: Sorted, review: str, tiles_: list[dict] | None = None, where_: str = "") -> list[dict]:
    """Today's figures as a number and a short label: how many need the person this week (of how many), how many
    changed stage since the review date before (None on the first date), how many new records arrived since then
    (the count "Where this comes from" says), and how many are signed. The same counts the page says elsewhere.
    info: the full words behind each figure, for the small "i" beside it: the tile's own label and line (tiles_), and
    for the records the sentence of "Where this comes from" (where_). No new sentence is written here."""
    rows = found.rows
    arrived = new_records(conn, [row["account_id"] for row in rows], found.before, review)
    info = {"need": "", "changed": "", "records": where_[len(WHERE_LEAD) :].strip() if where_.startswith(WHERE_LEAD) else where_, "signed": ""}
    if tiles_:
        need_, _pursuits, changed, signed = tiles_
        info |= {"need": f"{need_['label']}: {need_['value']} {need_['line']}.", "changed": f"{changed['label']}. {changed['line']}.", "signed": f"{signed['label']}. {signed['line']}."}
    return [
        {"key": "need", "n": len(found.needed), "of": len(rows), "short": NUMBER_WORDS["need"], "info": info["need"]},
        {"key": "changed", "n": len(found.moved) if found.before else None, "short": NUMBER_WORDS["changed"], "info": info["changed"]},
        {"key": "records", "n": sum(item["n"] for item in arrived), "short": NUMBER_WORDS["records"], "info": info["records"]},
        {"key": "signed", "n": sum(1 for row in rows if row["stage"] == "Signed Agreement"), "short": NUMBER_WORDS["signed"], "info": info["signed"]},
    ]


def figures(tiles_: list[dict]) -> list[dict]:
    """The three figures at the foot of the news column: Open pursuits (where they stand and how many need the person),
    Changed since the review date before, and Signed. The same numbers as the counts at the top (tiles)."""
    pursuits, changed, signed = tiles_[1], tiles_[2], tiles_[3]
    stages = ", ".join(f"{stage['text']} {stage['n']}" for stage in pursuits["stages"])
    line = " ".join(part for part in (f"{stages}." if stages else "", pursuits["both"]) if part) or pursuits["line"]
    return [
        {"label": pursuits["label"], "line": line, "value": str(pursuits["value"])},
        {"label": changed["label"], "line": changed["line"], "value": str(changed["value"])},
        {"label": signed["label"], "line": signed["line"], "value": str(signed["value"])},
    ]


def week(conn, dates: list[str], review: str, user: dict, said: dict | None = None, kept: dict | None = None) -> dict:
    """One review date of Today for one person, as the page shows it, top to bottom. kept: the person's notes read for
    another date of the same page (own_notes), so they are read once."""
    said = said or words()
    head, colour, lines = said["headings"], said["colours"], said["lines"]
    from dashboard import folders

    # in a folder of a person's own data no date is the demonstration's: none is folded behind "Earlier"
    demo_last = "" if folders.own() else str(load_all()["scenario"]["review_dates"][-1])
    # a date before the demonstration's last one is folded behind "Earlier" in the week picker
    out = {"review": review, "short": short_date(review, dates[-1]), "review_words": ui.long_date(review), "older": review < demo_last}
    found = sort_out(conn, dates, review, user)
    if not found.rows:
        # a folder that holds no company yet says so, with the way on (Add new data, under it)
        nothing = folders.own() and not conn.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
        return out | {"empty": folders.words()["no_company"] if nothing else NONE_AT_ALL if access.scope(user) == "all" else NONE_OF_YOURS, "cover": [], "cover_note": "", "cover_links": []}
    rows, groups, before, owners = found.rows, found.groups, found.before, found.owners
    needed = found.needed
    # while the person covers for a leader on this date: one line that says so, and whose each company is
    out["cover"] = covering_lines(user, review, rows)
    out |= cover_more(user, review, rows)
    out["sentence"] = briefing(review, found)
    out["strip"] = {
        "label": f"{len(rows)} companies: " + ", ".join(f"{len(groups[key])} {head[key].lower()}" for key in KINDS if groups[key]),
        # n and heading: the count and the one word, for a figure with its word under it ("2", "Act")
        "groups": [
            {"kind": key, "word": f"{len(groups[key])} to {head[key].lower()}", "ids": [row["account_id"] for row in groups[key]], "n": len(groups[key]), "heading": head[key]}
            for key in KINDS
            if groups[key]
        ],
    }
    out["tiles"] = tiles(found, said)
    sections, number = [], 0
    for key in NEEDED:
        if groups[key]:
            number += 1
            sections.append({"kind": key, "number": number, "heading": head[key], "count": len(groups[key]), "line": lines[key], "ids": [row["account_id"] for row in groups[key]]})
    out["sections"] = sections
    out["calm"] = "" if needed else "Nothing needs you this week."
    out["changed"] = None
    news: dict[str, str] = {}
    if before:
        items = [{"id": row["account_id"], "name": with_owner(row["account_name"], owners.get(row["account_id"], "")), "text": moved_text(row, old)} for row, old in found.moved]
        items += [{"id": row["account_id"], "name": with_owner(row["account_name"], owners.get(row["account_id"], "")), "text": FRESH} for row in found.fresh]
        news = {item["id"]: news_line(item["text"]) for item in items}
        cooling = cooling_line(conn, review, rows)
        out["changed"] = {
            "number": number + 1,
            "heading": head["changed"],
            "kind": "changed",
            "count": len(found.moved) + len(found.fresh),
            "line": f"Since {ui.long_date(before)}: the companies whose stage is different now.",
            "items": items,
            "cooling": cooling,
            "empty": "" if items or cooling else "No company of yours changed stage.",
        }
    rest = groups["rest"]
    # kind, heading and n: the lane's key, its one word and its count, beside the sentence
    out["hold"] = {"summary": hold_summary(head["rest"], len(rest)), "short": hold_summary(head["rest"], len(rest)).split(": ", 1)[-1], "groups": hold(rest, owners), "kind": "rest", "heading": head["rest"], "n": len(rest)} if rest else None
    since = since_lines(conn, rows, dates, review)
    notes = own_notes(conn, rows, dates[-1], user, kept)
    details = assessment_details(conn, review)
    # the stages in full and short, as Pipeline's strip names them, so the chip stays inside its column
    moves = {
        row["account_id"]: {"from": old["label"], "to": row["label"], "from_short": _short_stage(old["stage"]), "to_short": _short_stage(row["stage"])}
        for row, old in found.moved
    }
    pulse = deck.pulses(conn, [row["account_id"] for row in rows], review, details)
    out["companies"] = [
        company(
            row,
            key,
            colour[key],
            owners.get(row["account_id"], ""),
            news.get(row["account_id"], ""),
            since.get(row["account_id"], ""),
            noted_line(notes.get(row["account_id"], []), review),
            step_short_words(row, details.get(row["account_id"]), review),
            moves.get(row["account_id"]),
            pulse.get(row["account_id"]),
        )
        for key in KINDS
        for row in groups[key]
    ]
    out["review_short"] = day_short(review)
    out["where"] = where(conn, rows, before, review)
    out["numbers"] = numbers(conn, found, review, out["tiles"], out["where"])
    out["figures"] = figures(out["tiles"])
    out["handover"] = handover(user, review)
    out["days"] = days(conn, rows, review, owners)
    # the same lines, folded on the React page: where the records came from, and the reading of tone (never evidence)
    cooling = (out["changed"] or {}).get("cooling") or ""
    lines = [line for line in (out["where"][len(WHERE_LEAD) :].strip() if out["where"].startswith(WHERE_LEAD) else out["where"], cooling) if line]
    out["proof"] = {"title": WHERE_LEAD.rstrip("."), "lines": lines} if lines else None
    return out


HANDOVER = {
    "label": "Your handover sheet",
    "note": "How you work, and every open company of yours, for the colleague who covers for you.",
    "download": "Download it",
}


def handover(user: dict, review: str | None = None) -> dict | None:
    """The line at the foot of Today, near Start again: the handover page of the person (How they work, then each open
    company; /handover/<id>, dashboard/views/handover_page.py) and its sheet to download (dashboard/handover.py), for
    the review date shown. Only for a person who sees their own companies, an account leader; None for anyone else."""
    if access.scope(user) != "own":
        return None
    out = dict(HANDOVER) | {"href": f"/handover/{user['id']}", "download_href": ""}
    if review:
        out["href"] += f"?review={review}"
        out["download_href"] = f"/api/monday/handover?review={review}&download=true"
    return out


def mark_moved(weeks: list[dict]) -> list[dict]:
    """On each review date, the companies whose attention label is not the one they had on the review date before
    (strip["moved"]). Said here so the page draws the dot above the mark and compares nothing itself (AGENTS rule 31). A company
    new on the list has nothing to compare with and is not marked. (Taken from the owner's PR #63, branch week-trail.)"""
    before: dict[str, str] | None = None
    for item in weeks:
        strip = item.get("strip")
        if not strip:
            before = None
            continue
        now = {company_id: group["kind"] for group in strip["groups"] for company_id in group["ids"]}
        strip["moved"] = [company_id for company_id, kind in now.items() if before and company_id in before and before[company_id] != kind]
        before = now
    return weeks


def page(conn, user: dict) -> dict:
    """Today for one person on every review date on the list, oldest first, with the words and colours it uses."""
    dates = reviews(conn)
    if not dates:
        from dashboard import book, folders

        if folders.own():  # a folder with no company yet: the page of the date on the computer, with Add new data
            dates = [book.clock()]
    said = words()
    first = (user.get("name") or "").split(" ")[0]
    kept: dict = {}
    line = deck.pulse_words()
    return {
        "greeting": f"Good morning, {first}.",
        "headings": said["headings"],
        "colours": said["colours"],
        "labels": {
            "next": "Next step",
            "path": "On each review date",
            "before": BEFORE,
            "after": AFTER,
            "close": "Close",
            "earlier": "Earlier",
            "open": OPEN,
            "date": "Review date",
            "moved": "Changed since the review date before",
            # the heartbeat line of a company (companies[].pulse): its word, what it shows, and its two ends
            "quiet": line["quiet"],
            "quiet_info": line["quiet_info"],
            "pulse_from": line["from"],
            "pulse_to": line["to"],
        },
        # how many days the heartbeat line spans (config/today.yaml, deck > pulse_days)
        "pulse_days": line["days"],
        "weeks": mark_moved([week(conn, dates, review, user, said, kept) for review in dates]),
        "handover": handover(user),
    }
