"""Today as plain data (dashboard/views/monday.py): the React page draws it, and the Streamlit page is drawn from
the same functions. The two must show the same companies in the same groups and order, in the same words, and the
data must hold nothing the page does not show (no score, no passcode)."""

from __future__ import annotations

import html
import json
import re

from calder_abm.db import connect
from dashboard import access, book
from dashboard.queries import reviews
from dashboard.views import monday
from dashboard.views.words import name_list, short_date

LAST = "2026-11-11"


def _page(user_id: str) -> dict:
    conn = connect(book.current_db())
    try:
        return monday.page(conn, access.find(user_id))
    finally:
        conn.close()


def test_the_data_is_what_the_dashboard_page_shows(built, app_as):
    """Every mark of the Streamlit page's row, in order, with its company and step; the sentence; the four counts;
    the headings with their counts; what changed; and what can wait."""
    at = app_as("daniel")
    week = _page("daniel")["weeks"][-1]
    assert week["review"] == LAST
    blocks = [html.unescape(row.value) for row in at.main.markdown]
    companies = {company["id"]: company for company in week["companies"]}
    # the row of marks: the same companies in the same groups and order, with the same words for each group
    strip = next(block for block in blocks if 'class="ch-week"' in block)
    shown = re.findall(r'<i class="(due|hold)" title="([^"]*)"', strip)
    drawn = [(group["kind"], companies[company_id]) for group in week["strip"]["groups"] for company_id in group["ids"]]
    assert [tip for _mark, tip in shown] == [f"{company['name']}: {company['step']}" for _kind, company in drawn]
    assert [mark for mark, _tip in shown] == ["hold" if kind == "rest" else "due" for kind, _company in drawn]
    assert f'aria-label="{week["strip"]["label"]}"' in strip
    # on the demonstration's last date, before any data package: nobody to push yet (Week 1 adds one)
    assert week["strip"]["label"] == "30 companies: 1 act, 5 verify, 3 revive, 21 hold"
    assert [group["word"] for group in week["strip"]["groups"]] == ["1 to act", "5 to verify", "3 to revive", "21 to hold"]
    assert sorted(companies) == sorted(company_id for group in week["strip"]["groups"] for company_id in group["ids"])
    # the sentence and the four counts: the same labels and numbers (the first tile's line is drawn as chips there)
    assert week["sentence"] in "\n".join(blocks)
    counts = next(block for block in blocks if 'class="ch-tiles four"' in block)
    assert re.findall(r'<p class="label">([^<]+)</p>', counts) == [tile["label"] for tile in week["tiles"]]
    assert re.findall(r'<p class="big">([^<]+)</p>', counts) == [str(tile["value"]) for tile in week["tiles"]]
    assert [tile["line"] for tile in week["tiles"]][1:] == ["Qualified to Verbal win, and Stalled", "Stage is different now", "Nothing to chase"]
    # the first two counts are the same number here and count different things, and both pages show what each is
    # made of: what Daniel does this week (a chip for each heading, in its colour) and where the open pursuits stand
    need, pursuits = week["tiles"][0], week["tiles"][1]
    assert need["value"] == pursuits["value"] == 9
    assert [part["text"] for part in need["parts"]] == ["1 to act", "5 to verify", "3 to revive"]
    assert re.findall(r'<span class="ch-kind" style="background:(#[0-9a-f]{6})">([^<]+)</span>', counts) == [(part["colour"], part["text"]) for part in need["parts"]]
    assert [(stage["text"], stage["n"]) for stage in pursuits["stages"]] == [("Qualified", 1), ("Discovery", 2), ("Proposal", 3), ("Stalled", 3)]
    assert re.findall(r'<span class="ch-stage-n"><i style="background:(#[0-9a-f]{6})"></i>([^<]+) <b>(\d+)</b></span>', counts) == [(stage["dot"], stage["text"], str(stage["n"])) for stage in pursuits["stages"]]
    assert pursuits["both"] == "All 9 need you this week." and f'<span class="ch-both">{pursuits["both"]}</span>' in counts
    # the headings, numbered in order, each with its count and the playbook's own line
    headings = re.findall(r'role="heading" aria-level="4"[^>]*>(\d+)\. ([^<]+)<span class="n"[^>]*>(\d+)</span>', "\n".join(blocks))
    sections = [(str(item["number"]), item["heading"], str(item["count"])) for item in week["sections"]]
    assert headings == [*sections, (str(week["changed"]["number"]), week["changed"]["heading"], str(week["changed"]["count"]))]
    for section in week["sections"]:
        assert f'<p class="ch-kind-line">{section["line"]}</p>' in "\n".join(blocks)
        assert [companies[company_id]["kind"] for company_id in section["ids"]] == [section["kind"]] * section["count"]
    # what changed: each line as the page writes it, name first; the tone line is a reading, not evidence
    changed = next(block for block in blocks if "ch-kinded" in block and 'class="ch-facts"' in block)
    for item in week["changed"]["items"]:
        assert f"<b>{item['name']}</b> {item['text']}" in changed
    if week["changed"]["cooling"]:
        assert week["changed"]["cooling"] in changed and week["changed"]["cooling"].endswith("That is a reading of the words, not evidence.")
    # what can wait: the same summary, and each step with its companies
    assert week["hold"]["summary"] in [expander.label for expander in at.main.expander]
    folded = html.unescape("\n".join(row.value for expander in at.main.expander for row in expander.markdown))
    for group in week["hold"]["groups"]:
        assert f"<strong>{group['step']}</strong> {name_list([item['name'] for item in group['companies']], limit=40)}." in folded
    # the named story: ABC Corp is the one company to act on
    first = companies[week["sections"][0]["ids"][0]]
    assert (first["name"], first["kind"], first["stage"], first["who"]) == ("ABC Corp", "act", "Proposal", "Jordan Hale, General Counsel")
    assert first["line"] == "ABC Corp · Proposal · High confidence"


