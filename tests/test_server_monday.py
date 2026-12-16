"""Today through the service: the week's data package, what is said after it was added, the day-by-day card,
a file of one's own, and Start again. Each test starts from the demonstration alone, as the presenting computer does
(the presenting_computer fixture in conftest.py). No network: the test client talks to the service in this process."""

from __future__ import annotations

import warnings

import pytest

from dashboard import access, book
from dashboard.views import today
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
WEEK_1 = "2026-11-16 Week 1.xlsx"


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")  # the setting on file: the sign-in screen offers Daniel Reyes
    client = TestClient(service.create_app(), base_url=HOME)
    signed = client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE)
    assert signed.status_code == 200
    return client


def test_the_weeks_data_package_is_one_press_and_the_page_says_what_it_held(daniel):
    page = daniel.get("/api/monday").json()
    # busy: the pressed button's words while the list is built (the build specification, section 4.2)
    # short: the button in a few words (the owner's asks of November 28)
    assert page["today"]["package"] == {"label": "This week's data package", "name": WEEK_1, "words": "Week 1, November 16, 2026", "button": "Add the data package", "busy": "Adding to the list…", "short": "Add Week 1"}
    assert page["today"]["start_again"] is None and page["today"]["moved"] == "" and page["weeks"][-1]["review"] == "2026-11-11"
    # the dates before the demonstration's last one are folded behind "Earlier"
    assert [week["older"] for week in page["weeks"]] == [True, True, True, False]

    said = daniel.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).json()["said"]
    assert f"{said['label']} {said['after']}" == (
        "2026-11-16 Week 1.xlsx was added: 3 tables read, 5 rows used. "
        "Review date moved from November 11 to November 16, 2026 because of the records added."
    )
    assert said["hint"] == today.ASK_AGAIN  # its own field: the old pages say it after the sentence
    assert said["lines_title"] == "What was read, line by line" and said["lines"]

    page = daniel.get("/api/monday").json()
    week = page["weeks"][-1]
    # what is different on Today, for the page to mark until his next action (the build specification, decision 32):
    # Push is a new heading, Verify had 5, and the two companies whose row says something else
    ids = {company["name"]: company["id"] for company in week["companies"]}
    marks = said["marks"]
    assert {key: value for key, value in marks.items() if key != "companies"} == {"briefing": True, "package": True, "groups": {"push": "new", "find": "was 5"}, "changed": True, "day": True}
    assert marks["companies"] == [ids["Nimblepath Software"], ids["Hart & Voss Logistics"]]
    assert week["review"] == "2026-11-16" and week["sentence"] == "Your briefing as of November 16, 2026. 30 companies are yours. 9 need you this week."
    assert [group["word"] for group in week["strip"]["groups"]][:4] == ["1 to act", "1 to push", "4 to verify", "3 to revive"]
    day = week["days"]["days"][0]
    assert f"{day['head']} · {day['count']}" == "Today, November 16, 2026 · 5 records about 4 companies" and day["open"]
    lines = [f"{record['company']} · {record['said']}" for record in day["records"]]
    assert "Nimblepath Software · A discovery meeting was held on November 12, 2026." in lines
    assert "ABC Corp · A message from the client arrived, from Elena Voss, CFO. It is dated November 13, 2026." in lines
    assert all(record["source"].startswith(("crm_", "notes", "client_replies")) and record["fields"] for record in day["records"])
    assert [f"{item['name']} {item['text']}" for item in week["changed"]["items"]][1] == "Hart & Voss Logistics went quiet: it was Discovery and is now Stalled."
    assert week["where"].startswith("Where this comes from. Since November 11, 2026 the tool read 3 new records about your companies")
    # less text on the page (asked on November 19, 2026): the same lines folded under their title, the tone line
    # with them, and the days before the newest one under one line
    assert week["proof"]["title"] == "Where this comes from" and week["proof"]["lines"][0].startswith("Since November 11, 2026 the tool read 3 new records")
    assert week["proof"]["lines"][1:] == [week["changed"]["cooling"]] and week["proof"]["lines"][1].endswith("That is a reading of the words, not evidence.")
    assert week["days"]["earlier"] == f"{len(week['days']['days']) - 1} earlier days" and [day["open"] for day in week["days"]["days"]][0] is True
    # the next week is offered next; the one on the list cannot be added twice
    assert page["today"]["package"]["words"] == "Week 2, November 23, 2026"
    assert page["today"]["moved"] == "Review date moved from November 11 to November 16, 2026 because of the records added."
    twice = daniel.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE)
    assert twice.status_code == 409 and twice.json()["problem"].startswith("That data package is already on the list")


