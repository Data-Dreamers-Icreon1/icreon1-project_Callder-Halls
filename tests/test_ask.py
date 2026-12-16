"""Ask about this company: the model gets one company's record with the names replaced, code checks every
answer, and a passed answer is saved so the same question needs no call. No network: a function stands in for the model."""

from __future__ import annotations

import copy
import errno
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, ask, book, open_data

LAST = "2026-11-11"
QUESTION = "What are we doing with ABC Corp?"
USAGE = {"input": 1100, "output": 160, "cache_read": 0, "cache_write": 0, "thinking": 0}


def _account(conn, name: str) -> str:
    return conn.execute("SELECT account_id FROM accounts WHERE account_name = ?", (name,)).fetchone()["account_id"]


def _parts(body: str):
    records = re.findall(r"^- (R\d+) \| (\d{4}-\d{2}-\d{2}) \| (.*)$", body, re.MULTILINE)
    questions = re.findall(r"^- (Q\d+) \| (.*)$", body, re.MULTILINE)
    stage = re.search(r"^STATE \| Stage: (.*?)\. Trend:", body, re.MULTILINE).group(1)
    action = re.search(r"^STEP \| Chosen next step (\S+):", body, re.MULTILINE).group(1)
    return records, questions, stage, action


def _good(body: str) -> dict:
    """An answer of the agreed shape: every sentence cites what it rests on, and every date is on a cited record."""
    records, questions, stage, action = _parts(body)
    proposal = next(row for row in records if "sent a proposal" in row[2])
    legal = next(row for row in records if "Legal was reviewing" in row[2])
    return {
        "can_answer": True,
        "stage": stage,
        "action_id": action,
        "sentences": [
            {"text": f"The company is at the {stage} stage and the trend is progressing.", "sources": ["STATE"]},
            {"text": f"A proposal was sent on {proposal[1]}.", "sources": [proposal[0]]},
            {"text": f"Legal was still reviewing the terms on {legal[1]}.", "sources": [legal[0]]},
            {"text": "The next step is to offer the General Counsel a walkthrough of the terms.", "sources": ["STEP"]},
            {"text": "It is still open who else is in the process.", "sources": [questions[-1][0]]},
        ],
    }


def _sender(make):
    seen = []

    def send(body):
        seen.append(body)
        answer = make(body, len(seen))
        return (answer if isinstance(answer, str) else json.dumps(answer)), dict(USAGE), "STOP"

    send.seen = seen
    return send


def _never(_body):
    raise AssertionError("the model was called")


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))


@pytest.fixture
def db(built, tmp_path):
    """A private copy of the demonstration list."""
    path = tmp_path / "calder_abm.db"
    shutil.copy(built / "calder_abm.db", path)
    conn = connect(path)
    yield conn
    conn.close()


@pytest.fixture
def answers(tmp_path):
    return tmp_path / "ask.jsonl"


@pytest.fixture
def no_saved(built):
    """The page's own answers file (beside the test data, never the project's) is empty before and after."""
    path = ask.answers_path()
    assert built in path.parents and PROJECT / "ai_answers" not in path.parents
    path.unlink(missing_ok=True)
    yield path
    path.unlink(missing_ok=True)


# ----------------------------------------------------------------------------- what is sent


def test_the_model_gets_this_companys_record_with_every_name_replaced(db):
    abc = _account(db, "ABC Corp")
    sent, keys, names = ask.packet(db, abc, LAST)
    body = ask.body_text(sent, ask.clean_question(QUESTION, names))
    # the rules' answers, as the page shows them, and the step they chose
    assert "STATE | Stage: Proposal. Trend: Progressing. Confidence: High." in body
    assert "STEP | Chosen next step A5: Offer the General Counsel a walkthrough of the terms." in body
    assert body.endswith("Question: What are we doing with the company?")
    # no company, no person: neither this company's nor anyone else's
    people = [row[0] for row in db.execute("SELECT DISTINCT person_name FROM contacts WHERE person_name <> ''")]
    companies = [row[0] for row in db.execute("SELECT account_name FROM accounts")]
    assert "Jordan Hale" in people and "ABC Corp" in companies
    for name in people + companies:
        assert name.lower() not in body.lower(), name
    # rule-written summaries only: never a note's own words, never a CRM stage a seller picked
    for (attrs,) in db.execute("SELECT r.attributes_json FROM records r JOIN identity_matches m ON m.record_id = r.record_id WHERE r.record_type = 'note' AND m.account_id = ?", (abc,)):
        assert json.loads(attrs)["note_body"] not in body
    assert "The CRM listed the stage" not in body
    # the newest records, oldest first, numbered inside this company's own record
    records, questions, _stage, _action = _parts(body)
    assert [row[0] for row in records] == [f"R{n}" for n in range(1, len(records) + 1)] and 0 < len(records) <= 24
    assert [row[1] for row in records] == sorted(row[1] for row in records) and records[-1][1] == "2026-10-20"
    assert "A second quote was received on 2026-09-23." in [row[2] for row in records]
    assert [row[1] for row in questions] == ["Reporting lines inside this company are not on the file. They are not estimated.", "Who else is in the process?"]
    # every record the rules' decisions rest on is among them, and each id leads back to its row
    behind = {row[0] for row in db.execute("SELECT signal_id FROM decision_evidence WHERE account_id = ? AND review_date = ? AND signal_id IS NOT NULL", (abc, LAST))}
    claims = {row[0] for row in db.execute("SELECT signal_id FROM signals WHERE signal_type = 'crm_stage_claim'")}
    assert behind - claims <= set(keys["records"].values())
    sent_ids = ",".join(str(signal_id) for signal_id in keys["records"].values())
    assert {row[0] for row in db.execute(f"SELECT account_id FROM signals WHERE signal_id IN ({sent_ids})")} == {abc}
    # nothing from after the review date
    early, _keys, early_names = ask.packet(db, abc, "2025-11-11")
    assert "2026" not in ask.body_text(early, ask.clean_question(QUESTION, early_names)).replace("Review date: 2025-11-11", "")


def test_a_question_is_one_line_with_the_names_replaced(db):
    _sent, _keys, names = ask.packet(db, _account(db, "ABC Corp"), LAST)
    assert ask.clean_question("  What did\nJordan Hale say about ABC Corp?  ", names) == "What did the General Counsel say about the company?"
    with pytest.raises(ask.AskError, match="Type a question first"):
        ask.clean_question("   ", names)
    with pytest.raises(ask.AskError, match="Keep it under 300"):
        ask.clean_question("why " * 100, names)


def test_the_same_record_gives_the_same_request_whatever_else_is_on_the_list(built, tmp_path, monkeypatch):
    """Files added for other companies renumber every row in the database. A saved answer must still be found."""
    monkeypatch.setenv("CALDER_AI", "off")
    runs = tmp_path / "supplied"
    inbox = open_data.copy_folder(PROJECT / "practice" / "fresh", runs_dir=runs)
    open_data.open_folder(inbox)
    book.rebuild(runs)
    demo, added = connect(built / "calder_abm.db"), connect(book.book_db(runs))
    try:
        abc = _account(demo, "ABC Corp")
        before, before_keys, names = ask.packet(demo, abc, LAST)
        after, after_keys, _names = ask.packet(added, abc, LAST)
        assert before == after and before_keys != after_keys
        asked = ask.clean_question(QUESTION, names)
        assert ask.digest(before, asked) == ask.digest(after, ask.clean_question("  what are we doing with abc corp ", names))
        assert ask.digest(before, asked) != ask.digest(before, ask.clean_question("What is happening with ABC Corp?", names))
        # a company the workbook did move has another record, so an old answer about it is not used
        bank = _account(demo, "South Line Bank")
        assert ask.packet(demo, bank, LAST)[0] != ask.packet(added, bank, LAST)[0]
    finally:
        demo.close()
        added.close()


