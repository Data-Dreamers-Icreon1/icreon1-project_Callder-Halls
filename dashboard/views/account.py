"""A company's page as plain data: its labels, the next step, the actions (Prepare the call, Ask AI about this
company, Write back what happened, Forecast), the questions to confirm, and what Write back said.

The words are the Streamlit page's (app.py, _account, _write_back, _write_back_result); every answer is the rules'
own, and a note is read by the same rules as every other note (AGENTS.md rules 19, 22 and 29). Nothing here decides
a stage or a step, and nothing calls a model.
"""

from __future__ import annotations

from calder_abm.config_loader import load_all
from dashboard import access, book, ui
from dashboard.queries import (
    account_tones,
    assessment_details,
    newer_records,
    pipeline_rows,
    reviews,
    statements,
)
from dashboard.views import deck
from dashboard.views.words import asked, cover_more, covering_lines, day_short, owner_chip, short_date, step_short_words, trend_words, with_owner

QUESTIONS_SHOWN = 3
ACTIONS = {"call": "Prepare the call", "ask": "Ask AI", "write": "Write back what happened", "notes": "Notes written at the firm", "forecast": "Forecast", "trained": "Trained model"}
# each action in a few words, for a narrow button (the label stays its full name)
def role_shown(who: str, role: str) -> str:
    """The person's role as the page draws it beside the name: nothing when the name already says it."""
    return "" if role and role.lower() in who.lower() else role


ACTIONS_SHORT = {"call": "Prepare the call", "ask": "Ask AI", "write": "Write back", "notes": "Notes", "forecast": "Forecast", "trained": "Trained model"}
STATUS = ("Stalled", "Lost")  # stages that are not a step of the way: said as they are on the strip
# Write back's words while it works, and for taking a note back (they were written in Account.tsx, against rule 31)
SAVING = "Saving your note and building the list again…"
TAKE_BACK = "Take the note back"
# under the heading of Write back's form: what this note is (the person's own notes say "no rule reads them")
WRITE_ABOUT = "This note goes on the company's record. The rules read it, and it can change the next step."
# at the top of a leader's own company, when a colleague wrote a note here (while covering for them)
NOTE_BY_ANOTHER = "{who} wrote a note on this company, dated {day}. It is under {where}."
TAKE_BACK_CONFIRM = "Take this note back? The list is built again without it."
TAKING_BACK = "Taking the note back…"
KEEP_IT = "Keep it"
OPEN_ON = "Open it on {day}"
NO_OUTCOME = "No outcome to add"
NO_OWNER = "No owner named"
CLOSED_STAGES = ("Signed Agreement", "Lost")
TONE_LOOK = {"Positive": "good", "Negative": "bad", "Mixed": "warn", "Neutral": ""}
TONE_GLYPH = {"Warming": "▲", "Cooling": "▼", "Steady": "▶"}


def rows_for(conn, user: dict, review: str) -> list[dict]:
    """The companies this person may open on this review date: every address of a company's page asks here first
    (the page, its proof, the call sheet, Ask and Write back), so a cover counts on each of them."""
    return access.visible(user, pipeline_rows(conn, review), review)


def choose(conn, user: dict, review: str) -> dict:
    """The companies this person may open, by name, and the one the page opens first (ABC Corp when it is theirs,
    as on the dashboard). A company seen through a cover says whose it is after its name."""
    rows = sorted(rows_for(conn, user, review), key=lambda row: row["account_name"])
    first = next((row for row in rows if row["account_name"] == "ABC Corp"), rows[0] if rows else None)
    return {
        "companies": [{"id": row["account_id"], "name": with_owner(row["account_name"], access.covered_owner(user, row, review))} for row in rows],
        "first": first["account_id"] if first else None,
    }


FEE = "Fee on file: {fee}"