def test_start_again_takes_everything_added_off_and_says_what_went_back(daniel):
    daniel.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE)
    words = daniel.get("/api/monday").json()["today"]["start_again"]
    assert words["text"].startswith("1 data set was added to the list.") and (words["button"], words["yes"], words["no"]) == (today.TAKE_ALL, today.YES, today.NO)
    gone = daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json()["went_back"]
    assert gone["title"] == "What went back"
    assert gone["text"].startswith(f"'{WEEK_1}' was taken off the list, and the list was built again from what is left. The review date went back from November 16 to November 11, 2026.")
    assert {item["name"] for item in gone["items"]} >= {"Hart & Voss Logistics", "Nimblepath Software"}
    page = daniel.get("/api/monday").json()
    assert page["weeks"][-1]["review"] == "2026-11-11" and page["today"]["start_again"] is None and page["today"]["package"]["name"] == WEEK_1
    assert daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json() == {"went_back": None}


def test_a_file_of_ones_own_goes_through_the_same_intake(daniel):
    from calder_abm.paths import PROJECT

    data = (PROJECT / "Data packages" / WEEK_1).read_bytes()
    said = daniel.post("/api/monday/files", files=[("files", (WEEK_1, data, "application/octet-stream"))], headers=FROM_THE_PAGE).json()["said"]
    assert said["after"].startswith("was added: 3 tables read, 5 rows used. Review date moved from November 11 to November 16, 2026")
    # a file of his own marks the same news as the package would, and the tray's package is not news
    assert said["marks"]["package"] is False and said["marks"]["groups"] == {"push": "new", "find": "was 5"} and len(said["marks"]["companies"]) == 2
    # the package with the same name is then on the list, so it is no longer offered
    assert daniel.get("/api/monday").json()["today"]["package"]["name"] != WEEK_1
    for name in ("notes.txt", "list.pdf", ""):
        refused = daniel.post("/api/monday/files", files=[("files", (name, b"x", "text/plain"))], headers=FROM_THE_PAGE)
        assert refused.status_code in (400, 422) and "problem" in refused.json(), name
    assert daniel.post("/api/monday/files", files=[("files", ("a.csv", b"x", "text/csv"))]).json() == {"problem": service.NOT_FROM_THE_PAGE}


def test_only_a_person_whose_role_adds_files_can_add_or_start_again(presenting_computer):
    client = TestClient(service.create_app(), base_url=HOME)
    client.post("/api/session", json={"person": "anne", "passcode": access.find("anne")["passcode"]}, headers=FROM_THE_PAGE)
    for address, body in (("/api/monday/package", {"name": WEEK_1}), ("/api/monday/start-again", None)):
        refused = client.post(address, json=body, headers=FROM_THE_PAGE)
        assert refused.status_code == 403 and refused.json() == {"problem": "Today is not one of your pages."}
    signed_out = TestClient(service.create_app(), base_url=HOME)
    assert signed_out.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).status_code == 401


def test_what_went_back_names_only_the_leaders_own_companies(daniel):
    """After five weeks, Start again changes companies of every leader; Daniel is told about his own by name and
    about the others only as a count (RULES.md rules 13 and 27). Found by the security test of November 26, 2026."""
    from calder_abm.db import connect
    from calder_abm.paths import PROJECT
    from dashboard import access
    from dashboard.queries import pipeline_rows

    packages = sorted(path.name for path in (PROJECT / "Data packages").glob("*.xlsx"))
    assert len(packages) == 5
    for name in packages:
        assert "said" in daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).json(), name
    conn = connect(book.current_db())
    try:
        last = conn.execute("SELECT MAX(review_date) FROM account_assessments").fetchone()[0]
        everyone = pipeline_rows(conn, last)
    finally:
        conn.close()
    mine = {row["account_name"] for row in access.visible(access.find("daniel"), everyone)}
    gone = daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json()["went_back"]
    named = {item["name"] for item in gone["items"]}
    assert named and named <= mine, named - mine
    assert "Ivenbrook Energy" not in gone["text"] + gone["left"] and "Ivenbrook Energy" not in named
    assert " companies on the firm's list are different now; " in gone["text"] and gone["text"].endswith(" of them are yours:")


