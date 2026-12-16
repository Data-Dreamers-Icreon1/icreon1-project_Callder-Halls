"""The phrase reader (calder_abm/notes.py, config/notes_phrases.yaml), rule 15: a known phrase in a note is a fact
only when the sentence states it. Each row is a note an account leader could type, with the reading it must get.

The reading is one (category, signal) pair for each sentence that holds a known phrase: "matched" makes a signal;
"hedged", "denied" and "conditional" make none and become an open question on the page. A note with no known
phrase reads as nothing here (the rules then say they found no step they know in it).
No network and no model: the AI reader is not involved.
"""

from __future__ import annotations

import pytest

from calder_abm import notes
from calder_abm.config_loader import load_all

YES = "verbal_yes"

READINGS = [
    # ---- plain statements: they must count
    ("The CFO gave a verbal yes.", [("matched", YES)]),
    ("They said yes.", [("matched", YES)]),
    ("They said yes on the call this morning.", [("matched", YES)]),
    ("Last week they said yes.", [("matched", YES)]),
    ("When we met on Monday, they said yes.", [("matched", YES)]),  # "when" outside the phrase's own clause
    ("As expected, they said yes.", [("matched", YES)]),
    ("They said yes, as expected.", [("matched", YES)]),
    ("Even if the fee is high, they said yes.", [("matched", YES)]),  # "even if" is not a condition
    ("No pushback on the fee, they said yes.", [("matched", YES)]),
    ("No; they said yes.", [("matched", YES)]),  # a semicolon starts a new statement
    ("Great call! They gave a verbal yes.", [("matched", YES)]),
    ("They said yes and would like to start in January.", [("matched", YES)]),
    ("They said yes, which is great.", [("matched", YES)]),
    ("They gave a verbal yes in May.", [("matched", YES)]),  # "May" the month is not "may"
    ("May 12: they said yes.", [("matched", YES)]),
    ("We were told the budget is approved.", [("matched", "budget_confirmed")]),
    ("Sofia says the budget is approved.", [("matched", "budget_confirmed")]),
    ("Finance approved the budget on Tuesday.", [("matched", "budget_confirmed")]),
    ("Legal is reviewing the terms and will finish by Friday.", [("matched", "legal_review")]),
    ("Legal is reviewing the terms, not the scope.", [("matched", "legal_review")]),
    ("We sent the proposal on Friday.", [("matched", "proposal_sent")]),
    ("Chased the risk partner. Conflict check cleared.", [("matched", "conflict_cleared")]),  # the demo's note
    ("The conflict check is still open.", [("matched", "conflict_open")]),
    ("Signature is planned for next week.", [("matched", "signature_date_known")]),
    ("They will sign once legal finishes.", [("matched", "signature_date_known")]),  # the words are the phrase's own
    ("The audit committee will review the terms in December.", [("matched", "review_known")]),
    ("They are not interested.", [("matched", "negative_reply")]),
    ("The CFO left and a new CFO has not started.", [("matched", "leadership_change")]),
    ("They hope to sign in March.", [("matched", "signature_date_known")]),
    ("They want to decide by January.", [("matched", "timeline_confirmed")]),
    ("Procurement is delaying the decision until January.", [("matched", "procurement_delay")]),
    ("They said yes. When can we start?", [("matched", YES)]),
    ("They said yes. Nothing is in writing yet.", [("matched", YES)]),
    ("They said yes. Could start in January.", [("matched", YES)]),
    ("They said yes. Might slip to February.", [("matched", YES)]),
    ("Please do not contact us again.", [("matched", "negative_reply")]),
    ("They signed the engagement letter today.", [("matched", "agreement_signed")]),
    ("  The CFO gave a verbal yes  ", [("matched", YES)]),
    ("the cfo gave a verbal yes", [("matched", YES)]),
    # ---- tied to a condition
    ("They said yes, if the fee comes down.", [("conditional", YES)]),  # Nimblepath Software, November 26
    ("If the fee comes down, they said yes.", [("conditional", YES)]),
    ("They said yes if the fee comes down.", [("conditional", YES)]),
    ("We have a verbal commitment, provided legal agrees.", [("conditional", YES)]),
    ("They said yes, subject to board approval.", [("conditional", YES)]),
    ("They gave a verbal yes, pending board approval.", [("conditional", YES)]),
    ("They gave a verbal yes as long as we hold the fee.", [("conditional", YES)]),
    ("They said yes unless the board objects.", [("conditional", YES)]),
    ("They said yes, but it depends on the board.", [("conditional", YES)]),
    ("They said yes on condition that the fee is fixed.", [("conditional", YES)]),
    ("They said yes, assuming the budget is approved.", [("conditional", "budget_confirmed")]),  # the longer phrase is read
    ("They said yes, once legal signs off.", [("conditional", YES)]),
    ("When the budget is approved, they will sign.", [("conditional", "budget_confirmed")]),
    ("Once the budget is approved, they will sign.", [("conditional", "budget_confirmed")]),
    ("They asked whether the budget is approved.", [("conditional", "budget_confirmed")]),
    ("They would give a verbal yes if the fee came down.", [("conditional", YES)]),
    ("Conflict check cleared, if the risk partner agrees.", [("conditional", "conflict_cleared")]),
    ("Verbal yes (conditional).", [("conditional", YES)]),
    ("They said yes conditionally.", [("conditional", YES)]),
    # the condition in the next sentence, or a sentence before that is only a condition
    ("They said yes. But only if the fee comes down.", [("conditional", YES)]),
    ("They said yes. Only if the fee comes down.", [("conditional", YES)]),
    ("They said yes. Subject to the board.", [("conditional", YES)]),
    ("They said yes. It depends on the board.", [("conditional", YES)]),
    ("They said yes. If the fee comes down, they sign in March.", [("conditional", YES)]),
    ("Only if the fee comes down. They gave a verbal yes.", [("conditional", YES)]),  # typed words, then an outcome
    # ---- doubted
    ("Maybe they said yes.", [("hedged", YES)]),
    ("They might have budget this year.", [("hedged", "budget_confirmed")]),  # the demonstration's hedge
    ("They said yes, probably.", [("hedged", YES)]),
    ("Probably they said yes.", [("hedged", YES)]),
    ("I doubt they said yes.", [("hedged", YES)]),
    ("I think they said yes.", [("hedged", YES)]),
    ("They said yes, I think.", [("hedged", YES)]),
    ("He thinks they said yes.", [("hedged", YES)]),  # reported belief
    ("I heard they said yes.", [("hedged", YES)]),
    ("Apparently they said yes.", [("hedged", YES)]),
    ("We were told the CFO said yes, which we cannot confirm.", [("hedged", YES)]),
    ("Verbal yes, unconfirmed.", [("hedged", YES)]),
    ("They said yes, if I understood correctly.", [("hedged", YES)]),
    ("They said yes in principle.", [("hedged", YES)]),
    ("They said yes, kind of.", [("hedged", YES)]),
    ("They said yes. Maybe.", [("hedged", YES)]),
    ("They said yes. Not sure it will hold.", [("hedged", YES)]),
    # the future, a hope, a plan
    ("We hope for a verbal yes in December.", [("hedged", YES)]),
    ("They will give a verbal yes next week.", [("hedged", YES)]),
    ("They are going to give a verbal yes.", [("hedged", YES)]),
    ("A verbal yes is expected next week.", [("hedged", YES)]),
    ("A verbal yes is likely.", [("hedged", YES)]),
    ("A verbal yes may come next week.", [("hedged", YES)]),
    # ---- questions
    ("Was there a verbal yes?", [("hedged", YES)]),
    ("Legal is reviewing the terms?", [("hedged", "legal_review")]),
    ("Conflict check cleared? Not yet, the risk partner is still on it.", [("hedged", "conflict_cleared")]),
    ("Verbal yes?", [("hedged", YES)]),
    ("They said yes?!", [("hedged", YES)]),
    ("Has the conflict check cleared?", [("hedged", "conflict_cleared")]),
    ("Did they give a verbal yes", [("hedged", YES)]),  # a question with no question mark
    ("Have they said yes", [("hedged", YES)]),
    # ---- denied
    ("We do not have a verbal yes yet.", [("denied", YES)]),
    ("We don’t have a verbal yes.", [("denied", YES)]),  # a curly apostrophe
    ("It is not true that they said yes.", [("denied", YES)]),
    ("Nobody has given a verbal yes.", [("denied", YES)]),
    ("No one at the bank has given us a verbal yes.", [("denied", YES)]),
    ("There is no verbal yes.", [("denied", YES)]),
    ("We never got a verbal yes.", [("denied", YES)]),
    ("A verbal yes is not expected before March.", [("denied", YES)]),
    ("The verbal yes has not come yet.", [("denied", YES)]),
    ("We have not, so far this quarter, had a verbal yes.", [("denied", YES)]),
    ("The verbal yes was withdrawn.", [("denied", YES)]),
    ("The budget freeze was lifted.", [("denied", "budget_freeze")]),
    ("They said yes. Not true, it was another firm's CFO.", [("denied", YES)]),
    ("The general counsel is reviewing the terms of a competitor's offer, not ours.", [("denied", "legal_review")]),
    # ---- what a tired person types
    ("THEY SAID YES, IF THE FEE COMES DOWN", [("conditional", YES)]),
    ("they said yes,if the fee comes down", [("conditional", YES)]),
    ("They said yes\nif the fee comes down", [("conditional", YES)]),
    ("They said yes (if the fee comes down).", [("conditional", YES)]),
    ("They said yes - if the fee comes down.", [("conditional", YES)]),
    ("They said yes!! If the fee comes down.", [("conditional", YES)]),
    # ---- no known phrase: no signal, nothing held back (a sentence in other words is missed on purpose)
    ("Did they say yes?", []),
    ("They probably said yes.", []),
    ("He thinks they will say yes.", []),
    ("They will say yes next week.", []),
    ("The client is keen to proceed.", []),
]


