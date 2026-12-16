"""docs/demo-daniel.md played through the service the React pages use: three weeks, six steps, the partner question,
two more weeks, and Start again. Every line the script quotes is in what the service sends the page at that step,
and every number the presenter says is there too. Lines are compared without spaces and without case, because the
React page sets a card's label line in small capitals. No network: the test client talks to the service in this
process, and the list is built the way the presenting computer builds it (the presenting_computer fixture).
"""

from __future__ import annotations

import importlib.util
import re
import warnings

from calder_abm.db import connect
from calder_abm.paths import PROJECT
from dashboard import access, ask, book, open_data
from dashboard.queries import pipeline_rows, reviews
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
# a composite line for each pair of words the page shows side by side
PAIRS = (("name", "text", " "), ("company", "said", " · "), ("head", "count", " · "), ("label", "after", " "), ("what", "text", ": "))


def _streamlit_test():
    """The Streamlit demo test, for the script's steps, its question and its stand-in answer: one reading of the script."""
    spec = importlib.util.spec_from_file_location("demo_streamlit", PROJECT / "tests" / "test_demo_script.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


demo = _streamlit_test()


def _strings(value, out: list[str]) -> list[str]:
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for first, second, between in PAIRS:
            if isinstance(value.get(first), str) and isinstance(value.get(second), str):
                out.append(f"{value[first]}{between}{value[second]}")
        for item in value.values():
            _strings(item, out)
    elif isinstance(value, list):
        for item in value:
            _strings(item, out)
    return out


def _page(*parts) -> str:
    return "\n".join(_strings(list(parts), []))


def _check(step: dict, page: str, name) -> None:
    flat = demo._squash(page).casefold()
    for line in step["shows"]:
        assert demo._squash(line).casefold() in flat, f"step {name}: the React page is not sent “{line}”"
    for said in re.findall(r"\d+", step["say"]):
        assert re.search(rf"(?<!\d){said}(?!\d)", page), f"step {name}: the number {said} is said but is not on the React page"


def _monday(client) -> dict:
    page = client.get("/api/monday").json()
    return {"greeting": page["greeting"], "today": page["today"], "week": page["weeks"][-1]}


def _add(client, name: str, words: str) -> dict:
    """Daniel adds the week's data package on Today: the next week is offered first, and he presses the button."""
    before = _monday(client)
    assert before["today"]["package"]["words"] == words and before["today"]["package"]["name"] == name
    said = client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE)
    assert said.status_code == 200, said.text
    return said.json()["said"]


def _company(client, name: str) -> str:
    return next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == name)


