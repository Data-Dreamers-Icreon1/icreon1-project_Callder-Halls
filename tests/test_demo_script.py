"""docs/demo-daniel.md is played from start to end: three weeks, six steps. Every line the script quotes
is on the page at that step, word for word, and every number the presenter says is there too. No network.

The list is built the way the presenting computer builds it (saved AI answers), in a folder of its own.
"""

from __future__ import annotations

import html
import json
import re


from calder_abm.config_loader import load_all
from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, ask, book, call_sheet, open_data, write_back
from dashboard.queries import pipeline_rows, reviews

SCRIPT = PROJECT / "docs" / "demo-daniel.md"
DAILY = PROJECT / "Data packages"
WEEK1, WEEK2, WEEK3, WEEK4, WEEK5 = (
    "2026-11-16 Week 1.xlsx",
    "2026-11-23 Week 2.xlsx",
    "2026-11-30 Week 3.xlsx",
    "2026-12-07 Week 4.xlsx",
    "2026-12-14 Week 5.xlsx",
)
WORDS = ["Week 1, November 16, 2026", "Week 2, November 23, 2026", "Week 3, November 30, 2026", "Week 4, December 7, 2026", "Week 5, December 14, 2026"]
QUESTION = "What are we doing with South Line Bank?"


def _blocks(section: str, until: str, mark: str) -> list[str]:
    body = SCRIPT.read_text(encoding="utf-8").split(section, 1)[1].split(until, 1)[0]
    return re.split(mark, body, flags=re.MULTILINE)[1:]


def _parts(block: str) -> dict:
    return {
        "do": re.search(r"^\*\*Do\.\*\* (.+)$", block, flags=re.MULTILINE).group(1),
        "say": re.search(r"^\*\*Say\.\*\* (.+)$", block, flags=re.MULTILINE).group(1),
        "shows": re.findall(r"^- “(.+)”$", block, flags=re.MULTILINE),
    }


def _steps() -> dict[int, dict]:
    """The six steps of the script: the seconds in the heading, what is said, and the quoted page lines."""
    steps = {}
    for block in _blocks("## The three weeks", "## Another week", r"^### Step "):
        steps[int(block.split(".", 1)[0])] = {"seconds": int(re.search(r"\((\d+) seconds\)", block.splitlines()[0]).group(1)), **_parts(block)}
    return steps


def _more_days() -> dict[str, dict]:
    """The two days kept for "give it another day"."""
    return {block.splitlines()[0].strip(): _parts(block) for block in _blocks("## Another week", "## If something fails", r"^### ")}


def _plain(markup: str) -> str:
    """Page text without its markup, with single spaces."""
    text = re.sub(r"<style>.*?</style>", " ", markup, flags=re.DOTALL)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).replace("**", "").strip()


def _page(at) -> str:
    """Everything a person can read on the page: text, tiles, buttons and the names of the folded sections."""
    parts = []
    for kind in ("markdown", "caption", "info", "warning", "error", "success"):
        parts += [_plain(row.value) for row in getattr(at.main, kind)]
    parts += [f"{tile.label} {tile.value}" for tile in at.main.metric]
    parts += [button.label for button in at.main.button]
    parts += [box.label for box in at.main.expander]
    parts += [button.label for button in at.get("download_button")]
    # a box that is open over the page (For the partners): its title and its lines
    event = at._tree.children.get(2)
    for block in event.children.values() if event is not None else []:
        if getattr(block, "type", "") == "dialog":
            parts += [block.proto.dialog.title] + [_plain(row.value) for row in list(block.markdown) + list(block.caption)]
    return "\n".join(part for part in parts if part)


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _check(step: dict, page: str, name) -> None:
    for line in step["shows"]:
        assert _squash(line) in _squash(page), f"step {name}: the page does not say “{line}”"
    for said in re.findall(r"\d+", step["say"]):
        assert re.search(rf"(?<!\d){said}(?!\d)", page), f"step {name}: the number {said} is said but is not on the page"


def _stand_in(body: str):
    """An answer of the agreed shape for the test. On the presenting computer the model writes it."""
    records = re.findall(r"^- (R\d+) \| (\d{4}-\d{2}-\d{2}) \| (.*)$", body, re.MULTILINE)
    questions = re.findall(r"^- (Q\d+) \| (.*)$", body, re.MULTILINE)
    proposal = next(row for row in records if "sent a proposal" in row[2])
    stage = re.search(r"^STATE \| Stage: (.*?)\. Trend:", body, re.MULTILINE).group(1)
    answer = {
        "can_answer": True,
        "stage": stage,
        "action_id": re.search(r"^STEP \| Chosen next step (\S+):", body, re.MULTILINE).group(1),
        "sentences": [
            {"text": f"The company is at the {stage} stage.", "sources": ["STATE"]},
            {"text": f"A proposal was sent on {proposal[1]}.", "sources": [proposal[0]]},
            {"text": "The next step is to follow up on the proposal.", "sources": ["STEP"]},
            {"text": "It is not known who else is in the process.", "sources": [questions[-1][0]]},
        ],
    }
    return json.dumps(answer), {"input": 1100, "output": 150, "cache_read": 0, "cache_write": 0, "thinking": 0}, "STOP"


