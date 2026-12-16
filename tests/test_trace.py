"""Traceability: Next action → Rule → Signals → Records → File. The links are written by the rules."""

from __future__ import annotations

import json

from calder_abm import trace
from calder_abm.config_loader import load_all
from calder_abm.db import init_db
from calder_abm.payload import build as build_payload
from calder_abm.util import dumps

LATEST = "2026-11-11"


def _account(conn, name):
    return conn.execute("SELECT account_id FROM accounts WHERE account_name = ?", (name,)).fetchone()["account_id"]


def _types(part):
    return {(record["signal_type"], record["file"]) for record in part["records"]}


def test_ivenbrook_traces_from_the_next_step_to_the_note(messy):
    chain = trace.build(messy, _account(messy, "Ivenbrook Energy"), LATEST, limit=10)
    assert chain["action"]["rule"] == "A6"
    assert "warning came after the verbal yes" in chain["action"]["rule_text"]
    assert ("procurement_delay", "notes.csv") in _types(chain["action"])
    assert ("verbal_yes", "notes.csv") in _types(chain["action"]) and ("verbal_yes", "crm_activities.csv") in _types(chain["action"])
    assert chain["stage"]["rule"] == "STG-VERBAL"
    assert _types(chain["stage"]) == {("verbal_yes", "notes.csv"), ("verbal_yes", "crm_activities.csv")}
    assert "not independent confirmation" in chain["stage"]["not_independent"]
    assert chain["trend"]["rule"] == "TRD-WARNING" and ("procurement_delay", "notes.csv") in _types(chain["trend"])
    assert [item["rule"] for item in chain["confidence"]] == ["CONF-WARNING"]
    delay = next(r for r in chain["action"]["records"] if r["signal_type"] == "procurement_delay")
    assert delay["quote"] == "Procurement is delaying the decision."
    assert delay["basis"] == "Seller's note" and delay["method"].startswith("Phrase list")
    assert delay["reference"].startswith("NOTE-") and delay["row"] > 1
    # Nafeisha's Layer 1 fields: whose statement it is, the opportunity, when it happened and when it arrived
    assert delay["assertion"] == "Reported by the seller"
    assert delay["opportunity_id"] and delay["opportunity"]
    assert delay["occurred_at"] == "2026-11-02" and delay["received_at"] and delay["received_at"] <= LATEST
    assert delay["when"] == "November 2, 2026" and delay["arrived"]


def test_abc_corp_next_step_rests_on_the_proposal_and_the_legal_review(messy):
    chain = trace.build(messy, _account(messy, "ABC Corp"), LATEST, limit=10)
    assert chain["action"]["rule"] == "A5"
    assert ("proposal_sent", "proposals.csv") in _types(chain["action"])
    assert ("legal_review", "notes.csv") in _types(chain["action"])
    proposal = next(r for r in chain["action"]["records"] if r["signal_type"] == "proposal_sent")
    assert proposal["basis"] == "Proposal record" and proposal["seller"] is False and proposal["reference"].startswith("PR-")
    assert proposal["assertion"] == "Recorded by a firm system"
    assert [item["rule"] for item in chain["confidence"]] == ["CONF-CLEAR"]


def test_every_link_is_the_companys_and_was_known_by_the_review_date(messy):
    rows = messy.execute(
        """
        SELECT e.account_id, e.review_date, e.decision, e.rule_id, s.account_id AS signal_account, s.occurred_at, s.received_at
        FROM decision_evidence e JOIN signals s ON s.signal_id = e.signal_id
        """
    ).fetchall()
    assert len(rows) > 3000
    for row in rows:
        assert row["signal_account"] == row["account_id"], dict(row)
        assert (row["occurred_at"] or "")[:10] <= row["review_date"], dict(row)
        assert (row["received_at"] or "")[:10] <= row["review_date"], dict(row)


def test_every_decision_has_a_trace(messy):
    assessments = messy.execute("SELECT account_id, review_date, stage_rule, trend_rule FROM account_assessments").fetchall()
    have = {}
    for row in messy.execute("SELECT account_id, review_date, decision, rule_id FROM decision_evidence"):
        have.setdefault((row["account_id"], row["review_date"]), {}).setdefault(row["decision"], set()).add(row["rule_id"])
    for row in assessments:
        got = have.get((row["account_id"], row["review_date"])) or {}
        assert row["stage_rule"] in got.get("stage", set()), dict(row)
        assert row["trend_rule"] in got.get("trend", set()), dict(row)
        assert got.get("confidence"), dict(row)
    for row in messy.execute("SELECT account_id, review_date, action_id FROM recommendations"):
        assert row["action_id"] in have[(row["account_id"], row["review_date"])].get("action", set()), dict(row)


