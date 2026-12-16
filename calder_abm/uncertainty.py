"""Confidence is already on the assessment. This step writes Known, Inferred, and Unknown lines."""

from __future__ import annotations

import functools

from calder_abm.config_loader import funnel_rank, load_all
from calder_abm.db import insert_many
from calder_abm.stages import is_decider
from calder_abm.text import ai_read_sentence, inferred_sentence, known_sentence, stage_label, unknown_sentence
from calder_abm.util import loads, long_date


def run(conn, review: str) -> None:
    cfg = load_all()
    model = cfg["signal_by_id"]
    assessments = [dict(row) for row in conn.execute("SELECT * FROM account_assessments WHERE review_date = ?", (review,))]
    signals = [dict(row) for row in conn.execute("SELECT * FROM signals WHERE account_id IS NOT NULL")]
    findings = [dict(row) for row in conn.execute("SELECT * FROM notes_findings")]
    by_account: dict[str, list] = {}
    for row in signals:
        by_account.setdefault(row["account_id"], []).append(row)
    # A note finding is shown only when its note had happened and had arrived by the review date.
    received = {
        row["record_id"]: row["received_at"]
        for row in conn.execute("SELECT record_id, received_at FROM records WHERE record_type = 'note'")
    }
    hedges: dict[str, list] = {}
    denials: dict[str, list] = {}
    for row in findings:
        row["received_at"] = received.get(row["record_id"]) or row.get("occurred_at")
        if row["category"] == "hedged":
            hedges.setdefault(row["account_id"], []).append(row)
        elif row["category"] in ("denied", "conditional"):
            denials.setdefault(row["account_id"], []).append(row)
    held_questions = {row["id"]: row["question"] for row in cfg["stage_rules"]["unknowns"]}
    accounts = {row["account_id"]: dict(row) for row in conn.execute("SELECT * FROM accounts")}
    statements = []
    for assessment in assessments:
        account = accounts[assessment["account_id"]]
        rows = [row for row in by_account.get(assessment["account_id"], []) if _visible(row, review)]
        # the signal types of the confident rows: an open question closes on one of them (_closed)
        confident_types = {row.get("signal_type") for row in rows if row.get("match_confidence") == "confident"}
        flags = loads(assessment["flags_json"])
        for row in rows:
            meta = model.get(row["signal_type"], {})
            kind, rule_id, text = _signal_sentence(
                row["signal_type"], row.get("occurred_at"), row.get("attributes_json"), meta.get("known") or "{date}: {label}.", meta.get("label") or row["signal_type"]
            )
            statements.append(_stmt(assessment, kind, rule_id, text, f"signal {row['signal_id']}"))
        stage_text = _stage_text(cfg, assessment, flags)
        statements.append(_stmt(assessment, "INFERRED", assessment["stage_rule"], inferred_sentence(assessment["stage_rule"], stage_text), assessment["stage_rule"]))
        trend_text = _trend_text(cfg, assessment["trend_rule"])
        statements.append(_stmt(assessment, "INFERRED", assessment["trend_rule"], inferred_sentence(assessment["trend_rule"], trend_text), assessment["trend_rule"]))
        conf_rules = loads(assessment["confidence_rules"]) if assessment["confidence_rules"] else []
        if isinstance(assessment["confidence_rules"], str):
            conf_rules = loads(assessment["confidence_rules"])
        if assessment["confidence"] == cfg["stage_rules"]["insufficient_label"]:
            for rule_id in conf_rules:
                if rule_id.startswith("INS-"):
                    text = _ins_text(cfg, rule_id)
                    statements.append(_stmt(assessment, "INFERRED", rule_id, inferred_sentence(rule_id, text), rule_id))
        else:
            statements.append(
                _stmt(
                    assessment,
                    "INFERRED",
                    "CONFIDENCE",
                    inferred_sentence("CONFIDENCE", f"Confidence is {assessment['confidence']}."),
                    "CONFIDENCE",
                )
            )
        for rule_id in conf_rules:
            if rule_id.startswith("CONF-"):
                text = _conf_text(cfg, rule_id)
                statements.append(_stmt(assessment, "INFERRED", rule_id, inferred_sentence(rule_id, text), rule_id))
        for unknown in cfg["stage_rules"]["unknowns"]:
            if unknown["id"] in ("UNK-HEDGED", "UNK-DENIED"):
                continue
            if _unknown_open(cfg, unknown, assessment, flags, rows, account, confident_types):
                statements.append(
                    _stmt(
                        assessment,
                        "UNKNOWN",
                        unknown["id"],
                        unknown_sentence(unknown["id"], unknown["question"]),
                        unknown["id"],
                    )
                )
        for rule_id, held in (("UNK-HEDGED", hedges), ("UNK-DENIED", denials)):
            if any(_visible(row, review) for row in held.get(assessment["account_id"], [])):
                statements.append(
                    _stmt(
                        assessment,
                        "UNKNOWN",
                        rule_id,
                        unknown_sentence(rule_id, held_questions[rule_id]),
                        rule_id,
                    )
                )
    insert_many(conn, "statements", statements)