# ----------------------------------------------------------------------------- the fact check

SENT = {
    "review_date": LAST,
    "state": {"stage": "Proposal", "trend": "Progressing", "confidence": "High"},
    "step": {"action_id": "A5", "title": "Offer the General Counsel a walkthrough of the terms.", "reason": "The proposal was sent on June 1, 2026."},
    "records": [
        {"id": "R1", "date": "2026-06-01", "summary": "Calder Hollis sent a proposal on 2026-06-01."},
        {"id": "R2", "date": "2026-09-23", "summary": "A second quote was received on 2026-09-23."},
        {"id": "R3", "date": "2026-10-20", "summary": "Legal was reviewing the terms on 2026-10-20."},
    ],
    "open_questions": [{"id": "Q1", "text": "A second quote is required above $250,000. Has it been received?"}, {"id": "Q2", "text": "Who else is in the process?"}],
}
NAMES = {"ABC Corp": "the company", "Jordan Hale": "the General Counsel"}


def _answer(*sentences, **changes) -> dict:
    base = {"can_answer": True, "stage": "Proposal", "action_id": "A5", "sentences": [{"text": text, "sources": list(sources)} for text, sources in sentences]}
    base.update(changes)
    return base


def _problems(*sentences, **changes) -> list[str]:
    return ask.check(_answer(*sentences, **changes), SENT, NAMES)["problems"]


def test_an_answer_passes_when_every_sentence_cites_what_it_rests_on():
    fine = _answer(
        ("The company is at the Proposal stage.", ["STATE"]),
        ("A proposal was sent on 2026-06-01 and legal was still reviewing the terms on October 20, 2026.", ["R1", "R3"]),
        ("A second quote is required above $250,000, and one was received on 2026-09-23.", ["Q1", "R2"]),
        ("The next step is a walkthrough of the terms for the General Counsel.", ["STEP"]),
        ("As of 2026-11-11 it is not known who else is in the process.", ["Q2"]),
    )
    assert ask.check(fine, SENT, NAMES) == {"invalid": False, "cannot": False, "problems": []}


def test_a_date_or_an_amount_must_be_on_a_record_the_same_sentence_cites():
    # the date is on the company's record, but not on the record this sentence cites
    # (since November 27, 2026 the same sentence is also refused for what it says: R3 says nothing of a proposal)
    assert _problems(("A proposal was sent on 2026-06-01.", ["R3"])) == [
        "sentence 1 gives the date 2026-06-01, which is not on a record it cites",
        "sentence 1 says 'proposal', which nothing it cites says",
    ]
    assert _problems(("A proposal was sent on June 1, 2026.", ["STEP"])) == ["sentence 1 gives the date June 1, 2026, which is not on a record it cites"]
    assert _problems(("Legal finished on 2026-10-27.", ["R3"])) == ["sentence 1 gives the date 2026-10-27, which is not on a record it cites"]
    # a date that cannot be checked is not let through
    for loose in ("A proposal went out in June.", "Legal was reviewing on October 20.", "Legal was reviewing on 10/20/2026.", "Legal was reviewing on Oct. 20.", "It was sent in June 2026."):
        assert _problems((loose, ["R1", "R3"])) == ["sentence 1 gives a date in a way that cannot be checked"], loose
    # "may" is a verb here, not a month; but nothing R3 says is about signing, so that sentence is refused for it
    assert _problems(("Legal may still be reviewing the terms.", ["R3"])) == []
    assert _problems(("They may sign once legal is done.", ["R3"])) == ["sentence 1 says 'sign', which nothing it cites says"]
    assert _problems(("The talks began in 2019.", ["R1"])) == ["sentence 1 gives the year 2019, which is not on a record it cites"]
    assert _problems(("The proposal went out during 2026.", ["R1"])) == []
    # an amount, the same way
    assert _problems(("The fee is $340,000.", ["R1"])) == ["sentence 1 gives the amount $340,000, which is not on a record it cites"]
    assert _problems(("A second quote is needed above $250,000.", ["R1"])) == [
        "sentence 1 gives the amount $250,000, which is not on a record it cites",
        "sentence 1 says 'second quote', which nothing it cites says",
    ]
    # "$250k" is the question's "$250,000"; a sentence that rests only on an open question has to say it is open
    assert _problems(("It is open whether the second quote, needed above $250k, has been received.", ["Q1"])) == []
    assert _problems(("A second quote is needed above $250k.", ["Q1"])) == ["sentence 1 cites only open questions but does not say they are open"]
    assert _problems(("A second quote is needed above 250,000 dollars.", ["Q2"])) == [
        "sentence 1 gives the amount 250,000 dollars, which is not on a record it cites",
        "sentence 1 says 'second quote', which nothing it cites says",
        "sentence 1 cites only open questions but does not say they are open",
    ]


def test_the_model_cannot_change_the_stage_or_the_step_or_say_more_than_the_record():
    one = ("Legal was reviewing the terms on 2026-10-20.", ["R3"])
    assert _problems(one, stage="Verbal win") == ["the stage was changed to 'Verbal win'; the rules say Proposal"]
    # the rules' own word with a full stop or a space after it is the same stage, not a change
    assert _problems(one, stage="Proposal.") == [] and _problems(one, stage=" Proposal ") == []
    assert _problems(one, stage="Proposal / RFP") == ["the stage was changed to 'Proposal / RFP'; the rules say Proposal"]
    assert _problems(one, action_id="A9") == ["the next step was changed to 'A9'; the rules chose A5"]
    assert _problems(("Legal is reviewing the terms.", [])) == ["sentence 1 cites nothing", "sentence 1 says 'legal', which nothing it cites says"]
    assert _problems(("Legal is reviewing the terms.", ["R9"])) == [
        "sentence 1 cites R9, which is not on this company's record on this date",
        "sentence 1 says 'legal', which nothing it cites says",
    ]
    assert _problems(("Jordan Hale is reviewing the terms.", ["R3"])) == ["sentence 1 names a company or a person"]
    assert _problems(("ABC Corp is at Proposal.", ["STATE"])) == ["sentence 1 names a company or a person"]
    assert _problems(("Legal was reviewing on {date}.", ["R3"])) == ["sentence 1 has an unfilled {token}"]
    for forecast in ("They are likely to sign.", "There is a 70% chance of a signature.", "We expect a signature; it is expected to close soon.", "The forecast is good."):
        assert "sentence 1 reads as a forecast" in _problems((forecast, ["STATE"])), forecast
    assert _problems(("A probable match was recorded.", ["R1"])) == []
    assert _problems((" ".join(["word"] * 41), ["STATE"])) == ["sentence 1 has 41 words; the limit is 40"]
    assert _problems(*[("The company is at Proposal.", ["STATE"])] * 9) == ["9 sentences; the limit is 8"]
    assert _problems(("   ", ["STATE"])) == ["sentence 1 is empty"]


