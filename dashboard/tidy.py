"""Tidy with AI: a tidier version of a person's own notes on one company, as a draft beside them.

One press, on the button that carries the cost, sends the words of that person's notes on that one company to the
model Ask uses, and nothing else: no record, no stage, no step, no other company. The company's name and the names of
its people on file are replaced by marks ([Name 1]) before anything is sent and put back afterwards. The answer is a
draft: the notes are unchanged until the person presses "Use this", and the service takes back only a draft it made
itself for the notes as they still are (a seal). Code checks every draft (check): it must be written from every note
given, name nothing and hold no number that the notes do not, and be no longer than they are; a draft that fails is
not shown. No draft is saved anywhere, so there is no saved answer for this button: where no key is, or with
CALDER_AI_LIVE=off, nothing is sent, even by a request made by hand.

The model decides nothing and nothing here reaches the rules: the notes it tidies are read by no rule (AGENTS.md
rule 38), and the tidier version is kept in the same private file (dashboard/my_notes.py).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time

from calder_abm import ai_adviser
from calder_abm.ai_adapters import TIMEOUT_SECONDS, empty_usage, failure_kind, live_client, request_for
from calder_abm.ai_reader import _add_usage, _key_for, _model_settings, _parse_json, call_model, estimate_cost, live_allowed
from calder_abm.config_loader import load_all
from dashboard import access, ask, my_notes

MARK = re.compile(r"\[Name \d+\]")
NUMBER = re.compile(r"\d+")
# what one line of plain text does not hold, once the marks are out: what an answer of Ask may not hold
# (dashboard/ask.py, MARKUP_RE: angle and square brackets, a backtick, a bar, a web address, a line break), and a star
MARKUP = re.compile(ask.MARKUP_RE.pattern + r"|\*")
RECORDED = "Pressed Tidy with AI"  # the action's words in the record of what was done (dashboard/record.py)

# a draft is taken back only from this copy of the service, as it runs now
_SECRET = secrets.token_bytes(32)


def settings() -> dict:
    return load_all()[my_notes.FILE]["tidy"]


def words() -> dict:
    return settings()["words"]


def state() -> dict:
    """Can a draft be asked for from this computer? Ask's own answer (the same model and key): never a key value."""
    return ask.state()


def schema() -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["notes"],
        "properties": {
            "notes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["text", "from"],
                    "properties": {"text": {"type": "string"}, "from": {"type": "array", "items": {"type": "integer"}}},
                },
            }
        },
    }


# ----------------------------------------------------------------------------- what is sent


def hide(texts: list[str], names: list[str]) -> tuple[list[str], dict[str, str]]:
    """The notes with each name on file replaced by a mark, and what each mark stands for. A mark the person typed
    themselves stands for itself."""
    back = {found: found for text in texts for found in MARK.findall(text)}
    number = 1 + max((int(NUMBER.search(mark).group()) for mark in back), default=0)
    out = list(texts)
    for name in sorted({name for name in names if name and name.strip()}, key=len, reverse=True):
        pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", re.IGNORECASE)
        if not any(pattern.search(text) for text in out):
            continue
        mark = f"[Name {number}]"
        number += 1
        back[mark] = name
        out = [pattern.sub(mark, text) for text in out]
    return out, back


def show(text: str, back: dict[str, str]) -> str:
    return MARK.sub(lambda found: back.get(found.group(), found.group()), text)


def body_text(sent: list[str]) -> str:
    return "Notes:\n" + "\n".join(f"{number}. {text}" for number, text in enumerate(sent, start=1))


def _names(conn, account_id: str) -> list[str]:
    """Every name that must not reach the model: the companies on the list and this company's people (as for Ask),
    and the firm's own people, who are in no record of the company but may be typed in a note: everyone in
    config/roles.yaml (the person signed in too) and every owner written on the target list."""
    firm = [str(user.get("name") or "") for user in access.users()]
    firm += [row[0] or "" for row in conn.execute("SELECT DISTINCT owner FROM accounts")]
    return [*ai_adviser._name_map(conn, account_id), *firm]


