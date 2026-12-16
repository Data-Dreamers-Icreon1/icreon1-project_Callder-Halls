"""For the partners: one screen that answers "is it working?" with counts only (dashboard/partners.py).

Every number on it is the number its own page shows (Pipeline, Marketing, Data health). Management sees
every company and the programs; an account leader sees their own companies and no budget; nobody else
sees the page. Nothing on it is a forecast. No network.
"""

from __future__ import annotations

import html
import re
from collections import Counter

from calder_abm.config_loader import load_all
from calder_abm.text import COPY, stage_label
from dashboard import access, partners, ui
from dashboard.queries import (
    marketing,
    marketing_measures,
    pipeline_rows,
    program_touches,
    reviews,
)

DATES = ["2025-05-12", "2025-11-11", "2026-05-12", "2026-11-11"]
LAST = DATES[-1]
# Words a page of counts must not use, and the labels and rule codes the other pages carry.
NOT_SAID = re.compile(r"\b(forecast\w*|project(ed|ion|ions)|expected|likely|likelihood|probab\w*|predict\w*|Inferred|Known|Unknown)\b")
RULE_CODE = re.compile(r"\b[A-Z]{3,}-[A-Z0-9]{2,}\b")


def _text(at) -> str:
    rows = list(at.main.markdown) + list(at.main.caption) + list(at.main.subheader) + list(at.main.info)
    text = "\n".join(row.value for row in rows if "<style>" not in row.value)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))


def _box(at) -> str:
    """The box that is open over the page: its title and its words. Empty when no box is open."""
    event = at._tree.children.get(2)
    for block in event.children.values() if event is not None else []:
        if getattr(block, "type", "") == "dialog":
            rows = "\n".join(row.value for row in list(block.markdown) + list(block.caption))
            return block.proto.dialog.title + " " + re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", rows)))
    return ""


def _press(at, label: str):
    """Press one of the buttons that open a count: a stage ("Proposal · 6") or a program by its name."""
    return next(button for button in at.main.button if button.label == label).click()


def test_the_periods_move_with_the_review_date_and_no_date_is_in_a_heading():
    week = [*DATES, "2026-11-16", "2026-11-17", "2026-11-18"]
    assert [item["label"] for item in partners.PERIODS] == ["Last 6 months", "Last 12 months", "Since launch"] and partners.DEFAULT_PERIOD == "6"
    launch = load_all()["scenario"]["launch_date"]

    def start(dates, review, key):
        found = partners.period_start(dates, review, key)
        return found["kind"], found["date"]

    # the review date on the list closest to that many months back, also on a day that added files brought in
    assert start(DATES, LAST, "6") == ("review", "2026-05-12") and start(DATES, LAST, "12") == ("review", "2025-11-11")
    assert start(week, "2026-11-18", "6") == ("review", "2026-05-12") and start(week, "2026-11-16", "12") == ("review", "2025-11-11")
    assert start(DATES, "2026-05-12", "6") == ("review", "2025-11-11") and start(DATES, "2026-05-12", "12") == ("review", "2025-05-12")
    # a period that reaches back to the launch or past it starts at the launch, and says so
    assert start(DATES, "2025-11-11", "12") == ("launch", launch) and start(DATES, DATES[0], "6") == ("launch", launch)
    assert "less than 12 months before this date" in partners.period_start(DATES, "2025-11-11", "12")["note"]
    for dates, review in ((DATES, LAST), (week, "2026-11-18"), (DATES, DATES[0])):
        assert start(dates, review, "launch") == ("launch", launch)
    # the date that was used is said in a note under the choice, never in a heading; an unknown key is the default
    assert partners.period_start(week, "2026-11-18", "6")["note"] == "Counted from May 12, 2026, the review date closest to 6 months before November 18, 2026."
    assert partners.period_start(DATES, LAST, "nonsense")["key"] == "6"


