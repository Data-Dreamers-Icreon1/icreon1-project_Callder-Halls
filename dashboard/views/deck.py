"""Small helps for look B, "Command deck" (the owner's choice of November 30, 2026): a key for each word a page
colours, a figure as a number with its short label, and a company's heartbeat line.

Python decides, React draws (AGENTS.md rule 31): the page picks a colour by a key sent here, never by reading a word,
and draws the line from the days sent here, never from a count of its own. Nothing here decides anything: every key
names a word the rules or Today already wrote, and every number is one another page says. The short words are in
config/today.yaml (deck).
"""

from __future__ import annotations

from calder_abm.config_loader import load_all
from calder_abm.util import days_between

# A stage's key, for its colour and its place on a strip (the internal names stay as they are: AGENTS.md, Stages).
STAGE_KEYS = {
    "Target": "target",
    "Aware": "aware",
    "Interested": "interested",
    "Qualified Lead": "qualified",
    "Active Conversation": "discovery",
    "Proposal / RFP": "proposal",
    "Verbal Commitment": "verbal",
    "Signed Agreement": "signed",
    "Stalled": "stalled",
    "Lost": "lost",
}
# The rules' attention label as the kind of Today's heading it stands under (monday.kind_of): Act now is Act, Find out
# is Verify. The other labels (Nurture, Reduce spend, Won) are Hold on Today, whatever the company's stage.
ATTENTION_KINDS = {"Act now": "act", "Push": "push", "Find out": "find"}
# A trend's direction, for its glyph: the rules' own word decides it (dashboard/ui.py, TREND_LOOK).
TREND_KINDS = {"Progressing": "up", "Steady": "flat", "Slowing": "down", "Stalled": "stalled", "Unclear": "unclear"}
# How many of the three bars a confidence fills (dashboard/ui.py, CONFIDENCE_DOTS).
CONFIDENCE_LEVELS = {"High": 3, "Medium": 2, "Low": 1, "Insufficient evidence": 0}
# A marketing verdict's key (config/budget_rules.yaml writes the words).
VERDICT_KINDS = {"Increase": "increase", "Continue": "continue", "Reduce": "reduce", "Stop": "stop", "Insufficient evidence": "insufficient"}
# Known, Inferred, Unknown (rule 2), as a key.
LABEL_KINDS = {"Known": "known", "Inferred": "inferred", "Unknown": "unknown"}


def words() -> dict:
    """The short words of look B (config/today.yaml, deck). A word that is missing is named with its file."""
    return load_all()["today"]["deck"]


def stage_key(stage: str | None) -> str:
    """"verbal" for Verbal Commitment: the key a page colours a stage by; "" for a stage the rules do not know."""
    return STAGE_KEYS.get(stage or "", "")


def stage_rank(stage: str | None) -> int | None:
    """The stage's place on the way (config/stages.yaml, funnel_rank: 0 Target to 7 Signed); None for Stalled and
    Closed lost, which are not a step of the way."""
    found = load_all()["stage_by_id"].get(stage or "")
    rank = int(found["funnel_rank"]) if found else -1
    return rank if rank >= 0 else None


def stage_by_label() -> dict[str, str]:
    """{display label: internal name}, for a view that holds only a stage's label."""
    return {item["display"]: item["id"] for item in load_all()["stages"]["stages"]}


def attention_kind(attention: str | None) -> str:
    """The kind of Today's heading for one of the rules' attention labels, where the label alone decides it (Act now,
    Push, Find out); "rest" for every other label. A company's own kind is monday.kind_of, which also reads its stage
    (a stalled company is Revive)."""
    return ATTENTION_KINDS.get(attention or "", "rest")


def trend_kind(trend: str | None) -> str:
    return TREND_KINDS.get(trend or "", "")


def confidence_level(confidence: str | None) -> int | None:
    """3, 2, 1 or 0 bars; None when the rules gave no confidence."""
    return CONFIDENCE_LEVELS.get(confidence or "")


def verdict_kind(verdict: str | None) -> str:
    return VERDICT_KINDS.get(verdict or "", "")


def label_kind(label: str | None) -> str:
    return LABEL_KINDS.get(label or "", "")


def figure(key: str, n, short: str, **more) -> dict:
    """A number with the short label under it: {"key", "n", "short"} and whatever else the page says with it."""
    return {"key": key, "n": n, "short": short, **more}


def weeks() -> int:
    return int(words()["pulse_days"]) // 7


def quiet_label(days: int | None) -> str:
    """"days quiet" under the number ("day quiet" under 1)."""
    said = words()
    return said["quiet_day"] if days == 1 else said["quiet_days"]


