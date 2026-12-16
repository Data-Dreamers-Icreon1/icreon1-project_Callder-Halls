"""Which drawing stands for a word (asked by Prithvi on November 28, 2026: "put phone symbols, email symbols, note
symbols, so that it is not description").

Python decides, React draws (rule 31): a page never chooses a drawing from a word it reads. Each function here gives
the name of one drawing of the icon set (web/src/ui/Icons.tsx, `ICONS`) for a field a view already has, and the view
sends it as `icon` beside the word. A drawing is never the only carrier of a fact: the word stays beside it, or is its
accessible name and tooltip (rule 29). A name the set does not hold draws nothing, and `tests/test_icons.py` holds
every name here against the set.
"""

from __future__ import annotations

# The trend the rules gave (calder_abm, `trend`).
TREND = {"Progressing": "trend-up", "Steady": "trend-flat", "Slowing": "trend-down", "Stalled": "stalled", "Unclear": "info"}
# How many of the three bars are filled (dashboard/ui.py, CONFIDENCE_DOTS).
CONFIDENCE = {"High": "confidence-3", "Medium": "confidence-2", "Low": "confidence-1", "Insufficient evidence": "confidence-0"}
# A step's channel, as the playbook writes it (config/playbook.yaml).
CHANNEL = {"Email": "mail", "Call": "phone", "Meeting": "meeting", "Internal": "building", "Letter": "letter", "Note": "note"}
# A record on the day-by-day card, by its kind (views/monday.py, record_kind).
RECORD = {"meeting": "meeting", "verbal_yes": "verbal-yes", "note": "note", "message": "message", "proposal": "proposal", "record": "record"}
# A record that names a deal, by the file it is read as (views/proof.py, DEAL_FILES).
DEAL = {"proposal": "proposal", "activity": "meeting", "note": "note"}
# The tabs of Background and proof, by key (views/proof.py, KEYS and WAY_KEY).
TAB = {
    "time_line": "calendar",
    "people": "people",
    "tone": "tone",
    "priority": "confidence-3",
    "how": "changed",
    "history": "record",
    "deals": "proposal",
    "facts": "check",
    "team": "note",
    "spend": "money",
    "forecast": "forecast",
    "way": "person",
}
# The company's actions, by key (views/account.py, ACTIONS).
ACTION = {"call": "prepare-call", "ask": "ask-ai", "write": "write-back", "notes": "note", "forecast": "forecast", "trained": "chart"}

# A dated record on the time line, by what the rules read in it (config/signal_model.yaml). The groups are by what a
# person would picture: a meeting, a paper, a check of the firm's own, a yes, a signature, a loss, a wait.
_SIGNALS = {
    "meeting": ["meeting_decider", "meeting_staff", "discovery_meeting", "orals_held", "meeting_cancelled", "webinar_attend", "event_attend", "roundtable_attend", "meeting_requested"],
    "proposal": ["proposal_sent", "rfp_received", "shortlist", "second_quote_received"],
    "guard": ["conflict_opened", "conflict_open", "conflict_cleared", "acceptance_opened", "acceptance_cleared", "acceptance_held", "independence_opened", "independence_cleared", "independence_blocked", "legal_review", "review_known"],
    "verbal-yes": ["verbal_yes", "need_confirmed", "budget_confirmed", "timeline_confirmed", "signature_date_known"],
    "signed": ["agreement_signed"],
    "lost": ["opportunity_lost", "lost_at_shortlist", "lost_at_orals", "negative_reply", "unsubscribe"],
    "wait": ["procurement_delay", "contracting_delay", "budget_freeze", "second_quote_required", "changed_priorities"],
    "mail": ["email_click", "email_open_human", "email_open_bot"],
    "letter": ["direct_mail"],
    "message": ["inbound_inquiry", "email_reply"],
    "outreach": ["outreach_sent", "ad_impression", "ad_click"],
    "web": ["website_visit", "content_download", "news_mention", "job_posting"],
    "money": ["billing_history"],
    "people": ["referral_received", "ai_referral_note", "competition_known"],
    "person": ["champion_left", "contact_left", "leadership_change", "champion_identified"],
    "record": ["crm_stage_claim"],
}
SIGNAL = {signal: icon for icon, signals in _SIGNALS.items() for signal in signals}

# Every name this module can send: the set must hold each one.
NAMES = sorted({*TREND.values(), *CONFIDENCE.values(), *CHANNEL.values(), *RECORD.values(), *DEAL.values(), *TAB.values(), *ACTION.values(), *SIGNAL.values(), "money", "tone", "record", "person", "note"})


def trend(value: str | None) -> str:
    return TREND.get(value or "", "")


def confidence(value: str | None) -> str:
    return CONFIDENCE.get(value or "", "")


def channel(value: str | None) -> str:
    return CHANNEL.get(value or "", "")


def record(kind: str | None) -> str:
    """A record of the day-by-day card: any kind the set has no drawing for is a row of a file."""
    return RECORD.get(kind or "", "record")


def deal(kind: str | None) -> str:
    return DEAL.get(kind or "", "record")


def signal(signal_type: str | None) -> str:
    """A dated record on the time line: a kind with no drawing of its own is a row of a file."""
    return SIGNAL.get(signal_type or "", "record")


def tab(key: str) -> str:
    return TAB.get(key, "")


def action(key: str) -> str:
    return ACTION.get(key, "")