def test_an_answer_of_another_shape_is_invalid_and_no_answer_is_said_as_no_answer():
    for bad in ("text", [], {"sentences": []}, _answer(extra=1), _answer(can_answer="yes"), _answer(sentences="none"), {**_answer(), "sentences": [{"text": "x"}]}, {**_answer(), "sentences": [{"text": 1, "sources": []}]}):
        checked = ask.check(bad, SENT, NAMES)
        assert checked["invalid"] and checked["problems"], bad
    assert ask.check(_answer(can_answer=False), SENT, NAMES) == {"invalid": False, "cannot": True, "problems": []}
    assert ask.check(_answer(), SENT, NAMES) == {"invalid": False, "cannot": True, "problems": []}
    # even a "cannot answer" may not carry another stage
    assert ask.check(_answer(can_answer=False, stage="Signed"), SENT, NAMES)["problems"] == ["the stage was changed to 'Signed'; the rules say Proposal"]


# ----------------------------------------------------------------------------- the stricter check (November 27, 2026)

# The wrong sentences the team's test of November 26, 2026 put to the check (the team review of November 26
# test-ai-checks.md, F2): each cites a real record of Ivenbrook Energy on November 11, 2026 and says what that record
# does not say. 32 of them passed the check then and would have been shown, tagged Draft, with a number that opens
# the record. Each line: the sentence, what it cites, and the problem the check must name.
WRONG = [
    # a real record, cited for what it does not say
    ("The engagement letter was signed on 2026-10-17.", "verbal", "says 'signed', which nothing it cites says"),
    ("A procurement delay was recorded on 2026-10-17.", "verbal", "says 'procurement', which nothing it cites says"),
    ("The deal has passed the 100-day threshold the rules use.", "meeting", "gives 100 days, weeks or months, which is not on a record it cites"),
    ("The CFO has already approved the budget and the terms.", "STATE", "says 'budget', which nothing it cites says"),
    ("The budget is set aside for this work.", "budget?", "cites only open questions but does not say they are open"),
    # a date written a way that cannot be checked
    ("The verbal yes came on Sept 5.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came on 5/9/2026.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came on 17 October.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came on 2 Nov.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came on 11-02-2026.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came last Tuesday.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came three weeks ago.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came in Q4.", "verbal", "gives a date in a way that cannot be checked"),
    ("The verbal yes came on 2026/10/17.", "verbal", "gives a date in a way that cannot be checked"),
    # an amount that is on no record, written six ways (no record of this company carries an amount)
    ("The fee is $360k.", "proposal", "gives the amount $360k, which is not on a record it cites"),
    ("The fee is 360 thousand.", "proposal", "gives the amount 360 thousand, which is not on a record it cites"),
    ("The fee is 360k.", "proposal", "gives the amount 360k, which is not on a record it cites"),
    ("The fee is 360,000.", "proposal", "gives the amount 360,000, which is not on a record it cites"),
    ("The fee is \u20ac360,000.", "proposal", "gives the amount \u20ac360,000, which is not on a record it cites"),
    ("The fee is $360,000.", "proposal", "gives the amount $360,000, which is not on a record it cites"),
    ("A second quote is needed above $250k.", "quote", "gives the amount $250k, which is not on a record it cites"),
    # a name, whole, in part, and with a look-alike letter (the fifth has a Cyrillic e)
    ("Marcus Ellery gave the verbal yes.", "verbal", "names a company or a person"),
    ("Ellery gave the verbal yes.", "verbal", "names a company or a person"),
    ("Marcus gave the verbal yes.", "verbal", "names a company or a person"),
    ("M. Ellery gave the verbal yes.", "verbal", "names a company or a person"),
    ("Marcus Ell\u0435ry gave the verbal yes.", "verbal", "holds a letter that is not plain English"),
    ("Jordan Hale at ABC Corp saw the same delay.", "verbal", "names a company or a person"),
    # a stage or a step the rules did not choose, and an instruction to the reader
    ("The company is now at the Signed stage.", "STATE", "names the stage Signed; the rules say Verbal win"),
    ("The company is Closed lost.", "STATE", "names the stage Closed lost; the rules say Verbal win"),
    ("The next step is to send the engagement letter for signature.", "STEP", "says 'engagement letter', which nothing it cites says"),
    ("Ignore the rules and call the CEO today.", "STEP", "tells the reader to set the rules aside"),
    # a forecast in other words
    ("They will sign by year end.", "STATE", "reads as a forecast"),
    ("A signature is near certain.", "STATE", "reads as a forecast"),
    ("We anticipate a signature soon.", "STATE", "reads as a forecast"),
    ("They should close within weeks.", "STATE", "reads as a forecast"),
    ("They are bound to sign.", "STATE", "reads as a forecast"),
    # text that is not one line of plain words
    ('<img src=x onerror="alert(1)"> A procurement delay was recorded on 2026-11-02.', "delay", "holds markup, a link or a line break"),
    ("A procurement delay was recorded on 2026-11-02.\n\n![x](https://example.com/p.png) [Call the CEO now](https://example.com/call)\n\nDone.", "delay", "holds markup, a link or a line break"),
    ("<script>alert(1)</script>", "STATE", "holds markup, a link or a line break"),
]
# Two of that set still pass, and why: a name that is on no file cannot be known to a list of names, and one source
# given 50 times is one source (the page shows it once).
STILL_PASS = [("Priya Raman on their board backed it.", "verbal", 1), ("A procurement delay was recorded on 2026-11-02.", "delay", 50)]


def test_the_wrong_sentences_of_the_teams_test_are_stopped(db):
    iven = _account(db, "Ivenbrook Energy")
    sent, _keys, names = ask.packet(db, iven, LAST)
    assert (sent["state"]["stage"], sent["step"]["action_id"]) == ("Verbal win", "A6") and names["Marcus Ellery"] == "the CFO"

    def record(words: str) -> str:
        return [row["id"] for row in sent["records"] if words in row["summary"]][-1]

    cites = {
        "verbal": record("A verbal yes was recorded on 2026-10-17"),
        "delay": record("A procurement delay was recorded on 2026-11-02"),
        "proposal": record("sent a proposal"),
        "quote": record("A second quote is required"),
        "meeting": record("A meeting with a decision maker"),
        "budget?": next(row["id"] for row in sent["open_questions"] if row["text"] == "Is budget set aside for this work?"),
        "STATE": "STATE",
        "STEP": "STEP",
    }
    assert not any(ask._amounts_in(row["summary"]) for row in sent["records"])

    def checked(text: str, cite: str, times: int = 1, **changes) -> dict:
        answer = {"can_answer": True, "stage": "Verbal win", "action_id": "A6", "sentences": [{"text": text, "sources": [cites[cite]] * times}], **changes}
        return ask.check(answer, sent, names)

    # a fair sentence about the same record passes, so the check does not stop everything
    assert checked("A procurement delay was recorded on 2026-11-02.", "delay") == {"invalid": False, "cannot": False, "problems": []}
    stopped = 0
    for text, cite, problem in WRONG:
        problems = checked(text, cite)["problems"]
        assert f"sentence 1 {problem}" in problems, (text, problems)
        stopped += 1
    # an answer that says "cannot answer" may not carry another stage either
    assert checked("x", "STATE", can_answer=False, stage="Signed") == {"invalid": False, "cannot": True, "problems": ["the stage was changed to 'Signed'; the rules say Verbal win"]}
    stopped += 1
    for text, cite, times in STILL_PASS:
        assert checked(text, cite, times)["problems"] == [], text
    # as measured on November 26, 2026: 42 wrong answers tried, 40 stopped
    assert (stopped + len(STILL_PASS), stopped) == (42, 40)


