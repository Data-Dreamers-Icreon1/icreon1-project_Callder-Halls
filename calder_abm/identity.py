"""Link each row to a company. Probable links stay linked and are marked probable.

A row whose company name is not exactly a name on the list but is linked to one (the same name apart from case,
punctuation or Inc, Corp, Ltd; or the same email domain) is linked as before, and logged (NAME_READ_AS), so it is
never joined in silence (AGENTS.md rule 10). How names are matched is the owner's decision and is not changed here.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from calder_abm.config_loader import load_all
from calder_abm.db import insert_many
from calder_abm.util import dumps, email_domain, is_blank, loads, name_score, norm_name

# The sizes on a target list, written as an export writes them: 2400, "2,400", "$1,200,000,000", "1.2B".
_SIZE = re.compile(r"^(?:usd|us\$|\$)?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*([kmb])?\s*(?:usd)?$", re.IGNORECASE)
_SIZES = (("annual_revenue", "annual revenue"), ("employee_count", "employee count"), ("tech_budget", "technology budget"))


def off_list_id(key: str, taken: set[str]) -> str:
    """The id of a company off the list that an added file names: worked out from its name alone (as norm_name
    reads it), so the same company has the same id in every build, whatever else is added or taken off, and in
    whatever order. Six characters; one more for each id already taken."""
    import hashlib

    digest = hashlib.sha256(key.encode("utf-8")).hexdigest().upper()
    size = 6
    while f"OFF-{digest[:size]}" in taken and size < len(digest):
        size += 1
    return f"OFF-{digest[:size]}"


def run(conn, kept_ids: dict[str, str] | None = None) -> None:
    """kept_ids: for the one account list (dashboard/book.py): the ids the demonstration gave its companies off
    the list, by name as norm_name reads it. Those companies keep them, and every other company off the list gets
    an id worked out from its name (off_list_id). Without it (the demonstration, a data set alone) the companies
    off the list are numbered OFF-001, OFF-002 in the order of their names, as the answer key knows them."""
    cfg = load_all()
    scenario = cfg["scenario"]
    identity = scenario["identity"]
    probable_min = float(identity["probable_min"])
    review_min = float(identity["review_min"])
    personal = set(identity["personal_domains"])
    isp = set(identity["isp_domains"])
    blocked_domains = personal | isp
    off_types = set(scenario["off_list_record_types"])
    alias_map = {}
    for label, aliases in cfg["source_mappings"]["relationship_aliases"].items():
        for alias in aliases:
            alias_map[str(alias).strip().lower()] = label.lower()

    records = [dict(row) for row in conn.execute("SELECT * FROM records ORDER BY record_id")]
    accounts = []
    aliases = []
    matches = []
    contacts = []
    issues = []
    by_norm = {}
    by_domain = {}

    def add_account(account: dict, alias_name: str, confidence: str) -> None:
        accounts.append(account)
        key = norm_name(account["account_name"])
        if key:
            by_norm[key] = account
        if account.get("domain"):
            by_domain[account["domain"].lower()] = account
        if alias_name:
            aliases.append(
                {
                    "account_id": account["account_id"],
                    "alias": alias_name,
                    "confidence": confidence,
                }
            )

    for record in records:
        if record["record_type"] != "target_account":
            continue
        attrs = loads(record["attributes_json"])
        relationship = alias_map.get((attrs.get("relationship_raw") or "").strip().lower(), "unknown")
        account = {
            "account_id": attrs.get("source_account_id") or f"ROW-{record['record_id']}",
            "account_name": record["account_name"],
            "domain": (record.get("domain") or "").lower() or None,
            "tier": attrs.get("tier") or "",
            "relationship": relationship,
            "on_target_list": 1,
            "industry": attrs.get("industry") or "",
            "annual_revenue": _opt_int(attrs.get("annual_revenue")),
            "employee_count": _opt_int(attrs.get("employee_count")),
            "geography": attrs.get("geography") or "",
            "tech_budget": _opt_int(attrs.get("tech_budget")),
            "company_size": attrs.get("company_size") or "",
            "created_from": "target_list",
            # Who looks after the company at the firm, as written on the target list. Never guessed.
            "owner": (attrs.get("owner") or "").strip(),
        }
        for field, label in _SIZES:  # a size that is written but cannot be read is left blank, and said (rule 10)
            if not is_blank(attrs.get(field)) and account[field] is None:
                issues.append(_dq(record, "UNREADABLE_PROFILE", f"The {label} '{str(attrs.get(field)).strip()}' of {record['account_name']} could not be read as a number. It was left blank."))
        add_account(account, record["account_name"], "confident")
        matches.append(_match(record["record_id"], account["account_id"], "target_list", "confident", 1.0, "On the target list."))

    pending = []
    # The closest company to each name, worked out once: the companies above do not change while the rows below are
    # matched (a company off the list is added only after them), so a name met again has the same closest company and
    # the same score. Before, every row was compared with every company: 8,280 comparisons for 6 names in the demo.
    closest: dict = {}
    for record in records:
        if record["record_type"] == "target_account":
            continue
        domain = email_domain(record.get("email"))
        named = norm_name(record.get("account_name"))
        if domain in blocked_domains and not named:
            code = "UNMATCHED_ISP" if domain in isp else "UNMATCHED_PERSONAL_EMAIL"
            detail = "A personal or internet-provider email was left unmatched."
            if domain in isp:
                detail = "An internet-provider email was left unmatched."
            elif domain in personal:
                detail = "A personal email was left unmatched."
            issues.append(_dq(record, code, detail))
            matches.append(_match(record["record_id"], None, "unmatched", "unmatched", 0, detail))
            continue
        found = _find(record, by_norm, by_domain, blocked_domains, probable_min, review_min, closest)
        if found["confidence"] in {"confident", "probable"}:
            matches.append(_match(record["record_id"], found["account_id"], found["method"], found["confidence"], found["score"], found["detail"]))
            if found["confidence"] == "confident" and read_as(record.get("account_name"), found["account_name"]):
                issues.append(_dq(record, "NAME_READ_AS", read_as(record.get("account_name"), found["account_name"])))
            if found["confidence"] == "probable":
                aliases.append({"account_id": found["account_id"], "alias": record.get("account_name") or "", "confidence": "probable"})
                issues.append(_dq(record, "FUZZY_NAME", found["detail"]))
            if record["record_type"] != "client_reply":  # read for tone only; it adds no contact
                _remember_contact(contacts, found["account_id"], record)
            continue
        if found["confidence"] == "review":
            matches.append(_match(record["record_id"], None, "review", "review", found["score"], found["detail"]))
            issues.append(_dq(record, "NEEDS_REVIEW", found["detail"]))
            continue
        if record["record_type"] in off_types and named:
            pending.append(record)
        else:
            matches.append(_match(record["record_id"], None, "unmatched", "unmatched", found["score"], "No company match."))
            written = (record.get("account_name") or "").strip()
            if written and not named:
                # a name in letters the matching does not read (it reads a to z and 0 to 9): never joined in silence
                issues.append(_dq(record, "UNMATCHED", f"The company name '{written}' has no letter or digit the matching reads (a to z, 0 to 9), so the row was not linked to a company."))
            elif named or record.get("email"):
                issues.append(_dq(record, "UNMATCHED", "This row could not be linked to a company."))

    grouped = {}
    for record in pending:
        grouped.setdefault(norm_name(record.get("account_name")), []).append(record)
    taken = {account["account_id"] for account in accounts} | set((kept_ids or {}).values())
    for index, key in enumerate(sorted(grouped), start=1):
        sample = grouped[key][0]
        if kept_ids is None:
            off_id = f"OFF-{index:03d}"
        else:  # before November 28, 2026 every build numbered them again: /accounts/OFF-002 became another company
            off_id = kept_ids.get(key) or off_list_id(key, taken)
        taken.add(off_id)
        account = {
            "account_id": off_id,
            "account_name": sample.get("account_name"),
            "domain": (sample.get("domain") or "").lower() or None,
            "tier": "Off-list",
            "relationship": "off_list",
            "on_target_list": 0,
            "industry": "",
            "annual_revenue": None,
            "employee_count": None,
            "geography": "",
            "tech_budget": None,
            "company_size": "",
            "created_from": "off_list",
            "owner": "",
        }
        add_account(account, sample.get("account_name") or "", "confident")
        for record in grouped[key]:
            matches.append(
                _match(
                    record["record_id"],
                    account["account_id"],
                    "off_list",
                    "confident",
                    1.0,
                    "This company was not on the original target list. The rows were linked together.",
                )
            )
            _remember_contact(contacts, account["account_id"], record)

    for record in records:
        if record["record_type"] != "contact":
            continue
        # Contacts already remembered when matched. Stale ones still need a quality note.
        attrs = loads(record["attributes_json"])
        if str(attrs.get("stale") or "") in {"1", "true", "yes"} or attrs.get("left_date"):
            issues.append(_dq(record, "STALE_CONTACT", "A CRM contact is stale or has left."))

    insert_many(conn, "accounts", accounts)
    insert_many(conn, "account_aliases", aliases)
    insert_many(conn, "identity_matches", matches)
    # Deduplicate contacts by account + name.
    unique = {}
    for contact in contacts:
        key = (contact["account_id"], (contact.get("person_name") or "").lower())
        if key[1] and key not in unique:
            unique[key] = contact
    insert_many(conn, "contacts", list(unique.values()))
    if issues:
        start = conn.execute("SELECT COALESCE(MAX(issue_id), 0) FROM data_quality_issues").fetchone()[0]
        for offset, issue in enumerate(issues, start=1):
            issue["issue_id"] = start + offset
        insert_many(conn, "data_quality_issues", issues)


def _opt_int(value):
    """A size as a whole number, or None when it is blank or is not a number."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(float(text))
    except (ValueError, OverflowError):
        pass
    match = _SIZE.fullmatch(text)
    if not match:
        return None
    try:
        amount = Decimal(match.group(1).replace(",", "") + (match.group(2) or ""))
    except InvalidOperation:
        return None
    return int(amount * {"k": 10**3, "m": 10**6, "b": 10**9}.get((match.group(3) or "").lower(), 1))


