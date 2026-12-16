"""Background and proof, folded at the foot of a company's page: one tab at a time, nothing in it needed to act
(AGENTS.md rule 29). The words are the Streamlit page's (app.py, the PROOF tabs and the helpers _people, _tone_card,
_windows, _trace_html, _history, _facts and _team). Nothing here decides anything, and nothing calls a model.
"""

from __future__ import annotations

import re
from collections import Counter

from calder_abm.config_loader import load_all
from calder_abm.text import COPY, stage_label
from calder_abm.util import loads
from dashboard import book, ui
from dashboard.views import icons
from dashboard.queries import (
    ai_draft,
    contacts,
    deal_file_rows,
    deal_records,
    measurements,
    signals_for,
    stage_history,
    statements,
    tone_texts,
    trace,
)
from dashboard.views.words import FILE_WORD_ONE, RECORD_WORDS, a_or_an, day_short, long_dates, name_list, plural

TITLE = "Background and proof"
TABS = ["Time line", "People", "Tone", "Priority and profile", "How we got here", "Full history", "Deals", "Facts", "For the team", "Marketing spend"]
# Each tab's key, in the same order: the key of its part in proof(). A page picks a tab's panel by its key, never by
# its place in the row, so a tab added later moves nothing (the build specification, decision 18).
KEYS = ["time_line", "people", "tone", "priority", "how", "history", "deals", "facts", "team", "spend"]
# The forecast is not a tab: it is one of the actions at the top of a company's page (Prithvi, November 30, 2026: "take
# it to the top where I can see it, like Ask AI or Write back"). Its part is forecast_tab, served on its own.
NONE = "None for this date."
# The fold's summary names what is inside: the first tabs and how many more.
LABEL_NAMED = 3


WAY_KEY = "way"
POINTS_SHORT = "attention points"


def way_shown(conn, row: dict, review: str, user: dict | None) -> bool:
    """Whether the leader's way has a tab on this company's page: a person who may read that leader's way
    (way.may_see), a leader named, and a sale on the record by the date, read the way the forecast opens one (its
    `opens` record with an opportunity, happened and arrived by the date, never a probable match: rules 5 and 7).
    Decided without learning anything, so the company's page never runs the forecast or the leader's way just to count
    its tabs (rule 34: only the company's own tabs read them, when they are opened)."""
    from dashboard import forecast, way

    owner = (row.get("owner") or "").strip()
    if user is None or not owner or not way.may_see(user, owner, review):
        return False
    found = conn.execute(
        "SELECT 1 FROM signals WHERE account_id = ? AND signal_type = ? AND COALESCE(opportunity_id, '') != '' "
        "AND COALESCE(match_confidence, '') != 'probable' AND substr(occurred_at, 1, 10) <= ? AND substr(received_at, 1, 10) <= ? LIMIT 1",
        (row["account_id"], forecast.settings()["opens"], review[:10], review[:10]),
    ).fetchone()
    return found is not None


def way_name() -> str:
    """The leader's way tab's name, in way.py's own words (config/way.yaml)."""
    from dashboard import way

    return way.settings()["words"]["name"]


def way_tab(conn, row: dict, review: str, user: dict | None) -> dict | None:
    """idea-daniel's way.company for this company (dashboard/way.py): its open sale against its leader's way, and each
    of its finished sales with what the forecast said before it ended. None when way_shown says there is no tab; when
    the tab is there and the leader's way has nothing to say of this company, its own sentence (`empty`) is the tab."""
    from dashboard import way

    if not way_shown(conn, row, review, user):
        return None
    return way.company(conn, row, review, user)


def tabs_for(way: dict | None) -> tuple[list[str], list[str]]:
    """The tabs and their keys: the ten, and the leader's way last when it has something to say (its tab name is
    way.py's own)."""
    if way is None:
        return list(TABS), list(KEYS)
    return [*TABS, way["name"]], [*KEYS, WAY_KEY]


