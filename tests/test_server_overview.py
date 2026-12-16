"""Overview through the service: where the whole practice stands, for management only. The numbers are the ones the
Streamlit Overview shows on each review date (the two pages are drawn from dashboard/views/overview.py), and the
counts add up to the companies on the list. No network."""

from __future__ import annotations

import html
import json
import warnings
from collections import Counter

from calder_abm.config_loader import load_all
from calder_abm.db import connect
from dashboard import access, book, ui
from dashboard.queries import marketing, pipeline_rows
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
REVIEWS = load_all()["scenario"]["review_dates"]
ASSOCIATION = "They do not show that a program caused a sale."


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _rows(review: str) -> list[dict]:
    conn = connect(book.current_db())
    try:
        return pipeline_rows(conn, review)
    finally:
        conn.close()


def _chart(element):
    """The rows a Streamlit chart was drawn from, as a pandas table."""
    from streamlit.dataframe_util import convert_arrow_bytes_to_pandas_df

    return convert_arrow_bytes_to_pandas_df(element.proto.datasets[0].data.data)


def test_anne_reads_the_overview_and_the_others_cannot(built):
    page = _signed_in("anne").get("/api/overview")
    assert page.status_code == 200
    data = page.json()
    assert data["title"] == "Overview" and data["review"] == "2026-11-11" and data["heading"] == "Where the practice stands on November 11, 2026"
    assert data["goal"] == "The practice launched on November 12, 2024. The goal is 12 signed engagements by May 12, 2026, at about $340,000 each, from a $1.2 million marketing budget. Sales cycles are about 11 months."
    assert [tile["label"] for tile in data["tiles"]] == ["Signed companies", "Act now", "Recorded fees on open pursuits", "Median pursuit, signed companies"]
    assert [tile["value"] for tile in data["tiles"]] == ["21", "9", "$11,960,000", "240 days"]
    # the one menu entry: Overview is Anne's first page, so she lands on it
    assert _signed_in("anne").get("/api/session").json()["pages"][0] == {"name": "Overview", "slug": "overview", "not_yet": None}
    # nothing that is not shown: no passcode, no rule code, the association sentence once
    assert not [user["passcode"] for user in access.users() if user["passcode"] in page.text]
    assert "Inferred (" not in page.text and "Known." not in page.text and "STG-" not in page.text
    assert page.text.count(ASSOCIATION) == 1 and data["programs"]["note"].startswith("These figures are associations.")
    for user_id in ("daniel", "hannah", "sam"):
        refused = _signed_in(user_id).get("/api/overview")
        assert refused.status_code == 403 and refused.json() == {"problem": "Overview is not one of your pages."}, user_id
    nobody = TestClient(service.create_app(), base_url=HOME).get("/api/overview")
    assert nobody.status_code == 401 and nobody.json() == {"problem": service.SIGN_IN_FIRST}
    # a review date that is not on the list opens the last one
    assert _signed_in("anne").get("/api/overview?review=2026-02-30").json()["review"] == "2026-11-11"