def test_each_row_says_how_to_open_it_and_what_changed_and_three_figures_close_the_news(built):
    """The build specification, section 4.2: the lead's button and each row's Open are named by Python; a row says what
    changed in the words of Changed, and only for a company Changed names; the three figures at the foot of the news
    column are the counts at the top, said once."""
    page = _page("daniel")
    assert page["labels"]["open"] == "Open" and page["labels"]["date"] == "Review date"
    week = page["weeks"][-1]
    rows = {company["name"]: company for company in week["companies"]}
    assert (rows["ABC Corp"]["open_label"], rows["ABC Corp"]["open_name"]) == ("Open ABC Corp", "Open ABC Corp")
    assert all(company["open_name"] == f"Open {company['name']}" for company in week["companies"])
    assert rows["ABC Corp"]["news"] == "Moved from Discovery to Proposal"
    assert rows["Drumlin Foods"]["news"] == "Went quiet: it was Qualified and is now Stalled"
    assert rows["Golden Glen Clinics"]["news"] == ""
    changed = {item["id"]: item["text"] for item in week["changed"]["items"]}
    assert {company["id"] for company in week["companies"] if company["news"]} == set(changed)
    assert all(company["news"] == monday.news_line(changed[company["id"]]) for company in week["companies"] if company["id"] in changed)
    assert monday.news_line(monday.FRESH) == "New on your list" and monday.news_line("was lost. It was Proposal.") == "Was lost. It was Proposal"
    assert week["figures"] == [
        {"label": "Open pursuits", "line": "Qualified 1, Discovery 2, Proposal 3, Stalled 3. All 9 need you this week.", "value": "9"},
        {"label": "Changed since May 12, 2026", "line": "Stage is different now", "value": "4"},
        {"label": "Signed", "line": "Nothing to chase", "value": "4"},
    ]
    assert [figure["value"] for figure in week["figures"]] == [str(tile["value"]) for tile in week["tiles"][1:]]
    first = page["weeks"][0]
    assert first["figures"][1] == {"label": "Changed", "line": "This is the first review date", "value": "–"}
    assert not [company for company in first["companies"] if company["news"]]
    # one place decides the heading: every company's kind is kind_of its row, and need() says it in Today's word
    assert monday.need({"attention": "Find out", "stage": "Proposal / RFP"}) == {"kind": "find", "word": "Verify"}
    assert monday.need({"attention": "Nurture", "stage": "Stalled"}) == {"kind": "last_call", "word": "Revive"}
    assert monday.need({"attention": "Won", "stage": "Signed Agreement"}) == {"kind": "rest", "word": "Hold"}


