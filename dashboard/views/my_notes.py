"""My notes, as plain data: the box at the side of a company's page, in the words of config/my_notes.yaml.

The notes are the person's own (dashboard/my_notes.py): the box is made only for an account leader on one of their
own companies, from that person's own file, and nobody else is handed it. Nothing here is read by a rule, a count or
another page, and nothing here calls a model: the button "Tidy with AI" is drawn only where a key is and live calls
are allowed, it carries its cost, and only its press sends anything (dashboard/tidy.py).
"""

from __future__ import annotations

from calder_abm.util import long_date
from dashboard import my_notes


def _note(note: dict, said: dict) -> dict:
    """One note as the box shows it: its words, its date (and "edited …"), and the mark of a tidied one."""
    when = long_date(note["written"])
    if note.get("edited"):
        when = f"{when} · {said['edited'].format(day=long_date(note['edited']))}"
    return {"id": note.get("id") or "", "text": note["text"], "date": when, "tag": said["tidied"] if note.get("tidied") else ""}


def box(user: dict, row: dict) -> dict | None:
    """The box "My notes" for this person on this company, or None when they keep none here (management, a colleague
    who covers, any other role): then the page draws nothing in its place."""
    if not my_notes.may_keep(user, row):
        return None
    from dashboard import tidy

    said = my_notes.words()
    conf = my_notes.settings()
    out = {
        "title": said["title"],
        "private": said["private"],
        "problem": "",
        "notes": [],
        "empty": said["empty"],
        "form": {"label": said["add_label"], "placeholder": said["placeholder"], "button": said["add"], "busy": said["adding"], "max_chars": int(conf["max_chars"])},
        "edit": {"button": said["edit"], "label": said["edit_label"], "save": said["save"], "cancel": said["cancel"]},
        "delete": {"button": said["delete"], "yes": said["delete_yes"], "no": said["delete_no"]},
        # what the box says once a change is done (the page says it through its live region too)
        "said": {"add": said["added"], "save": said["saved"], "delete": said["deleted"]},
        "ai": None,
        "ai_line": "",
    }
    try:
        shown = my_notes.notes(user, row)
    except my_notes.MyNotesFileError as exc:
        # the file cannot be read: the sentence, and nothing to add to or change (nothing is written over it)
        out.update({"problem": str(exc), "form": None})
        return out
    out["notes"] = [_note(note, said) for note in shown]
    if len(shown) >= int(conf["max_notes"]):
        out["form"] = None
        out["full"] = said["too_many"].format(limit=int(conf["max_notes"]))
    if shown:
        ready = tidy.state()
        ai = tidy.words()
        if ready["ready"]:
            out["ai"] = {
                "button": ai["button"].format(cost=tidy.cost_words([note["text"] for note in shown])),
                "busy": ai["busy"],
                "help": ai["help"].format(model=ready["model"]),
            }
        # No key here, or saved answers only: the button is not drawn and the box says nothing of AI. (It said Ask AI's
        # sentence, "Saved answers only on this computer: nothing new is sent to the AI.", which in a box of private
        # notes with no AI button read as unrelated: the exploratory tester, November 28, 2026. ai_line stays "".)
    return out


def draft(result: dict) -> dict:
    """What a press of "Tidy with AI" answered, as the box shows it: a draft beside the notes, or one sentence."""
    from dashboard import tidy

    ai = tidy.words()
    if result["status"] != "draft":
        return {"status": result["status"], "why": result["why"]}
    said = my_notes.words()
    return {
        "status": "draft",
        "tag": ai["tag"],
        "title": ai["draft_title"],
        "line": ai["draft_line"].format(model=result["model"], cost=f"{result['cost']:.4f}"),
        "notes": [_note(note, said) | {"written": note["written"], "tidied": note["tidied"]} for note in result["notes"]],
        "use": ai["use"],
        "using": ai["using"],
        "leave": ai["leave"],
        "before": result["before"],
        "seal": result["seal"],
    }


def for_sheet(user: dict, row: dict) -> dict | None:
    """The person's own notes for their own call sheet (dashboard/call_sheet.py), or None when there is none to print
    (and for anyone who keeps none here). A file that cannot be read prints nothing: the company's page says it."""
    if not my_notes.may_keep(user, row):
        return None
    try:
        shown = my_notes.notes(user, row)
    except my_notes.MyNotesError:
        return None
    if not shown:
        return None
    said = my_notes.words()
    return {"title": said["sheet_title"], "line": said["sheet_line"], "notes": [_note(note, said) for note in shown]}
