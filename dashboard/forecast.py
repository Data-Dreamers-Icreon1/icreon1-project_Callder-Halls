"""The forecast: will a company with an open opportunity sign within the next six months? A small model learned from
past sales.

Prithvi's decision of November 27, 2026 ("it will be a forecast option, that's all, nothing else"). It is the one
forecast in the tool (AGENTS.md rules 1 and 34). It is learned from what happened to the companies in this list, never
from the stage labels' percentages (config/stages.yaml), and it decides nothing: no stage, trend, confidence, step,
priority, order of work or other page reads it, and it is stored nowhere. It is learned from the list the first time a
page needs it, and kept in memory for that list file and that date only.

How it learns (the numbers, the kinds of record and every word are in config/forecast.yaml):
- An opportunity is open from the day its first CRM record counted until a signing or a loss of that opportunity
  counted. A company's later opportunity starts afresh: it reads only what came in after the earlier one ended.
- Every 14 days of an open opportunity is one moment. At each moment only what was on the record then is read: a
  record counts once it had happened and had arrived (rule 5), only a confident company match counts (rule 7), and the
  firm's own outreach and ads (rule 6), a program's records (rule 4) and the tone (rule 14) are never read. Time since
  something is measured from the day it happened.
- The question each moment answers: did the company sign within the next 180 days? Only a moment whose whole 180 days
  had passed by the review date is learned from, so nothing after the review date is ever used, not even to learn,
  and a quick answer is not kept while a slow one is dropped.
- The model is a logistic regression on ten inputs, its weights pulled towards zero for a steadier fit, fitted with
  numpy (no new package) by Newton's method, so the same list always gives the same answer.
- Its tests: past moments of companies it had not seen (the companies in five groups, each forecast by a model that
  never saw it); and forward, on the date six months before, learning only from what was on the record then.
"""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import date, timedelta

import numpy as np

from calder_abm.config_loader import load_all
from dashboard import access, ui

INPUTS = ["since_step", "since_client", "discovery", "deciders", "need", "proposal", "verbal", "checks", "setbacks", "client"]
_KEPT: dict[tuple, dict] = {}  # what was learned, by list file, its size and time, the date and the settings
_READ: dict = {}  # the list's records as the last open connection read them, one list at a time (see _records)


def settings(cfg: dict | None = None) -> dict:
    return (cfg or load_all())["forecast"]


def _day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------- what was on the record, and when


def _records(conn) -> list[tuple[str, str, date, date, str]]:
    """Every record of the list that can count on some date, in the order the list holds them: (company, kind, the
    day it happened, the day it arrived, opportunity). A record with no readable day, and a probable company match
    (rule 7), counts on no date and is left out. Read once for an open list (a file) and kept while it stays open and
    unchanged: one page may ask what was on the record on hundreds of earlier dates (How the leader works looks back
    at every finished sale), and reading the whole list again for each date took seconds. Which of them a date reads
    is still asked for each date (history, below), so nothing it answers changes."""
    found = conn.execute("PRAGMA database_list").fetchone()
    path = found["file"] if found is not None and found["file"] else ""
    state = None
    if path and os.path.exists(path):
        info = os.stat(path)
        # the list as this open connection holds it: the connection, the file's time and size, and the connection's
        # own count of changes (rows it wrote itself)
        state = (id(conn), path, info.st_mtime_ns, info.st_size, conn.total_changes)
        kept = _READ.get("kept")
        if kept is not None and kept[0] == state:
            return kept[1]
    out = []
    for row in conn.execute(
        "SELECT account_id, opportunity_id, signal_type, occurred_at, received_at, match_confidence FROM signals WHERE account_id IS NOT NULL AND account_id != ''"
    ):
        happened, arrived = _day(row["occurred_at"]), _day(row["received_at"])
        if not happened or not arrived or row["match_confidence"] == "probable":
            continue
        out.append((row["account_id"], row["signal_type"], happened, arrived, row["opportunity_id"] or ""))
    if state is not None:
        _READ["kept"] = (state, out)
    return out


