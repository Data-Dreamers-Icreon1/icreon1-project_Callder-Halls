"""How an account leader works (dashboard/way.py, config/way.yaml, docs/how-a-leader-works.md).

Prithvi, November 27, 2026: whoever takes over from Daniel (a successor, a colleague who covers) or manages him gets his
way of working, where each open company stands against it, and for each finished sale what the records showed before
it ended. It must never read anything after its date, not even to learn; it must decide and store nothing; it is not
a score of a person and ranks no one; an account leader sees only their own way; and every number that rests on fewer
than five sales is "too few to say"."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3

import pytest

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book, way
from dashboard.queries import reviews

WORDS = way.settings()["words"]


@pytest.fixture
def conn(built):
    found = connect(book.current_db())
    yield found
    found.close()


def _tables(conn) -> dict[str, str]:
    out = {}
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall():
        rows = conn.execute(f"SELECT * FROM {table}").fetchall()
        out[table] = hashlib.sha256(repr(sorted(tuple(row) for row in rows)).encode()).hexdigest()
    return out


def _cut(source, review: str, path) -> sqlite3.Connection:
    """A copy of the list with every record dated or received after the review date taken out."""
    shutil.copy2(source, path)
    trimmed = sqlite3.connect(path)
    gone = trimmed.execute("DELETE FROM signals WHERE substr(occurred_at, 1, 10) > ? OR substr(received_at, 1, 10) > ?", (review, review)).rowcount
    gone += trimmed.execute("DELETE FROM records WHERE substr(occurred_at, 1, 10) > ? OR substr(coalesce(received_at, occurred_at), 1, 10) > ?", (review, review)).rowcount
    trimmed.execute("DELETE FROM opportunities WHERE substr(opened_at, 1, 10) > ?", (review,))
    if trimmed.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'firm_activity'").fetchone():
        gone += trimmed.execute("DELETE FROM firm_activity WHERE substr(happened_at, 1, 10) > ? OR substr(arrived_at, 1, 10) > ?", (review, review)).rowcount
    trimmed.commit()
    trimmed.close()
    assert gone > 0, review
    return connect(path)


def test_the_page_says_whose_way_it_is_and_what_it_is_not(conn):
    review = reviews(conn)[-1]
    page = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    assert page["title"] == "How Daniel works" and page["leader"] == "Daniel Reyes" and page["review"] == review
    assert page["basis"]["kind"] == "Known" and "whose owner on the target list is Daniel Reyes" in page["basis"]["text"]
    assert page["not"] == WORDS["not"] and "not a score of a person" in page["not"] and "ranks no one" in page["not"]
    assert [section["key"] for section in page["way"]["sections"]][:2] == ["book", "time"]
    assert page["open"]["companies"] and page["ended"]["sales"]
    json.dumps(page)  # plain data, as the service sends it


def test_nothing_after_the_date_is_read_not_even_to_learn(built, conn, tmp_path):
    """The same list with every record dated or received after the review date taken out gives the same page, for a
    leader and for management, word for word."""
    checked = 0
    for review in reviews(conn)[:-1]:  # the dates with records after them
        before = _cut(book.current_db(), review, tmp_path / f"cut-{review}.db")
        try:
            for leader, user in (("Daniel Reyes", access.find("daniel")), ("Maya Okafor", access.find("anne"))):
                assert way.page(conn, review, leader, user) == way.page(before, review, leader, user), (review, leader)
                checked += 1
        finally:
            before.close()
    assert checked >= 4


def test_it_decides_nothing_and_stores_nothing(conn):
    review = reviews(conn)[-1]
    before, changes = _tables(conn), conn.total_changes
    way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    way.page(conn, review, "Tom Becker", access.find("anne"))
    for row in conn.execute("SELECT account_id, account_name, owner FROM accounts WHERE owner = 'Daniel Reyes' LIMIT 5").fetchall():
        way.company(conn, dict(row), review, access.find("daniel"))
    assert conn.total_changes == changes and _tables(conn) == before


def test_who_may_see_it(conn):
    review = reviews(conn)[-1]
    daniel, maya, anne = access.find("daniel"), access.find("maya"), access.find("anne")
    assert way.may_see(daniel, "Daniel Reyes", review) and way.may_see(daniel, " daniel reyes ", review)
    assert not way.may_see(daniel, "Maya Okafor", review) and way.page(conn, review, "Maya Okafor", daniel) is None
    assert way.may_see(anne, "Maya Okafor", review) and way.may_see(maya, "Maya Okafor", review)
    for other in ("hannah", "sam"):  # the marketing leader and the data admin see no company one by one
        assert not way.may_see(access.find(other), "Daniel Reyes", review)
        assert way.page(conn, review, "Daniel Reyes", access.find(other)) is None
    assert not way.may_see(None, "Daniel Reyes", review) and not way.may_see(daniel, "", review)


def _lines(found) -> list[dict]:
    """Every labelled statement in a page: each {"kind", "text"}."""
    out = []
    if isinstance(found, dict):
        if set(found) >= {"kind", "text"} and found["kind"] in way.KINDS:
            out.append(found)
        for value in found.values():
            out += _lines(value)
    elif isinstance(found, list):
        for value in found:
            out += _lines(value)
    return out


def _texts(found) -> list[str]:
    if isinstance(found, str):
        return [found]
    if isinstance(found, dict):
        return [text for value in found.values() for text in _texts(value)]
    if isinstance(found, list):
        return [text for value in found for text in _texts(value)]
    return []


def test_every_statement_is_labelled_and_reads_as_a_sentence(conn):
    review = reviews(conn)[-1]
    page = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    lines = _lines(page)
    assert len(lines) > 60 and {line["kind"] for line in lines} == set(way.KINDS)
    assert not [line["text"] for line in lines if not (line["text"][:1].isupper() or line["text"][:1].isdigit())]
    every = " ".join(_texts(page))
    assert "the practice's 22 signed sales" not in every and "The practice's 22 signed sales took a middle of 122 days" in every
    assert "1 more roles" not in every and "1 more role" in every  # the practice's meetings are with four roles
    assert "of the other 1," not in every
    after = next(section for section in page["way"]["sections"] if section["key"] == "after")["rows"][0]["own"]
    assert after.endswith("were still open then") and "signed and" in after  # six months on, not today
    assert "No record of this sale moved it" not in json.dumps(way.settings())


# ----------------------------------------------------------------------------- small lists made for one question

from datetime import date, timedelta  # noqa: E402

from calder_abm.db import init_db  # noqa: E402

DAY0 = date(2025, 1, 6)


def _when(day: int) -> str:
    return (DAY0 + timedelta(days=day)).isoformat()


def _book_of(tmp_path, sales: list[tuple], name: str = "small.db") -> sqlite3.Connection:
    """A list of companies, one sale each: (company, owner, [(kind, day number from January 6, 2025)], and the day its
    first CRM record came, 0 when not given). Every record is a confident match that arrived the day it happened; the
    sale's id is the company's id and "-1"."""
    conn = init_db(tmp_path / name)
    number = 0
    for index, (company, owner, records, *opened) in enumerate(sales, start=1):
        account_id = f"A{index}"
        conn.execute("INSERT INTO accounts (account_id, account_name, relationship, owner) VALUES (?, ?, 'new', ?)", (account_id, company, owner))
        for kind, day in [("crm_stage_claim", opened[0] if opened else 0), *records]:
            number += 1
            when = (DAY0 + timedelta(days=day)).isoformat()
            conn.execute(
                "INSERT INTO signals (signal_id, account_id, record_id, opportunity_id, signal_type, occurred_at, received_at, match_confidence, counts_for_stage, source_file, summary) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'confident', 1, 'test', '')",
                (number, account_id, number, f"{account_id}-1", kind, when, when),
            )
    conn.commit()
    return conn


def _standing_of(conn, review: str, company: str) -> list[str]:
    account_id = conn.execute("SELECT account_id FROM accounts WHERE account_name = ?", (company,)).fetchone()[0]
    return [line["text"] for item in way.standing(conn, review, account_id) for line in item["lines"]]


def test_a_sale_that_never_took_the_next_step_is_counted_and_the_sale_itself_is_not(tmp_path):
    """Set against the sales that went on to the next step only, every open sale looks late ("29 of those 29"). The
    count is of every other sale that had the step and was followed that long, or ended; a sale still open whose step
    came less than that long ago is left out, its end not known yet."""
    went = [(f"Went {n}", "Lee Park", [("discovery_meeting", 10), ("meeting_staff", 20), ("meeting_staff", 80), ("proposal_sent", 40), ("opportunity_lost", 70)]) for n in range(5)]
    stopped = [(f"Stopped {n}", "Lee Park", [("discovery_meeting", 10), ("meeting_staff", 20), ("meeting_staff", 80), ("opportunity_lost", 90)]) for n in range(2)]
    young = [("Young", "Lee Park", [("discovery_meeting", 290)])]  # its 100 days have not passed: left out
    subject = [("Subject", "Lee Park", [("discovery_meeting", 200), *[("meeting_staff", day) for day in (202, 204, 206, 208)]])]
    conn = _book_of(tmp_path, went + stopped + young + subject)
    said = _standing_of(conn, (DAY0 + timedelta(days=300)).isoformat(), "Subject")
    assert "Of Lee's 7 other sales with a discovery meeting, 5 had a proposal within 100 days of it. Where it came, it came a middle of 30 days later (5 sales)." in said, said
    assert not [line for line in said if "of those 5" in line]
    # its own four waits of two days are not in what it is set against: the 7 other sales' waits are
    assert [line for line in said if line.startswith("In Lee's other sales the wait from one contact to the next") and "(9 waits in 7 sales)" in line], said
    conn.close()


# ----------------------------------------------------------------------------- the firm's own log (firm_activity)

LOG = ("task_id", "account_id", "opportunity_id", "owner", "kind", "happened_at", "arrived_at", "answers", "contact_name", "contact_role", "match_confidence")


def _log(conn, rows: list[tuple], messages: list[tuple] = (), names: tuple = LOG) -> None:
    """The firm's own log as the export of branch leader-ways is to give it, and the client's messages:
    rows are (company, person, kind, day, logged day or None, answers, contact, match); messages are (company, id,
    day). Every message's words hold "Zanzibar", which no page may ever show."""
    ids = {name: account_id for account_id, name in conn.execute("SELECT account_id, account_name FROM accounts")}
    conn.execute("DROP TABLE IF EXISTS firm_activity")  # the schema's own table (joined November 27, 2026): the stand-in replaces it
    conn.execute(f"CREATE TABLE firm_activity ({', '.join(names)})")
    for number, (company, person, kind, day, logged, answers, contact, match) in enumerate(rows, start=1):
        values = (f"T{number}", ids[company], f"{ids[company]}-1", person, kind, _when(day), _when(day if logged is None else logged), answers, contact, "CFO", match)
        conn.execute(f"INSERT INTO firm_activity VALUES ({', '.join('?' * len(names))})", values[: len(names)])
    for number, (company, source, day) in enumerate(messages, start=1):
        record = 90000 + number
        attributes = json.dumps({"reply_body": "Zanzibar is where we will be all of next week.", "source_id": source})
        conn.execute(
            "INSERT INTO records (record_id, source_file, record_type, occurred_at, received_at, account_name, attributes_json) VALUES (?, 'client_replies.csv', 'client_reply', ?, ?, ?, ?)",
            (record, _when(day), _when(day), company, attributes),
        )
        conn.execute("INSERT INTO identity_matches (record_id, account_id, method, confidence) VALUES (?, ?, 'exact', 'confident')", (record, ids[company]))
    conn.commit()