def estimate(texts: list[str], cfg: dict | None = None) -> dict:
    """What one press sends and costs at most: every try the settings allow, each with a full-length answer."""
    cfg = cfg or load_all()
    conf = cfg[my_notes.FILE]["tidy"]
    tries = 1 + int(conf["retries"])
    prompt = int((len(conf["instructions"]) + len(body_text(texts))) / 4) + 300
    model = ask.model_id(cfg)
    try:
        prices = _model_settings(cfg, model)["price_per_million"] if model else {}
    except Exception:  # noqa: BLE001  (a model that is not in the list: the state says so, and no button is drawn)
        prices = {}
    return {"model": model, "calls": tries, "cost": estimate_cost({"input": prompt * tries, "output": int(conf["max_output_tokens"]) * tries}, prices)}


def cost_words(texts: list[str]) -> str:
    return f"about ${estimate(texts)['cost']:.3f}"


# ----------------------------------------------------------------------------- the check


def check(parsed, sent: list[str], cfg: dict | None = None) -> list[str]:
    """What is wrong with a draft, for the tests and the next try; never shown on a page. Empty: it passed."""
    cfg = cfg or load_all()
    conf = cfg[my_notes.FILE]
    if not isinstance(parsed, dict) or set(parsed) != {"notes"} or not isinstance(parsed["notes"], list):
        return ["the answer does not have the agreed shape"]
    items = parsed["notes"]
    if not items:
        return ["the answer holds no note"]
    if len(items) > len(sent):
        return ["the answer holds more notes than were given"]
    problems, used = [], set()
    marks = {mark for text in sent for mark in MARK.findall(text)}
    numbers = {number for text in sent for number in NUMBER.findall(MARK.sub("", text))}
    for place, item in enumerate(items, start=1):
        if not isinstance(item, dict) or set(item) != {"text", "from"} or not isinstance(item["text"], str) or not isinstance(item["from"], list):
            return ["the answer does not have the agreed shape"]
        text = item["text"].strip()
        bare = MARK.sub("", text)
        if not bare.strip():
            problems.append(f"note {place} has no words")
        if MARKUP.search(bare):
            problems.append(f"note {place} is not one line of plain text")
        if len(text) > int(conf["max_chars"]):
            problems.append(f"note {place} is longer than {conf['max_chars']} characters")
        if set(MARK.findall(text)) - marks:
            problems.append(f"note {place} has a mark that was not given")
        if set(NUMBER.findall(bare)) - numbers:
            problems.append(f"note {place} has a number that is in no note given")
        sources = item["from"]
        if not sources or any(isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(sent) for n in sources):
            problems.append(f"note {place} does not list the notes it was written from")
        else:
            used.update(sources)
    if not problems and used != set(range(1, len(sent) + 1)):
        problems.append("a note that was given is listed by no tidy note")
    room = sum(len(text) for text in sent) * (1 + float(conf["tidy"]["longer_by"])) + int(conf["tidy"]["longer_room"])
    if sum(len(item["text"].strip()) for item in items) > room:
        problems.append("the answer is longer than the notes given")
    return problems


# ----------------------------------------------------------------------------- the seal


def _seal(user: dict, account_id: str, before: str, notes: list[dict]) -> str:
    said = json.dumps([str(user.get("id")), account_id, before, [[note["text"], note["written"], note["tidied"]] for note in notes]], ensure_ascii=False)
    return hmac.new(_SECRET, said.encode("utf-8"), hashlib.sha256).hexdigest()


# ----------------------------------------------------------------------------- the press


def failed_words(kind: str) -> str:
    """One calm sentence for a call that failed, then that nothing was kept: the kinds' words are Ask's own
    (config/ask.yaml, ai_failed), so every AI place says the same; never the error's name or message."""
    conf = ask.settings()
    said = conf["saved_only"] if kind == "saved_only" else (conf["ai_failed"].get(kind) or conf["ai_failed"]["other"])
    return f"{said.replace('{seconds}', str(TIMEOUT_SECONDS))} {words()['failed_after']}"