def test_every_number_is_the_one_its_own_page_shows(messy):
    assert reviews(messy) == DATES
    page = partners.build(messy, DATES, LAST, access.find("anne"))
    rows = pipeline_rows(messy, LAST)
    now = Counter(row["stage"] for row in rows)
    then = Counter(row["stage"] for row in pipeline_rows(messy, "2026-05-12"))

    # Pipeline: the companies at each stage, signed first, and the change since the review date before
    assert page["whole"] and page["companies"] == len(rows) == 123
    assert (page["period"]["key"], page["period"]["kind"], page["period"]["date"]) == ("6", "review", "2026-05-12")
    assert [row["stage"] for row in page["stages"]] == [stage for stage in partners.ORDER if now[stage] or then[stage]]
    assert partners.ORDER[0] == "Signed Agreement" and partners.ORDER[-2:] == ["Stalled", "Lost"] and sorted(partners.ORDER) == sorted(ui.STAGE_ORDER)
    for row in page["stages"]:
        assert row["n"] == now[row["stage"]] and row["change"] == now[row["stage"]] - then[row["stage"]], row
    assert sum(row["n"] for row in page["stages"]) == 123 and sum(row["change"] for row in page["stages"]) == 0

    # the line at the top: the Overview's signed count and the goal on file
    goal = load_all()["scenario"]["goal"]
    signed = int(messy.execute("SELECT value_num FROM marketing_measures WHERE review_date = ? AND scope = 'firm' AND measure_key = 'deals' AND window_days IS NULL", (LAST,)).fetchone()[0])
    assert page["signed"] == now["Signed Agreement"] == signed == 21 and page["verbal"] == now["Verbal Commitment"] == 8
    assert page["headline"] == f"21 companies are signed. The goal was {goal['signed_engagements']}." and page["more"] == "8 more have said yes and are not yet signed."
    assert page["aside"] == "The goal: 12 signed engagements by May 12, 2026, from a $1.2 million marketing budget."

    # what moved: every company whose stage is different is named once, with the stages the Pipeline page shows
    old = {row["account_id"]: row for row in pipeline_rows(messy, "2026-05-12")}
    changed = {row["account_name"]: (old[row["account_id"]]["label"], row["label"]) for row in rows if old[row["account_id"]]["stage"] != row["stage"]}
    moved = page["signed_in"] + page["forward"] + page["other"]
    assert sorted(item["name"] for item in moved) == sorted(changed) and len(changed) == 10 and not page["new"]
    # what was signed in the period is its own list: the companies at Signed now that were not at the start
    assert {item["name"] for item in page["signed_in"]} == {row["account_name"] for row in rows if row["stage"] == "Signed Agreement" and old[row["account_id"]]["stage"] != "Signed Agreement"}
    assert all(item["to"] != "Signed Agreement" for item in page["forward"])
    # each count opens: the companies behind it, with the stage and the next step the Pipeline page shows
    assert {stage: len(items) for stage, items in page["at_stage"].items()} == {stage: n for stage, n in now.items() if n}
    by_company = {row["account_name"]: row for row in rows}
    for stage, items in page["at_stage"].items():
        assert [item["name"] for item in items] == sorted(item["name"] for item in items)
        for item in items:
            row = by_company[item["name"]]
            assert row["stage"] == stage and item["label"] == row["label"] and item["step"] == (row["title"] or "No step was chosen."), item
    for item in moved:
        was, label = changed[item["name"]]
        assert was in item["text"] and label in item["text"], item
    by_name = {item["name"]: item["text"] for item in moved}
    # a record dates the move when there is one; going quiet is time passing, so it is the review date that showed it
    assert by_name["Ivenbrook Energy"] == "moved from Discovery to Verbal win on October 17."
    assert by_name["ABC Corp"] == "moved from Discovery to Proposal on June 1."
    assert by_name["Keswick Retail Group"] == "went quiet (Stalled) by November 11. It was at Discovery."
    assert {item["name"] for item in page["other"]} == {row["account_name"] for row in rows if row["stage"] == "Stalled" and old[row["account_id"]]["stage"] != "Stalled"}

    # Marketing: budget, verdict, and the two counts each program's sentence quotes
    programs = {program["program_name"]: program for program in marketing(messy, LAST)}
    assert [item["name"] for item in page["programs"]] == [p["program_name"] for p in sorted(programs.values(), key=lambda p: (-p["spend"], p["program_name"]))]
    assert len(page["programs"]) == 12 and sum(item["budget"] for item in page["programs"]) == goal["budget"]
    recent = {row["scope"]: int(row["value_num"]) for row in marketing_measures(messy, LAST) if row["measure_key"] == "companies_touched" and row["window_days"] == 330}
    for item in page["programs"]:
        program = programs[item["name"]]
        assert item["budget"] == program["spend"] and item["verdict"] == program["verdict"], item
        assert f"{item['moved']} of {item['touched']} touched companies moved forward" in program["text"], item
        assert item["recent"] == recent[program["program_id"]], item
    assert {item["verdict"] for item in page["programs"]} == {"Increase", "Continue", "Reduce", "Insufficient evidence"}
    assert page["association"].startswith(COPY["association"])
    # each program opens: the companies it touched since the launch, exactly as the Marketing page lists them
    for item in page["programs"]:
        listed = program_touches(messy, item["program_id"], LAST, None)
        found = partners.touched(messy, LAST, access.find("anne"), item["program_id"])
        assert found["total"] == len(listed) == len(found["mine"]) and found["others"] == 0
        assert [company["name"] for company in found["mine"]] == sorted(row["account_name"] for row in listed)

    # the longer periods: one year back, and the launch, when every listed company was a target
    year = partners.build(messy, DATES, LAST, access.find("anne"), period="12")
    back = Counter(row["stage"] for row in pipeline_rows(messy, "2025-11-11"))
    assert year["period"]["date"] == "2025-11-11" and all(row["change"] == now[row["stage"]] - back[row["stage"]] for row in year["stages"])
    since = partners.build(messy, DATES, LAST, access.find("anne"), period="launch")
    change = {row["stage"]: row["change"] for row in since["stages"]}
    assert since["period"]["kind"] == "launch" and change["Target"] == now["Target"] - 120 and change["Signed Agreement"] == 21
    assert len(since["signed_in"]) == 21 == signed and all(item["text"].startswith("signed on ") for item in since["signed_in"])
    # a company that was not on the target list at the launch has its own line, which says so
    off_list = sorted(row["account_name"] for row in rows if not row["on_target_list"])
    assert sorted(since["new"]) == off_list and len(off_list) == 3
    lines = {item["name"]: item["text"] for item in since["signed_in"] + since["forward"] + since["other"]}
    assert all(name in lines and ("not on the target list at the launch" in lines[name] or "is new on the list" in lines[name]) for name in off_list)
    assert len(lines) == sum(1 for row in rows if row["stage"] != "Target" or not row["on_target_list"])

    # what is not known: counts from Pipeline, Marketing and Data health, in words
    said = "\n".join(page["unknown"])
    assert 3 <= len(page["unknown"]) <= 6
    find = sum(1 for row in rows if row["attention"] == "Find out")
    thin = sum(1 for row in rows if row["confidence"] == "Low")
    unowned = messy.execute("SELECT COUNT(*) FROM accounts WHERE COALESCE(owner, '') = ''").fetchone()[0]
    problems = messy.execute("SELECT COUNT(*) FROM data_quality_issues").fetchone()[0]
    assert f"{find} companies have a question to answer" in said and f"For {thin} companies the records are too thin" in said
    assert f"{unowned} companies name no account leader" in said and unowned == 3
    assert f"The files held {problems} problems that the tool wrote down and did not repair." in said
    unsure = [item["name"] for item in page["programs"] if item["verdict"] == "Insufficient evidence"]
    silent = [item["name"] for item in page["programs"] if recent[programs[item["name"]]["program_id"]] == 0]
    assert f"Too few companies to judge {len(unsure)} programs: " in said and all(name in said for name in unsure)
    # the sentence says where 330 comes from (the tester's finding 24), and the number is read from the settings
    assert f"{len(silent)} programs touched no company in the last 330 days, the longer of the two periods the Marketing page counts (set in the settings): " in said and all(name in said for name in silent)
    assert partners._long_days() == max(load_all()["marketing_measures"]["windows"]) == 330


