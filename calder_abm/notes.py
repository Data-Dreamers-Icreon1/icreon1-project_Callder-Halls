"""Read notes with the phrase list. Paraphrases are missed on purpose.

A known phrase is a fact only when the sentence states it. A sentence that asks about it ("Was there a
verbal yes?"), doubts it ("maybe", "They will give a verbal yes next week."), denies it ("we do not have
a verbal yes yet") or ties it to a condition ("if the budget is approved", "They said yes, if the fee
comes down.") is kept as a finding and makes no signal. So is a sentence that only wants it ("Still waiting
for a verbal yes."), that is about something else ("They said yes to a second meeting.") or that is taken
back later ("They said yes. Then they changed their mind."). The words are in config/notes_phrases.yaml.
This is a word check, not understanding: config/notes_phrases.yaml says what it looks at.

A note may come from a voice note, written by a speech recogniser: lower case, no apostrophes, no question
mark, few commas. So an apostrophe is never needed ("didnt" reads as "didn't"), spaces and line breaks
count as one space, and a question is also known by its words ("did they", "do we have").
"""

from __future__ import annotations

import re

from calder_abm.config_loader import load_all
from calder_abm.db import insert_many
from calder_abm.util import dumps, loads


def run(conn) -> None:
    cfg = load_all()
    phrases = _phrases(cfg)
    guard = guard_settings(cfg)
    model = cfg["signal_by_id"]
    rows = conn.execute(
        """
        SELECT r.*, m.account_id, m.confidence AS match_confidence
        FROM records r
        JOIN identity_matches m ON m.record_id = r.record_id
        WHERE r.record_type = 'note' AND m.account_id IS NOT NULL
        """
    ).fetchall()
    next_id = conn.execute("SELECT COALESCE(MAX(signal_id), 0) FROM signals").fetchone()[0] + 1
    signals = []
    findings = []
    for row in rows:
        row = dict(row)
        attrs = loads(row["attributes_json"])
        body = attrs.get("note_body") or ""
        readings = read(body, cfg, phrases=phrases, guard=guard)
        for item in readings:
            sentence = item["sentence"]
            signal_type = item["signal_type"]
            # hedged, denied or conditional: the phrase is there, the fact is not. No signal.
            findings.append(
                {
                    "record_id": row["record_id"],
                    "account_id": row["account_id"],
                    "note_id": attrs.get("source_id") or "",
                    "occurred_at": row.get("occurred_at"),
                    "category": item["category"],
                    "phrase": item["phrase"],
                    "signal_type": signal_type,
                    "sentence": sentence,
                }
            )
            if item["category"] != "matched" or signal_type not in model:
                continue
            meta = model.get(signal_type, {})
            signals.append(
                {
                    "signal_id": next_id,
                    "account_id": row["account_id"],
                    "record_id": row["record_id"],
                    "opportunity_id": row.get("opportunity_id") or None,
                    "signal_type": signal_type,
                    "occurred_at": row.get("occurred_at"),
                    "received_at": row.get("received_at"),
                    "program_id": None,
                    "person_name": row.get("person_name"),
                    "role": row.get("role"),
                    "match_confidence": row.get("match_confidence") or "confident",
                    "counts_for_stage": 1 if meta.get("counts_for_stage") else 0,
                    "source_file": "notes.csv",
                    "summary": (meta.get("known") or "Note.").replace("{date}", row.get("occurred_at") or ""),
                    "attributes_json": dumps({"detail": sentence, "loss_reason": "", "crm_stage": ""}),
                }
            )
            next_id += 1
        if not readings and body.strip():
            findings.append(
                {
                    "record_id": row["record_id"],
                    "account_id": row["account_id"],
                    "note_id": attrs.get("source_id") or "",
                    "occurred_at": row.get("occurred_at"),
                    "category": "unmatched",
                    "phrase": "",
                    "signal_type": "",
                    "sentence": body.strip()[:240],
                }
            )
    insert_many(conn, "signals", signals)
    insert_many(conn, "notes_findings", findings)


