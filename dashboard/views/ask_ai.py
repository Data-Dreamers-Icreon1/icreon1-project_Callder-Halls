"""Ask AI, as plain data: the words around the question box, and an answer shaped for the page.

The asking itself is dashboard/ask.py, unchanged: the model gets one company's record with every name replaced, only
after the person said yes where the cost is shown; code checks every answer, and a saved answer fits one record
exactly (AGENTS.md rules 23 and 23a). The words are the Streamlit page's (app.py, _ask, _cited, _ask_result).
Nothing here calls a model, and no key is ever read or shown: the page is told only whether one is here.
"""

from __future__ import annotations

from dashboard import ui
from dashboard.views.words import long_dates, name_list, with_owner


def _same(text: str) -> str:
    return " ".join((text or "").lower().split()).rstrip("?")


def hint() -> str:
    """Under an answer this computer cannot ask for: saved answers only (CALDER_AI_LIVE=off), or no key."""
    from dashboard import ask

    return ask.saved_only() or "A new answer needs the key on this computer."


def saved_hint(conn, account_id: str, review: str, user: dict) -> str:
    """Where a saved answer can be seen, when this computer cannot ask a new question. Only the companies the
    person reading may open are named (AGENTS.md rule 13): the saved answers are one file for everyone, so each is
    kept only when access.may_open says this person opens that company on that answer's review date. A company seen
    through a cover carries its owner's name, as on every page."""
    from dashboard import access, ask

    saved = ask.saved_for()
    if not saved:
        return "No answer is saved yet."
    rows = {row["account_id"]: dict(row) for row in conn.execute("SELECT account_id, account_name, owner FROM accounts")}
    mine = [item for item in saved if item["account_id"] in rows and access.may_open(user, rows[item["account_id"]], item["review"])]
    if not mine:
        return ask.settings()["saved_none_yours"]
    if any(item["account_id"] == account_id and item["review"] == review for item in mine):
        return "A saved answer is here for this company on this date: press the question below."
    where = []
    for item in mine:
        row = rows[item["account_id"]]
        where.append(f"{with_owner(row['account_name'], access.covered_owner(user, row, item['review']))} as of {ui.long_date(item['review'])}")
    return f"Saved answers need no key. There is one for {name_list(where, limit=4)}."


def box(conn, row: dict, review: str, user: dict) -> dict:
    """The words around the question box, and whether a new question can be sent from this computer. user is the
    person signed in: the line about saved answers names only companies that person may open."""
    from dashboard import ask

    ready = ask.state()
    cost = ask.estimate(conn, row["account_id"], review)
    return {
        "intro": f"Answers come only from this company's record as of {ui.long_date(review)}. Names are replaced before anything is sent.",
        "ready": bool(ready["ready"]),
        "agree": f"Send new questions (about ${cost['cost']:.3f} each)" if ready["ready"] else "",
        "agree_help": f"A new question sends this record, with the names replaced, to {ready['model']}. A saved answer is shown with no call and no cost." if ready["ready"] else "",
        "saved_only": "" if ready["ready"] else f"Only saved answers show on this computer. {saved_hint(conn, row['account_id'], review, user)}",
        "placeholder": f"What are we doing with {row['account_name']}?",
        "label": "Your question",
        "button": "Ask",
        "max_chars": int(ask.settings().get("max_question_chars") or 300),
        "offered": ask.rehearsed(row["account_name"]),
        "next_label": "Ask next",
        "cost": f"about ${cost['cost']:.3f}",
    }


def cited(item: dict, row: dict) -> dict:
    """One thing an answer rests on: its short line for the list of sources, and the whole of it for the box that
    opens from the number beside a sentence."""
    if item["kind"] == "record":
        where = f"{item['file']}, row {item['row']}" if item["row"] else item["file"]
        ref = f" ({item['reference']})" if item["reference"] else ""
        extra = " · ".join(part for part in (item["assertion"], item["method"], f"received {ui.long_date(item['received'])}" if item["received"] else "") if part)
        return {
            "n": item["n"],
            "date": ui.long_date(item["when"]),
            "line": f" · {item['label']} · {where}{ref} · {item['basis']}",
            "summary": f"{item['summary']} {extra}".strip(),
            "fields": [[str(name), str(value)] for name, value in item["fields"].items()],
        }
    if item["kind"] == "question":
        line = f"An open question on this page: {item['text']}"
    elif item["kind"] == "state":
        line = f"What the rules say on this date: {item['text']}"
    else:
        line = f"The next step the rules chose: {row['title'] or item['text']}"
    return {"n": item["n"], "date": "", "line": line, "summary": "", "fields": []}


def answer(result: dict, row: dict, ready: bool, cost: str) -> dict:
    """An answer as the page shows it. The number beside a sentence opens what that sentence rests on; one tag says
    it is a draft; everything else about the answer (where it came from, each source) is folded under Sources."""
    from dashboard import ask

    words = ask.settings()["words"]
    out: dict = {"status": result["status"], "question": result["question"], "head": f"You asked: “{result['question']}”"}
    offered = ask.rehearsed(row["account_name"])
    out["next"] = [text for text in offered if _same(text) != _same(result["question"])]
    if result["status"] == "unavailable":
        out["why"] = result["why"]
        out["hint"] = "" if ready else hint()
        # no saved answer fits the record as it is now: one press sends this question, and the press is the yes to its cost
        out["send"] = f"{'Answer again from the new records' if result.get('changed') else 'Send this question'} ({cost})" if ready else ""
        return out
    if result["status"] != "answered":
        out["cannot"] = words["cannot"]
        # a failed answer says so in one plain sentence (ask.failed_words); the checker's own list holds rule codes
        out["why"] = "Nothing in the record answers this." if result["status"] == "cannot" else result["why"]
        return out
    numbers = {item["id"]: item["n"] for item in result["cited"]}
    out["sentences"] = [{"text": long_dates(item["text"]), "cites": sorted(numbers[source] for source in item["sources"])} for item in result["sentences"]]
    out["cited"] = [cited(item, row) for item in result["cited"]]
    out["tag"] = words.get("tag") or "Draft"
    if result["saved"]:
        made = f"{words['saved']}: written by {result.get('model') or 'the AI'}" + (f" on {ui.long_date(result['created_at'][:10])}" if result.get("created_at") else "") + ". No call was made now."
    else:
        made = f"Written by {result.get('model') or 'the AI'} just now, for about ${result['cost']:.4f}. It is saved: the same question on the same record will not be sent again."
    out["sources_title"] = f"Sources ({len(result['cited'])})"
    out["made"] = f"{words['label']} {made}"
    out["traced"] = "Traced is not the same as verified: a note written at the firm can still be wrong."
    out["open_hint"] = "Open the record behind this sentence"
    return out