def stage_strip(conn, row: dict, review: str) -> list[dict]:
    """The stages in the rules' own order (config/stages.yaml, funnel_rank) as a strip, each with its short name and
    its state: done before the company's stage, now at it, next after it. Target is on the strip only for a company at
    it. A stalled or lost company is said as it is: the stages up to the one it stood at before (its stage history) are
    done, then Stalled or Closed lost is now; after Stalled the stages it could still reach are next, after a loss
    none. Nothing is decided here: the stage is the rules'."""
    from dashboard.queries import stage_history
    from dashboard.views.pipeline import short_stage

    funnel = sorted((item for item in load_all()["stages"]["stages"] if int(item["funnel_rank"]) >= 0), key=lambda item: int(item["funnel_rank"]))
    stage = row["stage"]
    reached = stage
    if stage in STATUS:
        before = [item["stage"] for item in stage_history(conn, row["account_id"], review) if item["stage"] not in STATUS]
        reached = before[-1] if before else ""
    rank = next((int(item["funnel_rank"]) for item in funnel if item["id"] == reached), -1)
    out = []
    for item in funnel:
        if item["id"] == "Target" and reached != "Target":
            continue
        place = int(item["funnel_rank"])
        if stage in STATUS:
            if stage == "Lost" and place > rank:
                continue
            state = "done" if place <= rank else "next"
        else:
            state = "done" if place < rank else "now" if place == rank else "next"
        out.append({"stage": item["id"], "short": short_stage(item["id"]), "full": item["display"], "state": state})
    if stage in STATUS:
        at = len([item for item in out if item["state"] == "done"])
        out.insert(at, {"stage": stage, "short": short_stage(stage), "full": load_all()["stage_by_id"][stage]["display"], "state": "now"})
    return out
NEXT_ON_TODAY = "Next on today's list"


def fee_on_file(conn, row: dict, review: str) -> int | None:
    """The fee on file by the review date for the opportunity the rules speak of (the assessment's primary one), as
    Pipeline's column Fee reads it; None when there is none."""
    from dashboard.queries import assessment_details, fees_on

    found = (assessment_details(conn, review).get(row["account_id"]) or {}).get("primary_opportunity_id")
    return fees_on(conn, review, {row["account_id"]: found}).get(row["account_id"]) if found else None


def neighbours(conn, user: dict, row: dict, review: str) -> dict | None:
    """The companies before and after this one in Today's order on this date (monday.sort_out: Act, Push, Verify,
    Revive, then Hold as Today lists it), so the person can walk the list from the company's page. None for a role
    without Today, and for a company that is not on the person's Today on this date."""
    from dashboard.views import frame, monday

    if frame.TODAY not in access.pages(user):
        return None
    found = monday.sort_out(conn, reviews(conn), review, user)
    rest = {item["account_id"]: item for item in found.groups["rest"]}
    order = [*found.needed, *[rest[item["id"]] for group in monday.hold(list(rest.values()), found.owners) for item in group["companies"]]]
    ids = [item["account_id"] for item in order]
    if row["account_id"] not in ids:
        return None
    at = ids.index(row["account_id"])

    def one(item: dict | None) -> dict | None:
        if item is None:
            return None
        return {"id": item["account_id"], "name": with_owner(item["account_name"], found.owners.get(item["account_id"], "")), "step": item["title"] or "No action was chosen."}

    return {"prev": one(order[at - 1] if at > 0 else None), "next": one(order[at + 1] if at + 1 < len(order) else None), "label": NEXT_ON_TODAY}