def read(body: str, cfg: dict | None = None, phrases: list[dict] | None = None, guard: dict | None = None) -> list[dict]:
    """What the phrase reader makes of one note: an item for each sentence that holds a known phrase.

    category is "matched" (a fact, it makes a signal), "hedged", "denied" or "conditional" (no signal).
    """
    cfg = cfg if cfg is not None else load_all()
    phrases = phrases if phrases is not None else _phrases(cfg)
    guard = guard if guard is not None else guard_settings(cfg)
    sentences = _sentences(body)
    out = []
    for index, sentence in enumerate(sentences):
        phrase = _longest(sentence, phrases)
        if not phrase:
            continue
        guard["signal_of"][phrase["phrase"]] = phrase["signal"]
        held = held_back(
            sentence,
            phrase["phrase"],
            guard,
            following=sentences[index + 1] if index + 1 < len(sentences) else "",
            previous=sentences[index - 1] if index else "",
        )
        out.append({"category": held or "matched", "phrase": phrase["phrase"], "signal_type": phrase["signal"], "sentence": sentence.strip()})
    return out


def _phrases(cfg: dict) -> list[dict]:
    return sorted(cfg["notes_phrases"]["phrases"], key=lambda row: len(row["phrase"]), reverse=True)


def _sentences(body: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", body.strip())
    return [part for part in parts if part.strip()]


def _longest(sentence: str, phrases: list[dict]) -> dict | None:
    low = _plain(sentence)
    for phrase in phrases:
        if phrase["phrase"] in low:
            return phrase
    return None


def _doubt(sentence: str, words: list[str]) -> bool:
    """A doubt word anywhere in the text. The AI reader's quote checker uses it too."""
    low = sentence.lower()
    for word in words:
        if " " in word:
            if word in low:
                return True
        elif re.search(rf"\b{re.escape(word)}\b", low):
            return True
    return False


def guard_settings(cfg: dict) -> dict:
    """The words that hold a known phrase back. The denial words are the AI reader's negation words."""
    settings = cfg["notes_phrases"]

    def words(key: str, inside: dict | None = None) -> list[str]:
        return [_plain(str(word)) for word in (settings if inside is None else inside).get(key) or []]

    nxt = settings.get("next_sentence") or {}
    other = settings.get("something_else") or {}
    reservation = settings.get("reservation") or {}
    only_no = settings.get("only_a_no") or {}
    denial = {str(word).lower() for word in (cfg.get("ai_reader") or {}).get("negation_words") or []}
    return {
        "denial": denial,
        # the same words as a speech recogniser writes them, and the phrase reader's own denial words
        "denial_plain": {_plain(word) for word in denial} | {word for word in words("more_denial_words") if " " not in word},
        "denial_cues": [word for word in words("more_denial_words") if " " in word],
        "window": int(settings.get("denial_window") or 4),
        "own_window": int(settings.get("denial_window_own_clause") or 0),
        "nobody": words("nobody_words"),
        "other_party": words("other_party_cues"),
        "condition": words("condition_words"),
        "clause_condition": words("clause_condition_words"),
        "not_condition": words("not_conditions"),
        "doubt": words("doubt_words") + words("more_doubt_words"),
        "doubt_lower": [str(word) for word in settings.get("doubt_words_lower_case") or []],
        "doubt_before": words("doubt_before_words"),
        "doubt_after": words("doubt_after_words"),
        "plan": words("plan_words"),
        "taken_back": words("taken_back_words"),
        "taken_back_before": words("taken_back_before_words"),
        "taken_back_later": words("taken_back_later"),
        "after_window": int(settings.get("after_window") or 3),
        "question_openers": words("question_openers"),
        "question_words": words("question_words"),
        "else_signals": {str(signal) for signal in other.get("signals") or []},
        "else_after": words("after", other),
        "else_unless": words("unless", other),
        "else_put_off": words("put_off", other),
        "reservation_signals": {str(signal) for signal in reservation.get("signals") or []},
        "reservation": words("words", reservation),
        "no_endings": words("endings", only_no),
        "no_words": int(only_no.get("at_most_words") or 0),
        "next_window": int(nxt.get("window") or 3),
        "next_condition": words("conditions", nxt),
        "next_doubt": words("doubts", nxt),
        "doubt_before_it": words("doubts", nxt) + words("doubts_before", nxt),
        "next_denial": words("denials", nxt),
        "fragment_words": int(nxt.get("condition_fragment_words") or 8),
        "signal_of": {_plain(str(row["phrase"])): str(row["signal"]) for row in settings.get("phrases") or []},
    }


def held_back(sentence: str, phrase: str, guard: dict, following: str = "", previous: str = "") -> str:
    """"hedged", "denied", "conditional" or "" for a sentence that holds a known phrase.

    It reads the statement that holds the phrase: the sentence, cut at a semicolon or a question mark,
    as in the AI reader's checker. Words inside the phrase itself are never looked at: "they are not
    interested" and "they will sign once legal finishes" are phrases. What follows the statement is the
    rest of the sentence after a semicolon, or else the next sentence.

    The checks, in order; the first that finds something decides (each is a function below):

    _asks         hedged       a question mark, a question's opening words, or a question's words before
                               the phrase ("spoke to anton did they give a verbal yes")
    _doubts       hedged       a doubt word anywhere in the sentence
    _denies       denied       a denial before the phrase ("didnt", "far from"; further back in its own
                               clause: "they have not yet given us a verbal yes"), a taking back before it
                               ("They withdrew their verbal yes."), "nobody" in its clause, a denial or a
                               taking back right after it, or another party after it
    _is_about_something_else
                  denied       a yes to something else ("They said yes to a second meeting.")
    _ends_in_a_no denied       the rest of the statement, or what follows, is only a no ("Verbal yes - no.")
    _is_taken_back_later
                  denied       taken back later in the note ("Then they changed their mind.")
    _has_a_condition
                  conditional  a condition before or after the phrase
    _has_a_reservation
                  conditional  a yes with a "but" ("They said yes but the board must still approve.")
    _is_only_wanted
                  hedged       the future, a hope, a plan or a belief ("Still waiting for a verbal yes.")
    _next_holds_it_back
                  the next sentence opens with a condition, a doubt or a denial, or the sentence before
                  is only a condition or only a doubt ("Not sure. They gave a verbal yes.")
    """
    view = _view(sentence, phrase, guard, following, previous)
    if view is None:
        return ""
    for check in _CHECKS:
        found = check(view, guard)
        if found:
            return found
    return ""


def _view(sentence: str, phrase: str, guard: dict, following: str, previous: str) -> dict | None:
    """The parts of the sentence the checks look at, in lower case with no apostrophes and single spaces."""
    kept = _flat(sentence)
    low = kept.lower()
    phrase = _plain(phrase)
    start = low.find(phrase)
    if start < 0:
        return None
    end = start + len(phrase)
    first = max(low.rfind(mark, 0, start) for mark in ";?") + 1
    stops = [at for at in (low.find(mark, end) for mark in ";?") if at >= 0]
    last = min(stops) if stops else len(low)
    before = low[first:start]
    after = low[end:last]
    if last < len(low) and low[last] == ";":
        # a semicolon starts a new statement: it is what follows
        following = re.split(r"[;?]", low[last + 1 :])[0]
    return {
        "signal": guard.get("signal_of", {}).get(phrase, ""),
        "statement": low[first:last],
        "asked": last < len(low) and low[last] == "?",
        "before": before,
        "after": after,
        # the clause the phrase stands in: from the last comma, colon, dash, bracket or "but" before it
        "own": _CLAUSE.split(before)[-1],
        # a label: the clause that ends in the colon or dash that the phrase's own clause starts after
        "label": _CLAUSE.split(_LABEL.split(before)[-2])[-1] if len(_LABEL.split(before)) > 1 and "," not in _LABEL.split(before)[-1] else "",
        # what follows the phrase in its own clause, to the first comma, dash, bracket or joining word
        "right": _words(_CLAUSE_AFTER.split(after)[0])[: guard["after_window"]],
        # the first words after the phrase, whatever mark stands between
        "tail": " ".join(_words(after)[: guard["after_window"] + 1]),
        # the sentence without the phrase's own words, in the case it was written
        "outside": kept[:start] + " | " + kept[end:],
        "following": _plain(following),
        "previous": _plain(previous),
    }


def _asks(view: dict, guard: dict) -> str:
    if view["asked"] or _opens_with(view["statement"], guard["question_openers"], 1):
        return "hedged"
    return "hedged" if _has_any(view["before"], guard["question_words"]) else ""


def _doubts(view: dict, guard: dict) -> str:
    if _has_any(view["outside"].lower(), guard["doubt"]) or _has_case(view["outside"], guard["doubt_lower"]):
        return "hedged"
    return ""


def _denies(view: dict, guard: dict) -> str:
    near = _words(_ASIDE.sub(" ", view["before"]))[-guard["window"] :]
    if any(word in guard["denial_plain"] for word in near) or _has_any(" ".join(near), guard["denial_cues"]):
        return "denied"
    if _has_any(" ".join(near), guard["taken_back_before"]):
        return "denied"
    own = _words(view["own"])[-guard["own_window"] :] if guard["own_window"] else []
    if any(word in guard["denial_plain"] for word in own) or _has_any(" ".join(own), guard["denial_cues"]):
        return "denied"
    if _has_any(view["own"], guard["nobody"]) or any(word in guard["denial_plain"] for word in view["right"]):
        return "denied"
    if _has_any(" ".join(view["right"]), guard["taken_back"]) or _has_any(view["after"], guard["other_party"]):
        return "denied"
    return ""


def _is_about_something_else(view: dict, guard: dict) -> str:
    """A yes "to" something that is not the work: "to a second meeting", "to them", "to nothing"."""
    if view["signal"] not in guard["else_signals"] or not _opens_with(view["tail"], guard["else_after"], 1):
        return ""
    return "" if _opens_with(view["tail"], guard["else_unless"], 1) else "denied"


def _ends_in_a_no(view: dict, guard: dict) -> str:
    for part in (view["after"], view["following"]):
        found = _words(part)
        if found and len(found) <= guard["no_words"]:
            text = " ".join(found)
            if any(text == cue or text.endswith(" " + cue) for cue in guard["no_endings"]) or found[-1] in guard["denial_plain"]:
                return "denied"
    return ""


def _is_taken_back_later(view: dict, guard: dict) -> str:
    if _has_any(view["after"], guard["taken_back_later"]) or _has_any(view["following"], guard["taken_back_later"]):
        return "denied"
    return ""


def _has_a_condition(view: dict, guard: dict) -> str:
    unlike = _strip(view["before"], guard["not_condition"]), _strip(view["after"], guard["not_condition"])
    if _has_any(unlike[0], guard["condition"]) or _has_any(unlike[1], guard["condition"]):
        return "conditional"
    return "conditional" if _has_any(view["own"], guard["clause_condition"]) else ""


def _has_a_reservation(view: dict, guard: dict) -> str:
    """A yes with a "but" after it, in the statement or opening what follows."""
    if view["signal"] not in guard["reservation_signals"]:
        return ""
    if _has_any(view["after"], guard["reservation"]) or _opens_with(view["following"], guard["reservation"], 1):
        return "conditional"
    return ""


def _is_only_wanted(view: dict, guard: dict) -> str:
    if _has_any(view["own"], guard["doubt_before"]) or _has_any(" ".join(view["right"]), guard["doubt_after"]):
        return "hedged"
    if _has_any(view["own"], guard["plan"]) or _has_any(view["label"], guard["plan"]):
        return "hedged"
    if view["signal"] in guard["else_signals"] and _has_any(view["tail"], guard["else_put_off"]):
        return "hedged"
    return ""


def _next_holds_it_back(view: dict, guard: dict) -> str:
    nxt = view["following"]
    if _opens_with(nxt, guard["next_condition"], guard["next_window"]):
        return "conditional"
    if _opens_with(nxt, guard["next_doubt"], guard["next_window"]):
        return "hedged"
    if _opens_with(nxt, guard["next_denial"], guard["next_window"]):
        return "denied"
    if _condition_only(view["previous"], guard):
        return "conditional"
    return "hedged" if _doubt_only(view["previous"], guard) else ""


_CHECKS = (
    _asks,
    _doubts,
    _denies,
    _is_about_something_else,
    _ends_in_a_no,
    _is_taken_back_later,
    _has_a_condition,
    _has_a_reservation,
    _is_only_wanted,
    _next_holds_it_back,
)

# a clause starts after a comma, a colon, a dash, a bracket or "but"
_CLAUSE = re.compile(r"[,:()—–]| - |\bbut\b")
# the phrase's own words run on to a comma, a dash, a bracket or a joining word
_CLAUSE_AFTER = re.compile(r"[,:()—–]| - |\b(?:and|but|so|which|because|while|though|although|then)\b")
# a label ends in a colon or a dash: "Next step: verbal yes."
_LABEL = re.compile(r":|\u2014|\u2013| - ")
# an aside between two commas, as in "We have not, so far this quarter, had a verbal yes."
_ASIDE = re.compile(r",[^,]*,")


def _flat(text: str) -> str:
    """The text with no apostrophes (a speech recogniser writes none) and each run of spaces as one space."""
    return " ".join(re.sub("['’‘]", "", text).split())


def _plain(text: str) -> str:
    """Lower case, flat: can’t, can't and cant read the same."""
    return _flat(text).lower()


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text)


