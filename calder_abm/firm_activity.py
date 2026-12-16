"""The firm's own tasks and calls (crm_tasks.csv), read into their own table, firm_activity.

One row for each thing a person at the firm did for a company, as the CRM exported it: who did it (owner), what kind
of thing (kind), the day it was done (happened_at) and the day it was entered (arrived_at), the record it answers or
prepares for (regarding), and the client's person (contact_name, contact_role). The rows were read like every other
export (ingest, clean), and the company was linked by the same matching (calder_abm/identity.py): a probable link
stays linked and is marked probable (rule 7), and a row that could not be linked keeps no company. Data problems
are logged, never repaired (rule 10).

Nothing reads this table to decide anything: no rule, stage, trend, confidence, step, priority, attention word,
forecast input or count on a page (AGENTS.md rules 4 and 34). The build fills it last, after every rule (run), and
tests/test_leader_ways.py builds the list with the file and without it and finds every decision the same. A reader
of the table applies rule 5 itself. What is wrong with the tasks is logged earlier (problems), with the files' other
problems and before the rules, so every count of the problems logged says the same on every page (the summary's
"The cleaner logged N data-quality notes", For the partners, Data health). No rule reads a problem to decide anything
for a company; only the summary counts them.
"""

from __future__ import annotations

from calder_abm.config_loader import load_all
from calder_abm.db import insert_many
from calder_abm.util import days_between, loads


def run(conn) -> int:
    """Fill firm_activity from the task records (after every rule). Returns the number of rows."""
    rows, _issues = _read(conn)
    insert_many(conn, "firm_activity", rows)
    return len(rows)


def problems(conn) -> int:
    """Log what is wrong with the task records (rule 10): a kind the tool does not know, no owner, an entry made weeks
    after the task. Run with the files' other checks, before the rules. Returns the number of problems logged."""
    _rows, issues = _read(conn)
    if issues:
        start = conn.execute("SELECT COALESCE(MAX(issue_id), 0) FROM data_quality_issues").fetchone()[0]
        for offset, issue in enumerate(issues, start=1):
            issue["issue_id"] = start + offset
        insert_many(conn, "data_quality_issues", issues)
    return len(issues)


def _read(conn) -> tuple[list[dict], list[dict]]:
    """The task records as rows of firm_activity, and what is wrong with them as rows of data_quality_issues."""
    settings = load_all()["source_mappings"].get("firm_activity") or {}
    known = set(settings.get("kinds") or [])
    late = int(settings.get("late_entry_days") or 0)
    rows: list[dict] = []
    issues: list[dict] = []
    for record in conn.execute(
        """
        SELECT r.record_id, r.raw_id, r.source_file, r.occurred_at, r.received_at, r.account_name, r.signal_hint,
               r.opportunity_id, r.attributes_json, m.account_id, m.confidence
        FROM records r
        LEFT JOIN identity_matches m ON m.record_id = r.record_id
        WHERE r.record_type = 'firm_task'
        ORDER BY r.record_id
        """
    ).fetchall():
        attrs = loads(record["attributes_json"])
        confidence = record["confidence"] or "unmatched"
        kind = (record["signal_hint"] or "").strip()
        happened = (record["occurred_at"] or "")[:10]
        arrived = (record["received_at"] or record["occurred_at"] or "")[:10]
        owner = (attrs.get("owner") or "").strip()
        rows.append(
            {
                "task_id": attrs.get("source_id") or "",
                "account_id": record["account_id"] if confidence in ("confident", "probable") else None,
                "match_confidence": confidence,
                "opportunity_id": record["opportunity_id"] or "",
                "owner": owner,
                "kind": kind,
                "happened_at": happened,
                "arrived_at": arrived,
                "regarding": attrs.get("regarding") or "",
                "contact_name": attrs.get("contact_name") or "",
                "contact_role": attrs.get("contact_role") or "",
                "subject": attrs.get("subject") or "",
                "company_name": record["account_name"] or "",
                "record_id": record["record_id"],
            }
        )
        if kind not in known:
            said = f"The value '{kind}' is not a task type the tool knows. The task was kept as written." if kind else "A task has no task type. It was kept with none."
            issues.append(_issue(record, "UNKNOWN_TASK_TYPE", said, happened))
        if not owner:
            issues.append(_issue(record, "MISSING_TASK_OWNER", "A task names no one at the firm who did it. It was kept with no owner.", happened))
        if late and happened and arrived and days_between(happened, arrived) >= late:
            issues.append(
                _issue(
                    record,
                    "LATE_TASK_ENTRY",
                    f"A task done on {happened} was entered on {arrived}, {days_between(happened, arrived)} days later. On a review date in between it had not arrived.",
                    happened,
                )
            )
    return rows, issues


def _issue(record, code: str, detail: str, occurred: str) -> dict:
    return {
        "raw_id": record["raw_id"],
        "record_id": record["record_id"],
        "issue_code": code,
        "severity": "note",
        "detail": detail,
        "source_file": record["source_file"],
        "occurred_at": occurred or None,
    }