def _lees_book(tmp_path, names: tuple = LOG, with_log: bool = True) -> sqlite3.Connection:
    """Lee Park's ten finished sales and one open one, with the firm's log of what Lee did on them.
    Signed (S1 to S5, from day 0): discovery on day 10 with preparation two days before, a proposal on day 40 and four
    follow-ups after it, a client's message on day 45 answered the next day, signed on day 80. The follow-ups of S3 to
    S5 were logged only on day 280. Lost (L1 to L5, from day 200): discovery on day 210 with no preparation, a proposal
    on day 240 and one follow-up, a message on day 250 answered five days later (L5's never), lost on day 275.
    Open: discovery on day 300, a proposal on day 310, one follow-up, a message on day 380 with no answer; the review
    date is day 400. Someone else (Pat Quinn) was at S1's meeting and followed up once on S2."""
    signed = [(f"S{n}", "Lee Park", [("discovery_meeting", 10), ("proposal_sent", 40), ("verbal_yes", 60), ("agreement_signed", 80)]) for n in range(1, 6)]
    lost = [(f"L{n}", "Lee Park", [("discovery_meeting", 210), ("proposal_sent", 240), ("opportunity_lost", 275)], 200) for n in range(1, 6)]
    subject = [("Open", "Lee Park", [("discovery_meeting", 300), ("proposal_sent", 310)], 290)]
    conn = _book_of(tmp_path, signed + lost + subject, "lee.db")
    if not with_log:
        return conn
    rows, messages = [], []
    for n in range(1, 6):
        late = 280 if n >= 3 else None
        rows += [(f"S{n}", "Lee Park", "meeting_prep", 8, None, "", "", ""), (f"S{n}", "Lee Park", "client_meeting", 10, None, "", "Ana Ruiz", "")]
        rows += [(f"S{n}", "Lee Park", "follow_up", day, late, "", "Ana Ruiz", "") for day in (45, 50, 55, 60)]
        rows += [(f"S{n}", "Lee Park", "reply", 46, None, f"CR-S{n}", "Ana Ruiz", "")]
        messages.append((f"S{n}", f"CR-S{n}", 45))
        rows += [(f"L{n}", "Lee Park", "client_meeting", 210, None, "", "Ben Ode", ""), (f"L{n}", "Lee Park", "follow_up", 245, None, "", "Ben Ode", "")]
        if n < 5:
            rows.append((f"L{n}", "Lee Park", "reply", 255, None, f"CR-L{n}", "Ben Ode", ""))
        messages.append((f"L{n}", f"CR-L{n}", 250))
    rows += [("S1", "Pat Quinn", "client_meeting", 10, None, "", "", ""), ("S2", "Pat Quinn", "follow_up", 47, None, "", "", "")]
    rows += [("Open", "Lee Park", "follow_up", 315, None, "", "Cy Lam", "")]
    rows += [("Open", "Lee Park", "call", 390, 420, "", "Cy Lam", "")]  # logged after the review date: not read (rule 5)
    rows += [("Open", "Lee Park", "email", 395, None, "", "Cy Lam", "probable")]  # a probable company match: never read (rule 7)
    messages.append(("Open", "CR-O", 380))
    _log(conn, rows, messages, names)
    return conn