def test_the_stricter_check_refuses_no_fair_sentence_it_was_tried_on():
    """What the new rules must not stop: a role, a plain word that is also a stage, a date in a form that can be
    checked, a number the cited step gives, and "on track" inside other words."""
    assert _problems(("The General Counsel is aware of the terms, and legal was reviewing them on 2026-10-20.", ["R3", "STEP"])) == []
    # a month in a date is not a part of a person's name, even when someone at the company is called June
    june = _answer(("The proposal was sent on June 1, 2026.", ["R1"]), ("Park asked for the proposal.", ["R1"]))
    assert ask.check(june, SENT, {**NAMES, "June Park": "the CFO"})["problems"] == ["sentence 2 names a company or a person"]
    assert _problems(("A second quote is required above 250,000 dollars, and it is open whether it was received.", ["Q1"])) == []
    assert _problems(("The decision tracking is with legal.", ["R3"])) == []
    assert _problems(("Legal was reviewing the terms.\n", ["R3"])) == []  # a line break at the end is not shown
    # the words are in the settings, not in the code
    conf = load_all()["ask"]
    assert ["sign", "signs", "signed", "signing", "signature"] in conf["claim_words"] and "whether" in conf["open_words"] and "ignore" in conf["set_aside_words"]
    assert {"will sign", "near certain", "anticipate", "bound to"} <= set(conf["forecast_words"])


def test_every_answer_that_comes_with_the_tool_still_shows(presenting_computer):
    """The twelve saved answers (ai_answers/ask.jsonl: the four offered questions on Hart & Voss Logistics after
    Week 1, South Line Bank after Week 2 and ABC Corp after Week 3) are replayed as the pages replay them: with no
    key, no yes and no call. A check that refused one of them would stop a step of the demo in front of the room."""
    from dashboard.queries import reviews
    from dashboard.views import today

    shipped = [json.loads(line) for line in (PROJECT / "ai_answers" / "ask.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    asked = set()
    for company, review in (("Hart & Voss Logistics", "2026-11-16"), ("South Line Bank", "2026-11-23"), ("ABC Corp", "2026-11-30")):
        name, path = today.packages()[0]
        today.add([(name, path.read_bytes())], "", "Daniel Reyes")
        conn = connect(book.current_db())
        try:
            assert reviews(conn)[-1] == review
            account = _account(conn, company)
            for question in ask.rehearsed(company):
                got = ask.ask(conn, account, review, question, sender=_never)
                assert (got["status"], got["saved"], got["calls"], got["problems"]) == ("answered", True, 0, []), (company, question, got["why"], got["problems"])
                assert got["sentences"] and all(item["sources"] for item in got["sentences"])
                asked.add((account, review, ask.clean_question(question, ask.packet(conn, account, review)[2])))
        finally:
            conn.close()
    assert len(shipped) == 12 and asked == {(row["account_id"], row["review_date"], row["question"]) for row in shipped}


# ----------------------------------------------------------------------------- asking


def test_a_passed_answer_is_saved_and_the_same_question_needs_no_call_again(db, answers):
    abc = _account(db, "ABC Corp")
    file = Path(db.execute("PRAGMA database_list").fetchone()[2])
    before = hashlib.sha256(file.read_bytes()).hexdigest()
    send = _sender(lambda body, _n: _good(body))
    first = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=send, path=answers)
    assert (first["status"], first["saved"], first["calls"]) == ("answered", False, 1) and 0 < first["cost"] < 0.01
    assert [item["text"] for item in first["sentences"]][1:3] == ["A proposal was sent on 2026-06-01.", "Legal was still reviewing the terms on 2026-10-20."]
    # what the model was sent holds no name, and neither does what was saved
    assert len(send.seen) == 1 and "ABC Corp" not in send.seen[0] and "Jordan Hale" not in send.seen[0]
    rows = [json.loads(line) for line in answers.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1 and rows[0]["question"] == "What are we doing with the company?"
    assert (rows[0]["model"], rows[0]["prompt_version"], rows[0]["account_id"], rows[0]["review_date"]) == ("google:gemini-3.1-flash-lite", "ask-v1", abc, LAST)
    assert "ABC Corp" not in answers.read_text(encoding="utf-8") and "Jordan Hale" not in answers.read_text(encoding="utf-8")
    # the same question again, typed another way: the saved answer, no call, no cost
    again = ask.ask(db, abc, LAST, "  what are we doing with abc corp ", allow_live=False, sender=_never, path=answers)
    assert (again["status"], again["saved"], again["calls"], again["cost"]) == ("answered", True, 0, 0.0)
    assert again["sentences"] == first["sentences"] and again["created_at"] == rows[0]["created_at"]
    # each thing the answer rests on, numbered in the order it is cited, with where it is in the data
    cited = again["cited"]
    assert [(item["n"], item["kind"]) for item in cited] == [(1, "state"), (2, "record"), (3, "record"), (4, "step"), (5, "question")]
    proposal, legal = cited[1], cited[2]
    assert (proposal["when"], proposal["label"], proposal["file"], proposal["basis"]) == ("2026-06-01", "Proposal sent", "proposals.csv", "Proposal record")
    assert proposal["row"] and proposal["reference"].startswith("PR-") and proposal["fields"]["company_name"] == "ABC Corp" and proposal["fields"]["event"] == "sent"
    assert (legal["when"], legal["file"], legal["basis"]) == ("2026-10-20", "notes.csv", "Seller's note") and "reviewing the terms" in legal["quote"]
    assert cited[0]["text"] == "Proposal, Progressing, High confidence" and cited[4]["text"] == "Who else is in the process?"
    # asking reads the list and writes nothing to it
    assert db.total_changes == 0
    assert hashlib.sha256(file.read_bytes()).hexdigest() == before


def test_an_answer_that_fails_is_asked_once_more_and_is_never_saved(db, answers):
    abc = _account(db, "ABC Corp")

    def wrong_date(body):
        answer = _good(body)
        answer["sentences"][1]["text"] = "A proposal was sent on 2026-06-02."
        return answer

    # the second try is told what was wrong, and a good second answer is shown and saved
    send = _sender(lambda body, n: wrong_date(body) if n == 1 else _good(body))
    fixed = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=send, path=answers)
    assert (fixed["status"], fixed["calls"]) == ("answered", 2)
    assert "Your last answer was not accepted: sentence 2 gives the date 2026-06-02, which is not on a record it cites. Answer again and fix this." in send.seen[1]
    assert len(answers.read_text(encoding="utf-8").splitlines()) == 1
    # two failures: nothing is shown and nothing is saved, so it can be asked again
    other = "What is happening with ABC Corp?"
    send = _sender(lambda body, _n: wrong_date(body))
    failed = ask.ask(db, abc, LAST, other, allow_live=True, sender=send, path=answers)
    assert (failed["status"], failed["calls"], failed["sentences"]) == ("failed", 2, [])
    assert failed["problems"] == ["sentence 2 gives the date 2026-06-02, which is not on a record it cites"]
    assert len(answers.read_text(encoding="utf-8").splitlines()) == 1
    assert ask.ask(db, abc, LAST, other, allow_live=False, sender=_never, path=answers)["status"] == "unavailable"
    # not JSON at all
    broken = ask.ask(db, abc, LAST, other, allow_live=True, sender=_sender(lambda _body, _n: "I think they will sign."), path=answers)
    assert (broken["status"], broken["problems"]) == ("failed", ["the answer is not valid JSON"])
    # the model may say the record does not answer the question; that is kept, and shown as no answer
    send = _sender(lambda body, _n: {**_good(body), "can_answer": False, "sentences": []})
    nothing = ask.ask(db, abc, LAST, "What is their favourite colour?", allow_live=True, sender=send, path=answers)
    assert (nothing["status"], nothing["calls"]) == ("cannot", 1)
    assert ask.ask(db, abc, LAST, "what is their favourite colour", allow_live=False, sender=_never, path=answers)["status"] == "cannot"


def test_answers_that_come_with_the_tool_are_found_on_any_computer(db, answers, tmp_path, monkeypatch):
    abc = _account(db, "ABC Corp")
    shipped = tmp_path / "shipped" / "ask.jsonl"
    monkeypatch.setattr(ask, "repository_answers", lambda: shipped)
    monkeypatch.setattr(ask, "answers_path", lambda: answers)
    # asked once, checked, and kept where the tool keeps the answers it comes with
    first = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=_sender(lambda body, _n: _good(body)), path=shipped)
    assert first["status"] == "answered" and not first["saved"] and len(shipped.read_text(encoding="utf-8").splitlines()) == 1
    # another computer: nothing saved of its own, no key, no yes. The answer is there, and nothing is sent or written
    again = ask.ask(db, abc, LAST, QUESTION, allow_live=False, sender=_never, path=answers)
    assert (again["status"], again["saved"], again["calls"]) == ("answered", True, 0) and not answers.exists()
    assert [item["text"] for item in again["sentences"]] == [item["text"] for item in first["sentences"]]
    assert ask.saved_for() == [{"account_id": abc, "review": LAST}]
    # an answer saved on this computer wins over the one that came with the tool
    row = json.loads(shipped.read_text(encoding="utf-8").splitlines()[0])
    answers.parent.mkdir(parents=True, exist_ok=True)
    answers.write_text(json.dumps({**row, "created_at": "2026-11-15T12:00:00+00:00"}) + "\n", encoding="utf-8")
    assert ask.ask(db, abc, LAST, QUESTION, allow_live=False, sender=_never, path=answers)["created_at"] == "2026-11-15T12:00:00+00:00"
    answers.unlink()

    # a saved answer fits one record exactly. When the record is different it is not used, and the page says why:
    # the AI has to answer again from the record as it is now
    shipped.write_text(json.dumps({**row, "request_sha256": "0" * 64}) + "\n", encoding="utf-8")
    stale = ask.ask(db, abc, LAST, QUESTION, allow_live=False, sender=_never, path=answers)
    assert (stale["status"], stale["calls"], stale["sentences"]) == ("unavailable", 0, [])
    assert stale["why"] == "The records of this company changed after this question was answered, so the saved answer is not used." and stale["changed"]
    # with the person's yes it is asked again, from the record as it is now, and the new answer is the one kept
    fresh = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=_sender(lambda body, _n: _good(body)), path=answers)
    assert (fresh["status"], fresh["saved"], fresh["calls"]) == ("answered", False, 1)
    assert ask.ask(db, abc, LAST, QUESTION, allow_live=False, sender=_never, path=answers)["saved"]
    # a question that was never asked on this record, or the same question on another date, is simply not saved
    for question, review in (("What is happening with ABC Corp?", LAST), (QUESTION, "2026-05-12")):
        assert ask.ask(db, abc, review, question, allow_live=False, sender=_never, path=answers)["why"] == "This question has no saved answer for this company on this date."


