"""The trained model: which parts of the attention points went with a signing? Learned from this list's own history.

Prithvi's request of December 12, 2026, on the side branch trained-model ("extra, like forecast"; not joined to the
main project). The attention points (config/priority_rules.yaml) are written by hand. This model learns, from the same
list, how much each of their parts went with a signing, and puts what it learned beside the written points. It decides
nothing: no stage, trend, confidence, step, attention point, order of work or other page reads it, it calls no model
and it is stored nowhere. Its settings and every word are in config/trained_model.yaml.

How it learns:
- A moment is one open pursuit (a company not at Signed Agreement or Lost) on one review date of the list, read as the
  rules already read it on that date: its stage and the other parts of its attention points (the components the
  priority step wrote, so only records that had happened and arrived by then count: rule 5).
- The question each moment answers: was the company at Signed Agreement on the first review date at least
  `horizon_days` later? One question with one meaning: weekly review dates (the data packages) are days apart, and
  "by the next review date" would mix half a year with a few days and count the same companies again each week
  (tester's finding T2-01, December 12, 2026). A moment whose answer is not on a review date on or before the date the
  page shows is not learned from, so nothing after that date is used.
- The inputs are the parts of the attention points, one for each: the stage (one input for each open stage but the
  first, which is the starting point), the fee, a recent meeting, a quiet spell, the profile fields, the profile fit,
  room to grow, and each risk. A part seen on fewer moments than `min_rows`, or on more than `max_share` of them (it
  cannot be told apart from the rest), is not learned and keeps its written points.
- The model is the forecast's own logistic regression (dashboard/forecast.py `fit`), its weights pulled towards zero.
  Its weights are put on the written points' scale by one factor, the one that brings them closest to the written
  points (least squares), so the two columns can be read side by side. When that factor is not above zero the model
  orders the companies against the written points, and putting its weights on their scale would turn their signs
  round (T2-03): the part then says so and shows no learned points. With fewer than two parts learned there is
  nothing to compare (one part's learned points would always equal its written points), and it says that too.
- Its test: the companies split into `test_rounds` groups, each scored by a model that never saw it, and the written
  points (each moment's own attention points) scored the same way: of every pair of moments where one signed and one
  did not, how often each put the one that signed first. A group whose model could not be learned (no signing, or no
  company that did not sign, among the others) is left out of both scores.
"""

from __future__ import annotations

import json
import string
from datetime import date, timedelta

import numpy as np

from calder_abm.config_loader import SettingsError, load_all, no_match_text
from dashboard import access
from dashboard.forecast import fit

SIGNED, LOST = "Signed Agreement", "Lost"


def settings(cfg: dict | None = None) -> dict:
    return (cfg or load_all())["trained_model"]


def _parts(rules: dict) -> list[dict]:
    """Every part of the attention points the model can weigh, in the order the page lists them: {key, kind, written,
    unit}. `written` is the written points of one unit of the part; `unit` turns a component's points into its input."""
    stages = [stage for stage in rules["stage_points"] if stage not in (SIGNED, LOST)]
    base = int(rules["stage_points"][stages[0]])
    out = [{"key": f"stage:{stage}", "kind": "stage", "stage": stage, "written": int(rules["stage_points"][stage]) - base, "unit": 1} for stage in stages[1:]]
    for band in rules["fee_bands"]:
        out.append({"key": band["id"], "kind": "part", "written": int(band["points"]), "unit": int(band["points"])})
    out.append({"key": "PRI-RECENT", "kind": "part", "written": int(rules["recent_meeting_points"]), "unit": int(rules["recent_meeting_points"])})
    out.append({"key": "PRI-LONG", "kind": "part", "written": int(rules["long_quiet_points"]), "unit": int(rules["long_quiet_points"])})
    out.append({"key": "PRI-COMPLETE", "kind": "part", "written": int(rules["completeness_points_each"]), "unit": int(rules["completeness_points_each"])})
    out.append({"key": "PRI-ICP", "kind": "part", "written": int(rules["icp_points"]["strong"]), "unit": int(rules["icp_points"]["strong"])})
    out.append({"key": "PRI-EXPAND", "kind": "part", "written": int(rules["expand_points"]), "unit": int(rules["expand_points"])})
    for risk in rules["risks"]:
        out.append({"key": risk["id"], "kind": "part", "written": int(risk["points"]), "unit": int(risk["points"])})
    return [part for part in out if part["unit"] != 0]


