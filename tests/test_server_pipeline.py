"""Pipeline through the service: every company the person may open, most attention points first, the eight
columns, and the search and switches narrowing the lines in Python. The Streamlit page draws the same lines."""

from __future__ import annotations

import warnings

from dashboard import access
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
# The React page's ten columns (the build specification, decision 23 and section 4.4): what a company needs is said in
# Today's word ("Needs"), "Attention points" is "Points", and Days quiet and Fee are new. The Streamlit backup keeps its
# own eight columns and look until it is removed (rule 30), and every line carries the cells of both.
COLUMNS = ["Company", "Stage", "Needs", "Points", "Trend", "Confidence", "Tone", "Days quiet", "Fee", "Next step"]
BACKUP = ["Company", "Stage", "Attention points", "Trend", "Confidence", "Attention", "Tone", "Next step"]


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _lines(page: dict) -> list[dict]:
    return [row["cells"] for row in page["rows"]]


def test_the_pipeline_says_what_the_dashboard_says(built, app_as, pipeline_table):
    page = _signed_in("daniel").get("/api/pipeline").json()
    assert page["review"] == "2026-11-11" and page["title"] == "Your 30 companies on November 11, 2026"
    assert page["columns"] == COLUMNS and page["owner"] is None and page["files"] is None
    lines = _lines(page)
    assert len(lines) == 30 and page["shown"] == "30 shown, most attention points first." and not page["none"]
    points = [int(line["Points"]) for line in lines]
    assert points == sorted(points, reverse=True) and [line["Attention points"] for line in lines] == [line["Points"] for line in lines]
    first = lines[0]
    assert (first["Company"], first["Stage"], first["Needs"], first["Attention"]) == ("ABC Corp", "Proposal", "Act", "Act now")
    assert first["Next step"] == "Offer the General Counsel a walkthrough of the terms."
    # the stage bar counts every company once, in the stages' order
    assert sum(stage["n"] for stage in page["stages"]) == 30
    # the Streamlit page: the same lines, cell by cell, in the same order, in its own eight columns
    table = pipeline_table(app_as("daniel", page="Pipeline"))
    assert list(table.columns) == BACKUP
    assert [{name: str(value) for name, value in row.items()} for row in table.to_dict("records")] == [{name: line[name] for name in BACKUP} for line in lines]


def test_the_search_and_the_switches_narrow_the_lines_in_python(built):
    client = _signed_in("daniel")
    banks = client.get("/api/pipeline?q=BANK").json()
    names = [line["Company"] for line in _lines(banks)]
    assert len(names) >= 2 and all("bank" in name.lower() for name in names)
    assert banks["search"]["value"] == "BANK" and banks["shown"] == f"{len(names)} shown, most attention points first."
    # the title and the stage bar still count every company on the list
    assert banks["title"] == "Your 30 companies on November 11, 2026" and sum(stage["n"] for stage in banks["stages"]) == 30
    # the view Act (the build specification, 5.1 row 4); an older address's act_now=true is the same view
    act = client.get("/api/pipeline?view=act").json()
    assert [item["on"] for item in act["views"]] == [False, False, True] and _lines(act) and all(line["Needs"] == "Act" for line in _lines(act))
    assert _lines(client.get("/api/pipeline?act_now=true").json()) == _lines(act)
    needs = client.get("/api/pipeline?view=needs").json()
    assert len(_lines(needs)) == 9 and {line["Needs"] for line in _lines(needs)} == {"Act", "Verify", "Revive"}
    nothing = client.get("/api/pipeline?q=no such company").json()
    assert nothing["rows"] == [] and nothing["none"] == "No company matches this search." and not nothing["shown"]
    # an earlier date is that date's own list
    assert client.get("/api/pipeline?review=2025-11-11").json()["title"].endswith("on November 11, 2025")


def test_management_sees_every_company_and_may_choose_a_leader(built, app_as, pipeline_table):
    client = _signed_in("anne")
    page = client.get("/api/pipeline").json()
    assert page["columns"] == [*COLUMNS, "Account leader"] and page["title"].endswith("companies on November 11, 2026")
    assert page["owner"]["options"][0] == "Everyone" and page["owner"]["options"][-1] == "No owner named" and page["owner"]["chosen"] == "Everyone"
    backup = pipeline_table(app_as("anne", page="Pipeline"))
    assert list(backup.columns) == [*BACKUP, "Account leader"]
    assert [{name: line[name] for name in backup.columns} for line in _lines(page)] == [{name: str(value) for name, value in row.items()} for row in backup.to_dict("records")]
    daniel = client.get("/api/pipeline?owner=Daniel Reyes").json()
    assert daniel["owner"]["chosen"] == "Daniel Reyes" and {line["Account leader"] for line in _lines(daniel)} == {"Daniel Reyes"}
    assert len(_lines(daniel)) == 30
    # a name that is not offered is read as everyone
    assert client.get("/api/pipeline?owner=Somebody Else").json()["owner"]["chosen"] == "Everyone"