def history(conn, review: str, conf: dict) -> dict:
    """Every company's opportunities as known on the review date:
    {account_id: [{"opportunity", "start" (the day it opened), "known" (the day that counted), "records": [(kind,
    happened, counted)], "bills": [happened], "end": counted day or None, "ended": "signed" | "lost" | ""}]},
    each company's opportunities in the order they opened. Nothing that happened or arrived after the date is read."""
    on = _day(review)
    rows: dict[str, list[tuple[str, date, date, str]]] = defaultdict(list)
    for account_id, kind, happened, arrived, opportunity in _records(conn):
        if happened > on or arrived > on:
            continue
        rows[account_id].append((kind, happened, max(happened, arrived), opportunity))
    signed, lost, bills = set(conf["signed"]), set(conf["lost"]), set(conf["bills"])
    out: dict[str, list[dict]] = {}
    for account_id, mine in rows.items():
        mine.sort(key=lambda item: (item[2], item[1], item[0]))
        opened: dict[str, tuple[date, date]] = {}
        for kind, happened, counted, opportunity in mine:
            if kind == conf["opens"] and opportunity and opportunity not in opened:
                opened[opportunity] = (happened, counted)
        sales = []
        for opportunity, (start, known) in sorted(opened.items(), key=lambda item: (item[1][0], item[0])):
            ends = [(counted, "signed" if kind in signed else "lost") for kind, _happened, counted, owner in mine if (kind in signed or kind in lost) and owner == opportunity]
            end, ended = min(ends) if ends else (None, "")
            sales.append({"opportunity": opportunity, "start": start, "known": known, "end": end, "ended": ended})
        # an outcome that names no opportunity ends one only: the latest opened that was open when it counted (an
        # earlier end of its own stands; a later one of its own is overtaken), so a later record never reopens a sale
        for kind, _happened, counted, owner in mine:
            if owner or not (kind in signed or kind in lost):
                continue
            open_then = [sale for sale in sales if sale["known"] <= counted and (sale["end"] is None or sale["end"] > counted)]
            if open_then:
                open_then[-1]["end"], open_then[-1]["ended"] = counted, "signed" if kind in signed else "lost"
        for index, sale in enumerate(sales):
            # a record that names another opportunity is not read; a later opportunity reads only what came in after
            # the company's earlier ones had ended
            before = [other["end"] for other in sales[:index] if other["end"] is not None and other["end"] <= sale["known"]]
            after = max(before) if before else None
            sale["records"] = [(kind, happened, counted) for kind, happened, counted, owner in mine if owner in ("", sale["opportunity"]) and (after is None or counted > after)]
            sale["bills"] = [(happened, counted) for kind, happened, counted, _owner in mine if kind in bills]
        if sales:
            out[account_id] = sales
    return out


def inputs(sale: dict, moment: date, conf: dict) -> list[float]:
    """The ten inputs at one moment, from the records that counted by then. Each is cut at its ceiling. Time since
    something is measured from the day it happened."""
    known = [(kind, happened) for kind, happened, counted in sale["records"] if counted <= moment]
    kinds = Counter(kind for kind, _happened in known)

    def has(group: str) -> float:
        return float(any(kinds[kind] for kind in conf[group]))

    def since(group: str) -> float:
        last = max([happened for kind, happened in known if kind in set(conf[group]) and happened >= sale["start"]] + [sale["start"]])
        return min(max((moment - last).days, 0) / 30, conf["months_cap"]) / conf["months_scale"]

    open_checks = sum(max(0, kinds[opens] - kinds[clears]) for opens, clears in conf["checks"])
    recent = moment - timedelta(days=int(conf["client_recent_days"]))
    return [
        since("step_forward"),
        since("client_took_part"),
        has("discovery"),
        min(sum(kinds[kind] for kind in conf["decision_maker"]), conf["deciders_cap"]) / conf["deciders_cap"],
        has("need"),
        has("proposal"),
        has("verbal"),
        min(open_checks, conf["checks_cap"]) / conf["checks_cap"],
        min(sum(kinds[kind] for kind in conf["setbacks"]), conf["setbacks_cap"]) / conf["setbacks_cap"],
        float(any(recent <= happened <= moment and counted <= moment for happened, counted in sale["bills"])),
    ]