def tidy(conn, user: dict, row: dict, allow_live: bool = False, sender=None, sleeper=time.sleep, review: str | None = None) -> dict:
    """A tidier version of this person's notes on this company.

    allow_live: the person pressed the button that carries the cost. Without it nothing is sent.
    sender(body) -> (text, usage, finish) stands in for the model in tests.

    Returns {"status": "draft" | "failed" | "unavailable", ...}. Only "draft" carries notes, with the seal that
    use() takes back. Nothing is written: not the notes, not an answers file. A press that sends adds one row to
    the record of what was done, with the cost shown and never a word of the notes.
    """
    cfg = load_all()
    conf = cfg[my_notes.FILE]["tidy"]
    said = conf["words"]
    out = {"status": "unavailable", "notes": [], "why": "", "calls": 0, "cost": 0.0, "model": ask.model_id(cfg)}
    if not my_notes.may_keep(user, row):
        raise my_notes.MyNotesError(my_notes.words()["not_yours"])
    shown = my_notes.notes(user, row)
    if not shown:
        out["why"] = said["none"]
        return out
    model = out["model"]
    if not allow_live or not model:
        out["why"] = said["no_key"]
        return out
    if not live_allowed():
        # saved answers only: checked here too, so a request made by hand sends nothing (and no stand-in is called)
        out.update({"why": ask.settings()["saved_only"], "saved_only": True})
        return out
    if sender is None and not _key_for(model, cfg):
        out["why"] = said["no_key"]
        return out
    sent, back = hide([note["text"] for note in shown], _names(conn, row["account_id"]))
    offered = cost_words([note["text"] for note in shown])
    body = body_text(sent)
    total = empty_usage()
    client, parsed, problems = None, None, ["nothing came back"]
    tries = 1 + int(conf["retries"])
    try:
        for attempt in range(tries):
            if sender is None:
                if client is None:
                    client = live_client(model, _key_for(model, cfg))
                payload = request_for(model, conf["instructions"].strip(), body, schema(), int(conf["max_output_tokens"]), _model_settings(cfg, model).get("reasoning") or {})
                text, usage, _finish = call_model(model, payload, client, sleeper)
            else:
                text, usage, _finish = sender(body)
            out["calls"] += 1
            _add_usage(total, usage)
            parsed, bad = _parse_json(text or "")
            problems = ["the answer is not valid JSON"] if bad else check(parsed, sent, cfg)
            if not problems:
                break
            if attempt + 1 < tries:
                body = body_text(sent) + "\nYour last answer was not accepted: " + "; ".join(problems[:5]) + ". Answer again and fix this."
    except Exception as exc:  # noqa: BLE001 (no internet, a refused call, a missing package: say which kind, never its name or message)
        out.update({"status": "failed", "failed": failure_kind(exc), "cost": estimate_cost(total, ask._prices(cfg, model))})
        out["why"] = failed_words(out["failed"])
        _record(user, row, review, len(shown), offered, "The call failed; nothing was changed.")
        return out
    out["cost"] = estimate_cost(total, ask._prices(cfg, model))
    if problems:
        # the problems stay in the answer for the tests, never on the page
        out.update({"status": "failed", "failed": "check", "problems": problems, "why": failed_words("check")})
        _record(user, row, review, len(shown), offered, "The draft did not pass the check and was not shown.")
        return out
    notes = [
        {
            "text": my_notes.clean(show(item["text"].strip(), back)),
            "written": max(shown[number - 1]["written"] for number in item["from"]),
            "tidied": model,
        }
        for item in parsed["notes"]
    ]
    before = my_notes.stamp(shown)
    out.update({"status": "draft", "notes": notes, "before": before, "seal": _seal(user, row["account_id"], before, notes)})
    _record(user, row, review, len(shown), offered, f"A draft of {len(notes)} was shown beside them; the notes are unchanged until Use this is pressed.")
    return out


def _record(user: dict, row: dict, review: str | None, count: int, offered: str, outcome: str) -> None:
    from dashboard import record

    record.add(user, RECORDED, {"id": row["account_id"], "name": row.get("account_name") or ""}, review,
               f"For {count} of their own notes on this company (the names on file are replaced before anything is sent; the words are not recorded); cost shown: {offered}. {outcome}")


def use(user: dict, row: dict, before: str, notes: list[dict], seal: str) -> None:
    """Replace the person's notes on this company by a draft this service made for them, after "Use this". A draft
    that is not this service's own, or that was written from notes that have changed since, changes nothing."""
    try:
        kept = [{"text": str(note["text"]), "written": str(note["written"]), "tidied": str(note["tidied"])} for note in notes]
    except (KeyError, TypeError):
        kept = []
    if not kept or not hmac.compare_digest(_seal(user, row["account_id"], str(before), kept), str(seal)):
        raise my_notes.MyNotesError(words()["changed"])
    my_notes.replace(user, row, str(before), kept)