def _section(page: dict, key: str) -> dict:
    return next(section for section in page["way"]["sections"] if section["key"] == key)


def test_what_the_leader_did_is_read_from_the_firms_own_log(tmp_path):
    conn = _lees_book(tmp_path)
    page = way.page(conn, _when(400), "Lee Park")
    firm = _section(page, "firm")
    assert firm["kind"] == "Known" and not firm["lines"] and firm["title"] == "What Lee did, from the firm's own log"
    cells = {row["text"]: row["own"] for row in firm["rows"]}
    assert cells["A client's message answered"] == "middle 1 day later (11 messages in 11 sales); 2 with no answer on the log"
    assert cells["A meeting prepared for in the 7 days before it"] == "5 of 11 meetings (11 sales)"
    assert cells["Someone else from the firm at the meeting"] == "1 of 10 meetings (10 sales)"
    assert cells["An internal review before the proposal"] == "0 of 11 proposals"
    ended = {row["text"]: (row["signed"], row["lost"]) for row in _section(page, "firm_end")["groups"][0]["rows"]}
    assert ended["Follow-ups in the 30 days after the proposal"] == ("middle 4 follow-ups (5 sales)", "middle 1 follow-up (5 sales)")
    assert ended["A client's message answered"] == ("middle 1 day later (5 messages in 5 sales)", "middle 5 days later (5 messages in 5 sales)")
    assert page["basis"]["text"].endswith("The firm's own log names who did each thing it holds; every other record of these companies is counted as Lee's work.")
    unknown = " ".join(line["text"] for line in page["unknown"]["lines"])
    assert "Work that was not logged." in unknown and "How fast a client's message was answered" not in unknown
    # the open company: the last time in touch, the message with no answer, the follow-ups after the proposal
    said = [line["text"] for line in page["open"]["companies"][0]["lines"]]
    assert "The last time Lee was in touch with this company, on the firm's log, was a follow-up, on November 17, 2025 (85 days before this date)." in said, said
    assert "The client's message of January 21, 2026 has no answer on the firm's log (20 days before this date)." in said
    assert "In Lee's other sales a client's message was answered a middle of 1 day later (10 messages in 10 sales). Of 10 such messages, 9 were answered within 20 days." in said
    assert "In the 30 days after the proposal on November 12, 2025, Lee logged 1 follow-up." in said
    assert "Follow-ups in the 30 days after the proposal, in Lee's sales that signed: a middle of 4 follow-ups (5 sales); in those lost: a middle of 1 follow-up (5 sales)." in said
    assert "Zanzibar" not in json.dumps(page)  # a client's words are never read
    conn.close()