def moments(sales: dict, review: str, conf: dict) -> list[tuple[str, date, list[float], int]]:
    """Every moment whose whole horizon had passed by the review date: (company, moment, inputs, 1 if that opportunity
    was signed within the horizon, else 0). A later moment is left out even when its answer is already known (a quick
    signing, a loss): keeping only those would keep the quick answers and drop the slow ones, and tilt what it learns."""
    on = _day(review)
    horizon = timedelta(days=int(conf["horizon_days"]))
    step = timedelta(days=int(conf["snapshot_every_days"]))
    out = []
    for account_id in sorted(sales):
        for sale in sales[account_id]:
            moment = sale["known"]
            while moment + horizon <= on:
                if sale["end"] is not None and sale["end"] <= moment:
                    break
                answer = 1 if sale["ended"] == "signed" and sale["end"] <= moment + horizon else 0
                out.append((account_id, moment, inputs(sale, moment, conf), answer))
                moment += step
    return out


def open_sale(sales: list[dict] | None) -> dict | None:
    """The company's opportunity to forecast: the latest one that is still open, if any."""
    found = [sale for sale in sales or [] if sale["end"] is None]
    return found[-1] if found else None


def status(sales: list[dict] | None) -> str:
    """open, signed, lost, or none (no opportunity), as known on the review date: an open opportunity first, else how
    the latest one ended."""
    if not sales:
        return "none"
    if open_sale(sales) is not None:
        return "open"
    return sales[-1]["ended"]


# ----------------------------------------------------------------------------- the model


def fit(x: np.ndarray, y: np.ndarray, shrink: float) -> np.ndarray:
    """A logistic regression by Newton's method, its weights (not the base) pulled towards zero by `shrink`."""
    xb = np.hstack([np.ones((len(x), 1)), x])
    pull = np.full(xb.shape[1], float(shrink))
    pull[0] = 1e-6  # the base is barely pulled: only so that a group with one answer cannot run off
    weights = np.zeros(xb.shape[1])
    for _ in range(100):
        chance = 1 / (1 + np.exp(-(xb @ weights)))
        slope = xb.T @ (chance - y) + pull * weights
        curve = (xb.T * (chance * (1 - chance))) @ xb + np.diag(pull)
        move = np.linalg.solve(curve, slope)
        weights = weights - move
        if np.abs(move).max() < 1e-10:
            break
    return weights


def chance(weights: np.ndarray, x: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(np.hstack([np.ones((len(x), 1)), x]) @ weights)))


def test(rows: list, conf: dict) -> dict:
    """Each company forecast by a model that never saw it: the companies in their order of id, in `test_rounds`
    groups. Said in three bands of the chance given, cut where the page's rounded words change, and as how often a
    moment that led to a signing was given a higher chance than one that did not."""
    companies = sorted({row[0] for row in rows})
    group = {account_id: index % int(conf["test_rounds"]) for index, account_id in enumerate(companies)}
    x = np.array([row[2] for row in rows])
    y = np.array([row[3] for row in rows], dtype=float)
    out = np.zeros(len(rows))
    which = np.array([group[row[0]] for row in rows])
    for round_ in range(int(conf["test_rounds"])):
        seen, unseen = which != round_, which == round_
        if unseen.any():
            out[unseen] = chance(fit(x[seen], y[seen], conf["shrink"]), x[unseen])
    low, high = conf["bands"]
    bands = []
    for lo, hi in ((0.0, low), (low, high), (high, 1.01)):
        inside = (out >= lo) & (out < hi)
        bands.append({"said": int(inside.sum()), "signed": int(y[inside].sum())})
    signed, not_signed = out[y == 1], out[y == 0]
    order = float(((signed[:, None] > not_signed[None, :]).mean() + 0.5 * (signed[:, None] == not_signed[None, :]).mean())) if len(signed) and len(not_signed) else 0.0
    return {"bands": bands, "order": order}