def _inputs(row, parts: list[dict]) -> list[float]:
    """One moment's inputs: 1 for its stage; for each other part its points on the date divided by one unit's."""
    try:
        components = {item["id"]: int(item["points"]) for item in (json.loads(row["priority_json"] or "{}").get("components") or [])}
    except (TypeError, ValueError, AttributeError, KeyError):  # what the priority step never writes reads as nothing
        components = {}
    out = []
    for part in parts:
        if part["kind"] == "stage":
            out.append(1.0 if row["stage"] == part["stage"] else 0.0)
        else:
            out.append(components.get(part["key"], 0) / part["unit"])
    return out


def _pairs(score: np.ndarray, y: np.ndarray) -> float:
    """Of every pair of one moment that signed and one that did not, the share in which the score put the one that
    signed first (a tie counts half)."""
    signed, not_signed = score[y == 1], score[y == 0]
    if not len(signed) or not len(not_signed):
        return 0.0
    return float((signed[:, None] > not_signed[None, :]).mean() + 0.5 * (signed[:, None] == not_signed[None, :]).mean())


def _answer_day(dates: list[str], day: str, days: int) -> str | None:
    """The first review date at least `days` after `day`, among `dates` (all on or before the page's date), or None."""
    wanted = (date.fromisoformat(day) + timedelta(days=days)).isoformat()
    return next((other for other in dates if other >= wanted), None)


def learn(conn, review: str, cfg: dict | None = None) -> dict:
    """What the model learned from the list up to this review date, and its test. `enough` is False with `why`:
    "signed" (too few signings), "unsigned" (no company that did not sign), "parts" (fewer than two parts to learn) or
    "against" (the model orders the companies against the written points)."""
    cfg = cfg or load_all()
    conf, rules = settings(cfg), cfg["priority_rules"]
    parts = _parts(rules)
    days = int(conf["horizon_days"])
    dates = [row[0] for row in conn.execute("SELECT DISTINCT review_date FROM account_assessments WHERE review_date <= ? ORDER BY review_date", (review,))]
    by = {
        (row["account_id"], row["review_date"]): row
        for row in conn.execute(
            "SELECT account_id, review_date, stage, priority_score, priority_json FROM account_assessments WHERE review_date <= ?",
            (review,),
        )
    }
    answer = {day: _answer_day(dates, day, days) for day in dates}
    moments = []
    for (account_id, day), row in sorted(by.items()):
        if row["stage"] in (SIGNED, LOST) or answer[day] is None:
            continue
        after = by.get((account_id, answer[day]))
        if after is None:
            continue
        moments.append((account_id, _inputs(row, parts), 1.0 if after["stage"] == SIGNED else 0.0, float(row["priority_score"] or 0), day))
    signed = int(sum(item[2] for item in moments))
    out = {"parts": parts, "moments": len(moments), "signed": signed, "last": max((item[4] for item in moments), default=""), "days": days, "enough": False, "why": "signed"}
    if signed < int(conf["min_signed"]):
        return out
    if len(moments) - signed < 1:
        return out | {"why": "unsigned"}
    x = np.array([item[1] for item in moments])
    y = np.array([item[2] for item in moments])
    written_score = np.array([item[3] for item in moments])
    seen = (x != 0).sum(axis=0)
    most = float(conf["max_share"]) * len(moments)
    kept = [index for index, count in enumerate(seen) if int(conf["min_rows"]) <= count <= most]
    if len(kept) < 2:
        return out | {"why": "parts"}
    weights = fit(x[:, kept], y, float(conf["shrink"]))[1:]
    written = np.array([parts[index]["written"] for index in kept], dtype=float)
    scale = float(written @ weights / (weights @ weights)) if float(weights @ weights) > 0 else 0.0
    if scale <= 0:
        return out | {"why": "against"}
    learned = {parts[index]["key"]: float(scale * weight) for index, weight in zip(kept, weights)}
    # the test: each company scored by a model that never saw it
    companies = sorted({item[0] for item in moments})
    group = {account_id: number % int(conf["test_rounds"]) for number, account_id in enumerate(companies)}
    which = np.array([group[item[0]] for item in moments])
    unseen_score = np.zeros(len(moments))
    scored = np.zeros(len(moments), dtype=bool)
    for round_ in range(int(conf["test_rounds"])):
        train, test = which != round_, which == round_
        if test.any() and y[train].sum() > 0 and (1 - y[train]).sum() > 0:
            unseen_score[test] = x[test][:, kept] @ fit(x[train][:, kept], y[train], float(conf["shrink"]))[1:]
            scored |= test
    out.update(
        enough=True,
        why="",
        learned=learned,
        seen={part["key"]: int(count) for part, count in zip(parts, seen)},
        test={"written": _pairs(written_score[scored], y[scored]), "learned": _pairs(unseen_score[scored], y[scored])},
    )
    return out