def test_the_whole_script_plays_on_the_react_pages(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")  # the presenting computer's sign-in screen offers Daniel Reyes only
    steps = demo._steps()
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.get("/api/session").json()["sign_in"]["people"] == [{"id": "daniel", "name": "Daniel Reyes", "role": "Account leader"}]
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    assert client.get("/api/session").json()["pages"][0] == {"name": "Today", "slug": "today", "not_yet": None}
    assert _monday(client)["today"]["start_again"] is None  # nothing was added yet

    # 1. Week 1: the week's data package
    said = _add(client, demo.WEEK1, demo.WORDS[0])
    _check(steps[1], _page(said, _monday(client)), 1)

    # 2. Hart & Voss Logistics, Write back with the words the script gives
    hv = _company(client, "Hart & Voss Logistics")
    page = client.get(f"/api/accounts/{hv}").json()
    assert page["next"]["step"] == "Resolve the open conflict check before the next meeting."
    assert "It was opened on June 25, 2026 and was still open on November 16, 2026." in page["next"]["why"]
    typed = re.search(r"Type: `(.+?)`", steps[2]["do"]).group(1)
    form = page["write"]["form"]
    written = client.post(f"/api/accounts/{hv}/notes", json={"text": typed, "day": form["day"], "outcome": form["outcomes"][0], "review": page["review"]}, headers=FROM_THE_PAGE).json()
    # the step is the company as he opens it, then what the page says after the note
    _check(steps[2], _page(page, written, client.get(f"/api/accounts/{hv}").json()), 2)
    # a note written back is no add: Today still says what Week 1 did to the review date (final check, November 28)
    assert "from November 11 to November 16" in _monday(client)["today"]["moved"]

    # 3. Week 2
    said = _add(client, demo.WEEK2, demo.WORDS[1])
    monday = _monday(client)
    _check(steps[3], _page(said, monday), 3)
    assert said["after"].endswith("because of the records added.") and said["hint"] == "On a company with new records, Ask answers again from them."
    act = next(section for section in monday["week"]["sections"] if section["kind"] == "act")
    assert [next(item["name"] for item in monday["week"]["companies"] if item["id"] == company) for company in act["ids"]] == ["South Line Bank", "ABC Corp"]

    # 4. South Line Bank: the saved answer, with no call
    slb = _company(client, "South Line Bank")
    conn = connect(book.current_db())
    try:
        last = reviews(conn)[-1]
        # the answer that comes with the tool, with no stand-in and no call: a change to South Line Bank's record or
        # to the question would otherwise pass here and fail only in front of the room (found November 26, 2026)
        shipped = ask.ask(conn, slb, last, demo.QUESTION)
        saved = ask.ask(conn, slb, last, demo.QUESTION, allow_live=True, sender=demo._stand_in)
    finally:
        conn.close()
    assert shipped["status"] == "answered", shipped
    assert last == "2026-11-23" and saved["status"] == "answered"
    page = client.get(f"/api/accounts/{slb}").json()
    box = client.get(f"/api/accounts/{slb}/ask").json()
    assert box["offered"][0] == demo.QUESTION and "Ask AI" in [action["label"] for action in page["actions"]]
    answer = client.post(f"/api/accounts/{slb}/ask", json={"question": demo.QUESTION, "review": page["review"], "live": False}, headers=FROM_THE_PAGE).json()
    assert answer["status"] == "answered"
    _check(steps[4], _page(page, box, answer), 4)
    assert "November 19, 2026" in _page(answer["cited"]) and any("Proposal record" in item["summary"] or "Proposal" in item["line"] for item in answer["cited"])

    # 5. Week 3
    said = _add(client, demo.WEEK3, demo.WORDS[2])
    monday = _monday(client)
    _check(steps[5], _page(said, monday), 5)
    act = next(section for section in monday["week"]["sections"] if section["kind"] == "act")
    assert next(item["name"] for item in monday["week"]["companies"] if item["id"] == act["ids"][0]) == "ABC Corp"  # the verbal yes comes first now

    # 6. ABC Corp: Prepare the call, the sheet the page shows and downloads
    abc = _company(client, "ABC Corp")
    page = client.get(f"/api/accounts/{abc}").json()
    sheet = demo._plain(client.get(f"/api/accounts/{abc}/call-sheet?review={page['review']}").text)
    # the page, its folded Background and proof (the decision makers are counted there), and the sheet
    proof = client.get(f"/api/accounts/{abc}/proof?review={page['review']}").json()
    assert proof["people"]["deciders_title"] == "Decision makers (7)"
    _check(steps[6], _page(page, proof) + "\n" + sheet, 6)

    # the partner question, after Week 3: Daniel's own companies, and the box behind Proposal · 3
    asked = demo._parts(demo.SCRIPT.read_text(encoding="utf-8").split("## If they ask: is the money working?", 1)[1].split("## After the demo", 1)[0])
    partners = client.get("/api/partners").json()
    box = next(item for item in partners["stage_boxes"] if item["button"] == "Proposal · 3")
    _check(asked, _page(partners, box), "the partner question")
    assert len(partners["programs"]["rows"]) == 12

    # another week, twice
    more = demo._more_days()
    said = _add(client, demo.WEEK4, demo.WORDS[3])
    _check(more["Week 4"], _page(said, _monday(client)), "Week 4")
    said = _add(client, demo.WEEK5, demo.WORDS[4])
    _check(more["Week 5"], _page(said, _monday(client)), "Week 5")
    conn = connect(book.current_db())
    try:
        assert reviews(conn)[-5:] == ["2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]
        assert next(row for row in pipeline_rows(conn, "2026-12-14") if row["account_name"] == "ABC Corp")["label"] == "Signed"
    finally:
        conn.close()
    monday = _monday(client)
    assert monday["today"]["package"] is None and monday["today"]["all_added"] == "Every data package is on the list."

    # after the demo: Start again puts everything back, the note included
    runs = open_data.list_runs()
    assert len(runs) == 6 and monday["today"]["start_again"]["text"].startswith("6 data sets were added to the list.")
    gone = client.post("/api/monday/start-again", headers=FROM_THE_PAGE).json()["went_back"]
    back = _page(gone)
    assert "All 6 data sets were taken off the list" in back and "The review date went back from December 14 to November 11, 2026." in back
    assert not open_data.list_runs() and book.current_db() == presenting_computer / "calder_abm.db"
    monday = _monday(client)
    assert monday["week"]["review"] == "2026-11-11" and monday["today"]["package"]["name"] == demo.WEEK1
