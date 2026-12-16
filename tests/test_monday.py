"""Today: the account leader's first page. It repeats what the rules wrote and decides nothing."""

from __future__ import annotations

import html
import re

from calder_abm.config_loader import load_all

LAST = "2026-11-11"
NEEDS = ("Act now", "Push", "Find out")


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))


def _mine(conn, owner: str, review: str = LAST) -> list[dict]:
    rows = conn.execute(
        """
        SELECT a.account_id, a.account_name, s.stage, s.attention, s.priority_score, r.title, r.who, r.reason
        FROM account_assessments s
        JOIN accounts a ON a.account_id = s.account_id
        LEFT JOIN recommendations r ON r.account_id = s.account_id AND r.review_date = s.review_date
        WHERE a.owner = ? AND s.review_date = ?
        """,
        (owner, review),
    ).fetchall()
    return [dict(row) for row in rows]


def test_an_account_leader_lands_on_their_monday(built, messy, app_as):
    at = app_as("daniel")
    assert at.session_state["page"] == "Today"
    assert list(at.radio[0].options) == ["Today", "Pipeline", "Account", "For the partners"]
    body = _text(at)
    mine = _mine(messy, "Daniel Reyes")
    needed = [row for row in mine if row["attention"] in NEEDS or row["stage"] == "Stalled"]
    assert "Good morning, Daniel." in body
    assert f"Your briefing as of November 11, 2026. {len(mine)} companies are yours. {len(needed)} need you this week." in body
    # the order to work in, as the playbook's attention tiers give it
    heads = [html.unescape(row.value) for row in at.main.markdown if 'class="ch-kind-h"' in row.value]
    assert [re.search(r">(\d+\. [A-Za-z]+)<span", head).group(1) for head in heads] == ["1. Act", "2. Verify", "3. Revive", "4. Changed"]
    # each heading carries its own colour from the settings, the count of its companies, and the word beside the colour
    conf = load_all()["today"]["my_monday"]
    assert [re.search(r"border-bottom-color:(#[0-9a-f]{6})", head).group(1) for head in heads] == [conf["colours"][key] for key in ("act", "find", "last_call", "changed")]
    assert len(set(conf["colours"].values())) == 6 and set(conf["colours"]) == set(conf["headings"])
    # the first tile says the same counts as coloured chips, each with its word
    tiles = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-tiles four"' in row.value)
    assert re.findall(r'<span class="ch-kind" style="background:(#[0-9a-f]{6})">(\d+ to [a-z]+)</span>', tiles) == [
        (conf["colours"]["act"], "1 to act"),
        (conf["colours"]["find"], "5 to verify"),
        (conf["colours"]["last_call"], "3 to revive"),
    ]
    # under each heading: the playbook's own sentence for that attention label, and the date the change is counted from
    said = {item["label"]: item["text"] for item in load_all()["action_playbook"]["attention_order"]}
    under = " ".join(heads)
    assert said["Act now"] in under and said["Find out"] in under and said["Push"] not in under  # nobody to push on this date
    assert conf["last_call_line"] in under
    assert "Since May 12, 2026: the companies whose stage is different now." in under
    hero = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value)
    assert "ABC CORP · Proposal · High confidence" in hero
    assert "Offer the General Counsel a walkthrough of the terms." in hero and "Jordan Hale, General Counsel" in hero
    # one Open button for each company that needs him, and it opens that company's page
    opens = [button for button in at.main.button if button.label == "Open"]
    assert len(opens) == len(needed)
    opens[0].click().run()
    assert not at.exception
    assert at.session_state["page"] == "Account" and at.session_state["account"] == "ABC Corp"