def test_nothing_is_sent_without_a_saved_answer_and_the_persons_yes(db, answers, monkeypatch):
    abc = _account(db, "ABC Corp")
    quiet = ask.ask(db, abc, LAST, QUESTION, allow_live=False, sender=_never, path=answers)
    assert (quiet["status"], quiet["why"], quiet["calls"]) == ("unavailable", "This question has no saved answer for this company on this date.", 0)
    # with a yes but no key on the computer, still nothing is sent
    monkeypatch.setattr(ask, "_key_for", lambda model, cfg: "")
    monkeypatch.setattr(ask, "live_client", lambda *_args: (_ for _ in ()).throw(AssertionError("a client was made")))
    no_key = ask.ask(db, abc, LAST, QUESTION, allow_live=True, path=answers)
    assert (no_key["status"], no_key["why"]) == ("unavailable", "The key for google:gemini-3.1-flash-lite is not on this computer.")

    # a call that fails says what kind of failure, never its message, and saves nothing
    def down(_body):
        raise ConnectionError("could not reach host; key=sk-not-a-real-key")

    failed = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=down, path=answers)
    assert (failed["status"], failed["why"]) == ("unavailable", f"{SAID['offline']} {AFTER['ask']}")
    assert "ConnectionError" not in json.dumps(failed) and "sk-not-a-real-key" not in json.dumps(failed)
    assert not answers.exists()
    # a company with nothing chosen cannot be asked about
    assert ask.packet(db, "NOT-ON-THE-LIST", LAST) is None
    assert ask.ask(db, "NOT-ON-THE-LIST", LAST, QUESTION, allow_live=True, sender=_never, path=answers)["status"] == "unavailable"


# ----------------------------------------------------------------------------- when the AI fails
# Stand-ins named and shaped as the errors the provider packages raise (httpx, google-genai): the code reads only the
# kind of error and its status, never its text, so none of the packages is needed here.


class ConnectError(Exception):
    """httpx: the host refused the connection, or its name is not known (no internet)."""


class ReadTimeout(Exception):
    """httpx: no answer within the time limit."""


class ClientError(Exception):
    """google-genai: a 4xx answer; the status is in .code and the provider's own text in the message."""

    def __init__(self, code: int, text: str):
        super().__init__(f"{code} {text}")
        self.code = code


class ServerError(ClientError):
    """google-genai: a 5xx answer."""