def chips(conn, row: dict, review: str, user: dict, info: dict) -> list[dict]:
    """The labels under the company's name, in the rules' words. A colour never stands alone: each chip has its words.
    What the company needs is said in Today's word with its kind (Act, Push, Verify, Revive, Hold; monday.need), as on
    every page; the rules' own attention label is said in Background and proof (proof.priority, "attention")."""
    from dashboard import write_back
    from dashboard.views import icons, monday

    look, glyph = ui.TREND_LOOK.get(row["trend"] or "", ("", "·"))
    needs = monday.need(row)
    # part: which label a chip is, so the page places the four labels of the top (stage, trend, confidence, need) and
    # folds the others without reading a word. The stage carries its key, the trend its direction, and the confidence
    # how many of the three bars it fills (level).
    out = [
        {"text": row["label"], "dot": ui.STAGE_COLORS.get(row["stage"], "#aab2bd"), "part": "stage", "stage_key": deck.stage_key(row["stage"])},
        # icon: the drawing that stands for the label (views/icons.py). short: the label's own word when the drawing
        # says the rest ("High" beside the bars); the whole label stays as the drawing's name and tooltip.
        {"text": trend_words(row) or "No trend", "look": look, "glyph": glyph, "icon": icons.trend(row["trend"]), "part": "trend", "trend_kind": deck.trend_kind(row["trend"])},
        {"text": "Insufficient evidence", "look": "outline", "icon": icons.confidence(row["confidence"]), "part": "confidence", "level": 0}
        if row["confidence"] == "Insufficient evidence"
        else {"text": f"{row['confidence'] or ''} confidence", "icon": icons.confidence(row["confidence"]), "short": row["confidence"] or "", "part": "confidence", "level": deck.confidence_level(row["confidence"])},
        {"text": needs["word"], "kind": needs["kind"], "look": ui.ATTENTION_LOOK.get(row["attention"] or "", ""), "part": "need"},
    ]
    tone = account_tones(conn, review).get(row["account_id"])
    if tone and tone.get("direction"):
        tone_look = "warn" if tone["direction"] == "Cooling" and tone["tone"] != "Negative" else TONE_LOOK.get(tone["tone"], "")
        out.append({"text": f"Tone: {tone['tone'].lower()}, {tone['direction'].lower()}", "look": tone_look, "glyph": TONE_GLYPH.get(tone["direction"], ""), "title": "A reading of the words, not evidence", "icon": "tone", "short": f"{tone['tone']}, {tone['direction'].lower()}", "part": "tone"})
    if not row["on_target_list"]:
        out.append({"text": "Not on the original target list", "look": "outline", "part": "off_list"})
    from_files = (info.get("from_files") or {}).get(row["account_id"])
    joined = (info.get("joined") or {}).get(row["account_id"]) or []
    if from_files:
        out.append({"text": f"From your files: {from_files}", "look": "files", "icon": "record", "part": "files"})
    elif [name for name in joined if name != write_back.label()]:
        out.append({"text": "Records from your files", "look": "files", "icon": "record", "part": "files"})
    elif joined:
        out.append({"text": "A note written here", "look": "files", "icon": "note", "part": "files"})
    fee = fee_on_file(conn, row, review)
    if fee:
        out.append({"text": FEE.format(fee=f"${fee:,}"), "icon": "money", "short": f"${fee:,}", "part": "fee"})
    if access.scope(user) == "all":
        out.append({"text": f"Account leader: {row['owner'] or NO_OWNER}", "look": "outline", "part": "owner"})
    elif access.covered_owner(user, row, review):
        out.append({"text": owner_chip(access.covered_owner(user, row, review)), "look": "outline", "part": "owner"})
    return out


def heartbeat(conn, row: dict, review: str, details: dict | None = None) -> dict:
    """Look B's row under the step: the company's heartbeat line and two figures. quiet: the days since its last real
    step (the rules' own quiet_days, as Today and Pipeline say it; None when there is none); pulse: its records of the
    last 26 weeks (deck.pulses), with the line in words and the words of its two ends; figures: the attention points
    (the number of the tab "Priority and profile", which says what they are made of) and the days quiet, each with its
    short label and the full words for the small "i". Nothing here is new: each number is one the page already says."""
    from dashboard.views import pipeline, proof

    details = assessment_details(conn, review) if details is None else details
    quiet = (details.get(row["account_id"]) or {}).get("quiet_days")
    line = deck.pulses(conn, [row["account_id"]], review, details)[row["account_id"]]
    said = deck.pulse_words()
    points = row["priority_score"]
    return {
        "quiet": quiet,
        "quiet_label": deck.quiet_label(quiet),
        "pulse": line,
        "pulse_name": deck.pulse_name(line),
        "pulse_labels": said,
        "figures": [
            deck.figure("points", points, proof.POINTS_SHORT, info=pipeline.POINTS_HELP),
            deck.figure("quiet", quiet, deck.quiet_label(quiet), info=said["quiet_info"]),
        ],
    }


