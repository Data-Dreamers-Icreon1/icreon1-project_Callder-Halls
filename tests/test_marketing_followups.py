"""The five follow-ups from the independent review of the marketing measures."""

from __future__ import annotations

REVIEW = "2026-11-11"
EARLY = "2025-05-12"
MONTH_12 = "2025-11-11"


def _one(conn, review: str, key: str, scope: str = "firm", window=None):
    return conn.execute(
        """
        SELECT * FROM marketing_measures
        WHERE review_date = ? AND scope = ? AND measure_key = ?
          AND ((? IS NULL AND window_days IS NULL) OR window_days = ?)
        """,
        (review, scope, key, window, window),
    ).fetchone()


def test_signed_wording_is_the_stage_not_the_day_they_signed(messy):
    deals = _one(messy, REVIEW, "deals")
    ratio = _one(messy, REVIEW, "opportunity_to_deal")
    assert "were at Signed on" in deals["value_text"]
    assert "were Signed on" not in deals["value_text"]
    assert "does not mean each company signed on this date" in deals["detail"]
    assert "were at Signed on this date" in ratio["value_text"]
    assert "were Signed on" not in ratio["value_text"]


def test_budget_ratios_name_the_two_year_budget(messy):
    for review in (EARLY, MONTH_12, REVIEW):
        for key in ("cost_per_lead", "acquisition_cost", "fees_versus_budget"):
            row = _one(messy, review, key)
            text = f"{row['value_text']} {row['detail']}".lower()
            assert "two-year" in text, (review, key)
            assert "marketing return" not in text
    shown = _one(messy, MONTH_12, "acquisition_cost")
    assert shown["kind"] == "Inferred"
    assert "not spend by this date" in shown["detail"]
    fees = _one(messy, REVIEW, "fees_versus_budget")
    assert fees["label"] == "Recorded fees and the marketing budget"
    assert "does not show that marketing produced" in fees["detail"].lower()


def test_primary_average_leaves_out_the_smaller_fee(messy):
    overall = _one(messy, REVIEW, "average_deal_size")
    primary = _one(messy, REVIEW, "primary_deal_size")
    assert overall["value_num"] == 329409
    assert primary["kind"] == "Inferred"
    assert primary["value_num"] > overall["value_num"]
    assert "$72,000" in primary["value_text"] or "72,000" in primary["value_text"]
    assert "250,000" in primary["value_text"]
    assert "paid discovery" in primary["detail"].lower()


def test_november_11_2025_does_not_say_no_signed_fee_is_under_the_goal(messy):
    row = _one(messy, MONTH_12, "primary_deal_size")
    text = f"{row['value_text']} {row['detail']}"
    assert "No signed fee is under" not in text
    assert "Among companies at Signed on this date, no fee is under $250,000." in row["value_text"]
    lantern = messy.execute(
        """
        SELECT a.stage FROM account_assessments a
        JOIN accounts c ON c.account_id = a.account_id
        WHERE c.account_name = 'Lantern & Coe' AND a.review_date = ?
        """,
        (MONTH_12,),
    ).fetchone()
    assert lantern["stage"] != "Signed Agreement"
    signed = messy.execute(
        """
        SELECT COUNT(*) AS n FROM signals s
        JOIN accounts c ON c.account_id = s.account_id
        WHERE c.account_name = 'Lantern & Coe'
          AND s.opportunity_id = 'LANTERN-1'
          AND s.signal_type = 'agreement_signed'
          AND substr(s.occurred_at, 1, 10) <= ?
          AND substr(s.received_at, 1, 10) <= ?
          AND s.match_confidence = 'confident'
        """,
        (MONTH_12, MONTH_12),
    ).fetchone()["n"]
    assert signed >= 1


def test_probable_matches_are_counted_even_when_none_are_left_out(messy):
    row = _one(messy, REVIEW, "probable_left_out")
    assert row["kind"] == "Known"
    assert row["value_num"] == 0
    assert "only probable" in row["value_text"]
    assert "including zero" in row["detail"]