def test_an_account_leader_gets_their_own_companies_and_the_totals_of_the_practice(messy, monkeypatch):
    everyone = partners.build(messy, DATES, LAST, access.find("anne"))
    others = {row["account_name"]: row["owner"] for row in pipeline_rows(messy, LAST)}
    moved_names = set()
    for user_id in ("maya", "daniel", "sofia", "tom"):
        user = access.find(user_id)
        mine = {row["account_name"] for row in access.visible(user, pipeline_rows(messy, LAST))}
        page = partners.build(messy, DATES, LAST, user)
        assert not page["whole"] and page["companies"] == len(mine) == 30 and sum(row["n"] for row in page["stages"]) == 30
        assert page["whose"] == f"{user['name']}'s 30 companies" and page["headline"] == f"{page['signed']} of your 30 companies are signed."
        assert {item["name"] for item in page["signed_in"] + page["forward"] + page["other"]} <= mine
        assert {item["name"] for items in page["at_stage"].values() for item in items} == mine
        moved_names |= {item["name"] for item in page["signed_in"] + page["forward"] + page["other"]}
        # a program opens to this leader's own companies by name, and the others as a count
        for program in page["programs"]:
            found = partners.touched(messy, LAST, user, program["program_id"])
            assert {company["name"] for company in found["mine"]} <= mine and found["total"] == len(found["mine"]) + found["others"]
            assert found["total"] == partners.touched(messy, LAST, access.find("anne"), program["program_id"])["total"]
        # the totals of the whole practice, so one person can answer the question: counts, and the same ones management sees
        assert access.sees_practice(user)
        assert page["aside"] == "The whole practice: 21 companies are signed. The goal was 12 signed engagements by May 12, 2026, from a $1.2 million marketing budget."
        assert page["programs"] == everyone["programs"] and page["association"] == everyone["association"]
        assert page["programs_title"] == "What the marketing programs did, for the whole practice"
        # no company of another leader is named anywhere on the page or in the download
        sheet = partners.markdown(page)
        assert not [name for name, owner in others.items() if owner != user["name"] and re.search(rf"\b{re.escape(name)}\b", sheet)]
        assert "## What the marketing programs did, for the whole practice" in sheet
        # what management alone is told: companies with no owner, and the problems in the files
        assert not re.search(r"account leader|Data health", "\n".join(page["unknown"]))
        assert sum("your" in line for line in page["unknown"]) == len(page["unknown"]) - 2
    # the four leaders' pages add up to management's, less the three companies nobody owns
    assert moved_names == {item["name"] for item in everyone["signed_in"] + everyone["forward"] + everyone["other"]}

    # with the setting off, an account leader gets their own companies and nothing else: no program, no budget
    monkeypatch.setattr(access, "sees_practice", lambda user: access.scope(user) == "all")
    page = partners.build(messy, DATES, LAST, access.find("daniel"))
    sheet = partners.markdown(page)
    assert page["programs"] == [] and not page["association"] and page["aside"].startswith("These are your companies only.")
    assert "$" not in sheet and not re.search(r"budget|Verdict|program", sheet.replace(page["aside"], ""))
    assert all("your" in line for line in page["unknown"]) and sheet.count("\n## ") == 4
    assert partners.build(messy, DATES, LAST, access.find("anne"))["programs"] == everyone["programs"]


