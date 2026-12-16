"""Fees, probable meetings, and the two numbers on the page."""

from __future__ import annotations

import html
import json


from calder_abm.text import COPY, stage_guide_line
from calder_abm.util import loads


def _assessment(conn, name: str, review: str):
    row = conn.execute(
        """
        SELECT s.stage, s.trend, s.priority_score, s.priority_band, s.priority_json
        FROM account_assessments s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = ? AND s.review_date = ?
        """,
        (name, review),
    ).fetchone()
    assert row is not None, (name, review)
    detail = loads(row["priority_json"])
    ids = {item["id"]: item["points"] for item in detail["components"]}
    return row, ids


def test_a_fee_counts_only_after_the_record_is_on_file(messy):
    ivenbrook, ivenbrook_points = _assessment(messy, "Ivenbrook Energy", "2025-05-12")
    abc, abc_points = _assessment(messy, "ABC Corp", "2025-05-12")
    assert ivenbrook["priority_score"] == 26
    assert abc["priority_score"] == 32
    assert "PRI-FEE-GOAL" not in ivenbrook_points
    assert "PRI-FEE-GOAL" not in abc_points
    assert ivenbrook_points["PRI-FEE-NONE"] == 0
    assert abc_points["PRI-FEE-NONE"] == 0

    later, later_points = _assessment(messy, "ABC Corp", "2026-11-11")
    assert later["priority_score"] == 88
    assert later_points["PRI-FEE-GOAL"] == 18
    assert later["priority_band"] == "Immediate attention"

    march, march_ids = _assessment(messy, "Lantern & Coe", "2025-05-12")
    september, september_ids = _assessment(messy, "Lantern & Coe", "2025-11-11")
    late_lantern, late_ids = _assessment(messy, "Lantern & Coe", "2026-11-11")
    march_text = " ".join(item["text"] for item in loads(march["priority_json"])["components"])
    september_text = " ".join(item["text"] for item in loads(september["priority_json"])["components"])
    late_text = " ".join(item["text"] for item in loads(late_lantern["priority_json"])["components"])
    assert march_ids.get("PRI-FEE-SMALL") == 8
    assert "PRI-FEE-GOAL" not in march_ids
    assert "$72,000" in march_text
    assert "$355,000" not in march_text
    # The follow-on fee is on the September 25, 2025 CRM row, so the November 2025 review already has it.
    assert september_ids.get("PRI-FEE-GOAL") == 18
    assert "$355,000" in september_text
    assert late_ids.get("PRI-FEE-GOAL") == 18
    assert late_lantern["priority_band"] == "Signed"


def test_no_fee_points_come_from_a_record_after_the_review_date(messy):
    bands = {"2025-05-12": 0, "2025-11-11": 0, "2026-05-12": 0, "2026-11-11": 0}
    for review in bands:
        for row in messy.execute(
            "SELECT priority_json FROM account_assessments WHERE review_date = ?",
            (review,),
        ):
            ids = {item["id"] for item in loads(row["priority_json"])["components"]}
            if "PRI-FEE-GOAL" in ids or "PRI-FEE-SMALL" in ids:
                bands[review] += 1
        leaked = messy.execute(
            """
            SELECT COUNT(*) AS n
            FROM account_assessments s
            WHERE s.review_date = ?
              AND s.priority_json LIKE '%PRI-FEE-GOAL%'
              AND NOT EXISTS (
                SELECT 1 FROM records r
                JOIN identity_matches m ON m.record_id = r.record_id
                WHERE m.account_id = s.account_id
                  AND m.confidence = 'confident'
                  AND r.record_type = 'opportunity'
                  AND substr(r.occurred_at, 1, 10) <= s.review_date
                  AND substr(r.received_at, 1, 10) <= s.review_date
                  AND CAST(json_extract(r.attributes_json, '$.fee') AS INTEGER) >= 250000
              )
            """,
            (review,),
        ).fetchone()["n"]
        assert leaked == 0
    assert bands["2026-11-11"] > 0


def test_a_probable_meeting_does_not_add_points(messy):
    row, ids = _assessment(messy, "Fenwick Goods", "2026-11-11")
    assert "PRI-LONG" not in ids
    assert "PRI-RECENT" not in ids
    assert ids["PRI-RISK-PROBABLE"] == -12
    assert row["priority_score"] == 34
    assert row["stage"] == "Interested"


def test_a_later_opportunity_is_left_off_the_earlier_page(built, app_as):
    at = app_as("anne")
    at.sidebar.selectbox[0].set_value("2025-05-12").run()
    at.radio[0].set_value("Account").run()
    company = next(box for box in at.selectbox if "Ivenbrook Energy" in list(box.options))
    company.set_value("Ivenbrook Energy").run()
    body = html.unescape("\n".join(row.value for row in list(at.markdown) + list(at.info)))
    assert "<b>26</b><span>attention points" in body
    assert "No fee is on the file." in body
    assert "$340,000" not in body
    assert "No opportunity on the file." in body


def test_the_band_name_describes_attention(messy):
    hart, _ids = _assessment(messy, "Hart & Voss Logistics", "2026-11-11")
    assert hart["trend"] == "Slowing"
    assert hart["priority_score"] == 64
    assert hart["priority_band"] == "Worth attention"
    names = {
        row["priority_band"]
        for row in messy.execute("SELECT DISTINCT priority_band FROM account_assessments")
    }
    assert "Actively progressing" not in names
    assert "Worth attention" in names


def test_stage_guide_and_attention_points_are_separate(built, messy, app_as):
    assert stage_guide_line("Proposal / RFP") == "Stage guide: 60 (Proposal)."
    assert stage_guide_line("Aware") == "Stage guide: no number for this stage."
    assert "%" not in stage_guide_line("Proposal / RFP")
    page = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    assert "Stage guide: 60 (Proposal)." in page
    assert 'class="guide"' in page
    assert "Attention points:" in page
    assert "Actively progressing" not in page
    assert "Worth attention" in page
    assert COPY["stage_guide"] in page
    assert COPY["priority_score"] in page
    assert "60%" not in page
    data = page.split("const DATA = ", 1)[1].split(";</script>", 1)[0]
    payload = json.loads(data)
    abc = next(
        row for row in payload["by_review"]["2026-11-11"]["rows"] if row["name"] == "ABC Corp"
    )
    assert abc["stage_guide"] == 60
    assert abc["stage_guide_line"] == "Stage guide: 60 (Proposal)."
    assert abc["score"] == 88
    guide_at = page.index('class="guide"')
    points_at = page.index("Attention points:")
    assert guide_at < points_at

    # The dashboard (the one product) leaves the stage guide out on purpose (approved November 9, 2026);
    # the exported partner page above still carries it. The attention points stay, and say what they are once.
    at = app_as("anne")
    at.radio[0].set_value("Account").run()
    markdowns = [html.unescape(row.value) for row in at.markdown]
    captions = [html.unescape(row.value) for row in at.caption]
    body = "\n".join(markdowns + captions)
    assert "Stage guide" not in body
    assert COPY["stage_guide"] not in body
    assert "<b>88</b><span>attention points · Immediate attention" in body
    assert "Why this priority" in body
    sidebar = "\n".join(html.unescape(row.value) for row in at.sidebar.caption)
    assert "the one forecast, on a company's page, says so" in sidebar and "not a probability" in sidebar
    assert "60%" not in body
    assert "Actively progressing" not in body