def test_every_number_is_the_one_the_dashboard_overview_shows_on_each_review_date(built, app_as):
    client = _signed_in("anne")
    at = app_as("anne")
    assert at.sidebar.radio[0].value == "Overview"
    for review in REVIEWS:
        at.sidebar.selectbox[0].set_value(review).run()
        assert not at.exception, [x.message for x in at.exception]
        data = client.get(f"/api/overview?review={review}").json()
        assert data["review"] == review
        assert at.main.subheader[0].value == data["heading"]
        captions = [html.unescape(caption.value) for caption in at.main.caption]
        then_now = data["then_now"]
        assert captions == [data["goal"], *([then_now["none"]] if then_now["none"] else []), data["leaders"]["note"], data["programs"]["note"]], review

        # the four numbers (three before any company signed): label, number and help line
        assert [(metric.label, metric.value, html.unescape(metric.help or "")) for metric in at.metric] == [(tile["label"], tile["value"], tile["help"]) for tile in data["tiles"]], review

        # the companies at each stage on each review date: the chart's rows, and the table under the bars
        stages, needs = at.get("arrow_vega_lite_chart")
        drawn = {(row["Review"], row["Stage"]): int(row["n"]) for _, row in _chart(stages).iterrows()}
        sent = {(bar["label"], part["label"]): part["n"] for bar in data["stages"]["bars"] for part in bar["parts"]}
        assert drawn == sent, review
        table = data["stages"]["table"]
        assert {(bar["label"], row["label"]): n for row in table["rows"] for bar, n in zip(data["stages"]["bars"], row["counts"], strict=True) if n} == sent

        # what each company needs now
        counted = _chart(needs)
        assert [(row["Attention"], int(row["Companies"])) for _, row in counted.iterrows()] == [(row["label"], row["n"]) for row in data["attention"]["rows"]], review

        # then and now: every earlier date that can be chosen, the first one first; the first review date has none
        assert [option["review"] for option in then_now["options"]] == [day for day in REVIEWS if day < review]
        chooser = next((box for box in at.main.selectbox if box.label == then_now["choose"]), None)
        if not then_now["options"]:
            assert review == REVIEWS[0] and then_now["none"] and not then_now["tables"] and not then_now["chosen"]
            assert chooser is None and not [frame for frame in at.dataframe if "Change" in frame.value.columns]
        else:
            assert not then_now["none"] and chooser.value == then_now["chosen"] == then_now["tables"][0]["earlier"]
            assert [option["label"] for option in then_now["options"]] == list(chooser.options)
            assert [option["review"] for option in then_now["options"]] == [table["earlier"] for table in then_now["tables"]]
        for table in then_now["tables"]:
            next(box for box in at.main.selectbox if box.label == then_now["choose"]).set_value(table["earlier"]).run()
            shown = next(frame.value for frame in at.dataframe if "Change" in frame.value.columns)
            assert list(shown.columns) == table["head"], (review, table["earlier"])
            assert [list(row) for row in shown.itertuples(index=False)] == [[row["label"], row["then"], row["now"], row["change"]] for row in table["rows"]], (review, table["earlier"])

        # the account leaders, and the programs with their verdicts
        leaders = next(frame.value for frame in at.dataframe if "Account leader" in frame.value.columns)
        assert list(leaders.columns) == data["leaders"]["head"]
        assert [list(row) for row in leaders.itertuples(index=False)] == [row["cells"] for row in data["leaders"]["rows"]], review
        programs = next(frame.value for frame in at.dataframe if list(frame.value.columns) == data["programs"]["head"])
        assert [list(row) for row in programs.itertuples(index=False)] == [[row["name"], row["budget"], row["verdict"]] for row in data["programs"]["rows"]], review

        # the summary in words: the sentences no other part of the page says, without their codes
        folded = [html.unescape(block.value) for expander in at.main.expander if expander.label == data["words"]["title"] for block in expander.markdown]
        assert [line.replace("&#36;", "$") for line in folded] == data["words"]["lines"] and data["words"]["lines"], review


def test_the_stage_counts_add_up_to_the_companies_on_each_review_date(built):
    client = _signed_in("anne")
    for review in REVIEWS:
        data = client.get(f"/api/overview?review={review}").json()
        rows = _rows(review)
        assert data["companies"] == len(rows) == 123
        now = Counter(row["stage"] for row in rows)
        # each date's bar: its parts add up to its total, which is the number of companies on that date
        for bar in data["stages"]["bars"]:
            on_that_day = len(_rows(bar["review"]))
            assert sum(part["n"] for part in bar["parts"]) == bar["total"] == on_that_day, bar["review"]
            assert bar["total_words"] == f"{on_that_day} companies" and bar["said"].endswith(f"{on_that_day} companies in all.")
            assert all(part["n"] > 0 and (part["inside"] in ("", str(part["n"]))) for part in bar["parts"])
            # a number in a bar reads at 4.5 to 1 on its colour (the accessibility test of November 28, 2026:
            # white on Discovery's blue was 3.7 to 1), in an ink Python names
            inks = dict(ui.STAGE_INKS)
            assert all(ui.contrast(inks[part["ink"]], part["colour"]) >= 4.5 for part in bar["parts"]), bar["review"]
        table = data["stages"]["table"]
        assert [sum(column) for column in zip(*[row["counts"] for row in table["rows"]], strict=True)] == table["total"]["counts"] == [bar["total"] for bar in data["stages"]["bars"]]
        # the bar of this review date holds the same counts as the companies on Pipeline
        mine = next(bar for bar in data["stages"]["bars"] if bar["review"] == review)
        assert {part["stage"]: part["n"] for part in mine["parts"]} == dict(now)
        # then and now: both columns add up to the companies on their dates; the change is the difference
        for table in data["then_now"]["tables"]:
            assert sum(row["now"] for row in table["rows"]) == len(rows) and sum(row["then"] for row in table["rows"]) == len(_rows(table["earlier"]))
            assert all(int(row["change"]) == row["now"] - row["then"] for row in table["rows"])
        # what each company needs now: every company once
        assert sum(row["n"] for row in data["attention"]["rows"]) == len(rows)
        assert {row["label"]: row["n"] for row in data["attention"]["rows"] if row["n"]} == dict(Counter(row["attention"] for row in rows))