def write_back_part(conn, row: dict, review: str, user: dict, dates: list[str]) -> dict | None:
    """Write back what happened: the form when a note may be written on this date, and the notes written at the firm
    on this company, each with what the rules read in it. None when there is nothing to show."""
    from dashboard import write_back
    from dashboard.views import voice

    may = write_back.may_write(user, row, review)
    notes = write_back.notes_on(conn, row["account_id"], review)
    # the notes file cannot be read (another program saved it): one sentence that names it, and the page works on
    problem = write_back.problem()
    if not may and not notes and not problem:
        return None
    span = write_back.window(dates, review)
    form = None
    if may and span:
        form = {
            # the form's own heading and what its note is: beside "My notes" (which no rule reads) it must be seen
            # at once that this is the other thing (the exploratory tester, November 28, 2026)
            "title": ACTIONS["write"],
            "about": WRITE_ABOUT,
            "label": "What happened on the call?",
            "placeholder": "For example: Walked the General Counsel through the terms. Legal has no more comments.",
            "max_chars": int(write_back.settings().get("max_chars") or 1200),
            "day_label": "Date of the call",
            "day": span[1],
            "first_day": span[0],
            "last_day": span[1],
            "outcome_label": "Outcome, in words the rules know (optional)",
            "outcomes": [NO_OUTCOME, *write_back.outcomes()],
            "outcome_help": "The sentence you pick is added to the end of your note. The rules read it like any other note.",
            "note": f"Date it on or before {ui.long_date(span[1])}.",
            "button": "Save the note",
            "busy": SAVING,
            "again": "Write another note",
        }
    return {
        "form": form,
        # "Speak the note" beside the note box: its words, or None when there is no box or CALDER_VOICE is off
        "voice": voice.words(form["button"]) if form else None,
        "problem": problem,
        "elsewhere": f"Notes are written on the last review date, {ui.long_date(dates[-1])}." if may and not span else "",
        "last": dates[-1],
        # the link beside "elsewhere", to this company on the last review date
        "open_on": OPEN_ON.format(day=ui.long_date(dates[-1])) if may and not span else "",
        "notes_title": "Notes written at the firm on this company" if notes else "",
        "notes": [
            {
                "id": note["note_id"],
                "head": f"{ui.long_date(note['day'])} · written at the firm by {written_by(note['author'], row.get('owner'))}",
                "body": note["body"],
                "read_as": " ".join(write_back.reading_lines(note)),
                "mine": bool(may and note["author"] == user.get("name")),
            }
            for note in notes
        ],
        "delete": TAKE_BACK,
        "delete_confirm": TAKE_BACK_CONFIRM,
        "delete_yes": TAKE_BACK,
        "delete_no": KEEP_IT,
        "delete_busy": TAKING_BACK,
    }


def written_by(author: str, owner: str | None) -> str:
    """Who wrote a note: the author's name, and, when the author is a colleague a cover in config/roles.yaml lets open
    this leader's companies, that they wrote it covering for the leader. The note's file keeps the author's own name."""
    if not author:
        return "a person not named"
    owner = (owner or "").strip()
    if owner and author.strip().lower() != owner.lower():
        for item in access.covers():
            if (item["by"].get("name") or "").lower() == author.strip().lower() and (item["for"].get("name") or "").lower() == owner.lower():
                return f"{author}, covering for {owner}"
    return author


def written(conn, row: dict, review: str, result: dict) -> dict:
    """What the rules answered for this company before the note was saved or deleted, and what they answer now."""
    from dashboard import write_back

    before = result.get("before") or {}
    after = write_back.snapshot(conn, row["account_id"], review)
    saved = result.get("kind") == "saved"
    items = write_back.changes(before, after) if before else []
    changed = [item for item in items if item["changed"]]

    def shown(value) -> str:
        # a step is written as a sentence; its full stop is dropped so the line ends once
        return str(value if value not in (None, "") else "Not named").rstrip(".")

    lines = [
        {"what": item["what"], "text": f"was {shown(item['was'])}, now {shown(item['now'])}." if item["changed"] else f"{shown(item['now'])}.", "same": "" if item["changed"] else "The same as before.", "changed": item["changed"]}
        for item in items
    ]
    extra = []
    if saved:
        mine = next((note for note in write_back.notes_on(conn, row["account_id"], review) if note["note_id"] == result.get("note_id")), None)
        if mine:
            extra.append({"title": "What the rules read in your note.", "text": " ".join(write_back.reading_lines(mine))})
    new_checks = [text for text in after.get("checks") or [] if text not in (before.get("checks") or [])]
    old_checks = [text for text in before.get("checks") or [] if text not in (after.get("checks") or [])]
    if new_checks:
        extra.append({"title": "Why the confidence is what it is now.", "text": " ".join(new_checks)})
    if old_checks:
        extra.append({"title": "No longer said about the confidence.", "text": " ".join(old_checks)})
    answered = [text for text in before.get("questions") or [] if text not in (after.get("questions") or [])]
    asked = [text for text in after.get("questions") or [] if text not in (before.get("questions") or [])]
    if answered:
        extra.append({"title": "No longer an open question.", "text": " ".join(answered)})
    if asked:
        extra.append({"title": "A new open question.", "text": " ".join(asked)})
    if not items:
        count = ""
    elif changed:
        count = f"{len(changed)} of {len(items)} answers changed. The written rules decided each one."
    else:
        count = "Nothing the rules decide changed."
    return {
        "head": "Your note was saved, and the list was built again." if saved else "Your note was deleted, and the list was built again without it.",
        "count": count,
        "items": lines,
        # the React page shows the answers that changed and folds the rest under these words
        "same_title": f"{len(items) - len(changed)} {'answer is' if len(items) - len(changed) == 1 else 'answers are'} the same as before" if len(items) > len(changed) else "",
        "extra": extra,
    }