def test_a_finished_sale_is_set_only_against_what_was_logged_by_then(tmp_path):
    """L1's proposal was on day 240 (September 3, 2025); its thirty days ended on day 270. By then only the five signed sales had ended,
    and the follow-ups of three of them had not been logged yet: the page counts them as none, as it was then."""
    conn = _lees_book(tmp_path)
    page = way.page(conn, _when(400), "Lee Park")
    lost = next(sale for sale in page["ended"]["sales"] if sale["name"] == "L1")
    assert [line["text"] for line in lost["firm"]] == [
        "In the 30 days after the proposal on September 3, 2025, Lee logged 1 follow-up.",
        "In Lee's sales that had ended by October 3, 2025, learning only from what was logged by then: signed, a middle of 0 follow-ups (5 sales); lost, too few to say (0).",
    ]
    assert [line["kind"] for line in lost["firm"]] == ["Known", "Unknown"]
    signed = next(sale for sale in page["ended"]["sales"] if sale["name"] == "S1")
    assert signed["firm"][1]["text"].endswith("signed, too few to say (0); lost, too few to say (0).")  # nothing had ended by then
    conn.close()


def test_without_the_log_each_of_its_measures_says_not_on_the_record(tmp_path):
    conn = _lees_book(tmp_path, with_log=False)
    page = way.page(conn, _when(400), "Lee Park")
    for key in ("firm", "firm_end"):
        section = _section(page, key)
        assert section["kind"] == "Unknown" and section["lines"] == [{"kind": "Unknown", "text": WORDS["firm_none"]}]
    assert {row["own"] for row in _section(page, "firm")["rows"]} == {"Not on the record"}
    assert {cell for group in _section(page, "firm_end")["groups"] for row in group["rows"] for cell in (row["signed"], row["lost"])} == {"Not on the record"}
    said = [line for line in page["open"]["companies"][0]["lines"]]
    assert {"kind": "Unknown", "text": WORDS["firm_open_none"].format(who="Lee")} in said
    assert all(sale["firm"] == [{"kind": "Unknown", "text": WORDS["firm_ended_none"].format(who="Lee")}] for sale in page["ended"]["sales"])
    assert "How fast a client's message was answered. The firm's replies are not on the record." in [line["text"] for line in page["unknown"]["lines"]]
    conn.close()