def test_the_week_is_drawn_as_one_mark_for_each_company(built, messy, app_as):
    """Under the briefing sentence: the same companies as a picture. One mark a company, grouped by what it needs
    this week, each group in its heading's colour with the heading's word under it. Nothing new is counted."""
    at = app_as("daniel")
    mine = _mine(messy, "Daniel Reyes")
    conf = load_all()["today"]["my_monday"]
    strip = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-week"' in row.value)
    groups = re.findall(r'<div class="g"><div class="m">(.*?)</div><span style="color:(#[0-9a-f]{6})">([A-Za-z]+)</span></div>', strip)
    want = {
        "act": [row for row in mine if row["attention"] == "Act now"],
        "push": [row for row in mine if row["attention"] == "Push"],
        "find": [row for row in mine if row["attention"] == "Find out"],
        "last_call": [row for row in mine if row["stage"] == "Stalled" and row["attention"] not in NEEDS],
    }
    want["rest"] = [row for row in mine if not any(row in rows for rows in want.values())]
    shown = [key for key in ("act", "push", "find", "last_call", "rest") if want[key]]
    # the word stays beside the colour, and both come from the settings
    assert [(colour, word) for _marks, colour, word in groups] == [(conf["colours"][key], conf["headings"][key]) for key in shown]
    counted = 0
    for (marks, colour, _word), key in zip(groups, shown, strict=True):
        tips = re.findall(r'<i class="(due|hold)" title="([^"]*)" style="background:(#[0-9a-f]{6});animation-delay:\d+ms"></i>', marks)
        assert len(tips) == len(want[key]) and marks.count("<i ") == len(tips)
        assert {mark for mark, _tip, _colour in tips} == {"hold" if key == "rest" else "due"} and {c for _m, _t, c in tips} == {colour}
        # each mark names its company; the companies are this account leader's own and nobody else's
        assert sorted(tip.split(": ")[0] for _mark, tip, _colour in tips) == sorted(row["account_name"] for row in want[key])
        counted += len(tips)
    assert counted == len(mine) == 30
    said = ", ".join(f"{len(want[key])} {conf['headings'][key].lower()}" for key in shown)
    assert f'role="img" aria-label="{len(mine)} companies: {said}"' in strip
    # the strip sits between the sentence it draws and the four tiles
    order = [row.value for row in at.main.markdown]
    place = next(index for index, value in enumerate(order) if 'class="ch-week"' in value)
    assert "Your briefing as of" in order[place - 1] and 'class="ch-tiles four"' in order[place + 1]


def test_the_briefing_says_only_what_the_rules_wrote(built, messy, app_as):
    at = app_as("daniel")
    body = _text(at)
    mine = _mine(messy, "Daniel Reyes")
    needed = [row for row in mine if row["attention"] in NEEDS or row["stage"] == "Stalled"]
    rest = [row for row in mine if row not in needed]
    cards = [html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value or 'class="ch-card ch-ask ch-kinded"' in row.value]
    assert len(cards) == len(needed)
    for row in needed:
        # the hero writes the name in capitals; the other cards as it is on the list
        card = next(card for card in cards if row["account_name"] in card or row["account_name"].upper() in card)
        # the step, the person and the reason are the playbook's own words
        assert row["title"] in card and row["who"] in card and row["reason"] in card, row["account_name"]
    # every other company is named once under the step the playbook chose for it, and has no card
    folded = html.unescape("\n".join(row.value for expander in at.main.expander for row in expander.markdown))
    assert f"Hold: {len(rest)} companies need nothing this week" in [expander.label for expander in at.main.expander]
    for row in rest:
        assert row["account_name"] in folded and not any(row["account_name"] in card for card in cards), row["account_name"]
    # nobody else's company, and nothing of marketing, the files or the export
    others = {row[0] for row in messy.execute("SELECT account_name FROM accounts WHERE COALESCE(owner, '') != 'Daniel Reyes'")}
    assert not [name for name in others if name in body or name in folded]
    for words in ("Marketing programs", "Budget", "Open data", "Data health", "forecast", "probab"):
        assert words not in body, words
    assert not at.sidebar.get("download_button")