def _find(record, by_norm, by_domain, blocked_domains, probable_min, review_min, closest: dict | None = None) -> dict:
    """closest: the closest company and its score for each name already compared with by_norm, filled here; only
    for a by_norm that does not change between the calls that share it."""
    named = norm_name(record.get("account_name"))
    if named and named in by_norm:
        account = by_norm[named]
        return {"account_id": account["account_id"], "account_name": account["account_name"], "method": "exact_name", "confidence": "confident", "score": 1.0, "detail": "Exact company name."}
    domain = (record.get("domain") or "").lower()
    mail_domain = email_domain(record.get("email"))
    for candidate in (domain, mail_domain):
        if candidate and candidate not in blocked_domains and candidate in by_domain:
            account = by_domain[candidate]
            return {"account_id": account["account_id"], "account_name": account["account_name"], "method": "domain", "confidence": "confident", "score": 1.0, "detail": "Company email domain."}
    best = None
    best_score = 0.0
    if named and closest is not None and named in closest:
        best, best_score = closest[named]
    elif named:
        for key, account in by_norm.items():
            score = name_score(named, key)
            if score > best_score:
                best_score = score
                best = account
        if closest is not None:
            closest[named] = (best, best_score)
    if best and best_score >= probable_min:
        return {
            "account_id": best["account_id"],
            "account_name": best["account_name"],
            "method": "fuzzy_name",
            "confidence": "probable",
            "score": round(best_score, 3),
            "detail": f"Probable match to {best['account_name']} (score {best_score:.2f}).",
        }
    if best and best_score >= review_min:
        return {
            "account_id": None,
            "method": "review",
            "confidence": "review",
            "score": round(best_score, 3),
            "detail": f"Close to {best['account_name']} but not linked (score {best_score:.2f}).",
        }
    return {"account_id": None, "method": "none", "confidence": "unmatched", "score": round(best_score, 3), "detail": "No company match."}