def test_who_has_the_page():
    for user_id in ("anne", "maya", "daniel", "sofia", "tom"):
        assert partners.PAGE in access.pages(access.find(user_id)) and access.sees_practice(access.find(user_id)), user_id
    for user_id in ("hannah", "sam"):
        assert partners.PAGE not in access.pages(access.find(user_id)) and not access.sees_practice(access.find(user_id)), user_id
    roles = load_all()["roles"]["roles"]
    assert roles["account_leader"]["practice_totals"] is True and "practice_totals" not in roles["management"]


def test_the_first_review_date_is_counted_from_the_launch(messy):
    for key in ("6", "12", "launch"):
        page = partners.build(messy, DATES, DATES[0], access.find("anne"), period=key)
        assert page["period"]["kind"] == "launch" and page["period"]["key"] == key
        now = Counter(row["stage"] for row in pipeline_rows(messy, DATES[0]))
        change = {row["stage"]: row["change"] for row in page["stages"]}
        assert change["Target"] == now["Target"] - 120 and sum(change.values()) == 3  # the three companies that were not on the list
        sheet = partners.markdown(page)
        assert f"## Signed {page['period']['words']}" in sheet and "It was at" not in sheet and "moved from" not in sheet
    assert "Counted from the launch of the practice on November 12, 2024." in partners.markdown(partners.build(messy, DATES, DATES[0], access.find("anne"), period="launch"))