def _has_cue(text: str, cue: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(cue)}(?![a-z0-9])", text))


def _has_any(text: str, cues: list[str]) -> bool:
    return any(_has_cue(text, cue) for cue in cues)


def _has_case(text: str, words: list[str]) -> bool:
    """A word written exactly so: "may" doubts, "May" is the month."""
    return any(re.search(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])", text) for word in words)


def _strip(text: str, cues: list[str]) -> str:
    """The text without the words that look like a condition and are not one ("even if")."""
    for cue in cues:
        text = re.sub(rf"(?<![a-z0-9]){re.escape(cue)}(?![a-z0-9])", " ", text)
    return text


def _opens_with(text: str, cues: list[str], window: int) -> bool:
    """One of the cues starts within the first window words of the text."""
    found = _words(_plain(text))
    for cue in cues:
        parts = _words(_plain(cue))
        if parts and any(found[at : at + len(parts)] == parts for at in range(min(window, len(found)))):
            return True
    return False


def _condition_only(previous: str, guard: dict) -> bool:
    """The sentence before is only a condition, as "Only if the fee comes down." before "They gave a verbal yes."."""
    if not previous or "," in previous or previous.rstrip().endswith("?"):
        return False
    return len(_words(previous)) <= guard["fragment_words"] and _opens_with(previous, guard["next_condition"], 2)


def _doubt_only(previous: str, guard: dict) -> bool:
    """The sentence before is only a doubt, as "Not sure." before "They gave a verbal yes."."""
    if not previous or "," in previous or previous.rstrip().endswith("?"):
        return False
    return len(_words(previous)) <= guard["fragment_words"] and _opens_with(previous, guard["doubt_before_it"], guard["next_window"])