def _add(at, name: str) -> None:
    """Daniel adds a week's data package from the sidebar: the next week is offered first, and he presses the button."""
    box = next(item for item in at.sidebar.selectbox if item.label == "This week's data package")
    assert box.value == name, (box.value, name)  # the first package that is not on the list yet
    next(button for button in at.sidebar.button if button.label == "Add the data package").click().run()
    assert not at.exception and not at.error, [item.value for item in at.error]
    assert at.session_state["page"] == "Today"


def _open(at, name: str) -> None:
    next(button for button in at.main.button if button.help == f"Open {name}").click().run()
    assert not at.exception and at.session_state["page"] == "Account" and at.session_state["account"] == name


def test_the_script_has_six_steps_and_takes_about_three_minutes():
    steps = _steps()
    assert sorted(steps) == [1, 2, 3, 4, 5, 6]
    assert sum(step["seconds"] for step in steps.values()) == 180
    for number, step in steps.items():
        assert step["do"] and step["say"].startswith('"') and step["say"].endswith('"') and len(step["shows"]) >= 4, number
    assert list(_more_days()) == ["Week 4", "Week 5"]
    text = SCRIPT.read_text(encoding="utf-8")
    # the people and passcodes are the ones in config/roles.yaml, and the files it names are in the project
    daniel = access.find("daniel")
    assert f"Sign in as {daniel['name']}, passcode `{daniel['passcode']}`" in text
    # one user: nobody else is named in the script, and the sign-in screen offers nobody else
    assert not [user["name"] for user in access.users() if user["id"] != "daniel" and user["name"] in text]
    # the data packages are at the top of the project, and the script names each by the words the sidebar shows
    assert PROJECT / load_all()["today"]["data_packages"]["folder"] == DAILY and "`Data packages`" in text
    for name, words in zip((WEEK1, WEEK2, WEEK3, WEEK4, WEEK5), WORDS, strict=True):
        assert (DAILY / name).exists() and f"**{words}**" in text, name
    assert (PROJECT / "start.sh").exists() and "bash start.sh" in text
    # the words it tells the presenter to expect are the page's own
    assert "This question has no saved answer for this company on this date." in text
    assert load_all()["ask"]["words"]["cannot"] in text and load_all()["ask"]["words"]["saved"] in text
    assert ask.rehearsed("South Line Bank")[0] == QUESTION and f"**{QUESTION}**" in text
    for label in ("This week's data package", "Add the data package", "Add new data", "Choose files", "Add to the list", "Start again", "Take every added file off the list", "Yes, take them all off", "Save the note", "Prepare the call", "Ask AI", "Write back what happened", "For the partners"):
        assert f"**{label}**" in text, label
    # what is not real is said, in the script as on the slides
    for words in ("synthetic", "not a live connection", "not real security", "It is not evidence"):
        assert words in text, words