def test_the_log_is_read_under_its_other_column_names_and_a_log_it_cannot_read_is_said(tmp_path):
    """The export may call the columns task_type, done_at, logged_at and regarding (branch leader-ways): the same page.
    A log with no owner column cannot say who did what: every measure says so, in one sentence."""
    first = way.page(_lees_book(tmp_path), _when(400), "Lee Park")
    other = tmp_path / "other"
    other.mkdir()
    names = ("task_id", "account_id", "opportunity_id", "owner", "task_type", "done_at", "logged_at", "regarding", "contact_name", "contact_role", "confidence")
    assert way.page(_lees_book(other, names), _when(400), "Lee Park") == first
    broken = tmp_path / "broken"
    broken.mkdir()
    names = ("task_id", "account_id", "opportunity_id", "person", "kind", "happened_at", "arrived_at", "answers", "contact_name", "contact_role", "match_confidence")
    page = way.page(_lees_book(broken, names), _when(400), "Lee Park")
    assert _section(page, "firm")["lines"] == [{"kind": "Unknown", "text": "Not on the record: the firm's log on this list has no column owner, so it cannot be read."}]


def _stand_in_log(path) -> None:
    """A made-up log on a copy of the demonstration list, by a fixed rule, only to test the reading (the export of
    branch leader-ways will be the real one): each meeting gets the owner at it and preparation two days before,
    each proposal two follow-ups, each client's message an answer two days later; every fifth row is logged ten
    days late."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    owners = {row["account_id"]: row["owner"] or "" for row in conn.execute("SELECT account_id, owner FROM accounts")}
    conn.execute("DROP TABLE IF EXISTS firm_activity")  # the list's own log (joined November 27, 2026): the stand-in replaces it
    conn.execute(f"CREATE TABLE firm_activity ({', '.join(LOG)})")
    rows = []
    for row in conn.execute("SELECT account_id, opportunity_id, signal_type, occurred_at FROM signals WHERE signal_type IN ('meeting_decider', 'meeting_staff', 'discovery_meeting', 'proposal_sent')"):
        day = date.fromisoformat(row["occurred_at"][:10])
        if row["signal_type"] == "proposal_sent":
            rows += [(row["account_id"], row["opportunity_id"], "follow_up", day + timedelta(days=gap), "") for gap in (5, 11)]
        else:
            rows += [(row["account_id"], row["opportunity_id"], "client_meeting", day, ""), (row["account_id"], row["opportunity_id"], "meeting_prep", day - timedelta(days=2), "")]
    for row in conn.execute("SELECT r.occurred_at, json_extract(r.attributes_json, '$.source_id') AS source, m.account_id FROM records r JOIN identity_matches m ON m.record_id = r.record_id WHERE r.record_type = 'client_reply'"):
        rows.append((row["account_id"], "", "reply", date.fromisoformat(row["occurred_at"][:10]) + timedelta(days=2), row["source"]))
    for number, (account_id, opportunity, kind, day, answers) in enumerate(rows, start=1):
        logged = day + timedelta(days=10 if number % 5 == 0 else 0)
        conn.execute(f"INSERT INTO firm_activity VALUES ({', '.join('?' * len(LOG))})", (f"T{number}", account_id, opportunity or "", owners.get(account_id, ""), kind, day.isoformat(), logged.isoformat(), answers, "", "", "confident"))
    conn.commit()
    conn.close()


def test_nothing_after_the_date_is_read_from_the_log_either(built, conn, tmp_path):
    whole = tmp_path / "with-log.db"
    shutil.copy2(book.current_db(), whole)
    _stand_in_log(whole)
    logged = connect(whole)
    try:
        assert _section(way.page(logged, reviews(conn)[-1], "Daniel Reyes"), "firm")["kind"] == "Known"
        for review in reviews(conn)[-3:-1]:
            before = _cut(whole, review, tmp_path / f"cut-log-{review}.db")
            try:
                assert before.execute("SELECT count(*) FROM firm_activity").fetchone()[0] < logged.execute("SELECT count(*) FROM firm_activity").fetchone()[0]
                assert way.page(logged, review, "Daniel Reyes", access.find("daniel")) == way.page(before, review, "Daniel Reyes", access.find("daniel")), review
            finally:
                before.close()
    finally:
        logged.close()


# ----------------------------------------------------------------------------- what it never does

from calder_abm.paths import PROJECT  # noqa: E402


def test_it_names_no_other_leaders_company_and_scores_ranks_and_blames_no_one(conn):
    review = reviews(conn)[-1]
    page = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    every = " ".join(_texts(page))
    others = [row["account_name"] for row in conn.execute("SELECT account_name FROM accounts WHERE coalesce(owner, '') != 'Daniel Reyes'")]
    assert others and not [name for name in others if name in every]
    for other in ("Maya", "Sofia", "Tom", "Okafor", "Lindqvist", "Becker"):  # and no other leader by name
        assert other not in every, other
    said = " ".join(_texts({key: value for key, value in page.items() if key != "not"}))  # the line that says what it is not
    for banned in ("score", "rank", "points", "%", "probability", "will sign", "should", "must", "better", "worse", "best", "worst", "performance", "blame", "fault", "missed", "mistake", "failed", "STG-", "ACT-", "A5"):
        assert banned not in said.lower() if banned.islower() else banned not in said, banned


def test_nothing_else_reads_it_and_today_never_shows_it():
    """Rule 13 and the owner's words: not on Today, and no rule, stage, step, forecast or other page reads it. Only the
    handover page (dashboard/views/handover_page.py, behind GET /api/handover/<leader>; the build specification,
    decision 25) and the company's tab (dashboard/views/proof.py) may call it."""
    callers = {PROJECT / "dashboard" / "way.py", PROJECT / "dashboard" / "views" / "handover_page.py", PROJECT / "dashboard" / "views" / "proof.py"}
    for path in [*(PROJECT / "calder_abm").glob("*.py"), *(PROJECT / "dashboard").rglob("*.py"), *(PROJECT / "server").glob("*.py"), PROJECT / "app.py"]:
        if path in callers:
            continue
        text = path.read_text(encoding="utf-8")
        assert "dashboard.way" not in text and "import way" not in text and not [line for line in text.splitlines() if line.startswith("from dashboard import") and " way" in line.replace(",", " ")], path


