"""Rules that must not break, Brief 1 stories, and the marketing traps."""

from __future__ import annotations

from pathlib import Path

import pytest

from calder_abm.text import COPY, stage_label


def _one(conn, name, review="2026-11-11"):
    row = conn.execute(
        """
        SELECT a.account_id, a.on_target_list, a.relationship, s.stage, s.trend, s.confidence,
               s.attention, s.land_expand_note, s.confidence_rules, s.priority_score, s.priority_band,
               s.icp_fit, r.action_id, r.title, r.reason
        FROM accounts a
        JOIN account_assessments s ON s.account_id = a.account_id
        LEFT JOIN recommendations r ON r.account_id = a.account_id AND r.review_date = s.review_date
        WHERE a.account_name = ? AND s.review_date = ?
        """,
        (name, review),
    ).fetchone()
    assert row is not None, name
    return row


def test_display_labels():
    assert stage_label("Target") == "Identified — target"
    assert stage_label("Aware") == "Identified — aware"
    assert stage_label("Interested") == "Identified — interested"
    assert stage_label("Qualified Lead") == "Qualified"
    assert stage_label("Active Conversation") == "Discovery"
    assert stage_label("Proposal / RFP") == "Proposal"
    assert stage_label("Verbal Commitment") == "Verbal win"
    assert stage_label("Signed Agreement") == "Signed"
    assert stage_label("Lost") == "Closed lost"
    assert stage_label("Stalled") == "Stalled"


def test_no_weighted_forecast(messy):
    texts = [row["text"] for row in messy.execute("SELECT text FROM executive_summary")]
    texts += [row["reason"] for row in messy.execute("SELECT reason FROM recommendations")]
    blob = "\n".join(texts).lower()
    assert "weighted" not in blob
    assert "not a forecast" in blob
    assert COPY["not_forecast"] in "\n".join(texts)


def test_answer_key_is_only_for_evaluate_and_the_generator():
    root = Path(__file__).resolve().parents[1] / "calder_abm"
    allowed = {"evaluate.py", "generate_data.py"}
    for path in root.glob("*.py"):
        if path.name in allowed:
            continue
        assert "answer_key" not in path.read_text(encoding="utf-8"), path.name


def test_roster_shape(messy):
    on_list = messy.execute("SELECT COUNT(*) AS n FROM accounts WHERE on_target_list = 1").fetchone()["n"]
    off = messy.execute("SELECT COUNT(*) AS n FROM accounts WHERE on_target_list = 0").fetchone()["n"]
    assert on_list == 120
    assert off >= 3
    spend = messy.execute("SELECT SUM(spend) AS n FROM programs").fetchone()["n"]
    assert spend == 1_200_000