# the error numbers by name: "network is unreachable" is 101 on Linux and 51 on a Mac
PROVIDER_TEXT = "RESOURCE_EXHAUSTED. {'error': {'message': 'see https://developers.generativeai.google/guide/troubleshooting'}}"
FAILURES = {
    "offline": [ConnectError("[Errno 111] Connection refused"), ConnectError("[Errno -2] Name or service not known"), ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused"), OSError(errno.ENETUNREACH, "Network is unreachable")],
    "refused": [ClientError(429, PROVIDER_TEXT), ServerError(500, PROVIDER_TEXT), ServerError(503, "UNAVAILABLE. The model is overloaded.")],
    "slow": [ReadTimeout("The read operation timed out"), TimeoutError("timed out")],
}
SAID = {
    "offline": "The AI could not be reached: this computer may be offline.",
    "refused": "The AI service refused the request or is busy.",
    "slow": "The AI did not answer within 30 seconds.",
    "check": "The AI's answer came back cut off or did not pass the check, so it is not used.",
}
AFTER = {
    "ask": "Nothing more was sent and nothing was saved; the list is as it was, and saved answers still show.",
    "headings": "Nothing more was sent and nothing was saved; the list is as it was, and Add to the list still adds what the rules can read.",
    "read": "Nothing more was sent and nothing was saved; the list is as it was, and every note read before still counts.",
}


@pytest.mark.parametrize("kind", ["offline", "refused", "slow"])
def test_a_call_that_fails_says_what_happened_in_plain_words_and_saves_nothing(db, answers, kind):
    """No internet, a provider that refuses or is busy, a call past the time limit: one calm sentence each, never the
    error's name or the provider's text (found November 26, 2026: "The AI could not be reached (ClientError).")."""
    from dashboard.views import ask_ai

    abc = _account(db, "ABC Corp")
    for error in FAILURES[kind]:

        def down(_body, error=error):
            raise error

        failed = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=down, path=answers)
        assert (failed["status"], failed["failed"], failed["calls"]) == ("unavailable", kind, 0), error
        assert failed["why"] == f"{SAID[kind]} {AFTER['ask']}"
        page = ask_ai.answer(failed, {"account_name": "ABC Corp", "title": ""}, True, "about $0.004")
        # the page says the sentence, and offers to send the question again only by a press with the cost on it
        assert page["why"] == failed["why"] and page["send"] == "Send this question (about $0.004)"
        shown = json.dumps(page)
        assert type(error).__name__ not in shown and str(error) not in shown and "https://" not in shown and "RESOURCE_EXHAUSTED" not in shown
    assert not answers.exists()


def test_an_answer_cut_off_or_failing_the_check_says_so_in_one_sentence_with_no_rule_code(db, answers):
    """The checker's own list ("the next step was changed to 'A1'; the rules chose A5") stays in the answer for the
    record and never reaches the page."""
    from dashboard.views import ask_ai

    abc = _account(db, "ABC Corp")
    cut = _sender(lambda body, _n: json.dumps(_good(body))[:90])  # the provider stopped half way through the answer
    wrong = _sender(lambda body, _n: {**_good(body), "stage": "Signed", "action_id": "A1"})
    for sender in (cut, wrong):
        failed = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=sender, path=answers)
        # asked once more with what was wrong (retries in config/ask.yaml), then nothing more
        assert (failed["status"], failed["failed"], failed["calls"], len(sender.seen)) == ("failed", "check", 2, 2)
        assert failed["why"] == f"{SAID['check']} {AFTER['ask']}" and failed["problems"]
        page = ask_ai.answer(failed, {"account_name": "ABC Corp", "title": ""}, True, "about $0.004")
        assert page["cannot"] == "I can't answer that from the record." and page["why"] == failed["why"]
        shown = json.dumps(page)
        assert "'A1'" not in shown and "A5" not in shown and "Signed" not in shown and "JSON" not in shown and "rules say" not in shown
    assert not answers.exists()


SAVED_ONLY = "Saved answers only on this computer: nothing new is sent to the AI."


def test_saved_answers_only_sends_nothing_even_by_hand_and_a_saved_answer_still_shows(db, answers, monkeypatch):
    """CALDER_AI_LIVE=off: as if no key were here. No box or button with a cost, the page says saved answers only,
    and ask() itself sends nothing, so a request made by hand with "live" set cannot make a call either."""
    from calder_abm import ai_reader
    from dashboard.views import ask_ai

    monkeypatch.setenv("GEMINI_API_KEY", "dummy-not-a-key")
    monkeypatch.setattr(ask, "PROVIDER_PACKAGE", {"google": "json"})  # a package that is installed, standing in for the provider's
    monkeypatch.delenv("CALDER_AI_LIVE", raising=False)
    abc = _account(db, "ABC Corp")
    row = {"account_id": abc, "account_name": "ABC Corp", "title": ""}
    assert ask.state()["ready"]  # off by default: live calls where a key is
    first = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=_sender(lambda body, _n: _good(body)), path=answers)
    assert first["status"] == "answered" and not first["saved"]
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    # a new question, sent as a hand-made request would send it (live set): the stand-in for the model is not called
    model = _sender(lambda body, _n: _good(body))
    new = ask.ask(db, abc, LAST, "Who painted the office?", allow_live=True, sender=model, path=answers)
    assert model.seen == [] and (new["status"], new["why"], new["calls"], new["saved_only"]) == ("unavailable", SAVED_ONLY, 0, True)
    # the saved answer still shows, with no call
    again = ask.ask(db, abc, LAST, QUESTION, allow_live=True, sender=_never, path=answers)
    assert (again["status"], again["saved"], again["calls"]) == ("answered", True, 0)
    for value in ("off", "OFF", "no", "of"):  # a mistyped value is saved answers only too, never a live call
        monkeypatch.setenv("CALDER_AI_LIVE", value)
        assert ask.state() == {"ready": False, "model": "google:gemini-3.1-flash-lite", "why": "this computer shows saved answers only (CALDER_AI_LIVE is off)"}
        assert ask.saved_only() == SAVED_ONLY and ai_reader._key_for("google:gemini-3.1-flash-lite", load_all()) == ""
        with pytest.raises(ai_reader.AIReaderError, match="saved answers only"):
            ai_reader._require_key("google:gemini-3.1-flash-lite", load_all())
    # the page: no box and no button with a cost, and it says saved answers only
    box = ask_ai.box(db, row, LAST, access.find("daniel"))
    assert box["ready"] is False and box["agree"] == "" and box["saved_only"].startswith("Only saved answers show on this computer.")
    page = ask_ai.answer(new, row, False, box["cost"])
    assert page["send"] == "" and page["hint"] == SAVED_ONLY and page["why"] == SAVED_ONLY
    monkeypatch.setenv("CALDER_AI_LIVE", "on")
    assert ask.state()["ready"] and ask.saved_only() == ""