def tabs_label(tabs: list[str] | None = None) -> str:
    """"Time line, People, Tone and 8 more": the fold's summary, from the tabs it holds."""
    tabs = list(TABS if tabs is None else tabs)
    named, more = tabs[:LABEL_NAMED], len(tabs) - LABEL_NAMED
    return f"{', '.join(named)} and {more} more" if more > 0 else name_list(named)


def facts(lines: list[str]) -> list[dict]:
    """Each line once, with how many times it is on the record when that is more than once."""
    counted = Counter(lines)
    return [{"text": text, "times": f"({counted[text]} times)" if counted[text] > 1 else ""} for text in dict.fromkeys(lines)]


def marked(body: str, positive: list[str], negative: list[str]) -> list[list[str]]:
    """A text as parts, each marked "pos" or "neg" where it is one of the words the tone counted, else "". The page
    draws the marked parts in bold; the text itself is never read as markup."""
    phrases = [(phrase, "neg") for phrase in {p[4:] if p.startswith("not ") else p for p in negative}]
    phrases += [(phrase, "pos") for phrase in {p[4:] if p.startswith("not ") else p for p in positive}]
    phrases = [item for item in phrases if item[0]]
    if not phrases:
        return [[body, ""]]
    kinds = {phrase.lower(): kind for phrase, kind in phrases}
    pattern = re.compile(r"(?i)(?<!\w)(" + "|".join(re.escape(phrase) for phrase, _kind in sorted(phrases, key=lambda item: -len(item[0]))) + r")(?!\w)")
    parts, at = [], 0
    for found in pattern.finditer(body):
        if found.start() > at:
            parts.append([body[at : found.start()], ""])
        parts.append([found.group(0), kinds.get(found.group(0).lower(), "")])
        at = found.end()
    if at < len(body):
        parts.append([body[at:], ""])
    return parts


def tone_line(text: dict, labels: dict) -> dict:
    who = labels.get(text["source"], text["source"])
    person = ", ".join(part for part in (text.get("person_name"), text.get("role")) if part)
    by = who + (f" ({person})" if person and text["source"] == "client_reply" else "")
    return {
        "when": f"{ui.long_date(text['occurred_at'])} · {by}",
        "tone": text["tone"],
        "probable": "probable match" if text.get("probable") else "",
        "parts": marked(text["body"] or "", list(text["positive"]), list(text["negative"])),
    }


def tone(conn, account_id: str, review: str, reading: dict | None) -> dict:
    rules = load_all()["tone"]
    if not reading or not reading["readings"]:
        return {"empty": "Too little text to read a tone."}
    texts = tone_texts(conn, account_id, review, int(rules["window_days"]))
    if reading["basis"] == "client":
        texts = [text for text in texts if text["source"] == "client_reply"] + [text for text in texts if text["source"] != "client_reply"]
    return {
        "title": "Tone of recent messages",
        "summary": reading["summary"],
        "lines": [tone_line(text, rules["labels"]) for text in texts[:3]],
        "caveat": rules["labels"]["caveat"],
        "all_title": f"All {len(texts)} texts read for the tone" if len(texts) > 3 else "",
        "all": [tone_line(text, rules["labels"]) for text in texts] if len(texts) > 3 else [],
    }


def people(conn, account_id: str, review: str) -> dict:
    found = contacts(conn, account_id, review)
    deciders = [person for person in found if person["decision_maker"]]
    others = [person for person in found if not person["decision_maker"]]

    def line(person) -> dict:
        tags = []
        if person["influential"] and not person["seen_by_marketing"]:
            tags.append("not seen by marketing")
        if person["stale"]:
            tags.append("stale contact")
        if person["left_date"]:
            tags.append(f"left {ui.long_date(person['left_date'])}")
        return {"name": person["person_name"], "role": person["role"] or "Role not recorded", "tags": ", ".join(tags)}

    if not found:
        return {"empty": "No named contacts."}
    return {
        "deciders_title": f"Decision makers ({len(deciders)})",
        "deciders": [line(person) for person in deciders],
        "deciders_empty": "" if deciders else "No decision maker is named on the record.",
        "others_title": f"Other people ({len(others)})" if others else "",
        "others": [line(person) for person in others],
    }