def test_every_traced_record_has_a_file_row_reference_basis_and_method(messy):
    cfg = load_all()
    ids = [row[0] for row in messy.execute("SELECT DISTINCT signal_id FROM decision_evidence WHERE signal_id IS NOT NULL")]
    described = trace.describe_records(messy, ids, cfg)
    assert set(described) == set(ids)
    for record in described.values():
        assert record["file"] in cfg["trace"]["sources"], record
        assert isinstance(record["row"], int) and record["row"] > 1, record
        assert record["reference"], record
        assert record["basis"] and record["method"], record
    claims = [r for r in described.values() if r["signal_type"] == "crm_stage_claim"]
    assert claims and all("claim, not proof" in r["basis"] for r in claims)
    assert all(r["assertion"] == cfg["trace"]["crm_claim_assertion"] for r in claims)
    allowed = {source["assertion"] for source in cfg["trace"]["sources"].values()} | {cfg["trace"]["crm_claim_assertion"]}
    for record in described.values():
        assert record["assertion"] in allowed, record
        assert record["received_at"], record
        # nothing claims the buyer said it: the data only shows who wrote the record down
        assert "buyer" not in record["assertion"].lower(), record
    # the opportunity shown is the signal's own, and it names a real deal
    signal_opp = {row[0]: row[1] for row in messy.execute("SELECT signal_id, opportunity_id FROM signals")}
    names = {row[0]: row[1] for row in messy.execute("SELECT opportunity_id, opportunity_name FROM opportunities")}
    with_opp = [(i, r) for i, r in described.items() if signal_opp.get(i)]
    assert with_opp
    for signal_id, record in with_opp:
        assert record["opportunity_id"] == signal_opp[signal_id], record
        if record["opportunity_on_file"]:
            assert record["opportunity"] == names[record["opportunity_id"]], record
        else:
            # a deal id the deal file does not have is shown as such, never given a name
            assert record["opportunity_id"] not in names and record["opportunity"] == "", record
    assert any(r["opportunity_on_file"] for _, r in with_opp)


def test_lantern_and_coe_records_say_which_of_its_two_deals_they_belong_to(messy):
    account = _account(messy, "Lantern & Coe")
    deals = {row[0] for row in messy.execute("SELECT opportunity_id FROM opportunities WHERE account_id = ?", (account,))}
    assert len(deals) == 2
    ids = [row[0] for row in messy.execute("SELECT signal_id FROM signals WHERE account_id = ? AND opportunity_id IS NOT NULL", (account,))]
    described = trace.describe_records(messy, ids, load_all())
    shown = {record["opportunity_id"] for record in described.values() if record["opportunity_on_file"]}
    assert shown == deals


def test_an_ai_read_note_shows_its_quote_and_needs_review(tmp_path):
    conn = init_db(tmp_path / "ai.db")
    conn.execute("INSERT INTO raw_records (raw_id, source_file, source_row, payload_json) VALUES (1, 'notes.csv', 9, '{\"note_id\": \"NOTE-9\"}')")
    conn.execute(
        "INSERT INTO records (record_id, raw_id, source_file, record_type, occurred_at, received_at, attributes_json) VALUES (1, 1, 'notes.csv', 'note', '2026-10-20', '2026-10-21', ?)",
        (dumps({"source_id": "NOTE-9", "note_body": "Finance has signed off on the spend."}),),
    )
    conn.execute(
        """INSERT INTO signals (signal_id, account_id, record_id, signal_type, occurred_at, received_at, match_confidence, counts_for_stage, source_file, summary, attributes_json)
           VALUES (5, 'A1', 1, 'budget_confirmed', '2026-10-20', '2026-10-21', 'confident', 0, 'notes.csv', 'Budget confirmed.', ?)""",
        (json.dumps({"read_by": "ai", "quote": "Finance has signed off on the spend"}),),
    )
    record = trace.describe_records(conn, [5])[5]
    assert record["read_by_ai"] is True and record["quote"] == "Finance has signed off on the spend"
    assert "needs review" in record["method"] and record["reference"] == "NOTE-9" and record["row"] == 9


def test_the_partner_view_carries_every_record_it_cites(messy):
    data = build_payload(messy)
    records = data["trace_records"]
    for review, pack in data["by_review"].items():
        for row in pack["rows"]:
            chain = row["trace"]
            ids = chain["action"]["ids"] + chain["stage"]["ids"] + chain["trend"]["ids"] + [i for item in chain["confidence"] for i in item["ids"]]
            assert all(str(i) in records for i in ids), (review, row["name"])
    assert data["trace_words"]["heading"] == "How we got here"
    assert "not the same as verified" in data["trace_words"]["lede"]