def test_one_company_of_the_leaders_own_is_said_in_good_english():
    """With one company of the leader's own different and none of another leader's, the sentence read "1 of your
    company is different now:" (seen in the test merge of November 26, 2026 and left; fixed when the branches were
    joined on November 27)."""
    from dashboard.views import today

    one = {"name": "ABC Corp", "owner": "Daniel Reyes", "was": "Signed", "now": "Proposal", "step_was": "a", "step_now": "b"}
    gone = {"what": "'Week 1' was", "last_was": "2026-11-16", "last_now": "2026-11-11", "gone": [], "gone_rows": [], "changed": [one]}
    said = today.went_back(gone, access.find("daniel"))
    assert said["text"].endswith(" 1 of your companies is different now:") and [item["name"] for item in said["items"]] == ["ABC Corp"]
    two = today.went_back({**gone, "changed": [one, {**one, "name": "South Line Bank"}]}, access.find("daniel"))
    assert two["text"].endswith(" 2 of your companies are different now:")


def test_a_week_left_half_added_is_offered_again_and_start_again_clears_it(daniel):
    """An add stopped part-way (the program stopped, the disk was full) leaves a folder with the package but no list.
    That week is still offered, so the demo's next step is not skipped, and Start again removes the leftover.
    Found by the single-point-of-failure test of November 26, 2026 (a half-added Week 3 made the page offer Week 4)."""
    from calder_abm.paths import PROJECT
    from dashboard import open_data

    leftover = open_data.runs_root() / "20261126T201637Z"
    (leftover / "inbox").mkdir(parents=True)
    (leftover / "inbox" / WEEK_1).write_bytes((PROJECT / "Data packages" / WEEK_1).read_bytes())
    (leftover / "label.txt").write_text(WEEK_1, encoding="utf-8")
    assert daniel.get("/api/monday").json()["today"]["package"]["name"] == WEEK_1
    assert daniel.post("/api/monday/start-again", headers=FROM_THE_PAGE).json() == {"went_back": None}
    assert not leftover.exists()
    said = daniel.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).json()["said"]
    assert said["after"].startswith("was added: 3 tables read, 5 rows used.")
    assert daniel.get("/api/monday").json()["today"]["package"]["name"] == "2026-11-23 Week 2.xlsx"


def test_no_two_lines_of_a_day_read_word_for_word_alike(daniel):
    """Week 3 holds two records of ABC Corp's verbal yes (a deal update and Daniel's note). Each keeps the rules'
    sentence, which the demo quotes, and says which kind of record it is, so the line the presenter points at is not
    shown twice (found November 26, 2026)."""
    for name in ("2026-11-16 Week 1.xlsx", "2026-11-23 Week 2.xlsx", "2026-11-30 Week 3.xlsx"):
        assert "said" in daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).json(), name
    for day in daniel.get("/api/monday").json()["weeks"][-1]["days"]["days"]:
        lines = [f"{record['company']} · {record['said']}" for record in day["records"]]
        assert len(lines) == len(set(lines)), lines
    first = [f"{record['company']} · {record['said']}" for record in daniel.get("/api/monday").json()["weeks"][-1]["days"]["days"][0]["records"]]
    assert sum(line.startswith("ABC Corp · A verbal yes was recorded on November 27, 2026. From ") for line in first) == 2


