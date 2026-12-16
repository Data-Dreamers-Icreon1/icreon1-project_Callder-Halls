"""Cost per signed company for each program (asked by James on November 16, 2026).

The program's whole budget on file divided by the companies it reached by the review date (the reach test of the
program's cost per lead: a recorded signal of the program that had happened and arrived) that are at Signed on that
date. Fewer than the minimum in the settings gives the settings' "too few" words, never a number. A ratio, never a
cause (RULES.md rules 1 and 4).
"""

from __future__ import annotations

from calder_abm.config_loader import load_all

REVIEW = "2026-11-11"


def _row(conn, scope: str, key: str, review: str = REVIEW):
    return conn.execute(
        "SELECT * FROM marketing_measures WHERE review_date = ? AND scope = ? AND measure_key = ? AND window_days IS NULL",
        (review, scope, key),
    ).fetchone()


def _reached(conn, program_id: str, review: str = REVIEW) -> set[str]:
    """The companies a program reached, read straight from the signals: dated and received on or before the date."""
    return {
        row["account_id"]
        for row in conn.execute(
            """
            SELECT DISTINCT g.account_id FROM signals g JOIN accounts a ON a.account_id = g.account_id
            WHERE g.program_id = ? AND g.occurred_at != '' AND g.received_at != ''
              AND substr(g.occurred_at, 1, 10) <= ? AND substr(g.received_at, 1, 10) <= ?
            """,
            (program_id, review, review),
        )
    }


def _signed(conn, review: str = REVIEW) -> set[str]:
    return {
        row["account_id"]
        for row in conn.execute(
            "SELECT account_id FROM account_assessments WHERE review_date = ? AND stage = 'Signed Agreement'", (review,)
        )
    }


def _budget(conn, program_id: str) -> int:
    return int(conn.execute("SELECT spend FROM programs WHERE program_id = ?", (program_id,)).fetchone()["spend"])


def test_the_arithmetic_for_two_programs_worked_by_hand_from_the_signals(messy):
    words = load_all()["marketing_measures"]["program_cost_per_signed"]
    signed = _signed(messy)
    assert len(signed) == 21  # the firm's Signed count on November 11, 2026 (the "deals" line)

    # Executive roundtables: a $180,000 budget. By November 11, 2026 it had touched 22 companies; 10 of them
    # were at Signed on that date. 180,000 / 10 = 18,000.
    reached = _reached(messy, "executive_roundtables")
    assert _budget(messy, "executive_roundtables") == 180_000
    assert len(reached) == 22 and len(reached & signed) == 10
    row = _row(messy, "executive_roundtables", "cost_per_signed")
    assert row["value_num"] == 18_000 == 180_000 / 10
    assert row["kind"] == "Inferred" and row["label"] == words["label"] == "Cost per signed company"
    assert row["value_text"] == (
        "The full two-year budget for Executive roundtables divided by the 10 companies it touched that were at "
        "Signed on November 11, 2026. The figure is $18,000."
    )

    # Research reports: an $80,000 budget. It had touched 55 companies, and all 21 signed companies are among
    # them. 80,000 / 21 = 3,809.52, shown as $3,810.
    reached = _reached(messy, "research_reports")
    assert _budget(messy, "research_reports") == 80_000
    assert len(reached) == 55 and len(reached & signed) == 21
    row = _row(messy, "research_reports", "cost_per_signed")
    assert row["value_num"] == 3_810 == round(80_000 / 21)
    assert "the 21 companies" in row["value_text"] and row["value_text"].endswith("The figure is $3,810.")

    # the words say what the figure is not
    for detail in (row["detail"], words["detail"]):
        assert "full two-year budget on file, not spend by this date" in detail
        assert "does not show that the company signed because of the program" in detail


def test_every_program_uses_the_same_reach_test_as_its_cost_per_lead(messy):
    rules = load_all()["marketing_measures"]
    minimum = int(rules["min_for_ratio"])
    signed = _signed(messy)
    for program in messy.execute("SELECT program_id, spend FROM programs").fetchall():
        row = _row(messy, program["program_id"], "cost_per_signed")
        count = len(_reached(messy, program["program_id"]) & signed)
        if count >= minimum:
            assert row["kind"] == "Inferred"
            assert row["value_num"] == round(program["spend"] / count)
            assert f"the {count} companies" in row["value_text"]
        else:
            assert row["kind"] == "Unknown" and row["value_num"] is None
        # it sits beside the program's cost per lead, which it never changes
        lead = _row(messy, program["program_id"], "cost_per_lead")
        assert lead["measure_id"] + 1 == row["measure_id"]


def test_too_few_signed_companies_say_the_settings_words_not_a_number(messy):
    rules = load_all()["marketing_measures"]
    minimum = int(rules["min_for_ratio"])
    assert minimum == 5
    signed = _signed(messy)
    # Industry conferences touched 19 companies by November 11, 2026, and 4 of them were at Signed: one short.
    assert len(_reached(messy, "industry_conferences") & signed) == 4
    row = _row(messy, "industry_conferences", "cost_per_signed")
    assert row["value_num"] is None
    assert row["kind"] == "Unknown"
    assert row["value_text"] == rules["too_few_label"] == "too few to generalize"
    assert row["detail"].endswith("Companies it touched that were at Signed on November 11, 2026: 4. That is too few to generalize.")
    assert "$" not in row["value_text"] + row["detail"]
    # exactly the minimum gives a number: Technology-partner referrals, 5 signed of 14 touched, $90,000 / 5
    assert len(_reached(messy, "technology_partner_referrals") & signed) == 5
    assert _row(messy, "technology_partner_referrals", "cost_per_signed")["value_num"] == 18_000
    # a program that reached no signed company says the same words
    for program_id in ("website", "direct_mail"):
        none = _row(messy, program_id, "cost_per_signed")
        assert none["value_num"] is None and none["value_text"] == rules["too_few_label"]
        assert "at Signed on November 11, 2026: 0." in none["detail"]
    # on the first review date no company is signed yet, so no program has a number
    early = messy.execute(
        "SELECT value_num FROM marketing_measures WHERE review_date = '2025-05-12' AND measure_key = 'cost_per_signed'"
    ).fetchall()
    assert len(early) == 12 and all(row["value_num"] is None for row in early)


def test_it_never_claims_a_cause_or_a_forecast(messy):
    for row in messy.execute("SELECT * FROM marketing_measures WHERE measure_key = 'cost_per_signed'"):
        text = f"{row['value_text']} {row['detail']}".lower()
        for word in ("caused", "forecast", "probability", "%", "return", "expected"):
            assert word not in text, (row["review_date"], row["scope"], word)


def test_the_offline_page_draws_it_beside_the_cost_per_lead(built):
    html = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    assert 'row.key === "cost_per_signed"' in html
    assert "esc(signed.label)" in html  # the label is the settings' word, not one written in the page
    assert "divided by the 10 companies it touched that were at Signed on November 11, 2026" in html
