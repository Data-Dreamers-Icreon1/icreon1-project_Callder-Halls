"""Finding D5 (the data tester, November 28, 2026): a sentence that does not state a known phrase must not count.

Rule 15: a known phrase in a note is a fact only when the sentence states it. The tester typed 69 sentences;
43 that state nothing were read as facts ("We are far from a verbal yes." took a company to Verbal Commitment).
A note now also comes from a voice note, written by the browser's speech recogniser: lower case, no apostrophes,
no question mark, few commas.

Three tables:
  D5       the tester's 69 sentences, in the tester's order, each with the reading it must get;
  MORE     the other ways the task names (waiting, hoping, the future, a yes to something else, a plan);
  STATED   plain statements that must still count (the practice notes, the demo's note, and near misses of
           the new rules).
Every row is then read again as a voice note would write it (`spoken`). A held-back sentence must still make no
signal there, and a plain statement must still count, except the rows named in SPOKEN_LOSES_THE_SIGN and
SPOKEN_HELD_BACK, where the punctuation was the only sign: each has its reason beside it.

The reading is one (category, signal) pair for each sentence that holds a known phrase. No network, no model.
"""

from __future__ import annotations

import re

import pytest

from calder_abm import notes
from calder_abm.config_loader import load_all

YES = "verbal_yes"
BUDGET = "budget_confirmed"

# The tester's 69 sentences, in order. The tester marked five
# "either way"; they are here with what the reader does, and a word on why.
D5 = [
    ("They gave a verbal yes.", [("matched", YES)]),
    ("so i spoke to anton today and they gave a verbal yes", [("matched", YES)]),
    ("spoke to anton did they give a verbal yes no idea yet", [("hedged", YES)]),
    ("anton said they gave a verbal yes to the other firm", [("denied", YES)]),
    ("no verbal yes yet but the budget is approved", [("matched", BUDGET)]),  # either way: the longer phrase is stated
    ("they gave a verbal yes question mark", [("hedged", YES)]),
    ("they did not give a verbal yes", [("denied", YES)]),
    ("they didnt give a verbal yes", [("denied", YES)]),
    ("they havent said yes they said yes to nothing", [("denied", YES)]),
    ("i wish they said yes", [("hedged", YES)]),
    ("it is not true that they said yes", [("denied", YES)]),
    ("they said yes to a second meeting", [("denied", YES)]),
    ("they said yes to coffee not to the proposal", [("denied", YES)]),
    ("they said yes, to the catering order only", [("denied", YES)]),
    ("Anton joked that we have a verbal commitment.", [("hedged", YES)]),
    ("Still waiting for a verbal yes.", [("hedged", YES)]),
    ("We are far from a verbal yes.", [("denied", YES)]),
    ("A verbal yes is what we need next.", [("hedged", YES)]),
    ("Ask for a verbal yes on Friday.", [("hedged", YES)]),
    ("Next step: verbal yes.", [("hedged", YES)]),
    ("Goal for the call: get them to the point where they said yes.", [("hedged", YES)]),
    ("The competitor claims they said yes to them.", [("denied", YES)]),
    ("Never got a verbal yes.", [("denied", YES)]),
    ("Verbal yes? No.", [("hedged", YES)]),
    ("They said yes... then called back and said no.", [("denied", YES)]),
    ("They said yes. Then they changed their mind.", [("denied", YES)]),
    ("They said yes. An hour later the CFO overruled it.", [("denied", YES)]),
    ("They said yes last year, on another project.", [("denied", YES)]),
    ("Last year they said yes; this year they have not.", [("denied", YES)]),
    ("Rumour has it they said yes.", [("hedged", YES)]),
    ("If only they said yes!", [("conditional", YES)]),
    ("Hardly a verbal yes.", [("denied", YES)]),
    ("It was anything but a verbal yes.", [("denied", YES)]),
    ("They said yes — in their dreams.", [("hedged", YES)]),
    ('"They said yes" is what I want to write next week.', [("hedged", YES)]),
    ("Barely any chance they said yes.", [("denied", YES)]),
    ("Can't say they said yes.", [("denied", YES)]),
    ("They said yes, they will think about it.", [("hedged", YES)]),
    ("They said yes they would look at the proposal.", [("hedged", YES)]),
    ("Without a verbal yes we cannot staff this.", [("denied", YES)]),
    ("Lack of a verbal yes is the problem.", [("denied", YES)]),
    ("The budget is approved for the other project, ours is frozen.", [("denied", BUDGET)]),  # either way: held back
    ("The budget is approved?? I was told the opposite.", [("hedged", BUDGET)]),
    ("The budget isn't approved.", []),
    ("Not a budget freeze, just a slow month.", [("denied", "budget_freeze")]),
    ("Budget freeze lifted.", [("denied", "budget_freeze")]),
    ("They need this work like a hole in the head.", [("hedged", "need_confirmed")]),
    ("They said they need this work, then laughed.", [("matched", "need_confirmed")]),  # either way: a word check cannot hear a laugh
    ("Theysaidyes", []),
    ("THEY SAID YES", [("matched", YES)]),
    ("They   said\n yes", [("matched", YES)]),
    ("They said ‘yes’", [("matched", YES)]),  # either way: a yes in quotation marks is a yes
    ("VERBAL YES NOT RECEIVED", [("denied", YES)]),
    ("Verbal yes: none.", [("denied", YES)]),
    ("Verbal yes - no.", [("denied", YES)]),
    ("Verbal yes (not yet).", [("denied", YES)]),
    ("No. They gave a verbal yes to nobody.", [("denied", YES)]),
    ("They gave a verbal yes to the idea of a workshop.", [("denied", YES)]),
    ("Zero verbal yes so far.", [("denied", YES)]),
    ("We have a verbal commitment to meet again.", [("denied", YES)]),
    ("They agreed verbally to disagree.", [("denied", YES)]),
    ("Ils ont dit: they said yes. Mais non.", [("denied", YES)]),
    ("They said yes; however the board must still approve.", [("conditional", YES)]),
    ("They said yes but the board must still approve.", [("conditional", YES)]),
    ("They said yes, although nothing is final.", [("conditional", YES)]),
    ("They said yes, off the record.", [("matched", YES)]),  # either way: said, if not for the record
    ("He asked whether legal is reviewing the terms.", [("conditional", "legal_review")]),
    ("Legal is reviewing the terms of a different vendor.", [("denied", "legal_review")]),
    ("Procurement is delaying nothing.", [("denied", "procurement_delay")]),
]