def test_the_download_says_what_the_page_says_and_nothing_is_a_forecast(messy):
    for user_id in ("anne", "daniel"):
        page = partners.build(messy, DATES, LAST, access.find(user_id))
        sheet = partners.markdown(page)
        assert sheet.startswith("# Calder Hollis · AI Assurance and Controls: for the partners\n\nAs of November 11, 2026.")
        for words in (page["headline"], page["more"], page["aside"], "Last 6 months.", "Change in the last 6 months", page["period"]["note"], *page["unknown"]):
            assert words in sheet, words
        # no date is written in a heading: the headings name the period
        headings = [line for line in sheet.splitlines() if line.startswith("## ")]
        assert headings[:3] == ["## Where the companies stand", "## Signed in the last 6 months", "## What else changed in the last 6 months"]
        assert not any(re.search(r"\d{4}", line) for line in headings)
        for item in page["signed_in"] + page["forward"] + page["other"]:
            assert f"- {item['name']} {item['text']}" in sheet
        for row in page["stages"]:
            assert re.search(rf"\| {re.escape(row['label'])} +\| {row['n']} +\| {re.escape(partners.change_words(row['change']))} +\|", sheet), row
        for item in page["programs"]:
            assert re.search(rf"\| {re.escape(item['name'])} +\| \${item['budget']:,} +\| {item['touched']} +\| {item['moved']} +\| {item['verdict']} +\|", sheet), item
        assert not NOT_SAID.search(sheet) and not RULE_CODE.search(sheet), (NOT_SAID.search(sheet), RULE_CODE.search(sheet))
        # six parts: the fifth is each company's share of the programs' budgets, an estimate by a written rule
        assert "synthetic data" in sheet and sheet.count("\n## ") == 6 and headings[4] == "## Marketing spend by company (estimate)"
        assert page["spend"]["line"] in sheet and "does not show that a program caused a sale" in sheet
        assert partners.file_name(page) == ("For-the-partners-all-companies-2026-11-11.md" if user_id == "anne" else "For-the-partners-Daniel-Reyes-2026-11-11.md")
    # the plain word comes first and the tool's stage word follows in brackets
    assert partners.stage_words("Stalled") == "Went quiet (Stalled)" and partners.stage_words("Verbal Commitment") == "Said yes, not yet signed (Verbal win)"
    assert partners.stage_words("Signed Agreement") == stage_label("Signed Agreement") == "Signed"


