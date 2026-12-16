"""Independent Phase 3 regressions for cohorts and facts known at a review."""

import json
import sqlite3

import pytest

from calder_abm import marketing_measures

REVIEW = "2026-11-11"
EARLY = "2025-11-11"


@pytest.fixture
def book(messy):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    messy.backup(conn)
    yield conn
    conn.close()


def measure(conn, key, review=REVIEW, window=None):
    return conn.execute(
        "SELECT * FROM marketing_measures WHERE scope='firm' AND review_date=? "
        "AND measure_key=? AND window_days IS ?", (review, key, window)
    ).fetchone()


def recalculate(conn, review=REVIEW):
    conn.execute("DELETE FROM marketing_measures WHERE review_date=?", (review,))
    marketing_measures.run(conn, review)


def add_opportunity_record(conn, account, opportunity, occurred, received, fee):
    cur = conn.execute(
        "INSERT INTO records (source_file,record_type,occurred_at,received_at,"
        "opportunity_id,attributes_json) VALUES ('crm_opportunities.csv','opportunity',?,?,?,?)",
        (occurred, received, opportunity, json.dumps({"fee": str(fee)})),
    )
    conn.execute(
        "INSERT INTO identity_matches (record_id,account_id,method,confidence) VALUES (?,?,'review-test','confident')",
        (cur.lastrowid, account),
    )


def test_conversion_uses_the_opportunity_count_shown_on_the_page(book):
    opportunities = int(measure(book, "opportunities")["value_num"])
    signed = int(measure(book, "deals")["value_num"])
    row = measure(book, "opportunity_to_deal")
    assert f"{signed} of {opportunities}" in row["value_text"]
    assert "Proposal" not in row["value_text"]


def test_a_future_fee_update_cannot_change_an_earlier_pipeline(book):
    expected = measure(book, "pipeline_value", EARLY)["value_num"]
    primary = book.execute(
        "SELECT account_id,primary_opportunity_id FROM account_assessments "
        "WHERE review_date=? AND stage='Proposal / RFP' LIMIT 1", (EARLY,)
    ).fetchone()
    opportunity = primary["primary_opportunity_id"]
    book.execute("UPDATE opportunities SET fee=900000 WHERE opportunity_id=?", (opportunity,))
    add_opportunity_record(book, primary["account_id"], opportunity, "2026-02-12", "2026-02-12", 900000)
    recalculate(book, EARLY)
    assert measure(book, "pipeline_value", EARLY)["value_num"] == expected


def test_late_opportunity_record_is_not_counted_before_receipt(book):
    expected = measure(book, "opportunities", EARLY)["value_num"]
    primary = book.execute(
        "SELECT account_id,primary_opportunity_id FROM account_assessments "
        "WHERE review_date=? AND stage='Proposal / RFP' LIMIT 1", (EARLY,)
    ).fetchone()
    book.execute(
        "UPDATE records SET received_at='2026-02-12' WHERE record_type='opportunity' AND opportunity_id=?",
        (primary["primary_opportunity_id"],),
    )
    recalculate(book, EARLY)
    assert measure(book, "opportunities", EARLY)["value_num"] == expected - 1


def test_unsigned_opportunity_fee_is_excluded_from_signed_fees(book):
    expected_average = measure(book, "average_deal_size")["value_num"]
    expected_return = measure(book, "fees_versus_budget")["value_num"]
    account = book.execute(
        "SELECT account_id FROM account_assessments WHERE review_date=? AND stage='Signed Agreement' LIMIT 1",
        (REVIEW,),
    ).fetchone()["account_id"]
    book.execute(
        "INSERT INTO opportunities (opportunity_id,account_id,fee,opened_at) VALUES ('unsigned-review',?,900000,'2026-10-13')",
        (account,),
    )
    add_opportunity_record(book, account, "unsigned-review", "2026-10-13", "2026-10-13", 900000)
    recalculate(book)
    assert measure(book, "average_deal_size")["value_num"] == expected_average
    assert measure(book, "fees_versus_budget")["value_num"] == expected_return


def test_missing_signed_fee_is_visible_even_when_company_has_another_fee(book):
    book.execute("UPDATE opportunities SET fee=NULL WHERE opportunity_id='LANTERN-1'")
    for row in book.execute("SELECT record_id,attributes_json FROM records WHERE opportunity_id='LANTERN-1'").fetchall():
        attrs = json.loads(row["attributes_json"] or "{}")
        attrs["fee"] = ""
        book.execute("UPDATE records SET attributes_json=? WHERE record_id=?", (json.dumps(attrs), row["record_id"]))
    recalculate(book)
    result = measure(book, "fees_versus_budget")
    assert result["kind"] == "Unknown"
    assert result["value_num"] is None
    assert "fee" in result["value_text"].lower()


def test_signed_window_counts_the_first_signature_not_a_follow_on(book):
    expected = book.execute(
        "SELECT COUNT(*) FROM (SELECT account_id,MIN(SUBSTR(occurred_at,1,10)) first_signed "
        "FROM signals WHERE signal_type='agreement_signed' AND counts_for_stage=1 "
        "AND match_confidence='confident' AND SUBSTR(occurred_at,1,10)<=? "
        "AND SUBSTR(received_at,1,10)<=? GROUP BY account_id) "
        "WHERE first_signed>'2025-12-16'", (REVIEW, REVIEW)
    ).fetchone()[0]
    assert measure(book, "deals", window=330)["value_num"] == expected
