"""Phase 3 measures: counts and ratios, never a cause or a weighted forecast."""

from __future__ import annotations

from calder_abm.config_loader import load_all
from calder_abm.text import COPY

REVIEW = "2026-11-11"
EARLY = "2025-05-12"
OPEN = ("Qualified Lead", "Active Conversation", "Proposal / RFP", "Verbal Commitment", "Stalled")


def _rows(conn, review: str) -> list:
    return list(conn.execute("SELECT * FROM marketing_measures WHERE review_date = ?", (review,)))


def _one(conn, review: str, key: str, scope: str = "firm", window=None):
    return conn.execute(
        """
        SELECT * FROM marketing_measures
        WHERE review_date = ? AND scope = ? AND measure_key = ?
          AND ((? IS NULL AND window_days IS NULL) OR window_days = ?)
        """,
        (review, scope, key, window, window),
    ).fetchone()


def test_measures_cover_the_named_lines_and_both_windows(messy):
    rows = _rows(messy, REVIEW)
    assert rows
    found = {(row["scope"], row["window_days"], row["measure_key"]) for row in rows}
    for key in (
        "campaign_cost",
        "leads",
        "mqls",
        "sqls",
        "opportunities",
        "deals",
        "lead_to_opportunity",
        "opportunity_to_deal",
        "pipeline_value",
        "average_deal_size",
        "cycle_days",
        "cost_per_lead",
        "acquisition_cost",
        "fees_versus_budget",
    ):
        assert ("firm", None, key) in found
    for window in (30, 330):
        for key in ("leads", "mqls", "sqls", "deals"):
            assert ("firm", window, key) in found
    programs = messy.execute("SELECT program_id FROM programs").fetchall()
    for program in programs:
        assert (program["program_id"], None, "cost_per_lead") in found
        assert (program["program_id"], 30, "companies_touched") in found
        assert (program["program_id"], 330, "companies_touched") in found


def test_measures_do_not_claim_cause_or_a_forecast(messy, built):
    blob = "\n".join(f"{row['value_text']} {row['detail']}" for row in _rows(messy, REVIEW))
    assert "caused" not in blob.lower()
    assert "%" not in blob
    assert "weighted" not in blob.lower()
    assert "probability" not in blob.lower()
    assert "$100,000" not in blob
    assert "50 leads" not in blob
    pipeline = _one(messy, REVIEW, "pipeline_value")
    assert "not a forecast" in pipeline["detail"].lower()
    assert "not applied" in pipeline["detail"].lower()
    cost = _one(messy, REVIEW, "cost_per_lead")
    assert "does not show" in cost["detail"].lower()
    returned = _one(messy, REVIEW, "fees_versus_budget")
    assert "does not show that marketing produced" in returned["detail"].lower()
    html = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    for key in ("measures_not_cause", "measures_illustration", "measures_windows", "measures_unweighted"):
        assert COPY[key] in html
    assert "James's conference example" in COPY["measures_illustration"]
    assert "$2,000" in COPY["measures_illustration"]
    assert "not a target" in COPY["measures_illustration"]
    assert "weighted pipeline" not in html.lower()


def test_pipeline_value_is_the_unweighted_primary_fee(messy):
    expected = messy.execute(
        f"""
        SELECT COALESCE(SUM(o.fee), 0) AS total
        FROM account_assessments a
        JOIN opportunities o ON o.opportunity_id = a.primary_opportunity_id
        WHERE a.review_date = ? AND a.stage IN ({",".join("?" for _ in OPEN)}) AND o.fee > 0
        """,
        (REVIEW, *OPEN),
    ).fetchone()["total"]
    row = _one(messy, REVIEW, "pipeline_value")
    assert row["kind"] == "Known"
    assert row["value_num"] == expected
    assert expected > 0


def test_counts_match_the_stage_file_and_nest(messy):
    signed = messy.execute(
        "SELECT COUNT(*) AS n FROM account_assessments WHERE review_date = ? AND stage = 'Signed Agreement'",
        (REVIEW,),
    ).fetchone()["n"]
    deals = _one(messy, REVIEW, "deals")
    assert deals["value_num"] == signed
    assert deals["kind"] == "Known"
    budget = messy.execute("SELECT SUM(spend) AS n FROM programs").fetchone()["n"]
    assert _one(messy, REVIEW, "campaign_cost")["value_num"] == budget == 1_200_000
    leads = _one(messy, REVIEW, "leads")["value_num"]
    mqls = _one(messy, REVIEW, "mqls")["value_num"]
    sqls = _one(messy, REVIEW, "sqls")["value_num"]
    proposed = _one(messy, REVIEW, "opportunity_to_deal")
    assert leads >= mqls >= sqls >= proposed["value_num"]
    assert leads >= 5
    for window in (30, 330):
        assert _one(messy, REVIEW, "leads", window=window)["value_num"] <= leads
    assert _one(messy, REVIEW, "leads", window=30)["value_num"] <= _one(messy, REVIEW, "leads", window=330)["value_num"]


def test_ratios_use_the_minimum_and_the_real_arithmetic(messy):
    rules = load_all()["marketing_measures"]
    minimum = int(rules["min_for_ratio"])
    signed = messy.execute(
        "SELECT COUNT(*) AS n FROM account_assessments WHERE review_date = ? AND stage = 'Signed Agreement'",
        (EARLY,),
    ).fetchone()["n"]
    early = _one(messy, EARLY, "acquisition_cost")
    if signed < minimum:
        assert early["kind"] == "Unknown"
        assert rules["too_few_label"] in early["value_text"]
        assert early["value_num"] is None
    else:
        assert early["kind"] == "Inferred"
        assert early["value_num"] == round(1_200_000 / signed)
    latest = _one(messy, REVIEW, "acquisition_cost")
    latest_signed = _one(messy, REVIEW, "deals")["value_num"]
    if latest_signed >= minimum:
        assert latest["kind"] == "Inferred"
        assert latest["value_num"] == round(1_200_000 / latest_signed)
        assert "does not show" in latest["detail"].lower()
    fees = messy.execute(
        """
        SELECT o.fee FROM account_assessments a
        JOIN opportunities o ON o.account_id = a.account_id
        WHERE a.review_date = ? AND a.stage = 'Signed Agreement' AND o.fee > 0
        """,
        (REVIEW,),
    ).fetchall()
    average = _one(messy, REVIEW, "average_deal_size")
    if len(fees) >= minimum:
        assert average["value_num"] == round(sum(row["fee"] for row in fees) / len(fees))
        assert average["kind"] == "Inferred"


def test_a_thin_program_does_not_invent_a_cost_per_lead(messy):
    rules = load_all()["marketing_measures"]
    minimum = int(rules["min_for_ratio"])
    thin = [
        row for row in _rows(messy, REVIEW)
        if row["scope"] != "firm" and row["measure_key"] == "cost_per_lead" and row["kind"] == "Unknown"
    ]
    known = [
        row for row in _rows(messy, REVIEW)
        if row["scope"] != "firm" and row["measure_key"] == "cost_per_lead" and row["kind"] == "Inferred"
    ]
    assert thin or known
    for row in thin:
        assert rules["too_few_label"] in row["value_text"]
        assert row["value_num"] is None
    for row in known:
        assert row["value_num"] >= 0
        assert "does not show" in row["detail"].lower()
        assert minimum <= 5