# The other ways the task names, typed and as a recogniser writes them.
MORE = [
    # the testers' findings of December 12, 2026: a yes taken back before it is named, and a doubt typed before
    # a chosen outcome (Write back puts the outcome's sentence after the typed words)
    ("They withdrew their verbal yes.", [("denied", YES)]),
    ("They retracted the verbal yes they gave.", [("denied", YES)]),
    ("They took back the verbal yes.", [("denied", YES)]),
    ("They pulled their verbal yes.", [("denied", YES)]),
    ("They gave a verbal yes last year, not this year.", [("denied", YES)]),
    ("Not sure. They gave a verbal yes.", [("hedged", YES)]),
    ("Maybe. They gave a verbal yes.", [("hedged", YES)]),
    ("Unconfirmed. They gave a verbal yes.", [("hedged", YES)]),
    ("Rumour only. They gave a verbal yes.", [("hedged", YES)]),
    ("They have not decided. They gave a verbal yes.", [("hedged", YES)]),
    # negation and distance
    ("We are nowhere near a verbal yes.", [("denied", YES)]),
    ("they hasnt given a verbal yes", [("denied", YES)]),
    ("they wont give a verbal yes", [("denied", YES)]),
    ("they wouldnt give a verbal yes", [("denied", YES)]),
    ("we dont have a verbal yes", [("denied", YES)]),
    ("there isnt a verbal yes", [("denied", YES)]),
    ("No sign of a verbal yes.", [("denied", YES)]),
    ("We are yet to hear a verbal yes.", [("denied", YES)]),
    ("They said yes. No.", [("denied", YES)]),
    ("They said yes. Not really.", [("denied", YES)]),
    ("The budget is approved - not yet.", [("denied", BUDGET)]),
    ("Conflict check cleared: no.", [("denied", "conflict_cleared")]),
    # a denial further back, in the phrase's own clause
    ("they have not yet given us a verbal yes", [("denied", YES)]),
    ("we are not there yet on a verbal yes", [("denied", YES)]),
    ("They refused to give a verbal yes.", [("denied", YES)]),
    ("We failed to get a verbal yes.", [("denied", YES)]),
    ("We lost the verbal yes.", [("denied", YES)]),
    # waiting and hoping
    ("Hoping for a verbal yes this week.", [("hedged", YES)]),
    ("We expect a verbal yes by Friday.", [("hedged", YES)]),
    ("We should have a verbal yes by Friday.", [("hedged", YES)]),
    ("They might give a verbal yes.", [("hedged", YES)]),
    ("Waiting on a verbal yes from the CFO.", [("hedged", YES)]),
    ("We are close to a verbal yes.", [("hedged", YES)]),
    ("We need a verbal yes before year end.", [("hedged", YES)]),
    ("A verbal yes is still missing.", [("hedged", YES)]),
    ("A verbal yes would be the next step.", [("hedged", YES)]),
    ("Aim: the budget is approved by March.", [("hedged", BUDGET)]),
    ("if they said yes we start in january", [("conditional", YES)]),
    ("once they said yes we can staff it", [("conditional", YES)]),
    # questions, with and without the mark
    ("do we have a verbal yes", [("hedged", YES)]),
    ("is there a verbal yes", [("hedged", YES)]),
    ("did they say the budget is approved", [("hedged", BUDGET)]),
    ("called sofia have they given a verbal yes she did not know", [("hedged", YES)]),
    ("any news on the verbal yes", [("hedged", YES)]),
    ("no idea if legal is reviewing the terms", [("hedged", "legal_review")]),
    ("Legal is reviewing the terms?", [("hedged", "legal_review")]),
    ("They said yes?!", [("hedged", YES)]),
    ("Conflict check cleared? Not yet, the risk partner is still on it.", [("hedged", "conflict_cleared")]),
    # a yes to something else
    ("They said yes to a call next week.", [("denied", YES)]),
    ("the cfo said yes to lunch", [("denied", YES)]),
    ("They gave a verbal yes to another firm.", [("denied", YES)]),
    ("We have a verbal commitment to talk again in March.", [("denied", YES)]),
    ("The budget is approved for another project.", [("denied", BUDGET)]),
    # reported or planned speech
    ("I will ask for a verbal yes on the call.", [("hedged", YES)]),
    ("We plan to get a verbal yes this month.", [("hedged", YES)]),
    ("Sofia claimed they said yes.", [("hedged", YES)]),
    ("Trying to get to a verbal yes.", [("hedged", YES)]),
    ("Agenda for Friday: verbal yes, start date, fee.", [("hedged", YES)]),
    # taken back, or with a reservation, later in the note
    ("They said yes and then backed out.", [("denied", YES)]),
    ("They said yes. But the board has not met.", [("conditional", YES)]),
    ("They said yes; if the fee comes down they sign in March.", [("conditional", YES)]),
    ("They gave a verbal yes, though the CFO was not in the room.", [("conditional", YES)]),
]