LABELS = {
    "date": "Review date",
    # look B: the review date as one small box with an arrow on each side (Today's words for its own arrows)
    "before": "The review date before",
    "after": "The review date after",
    "close": "Close",
    "questions": "Questions to confirm before you call",
    "next": "Next step",
    "proof": "Background and proof",
}


def labels(user: dict) -> dict:
    """The page's own words: the way back to the person's list (frame.back), the date picker, Close, and the headings."""
    from dashboard.views import frame

    back = frame.back(user)
    return {"back": back["label"] if back else "", **LABELS}


def page(conn, user: dict, account_id: str, review: str, info: dict) -> dict | None:
    """The company's page on one review date, top to bottom; None when the person may not open this company."""
    from dashboard import ask, write_back
    from dashboard.views import contact, icons, monday, proof

    dates = reviews(conn)
    row = next((item for item in rows_for(conn, user, review) if item["account_id"] == account_id), None)
    if row is None:
        return None
    notes = []
    if row["land_expand_note"]:
        notes.append(row["land_expand_note"])
    # a note written here by somebody else (a colleague who covered): its leader sees that at the top of the page,
    # not only after opening Write back (the exploratory tester, November 28, 2026). The newest one is named.
    if access.scope(user) == "own" and (row.get("owner") or "").strip().lower() == (user.get("name") or "").strip().lower():
        others = [note for note in write_back.notes_on(conn, account_id, review) if note["author"] and note["author"] != user.get("name")]
        if others:
            last = max(others, key=lambda note: note["day"])
            notes.append(NOTE_BY_ANOTHER.format(who=last["author"].strip(), day=ui.long_date(last["day"]), where=ACTIONS["write"]))
    newer = newer_records(conn, account_id) if review == dates[-1] else 0
    said = statements(conn, account_id, review)
    # the sentences that ask, and the ones that state what is not on the file: a statement is not a question to confirm
    questions, stated = asked(list(dict.fromkeys(ui.plain(item["text"]) for item in said if item["kind"] == "UNKNOWN")))
    tabs = [*proof.TABS, *([proof.way_name()] if proof.way_shown(conn, row, review, user) else [])]
    details = assessment_details(conn, review)
    said = deck.words()
    actions = ["call"]
    if ask.may_ask(user, row, review):
        actions.append("ask")
    if write_back.may_write(user, row, review):
        actions.append("write")
    elif write_back.notes_on(conn, account_id, review):
        actions.append("notes")
    # the forecast, last: it decides nothing, so it never comes before what the person does (rules 1 and 34)
    actions.append("forecast")
    # the trained model, after the forecast: it decides nothing either (dashboard/trained.py; side branch trained-model)
    actions.append("trained")
    return {
        "id": account_id,
        "name": row["account_name"],
        "review": review,
        "review_words": ui.long_date(review),
        "dates": [{"review": day, "short": short_date(day, dates[-1]), "words": ui.long_date(day)} for day in dates],
        "chips": chips(conn, row, review, user, info),
        # "Covering for Daniel Reyes until December 14, 2026" on a company the person opens through a cover
        "cover": covering_lines(user, review, [row]),
        **cover_more(user, review, [row]),
        "notes": notes,
        "newer": {
            "title": "Newer records are on file",
            "text": f"{newer} {'record is' if newer == 1 else 'records are'} dated after {ui.long_date(review)}, the last review date. "
            f"{'It is' if newer == 1 else 'They are'} not counted on this page, so the stage and the next step below may be out of date. "
            "Read the newer records before you act.",
        }
        if newer
        else None,
        "next": {
            "label": "Next step",
            "step": row["title"] or "No action was chosen.",
            "who": row["who"] or "Not named",
            "channel": row["channel"] if row["channel"] and row["channel"] != "None" else "",
            # the drawing that stands for the channel; its word is the drawing's name and tooltip
            "channel_icon": icons.channel(row["channel"]),
            "why": row["reason"] or "",
            # the step and its one reason line in a few words, and the person it names (words.step_short_words)
            **{key: value for key, value in step_short_words(row, details.get(account_id), review).items() if key != "quiet"},
            # the role once: the playbook's person often says it already ("Jordan Hale, General Counsel"), and the page
            # drew it a second time beside the name (role_shown is what is drawn; role stays for the other readers)
            "role_shown": role_shown(row["who"] or "", step_short_words(row, details.get(account_id), review)["role"]),
        },
        # the people of the step: the email it calls for, ready to send from the person's own email app, and for a
        # meeting step a calendar file that proposes a time (contact: beside the person; contact_actions: the people)
        **contact.part(conn, row, review, user, dates[-1]),
        # the stage as a strip of the rules' stages, and the review date in a few words
        "stage_strip": stage_strip(conn, row, review),
        "review_short": day_short(review),
        # what the company needs, in Today's word with its kind (the need's chip says the same), and its stage's key
        "need": monday.need(row),
        "stage_key": deck.stage_key(row["stage"]),
        # the heartbeat line with its two figures: quiet, quiet_label, pulse, pulse_name, pulse_labels, figures
        **heartbeat(conn, row, review, details),
        "actions": [{"key": key, "label": ACTIONS[key], "short": ACTIONS_SHORT[key], "icon": icons.action(key)} for key in actions],
        "questions": {
            "title": "Questions to confirm before you call",
            "shown": questions[:QUESTIONS_SHOWN],
            "more": questions[QUESTIONS_SHOWN:],
            "more_label": f"{len(questions) - QUESTIONS_SHOWN} more",
            "also_title": load_all()["today"]["labels"]["also_not_known"] if stated else "",
            "also": stated,
            # the title in a few words, and how many statements stand under "Also not known" ("1 note"), for a chip
            # that opens them
            "short": said["to_confirm"],
            "notes": len(stated),
            "notes_label": (said["note_one"] if len(stated) == 1 else said["notes"].format(n=len(stated))) if stated else "",
        }
        if (questions or stated) and row["stage"] not in CLOSED_STAGES
        else None,
        # short, download_short, print_short: the sheet's name and its two buttons in a word each; sheet: where the
        # sheet is read as data (views/sheet.py), href: the page that prints, download_href: the file
        "call": {
            "note": "One page with what this page shows on this date. Print it from inside the sheet, or download it.",
            "download": "Download the call sheet",
            "note_label": "About the call sheet",
            "short": said["sheet"]["title"],
            "download_short": said["sheet"]["download"],
            "print_short": said["sheet"]["print"],
            "sheet": f"/api/accounts/{account_id}/sheet?review={review}",
            "href": f"/api/accounts/{account_id}/call-sheet?review={review}",
            "download_href": f"/api/accounts/{account_id}/call-sheet?review={review}&download=true",
        },
        "write": write_back_part(conn, row, review, user, dates),
        "info_moved": book.moved_line(info),
        "labels": labels(user),
        # what the fold "Background and proof" holds, said on the fold before it is opened
        "proof_label": proof.tabs_label(tabs),
        # how many tabs the fold holds, for its closed bar
        "proof_count": len(tabs),
        # the companies before and after this one on Today, to walk the list from here
        "neighbours": neighbours(conn, user, row, review),
    }


def outcome_ok(outcome: str) -> bool:
    from dashboard import write_back

    return outcome in ("", NO_OUTCOME, *write_back.outcomes())


def settings_max_chars() -> int:
    return int((load_all().get("write_back") or {}).get("max_chars") or 1200)