def test_every_line_and_number_in_the_script_is_on_the_page(presenting_computer, app_as):
    steps = _steps()
    # the settings on file let the daily files count before their days have come; the computer's own date is
    # November 14 here, and a later day when tests/test_demo_on_the_day.py plays this script again
    assert "2026-11-14" <= book.clock() < "2026-12-14" and book.latest_day() == "2026-12-14"

    # 1. Week 1: Daniel signs in and adds the week's data package
    at = app_as("daniel", timeout=120)
    assert at.session_state["page"] == "Today" and [box.label for box in at.sidebar.get("file_uploader")] == ["Add a file of your own"]
    packages = next(item for item in at.sidebar.selectbox if item.label == "This week's data package")
    assert list(packages.options) == WORDS
    assert not [box.label for box in at.sidebar.expander if box.label == "Start again"]  # nothing was added yet
    _add(at, WEEK1)
    _check(steps[1], _page(at), 1)
    assert at.sidebar.selectbox[0].value == "2026-11-16"

    # 2. he opens the company that went quiet and writes back, with the words the script gives
    _open(at, "Hart & Voss Logistics")
    before = _page(at)
    assert "Resolve the open conflict check before the next meeting." in before and "It was opened on June 25, 2026 and was still open on November 16, 2026." in before
    typed = re.search(r"Type: `(.+?)`", steps[2]["do"]).group(1)
    next(button for button in at.main.button if button.label == "Write back what happened").click().run()
    at.text_area[0].set_value(typed)
    next(button for button in at.main.button if button.label == "Save the note").click().run()
    assert not at.exception and not at.error
    _check(steps[2], _page(at), 2)

    # 3. Week 2's package, on top of Week 1's and the note
    _add(at, WEEK2)
    tuesday = _page(at)
    _check(steps[3], tuesday, 3)
    first = [html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value]
    assert len(first) == 2 and "SOUTH LINE BANK" in first[0] and "ABC CORP" in first[1]
    assert at.sidebar.selectbox[0].options[-2:] == ["November 16, 2026 (added records)", "November 23, 2026 (newest record)"]

    # 4. the question was answered once before class, so its answer is saved and needs no call
    _open(at, "South Line Bank")
    conn = connect(book.current_db())
    try:
        last = reviews(conn)[-1]
        bank = next(row for row in pipeline_rows(conn, last) if row["account_name"] == "South Line Bank")
        saved = ask.ask(conn, bank["account_id"], last, QUESTION, allow_live=True, sender=_stand_in)
        cost = ask.estimate(conn, bank["account_id"], last)["cost"]
    finally:
        conn.close()
    assert last == "2026-11-23" and saved["status"] == "answered" and presenting_computer in ask.answers_path().parents
    next(button for button in at.main.button if button.label == "Ask AI").click().run()
    next(button for button in at.main.button if button.label == QUESTION).click().run()
    assert not at.exception
    asked = _page(at)
    _check(steps[4], asked, 4)
    # the green line after each package said it: with new records, Ask answers again
    assert "On a company with new records, Ask answers again from them." in tuesday
    assert "November 19, 2026 · Proposal sent · proposals.csv, row" in asked and "Proposal record" in asked
    # the cost the script names before class is the page's own figure for one question
    assert f"One question costs about ${cost:.3f} at most." in SCRIPT.read_text(encoding="utf-8")

    # 5. Week 3's package
    _add(at, WEEK3)
    _check(steps[5], _page(at), 5)
    first = [html.unescape(row.value) for row in at.main.markdown if 'class="ch-hero"' in row.value]
    assert len(first) == 2 and "ABC CORP" in first[0] and "SOUTH LINE BANK" in first[1]  # the verbal yes comes first now

    # 6. the call sheet: the button on the page, and the sheet the page builds
    _open(at, "ABC Corp")
    next(button for button in at.main.button if button.label == "Prepare the call").click().run()
    assert not at.exception
    conn = connect(book.current_db())
    try:
        abc = next(row for row in pipeline_rows(conn, "2026-11-30") if row["account_name"] == "ABC Corp")
        sheet = _plain(call_sheet.build(conn, abc, "2026-11-30", prepared_for="Daniel Reyes"))
    finally:
        conn.close()
    _check(steps[6], _page(at) + "\n" + sheet, 6)

    # the partner question, after Week 3's package: Daniel's own companies, with a count that opens
    asked = _parts(SCRIPT.read_text(encoding="utf-8").split("## If they ask: is the money working?", 1)[1].split("## After the demo", 1)[0])
    assert len(asked["shows"]) == 10 and "**For the partners**" in asked["do"] and "**Proposal · 3**" in asked["do"]
    at.sidebar.radio[0].set_value("For the partners").run()
    assert not at.exception
    next(button for button in at.main.button if button.label == "Proposal · 3").click().run()
    assert not at.exception
    _check(asked, _page(at), "the partner question")
    assert len(at.main.dataframe) == 2 and len(at.main.dataframe[1].value) == 12  # his stages, and the twelve programs

    # another week, twice: Week 4 and Week 5 on top of the three weeks
    more = _more_days()
    at = app_as("daniel", timeout=120)
    _add(at, WEEK4)
    _check(more["Week 4"], _page(at), "Week 4")
    _add(at, WEEK5)
    _check(more["Week 5"], _page(at), "Week 5")
    conn = connect(book.current_db())
    try:
        assert reviews(conn)[-5:] == ["2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]
        assert next(row for row in pipeline_rows(conn, "2026-12-14") if row["account_name"] == "ABC Corp")["label"] == "Signed"
    finally:
        conn.close()

    # after the demo: Start again, in Daniel's sidebar, puts everything back, the note included
    runs = open_data.list_runs()
    assert len(runs) == 6 and write_back.label() in [run["label"] for run in runs]
    assert [box.label for box in at.sidebar.expander if box.label == "Start again"] and "Every data package is on the list." in [row.value for row in at.sidebar.caption]
    next(button for button in at.sidebar.button if button.label == "Take every added file off the list").click().run()
    assert not at.exception and open_data.list_runs() == runs  # nothing leaves before the yes
    next(button for button in at.sidebar.button if button.label == "Yes, take them all off").click().run()
    assert not at.exception and not open_data.list_runs() and book.current_db() == presenting_computer / "calder_abm.db"
    back = _page(at)
    assert "What went back" in back and "All 6 data sets were taken off the list" in back and "The review date went back from December 14 to November 11, 2026." in back
    assert "New records from" not in back and at.sidebar.selectbox[0].value == "2026-11-11"
    assert next(item for item in at.sidebar.selectbox if item.label == "This week's data package").value == WEEK1