def learn(conn, review: str, cfg: dict | None = None) -> dict:
    """What the model learned from the list on this date, and its test. Kept in memory for this list file and date."""
    conf = settings(cfg)
    found = conn.execute("PRAGMA database_list").fetchone()
    path = found["file"] if found is not None and found["file"] else ""
    key = None
    if path and os.path.exists(path):
        info = os.stat(path)
        key = (path, info.st_mtime_ns, info.st_size, review, json.dumps(conf, sort_keys=True, default=str))
        kept = _KEPT.get(key)
        if kept is not None:
            return kept
    sales = history(conn, review, conf)
    rows = moments(sales, review, conf)
    signed = len({row[0] for row in rows if row[3] == 1})
    learned: dict = {"sales": sales, "moments": len(rows), "companies": len({row[0] for row in rows}), "signed": signed, "enough": signed >= int(conf["min_signed"])}
    if learned["enough"]:
        x = np.array([row[2] for row in rows])
        y = np.array([row[3] for row in rows], dtype=float)
        learned["weights"] = fit(x, y, conf["shrink"])
        learned["average"] = x.mean(axis=0)
        learned["seen"] = x.max(axis=0) > 0  # an input no learned moment had cannot be weighed
        learned["test"] = test(rows, conf)
    if key is not None:
        if len(_KEPT) > 16:
            _KEPT.clear()
        _KEPT[key] = learned
    return learned


def chances(conn, review: str, account_ids: list[str] | None = None, cfg: dict | None = None) -> dict[str, float]:
    """The chance of each company with an open opportunity on the review date (all of them, or these), to sign within
    the horizon."""
    conf = settings(cfg)
    learned = learn(conn, review, cfg)
    if not learned["enough"]:
        return {}
    on = _day(review)
    wanted = [account_id for account_id in (account_ids if account_ids is not None else sorted(learned["sales"])) if open_sale(learned["sales"].get(account_id)) is not None]
    if not wanted:
        return {}
    x = np.array([inputs(open_sale(learned["sales"][account_id]), on, conf) for account_id in wanted])
    return {account_id: float(value) for account_id, value in zip(wanted, chance(learned["weights"], x))}


# ----------------------------------------------------------------------------- in words, for the company's page


def _ago(days: int) -> str:
    if days < 45:
        return f"{days} {'day' if days == 1 else 'days'}"
    return f"{int(days / 30 + 0.5)} months"


def _reason(name: str, sale: dict, moment: date, conf: dict) -> str:
    words = conf["words"]
    known = [(kind, happened) for kind, happened, counted in sale["records"] if counted <= moment]
    kinds = Counter(kind for kind, _happened in known)
    if name in ("since_step", "since_client"):
        group = "step_forward" if name == "since_step" else "client_took_part"
        days = [happened for kind, happened in known if kind in set(conf[group]) and happened >= sale["start"]]  # as the input reads it
        if days:
            gap = (moment - max(days)).days
            return words[f"{name}_today"] if gap < 1 else words[name].format(ago=_ago(gap))
        gap = (moment - sale["start"]).days
        return words[f"{name}_none_today"] if gap < 1 else words[f"{name}_none"].format(ago=_ago(gap))
    if name in ("deciders", "checks", "setbacks"):
        if name == "deciders":
            count = sum(kinds[kind] for kind in conf["decision_maker"])
        elif name == "checks":
            count = sum(max(0, kinds[opens] - kinds[clears]) for opens, clears in conf["checks"])
        else:
            count = sum(kinds[kind] for kind in conf["setbacks"])
        return words[f"{name}_none"] if count == 0 else words[f"{name}_one"] if count == 1 else words[f"{name}_many"].format(n=count)
    if name == "client":
        recent = moment - timedelta(days=int(conf["client_recent_days"]))
        return words["client_yes" if any(recent <= happened <= moment and counted <= moment for happened, counted in sale["bills"]) else "client_no"]
    return words[f"{name}_yes" if any(kinds[kind] for kind in conf[name]) else f"{name}_no"]