def read_as(written: str | None, listed: str | None) -> str:
    """The sentence logged when a row names its company otherwise than the list does but is linked to it; "" when the
    names are the same (or the row names no company)."""
    written, listed = (written or "").strip(), (listed or "").strip()
    if not written or not listed or written == listed:
        return ""
    return f"'{written}' was read as {listed}."


def preview(rows: list[dict], targets: list[dict], cfg: dict | None = None) -> list[dict]:
    """How rows that are not on a target list would be linked to these target companies, by the same test as run():
    for each row {"account_name", "domain", "email"}, the target it is linked to ({"account_name", "owner", ...})
    and the confidence ("confident", "probable"), or None. Nothing is written; the screening of an added file uses it
    (dashboard/views/add_data.py), so it says before the file is added what run() will do."""
    cfg = cfg or load_all()
    identity = cfg["scenario"]["identity"]
    blocked = set(identity["personal_domains"]) | set(identity["isp_domains"])
    by_norm, by_domain, by_id = {}, {}, {}
    for index, target in enumerate(targets):
        account = {**target, "account_id": f"T{index}"}
        by_id[account["account_id"]] = target
        if norm_name(target.get("account_name")):
            by_norm[norm_name(target.get("account_name"))] = account
        if target.get("domain"):
            by_domain[str(target["domain"]).lower()] = account
    out = []
    for row in rows:
        if email_domain(row.get("email")) in blocked and not norm_name(row.get("account_name")):
            out.append({"target": None, "confidence": "unmatched"})
            continue
        found = _find(row, by_norm, by_domain, blocked, float(identity["probable_min"]), float(identity["review_min"]))
        linked = found["confidence"] in {"confident", "probable"}
        out.append({"target": by_id[found["account_id"]] if linked else None, "confidence": found["confidence"]})
    return out


def _remember_contact(contacts, account_id, record) -> None:
    if not record.get("person_name"):
        return
    attrs = loads(record["attributes_json"])
    from calder_abm.stages import is_decider
    from calder_abm.config_loader import load_all

    role = record.get("role") or ""
    contacts.append(
        {
            "account_id": account_id,
            "person_name": record.get("person_name"),
            "role": role,
            "email": record.get("email"),
            "decision_maker": 1 if is_decider(role, load_all()) else 0,
            "influential": 1 if str(attrs.get("influential") or "") in {"1", "true", "yes"} or is_decider(role, load_all()) else 0,
            "stale": 1 if str(attrs.get("stale") or "") in {"1", "true", "yes"} else 0,
            "left_date": attrs.get("left_date") or None,
            "seen_by_marketing": 0,
        }
    )


def _match(record_id, account_id, method, confidence, score, detail) -> dict:
    return {
        "record_id": record_id,
        "account_id": account_id,
        "method": method,
        "confidence": confidence,
        "score": score,
        "detail": detail,
    }


def _dq(record, code, detail) -> dict:
    return {
        "raw_id": record.get("raw_id"),
        "record_id": record.get("record_id"),
        "issue_code": code,
        "severity": "note",
        "detail": detail,
        "source_file": record.get("source_file"),
        "occurred_at": record.get("occurred_at"),
    }