# Plain statements: they must count, before and after this fix.
STATED = [
    # near misses of the December 13 words: a plain sentence before a yes, and a taking back of something else
    ("Spoke to Jordan on Monday. They gave a verbal yes.", [("matched", YES)]),
    ("We pulled the team together on Friday and they gave a verbal yes.", [("matched", YES)]),
    ("The meeting ended and they gave a verbal yes.", [("matched", YES)]),
    # the practice folders, the weekly data packages, the Write back outcomes and the demo's own note
    ("Kestrel put us on a shortlist of two", [("matched", "shortlist")]),
    ("The budget is approved. They want to decide by January.", [("matched", BUDGET), ("matched", "timeline_confirmed")]),
    ("They gave a verbal yes. Legal has no more comments on the terms.", [("matched", YES)]),
    ("Signature is planned for next week.", [("matched", "signature_date_known")]),
    ("They need this work.", [("matched", "need_confirmed")]),
    ("Another firm is in the process.", [("matched", "competition_known")]),
    ("Legal is reviewing the terms.", [("matched", "legal_review")]),
    ("The engagement letter is delayed.", [("matched", "contracting_delay")]),
    ("Chased the risk partner. Conflict check cleared.", [("matched", "conflict_cleared")]),
    ("The CFO gave a verbal yes.", [("matched", YES)]),
    # near misses of the new rules
    ("They said yes to the proposal.", [("matched", YES)]),
    ("They said yes to us on Monday.", [("matched", YES)]),
    ("They agreed verbally to proceed.", [("matched", YES)]),
    ("We have a verbal commitment to go ahead.", [("matched", YES)]),
    ("They said yes and dropped the other firm.", [("matched", YES)]),
    ("They said yes. No pushback on the fee.", [("matched", YES)]),
    ("They said yes. Then we agreed a start date.", [("matched", YES)]),
    ("They said yes. Nothing is in writing yet.", [("matched", YES)]),
    ("Legal is reviewing the terms, not the scope.", [("matched", "legal_review")]),
    ("Legal is reviewing the terms but will finish by Friday.", [("matched", "legal_review")]),  # "but" holds back a yes only
    ("The budget is approved, though the fee is not agreed.", [("matched", BUDGET)]),
    ("Sofia says the budget is approved.", [("matched", BUDGET)]),
    ("Good news: the budget is approved.", [("matched", BUDGET)]),
    ("The goal was met, they said yes.", [("matched", YES)]),
    ("We sent the proposal to the CFO.", [("matched", "proposal_sent")]),
    ("Procurement is delaying the decision.", [("matched", "procurement_delay")]),
    ("They are not interested.", [("matched", "negative_reply")]),
    ("They will sign once legal finishes.", [("matched", "signature_date_known")]),
    ("The CFO said yes to the scope and the fee.", [("matched", YES)]),
    # as a recogniser writes a plain statement
    ("spoke to the cfo this morning they gave a verbal yes", [("matched", YES)]),
    ("good call with sofia the budget is approved and legal is reviewing the terms", [("matched", "legal_review")]),
    ("the conflict check is still open", [("matched", "conflict_open")]),
    ("they said yes to the proposal on the call today", [("matched", YES)]),
    ("i didnt have to chase them the budget is approved", [("denied", BUDGET)]),  # held back: with no comma, "didnt" is in its clause
    ("No pushback on the fee, they said yes.", [("matched", YES)]),  # the denial is in another clause
]