def test_the_views_the_new_columns_and_the_week_map_are_pythons(built):
    """The build specification, section 4.4 and decision 22: the views with their counts; Needs in Today's word, Points,
    Days quiet (the rules' own quiet clock; "closed" for a signed or lost company) and Fee (on file by the date); and
    the week map: a column for each stage from the first to the last that holds a company, a line for each of Today's
    headings, each company once, in the Pipeline's order, ringed when its stage is different from the date before."""
    from dashboard.views import monday

    client = _signed_in("daniel")
    page = client.get("/api/pipeline").json()
    # n and short: each view's count and its words apart (look B draws a figure with its word under it)
    assert page["views"] == [
        {"key": "all", "label": "All 30", "on": True, "n": 30, "short": "All"},
        {"key": "needs", "label": "Need you 9", "on": False, "n": 9, "short": "Need you"},
        {"key": "act", "label": "Act 1", "on": False, "n": 1, "short": "Act"},
    ]
    assert page["date_label"] == "Review date"
    lines = {row["cells"]["Company"]: row for row in page["rows"]}
    abc, drumlin, signed = lines["ABC Corp"], lines["Drumlin Foods"], lines["Brightspan Utilities"]
    assert (abc["kind"], abc["quiet"], abc["cells"]["Days quiet"], abc["cells"]["Fee"]) == ("act", False, "22 days", "$360,000")
    assert (drumlin["kind"], drumlin["quiet"], drumlin["cells"]["Needs"], drumlin["cells"]["Days quiet"]) == ("last_call", True, "Revive", "168 days")
    assert (signed["cells"]["Needs"], signed["cells"]["Days quiet"], signed["quiet"]) == ("Hold", "closed", False)
    assert all(row["cells"]["Fee"] == "Not on file" or row["cells"]["Fee"].startswith("$") for row in page["rows"])
    assert page["help"]["Points"] == "Written rules added up, to say who to look at first. Not a probability."
    assert page["help"]["Days quiet"].endswith("At 45 days or more, a pursuit that reached Qualified is Stalled.")
    # the week map
    found = page["map"]
    assert found["label"] == "Your 30 companies on November 11, 2026: where each stands, and what it needs this week." and found["total"] == "30 companies"
    assert [(column["label"], column["n"]) for column in found["columns"]] == [
        ("Aware", 5), ("Interested", 7), ("Qualified", 1), ("Discovery", 2), ("Proposal", 3), ("Verbal win", 0), ("Signed", 4), ("Stalled", 3), ("Closed lost", 5),
    ]
    assert found["columns"][0]["full"] == "Identified — aware" and found["legend"] == {"needs": "needs you this week", "rest": "can wait", "changed": "stage is different since May 12, 2026 (4)"}
    assert [line["word"] for line in found["rows"]] == ["1 to act", "5 to verify", "3 to revive", "21 to hold"]
    marks = [(line["kind"], cell["stage"], company) for line in found["rows"] for cell in line["cells"] for company in cell["companies"]]
    assert sorted(company["id"] for _kind, _stage, company in marks) == sorted(lines[name]["id"] for name in lines)
    assert all(monday.kind_of({"attention": lines[company["name"]]["cells"]["Attention"], "stage": stage}) == kind for kind, stage, company in marks)
    assert {company["name"] for _kind, _stage, company in marks if company["changed"]} == {"ABC Corp", "Nimblepath Software", "Hart & Voss Logistics", "Drumlin Foods"}
    assert all(cell["n"] == len(cell["companies"]) for line in found["rows"] for cell in line["cells"])
    # management's 123: a cell past 15 companies gives its count only; choosing a leader shows that leader's companies
    anne = _signed_in("anne")
    everyone = anne.get("/api/pipeline").json()
    crowded = [cell for line in everyone["map"]["rows"] for cell in line["cells"] if cell["n"] > 15]
    assert crowded and all(cell["companies"] is None for cell in crowded)
    assert sum(cell["n"] for line in everyone["map"]["rows"] for cell in line["cells"]) == 123 == sum(column["n"] for column in everyone["map"]["columns"])
    daniel = anne.get("/api/pipeline?owner=Daniel Reyes&view=needs").json()
    assert daniel["views"][1] == {"key": "needs", "label": "Need you 9", "on": True, "n": 9, "short": "Need you"} and len(daniel["rows"]) == 9
    assert daniel["map"]["label"].startswith("Daniel Reyes's 30 companies on November 11, 2026: ")
    # the backup names no view: its own eight columns, and no views or map
    from calder_abm.db import connect
    from dashboard import book
    from dashboard.views import pipeline

    conn = connect(book.current_db())
    try:
        backup = pipeline.table(conn, "2026-11-11", access.find("daniel"), {})
    finally:
        conn.close()
    assert backup["columns"] == BACKUP and "views" not in backup and "map" not in backup