def _named(conn, opportunity: str, review: str) -> str:
    """An opportunity as the company's page names it elsewhere (the Deals tab, How we got here): the name on its
    latest row of the deal file by the review date that has one, then its id. Text from a file: the pages draw it
    as text (rule 16)."""
    from dashboard.queries import deal_file_rows

    name = next((item["name"] for item in reversed(deal_file_rows(conn, [opportunity], review)) if item["name"]), "")
    return f"{name} ({opportunity})" if name else opportunity


def _expected(total: float, words: dict) -> str:
    return words["expected_few"] if total < 0.5 else words["expected_about"].format(n=int(total + 0.5))


def _companies(count: int) -> str:
    return f"{count} {'company' if count == 1 else 'companies'}"


def forward(conn, review: str, cfg: dict | None = None) -> dict | None:
    """The forward check: on the date one horizon before the review date, learning only from what was on the record
    then, the chances it gave the companies with an open opportunity, added up, and how many of those opportunities
    were signed in the horizon after (as known on the review date). None when that date had too little history."""
    conf = settings(cfg)
    then = (_day(review) - timedelta(days=int(conf["horizon_days"]))).isoformat()
    given = chances(conn, then, None, cfg)
    if not given:
        return {"day": then, "count": 0, "expected": 0.0, "signed": 0, "enough": False}
    now = learn(conn, review, cfg)["sales"]
    earlier = learn(conn, then, cfg)["sales"]
    signed = 0
    for account_id in given:
        opportunity = open_sale(earlier[account_id])["opportunity"]
        later = next((sale for sale in now.get(account_id, []) if sale["opportunity"] == opportunity), None)
        if later is not None and later["ended"] == "signed" and later["end"] <= _day(review):
            signed += 1
    return {"day": then, "count": len(given), "expected": sum(given.values()), "signed": signed, "enough": True}