@pytest.fixture(scope="module")
def cfg():
    return load_all()


def test_the_table_is_long_enough_and_holds_every_kind():
    kinds = {category for _note, reading in READINGS for category, _signal in reading}
    assert len(READINGS) >= 60 and kinds == {"matched", "hedged", "denied", "conditional"}
    assert len({note for note, _reading in READINGS}) == len(READINGS)


@pytest.mark.parametrize("note, reading", READINGS, ids=[note.strip()[:60] for note, _ in READINGS])
def test_a_note_reads_as_an_account_leader_means_it(cfg, note, reading):
    assert [(item["category"], item["signal_type"]) for item in notes.read(note, cfg)] == reading


def test_every_phrase_on_the_list_typed_on_its_own_still_counts(cfg):
    """The words that hold a phrase back are never looked for inside the phrase itself."""
    for item in cfg["notes_phrases"]["phrases"]:
        typed = item["phrase"].capitalize() + "."
        found = notes.read(typed, cfg)
        assert len(found) == 1 and found[0]["category"] == "matched", typed
        assert found[0]["signal_type"] == notes._longest(typed, notes._phrases(cfg))["signal"], typed


def test_the_reader_holds_back_with_the_words_in_its_settings(cfg):
    """The words live in config/notes_phrases.yaml (rule 9): take one out and the sentence counts again."""
    after = dict(cfg, notes_phrases=dict(cfg["notes_phrases"], condition_words=[w for w in cfg["notes_phrases"]["condition_words"] if w != "if"]))
    assert notes.read("They said yes, if the fee comes down.", after)[0]["category"] == "matched"
    assert notes.read("They said yes, if the fee comes down.", cfg)[0]["category"] == "conditional"