def test_the_account_leaders_add_up_to_the_company_count(built):
    client = _signed_in("anne")
    for review in REVIEWS:
        data = client.get(f"/api/overview?review={review}").json()
        leaders = data["leaders"]
        head = leaders["head"]
        assert head == ["Account leader", "Companies", "Act now", "Tone cooling", "Open pursuits", "Signed"]
        column = {name: [row["cells"][head.index(name)] for row in leaders["rows"]] for name in head}
        assert column["Account leader"] == ["Daniel Reyes", "Maya Okafor", "Sofia Lindqvist", "Tom Becker", "No owner named"]
        assert column["Companies"] == [30, 30, 30, 30, 3] and sum(column["Companies"]) == data["companies"] == 123
        # each leader opens to their handover page on this date; no owner named opens nothing (the build specification, 4.4)
        assert [row["href"] for row in leaders["rows"]] == [f"/handover/{leader}?review={review}" for leader in ("daniel", "maya", "sofia", "tom")] + [None]
        assert data["date_label"] == "Review date"
        # the stage history's bars inside its table, of the largest count in it (P2)
        table = data["stages"]["table"]
        most = max(count for row in table["rows"] for count in row["counts"])
        assert all(row["heights"] == [round(100 * count / most) for count in row["counts"]] for row in table["rows"]), review
        tiles = {tile["key"]: tile["value"] for tile in data["tiles"]}
        assert str(sum(column["Signed"])) == tiles["signed"] and str(sum(column["Act now"])) == tiles["act_now"], review
        # each leader's companies are the ones Pipeline lists for that leader
        for row in leaders["rows"]:
            listed = client.get("/api/pipeline", params={"review": review, "owner": row["owner"]}).json()
            assert len(listed["rows"]) == row["cells"][1] and leaders["pipeline"], (review, row["owner"])


def test_the_programs_are_the_marketing_verdicts_once(built):
    data = _signed_in("anne").get("/api/overview").json()
    conn = connect(book.current_db())
    try:
        found = marketing(conn, data["review"])
    finally:
        conn.close()
    rows = data["programs"]["rows"]
    assert len(rows) == len(found) == 12 and {row["id"]: row["verdict"] for row in rows} == {item["program_id"]: item["verdict"] for item in found}
    budgets = [int(row["budget"].strip("$").replace(",", "")) for row in rows]
    assert budgets == sorted(budgets, reverse=True)
    assert data["programs"]["note"] == "These figures are associations. They do not show that a program caused a sale. The evidence behind each verdict is on the Marketing page."
    # the summary in words says no verdict again and no goal again: those are said once, above
    assert json.dumps(data["words"]).count(ASSOCIATION) == 0 and data["goal"] not in " ".join(data["words"]["lines"])


def test_look_b_each_number_is_a_figure_and_each_stage_label_and_verdict_has_its_key(built):
    """Look B (November 30): the four numbers as a figure with a short label, a key for each stage, for each attention
    label (the kind of Today's heading it stands under, where the label alone decides it) and for each verdict, and
    which way each count went. Every word and number sent before is still sent, and nothing new is counted."""
    client = _signed_in("anne")
    for review in REVIEWS:
        page = client.get(f"/api/overview?review={review}").json()
        assert page["figure"] == {"key": "companies", "n": page["companies"], "short": "companies"} and page["review_short"].endswith(review[:4])
        for tile in page["tiles"]:
            assert tile["figure"] and tile["value"].startswith(tile["figure"]) and tile["short"] and tile["kind"] == ("act" if tile["key"] == "act_now" else "")
        assert {tile["key"]: tile["short"] for tile in page["tiles"]}["signed"] == "signed"
        for bar in page["stages"]["bars"]:
            assert bar["review_short"] and all(part["stage_key"] and part["short"].lower() in part["label"].lower() for part in bar["parts"])
        assert all(row["stage_key"] and row["short"] for row in page["stages"]["table"]["rows"])
        for table in page["then_now"]["tables"]:
            for row in table["rows"]:
                assert row["stage_key"] and row["change_kind"] == ("up" if row["now"] > row["then"] else "down" if row["now"] < row["then"] else "same")
        assert [(row["label"], row["kind"]) for row in page["attention"]["rows"]] == [("Act now", "act"), ("Push", "push"), ("Find out", "find"), ("Nurture", "rest"), ("Reduce spend", "rest"), ("Won", "rest")]
        assert len(page["leaders"]["head_keys"]) == len(page["leaders"]["head"]) and page["leaders"]["head_keys"][0] == "leader" and page["leaders"]["head_keys"][-1] == "signed"
        assert dict(zip(page["leaders"]["head"], page["leaders"]["head_keys"]))["Act now"] == "act"
        assert all(row["verdict_kind"] in ("increase", "continue", "reduce", "stop", "insufficient") for row in page["programs"]["rows"])