def test_each_row_says_since_when_its_step_stands(built):
    """The build specification, section 4.2: "On this step since November 23" is the first review date of the run of
    dates on which the company's step stood in the same words, as the rules stored them; a step first chosen on this
    date is new; the list's first date says nothing. Checked here against each date's own list."""
    from dashboard.queries import pipeline_rows

    page = _page("daniel")
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        steps = {day: {row["account_id"]: row["title"] or "" for row in pipeline_rows(conn, day)} for day in dates}
    finally:
        conn.close()
    seen = set()
    for index, week in enumerate(page["weeks"]):
        review = week["review"]
        for company in week["companies"]:
            now = steps[review][company["id"]]
            run = [day for day in dates[: index + 1]]
            start = review
            for day in reversed(run[:-1]):
                if steps[day].get(company["id"]) != now:
                    break
                start = day
            if index == 0:
                assert company["since"] == "", company["name"]
            elif start == review:
                assert company["since"] in (monday.NEW_STEP, monday.NEW_STEP_SINCE.format(day=monday.month_day(dates[index - 1], review))), company["name"]
            else:
                assert company["since"] == monday.SINCE.format(day=monday.month_day(start, review)), (review, company["name"])
            seen.add(company["since"].split(" since ")[0])
            assert company["noted"] == ""  # no note was written here on the demonstration
    assert {"On this step", "A new step"} <= seen
    last = {company["name"]: company for company in page["weeks"][-1]["companies"]}
    assert last["Golden Glen Clinics"]["since"] == "On this step since May 12, 2025" and last["ABC Corp"]["since"] == "A new step since May 12"
    assert monday.month_day("2026-11-23", "2026-11-30") == "November 23" and monday.month_day("2025-11-11", "2026-11-30") == "November 11, 2025"