TIME_LINE = "The record on a time line"
# The picture of the time line (the build specification, decision 19). A record is drawn as one of three kinds: a real
# step (the signal model's own resets_quiet: a step that restarts the rules' quiet clock), exposure (the firm's own
# outreach and ads, a visit or an email opened, and the CRM's claim of a stage: not interest, rules 6 and 12), or a fact.
EXPOSURE = ("outreach_sent", "direct_mail", "ad_impression", "ad_click", "website_visit", "email_open_human", "email_open_bot", "crm_stage_claim")
PICTURE_LEGEND = {
    "real": "A real step: a reply, a click, an event, a meeting, a proposal step or a verbal yes",
    "fact": "A fact from a note, a check or a file",
    "exposure": "Outreach, an ad, a visit or a CRM claim: not interest",
    "quiet": "Quiet: {days} days or more with no real step",
}
QUIET = "{days} days quiet"
# the picture's two lanes: real steps (facts drawn under them), and what is not interest
LANES = {"real": "Real steps", "exposure": "Not interest"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def record_kind(signal_type: str, model: dict) -> str:
    """real, exposure or fact, by the signal model's own flag and the list of what is not interest."""
    if (model.get(signal_type) or {}).get("resets_quiet"):
        return "real"
    return "exposure" if signal_type in EXPOSURE else "fact"


def picture(stages: list[dict], events: list[dict], review: str) -> dict:
    """The time line as a picture's data: from the first month with a record to the review date, the stage as steps,
    every record as a mark of its kind ("probable" when its company match is probable: it moves nothing, rule 7), and
    each stretch of the rules' quiet threshold or more with no real step, ended or still running on the date. The list
    under the picture says each record in words."""
    from datetime import date

    cfg = load_all()
    model = cfg["signal_by_id"]
    threshold = int(cfg["stage_rules"]["stall_quiet_days"])
    days = [item["occurred_at"][:10] for item in stages if item.get("occurred_at")] + [event["occurred_at"][:10] for event in events if event.get("occurred_at")]
    first = min(days) if days else review
    start = f"{first[:7]}-01"
    marks = []
    for event in events:
        if not event.get("occurred_at"):
            continue
        mark = {"iso": event["occurred_at"][:10], "kind": record_kind(event.get("signal_type") or "", model), "said": long_dates(event["summary"] or "")}
        if event.get("match_confidence") == "probable":
            mark["probable"] = True
        marks.append(mark)
    real = sorted({mark["iso"] for mark in marks if mark["kind"] == "real" and not mark.get("probable")})
    quiet = []
    for begin, end in zip(real, [*real[1:], review]):
        gap = (date.fromisoformat(end) - date.fromisoformat(begin)).days
        if gap >= threshold:
            quiet.append({"from": begin, "to": end, "label": QUIET.format(days=gap), "running": end == review and begin == real[-1]})
    ticks, year, month = [], int(start[:4]), int(start[5:7])
    every = 3 if (date.fromisoformat(review) - date.fromisoformat(start)).days > 200 else 1
    while f"{year:04d}-{month:02d}-01" <= review:
        if (month - 1) % every == 0:
            ticks.append({"iso": f"{year:04d}-{month:02d}-01", "label": f"{MONTHS[month - 1]} {year}"})
        month += 1
        if month > 12:
            year, month = year + 1, 1
    return {
        "label": TIME_LINE,
        "start": start,
        "end": review,
        "ticks": ticks,
        "stages": [{"iso": item["occurred_at"][:10], "label": stage_label(item["stage"])} for item in stages if item.get("occurred_at")],
        "marks": marks,
        "quiet": quiet,
        "lanes": dict(LANES),
        "legend": {**PICTURE_LEGEND, "quiet": PICTURE_LEGEND["quiet"].format(days=threshold)},
    }


def signal_kinds(conn, account_id: str) -> dict:
    """What the rules read in each record of a company, by the record's id (for its drawing and its mark)."""
    return {row["signal_id"]: row["signal_type"] for row in conn.execute("SELECT signal_id, signal_type FROM signals WHERE account_id = ?", (account_id,))}


def time_line(conn, account_id: str, review: str, written: set[str]) -> dict:
    """The record in time order: each stage the rules gave the company on each review date, and the dated records;
    and the same as a picture (picture)."""
    stages = stage_history(conn, account_id, review)
    events = signals_for(conn, account_id, review)
    if not events and not stages:
        return {"title": TIME_LINE, "empty": "No dated record on or before this review date.", "picture": None}
    kinds = signal_kinds(conn, account_id)
    return {
        "title": TIME_LINE,
        "stages": [{"date": ui.long_date(item["occurred_at"]), "stage": stage_label(item["stage"])} for item in stages],
        "events": [
            {
                "date": ui.long_date(event["occurred_at"]),
                "summary": long_dates(event["summary"] or ""),  # a date reads November 24, 2026 everywhere, as beside it
                "note": "from a note written at the firm on this page" if event.get("record_id") in written else "",
                # the drawing for what the rules read in the record (views/icons.py); the sentence stays beside it
                "icon": icons.signal(kinds.get(event["signal_id"], "")),
            }
            for event in events
        ],
        "empty": "",
        "picture": picture(stages, [event | {"signal_type": kinds.get(event["signal_id"], "")} for event in events], review),
    }


def priority(conn, row: dict, review: str) -> dict:
    detail = loads(row.get("priority_json")) or {}
    comps = detail.get("components") or []
    top = max([abs(int(item.get("points") or 0)) for item in comps] + [1])
    measures = measurements(conn, row["account_id"], review)
    return {
        "title": "Why this priority",
        # the score as a big figure with a short label under it (the label in "band" stays as it was)
        "short": POINTS_SHORT,
        # the rules' own attention label: the top of the page says what the company needs in Today's word instead
        "attention": f"The rules' attention label: {row['attention']}" if row.get("attention") else "The rules gave no attention label on this date.",
        "score": str(row["priority_score"]) if row["priority_score"] is not None else "—",
        "band": f"attention points · {row['priority_band'] or 'Not scored'}",
        "components": [
            {"points": f"{'+' if int(item.get('points') or 0) > 0 else ''}{int(item.get('points') or 0)}", "text": item.get("text") or "", "minus": int(item.get("points") or 0) < 0, "share": round(abs(int(item.get("points") or 0)) / top * 100)}
            for item in comps
        ],
        "profile_title": f"Profile: {row['icp_fit'] or 'Profile not read'}",
        "activity_title": "Activity" if measures else "",
        "activity": [item["summary"] for item in measures],
        "details_title": "Profile details",
        "icp_text": ui.plain(detail["icp_text"]) if detail.get("icp_text") else "",
        "profile": [f"{'✓' if item.get('result') == 'met' else '–'} {item.get('text')}" for item in detail.get("profile") or []],
        "keep": COPY["icp_keep"],
    }


def how(conn, account_id: str, review: str, chain: dict, draft: dict) -> dict:
    """How we got here: the AI's explanation of the step when one passed the check, and each decision with the records
    behind it. A trace shows where a fact came from, not that it is true (AGENTS.md rule 12)."""
    out: dict = {"draft": None, "rejected": "", "title": "How we got here: each decision and the records behind it", "lede": "", "parts": [], "none": ""}
    if draft.get("status") == "draft":
        out["draft"] = {
            "title": "Why this step, in plain words",
            "label": draft.get("label") or "Draft: needs the account owner’s approval.",
            "summary": draft.get("summary") or "",
            "reasons": [item.get("text") or "" for item in draft.get("reasons") or []],
        }
    elif draft.get("status") == "rejected":
        out["rejected"] = f"An AI explanation was written but is not shown: it failed the fact check ({draft.get('problems')}). The playbook step above stands."
    if chain:
        out["lede"] = chain["lede"]
        for part in [chain["action"], chain["stage"], chain["trend"], *chain["confidence"]]:
            records, sources = [], []
            for record in part["records"]:
                tags = [tag for tag in (record.get("assertion") or "", "read by AI, needs review" if record["read_by_ai"] else "", "probable match" if record["probable"] else "") if tag]
                records.append({"when": ui.short_date(record["occurred_at"]), "label": record["label"], "quote": f"“{record['quote']}”" if record["quote"] else "", "basis": record["basis"], "tags": tags})
                ref = f", {record['reference']}" if record["reference"] else ""
                opp = ""
                if record.get("opportunity_id"):
                    opp = f" Opportunity: {record.get('opportunity') or chain.get('opportunity_missing') or ''} ({record['opportunity_id']})."
                sources.append(f"{ui.short_date(record['occurred_at'])}: {record['file']} row {record['row']}{ref}. Arrived {record['arrived']}. {record['method']}.{opp}")
            out["parts"].append(
                {
                    "title": f"{part['title']}: {part['value']}",
                    "rule": f"Rule: {part['rule_text']}" if part["rule_text"] else "",
                    "records": records,
                    "empty": part["no_record"] or "",
                    "more": f"{part['more']} earlier records also support this." if part["more"] else "",
                    "alone": part["not_independent"] or "",
                    "sources_title": "Where these records came from" if sources else "",
                    "sources": sources,
                }
            )
    elif draft.get("status") not in ("draft", "rejected"):
        out["none"] = "No decision is recorded for this date."
    return out


def history(conn, account_id: str, review: str, written: set[str]) -> dict:
    from calder_abm.opportunity_view import lines_for

    opps = lines_for(conn, account_id, review)
    events = signals_for(conn, account_id, review)
    kinds = signal_kinds(conn, account_id)
    return {
        "opps_title": "Opportunities",
        "opps": [f"{opp['name']} — {'$' + format(int(opp['fee']), ',') if opp['fee'] else 'fee not recorded'}. {opp['contract_type'] or ''}".strip() for opp in opps],
        "opps_empty": "" if opps else "No opportunity on the file.",
        "title": "Every record, newest first",
        "events": [
            {
                "date": ui.long_date(event["occurred_at"]),
                "record_id": event.get("record_id"),  # a search result's address names it (?tab=history&record=)
                # the rules write a record's day as 2026-11-24; a person reads November 24, 2026, as on Deals and Facts
                "summary": long_dates(event["summary"] or ""),
                "icon": icons.signal(kinds.get(event["signal_id"], "")),
                "tags": [tag for tag in ("probable match" if event["match_confidence"] == "probable" else "", "read by AI" if event.get("read_by") == "ai" else "", "from a note written at the firm on this page" if event.get("record_id") in written else "") if tag],
            }
            for event in reversed(events)
        ],
        "empty": "" if events else "Nothing on or before this review date.",
    }


DEALS_TITLE = "Deal by deal"
CRM_SAYS = "The CRM says"
NOT_IN_FILE = "Records that name a deal not in the deal file"
# What each kind of record is called, by the file the intake reads it as.
DEAL_FILES = {"proposal": "proposals.csv", "activity": "crm_activities.csv", "note": "notes.csv"}


def deal_line(item: dict) -> dict:
    """One record that names a deal: its date, what it is, the rules' own sentence for it (or what it is, when the
    rules made none), and the row it came from, as it is in the file."""
    kind = DEAL_FILES.get(item["type"], "")
    said = " ".join(dict.fromkeys(long_dates(text) for text in item["said"]))
    if not said:
        said = RECORD_WORDS.get(kind) or f"{a_or_an(FILE_WORD_ONE.get(kind, 'record')).capitalize()} is on file."
    row = f", row {item['row']}" if item["row"] else ""
    ref = f" ({item['reference']})" if item["reference"] else ""
    late = f" It arrived {ui.long_date(item['arrived'])}." if item["arrived"] != item["happened"] else ""
    return {
        "date": ui.long_date(item["happened"]),
        "kind": FILE_WORD_ONE.get(kind, "record").capitalize(),
        "icon": icons.deal(item["type"]),
        "said": said,
        "tags": [tag for tag in ("probable match" if item["probable"] else "", "read by AI" if item["read_by_ai"] else "") if tag],
        "source": f"{item['file']}{row}{ref}.{late}",
        "fields": [[key, value] for key, value in item["fields"].items()],
    }


def deals(conn, account_id: str, review: str) -> dict:
    """Deal by deal: each deal of the company on the deal file by the review date, newest opened first, with what its
    rows say by that date and the proposals, meetings and notes that name it, newest first. A record counts only once
    it had happened and had arrived (AGENTS.md rule 5): the fee is the one on file by that date (fee_as_of), and the
    CRM's stage is the one written on the deal's latest row by that date, said as the CRM's claim. The rules give the
    company one stage, at the top of its page; this tab never gives a deal a stage of its own. A record that names a
    deal this company's deal file does not have by that date is listed apart; a record that names no deal is not here.
    Nothing is decided here, nothing is counted for a rule, and no model is called."""
    from calder_abm.opportunity_view import lines_for

    on = ui.long_date(review)
    known = lines_for(conn, account_id, review)
    rows: dict[str, list[dict]] = {}
    for item in deal_file_rows(conn, [opp["opportunity_id"] for opp in known], review):
        rows.setdefault(item["deal"], []).append(item)
    named: dict[str, list[dict]] = {}
    for item in deal_records(conn, account_id, review):
        named.setdefault(item["deal"], []).append(item)

    out = []
    for opp in known:
        history = rows.get(opp["opportunity_id"]) or []
        if not history:
            continue
        latest = history[-1]
        name = next((item["name"] for item in reversed(history) if item["name"]), "") or f"Deal {opp['opportunity_id']}"
        contract = next((item["contract_type"] for item in reversed(history) if item["contract_type"]), "")
        records = [deal_line(item) for item in named.pop(opp["opportunity_id"], [])]
        out.append(
            {
                "id": opp["opportunity_id"],
                "name": name,
                "opened_at": history[0]["happened"],
                "facts": [
                    {"label": "Fee on file", "value": f"${opp['fee']:,}" if opp["fee"] else "Fee not recorded"},
                    {"label": "Contract", "value": contract or "Contract type not recorded"},
                    {"label": "Opened", "value": ui.long_date(history[0]["happened"])},
                ],
                "crm": {
                    "label": CRM_SAYS,
                    "stage": latest["stage"] or "No stage on its latest row",
                    "when": f"on its latest row, dated {ui.long_date(latest['happened'])}",
                    "source": f"{latest['file']}{', row ' + str(latest['row']) if latest['row'] else ''} ({opp['opportunity_id']}).",
                    "fields": [[key, value] for key, value in latest["fields"].items()],
                },
                "records_title": f"{plural(len(records), 'record names', 'records name')} this deal" if records else "",
                "records": records,
                "records_empty": "" if records else f"No proposal, meeting or note names this deal by {on}.",
            }
        )
    out.sort(key=lambda deal: deal["name"])
    out.sort(key=lambda deal: deal["opened_at"], reverse=True)
    for deal in out:
        del deal["opened_at"]

    filed = {item["opportunity_id"]: item["account_id"] for item in conn.execute("SELECT opportunity_id, account_id FROM opportunities")}
    others = []
    for deal_id, items in named.items():
        if deal_id not in filed:
            line = f"The deal file has no deal {deal_id}."
        elif filed[deal_id] == account_id:
            line = f"The deal file has no row for deal {deal_id} by {on}."
        else:
            line = f"Deal {deal_id} is not on this company's deal file."
        others.append({"id": deal_id, "line": line, "records": [deal_line(item) for item in items]})
    return {
        "title": DEALS_TITLE,
        "lede": f"Each deal on the deal file by {on}, with the records that name it, newest first." if out else "",
        "crm_note": "What the CRM says is its claim, not evidence. The company's stage is at the top of the page." if out else "",
        "deals": out,
        "empty": "" if out else f"No deal on the deal file for this company by {on}.",
        "others_title": NOT_IN_FILE if others else "",
        "others_note": "Each id is shown as the record has it." if others else "",
        "others": others,
    }


def team(row: dict, chain: dict, draft: dict, said: list[dict]) -> dict:
    lines = [f"Next step: action {row.get('action_id') or 'none'}."]
    if chain:
        lines.append(f"Next step rule: {chain['action']['rule']}. Stage rule: {chain['stage']['rule']}. Trend rule: {chain['trend']['rule']}.")
        lines.append("Confidence rules: " + ", ".join(part["rule"] for part in chain["confidence"]) + ".")
    if draft:
        cited = ", ".join(record["id"] for record in draft.get("records") or []) or "none"
        asked = ", ".join(question["id"] for question in draft.get("open_questions") or []) or "none"
        lines.append(f"AI draft: {draft.get('status')}. Records cited: {cited}. Questions cited: {asked}.")
        if draft.get("problems"):
            lines.append(f"Why it was not shown: {draft['problems']}.")
    return {"lines": lines, "facts": facts([item["text"] for item in said])}


def fresh(info: dict, row: dict, review: str) -> list[str]:
    """What the files added on Open data hold for this company, and what is different because of them; a company
    whose only new record is a note written on its page says so under Write back instead."""
    from dashboard import write_back
    from dashboard.views.today import fresh_line, fresh_words

    if not (info.get("fresh") or info.get("from_files")):
        return []
    out = []
    for item in book.fresh_for(info, [row], review, book.before_files(review)):
        if not [name for name in item["labels"] if name != write_back.label()]:
            continue
        then = book.before_date(review)
        on_day = f", as of {ui.long_date(then)}" if then != review else ""
        compared = f" Compared with the list {fresh_words(item['labels'])[1]}{on_day}." if item["before"] is not None else ""
        out.append(f"From the files that were added ({name_list(item['labels'])}). {fresh_line(item, review)}{compared}")
    return out


def tenths(value: float) -> dict:
    """The chance as ten marks, the same number the tab's sentence says: "About 7 in 10" is 7 of 10. "Less than 1 in 20"
    is 0 of 10 and "More than 19 in 20" is 10 of 10, so the marks never say more than the words do."""
    n = 0 if value < 0.05 else 10 if value > 0.95 else max(1, min(9, int(value * 10 + 0.5)))
    return {"n": n, "of": 10}


def forecast_tab(conn, row: dict, review: str, user: dict | None = None) -> dict:
    """The Forecast (an action at the top of a company's page): dashboard/forecast.py's own answer (company()), with its chance as ten marks ("chance"; None
    when the tab gives no chance) and what the ten are on both sides ("both"); and its test in the three bands it is
    told in ("how_bands", as bars: how often a company signed when it said each), with the line for the band of this
    company's chance ("test_line"). The test is shown where forecast.py shows it ("how"), so a role that does not see
    the practice's totals gets neither. Every number is forecast.py's; the words are in config/forecast.yaml."""
    from dashboard import forecast

    out = forecast.company(conn, row, review, user)
    out.update(chance=None, both="", test_line="", how_bands=[], n=None, of=None)
    conf = forecast.settings()
    words = conf["words"]
    # the tag in a few words beside the tab's name, and each "What moved it most" line in a few words: the forecast's
    # own _reason read with its short words, so the two lines rest on the same facts (fields only: the owner is
    # deciding whether the forecast stays)
    out["tag_short"] = words.get("tag_short") or ""
    learned = forecast.learn(conn, review)
    sale = forecast.open_sale((learned.get("sales") or {}).get(row["account_id"])) if learned.get("enough") else None
    if sale is not None and out["moved"]:
        from datetime import date

        short_conf = {**conf, "words": {**words, **(conf.get("words_short") or {})}}
        for item in out["moved"]:
            item["short"] = forecast._reason(item["key"], sale, date.fromisoformat(review), short_conf) if item.get("key") else ""
    # look B: which way each line moved the chance, as a key and a glyph beside the forecast's own words ("raises it"),
    # and the title over them in two words, by what the lines say
    for item in out["moved"]:
        item["kind"] = "raises" if item.get("effect") == words["raises"] else "lowers"
        item["glyph"] = "▲" if item["kind"] == "raises" else "▼"
    ways = {item["kind"] for item in out["moved"]}
    out["moved_title_short"] = "" if not ways else words["moved_raised"] if ways == {"raises"} else words["moved_lowered"] if ways == {"lowers"} else words["moved_both"]
    out.update(by="", by_short="", figure_label="")
    months = int(int(conf["horizon_days"]) / 30 + 0.5)
    value = forecast.chances(conn, review, [row["account_id"]]).get(row["account_id"]) if out["line"] else None
    if value is not None:
        from datetime import date, timedelta

        # the day the sentence names (the review date and the horizon, as forecast.company works it out), long and
        # short, and the sentence's first words as the figure's label: the same number, said in fewer words
        by = (date.fromisoformat(review) + timedelta(days=int(conf["horizon_days"]))).isoformat()
        out["by"], out["by_short"] = ui.long_date(by), day_short(by)
        out["figure_label"] = words["figure_low"] if value < 0.05 else words["figure_high"] if value > 0.95 else words["figure"].format(n=max(1, min(9, int(value * 10 + 0.5))))
        out["chance"] = tenths(value)
        n = out["chance"]["n"]
        out["n"], out["of"] = n, 10
        out["both"] = words["both_low"].format(months=months) if n == 0 else words["both_high"].format(months=months) if n == 10 else words["both"].format(n=n, m=10 - n, months=months)
    if out["how"]:
        low, high = conf["bands"]
        lo, hi = int(low * 10 - 0.5 + 1e-9), int(high * 10 + 0.5 + 1e-9)  # as forecast.company words its test
        labels = [words["band_low"].format(lo=lo), words["band_middle"].format(m1=lo + 1, m2=hi - 1), words["band_high"].format(hi=hi)]
        bands = forecast.learn(conn, review)["test"]["bands"]
        here = None if value is None else 0 if value < low else 1 if value < high else 2
        for index, (label, band) in enumerate(zip(labels, bands)):
            item = {"label": label, "said": words["band_said"].format(signed=band["signed"], said=band["said"]), "share": round(100 * band["signed"] / band["said"]) if band["said"] else 0}
            if index == here:
                item["this"] = True
                out["test_line"] = words["test_line"].format(band=label[:1].lower() + label[1:], months=months, signed=band["signed"], said=band["said"])
            out["how_bands"].append(item)
    return out


def proof(conn, row: dict, review: str, info: dict, user: dict | None = None) -> dict:
    """Every tab of Background and proof for one company on one review date. The forecast is not here: it is an action
    at the top of the page, read only when it is opened (forecast_tab, /api/accounts/{id}/forecast)."""
    from dashboard import spend, write_back

    account_id = row["account_id"]
    written = {note["record_id"] for note in write_back.notes_on(conn, account_id, review)}
    said = statements(conn, account_id, review)
    chain = trace(conn, account_id, review)
    draft = ai_draft(conn, account_id, review)
    from dashboard.queries import account_tones

    known = [ui.plain(item["text"]) for item in said if item["kind"] == "KNOWN"]
    inferred = [ui.plain(item["text"]) for item in said if item["kind"] == "INFERRED"]
    leader_way = way_tab(conn, row, review, user)
    tabs, keys = tabs_for(leader_way)
    extra = {WAY_KEY: leader_way} if leader_way is not None else {}
    return extra | {
        "title": TITLE,
        "fresh": fresh(info, row, review),
        "tabs": tabs,
        "keys": keys,
        # the drawing beside each tab's name (views/icons.py), in the tabs' order
        "tab_icons": [icons.tab(key) for key in keys],
        "tab_count": len(tabs),
        "time_line": time_line(conn, account_id, review, written),
        "people": people(conn, account_id, review),
        "tone": tone(conn, account_id, review, account_tones(conn, review).get(account_id)),
        "priority": priority(conn, row, review),
        "how": how(conn, account_id, review, chain, draft),
        "history": history(conn, account_id, review, written),
        "deals": deals(conn, account_id, review),
        "facts": {
            "known_title": f"On the record: {len(known)} facts",
            "known": facts(known),
            "caveat": COPY["notes_caveat"],
            "inferred_title": f"Inferred by the rules: {len(inferred)} conclusions",
            "inferred": facts(inferred),
            "none": NONE,
        },
        "team": team(row, chain, draft, said),
        "spend": spend.company(conn, account_id, review),
    }
