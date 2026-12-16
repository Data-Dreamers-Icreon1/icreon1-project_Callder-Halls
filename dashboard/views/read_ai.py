"""Read the new notes with AI, as plain data for the page (Today, under the week's data).

The rules read a note only by the sentences in config/notes_phrases.yaml, so a note written in other words is kept
and shown, and the rules do not count it. The AI notes reader (calder_abm/ai_reader.py) can read such a note, with an exact
quote, and code checks every answer; the rules still decide (AGENTS.md). Nothing is sent before the person presses
the button that carries the cost, and only the notes reader is asked: the model is asked first, holding no lock, and
the list is then built in saved mode, so the next-step drafts replay their saved answers and no call is made while
the list is locked (read, below). Never a key value here, only whether one is set."""

from __future__ import annotations

import threading
import time

from dashboard import access, book

LABEL = "Read the new notes with AI"
NOTHING_ADDED = ""
ALL_READ = "Every note in the added files and every note written here was read: by the rules, or by a saved AI answer. Nothing is left to read."
NO_KEY = "No key is on this computer, so the AI cannot read here."
# said when the card's heading is pointed at; the card itself says what is waiting and what it costs
MORE = "The AI reads a note only with an exact quote from it. Code checks every answer, and the rules still decide."
CONFIRM = "Spend up to {cost} and read {what} with AI?"
YES = "Yes, read with AI"
NO = "No"
AFTER = "The list was built again with the answers."
HINT = "On a company with new records, Ask answers again from them."
BUSY = "The notes are being read with AI already. Wait for that to finish."
NOTHING = "There is nothing to read with AI. Nothing was sent."
# what book.rebuild writes after a live build: later builds of this list replay the saved readings
MARK = "This list was read with AI once. Later builds replay the saved answers.\n"
# One read at a time: a second press while one reads is refused, never queued, so nothing is sent twice.
READING = threading.Lock()


class NotRead(Exception):
    """The notes were not read. The message is one plain sentence for the page; status is the reply's HTTP status."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status
        self.text = text


def notes_words(count: int) -> str:
    return "1 note" if count == 1 else f"{count} notes"


def unread_line(count: int) -> str:
    """The notes the rules could not read: kept, and not counted. Never "counts for nothing", which told a person their
    note was useless (the build specification, 5.1 row 2)."""
    if count == 1:
        return "1 note is in words the rules do not know. It is kept on the record, and the rules do not count it."
    return f"{notes_words(count)} are in words the rules do not know. They are kept on the record, and the rules do not count them."


def box(user: dict) -> dict | None:
    """What the page shows: how many added notes the rules could not read and have no saved answer, whether the AI
    can read them from this computer, and the button with the cost. None for a person who adds nothing, or when
    nothing was added yet."""
    from dashboard import open_data

    if not access.can_add(user) or not book.manifest().get("sets") or not book.book_db().exists():
        return None
    state = open_data.ai_state()
    out: dict = {"label": LABEL, "model": state["model"], "ready": bool(state["ready"]), "count": 0, "line": "", "why": "", "button": "", "cost": "", "confirm": "", "yes": YES, "no": NO, "hint": HINT, "more": MORE}
    try:
        row = open_data.ai_estimate(book.book_db())["rows"][0]  # the notes reader; the drafts are not sent
    except Exception as exc:  # noqa: BLE001  (no model chosen, or a settings problem: the page says so and offers nothing)
        out["why"] = str(exc)
        return out
    count = int(row["count"])
    out["count"] = count
    if not count:
        out["line"] = ALL_READ
        return out
    what = notes_words(count)
    out["line"] = unread_line(count)
    cost = f"about ${row['cost']:.3f}"
    out["cost"] = cost
    if not state["ready"]:
        from dashboard.ask import saved_only

        out["why"] = saved_only() or NO_KEY  # saved answers only (CALDER_AI_LIVE=off), or no key: no button either way
        return out
    out["button"] = f"Read {'it' if count == 1 else 'them'} with AI ({cost})"
    out["confirm"] = CONFIRM.format(cost=cost, what=what)
    return out


def said(conn) -> dict:
    """What the page says after the read, from the list that was built again: the reader's own count line."""
    from calder_abm.ai_reader import quality_line

    return {"label": "Read with AI.", "after": f"{quality_line(conn)} {AFTER}", "hint": HINT, "lines_title": "", "lines": []}


def read(user: dict, list_lock, sender=None, sleeper=time.sleep) -> dict:
    """The press on "Yes, read with AI": read the waiting notes, then build the list again with the readings.

    The model is asked first, with no lock held (calder_abm/ai_reader.py, read_waiting: the notes and the request a
    live build would send). list_lock, the one lock of the account list (server/app.py, LIST_LOCK), is taken only for
    the build, which replays the saved readings and calls no model. So while the provider is slow every other page
    answers, and the wait on this card is one call's time limit at most per note.

    Returns the page's said (said, above). Raises NotRead with one plain sentence: another read under way (409),
    nothing to read (409), the AI failing (502: what happened, and that nothing more was sent, nothing was saved and
    the list is as it was), or the list not built (400, the list's own sentence)."""
    from calder_abm.ai_reader import read_waiting
    from calder_abm.db import connect
    from dashboard.ask import failed_words

    if not READING.acquire(blocking=False):
        raise NotRead(409, BUSY)
    try:
        offered = box(user)
        if not offered or not offered["button"]:
            raise NotRead(409, (offered or {}).get("why") or (offered or {}).get("line") or NOTHING)
        found = read_waiting(book.book_db(), sender=sender, sleeper=sleeper)
        if found["status"] == "failed":
            raise NotRead(502, failed_words(found["failed"], "read"))
        if found["status"] == "nothing":  # read meanwhile, from another tab
            raise NotRead(409, ALL_READ)
        with list_lock:
            try:
                built = book.rebuild(ai="saved")
            except book.BookError as exc:
                raise NotRead(400, str(exc)) from exc
            if built is not None:  # still a list with added files (not started again meanwhile)
                (book.book_dir() / book.AI_MARK).write_text(MARK, encoding="utf-8")
            conn = connect(book.current_db())
            try:
                return said(conn)
            finally:
                conn.close()
    finally:
        READING.release()


def read_everything(runs_dir=None) -> dict | None:
    """Read with AI on Open data (the Streamlit backup, the data admin): the whole list built live, the notes reader
    and the next-step drafts, as before. Every answer is held until the build has finished (ai_reader.answers_held),
    so when a call fails part-way nothing is kept and the list is as it was. Raises NotRead with one plain sentence."""
    from calder_abm.ai_reader import answers_held

    try:
        with answers_held():
            return book.rebuild(runs_dir, ai="live")
    except book.BookError as exc:
        raise NotRead(502 if _ai_kind(exc) else 400, problem(exc)) from exc


def _ai_kind(exc: BaseException) -> str:
    """The kind of AI failure behind a list that could not be built, or "" when the AI is not what failed."""
    from calder_abm.ai_adapters import failure_kind

    kind = failure_kind(exc.__cause__ or exc)
    return kind if kind in ("offline", "refused", "slow", "saved_only") else ""


def problem(exc: BaseException) -> str:
    """What the page says when the live build stopped: the plain sentence for the AI's failure (dashboard/ask.py,
    failed_words), never the provider's message; or, when the AI is not what failed, the list's own sentence."""
    from dashboard.ask import failed_words

    kind = _ai_kind(exc)
    return failed_words(kind, "read") if kind else str(exc)