NUMBERS = {  # each setting, and what it must be: (whole number?, lowest, highest, the words for it)
    "horizon_days": (True, 1, None, "a whole number of days, 1 or more"),
    "test_rounds": (True, 2, None, "a whole number, 2 or more"),
    "min_signed": (True, 1, None, "a whole number, 1 or more"),
    "min_rows": (True, 1, None, "a whole number, 1 or more"),
    "shrink": (False, 0, None, "a number above 0"),
    "max_share": (False, 0, 1, "a share above 0 and at most 1"),
}
WORDS = {  # each sentence, and the names it may hold in braces
    "title": (), "tag": (), "info": ("moments", "signed", "last", "days"), "written_short": (), "learned_short": (),
    "company_closed": ("stage",), "company_new": (), "test_title": (), "test_written": (), "test_learned": (),
    "test_info": ("signed", "days"), "table_title": (), "col_part": (), "col_written": (), "col_learned": (), "too_few": (),
    "too_common": (), "table_info": ("stage",), "not_enough": ("signed", "need"), "none_unsigned": (), "too_few_parts": (),
    "against": (), "practice_only": (), "stage": ("stage",), "info_label": (), "test_info_label": (), "table_info_label": (),
}


def check(cfg: dict | None = None) -> None:
    """Every number is one the model can use and every word is there with only the names it may hold: read before a
    start (calder_abm/check_settings.py), so a mistake in config/trained_model.yaml is one sentence then, and never a
    traceback when the button is pressed (rule 9; tester's finding SET-1, December 12, 2026)."""
    conf = settings(cfg)
    for key, (whole, low, high, what) in NUMBERS.items():
        value = conf[key]
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and (not whole or float(value).is_integer())
        ok = ok and (value >= low if whole else value > low) and (high is None or value <= high)
        if not ok:
            raise SettingsError(no_match_text("trained_model", (key,), value, what))
    words = conf["words"]
    for key, names in WORDS.items():
        _sentence(words[key], ("words", key), names)
    for part in _parts((cfg or load_all())["priority_rules"]):
        if part["kind"] == "part":
            _sentence(words["parts"][part["key"]], ("words", "parts", part["key"]), ())


def _sentence(text, at: tuple, names: tuple) -> None:
    if not isinstance(text, str) or not text.strip():
        raise SettingsError(no_match_text("trained_model", at, text, "a sentence in words"))
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError:
        raise SettingsError(no_match_text("trained_model", at, text, "a sentence whose braces are closed")) from None
    for _literal, name, spec, conversion in parsed:
        if name is not None and (name not in names or spec or conversion):
            may = ", ".join("{" + one + "}" for one in names) or "nothing in braces"
            raise SettingsError(no_match_text("trained_model", at, text, f"a sentence that names only {may}"))


def _part_name(part: dict, words: dict, cfg: dict) -> str:
    if part["kind"] == "stage":
        return words["stage"].format(stage=cfg["stage_by_id"][part["stage"]]["display"])
    return words["parts"].get(part["key"], part["key"])