def test_management_opens_the_page_and_it_reads_as_one_screen_of_counts(built, messy, app_as):
    at = app_as("anne", page=partners.PAGE)
    assert list(at.sidebar.radio[0].options) == ["Overview", "For the partners", "Pipeline", "Account", "Marketing"]
    page = partners.build(messy, DATES, LAST, access.find("anne"))
    text = _text(at)
    for words in ("AS OF NOVEMBER 11, 2026 · EVERY COMPANY ON THE LIST", page["headline"], page["more"], page["aside"], page["period"]["note"], *page["unknown"]):
        assert words in text, words
    titles = [row.value for row in at.main.markdown if row.value.startswith("#### ")]
    assert titles == ["#### Where the companies stand", "#### Signed in the last 6 months", "#### What else changed in the last 6 months", "#### What the marketing programs did", "#### What we still do not know"]
    assert not NOT_SAID.search(text) and not RULE_CODE.search(text), (NOT_SAID.search(text), RULE_CODE.search(text))
    assert "Review date moved" not in text  # nothing was added, so the date did not move
    # the period is a choice of three, with no date in it
    period = next(radio for radio in at.main.radio if radio.label == "Period")
    assert list(period.options) == ["Last 6 months", "Last 12 months", "Since launch"] and period.value == "6"
    # the two tables hold the page's numbers
    stages, programs = at.main.dataframe[0].value, at.main.dataframe[1].value
    assert list(stages.columns) == ["Stage", "Companies", "Change"]
    assert list(stages["Stage"]) == [row["label"] for row in page["stages"]] and list(stages["Companies"]) == [row["n"] for row in page["stages"]]
    assert list(stages["Change"]) == [partners.change_words(row["change"]) for row in page["stages"]]
    assert list(programs.columns) == ["Program", "Budget", "Companies it touched", "Of those, moved forward", "Verdict"]
    assert list(programs["Program"]) == [item["name"] for item in page["programs"]] and list(programs["Of those, moved forward"]) == [item["moved"] for item in page["programs"]]
    # the first lines are on the page, the rest are folded, and the page can be taken to the meeting
    lines = page["forward"]
    assert len(lines) > partners.LINES_SHOWN and [box.label for box in at.main.expander] == [f"{len(lines) - partners.LINES_SHOWN} more"]
    assert [button.label for button in at.main.get("download_button")] == ["Download this page"]

    # each count opens: press a stage and its companies open in a box over the page, each with the next step
    # and an Open button. The page under the box does not change.
    captions = [row.value for row in at.main.caption]
    assert "Press a stage to see its companies" in captions and "Press a program to see the companies it touched" in captions
    labels = [button.label for button in at.main.button]
    # a stage's button carries its short name and its count, so every button is one line
    assert all(f"{stage_label(row['stage'])} · {row['n']}" in labels for row in page["stages"] if row["n"]) and all(item["name"] in labels for item in page["programs"])
    under = _text(at)
    assert not _box(at)
    _press(at, "Proposal · 6").run()
    assert not at.exception
    at_proposal = page["at_stage"]["Proposal / RFP"]
    text = _box(at)
    assert text.startswith(f"Proposal: {len(at_proposal)} companies") and len(at_proposal) == 6 and _text(at) == under
    for item in at_proposal:
        assert f"{item['name']} is at Proposal. Next step: {item['step']}" in text, item
        assert [button for button in at.button if button.key == f"partners-box-stage-{item['account_id']}" and button.help == f"Open {item['name']}"], item

    # each program opens: the companies it touched since the launch
    program = next(item for item in page["programs"] if item["name"] == "Executive roundtables")
    found = partners.touched(messy, LAST, access.find("anne"), program["program_id"])
    _press(at, "Executive roundtables").run()
    assert not at.exception
    text = _box(at)
    assert text.startswith("Executive roundtables ") and "Proposal:" not in text and _text(at) == under  # one box at a time
    assert f"Executive roundtables touched {found['total']} companies since the launch." in text and "it is not a sale" in text
    assert all(company["name"] in text for company in found["mine"]) and "of them are yours" not in text
    # Open inside the box goes to that company's page
    first = found["mine"][0]
    next(button for button in at.button if button.key == f"partners-box-touched-{program['program_id']}-{first['account_id']}").click().run()
    assert not at.exception and at.session_state["page"] == "Account" and at.session_state["account"] == first["name"] and not _box(at)
    at.sidebar.radio[0].set_value(partners.PAGE).run()

    # another period: one year back, then the launch. Anything else done on the page puts the box away
    assert not at.exception and not _box(at)
    next(radio for radio in at.main.radio if radio.label == "Period").set_value("12").run()
    assert not at.exception
    again = partners.build(messy, DATES, LAST, access.find("anne"), period="12")
    table = at.main.dataframe[0].value
    assert list(table["Change"]) == [partners.change_words(row["change"]) for row in again["stages"]] != list(stages["Change"])
    assert "Signed in the last 12 months" in _text(at) and again["period"]["note"] in _text(at)
    next(radio for radio in at.main.radio if radio.label == "Period").set_value("launch").run()
    assert not at.exception and "Signed since the launch" in _text(at) and "Counted from the launch of the practice on November 12, 2024." in _text(at)
    # each line opens the company's page
    name = partners.build(messy, DATES, LAST, access.find("anne"), period="launch")["signed_in"][0]["name"]
    next(button for button in at.main.button if button.help == f"Open {name}").click().run()
    assert not at.exception and at.session_state["page"] == "Account" and at.session_state["account"] == name