@functools.lru_cache(maxsize=1 << 15)
def _signal_sentence(signal_type: str, occurred_at: str | None, attributes_json: str | None, template: str, label: str) -> tuple[str, str, str]:
    """What a signal says on every review date it is visible on: (kind, rule id, sentence). It depends on these values
    alone, so it is worked out once for each signal, not again for every later date: 16,642 sentences for 2,623
    signals over the seven dates of the demo's list after three weeks."""
    extra = loads(attributes_json)
    extra["label"] = label
    if extra.get("read_by") == "ai":
        return "INFERRED", "AI-READ", ai_read_sentence(occurred_at, extra.get("quote") or "", extra["label"])
    if signal_type == "crm_stage_claim" and not (extra.get("crm_stage") or "").strip():
        text = unknown_sentence(
            "UNK-CRM-STAGE",
            f"The CRM has a deal record on {long_date(occurred_at)} with no stage.",
        )
        return "UNKNOWN", "UNK-CRM-STAGE", text
    if extra.get("date_basis"):
        # the export gave only the day the record was last changed: what it says is not Known on that day (rule 2)
        rule = (load_all()["source_mappings"].get("intake") or {}).get("stage_date") or {}
        body = known_sentence(template, occurred_at, extra)[len("Known. "):]
        return "INFERRED", rule.get("rule_id") or "INF-STAGE-DATE", inferred_sentence(rule.get("rule_id") or "INF-STAGE-DATE", f"{body} {(rule.get('notes') or {}).get(extra['date_basis']) or rule.get('note') or ''}".strip())
    return "KNOWN", signal_type, known_sentence(template, occurred_at, extra)


def _visible(row, review: str) -> bool:
    occurred = (row.get("occurred_at") or "")[:10]
    received = (row.get("received_at") or "")[:10]
    return bool(occurred and received and occurred <= review and received <= review)


def _unknown_open(cfg, unknown, assessment, flags, rows, account, confident_types: set | None = None) -> bool:
    """confident_types: the signal types of the confident rows among rows, when the caller has them."""
    if confident_types is None:
        confident_types = {row.get("signal_type") for row in rows if row.get("match_confidence") == "confident"}
    stage = assessment["stage"]
    funnel = flags.get("funnel_stage") or stage
    rank = max(funnel_rank(cfg, stage if stage not in ("Stalled", "Lost") else funnel), funnel_rank(cfg, funnel))
    applies = unknown["applies"]
    if applies == "from_interested" and rank < funnel_rank(cfg, "Interested"):
        return False
    if applies == "from_qualified" and rank < funnel_rank(cfg, "Qualified Lead"):
        return False
    if applies == "from_proposal" and rank < funnel_rank(cfg, "Proposal / RFP") and stage != "Proposal / RFP":
        return False
    if applies == "from_verbal" and stage != "Verbal Commitment" and rank < funnel_rank(cfg, "Verbal Commitment"):
        return False
    if applies == "from_discovery" and rank < funnel_rank(cfg, "Active Conversation") and stage not in ("Active Conversation", "Proposal / RFP", "Verbal Commitment"):
        return False
    if applies == "current_client_or_open_independence":
        if account.get("relationship") != "current" and not flags.get("independence_open") and not flags.get("independence_blocked"):
            return False
    if applies == "relationship_unknown" and account.get("relationship") != "unknown":
        return False
    if applies == "high_fee_proposal" and not flags.get("second_quote_open"):
        # The flag is already the open question. If the flag is false, either it doesn't apply or it was answered.
        if not (int(flags.get("fee") or 0) >= int(cfg["stage_rules"]["second_quote_fee"]) and rank >= funnel_rank(cfg, "Proposal / RFP") and stage in ("Proposal / RFP", "Verbal Commitment")):
            return False
    if applies == "hedged_note":
        return False
    if _closed(cfg, unknown, confident_types):
        return False
    if unknown["id"] == "UNK-DECIDER" and any(is_decider(row.get("role"), cfg) for row in rows if row.get("match_confidence") == "confident"):
        return False
    if unknown["id"] == "UNK-INDEPENDENCE" and (flags.get("independence_blocked") or "independence_cleared" in confident_types):
        return False
    if unknown["id"] == "UNK-SECOND-QUOTE" and not flags.get("second_quote_open"):
        return False
    if stage in ("Signed Agreement", "Lost") and unknown["id"] in {"UNK-SIGNATURE", "UNK-SECOND-QUOTE", "UNK-REVIEW"}:
        if unknown["id"] == "UNK-SIGNATURE" and stage == "Signed Agreement":
            return False
    return True


def _closed(cfg, unknown, confident_types: set) -> bool:
    """The question is answered: a confident row is of a type that closes it."""
    return not confident_types.isdisjoint(unknown.get("closes_on") or [])


def _stage_text(cfg, assessment, flags) -> str:
    label = stage_label(assessment["stage"])
    for row in cfg["stage_rules"]["stage_rules"]:
        if row["id"] == assessment["stage_rule"]:
            text = row["text"]
            break
    else:
        text = f"The stage is {label}."
    if flags.get("signed_note"):
        text = f"{text} {flags['signed_note']}"
    return text


def _trend_text(cfg, rule_id: str) -> str:
    for row in cfg["stage_rules"]["trend_rules"]:
        if row["id"] == rule_id:
            return row["text"]
    return "The trend comes from the pace of the record."


def _conf_text(cfg, rule_id: str) -> str:
    for row in cfg["stage_rules"]["confidence_checks"]:
        if row["id"] == rule_id:
            return row["text"]
    return rule_id


def _ins_text(cfg, rule_id: str) -> str:
    for row in cfg["stage_rules"]["insufficient"]:
        if row["id"] == rule_id:
            return row["text"]
    return rule_id


def _stmt(assessment, kind, rule_id, text, citation) -> dict:
    return {
        "account_id": assessment["account_id"],
        "review_date": assessment["review_date"],
        "kind": kind,
        "rule_id": rule_id,
        "text": text,
        "citation": citation,
    }