def test_only_the_roles_with_the_page_open_it(built):
    assert _signed_in("hannah").get("/api/pipeline").status_code == 403
    assert _signed_in("sam").get("/api/pipeline").status_code == 403
    assert TestClient(service.create_app(), base_url=HOME).get("/api/pipeline").status_code == 401


def test_look_b_each_line_carries_its_keys_its_numbers_and_its_heartbeat(built):
    """Look B, "Command deck" (November 30): a line is drawn by keys and numbers Python sends, never by reading a cell.
    Each key says what its cell says: the need's kind and word, the stage's key, the trend's glyph, the confidence's
    bars, the attention points and the days quiet as numbers, the step in a few words, the stage it moved from (the
    companies the week map rings), and the heartbeat line Today draws for the same company. The cells stay as they
    were, and the order is still the rules' (most attention points first)."""
    from dashboard.views import pipeline

    client = _signed_in("daniel")
    page = client.get("/api/pipeline").json()
    today = {company["id"]: company for company in client.get("/api/monday").json()["weeks"][-1]["companies"]}
    ringed = {company["id"] for line in page["map"]["rows"] for cell in line["cells"] for company in cell["companies"] or [] if company["changed"]}
    assert page["figure"] == {"key": "companies", "n": 30, "short": "companies"} and page["review_short"] == "Nov 11, 2026"
    assert page["pulse_labels"]["from"] == "26 weeks" and page["pulse_labels"]["days"] == 182
    # each column's key in the order of its heading, and Today's words for the date's arrows and a line's Open
    assert page["column_keys"] == ["company", "stage", "need", "points", "trend", "confidence", "tone", "quiet", "fee", "step"] == [pipeline.COLUMN_KEYS[name] for name in page["columns"]]
    assert page["labels"] == {"before": "The review date before", "after": "The review date after", "open": "Open"}
    assert all(row["open_name"] == f"Open {row['cells']['Company']}" for row in page["rows"])
    assert [row["points"] for row in page["rows"]] == sorted((row["points"] for row in page["rows"]), reverse=True)
    for row in page["rows"]:
        cells, company = row["cells"], today[row["id"]]
        assert row["need"] == {"kind": row["kind"], "word": cells["Needs"]} and str(row["points"]) == cells["Points"]
        assert row["stage_key"] == company["stage_key"] != "" and cells["Stage"] == company["stage"]
        assert row["level"] == {"High": 3, "Medium": 2, "Low": 1, "Insufficient evidence": 0}.get(cells["Confidence"]) and row["icons"]["Confidence"] == ("" if row["level"] is None else f"confidence-{row['level']}")
        assert (row["trend_glyph"], row["trend_kind"]) == {"Progressing": ("▲", "up"), "Steady": ("▶", "flat"), "Slowing": ("▼", "down"), "Stalled": ("■", "stalled"), "Unclear": ("?", "unclear")}.get(cells["Trend"], ("", ""))
        # the days quiet as a number: the one the cell says, or None where the cell says "closed" or "No step yet"
        if row["quiet_days"] is None:
            assert cells["Days quiet"] in ("closed", "No step yet")
        else:
            assert cells["Days quiet"] == f"{row['quiet_days']} {'day' if row['quiet_days'] == 1 else 'days'}" and row["quiet_days"] == company["quiet"]
            assert row["quiet_label"] == ("day quiet" if row["quiet_days"] == 1 else "days quiet")
        # the move's stages as Today's (Pipeline adds them short and said: see the test of the change chip below)
        move = {key: row["move"][key] for key in ("from", "to", "from_short", "to_short")} if row["move"] else None
        assert (row["pulse"], row["pulse_name"], row["step_short"], move) == (company["pulse"], company["pulse_name"], company["step_short"], company["move"])
        assert (row["move"] is not None) == (row["id"] in ringed)
    for stage in page["stages"]:
        assert stage["stage_key"] and stage["short"] and stage["short"].lower() in stage["label"].lower()
    from dashboard.views import deck

    by_stage = {stage["stage"]: stage["stage_key"] for stage in page["stages"]}
    assert all(column["stage_key"] == deck.stage_key(column["stage"]) == by_stage.get(column["stage"], column["stage_key"]) != "" for column in page["map"]["columns"])
    for line in page["map"]["rows"]:
        assert line["n"] == sum(cell["n"] for cell in line["cells"]) and line["word"] == f"{line['n']} to {line['heading'].lower()}"
    # management's 123 lines carry the same; the Streamlit backup's answer (no view named) does not
    everyone = _signed_in("anne").get("/api/pipeline").json()
    assert everyone["figure"]["n"] == len(everyone["rows"]) == 123 and all("pulse" in row and row["stage_key"] for row in everyone["rows"])
    from calder_abm.db import connect
    from dashboard import book

    conn = connect(book.current_db())
    try:
        backup = pipeline.table(conn, page["review"], access.find("daniel"), {})
    finally:
        conn.close()
    assert "pulse" not in backup["rows"][0] and "figure" not in backup and backup["rows"][0]["points"] == page["rows"][0]["points"]