def test_an_account_leader_opens_the_page_and_the_others_do_not_have_it(built, messy, app_as):
    at = app_as("daniel", page=partners.PAGE)
    assert list(at.sidebar.radio[0].options) == ["Today", "Pipeline", "Account", "For the partners"]
    page = partners.build(messy, DATES, LAST, access.find("daniel"))
    text = _text(at)
    for words in ("AS OF NOVEMBER 11, 2026 · DANIEL REYES'S 30 COMPANIES", page["headline"], page["more"], page["aside"], page["period"]["note"], *page["unknown"]):
        assert words in text, words
    assert "The whole practice: 21 companies are signed. The goal was 12 signed engagements" in text
    assert len(at.main.dataframe) == 2 and int(at.main.dataframe[0].value["Companies"].sum()) == 30
    # the programs of the whole practice, the same rows management sees; the Marketing page is not his, so it is not named
    assert "What the marketing programs did, for the whole practice" in text and "on the Marketing page" not in text
    programs = at.main.dataframe[1].value
    assert list(programs["Program"]) == [item["name"] for item in page["programs"]] and list(programs["Verdict"]) == [item["verdict"] for item in page["programs"]]
    assert not NOT_SAID.search(text) and not RULE_CODE.search(text)
    assert [button.label for button in at.main.get("download_button")] == ["Download this page"]
    assert not at.sidebar.get("download_button")  # the export with every company is still not theirs
    # a program opens to his own companies by name; the companies of the other leaders are a count
    program = next(item for item in page["programs"] if item["name"] == "Executive roundtables")
    found = partners.touched(messy, LAST, access.find("daniel"), program["program_id"])
    _press(at, "Executive roundtables").run()
    assert not at.exception
    opened = _box(at)
    assert f"Executive roundtables touched {found['total']} companies since the launch." in opened and f"{len(found['mine'])} of them are yours." in opened
    mine = {row["account_name"] for row in access.visible(access.find("daniel"), pipeline_rows(messy, LAST))}
    assert {company["name"] for company in found["mine"]} <= mine and found["others"] > 0
    assert not [row["account_name"] for row in pipeline_rows(messy, LAST) if row["account_name"] not in mine and re.search(rf"\b{re.escape(row['account_name'])}\b", opened)]
    # the marketing leader and the data admin have one page each, and it is not this one
    for user_id, title in (("hannah", "Marketing on November 11, 2026"), ("sam", "Open data")):
        other = app_as(user_id)
        assert not other.radio and title in _text(other) and partners.PAGE not in _text(other)