def test_the_briefing_tells_what_changed_and_where_it_comes_from(built, messy, app_as):
    at = app_as("daniel")
    body = _text(at)
    now = {row["account_id"]: row for row in _mine(messy, "Daniel Reyes")}
    then = {row["account_id"]: row for row in _mine(messy, "Daniel Reyes", "2026-05-12")}
    moved = [now[key]["account_name"] for key in now if key in then and then[key]["stage"] != now[key]["stage"]]
    # the card under "Changed" (the day-by-day card above it also holds lists of facts)
    changed = next(html.unescape(row.value) for row in at.main.markdown if row.value.startswith('<div class="ch-card ch-kinded"'))
    assert sorted(moved) == ["ABC Corp", "Drumlin Foods", "Hart & Voss Logistics", "Nimblepath Software"]
    assert "<b>ABC Corp</b> moved from Discovery to Proposal." in changed
    assert "<b>Drumlin Foods</b> went quiet: it was Qualified and is now Stalled." in changed
    # tone is said as a reading, never as evidence
    assert "The tone of recent messages is cooling at" in changed and "That is a reading of the words, not evidence." in changed
    # the records behind the page: only those that happened after the last review and had arrived by this one
    ids = list(now)
    marks = ", ".join("?" for _ in ids)
    count = messy.execute(
        f"""
        SELECT COUNT(*) FROM signals WHERE account_id IN ({marks})
          AND substr(occurred_at, 1, 10) > '2026-05-12' AND substr(occurred_at, 1, 10) <= ? AND substr(received_at, 1, 10) <= ?
        """,
        (*ids, LAST, LAST),
    ).fetchone()[0]
    assert f"Since May 12, 2026 the tool read {count} new records about your companies:" in body
    assert "A record counts only once it had happened and had arrived by the review date." in body


def test_the_briefing_follows_the_review_date(built, messy, app_as):
    at = app_as("daniel")
    at.sidebar.selectbox[0].set_value("2025-05-12").run()
    assert not at.exception
    body = _text(at)
    mine = _mine(messy, "Daniel Reyes", "2025-05-12")
    needed = [row for row in mine if row["attention"] in NEEDS or row["stage"] == "Stalled"]
    assert f"Your briefing as of May 12, 2025. {len(mine)} companies are yours. {len(needed)} need you this week." in body
    assert "This is the first review date" in body
    assert not any('class="ch-kind-h"' in row.value and "Changed" in row.value for row in at.main.markdown)
    # nothing from later than that date: ABC Corp's proposal step is from 2026
    assert "Offer the General Counsel a walkthrough of the terms." not in body
    assert len([button for button in at.main.button if button.label == "Open"]) == len(needed)


def test_only_account_leaders_have_a_monday_page(built, app_as):
    for user in ("anne", "hannah", "sam"):
        at = app_as(user)
        assert "Today" not in [option for radio in at.radio for option in radio.options], user
        assert "Good morning" not in _text(at), user
    # every account leader gets their own, with their own companies
    for user, name in (("maya", "Maya"), ("sofia", "Sofia"), ("tom", "Tom")):
        at = app_as(user)
        assert f"Good morning, {name}." in _text(at) and "ABC Corp" not in _text(at)


def test_new_records_counts_by_file_and_by_date(messy):
    from dashboard.queries import new_records

    abc = messy.execute("SELECT account_id FROM accounts WHERE account_name = 'ABC Corp'").fetchone()[0]
    since = new_records(messy, [abc], "2026-05-12", LAST)
    everything = new_records(messy, [abc], None, LAST)
    early = new_records(messy, [abc], None, "2025-05-12")

    def total(rows: list[dict]) -> int:
        return sum(row["n"] for row in rows)

    assert 0 < total(since) < total(everything) and total(early) < total(everything)
    assert all(row["newest"] <= LAST for row in everything) and all(row["newest"] <= "2025-05-12" for row in early)
    assert new_records(messy, [], None, LAST) == []