def test_a_stage_pressed_shows_that_stages_companies_and_pressed_again_every_stage(built):
    """Prithvi, December 1, 2026: "if I click a stage it needs to show the stage's ones". Python filters the lines by the
    stage's key, says how many are at that stage and how to show every stage again; a key that is no stage on this date
    filters nothing. The views and the strip still count every company."""
    client = _signed_in("daniel")
    every = client.get("/api/pipeline").json()
    assert every["stage_filter"] is None and not any(stage["on"] for stage in every["stages"])
    assert all(stage["press"] == f"Show the {stage['n']} {'company' if stage['n'] == 1 else 'companies'} at {stage['label']}" for stage in every["stages"])
    for stage in every["stages"]:
        page = client.get(f"/api/pipeline?stage={stage['stage_key']}").json()
        lines = _lines(page)
        assert len(lines) == stage["n"] and {line["Stage"] for line in lines} == {stage["label"]}
        assert [item["on"] for item in page["stages"]] == [item["stage_key"] == stage["stage_key"] for item in page["stages"]]
        noun = "company" if stage["n"] == 1 else "companies"
        assert page["stage_filter"] == {"words": f"{stage['n']} {noun} at {stage['label']}", "clear": "Show every stage", "key": stage["stage_key"]}
        # the views, the strip and the title still count the whole list
        assert [item["n"] for item in page["views"]] == [item["n"] for item in every["views"]] and page["stages"][0]["n"] == every["stages"][0]["n"]
        assert page["title"] == every["title"]
    # a stage and a view together; a view with nobody at that stage says so
    proposal_needs = _lines(client.get("/api/pipeline?stage=proposal&view=needs").json())
    assert proposal_needs and all(line["Stage"] == "Proposal" and line["Needs"] in {"Act", "Verify", "Revive"} for line in proposal_needs)
    lonely = client.get("/api/pipeline?stage=aware&view=act").json()
    assert lonely["rows"] == [] and lonely["none"] == "No company at Identified — aware in this view."
    # a key that is no stage: every company, nothing pressed
    odd = client.get("/api/pipeline?stage=nonsense").json()
    assert len(odd["rows"]) == 30 and odd["stage_filter"] is None


def test_a_change_of_stage_is_said_short_under_the_name_and_whole_for_a_screen_reader(built):
    """The chip under a company's name that says its stage changed ran over the Stage column ("Identified — interested →
    Discovery"); Python now sends the stages short, as the strip names them, and the whole sentence to be read out."""
    moved = [row for row in _signed_in("daniel").get("/api/pipeline").json()["rows"] if row["move"]]
    assert moved
    for row in moved:
        move = row["move"]
        assert " — " not in move["from_short"] + move["to_short"]
        assert move["said"].startswith("Stage changed since ") and move["said"].endswith(f": {move['from']} to {move['to']}")