def test_too_few_sales_say_so_and_the_practices_figure_is_only_for_a_role_that_sees_its_totals(conn, monkeypatch):
    review = reviews(conn)[-1]
    daniel = access.find("daniel")
    page = way.page(conn, review, "Daniel Reyes", daniel)
    signed = next(row for row in _section(page, "time")["rows"] if row["text"] == "Signed")
    assert signed["own"] == "Too few to say (4)" and signed["practice"].startswith("22 sales · middle 122 days")
    abc = next(item for item in page["open"]["companies"] if item["name"] == "ABC Corp")
    assert any(line["text"].startswith("The practice's 22 signed sales took a middle of") for line in abc["lines"])
    monkeypatch.setattr(access, "sees_practice", lambda user: False)
    alone = way.page(conn, review, "Daniel Reyes", daniel)
    assert {row["practice"] for section in alone["way"]["sections"] for row in section.get("rows", [])} == {""}
    assert len(_section(alone, "end")["groups"]) == 1 and not alone["way"]["chance_note"]
    assert len(alone["ended"]["tally"]) == 1 and "the practice" not in " ".join(_texts(alone)).lower()
    abc = next(item for item in alone["open"]["companies"] if item["name"] == "ABC Corp")
    assert "Too few signed sales to say how long a sale usually takes (4)." in [line["text"] for line in abc["lines"]]


def test_look_b_the_book_is_figures_and_each_too_few_cell_is_marked_by_a_key(conn, monkeypatch):
    """Look B's handover page draws the book as figures (a number with its short word) and "Too few to say" apart,
    by a key, never by reading the words: the book's figures are the counts its own sentence says, and every cell that
    rests on too few sales, and no other, is named in its row's `few`."""
    review = reviews(conn)[-1]
    page = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    book = _section(page, "book")
    figures = {item["key"]: item["n"] for item in book["figures"]}
    assert list(figures) == ["companies", "opened", "open", "signed", "lost"] and [item["short"] for item in book["figures"]] == ["companies", "opportunities", "open", "signed", "lost"]
    assert book["lines"][0]["text"] == WORDS["book"].format(leader="Daniel Reyes", companies=f"{figures['companies']} companies", opened=f"{figures['opened']} opportunities have been opened", open=figures["open"], signed=figures["signed"], lost=figures["lost"])
    assert figures["opened"] == figures["open"] + figures["signed"] + figures["lost"]
    few = WORDS["too_few"].split("{")[0]
    marked = 0
    for section in page["way"]["sections"]:
        for row in section.get("rows") or []:
            assert row["few"] == [key for key in ("own", "practice") if row[key].startswith(few)], row
            marked += len(row["few"])
        for group in section.get("groups") or []:
            for row in group["rows"]:
                assert row["few"] == [key for key in ("signed", "lost") if row[key].startswith(few)], row
                marked += len(row["few"])
    assert marked >= 2 and "own" in next(row for row in _section(page, "time")["rows"] if row["text"] == "Signed")["few"]
    # a leader with no company has no figure
    assert _section(way.page(conn, review, "Nobody Here", access.find("anne")), "book")["figures"] == []


