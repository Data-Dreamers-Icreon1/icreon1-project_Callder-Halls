"""The call sheet as plain data, for a page that draws it itself (look B draws it as a drawer beside the company).

It holds what the sheet that prints holds and nothing else (dashboard/call_sheet.py, content: the step, the person,
the reason, the records behind the step, the questions to confirm, the decision makers, the last messages with their
tone; on the person's own sheet their My notes; AGENTS.md rules 19 and 40), in the same words, and beside each title
and line the same thing in a few words (config/today.yaml, deck > sheet). It calls no model, shows no rule code or
score, and adds no judgement. The sheet that prints stays as it is: `href` opens it and `download_href` saves it.
tests/test_call_sheet.py holds the two side by side.
"""

from __future__ import annotations

from dashboard import call_sheet, ui
from dashboard.queries import assessment_details, trace
from dashboard.views import deck, icons, monday
from dashboard.views.words import day_short, initials, short_date, step_short_words

# The sheet's own words, as dashboard/call_sheet.py prints them.
KIND = "Call sheet"
FIRM = "Calder Hollis · AI Assurance and Controls"
PREPARED = "Prepared for {name}"
AS_OF = "As of {day}"
PRINT = "Print this sheet"
STEP = "The next step"
RECORDS = "The records behind this step"
QUESTIONS = "Questions to confirm on the call"
PEOPLE = "Decision makers"
MESSAGES = "The last messages, and their tone"
WRITE = "What happened on the call"
MORE_RECORDS = "{n} earlier records also support this step. They are on the company's page."
NO_RECORD = "No record is cited for this step."
NO_QUESTION = "No open question is on the page for this company."
MORE_PEOPLE = "and {n} more on the company's page"
NO_PEOPLE = "No decision maker is named on the record."
NO_MESSAGE = "No message was read for the tone on this date."
ON_THE_PAGE = "Everything on this sheet is on the company's page in the dashboard, as of the date above."
RULES = "It was put together by written rules, not by AI, and it decides nothing."
SYNTHETIC = "The companies and records are synthetic."
TONE_KINDS = {"Positive": "good", "Negative": "bad", "Mixed": "warn", "Neutral": ""}


def page(conn, row: dict, review: str, prepared_for: str = "", cover: list[str] | None = None, own: dict | None = None) -> dict:
    """The sheet for one company on one review date. prepared_for, cover and own: as call_sheet.build takes them (the
    person's name, the line of a cover, and the person's own notes for their own sheet)."""
    account_id = row["account_id"]
    held = call_sheet.content(conn, row, review)
    said = deck.words()
    short = said["sheet"]
    # the same records as content's facts, in its order, for the file each came from (its few words)
    traced = ((trace(conn, account_id, review) or {}).get("action") or {}).get("records") or []
    by_file = short["basis"]
    records = []
    for fact, record in zip(held["facts"], traced):
        claim = record.get("signal_type") == "crm_stage_claim"
        records.append(
            {
                "when": fact["when"],
                # "Nov 27"; with its year when that is not the review date's ("Oct 21, 2025")
                "when_short": short_date(record["occurred_at"], review) if record.get("occurred_at") else "",
                "what": fact["what"],
                "quote": fact["quote"],
                "basis": fact["basis"],
                "basis_short": short["basis_crm_claim"] if claim else by_file.get(record.get("file") or "") or fact["basis"],
                # the line as the sheet prints it: "November 27, 2026 · Verbal yes"
                "line": f"{fact['when']} · {fact['what']}",
                "icon": icons.signal(record.get("signal_type")),
            }
        )
    step = step_short_words(row, assessment_details(conn, review).get(account_id), review)
    people = [{"name": person["name"], "role": person["role"], "tags": person["tags"], "initials": initials(person["name"])} for person in held["people"]]
    messages = []
    for message in held["messages"]:
        inside = message["by"].partition(" (")[2].rstrip(")")  # "The client wrote (Elena Voss, CFO)"
        messages.append(
            {
                "when": message["when"],
                "by": message["by"],
                "tone": message["tone"],
                "body": message["body"],
                "line": f"{message['when']} · {message['by']} · {message['tone']}",
                "when_short": _short_day(message["when"], review),
                "who": inside,
                "tone_kind": TONE_KINDS.get(message["tone"], ""),
            }
        )
    notes = len(held["not_known"])
    need = monday.need(row)
    return {
        "title": KIND,
        "short": short["title"],
        "company": held["company"],
        "state": [part for part in held["state"] if part],
        "state_line": " · ".join(part for part in held["state"] if part),
        "need": need,
        "firm": FIRM,
        "prepared": PREPARED.format(name=prepared_for) if prepared_for else "",
        "cover": list(cover or []),
        "as_of": AS_OF.format(day=ui.long_date(review)),
        "as_of_short": day_short(review),
        "print": {"label": PRINT, "short": short["print"]},
        "download": {"label": "Download the call sheet", "short": short["download"], "href": f"/api/accounts/{account_id}/call-sheet?review={review}&download=true"},
        "href": f"/api/accounts/{account_id}/call-sheet?review={review}",
        "step": {
            "label": STEP,
            "step": held["step"],
            "who": held["who"],
            "channel": held["channel"],
            "channel_icon": icons.channel(row.get("channel")),
            "why": held["why"],
            **{key: value for key, value in step.items() if key != "quiet"},
        },
        # the person's own notes, on their own sheet only, as the sheet that prints is handed them; None for anyone else
        "own": own if own and own.get("notes") else None,
        "records": {
            "title": RECORDS,
            "short": short["records"],
            "items": records,
            "more": MORE_RECORDS.format(n=held["more_facts"]) if held["more_facts"] else "",
            "empty": "" if records else (held["no_fact"] or NO_RECORD),
        },
        "questions": {
            "title": QUESTIONS,
            "short": said["to_confirm"],
            "items": held["questions"],
            "empty": "" if held["questions"] else NO_QUESTION,
            # what is not known and is no question: its title, its sentences, and how many ("1 note")
            "also_title": held["not_known_title"] if held["not_known"] else "",
            "also": held["not_known"],
            "notes": notes,
            "notes_label": (said["note_one"] if notes == 1 else said["notes"].format(n=notes)) if notes else "",
        },
        "people": {
            "title": PEOPLE,
            "short": short["people"],
            "items": people,
            "more": MORE_PEOPLE.format(n=held["more_people"]) if held["more_people"] else "",
            "empty": "" if people else NO_PEOPLE,
        },
        "messages": {
            "title": MESSAGES,
            "short": short["messages"],
            "items": messages,
            "empty": "" if messages else NO_MESSAGE,
            "summary": held["tone_summary"],
            "caveat": held["tone_caveat"],
        },
        "write": {"title": WRITE},
        "foot": f"{ON_THE_PAGE} {RULES} {SYNTHETIC}",
        "rules": RULES,
        "rules_short": short["rules"],
    }


def _short_day(words: str, review: str) -> str:
    """"November 27, 2026" as "Nov 27" (with its year when that is not the review date's); the words as they are when
    they are no such date."""
    from datetime import datetime

    try:
        day = datetime.strptime(words, "%B %d, %Y")
    except ValueError:
        return words
    return short_date(day.date().isoformat(), review)