def company(conn, row: dict, review: str, user: dict | None = None, cfg: dict | None = None) -> dict:
    """The Forecast of one company's page (an action at the top; a tab on the earlier dashboard): its chance, which opportunity it speaks of when the company has more
    than one, what moved it most, the person's own companies added up (and the practice's, for a role that sees the
    practice's totals), how it was made, and its tests. Every word is from config/forecast.yaml. Nothing is stored."""
    conf = settings(cfg)
    words = conf["words"]
    name = row["account_name"]
    out: dict = {
        "title": words["title"], "tag": words["tag"], "line": "", "empty": "", "which": "", "moved_title": words["moved_title"], "moved": [],
        "moved_note": "", "unseen": [], "totals_title": "", "totals": [], "not": words["not"], "forward": "", "how_title": words["how_title"], "how": [],
    }
    learned = learn(conn, review, cfg)
    months = int(int(conf["horizon_days"]) / 30 + 0.5)
    if not learned["enough"]:
        return out | {"empty": words["too_little"].format(signed=_companies(learned["signed"]), months=months, need=conf["min_signed"]), "how_title": ""}
    on = _day(review)
    by = ui.long_date((on + timedelta(days=int(conf["horizon_days"]))).isoformat())
    low, high = conf["bands"]
    lo, hi = int(low * 10 - 0.5 + 1e-9), int(high * 10 + 0.5 + 1e-9)  # the last rounded word under each cut, and the first over it
    tested = learned["test"]
    bands = tested["bands"]
    checked = forward(conn, review, cfg)
    out["how"] = [
        words["made"].format(companies=learned["companies"], every=conf["snapshot_every_days"], moments=f"{learned['moments']:,}", months=months),
        words["tested"].format(rounds=conf["test_rounds"], lo=lo, m1=lo + 1, m2=hi - 1, hi=hi, months=months, a=bands[0]["signed"], b=bands[0]["said"], c=bands[1]["signed"], d=bands[1]["said"], e=bands[2]["signed"], f=bands[2]["said"]),
        words["order"].format(auc=int(tested["order"] * 100 + 0.5)),
    ]
    # the check forward is said beside "can be wrong", not folded: it is how it did on what came after
    out["forward"] = (
        words["forward"].format(day=ui.long_date(checked["day"]), count=checked["count"], expected=_expected(checked["expected"], words), months=months, signed=checked["signed"])
        if checked["enough"]
        else words["forward_none"].format(day=ui.long_date(checked["day"]))
    )
    every = chances(conn, review, None, cfg)
    sales = learned["sales"].get(row["account_id"])
    state = status(sales)
    if sales and len(sales) > 1:
        # more than one opportunity on the record by this date (Lantern & Coe): the tab says which one it speaks of,
        # so it reads as one with the Deals tab, which shows each deal with its own records
        spoken = open_sale(sales) or sales[-1]
        out["which"] = words["which_open" if state == "open" else "which_ended"].format(named=_named(conn, spoken["opportunity"], review))
    if state != "open":
        out["empty"] = words[{"none": "no_sale", "signed": "signed", "lost": "lost"}[state]].format(company=name)
    else:
        sale = open_sale(sales)
        value = every[row["account_id"]]
        key = "chance_low" if value < 0.05 else "chance_high" if value > 0.95 else "chance"
        out["line"] = words[key].format(n=max(1, min(9, int(value * 10 + 0.5))), company=name, day=by)
        here = np.array(inputs(sale, on, conf))
        effects = learned["weights"][1:] * (here - learned["average"])
        order = sorted(range(len(INPUTS)), key=lambda index: (-abs(effects[index]), index))
        for index in [index for index in order if abs(effects[index]) >= float(conf["min_effect"])][: int(conf["shown_reasons"])]:
            out["moved"].append({"text": _reason(INPUTS[index], sale, on, conf), "effect": words["raises"] if effects[index] > 0 else words["lowers"], "key": INPUTS[index]})
        if out["moved"]:
            out["moved_note"] = words["moved_note"]
        # on this company's record, but on no moment it learned from: said, never weighed in silence
        out["unseen"] = [words["unseen"].format(what=words[f"{INPUTS[index]}_what"]) for index in range(len(INPUTS)) if here[index] > 0 and not learned["seen"][index] and f"{INPUTS[index]}_what" in words]
    if user is not None and not access.sees_practice(user):
        # the test, the check forward and how it was made count the whole practice: only for a role that sees its totals
        out["how"], out["how_title"], out["forward"] = [], "", ""
    if user is not None:
        # added up: the person's own companies, and the whole practice for a role that sees the practice's totals.
        # Counts only: another leader's company is never named (rules 13 and 27).
        practice = words["practice"].format(count=len(every), expected=_expected(sum(every.values()), words), day=by)
        if access.scope(user) == "all":
            out["totals_title"], out["totals"] = words["practice_title"], [practice]
        elif access.scope(user) == "own":
            # their own: the owner on file is them. A company they open only because they cover for its owner on this
            # date (dashboard/access.py) stays its owner's, and is not added to theirs: a sum cannot say whose each
            # company is, as every page does for a covered company. So a cover never changes "Your companies", as it
            # never changes the person's handover sheet; the covered company's own forecast is on its own page.
            listed = [dict(item) for item in conn.execute("SELECT account_id, owner FROM accounts")]
            mine = {item["account_id"] for item in access.visible(user, listed, review) if not access.covered_owner(user, item, review)}
            own = {account_id: value for account_id, value in every.items() if account_id in mine}
            out["totals_title"] = words["totals_title"]
            if len(own) > 1:
                out["totals"].append(words["mine_many"].format(count=len(own), expected=_expected(sum(own.values()), words), day=by))
            else:
                out["totals"].append(words["mine_one"] if own else words["mine_none"])
            if access.sees_practice(user):
                out["totals"].append(practice)
    return out