def test_management_reads_any_leader_and_a_name_with_no_company_says_so(conn):
    review = reviews(conn)[-1]
    anne = access.find("anne")
    for leader in ("Maya Okafor", "Sofia Lindqvist", "Tom Becker"):
        page = way.page(conn, review, leader, anne)
        assert page["title"] == f"How {leader.split()[0]} works" and page["open"]["companies"]
    nobody = way.page(conn, review, "Nobody Here", anne)
    assert _section(nobody, "book")["lines"][0]["text"] == "No company on the list names Nobody Here as its owner."
    assert not nobody["open"]["companies"] and not nobody["ended"]["sales"] and nobody["open"]["empty"] and nobody["ended"]["empty"]
    assert [item["leader"] for item in way.leaders(conn)] == ["Daniel Reyes", "Maya Okafor", "Sofia Lindqvist", "Tom Becker"]


def test_a_colleague_who_covers_reads_the_way_only_while_the_cover_lasts(conn, monkeypatch):
    """A cover for leave (cover in config/roles.yaml) lets Maya open Daniel's companies between two dates;
    access.looks_after says so for a date, and may_see asks it, with the review date (joined November 27, 2026:
    the real cover, written into the settings for this test only, as tests/test_cover.py does)."""
    maya = access.find("maya")
    assert not way.may_see(maya, "Daniel Reyes", "2026-11-11")
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-01", "to": "2026-11-20", "reason": "holiday"}])
    assert way.may_see(maya, "Daniel Reyes", "2026-11-11") and not way.may_see(maya, "Daniel Reyes", "2026-05-12")
    assert way.page(conn, "2026-11-11", "Daniel Reyes", maya) is not None and way.page(conn, "2026-05-12", "Daniel Reyes", maya) is None
    assert not way.may_see(maya, "Tom Becker", "2026-11-11") and way.may_see(maya, "Maya Okafor", "2026-11-11")


def test_the_companys_tab_sets_it_against_its_own_leader(conn):
    review = reviews(conn)[-1]
    row = lambda name: dict(conn.execute("SELECT account_id, account_name, owner FROM accounts WHERE account_name = ?", (name,)).fetchone())  # noqa: E731
    abc = way.company(conn, row("ABC Corp"), review, access.find("daniel"))
    assert abc["title"] == "How Daniel works" and abc["open_title"] == "Against Daniel's own way" and abc["open"] and not abc["ended"]
    assert abc["open"] == way.standing(conn, review, row("ABC Corp")["account_id"], access.find("daniel"))
    alcott = way.company(conn, row("Alcott Insurance"), review, access.find("anne"))
    assert alcott["ended_title"] == "Could it have been seen coming?" and alcott["ended"][0]["outcome"] == "lost" and not alcott["open"]
    owner_less = next(dict(item) for item in conn.execute("SELECT account_id, account_name, owner FROM accounts WHERE coalesce(owner, '') = ''"))
    assert way.company(conn, owner_less, review, access.find("anne"))["empty"] == WORDS["no_leader"]


def test_the_doc_says_what_the_demonstration_shows(presenting_computer):
    """docs/how-a-leader-works.md quotes Daniel's page on November 11, 2026, on the list the launcher builds."""
    found = connect(book.current_db())
    try:
        page = way.page(found, "2026-11-11", "Daniel Reyes", access.find("daniel"))
    finally:
        found.close()
    doc = " ".join((PROJECT / "docs" / "how-a-leader-works.md").read_text(encoding="utf-8").split())  # the lines as one
    abc = next(item for item in page["open"]["companies"] if item["name"] == "ABC Corp")
    glen = next(item for item in page["ended"]["sales"] if item["name"] == "South Glen Clinics")
    quoted = [
        *[line["text"] for line in abc["lines"] if line["text"].startswith(("The last step on the record is the proposal", "Of Daniel's 9 other sales with a proposal"))],
        page["ended"]["tally"][0]["text"].split(". Of the 1 ")[0] + ".",
        glen["says"]["text"],
        next(line["text"] for line in abc["lines"] if line["text"].startswith("The practice's 22 signed sales")).split(", the longest")[0],
    ]
    assert len(quoted) == 5
    rows = {row["text"]: row for section in page["way"]["sections"] for row in section.get("rows", [])}
    quoted += [
        f"A discovery meeting · {rows['A discovery meeting']['own']}",
        f"Signed · {rows['Signed']['own']} · {rows['Signed']['practice']}",
        rows["The role of the person met"]["own"].split(";")[0],
        f"The need was confirmed on or before the day of the discovery meeting · {rows['The need was confirmed on or before the day of the discovery meeting']['own'].split(' with')[0]}",
    ]
    quoted.append(_section(page, "time")["chance"]["text"])
    assert not [text for text in quoted if text not in doc], [text for text in quoted if text not in doc]