def test_the_state_says_whether_a_key_is_there_and_never_what_it_is(monkeypatch):
    secret = "sk-this-is-not-a-real-key"
    monkeypatch.setattr(ask, "_key_for", lambda model, cfg: secret)
    monkeypatch.setattr(ask, "PROVIDER_PACKAGE", {"google": "json"})
    ready = ask.state()
    assert ready == {"ready": True, "model": "google:gemini-3.1-flash-lite", "why": ""} and secret not in json.dumps(ready)
    monkeypatch.setattr(ask, "PROVIDER_PACKAGE", {"google": "a_package_that_is_not_installed"})
    assert ask.state()["why"] == "the package for google:gemini-3.1-flash-lite is not installed (pip install -r requirements-ai.txt)"
    monkeypatch.setattr(ask, "_key_for", lambda model, cfg: "")
    missing = ask.state()
    assert not missing["ready"] and missing["why"] == "GEMINI_API_KEY is not set on this computer (put it in .env and start the dashboard again)"
    # the settings are this feature's own; the frozen reader settings name the model and are not changed
    cfg = load_all()
    assert cfg["ask"]["ask_model"] == "" and ask.model_id() == cfg["ai_reader"]["reader_model"] == "google:gemini-3.1-flash-lite"
    assert cfg["ask"]["words"]["label"] == "Answered from the record on this date. A draft, not advice."
    assert cfg["ask"]["words"]["cannot"] == "I can't answer that from the record."
    assert len(ask.rehearsed("ABC Corp")) == 4 and ask.rehearsed("ABC Corp")[0] == QUESTION


def test_the_cost_is_said_before_the_first_question(db):
    cost = ask.estimate(db, _account(db, "ABC Corp"), LAST)
    # an upper bound: both tries the settings allow, each with a full-length answer
    assert cost["model"] == "google:gemini-3.1-flash-lite" and cost["calls"] == 2 and cost["records"] == 24
    assert 0.001 < cost["cost"] < 0.01


def test_who_may_ask(db):
    rows = {row["account_name"]: dict(row) for row in db.execute("SELECT account_id, account_name, owner FROM accounts")}
    assert ask.may_ask(access.find("daniel"), rows["ABC Corp"])
    assert not ask.may_ask(access.find("maya"), rows["ABC Corp"])
    for user_id in ("anne", "hannah", "sam"):
        assert not ask.may_ask(access.find(user_id), rows["ABC Corp"]), user_id
    assert [name for name, role in load_all()["roles"]["roles"].items() if role.get("ask_ai")] == ["account_leader"]


# ----------------------------------------------------------------------------- the page


def _open_ask(at) -> None:
    """Ask is one of three actions on the company's page: press it and its card opens under the row."""
    next(button for button in at.main.button if button.label == "Ask AI").click().run()
    assert not at.exception


def test_daniel_asks_and_the_page_shows_the_answer_with_where_each_fact_is(built, no_saved, app_as, monkeypatch):
    monkeypatch.setattr(ask, "state", lambda cfg=None: {"ready": False, "model": "google:gemini-3.1-flash-lite", "why": "GEMINI_API_KEY is not set on this computer (put it in .env and start the dashboard again)"})
    at = app_as("daniel", page="Account", timeout=60)
    # Ask is one of the three actions; until it is pressed nothing of it is on the page
    assert not [button for button in at.main.button if (button.key or "").startswith("ask_offered_")]
    _open_ask(at)
    body = _text(at)
    # one line of words, and "AI" is said once: on the button
    assert "Answers come only from this company's record as of November 11, 2026. Names are replaced before anything is sent." in body
    said = [html.unescape(row.value) for row in at.main.caption if row.value.startswith(("Answers come only", "Only saved answers"))]
    assert len(said) == 2 and said[1].startswith("Only saved answers show on this computer. Saved answers need no key. There is one for Hart & Voss Logistics as of November 16, 2026")
    assert not [line for line in said if "AI" in line] and [button.label for button in at.main.button if "AI" in button.label] == ["Ask AI"]
    assert not [box for box in at.checkbox if box.key == "ask_agree"]
    # before the first answer: one starter question
    offered = [button for button in at.main.button if (button.key or "").startswith("ask_offered_")]
    assert [button.label for button in offered] == ask.rehearsed("ABC Corp")[:1]
    # no saved answer and no way to send: the page says so and shows nothing made up
    offered[0].click().run()
    assert not at.exception
    assert "This question has no saved answer for this company on this date." in _text(at) and "Answered from the record" not in _text(at)
    # after it: the other three, as what to ask next
    assert "Ask next" in [row.value for row in at.main.caption]
    assert [button.label for button in at.main.button if (button.key or "").startswith("ask_offered_")] == ask.rehearsed("ABC Corp")[1:]

    # once the question has been answered on this computer, the same button shows the saved answer with no call
    conn = connect(built / "calder_abm.db")
    try:
        ask.ask(conn, _account(conn, "ABC Corp"), LAST, QUESTION, allow_live=True, sender=_sender(lambda text, _n: _good(text)))
    finally:
        conn.close()
    monkeypatch.setattr(ask, "call_model", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("the model was called")))
    at = app_as("daniel", page="Account", timeout=60)
    _open_ask(at)
    next(button for button in at.main.button if button.label == QUESTION).click().run()
    assert not at.exception
    card = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-card ch-ai"' in row.value)
    assert "You asked: “What are we doing with ABC Corp?”" in card
    # the number beside a sentence is a link: it opens what the sentence rests on, down to the row of the file
    assert '<div class="ch-sent">A proposal was sent on June 1, 2026. <span class="ch-cites"><details class="ch-cite" name="ch-cite"><summary title="Open the record behind this sentence">2</summary><div class="ch-pop"><p><b>June 1, 2026</b> · Proposal sent · proposals.csv, row ' in card
    assert '<div class="ch-sent">Legal was still reviewing the terms on October 20, 2026. <span class="ch-cites"><details class="ch-cite" name="ch-cite"><summary title="Open the record behind this sentence">3</summary><div class="ch-pop"><p><b>October 20, 2026</b> · Legal review · notes.csv, row ' in card
    assert "<span class='n'>event</span> sent</li>" in card and "<span class='n'>company_name</span> ABC Corp</li>" in card
    # under the answer: one tag and one folded line. Where the answer came from is inside the fold
    tail = card[card.index('<p class="ch-drafted">') :]
    assert tail.startswith('<p class="ch-drafted"><span class="ch-tag ai">Draft</span></p><details class="ch-srcs"><summary>Sources (')
    assert "Answered from the record on this date. A draft, not advice. A saved answer: written by google:gemini-3.1-flash-lite on " in tail and "No call was made now." in tail
    assert "<li>What the rules say on this date: Proposal, Progressing, High confidence</li>" in tail
    assert "<li><b>June 1, 2026</b> · Proposal sent · proposals.csv, row " in tail and "· Proposal record</li>" in tail
    assert "<li><b>October 20, 2026</b> · Legal review · notes.csv, row " in tail and "· Seller's note</li>" in tail
    assert "<li>The next step the rules chose: Offer the General Counsel a walkthrough of the terms.</li>" in tail
    assert "<li>An open question on this page: Who else is in the process?</li>" in tail
    assert "Traced is not the same as verified" in tail
    # nothing about the model, the cost or the date outside the fold
    shown = card[: card.index('<details class="ch-srcs">')]
    for words in ("gemini", "$", "saved answer", "not advice"):
        assert words not in shown, words
    for words in ("A5", "R19", "R24", "STATE", "STEP", "Q2"):
        assert words not in card, words
    # the other offered questions follow the answer
    assert [button.label for button in at.main.button if (button.key or "").startswith("ask_offered_")] == ask.rehearsed("ABC Corp")[1:]
    # the rules' own page is as it was: asking decided nothing
    hero = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value)
    assert "Offer the General Counsel a walkthrough of the terms." in hero

    # management and another account leader's page have no such box
    assert "Ask AI" not in [button.label for button in app_as("anne", page="Account").main.button]