def test_a_row_says_when_its_step_was_chosen_and_the_persons_own_newest_note(daniel, monkeypatch):
    """The build specification, section 4.2: after Week 1 the review dates are a week apart, so a step first chosen on
    the new date is "New step this week"; and a row says "Your note of November 16" for the newest note the person
    wrote here on the company, on or before the date shown, and nothing on a date before it."""
    assert daniel.post("/api/monday/package", json={"name": WEEK_1}, headers=FROM_THE_PAGE).status_code == 200
    weeks = daniel.get("/api/monday").json()["weeks"]
    assert [week["review"] for week in weeks][-2:] == ["2026-11-11", "2026-11-16"]
    since = {company["since"] for company in weeks[-1]["companies"]}
    assert "On this step since November 11" in since or any(text.startswith("On this step since") for text in since)
    assert since <= {"New step this week", *[text for text in since if text.startswith("On this step since ")]}
    hv = next(item["id"] for item in daniel.get("/api/accounts").json()["companies"] if item["name"] == "Hart & Voss Logistics")
    saved = daniel.post(f"/api/accounts/{hv}/notes", json={"text": "Called the risk partner about the conflict check.", "day": "2026-11-16", "outcome": "", "review": "2026-11-16"}, headers=FROM_THE_PAGE)
    assert saved.status_code == 200, saved.json()
    weeks = daniel.get("/api/monday").json()["weeks"]
    rows = {company["name"]: company for company in weeks[-1]["companies"]}
    assert rows["Hart & Voss Logistics"]["noted"] == "Your note of November 16"
    assert not [name for name, company in rows.items() if company["noted"] and name != "Hart & Voss Logistics"]
    assert not [company for week in weeks[:-1] for company in week["companies"] if company["noted"]]
    # another leader's Today never says Daniel's note
    from fastapi.testclient import TestClient as Client

    monkeypatch.setenv("CALDER_SIGN_IN", "all")
    maya = Client(service.create_app(), base_url=HOME)
    assert maya.post("/api/session", json={"person": "maya", "passcode": access.find("maya")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    assert not [company for week in maya.get("/api/monday").json()["weeks"] for company in week["companies"] if company["noted"]]


def test_after_week_3_abc_corp_is_said_in_a_few_words_from_the_same_facts(daniel):
    """The lead's example of November 28: after Week 3, ABC Corp's one reason line is "Verbal yes · Nov 27, 2026 · no
    warning since" (the facts of its long reason), its person is Elena Voss, CFO (EV), and its stage strip has Verbal
    win now. On Today it moved from Proposal to Verbal win, and the day's records come as short items with a kind."""
    for name in (WEEK_1, "2026-11-23 Week 2.xlsx", "2026-11-30 Week 3.xlsx"):
        assert daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200
    abc = next(item["id"] for item in daniel.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    page = daniel.get(f"/api/accounts/{abc}").json()
    assert page["review"] == "2026-11-30" and page["next"]["reason_short"] == "Verbal yes · Nov 27, 2026 · no warning since"
    assert "The verbal yes was on November 27, 2026, and no warning has been recorded since." in page["next"]["why"]
    assert (page["next"]["step_short"], page["next"]["role"], page["next"]["initials"]) == ("Get the signature", "CFO", "EV")
    assert [item["state"] for item in page["stage_strip"] if item["short"] == "Verbal win"] == ["now"]
    week = daniel.get("/api/monday").json()["weeks"][-1]
    row = next(company for company in week["companies"] if company["name"] == "ABC Corp")
    assert row["move"] == {"from": "Proposal", "to": "Verbal win", "from_short": "Proposal", "to_short": "Verbal win"} and row["step_short"] == "Get the signature"
    assert week["review_short"] == "Nov 30, 2026" and week["numbers"][1] == {"key": "changed", "n": 2, "short": "changed", "info": "Changed since November 23, 2026. Stage is different now."}
    # look B (November 30): the figure of the newest day with its line under it, the strip's counts with their word,
    # and ABC Corp's heartbeat line: 3 days quiet, the verbal yes of November 27 its nearest real step
    assert (week["days"]["days"][0]["n"], week["days"]["days"][0]["short"], week["days"]["days"][0]["sub"]) == (6, "new records", "Nov 30 · 3 companies")
    assert [(group["n"], group["heading"]) for group in week["strip"]["groups"]] == [(2, "Act"), (1, "Push"), (4, "Verify"), (2, "Revive"), (21, "Hold")]
    assert (row["quiet"], row["quiet_label"], row["pulse"][0]) == (3, "days quiet", [3, 2, True]) and row["pulse_name"].startswith("The last 26 weeks: ")
    assert [chip["part"] for chip in row["chips"]] == ["stage", "trend", "confidence", "need"] and row["chips"][2]["level"] == 3 and row["chips"][3]["kind"] == "act"
    revive = [company for company in week["companies"] if company["kind"] == "last_call"]
    assert revive and all(company["pulse"] == [] and company["pulse_name"] == "The last 26 weeks: no record." and company["quiet"] > 182 for company in revive)
    newest = week["days"]["days"][0]
    assert newest["day"] == "2026-11-30" and newest["n"] == 6 and newest["short"] == "new records" and newest["day_short"] == "Nov 30"
    said = [(record["company"], record["date_short"], record["kind"], record["short"]) for record in newest["records"]]
    assert ("ABC Corp", "Nov 27", "verbal_yes", "Verbal yes") in said and {kind for _company, _day, kind, _short in said} >= {"verbal_yes", "message"}
    # the dot on the cubes: the companies whose need changed since the review date before, with its words
    moved = week["strip"]["moved"]
    kinds = {company["id"]: company["kind"] for company in week["companies"]}
    before = {company["id"]: company["kind"] for company in daniel.get("/api/monday").json()["weeks"][-2]["companies"]}
    assert moved == [company_id for company_id in kinds if company_id in before and before[company_id] != kinds[company_id]] and moved
    assert daniel.get("/api/monday").json()["labels"]["moved"] == "Changed since the review date before"