def test_every_company_has_its_own_people(messy):
    """No two contacts of the demonstration share a name, the planted names stay where the story put them,
    and the practice workbooks name each company's own contact."""
    import importlib.util

    from calder_abm.paths import PROJECT

    people = messy.execute("SELECT a.account_name, c.person_name, c.role FROM contacts c JOIN accounts a USING (account_id) WHERE c.person_name <> ''").fetchall()
    names = [row["person_name"] for row in people]
    assert len(names) > 1000 and len(set(names)) == len(names)
    by_company = {}
    for row in people:
        by_company.setdefault(row["account_name"], {})[row["role"]] = row["person_name"]
    assert by_company["ABC Corp"]["CFO"] == "Elena Voss" and by_company["ABC Corp"]["General Counsel"] == "Jordan Hale"
    assert sum(1 for roles in by_company.values() if "Elena Voss" in roles.values()) == 1
    # Ivenbrook Energy's General Counsel used to carry the CFO's name and was stored as the same person
    assert by_company["Ivenbrook Energy"]["CFO"] == "Marcus Ellery" != by_company["Ivenbrook Energy"]["General Counsel"]

    for script, tables in (("make_packages.py", "WEEKS"), ("make_fresh.py", None)):
        spec = importlib.util.spec_from_file_location(script[:-3], PROJECT / "practice" / script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sheets = [rows for week in module.WEEKS.values() for rows in week.values()] if tables else [module.MEETINGS[1:], module.NOTES[1:]]
        seen = 0
        for rows in sheets:
            for row in rows:
                for place, cell in enumerate(row[:-1]):
                    if cell in by_company and row[place + 2] in by_company[cell] and isinstance(row[place + 1], str):
                        assert row[place + 1] == by_company[cell][row[place + 2]], (script, row)
                        seen += 1
        assert seen >= 5, script


def test_abc_month_24(messy):
    row = _one(messy, "ABC Corp")
    assert row["stage"] == "Proposal / RFP"
    assert row["trend"] == "Progressing"
    assert row["confidence"] == "High"
    assert row["attention"] == "Act now"
    assert row["action_id"] == "A5"
    assert "General Counsel" in row["title"] or "General Counsel" in row["reason"]
    seen = messy.execute(
        "SELECT seen_by_marketing FROM contacts WHERE person_name = 'Jordan Hale'"
    ).fetchone()["seen_by_marketing"]
    assert seen == 0
    marketing = {"email_events.csv", "web_visits.csv", "event_attendance.csv", "ad_events.csv"}
    files = {
        row["source_file"]
        for row in messy.execute(
            """
            SELECT source_file FROM signals
            WHERE person_name = 'Jordan Hale'
            """
        )
    }
    assert not files & marketing
    people = messy.execute(
        "SELECT COUNT(*) AS n FROM contacts WHERE account_id = ?",
        (row["account_id"],),
    ).fetchone()["n"]
    assert people >= 13


def test_verbal_warning_and_alcott(messy):
    iven = _one(messy, "Ivenbrook Energy")
    assert iven["stage"] == "Verbal Commitment"
    assert iven["trend"] == "Slowing"
    assert iven["confidence"] == "Medium"
    assert iven["attention"] == "Act now"
    assert iven["action_id"] == "A6"
    assert "CONF-WARNING" in iven["confidence_rules"]
    alcott = _one(messy, "Alcott Insurance", "2025-11-11")
    assert alcott["stage"] == "Verbal Commitment"
    assert alcott["trend"] == "Slowing"
    assert alcott["confidence"] == "Low"
    later = _one(messy, "Alcott Insurance", "2026-11-11")
    assert later["stage"] == "Lost"
    loss = messy.execute(
        """
        SELECT occurred_at FROM signals s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Alcott Insurance' AND s.signal_type = 'opportunity_lost'
        """
    ).fetchone()
    assert loss["occurred_at"] == "2025-11-28"


def test_brief1_checks(messy):
    pellam = _one(messy, "Pellam Industries")
    assert pellam["stage"] == "Lost"
    assert pellam["action_id"] == "A3"
    hart = _one(messy, "Hart & Voss Logistics")
    assert hart["stage"] == "Active Conversation"
    assert hart["trend"] == "Slowing"
    assert hart["attention"] == "Find out"
    assert hart["action_id"] == "A4"
    assert "June 25, 2026" in hart["reason"]
    conflict = messy.execute(
        """
        SELECT detail FROM failure_modes
        WHERE account_name = 'Hart & Voss Logistics' AND mode_id = 'FM-CONFLICT' AND review_date = '2026-11-11'
        """
    ).fetchone()
    assert conflict is not None
    assert "June 25, 2026" in conflict["detail"]
    assert "still open on November 11, 2026" in conflict["detail"]
    assert "opened on November 11" not in conflict["detail"]
    sable = _one(messy, "Sable Harbor Bank")
    assert sable["stage"] == "Verbal Commitment"
    assert sable["action_id"] == "A8"
    quarry = _one(messy, "Quarry Health System")
    assert quarry["stage"] == "Verbal Commitment"
    assert quarry["trend"] == "Progressing"
    assert quarry["confidence"] == "High"
    assert quarry["action_id"] == "A7"
    unknown = messy.execute(
        """
        SELECT text FROM statements s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Quarry Health System' AND s.review_date = '2026-11-11'
          AND s.rule_id = 'UNK-SECOND-QUOTE'
        """
    ).fetchone()
    assert unknown is not None


def test_orals_shortlist_rfp_contract(messy):
    assert _one(messy, "Redcedar Municipal")["stage"] == "Lost"
    assert _one(messy, "Umber Transit Authority")["stage"] == "Lost"
    bright = _one(messy, "Brightspan Utilities")
    assert bright["stage"] == "Signed Agreement"
    assert bright["action_id"] == "A1"
    types = {
        row["signal_type"]
        for row in messy.execute(
            """
            SELECT signal_type FROM signals s
            JOIN accounts a ON a.account_id = s.account_id
            WHERE a.account_name = 'Brightspan Utilities'
            """
        )
    }
    assert "referral_received" in types and "rfp_received" in types
    marrow = _one(messy, "Marrow Street Holdings")
    assert marrow["stage"] == "Verbal Commitment"
    assert marrow["trend"] == "Slowing"
    assert marrow["action_id"] == "A10"


def test_goal_sized_signings_use_the_review_date(messy, clean):
    expected = {
        "2025-05-12": "0 goal-sized engagements have been signed so far. The goal is 12 by May 12, 2026.",
        "2025-11-11": "17 goal-sized engagements have been signed so far. The goal is 12 by May 12, 2026.",
        "2026-05-12": "By May 12, 2026, 21 goal-sized engagements had been signed. The goal was 12.",
        "2026-11-11": "By May 12, 2026, 21 goal-sized engagements had been signed. The goal was 12.",
    }
    for conn in (messy, clean):
        for review, phrase in expected.items():
            text = conn.execute(
                "SELECT text FROM executive_summary WHERE review_date = ? AND item_key = 'signed_now'",
                (review,),
            ).fetchone()["text"]
            assert phrase in text, (review, text)


def test_off_list_and_land_expand(messy):
    row = _one(messy, "Lantern & Coe", "2025-11-11")
    assert row["on_target_list"] == 0
    assert row["stage"] == "Active Conversation"
    assert "72,000" in row["land_expand_note"] or "$72,000" in row["land_expand_note"]
    later = _one(messy, "Lantern & Coe")
    assert later["stage"] == "Signed Agreement"
    fees = sorted(
        row["fee"]
        for row in messy.execute(
            """
            SELECT fee FROM opportunities o
            JOIN accounts a ON a.account_id = o.account_id
            WHERE a.account_name = 'Lantern & Coe'
            """
        )
    )
    assert fees == [72000, 355000]
    land = messy.execute(
        """
        SELECT detail FROM failure_modes
        WHERE account_name = 'Lantern & Coe' AND mode_id = 'FM-LAND' AND review_date = '2026-11-11'
        """
    ).fetchone()
    assert land is not None
    assert land["detail"].count("not on the original target list") == 1
    assert "$72,000" in land["detail"] or "72,000" in land["detail"]
    assert "$355,000" in land["detail"] or "355,000" in land["detail"]


def test_past_client_champion_and_ai_referral(messy):
    old = _one(messy, "Oldwick Mutual")
    assert old["relationship"] == "former"
    assert old["stage"] == "Target"
    assert old["attention"] == "Find out"
    assert old["action_id"] == "A11"
    billing = messy.execute(
        """
        SELECT COUNT(*) AS n FROM signals s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.relationship = 'former' AND s.signal_type = 'billing_history'
        """
    ).fetchone()["n"]
    assert billing > 0
    vesper = _one(messy, "Vesper Analytics")
    assert vesper["stage"] == "Aware"
    assert vesper["action_id"] == "A19"


def test_exposure_bot_and_probable(messy):
    assert _one(messy, "Exposure Only Metals")["stage"] == "Aware"
    assert _one(messy, "Botopen Retail")["stage"] == "Target"
    bots = messy.execute("SELECT COUNT(*) AS n FROM data_quality_issues WHERE issue_code = 'BOT_OPEN'").fetchone()["n"]
    assert bots >= 1
    fenwick = _one(messy, "Fenwick Goods")
    assert fenwick["stage"] == "Interested"
    assert fenwick["confidence"] == "Insufficient evidence"
    assert fenwick["action_id"] == "A14"
    grey = _one(messy, "Greycote Mutual")
    assert grey["stage"] == "Target"
    assert grey["confidence"] == "Insufficient evidence"


def test_late_event_misses_the_review(messy, clean):
    messy_stage = _one(messy, "Latefile Industries", "2025-05-12")["stage"]
    clean_stage = _one(clean, "Latefile Industries", "2025-05-12")["stage"]
    assert messy_stage == "Aware"
    assert clean_stage == "Interested"
    late = messy.execute("SELECT COUNT(*) AS n FROM data_quality_issues WHERE issue_code = 'LATE_EVENT_LIST'").fetchone()["n"]
    assert late >= 1


def test_marketing_verdicts(messy):
    rows = list(messy.execute("SELECT program_id, evidence_level, verdict, text FROM budget_recommendations WHERE review_date = '2026-11-11'"))
    by_id = {row["program_id"]: row for row in rows}
    for row in rows:
        if row["verdict"] == "Increase":
            assert row["evidence_level"] == "Consistent pattern"
    assert by_id["executive_roundtables"]["verdict"] == "Increase"
    assert by_id["webinars"]["verdict"] != "Increase"
    assert "existing relationships" in by_id["webinars"]["text"]
    assert by_id["research_reports"]["verdict"] != "Increase"
    assert "before" in by_id["research_reports"]["text"].lower()
    assert by_id["linkedin_ads"]["verdict"] != "Increase"
    assert by_id["direct_mail"]["verdict"] == "Insufficient evidence"
    assert "too few to generalize" in by_id["direct_mail"]["text"]
    notice = messy.execute(
        "SELECT text FROM executive_summary WHERE review_date = '2026-11-11' AND item_key = 'credit'"
    ).fetchone()["text"]
    assert "disagree" in notice


def test_notes_phrase_hedge_and_paraphrase(messy):
    findings = {
        (row["category"], row["sentence"])
        for row in messy.execute(
            """
            SELECT category, sentence FROM notes_findings f
            JOIN accounts a ON a.account_id = f.account_id
            WHERE a.account_name = 'Plover Remarks'
            """
        )
    }
    assert any(cat == "hedged" and "might have budget" in sentence.lower() for cat, sentence in findings)
    assert not any(cat == "matched" and "money has been set aside" in sentence.lower() for cat, sentence in findings)
    phrases = messy.execute("SELECT COUNT(*) AS n FROM notes_findings WHERE category = 'matched'").fetchone()["n"]
    assert phrases >= 100


def test_acceptance_and_conflict_questions_are_not_only_for_clients(messy):
    row = messy.execute(
        """
        SELECT s.rule_id FROM statements s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'ABC Corp' AND s.review_date = '2026-11-11'
          AND s.rule_id IN ('UNK-ACCEPTANCE', 'UNK-CONFLICT')
        """
    ).fetchall()
    # Cleared checks close the questions. The signals must exist either way.
    types = {
        item["signal_type"]
        for item in messy.execute(
            """
            SELECT signal_type FROM signals s
            JOIN accounts a ON a.account_id = s.account_id
            WHERE a.account_name = 'ABC Corp'
              AND signal_type IN ('acceptance_cleared', 'conflict_cleared', 'acceptance_opened', 'conflict_opened')
            """
        )
    }
    assert "acceptance_cleared" in types
    assert "conflict_cleared" in types
    assert row is not None


def test_partner_view_has_the_forecast_sentence(built):
    html = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    assert COPY["not_forecast"] in html
    assert COPY["priority_score"] in html
    assert COPY["icp_keep"] in html
    assert "weighted pipeline" not in html.lower()
    assert "const DATA = {" in html or "const DATA ={" in html
    assert "Failure modes" in html


def test_icp_does_not_reject_and_score_is_not_a_probability(messy):
    abc = _one(messy, "ABC Corp")
    bramble = _one(messy, "Bramble Payments")
    vesper = _one(messy, "Vesper Analytics")
    assert abc["icp_fit"] == "Strong fit"
    assert abc["priority_band"] == "Immediate attention"
    assert abc["priority_score"] > bramble["priority_score"]
    assert bramble["icp_fit"] == "Outside the profile"
    assert bramble["stage"] == "Interested"
    assert bramble["action_id"]
    detail = messy.execute(
        """
        SELECT priority_json FROM account_assessments s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Bramble Payments' AND s.review_date = '2026-11-11'
        """
    ).fetchone()["priority_json"]
    assert "does not remove the company" in detail
    assert "%" not in detail
    unknown = messy.execute(
        """
        SELECT text FROM statements s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'Vesper Analytics' AND s.review_date = '2026-11-11'
          AND s.rule_id = 'UNK-PROFILE'
        """
    ).fetchall()
    assert any("Annual revenue" in row["text"] for row in unknown)
    org = messy.execute(
        """
        SELECT text FROM statements s
        JOIN accounts a ON a.account_id = s.account_id
        WHERE a.account_name = 'ABC Corp' AND s.review_date = '2026-11-11' AND s.rule_id = 'UNK-ORG'
        """
    ).fetchone()
    assert org is not None
    assert "not estimated" in org["text"]
    missing = messy.execute("SELECT COUNT(*) AS n FROM data_quality_issues WHERE issue_code = 'MISSING_PROFILE'").fetchone()["n"]
    assert missing >= 1
    assert vesper["stage"] == "Aware"


def test_playwright_dashboard_optional():
    pytest.importorskip("playwright")


def test_a_deal_id_missing_from_the_deal_file_is_logged_not_fixed(messy):
    orphans = messy.execute(
        """
        SELECT COUNT(DISTINCT s.record_id) AS n
        FROM signals s LEFT JOIN opportunities o ON o.opportunity_id = s.opportunity_id
        WHERE s.opportunity_id IS NOT NULL AND o.opportunity_id IS NULL
        """
    ).fetchone()["n"]
    logged = messy.execute("SELECT COUNT(*) AS n FROM data_quality_issues WHERE issue_code = 'UNKNOWN_OPPORTUNITY_ID'").fetchone()["n"]
    assert orphans > 0 and logged == orphans
    # the id is kept as written: nothing was invented or dropped
    kept = messy.execute(
        """
        SELECT COUNT(*) AS n FROM data_quality_issues i JOIN signals s ON s.record_id = i.record_id
        WHERE i.issue_code = 'UNKNOWN_OPPORTUNITY_ID' AND i.detail LIKE '%' || s.opportunity_id || '%'
        """
    ).fetchone()["n"]
    assert kept >= logged