def quiet_short(days: int | None) -> str:
    """"3d": the days quiet with their unit, for a company's line (config/today.yaml, quiet_short); "" when there is no
    number."""
    return "" if days is None else words()["quiet_short"].format(days=days)


def pulse_words() -> dict:
    """What the heartbeat line is called and what its two ends say: {"quiet", "quiet_info", "from", "to", "days"}."""
    said = words()
    span = weeks()
    return {
        "quiet": said["quiet"],
        "quiet_info": said["quiet_info"].format(weeks=span),
        "from": said["pulse_from"].format(weeks=span),
        "to": said["pulse_to"],
        "days": int(said["pulse_days"]),
    }


def pulse_name(line: list[list]) -> str:
    """The line in words, for a screen reader and a tooltip: on how many days there was a real step, and on how many
    another record. The same days the line draws."""
    said = words()
    span = weeks()
    if not line:
        return said["pulse_none"].format(weeks=span)
    steps = sum(1 for item in line if item[2])
    others = len({item[0] for item in line if not item[2]})
    return said["pulse_name"].format(weeks=span, steps=f"{steps} {'day' if steps == 1 else 'days'}", others=f"{others} {'day' if others == 1 else 'days'}")


def pulses(conn, account_ids: list[str], review: str, details: dict | None = None) -> dict[str, list[list]]:
    """{account_id: [[days_before_review, n_records, restarts_clock], ...]}: each company's records of the last
    pulse_days days, nearest first, one item for each day (two when a day holds both kinds).

    Only a record that had happened and had arrived by the review date (rule 5), and never a probable company match
    (rule 7). n_records counts records, not what the rules read in them: a meeting that is also a verbal yes is one.
    restarts_clock is the rules' own test (calder_abm.stages._resets: a reply, a click, an event, a meeting, a proposal
    step or a verbal yes that counts for the stage), asked of the same records the stored quiet_days counted: when a
    company has more than one opportunity, those of the one the rules speak of and those that name none. So the
    nearest day that restarts the clock is the company's quiet_days, the number "Days quiet" says. A day's other
    records (the firm's own outreach, a note, a CRM claim) restart nothing. Nothing is judged and nothing is stored.
    details: queries.assessment_details for the date, when the caller has read it already."""
    from calder_abm.stages import _resets, _visible
    from dashboard.queries import assessment_details

    out: dict[str, list[list]] = {account_id: [] for account_id in account_ids}
    if not account_ids:
        return out
    cfg = load_all()
    from datetime import date, timedelta

    span = int(words()["pulse_days"])
    first = (date.fromisoformat(review[:10]) - timedelta(days=span)).isoformat()
    details = assessment_details(conn, review) if details is None else details
    many = {row["account_id"] for row in conn.execute("SELECT account_id FROM opportunities GROUP BY account_id HAVING COUNT(*) > 1")}
    days: dict[str, dict[tuple[int, bool], set]] = {account_id: {} for account_id in account_ids}
    ids = list(account_ids)
    for start in range(0, len(ids), 500):
        chunk = ids[start : start + 500]
        rows = conn.execute(
            f"""
            SELECT signal_id, account_id, record_id, opportunity_id, signal_type, occurred_at, received_at, role, match_confidence, counts_for_stage
            FROM signals
            WHERE account_id IN ({', '.join('?' for _ in chunk)}) AND match_confidence = 'confident'
              AND occurred_at IS NOT NULL AND occurred_at != ''
              AND substr(occurred_at, 1, 10) <= ? AND substr(occurred_at, 1, 10) >= ?
            """,
            (*chunk, review, first),
        )
        for row in rows:
            signal = dict(row)
            if not _visible(signal, review):
                continue
            ago = days_between(signal["occurred_at"], review)
            if ago > span:
                continue
            account_id = signal["account_id"]
            primary = (details.get(account_id) or {}).get("primary_opportunity_id")
            counted = not (account_id in many and primary and signal["opportunity_id"] and signal["opportunity_id"] != primary)
            restarts = bool(counted and _resets(signal, cfg))
            record = signal["record_id"] if signal["record_id"] is not None else f"s{signal['signal_id']}"
            days[account_id].setdefault((ago, restarts), set()).add(record)
    for account_id, found in days.items():
        # a record that restarts the clock is counted once, on that side: what else the rules read in it adds no dot
        line = []
        for ago in sorted({key[0] for key in found}):
            steps = found.get((ago, True), set())
            others = found.get((ago, False), set()) - steps
            if steps:
                line.append([ago, len(steps), True])
            if others:
                line.append([ago, len(others), False])
        out[account_id] = line
    return out