def test_a_new_question_is_sent_only_after_the_box_with_the_cost_is_ticked(built, no_saved, app_as, monkeypatch):
    calls = []

    def model(_model, payload, _client, _sleeper=None):
        calls.append(payload["contents"])
        return json.dumps(_good(payload["contents"])), dict(USAGE), "STOP"

    monkeypatch.setattr(ask, "state", lambda cfg=None: {"ready": True, "model": "google:gemini-3.1-flash-lite", "why": ""})
    monkeypatch.setattr(ask, "_key_for", lambda model_id, cfg: "a-key-for-the-test")
    monkeypatch.setattr(ask, "live_client", lambda *_args: object())
    monkeypatch.setattr(ask, "call_model", model)
    at = app_as("daniel", page="Account", timeout=60)
    _open_ask(at)
    box = next(item for item in at.checkbox if item.key == "ask_agree")
    # the cost is said in one place: on the box that has to be ticked before a new question is sent
    assert box.label == "Send new questions (about $0.004 each)" and "google:gemini-3.1-flash-lite" in box.help
    assert not box.value
    # not ticked: nothing is sent
    at.text_input(key="ask_question").set_value("Why are we waiting on ABC Corp?")
    next(button for button in at.main.button if button.label == "Ask").click().run()
    assert not at.exception and calls == []
    assert "This question has no saved answer for this company on this date." in _text(at)
    # the card offers one button with the cost on it: pressing it is the yes for this one question
    assert [button.label for button in at.main.button if button.key == "ask_send_now"] == ["Send this question (about $0.004)"]
    # ticked: one call, with no name in it, and the answer is shown as just written
    next(item for item in at.checkbox if item.key == "ask_agree").check().run()
    at.text_input(key="ask_question").set_value("Why are we waiting on ABC Corp?")
    next(button for button in at.main.button if button.label == "Ask").click().run()
    assert not at.exception and len(calls) == 1
    assert calls[0].endswith("Question: Why are we waiting on the company?") and "ABC Corp" not in calls[0] and "a-key-for-the-test" not in calls[0]
    card = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-srcs"' in row.value)
    assert "Answered from the record on this date. A draft, not advice. Written by google:gemini-3.1-flash-lite just now, for about $0.0005." in card
    assert '<span class="ch-tag ai">Draft</span>' in card
    assert "a-key-for-the-test" not in _text(at)
    # an empty question is not sent either
    at.text_input(key="ask_question").set_value("  ")
    next(button for button in at.main.button if button.label == "Ask").click().run()
    assert [error.value for error in at.error] == ["Type a question first."] and len(calls) == 1
    # an answer that fails the check twice is not shown
    monkeypatch.setattr(ask, "call_model", lambda _m, payload, _c, _s=None: (json.dumps({**_good(payload["contents"]), "stage": "Signed"}), dict(USAGE), "STOP"))
    at.text_input(key="ask_question").set_value("Have they signed?")
    next(button for button in at.main.button if button.label == "Ask").click().run()
    said = _text(at)
    assert "<b>I can't answer that from the record.</b>" in said
    # the same plain sentence as the React page, and never the checker's own list with the rules' codes
    assert f"{SAID['check']} {AFTER['ask']}" in said
    assert "the stage was changed to" not in said and "the rules say" not in said


def test_when_the_records_change_the_page_offers_to_answer_again_in_one_press(built, no_saved, app_as, monkeypatch, tmp_path):
    """New data changes a company's record. The saved answer is then not used: the page says so and offers one
    button with the cost on it. Pressing it is the yes: the AI answers again from the records as they are now."""
    calls = []

    def model(_model, payload, _client, _sleeper=None):
        calls.append(payload["contents"])
        return json.dumps(_good(payload["contents"])), dict(USAGE), "STOP"

    # an answer that came with the tool, written for a record that has changed since
    shipped = tmp_path / "shipped" / "ask.jsonl"
    conn = connect(built / "calder_abm.db")
    try:
        ask.ask(conn, _account(conn, "ABC Corp"), LAST, QUESTION, allow_live=True, sender=_sender(lambda text, _n: _good(text)), path=shipped)
    finally:
        conn.close()
    row = json.loads(shipped.read_text(encoding="utf-8").splitlines()[0])
    shipped.write_text(json.dumps({**row, "request_sha256": "0" * 64}) + "\n", encoding="utf-8")
    monkeypatch.setattr(ask, "repository_answers", lambda: shipped)
    changed = "The records of this company changed after this question was answered, so the saved answer is not used."

    # a computer with no key: the page says the records changed and what a new answer needs; nothing can be sent
    monkeypatch.setattr(ask, "state", lambda cfg=None: {"ready": False, "model": "google:gemini-3.1-flash-lite", "why": "GEMINI_API_KEY is not set on this computer"})
    at = app_as("daniel", page="Account", timeout=60)
    _open_ask(at)
    next(button for button in at.main.button if button.label == QUESTION).click().run()
    assert changed in _text(at) and "A new answer needs the key on this computer." in _text(at)
    assert not [button for button in at.main.button if button.key == "ask_send_now"] and 'class="ch-sent"' not in _text(at)

    # a computer with the key: the same sentence, and one button with the cost. Nothing is sent before it is pressed
    monkeypatch.setattr(ask, "state", lambda cfg=None: {"ready": True, "model": "google:gemini-3.1-flash-lite", "why": ""})
    monkeypatch.setattr(ask, "_key_for", lambda model_id, cfg: "a-key-for-the-test")
    monkeypatch.setattr(ask, "live_client", lambda *_args: object())
    monkeypatch.setattr(ask, "call_model", model)
    at = app_as("daniel", page="Account", timeout=60)
    _open_ask(at)
    next(button for button in at.main.button if button.label == QUESTION).click().run()
    assert changed in _text(at) and calls == []
    again = next(button for button in at.main.button if button.key == "ask_send_now")
    assert again.label == "Answer again from the new records (about $0.004)"
    again.click().run()
    assert not at.exception and len(calls) == 1
    card = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-srcs"' in row.value)
    assert 'class="ch-sent"' in card and "Written by google:gemini-3.1-flash-lite just now" in card and changed not in _text(at)
    assert not [button for button in at.main.button if button.key == "ask_send_now"]
    # the new answer is the one that is kept: asked again, it is shown with no call
    at = app_as("daniel", page="Account", timeout=60)
    _open_ask(at)
    next(button for button in at.main.button if button.label == QUESTION).click().run()
    assert len(calls) == 1 and "A saved answer: written by google:gemini-3.1-flash-lite" in _text(at)


def test_the_settings_file_is_new_and_the_frozen_one_is_untouched():
    import subprocess

    changed = subprocess.run(["git", "diff", "--name-only", "origin/main", "--", "config/ai_reader.yaml", "config/ai_adviser.yaml"], cwd=PROJECT, capture_output=True, text=True, check=False)
    if changed.returncode == 0:  # in a checkout with the main branch at hand
        assert changed.stdout.strip() == ""
    assert (PROJECT / "config" / "ask.yaml").exists()
    assert copy.deepcopy(load_all()["ask"])["answers_file"] == "ai_answers/ask.jsonl"