# ----------------------------------------------------------------------------- checked against chance


def test_a_figure_is_checked_against_chance_and_only_a_real_difference_is_outside_it(tmp_path, monkeypatch):
    """Lee's eight sales reach discovery on day 5; the practice's other thirty on day 60. Only that figure is outside
    what chance gives; the time to the proposal, the same for everyone, is within it. The draws are the same each time."""
    lee = [(f"Lee {n}", "Lee Park", [("discovery_meeting", 5), ("proposal_sent", 80), ("opportunity_lost", 110)]) for n in range(8)]
    kim = [(f"Kim {n}", "Kim Ito", [("discovery_meeting", 60 + n % 3), ("proposal_sent", 80), ("opportunity_lost", 110)]) for n in range(30)]
    conn = _book_of(tmp_path, lee + kim, "chance.db")
    page = way.page(conn, _when(400), "Lee Park")
    time = _section(page, "time")["chance"]
    assert time["kind"] == "Inferred" and time["text"].startswith('Checked against chance: the figure for "A discovery meeting" is outside the middle 95 in 100 of 1,000 random draws of 8 of the practice\'s sales.')
    assert '"A proposal sent"' not in time["text"] and "It may be Lee's own way, or chance." in time["text"]
    assert page["way"]["chance_note"].startswith("Each middle value and share of Lee's that rests on enough sales is checked against chance: 1,000 times, 8 of the practice's sales")
    way._KEPT.clear()
    seeds, real = [], way.np.random.default_rng
    monkeypatch.setattr(way.np.random, "default_rng", lambda *args: seeds.append(args) or real(*args))
    assert way.page(conn, _when(400), "Lee Park") == page and seeds == [(way.settings()["chance_seed"],)]  # the same draws each time
    kims = way.page(conn, _when(400), "Kim Ito")
    assert _section(kims, "time")["chance"]["text"].startswith("Checked against chance: every middle value and share of Kim's here is within the middle 95 in 100")
    conn.close()


def test_daniels_figures_are_within_chance_and_a_role_without_the_practices_totals_is_not_shown_the_check(conn, monkeypatch):
    """On the made-up list every leader's sales were written by one recipe: none of Daniel's figures read from the CRM
    records is more than chance, and the page says so. The firm's own log (crm_tasks.csv, joined November 27, 2026)
    was made up with a way of working for each leader on purpose (config/scenario.yaml, leader_ways): Daniel answers
    a client in about a day and prepares for every meeting, and the check finds exactly those two."""
    review = reviews(conn)[-1]
    page = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    checked = {section["key"]: section["chance"] for section in page["way"]["sections"] if section["chance"]}
    assert list(checked) == ["time", "who", "touch", "firm"]
    within = {"kind": "Inferred", "text": "Checked against chance: every middle value and share of Daniel's here is within the middle 95 in 100 of 1,000 random draws of 18 of the practice's sales."}
    assert all(checked[key] == within for key in ("time", "who", "touch"))
    assert checked["firm"] == {"kind": "Inferred", "text": 'Checked against chance: the figures for "A client\'s message answered", "A meeting prepared for in the 7 days before it" are outside the middle 95 in 100 of 1,000 random draws of 18 of the practice\'s sales. They may be Daniel\'s own way, or chance. The others here are within it.'}
    monkeypatch.setattr(access, "sees_practice", lambda user: False)
    alone = way.page(conn, review, "Daniel Reyes", access.find("daniel"))
    assert not [section for section in alone["way"]["sections"] if section["chance"]] and not alone["way"]["chance_note"]


def test_its_settings_are_read_by_the_pages_and_not_part_of_the_build_stamp(tmp_path, monkeypatch):
    """Like config/forecast.yaml: a change of a word or a number in config/way.yaml rebuilds nothing."""
    from calder_abm import db
    from calder_abm.paths import CONFIG

    before = db.build_stamp()
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    (folder / "way.yaml").write_text((CONFIG / "way.yaml").read_text(encoding="utf-8").replace("min_group: 5", "min_group: 6"), encoding="utf-8")
    monkeypatch.setattr(db, "CONFIG", folder)
    assert db.build_stamp() == before
    (folder / "forecast.yaml").write_text((CONFIG / "forecast.yaml").read_text(encoding="utf-8") + "\n", encoding="utf-8")
    (folder / "stage_rules.yaml").write_text((CONFIG / "stage_rules.yaml").read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert db.build_stamp() != before  # a rule setting still does