def test_the_short_words_of_a_row_rest_on_the_same_facts_as_its_long_ones(built):
    """The owner's asks of November 28 (BRIEF8: less text, figures and short labels): each row's step and reason in a
    few words (config/action_playbook.yaml, title_short and reason_short), the person it names, the rules' own quiet
    days, the stage it moved from and to, the week's figures with short labels, and each day's records as short
    items. Every short word is checked against the long one it comes from, on every review date."""
    from calder_abm.config_loader import load_all
    from dashboard.queries import assessment_details, pipeline_rows
    from dashboard.views.words import day_short

    page = _page("daniel")
    rules = {rule["id"]: rule for rule in load_all()["action_playbook"]["rules"]}
    assert all(rule.get("title_short") and rule.get("reason_short") for rule in rules.values())
    conn = connect(book.current_db())
    try:
        for week in page["weeks"]:
            review = week["review"]
            rows = {row["account_id"]: row for row in pipeline_rows(conn, review)}
            details = assessment_details(conn, review)
            assert week["review_short"] == day_short(review)
            for company in week["companies"]:
                row = rows[company["id"]]
                assert company["step_short"] == rules[row["action_id"]]["title_short"], company["name"]
                assert company["quiet"] == details[company["id"]]["quiet_days"]
                # each date the short reason says is a date the long reason says, in long form
                for month, day, year in re.findall(r"\b([A-Z][a-z]{2}) (\d{1,2}), (\d{4})\b", company["reason_short"]):
                    long = next(name for name in ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December") if name.startswith(month))
                    assert f"{long} {day}, {year}" in company["why"], (review, company["name"], company["reason_short"], company["why"])
                # the person it names: initials only for a person the rule names, never for a role at the firm
                if company["initials"]:
                    assert all(part[:1] in company["who"] for part in company["initials"]) and company["who"] != "Not named"
                assert not company["initials"] or not company["who"].startswith(("the ", "a "))
            moved = {company["id"]: company["move"] for company in week["companies"] if company["move"]}
            assert set(moved) == {item["id"] for item in (week["changed"] or {}).get("items", []) if not item["text"] == monday.FRESH}
            assert all(item["from"] != item["to"] for item in moved.values())
            # the figures: the same counts the page says elsewhere
            figures = {item["key"]: item for item in week["numbers"]}
            assert [item["short"] for item in week["numbers"]] == ["need you", "changed", "new records", "signed"]
            assert (figures["need"]["n"], figures["need"]["of"]) == (week["tiles"][0]["value"], len(week["companies"]))
            assert figures["changed"]["n"] == (week["tiles"][2]["value"] if week["changed"] else None)
            assert figures["signed"]["n"] == week["tiles"][3]["value"]
            for day in week["days"]["days"]:
                assert day["short"] == "new records" and day["n"] == len(day["records"]) + (int(day["more"].split()[1]) if day["more"] else 0)
                for record in day["records"]:
                    assert record["kind"] in ("meeting", "verbal_yes", "note", "message", "proposal", "record") and record["short"] and record["date_short"]
    finally:
        conn.close()
    # on the demonstration's last date: ABC Corp's step and reason in a few words, and its person
    last = {company["name"]: company for company in page["weeks"][-1]["companies"]}
    abc = last["ABC Corp"]
    assert (abc["step_short"], abc["reason_short"], abc["role"], abc["initials"]) == ("Walk the GC through the terms", "Proposal sent · Jun 1, 2026 · legal still reviewing", "General Counsel", "JH")
    assert abc["move"] == {"from": "Discovery", "to": "Proposal", "from_short": "Discovery", "to_short": "Proposal"} and last["Golden Glen Clinics"]["move"] is None
    # a role at the firm has no initials: the risk partner is not a person on the record
    assert (last["Hart & Voss Logistics"]["who"], last["Hart & Voss Logistics"]["initials"]) == ("the risk partner", "")
    # info: the full words behind a figure, for the small "i" beside it (look B): the tile's own label and line
    assert page["weeks"][-1]["numbers"][0] == {"key": "need", "n": 9, "of": 30, "short": "need you", "info": "Need you this week: 9 of your 30 companies."} and page["weeks"][-1]["review_short"] == "Nov 11, 2026"
    assert page["weeks"][0]["numbers"][1] == {"key": "changed", "n": None, "short": "changed", "info": "Changed. This is the first review date."}


def test_the_heartbeat_line_is_the_records_that_counted_and_its_nearest_step_is_the_quiet_days(built):
    """Look B's heartbeat line (companies[].pulse, dashboard/views/deck.py): for each company on each review date, its
    records of the last 182 days as [days before the review date, how many records, restarts the quiet clock]. Held
    here against the list itself, read another way: only a record that had happened and had arrived by the date (rule
    5), never a probable company match (rule 7), each record once; and the nearest day that restarts the clock is the
    rules' own quiet_days, the number beside the line. Nothing on it is a judgement, a score or an order."""
    from datetime import date

    from dashboard.queries import assessment_details
    from dashboard.views import deck

    page = _page("daniel")
    span = page["pulse_days"]
    assert span == 182 and page["labels"]["quiet"] == "Quiet" and (page["labels"]["pulse_from"], page["labels"]["pulse_to"]) == ("26 weeks", "now")
    assert page["labels"]["quiet_info"].startswith("Days since the last real step: a reply, a click, an event, a meeting, a proposal step or a verbal yes.")
    conn = connect(book.current_db())
    left_out = 0
    try:
        for week in page["weeks"]:
            review = week["review"]
            on = date.fromisoformat(review)
            details = assessment_details(conn, review)
            # every company on the list, so the list's probable matches and late records are among them
            lines = deck.pulses(conn, list(details), review, details)
            for account_id, line in lines.items():
                counted, held = {}, 0
                for row in conn.execute("SELECT record_id, signal_id, occurred_at, received_at, match_confidence FROM signals WHERE account_id = ?", (account_id,)):
                    happened, arrived = (row["occurred_at"] or "")[:10], (row["received_at"] or "")[:10]
                    if not happened or happened > review or (on - date.fromisoformat(happened)).days > span:
                        continue
                    if not arrived or arrived > review or row["match_confidence"] != "confident":
                        held += 1  # in the window, and not on the line: it had not arrived, or its match is probable
                        continue
                    counted.setdefault((on - date.fromisoformat(happened)).days, set()).add(row["record_id"] if row["record_id"] is not None else f"s{row['signal_id']}")
                left_out += held
                assert sorted({item[0] for item in line}) == sorted(counted), (review, account_id)
                for ago, records in counted.items():
                    assert sum(item[1] for item in line if item[0] == ago) == len(records), (review, account_id, ago)
                assert [item[0] for item in line] == sorted(item[0] for item in line) and all(item[1] >= 1 and isinstance(item[2], bool) for item in line)
                # at most one item of each kind a day
                assert len({(item[0], item[2]) for item in line}) == len(line)
                # the nearest day with a real step is the rules' own quiet_days
                quiet = details[account_id]["quiet_days"]
                nearest = min((item[0] for item in line if item[2]), default=None)
                assert nearest == (quiet if quiet is not None and quiet <= span else None), (review, account_id)
            for company in week["companies"]:
                line, quiet = company["pulse"], details[company["id"]]["quiet_days"]
                assert line == lines[company["id"]], (review, company["name"])
                assert company["quiet"] == quiet and company["quiet_label"] == ("day quiet" if quiet == 1 else "days quiet")
                # the same line in words, for a screen reader
                steps, others = sum(1 for item in line if item[2]), len({item[0] for item in line if not item[2]})
                assert company["pulse_name"] == ("The last 26 weeks: no record." if not line else f"The last 26 weeks: {steps} {'day' if steps == 1 else 'days'} with a real step, {others} {'day' if others == 1 else 'days'} with another record.")
    finally:
        conn.close()
    assert left_out, "the list holds no record that had not arrived or was a probable match in any window: the test proves nothing"
    # ABC Corp on the demonstration's last date: the walkthrough of the terms was 14 days before
    abc = next(company for company in page["weeks"][-1]["companies"] if company["name"] == "ABC Corp")
    assert abc["quiet"] == min(item[0] for item in abc["pulse"] if item[2]) and abc["stage_key"] == "proposal"
    assert deck.pulses(None, [], LAST) == {}


def test_each_lane_and_each_label_carries_a_key_to_draw_it_by(built):
    """Look B colours by a key Python sends, never by reading a word: each group of the strip says its count and its
    one word, Hold and Changed say their kind, and each label of a row says which label it is (part), with the stage's
    key, the trend's glyph, how many bars the confidence fills and the need's kind. The words are the ones sent
    before, unchanged."""
    page = _page("daniel")
    for week in page["weeks"]:
        for group in week["strip"]["groups"]:
            assert group["n"] == len(group["ids"]) and group["heading"] == page["headings"][group["kind"]]
            assert group["word"] == f"{group['n']} to {group['heading'].lower()}"
        if week["hold"]:
            rest = next(group for group in week["strip"]["groups"] if group["kind"] == "rest")
            assert (week["hold"]["kind"], week["hold"]["heading"], week["hold"]["n"]) == ("rest", "Hold", rest["n"])
            assert week["hold"]["summary"].startswith(f"Hold: {rest['n']} ")
        if week["changed"]:
            assert week["changed"]["kind"] == "changed"
        for company in week["companies"]:
            parts = {chip["part"]: chip for chip in company["chips"]}
            assert list(parts)[:1] == ["stage"] and "need" in parts and len(parts) == len(company["chips"])
            assert parts["stage"]["text"] == company["stage"] and parts["stage"]["stage_key"] == company["stage_key"] != ""
            assert parts["need"] == {"text": page["headings"][company["kind"]], "colour": page["colours"][company["kind"]], "part": "need", "kind": company["kind"]}
            if "trend" in parts:
                assert parts["trend"]["glyph"] in ("▲", "▶", "▼", "■", "?") and parts["trend"]["trend_kind"] in ("up", "flat", "down", "stalled", "unclear")
            if "confidence" in parts:
                level = parts["confidence"]["level"]
                assert level == {"High confidence": 3, "Medium confidence": 2, "Low confidence": 1, "Insufficient evidence": 0}[parts["confidence"]["text"]]
                assert parts["confidence"]["icon"] == f"confidence-{level}"
        for day in week["days"]["days"]:
            assert day["sub"] == f"{day['day_short']} · {day['companies_short']}" and day["companies_short"] == f"{day['companies']} {'company' if day['companies'] == 1 else 'companies'}"
            assert day["count"].endswith(f"about {day['companies_short']}")
            assert all(record["person"] == dict(record["fields"]).get("person_name", record["person"]) for record in day["records"])
        assert week["days"]["title_short"] == "New records"
        # the words behind each figure are the tiles' own, and the sentence of "Where this comes from"
        info = {item["key"]: item["info"] for item in week["numbers"]}
        assert info["changed"] == f"{week['tiles'][2]['label']}. {week['tiles'][2]['line']}." and info["signed"] == "Signed. Nothing to chase."
        assert info["records"] == (week["proof"]["lines"][0] if week["where"] else "")


def test_every_review_date_shows_only_the_persons_own_companies(built):
    conn = connect(book.current_db())
    try:
        dates = reviews(conn)
        owners = {row["account_id"]: row["owner"] for row in conn.execute("SELECT account_id, owner FROM accounts")}
    finally:
        conn.close()
    for user_id in ("daniel", "maya"):
        page = _page(user_id)
        name = access.find(user_id)["name"]
        assert page["greeting"] == f"Good morning, {name.split(' ')[0]}."
        assert [week["review"] for week in page["weeks"]] == dates
        assert [week["short"] for week in page["weeks"]] == [short_date(day, dates[-1]) for day in dates]
        for week in page["weeks"]:
            assert {company["id"] for company in week["companies"]} == {key for key, owner in owners.items() if owner == name}
            assert len(week["companies"]) == 30 and len({company["id"] for company in week["companies"]}) == 30
    # the first review date has nothing before it to compare with
    first = _page("daniel")["weeks"][0]
    assert first["changed"] is None and first["tiles"][2] == {"label": "Changed", "value": "–", "line": "This is the first review date"}


def test_the_data_holds_words_and_never_a_score_or_a_passcode(built):
    page = _page("daniel")
    text = json.dumps(page)
    for word in ("priority_score", '"points"', "probability of", "chance of"):
        assert word not in text, word
    assert not [user["passcode"] for user in access.users() if user["passcode"] in text]
    words = monday.words()
    assert page["headings"] == words["headings"] and page["colours"] == words["colours"]
    assert words["headings"]["find"] == "Verify" and all(re.fullmatch(r"#[0-9a-f]{6}", colour) for colour in words["colours"].values())
    # every company the page names is in the week's list, and each chip is words with at most a colour
    for week in page["weeks"]:
        known = {company["id"] for company in week["companies"]}
        named = [company_id for section in week["sections"] for company_id in section["ids"]]
        named += [item["id"] for item in (week["changed"] or {}).get("items", [])]
        named += [item["id"] for group in (week["hold"] or {}).get("groups", []) for item in group["companies"]]
        assert set(named) <= known
        for company in week["companies"]:
            # look B's keys to draw a chip by (which label it is, the stage's key, the trend's glyph and direction, the
            # confidence's bars, the need's kind) are keys of words already there, never a number of the rules
            assert all(set(chip) <= {"text", "dot", "colour", "icon", "short", "part", "stage_key", "glyph", "look", "trend_kind", "level", "kind"} for chip in company["chips"])
            assert all(chip.get("level") in (None, 0, 1, 2, 3) for chip in company["chips"])


def test_a_person_with_no_companies_is_told_so(built):
    conn = connect(book.current_db())
    try:
        nobody = {"id": "nobody", "name": "No Body", "role": "account_leader"}
        week = monday.page(conn, nobody)["weeks"][-1]
    finally:
        conn.close()
    assert week["empty"] == monday.NONE_OF_YOURS and "companies" not in week


def test_the_small_words():
    assert name_list([]) == "" and name_list(["A"]) == "A" and name_list(["A", "B", "C"]) == "A, B and C"
    assert name_list([str(n) for n in range(8)], limit=6) == "0, 1, 2, 3, 4, 5, and 2 more"
    assert short_date("2026-11-30", "2026-12-14") == "Nov 30" and short_date("2025-11-11", "2026-12-14") == "Nov 11, 2025"


def test_the_two_first_counts_say_how_they_differ(built):
    """Need you this week counts what the person does; Open pursuits counts where companies stand. On May 12, 2026
    they differ: Hart & Voss Logistics is still Identified and needs a push, so it is in the first count only."""
    week = next(item for item in _page("daniel")["weeks"] if item["review"] == "2026-05-12")
    need, pursuits = week["tiles"][0], week["tiles"][1]
    assert (need["value"], pursuits["value"]) == (8, 7)
    assert sum(int(part["text"].split()[0]) for part in need["parts"]) == 8 and sum(stage["n"] for stage in pursuits["stages"]) == 7
    # all 7 open pursuits are among the 8, and the sentence says the eighth is another company (finding N25: "Need you
    # this week 13" beside "All 10 need you this week." read as two counts that disagree)
    assert pursuits["both"] == "All 7 need you this week. So does 1 other company."
    assert (monday.both_line(10, 10, 13), monday.both_line(10, 10, 10), monday.both_line(1, 1, 3)) == (
        "All 10 need you this week. So do 3 other companies.",
        "All 10 need you this week.",
        "It needs you this week. So do 2 other companies.",
    )
    # the sentence for every case: none, one, some, all
    assert monday.both_line(0, 0) == ""
    assert (monday.both_line(1, 1), monday.both_line(1, 0)) == ("It needs you this week.", "It does not need you this week.")
    assert (monday.both_line(5, 0), monday.both_line(5, 1), monday.both_line(5, 3), monday.both_line(5, 5)) == (
        "None of them needs you this week.",
        "1 of them needs you this week.",
        "3 of them need you this week.",
        "All 5 need you this week.",
    )