def company(conn, row: dict, review: str, user: dict | None = None, cfg: dict | None = None) -> dict:
    """The Trained model part of one company's page: this company's written and learned points, the test as two
    numbers, and what was learned part by part. Few words (Prithvi, December 12, 2026: "remove the text, it is too
    much"): what explains is in `info`, `test_info` and `table_info`, drawn behind an i mark. Every number is
    learn()'s; every word is in config/trained_model.yaml."""
    cfg = cfg or load_all()
    conf = settings(cfg)
    words = conf["words"]
    rules = cfg["priority_rules"]
    out = {
        "title": words["title"],
        "tag": words["tag"],
        "info": "",
        "info_label": words["info_label"],
        "empty": "",
        "figures": [],
        "company_note": "",
        "test_title": words["test_title"],
        "test": [],
        "test_info": "",
        "test_info_label": words["test_info_label"],
        "table_title": words["table_title"],
        "table_info": "",
        "table_info_label": words["table_info_label"],
        "columns": [words["col_part"], words["col_written"], words["col_learned"]],
        "rows": [],
        "written_pairs": None,
        "learned_pairs": None,
    }
    if user is not None and not access.sees_practice(user):
        out["empty"] = words["practice_only"]
        return out
    learned = learn(conn, review, cfg)
    if not learned["enough"]:
        why = learned["why"]
        out["empty"] = words["not_enough"].format(need=int(conf["min_signed"]), signed=learned["signed"]) if why == "signed" else words[{"unsigned": "none_unsigned", "parts": "too_few_parts", "against": "against"}[why]]
        return out
    from dashboard import ui

    parts = learned["parts"]
    stages = [stage for stage in rules["stage_points"] if stage not in (SIGNED, LOST)]
    base_stage, base_points = stages[0], int(rules["stage_points"][stages[0]])
    base_name = cfg["stage_by_id"][base_stage]["display"]
    out["info"] = words["info"].format(moments=learned["moments"], signed=learned["signed"], last=ui.long_date(learned["last"]), days=learned["days"])
    out["test_info"] = words["test_info"].format(signed=learned["signed"], days=learned["days"])
    out["table_info"] = words["table_info"].format(stage=base_name)
    # the table: the starting stage first, then every part; a stage is said as its whole points, as the written file says it
    out["rows"].append({"key": f"stage:{base_stage}", "part": words["stage"].format(stage=base_name), "written": str(base_points), "learned": str(base_points), "few": False})
    for part in parts:
        value = learned["learned"].get(part["key"])
        add = base_points if part["kind"] == "stage" else 0
        common = learned["seen"].get(part["key"], 0) > float(conf["max_share"]) * learned["moments"]
        out["rows"].append(
            {
                "key": part["key"],
                "part": _part_name(part, words, cfg),
                "written": str(part["written"] + add),
                "learned": (words["too_common"] if common else words["too_few"]) if value is None else str(int(round(value)) + add),
                "few": value is None,
            }
        )
    # this company, on this date: its written points and what the learned points would give it
    stage = row.get("stage") or ""
    found = None if stage in (SIGNED, LOST) else conn.execute(
        "SELECT stage, priority_score, priority_json FROM account_assessments WHERE account_id = ? AND review_date = ?",
        (row["account_id"], review),
    ).fetchone()
    if stage in (SIGNED, LOST):
        out["company_note"] = words["company_closed"].format(stage=cfg["stage_by_id"][stage]["display"])
    elif found is None:
        out["company_note"] = words["company_new"]
    else:
        total = float(base_points)
        for part, value in zip(parts, _inputs(found, parts)):
            weight = learned["learned"].get(part["key"])
            total += value * (part["written"] if weight is None else weight)
        out["figures"] = [
            {"key": "written", "n": int(found["priority_score"] or 0), "short": words["written_short"]},
            {"key": "learned", "n": max(0, min(100, int(round(total)))), "short": words["learned_short"]},
        ]
    written_pairs, learned_pairs = round(100 * learned["test"]["written"]), round(100 * learned["test"]["learned"])
    out.update(written_pairs=written_pairs, learned_pairs=learned_pairs)
    out["test"] = [
        {"key": "written", "n": written_pairs, "of": 100, "short": words["test_written"]},
        {"key": "learned", "n": learned_pairs, "of": 100, "short": words["test_learned"]},
    ]
    return out