def test_a_name_from_a_file_is_plain_text_in_the_sheet(messy):
    """Rule 16 in the sheet to download (the security test of November 28, 2026, finding 2): a company named as a
    tag, a formula or a piece of Markdown is written as the letters it is, and cannot break the table."""
    import copy

    tag, formula, table = '<img src=x onerror=alert(1)> "Evil" & Co', '=HYPERLINK("http://evil.example/x","Pay")', "A|B [pay](http://evil.example) `c`\n# Head"
    page = copy.deepcopy(partners.build(messy, DATES, LAST, access.find("anne")))
    before = partners.markdown(page)
    assert "Hart & Voss Logistics" in before  # a plain name is written as it is
    page["forward"] = [{"name": tag, "text": "moved from Discovery to Proposal on June 1."}, {"name": formula, "text": "signed on June 2."}, {"name": table, "text": "reached Proposal."}]
    page["other"] = [{"name": "-1+1", "text": "went quiet."}]
    page["programs"][0]["name"] = formula
    page["spend"]["rows"][0]["name"], page["spend"]["rows"][1]["name"], page["spend"]["rows"][2]["name"] = tag, formula, table
    page["unknown"] = [f"1 company has a question to answer before more time is spent on it: {tag}."]
    sheet = partners.markdown(page)
    lines = sheet.splitlines()
    assert '- &lt;img src=x onerror=alert(1)&gt; "Evil" & Co moved from Discovery to Proposal on June 1.' in lines
    assert """- '=HYPERLINK("http://evil.example/x","Pay") signed on June 2.""" in lines and "- '-1+1 went quiet." in lines
    assert "- A\\|B \\[pay\\](http://evil.example) \\`c\\` # Head reached Proposal." in lines
    assert '- 1 company has a question to answer before more time is spent on it: &lt;img src=x onerror=alert(1)&gt; "Evil" & Co.' in lines
    # no tag, no cell that starts a formula, no link, and every row of every table keeps its number of columns
    assert "<" not in sheet and ">" not in sheet and not re.search(r"(?<!\\)[\[\]`]", sheet)
    rows = [re.split(r"(?<!\\)\|", line)[1:-1] for line in lines if line.startswith("|")]
    was = [re.split(r"(?<!\\)\|", line)[1:-1] for line in before.splitlines() if line.startswith("|")]
    assert [len(row) for row in rows] == [len(row) for row in was] and len(rows) > 20
    # (the tool's own count of a change, "+4", is a number and stays as it is)
    assert not [cell for row in rows for cell in row if cell.strip().startswith(("=", "@")) or re.match(r"\+\D", cell.strip())]
    assert sum("'=HYPERLINK" in cell for row in rows for cell in row) == 2 and sum("&lt;img" in cell for row in rows for cell in row) == 1
    assert not [line for line in lines if line.startswith("# Head")]
    assert (partners.plain_name("&#60;b&#62;"), partners.plain_name("@sum"), partners.plain_name("+1")) == ("&amp;#60;b&amp;#62;", "'@sum", "'+1")


def test_a_company_that_went_quiet_and_came_back_is_dated_by_the_review_date_that_shows_it_back(monkeypatch):
    """Drumlin Foods held its discovery meeting on May 27, went quiet (Stalled on November 11) and came back in the
    week to November 30. The page said it "moved from Qualified to Discovery on May 27" in the week Today said it
    "moved from Stalled to Discovery" (the tester's week of November 28, 2026, finding 13). A record's day dates the
    move only when no review date after it shows the company at another stage."""
    monkeypatch.setattr(partners, "stage_history", lambda conn, account_id, review: [{"stage": "Qualified Lead", "occurred_at": "2026-04-21"}, {"stage": "Active Conversation", "occurred_at": "2026-05-27"}])
    came_back = {"2026-11-11": {"A": "Stalled"}, "2026-11-23": {"A": "Stalled"}, "2026-11-30": {"A": "Active Conversation"}}
    assert partners._when(None, "A", "Active Conversation", "2026-05-12", "2026-11-30", came_back) == "by November 30"
    stayed = {"2026-11-11": {"A": "Active Conversation"}, "2026-11-30": {"A": "Active Conversation"}}
    assert partners._when(None, "A", "Active Conversation", "2026-05-12", "2026-11-30", stayed) == "on May 27"