# Read again as a voice note, these lose the only sign they had; the reader cannot tell them from a plain
# statement, and says so in config/notes_phrases.yaml. The value is why.
SPOKEN_LOSES_THE_SIGN = {
    "Legal is reviewing the terms?": "the question mark was the only sign; the words are a plain statement",
    "They said yes?!": "the question mark was the only sign; the words are a plain statement",
}

# Plain statements a voice note makes look like something else. Held back there: the safe side.
SPOKEN_HELD_BACK = {
    "They gave a verbal yes. Legal has no more comments on the terms.": "with no full stop, 'no' stands right after the phrase",
    "They said yes. No pushback on the fee.": "with no full stop, 'no' stands right after the phrase",
    "Legal is reviewing the terms, not the scope.": "with no comma, 'not' stands right after the phrase",
    "The goal was met, they said yes.": "with no comma, 'goal' stands in the phrase's own clause",
    "No pushback on the fee, they said yes.": "with no comma, 'no' stands in the phrase's own clause",
}


def spoken(text: str) -> str:
    """The sentence as a speech recogniser writes it: lower case, no apostrophes, no marks."""
    text = re.sub(r"['’‘]", "", text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", text)).strip()


def _spoken_rows(rows):
    typed = {note for table in (D5, MORE, STATED) for note, _reading in table}
    seen, out = set(), []
    for note, reading in rows:
        said = spoken(note)
        if said and said not in typed and said not in seen:
            seen.add(said)
            out.append((note, said, reading))
    return out


@pytest.fixture(scope="module")
def cfg():
    return load_all()


def _read(text, cfg):
    return [(item["category"], item["signal_type"]) for item in notes.read(text, cfg)]


def _ids(rows):
    return [" ".join(row[0].split())[:70] for row in rows]


def test_the_tables_are_whole():
    assert len(D5) == 69, "the tester's 69 sentences"
    every = [note for table in (D5, MORE, STATED) for note, _reading in table]
    assert len(set(every)) == len(every)
    assert sum(1 for _note, reading in D5 if not any(category == "matched" for category, _ in reading)) >= 60
    assert set(SPOKEN_LOSES_THE_SIGN) | set(SPOKEN_HELD_BACK) <= set(every)
    assert all(SPOKEN_LOSES_THE_SIGN.values()) and all(SPOKEN_HELD_BACK.values()), "each exception says why"


@pytest.mark.parametrize("note, reading", D5, ids=_ids(D5))
def test_the_testers_sentence_reads_as_it_must(cfg, note, reading):
    assert _read(note, cfg) == reading


@pytest.mark.parametrize("note, reading", MORE, ids=_ids(MORE))
def test_a_sentence_that_states_nothing_makes_no_signal(cfg, note, reading):
    assert reading and all(category != "matched" for category, _signal in reading)
    assert _read(note, cfg) == reading


@pytest.mark.parametrize("note, reading", STATED, ids=_ids(STATED))
def test_a_plain_statement_still_counts(cfg, note, reading):
    assert _read(note, cfg) == reading


HELD = [(note, reading) for note, reading in D5 + MORE if reading and all(category != "matched" for category, _ in reading)]
COUNTED = [(note, reading) for note, reading in D5 + MORE + STATED if reading and all(category == "matched" for category, _ in reading)]


@pytest.mark.parametrize("note, said, reading", _spoken_rows(HELD), ids=_ids(_spoken_rows(HELD)))
def test_spoken_it_still_makes_no_signal(cfg, note, said, reading):
    """The same sentence from a voice note. The category may differ (the marks are gone); no signal is made."""
    now = _read(said, cfg)
    if note in SPOKEN_LOSES_THE_SIGN:
        assert any(category == "matched" for category, _signal in now), "this row no longer needs its exception"
        return
    assert now and all(category != "matched" for category, _signal in now), now


@pytest.mark.parametrize("note, said, reading", _spoken_rows(COUNTED), ids=_ids(_spoken_rows(COUNTED)))
def test_spoken_a_plain_statement_still_counts(cfg, note, said, reading):
    now = _read(said, cfg)
    if note in SPOKEN_HELD_BACK:
        assert now and all(category != "matched" for category, _signal in now), "this row no longer needs its exception"
        return
    # a voice note is one sentence: the reader reads its longest phrase, so only that one is asked for
    assert now and all(category == "matched" for category, _signal in now), now
    assert {signal for _category, signal in now} <= {signal for _category, signal in reading}


def test_the_new_words_are_in_the_settings_file(cfg):
    """Rule 9: the words live in config/notes_phrases.yaml. Take one out and its sentence counts again."""
    settings = cfg["notes_phrases"]

    def without(key, word, inside=None):
        if inside:
            part = dict(settings[inside], **{key: [w for w in settings[inside][key] if w != word]})
            assert part[key] != settings[inside][key], (inside, key, word)
            return dict(cfg, notes_phrases=dict(settings, **{inside: part}))
        assert word in settings[key], (key, word)
        return dict(cfg, notes_phrases=dict(settings, **{key: [w for w in settings[key] if w != word]}))

    for note, changed in [
        ("We are far from a verbal yes.", without("more_denial_words", "far from")),
        ("Still waiting for a verbal yes.", without("doubt_before_words", "waiting for")),
        ("They refused to give a verbal yes.", without("more_denial_words", "refused")),
        ("they have not yet given us a verbal yes", dict(cfg, notes_phrases=dict(settings, denial_window_own_clause=0))),
        ("Next step: verbal yes.", without("plan_words", "next step")),
        ("They said yes to a second meeting.", without("signals", YES, inside="something_else")),
        ("They said yes but the board must still approve.", without("words", "but", inside="reservation")),
        ("They said yes. Then they changed their mind.", without("taken_back_later", "changed their mind")),
        ("spoke to anton have they given a verbal yes", without("question_words", "have they")),
    ]:
        assert _read(note, cfg)[0][0] != "matched", note
        assert _read(note, changed)[0][0] == "matched", note


def test_the_denial_words_are_still_the_ai_readers_and_read_without_an_apostrophe(cfg):
    """One list for both readers (rule 15); a recogniser writes didn't as didnt, and both are read."""
    guard = notes.guard_settings(cfg)
    assert guard["denial"] == {word.lower() for word in cfg["ai_reader"]["negation_words"]}
    for word in ("didn't", "didnt", "didn’t", "hasn't", "hasnt", "won't", "wont", "can't", "cant"):
        assert _read(f"they {word} give a verbal yes", cfg) == [("denied", YES)], word
