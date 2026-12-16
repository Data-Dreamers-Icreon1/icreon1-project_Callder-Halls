"""The trained model (dashboard/trained.py): which parts of the attention points went with a signing, learned from the
list's own history and put beside the written points. Prithvi's request of December 12, 2026, on the side branch
trained-model. It must learn only from moments whose answer (the first review date at least `horizon_days` later) is
on or before the page's date, decide and store nothing, keep every word in its settings, and say how it did on
companies it never saw. The tests below the first six hold the five testers' findings of December 12, 2026."""

from __future__ import annotations

import copy
import hashlib
import sqlite3
import warnings
from datetime import date, timedelta

import pytest

from calder_abm.config_loader import SettingsError, load_all
from calder_abm.db import connect
from dashboard import access, book, trained
from dashboard.queries import reviews
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
WORDS = trained.settings()["words"]


@pytest.fixture
def conn(built):
    found = connect(book.current_db())
    yield found
    found.close()


def _row(conn, name: str, review: str) -> dict:
    return dict(
        conn.execute(
            "SELECT a.account_id, a.account_name, s.stage FROM accounts a JOIN account_assessments s USING (account_id) WHERE a.account_name = ? AND s.review_date = ?",
            (name, review),
        ).fetchone()
    )


def _tables(conn) -> dict[str, str]:
    out = {}
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall():
        rows = conn.execute(f"SELECT * FROM {table}").fetchall()
        out[table] = hashlib.sha256(repr(sorted(tuple(row) for row in rows)).encode()).hexdigest()
    return out


def test_it_learns_from_the_history_up_to_the_date_and_no_further(conn):
    days = reviews(conn)
    # on the first review date there is no next one to learn from
    assert trained.learn(conn, days[0])["moments"] == 0
    # on each later date it learns only from the open pursuits of the earlier dates: the demonstration's review dates are
    # half a year apart, so each one's answer is the next date
    for number, day in enumerate(days[1:], start=1):
        learned = trained.learn(conn, day)
        open_before = conn.execute(
            "SELECT COUNT(*) FROM account_assessments WHERE review_date < ? AND stage NOT IN ('Signed Agreement', 'Lost')", (day,)
        ).fetchone()[0]
        assert learned["moments"] == open_before and learned["last"] == days[number - 1], day
    last = trained.learn(conn, days[-1])
    # the demonstration's history: 293 moments and 21 signings by the next review date
    assert (last["moments"], last["signed"], last["enough"]) == (293, 21, True)


def test_a_part_too_rare_or_on_nearly_every_moment_is_not_learned(conn):
    conf = trained.settings()
    learned = trained.learn(conn, reviews(conn)[-1])
    for part in learned["parts"]:
        seen = learned["seen"][part["key"]]
        too = seen < conf["min_rows"] or seen > conf["max_share"] * learned["moments"]
        assert (part["key"] in learned["learned"]) is not too, part["key"]


def test_the_test_and_this_company_are_numbers_with_few_words(conn):
    review = reviews(conn)[-1]
    out = trained.company(conn, _row(conn, "ABC Corp", review), review, access.find("daniel"))
    assert out["test"] == [
        {"key": "written", "n": out["written_pairs"], "of": 100, "short": WORDS["test_written"]},
        {"key": "learned", "n": out["learned_pairs"], "of": 100, "short": WORDS["test_learned"]},
    ]
    # with the demonstration's history the written points order the signings better on companies never seen
    assert (out["written_pairs"], out["learned_pairs"]) == (73, 68)
    # ABC Corp: 88 attention points, 68 learned points (tester's finding T2-05: no test held a learned number)
    assert out["figures"] == [
        {"key": "written", "n": 88, "short": WORDS["written_short"]},
        {"key": "learned", "n": 68, "short": WORDS["learned_short"]},
    ]
    rows = {row["key"]: (row["written"], row["learned"]) for row in out["rows"]}
    assert rows["stage:Target"] == ("4", "4") and rows["stage:Proposal / RFP"] == ("40", "19") and rows["PRI-RECENT"] == ("12", "20")
    assert rows["PRI-COMPLETE"] == ("2", WORDS["too_common"]) and rows["PRI-LONG"][1] == WORDS["too_few"]
    # less text (December 12, 2026): what explains is behind an i mark, and no other sentence is on the part
    assert out["info"].startswith("A small model learned") and "293 moments up to May 12, 2026, of which 21 signed" in out["info"]
    assert "180 days" in out["info"] and "50 is a coin toss" in out["test_info"] and "With 21 signings" in out["test_info"]
    assert set(out) == {"title", "tag", "info", "info_label", "test_info_label", "table_info_label", "empty", "figures", "company_note", "test_title", "test", "test_info", "table_title", "table_info", "columns", "rows", "written_pairs", "learned_pairs"}


def test_it_decides_nothing_and_stores_nothing(conn):
    before = _tables(conn)
    review = reviews(conn)[-1]
    for name in ("ABC Corp", "Hart & Voss Logistics", "Drumlin Foods"):
        trained.company(conn, _row(conn, name, review), review, access.find("daniel"))
    assert _tables(conn) == before


def test_a_closed_pursuit_and_too_little_history_are_said(conn):
    days = reviews(conn)
    signed = conn.execute("SELECT a.account_id, a.account_name, s.stage FROM accounts a JOIN account_assessments s USING (account_id) WHERE s.review_date = ? AND s.stage = 'Signed Agreement' LIMIT 1", (days[-1],)).fetchone()
    out = trained.company(conn, dict(signed), days[-1], access.find("daniel"))
    assert out["company_note"] == WORDS["company_closed"].format(stage=load_all()["stage_by_id"]["Signed Agreement"]["display"]) and out["figures"] == []
    first = trained.company(conn, _row(conn, "ABC Corp", days[0]), days[0], access.find("daniel"))
    assert first["empty"] == WORDS["not_enough"].format(need=trained.settings()["min_signed"], signed=0) and first["rows"] == []


def test_the_company_page_offers_it_after_the_forecast_and_the_service_answers(built, conn, app_as):
    review = reviews(conn)[-1]
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    abc = _row(conn, "ABC Corp", review)
    page = client.get(f"/api/accounts/{abc['account_id']}?review={review}").json()
    keys = [action["key"] for action in page["actions"]]
    assert keys[-2:] == ["forecast", "trained"]
    assert next(action for action in page["actions"] if action["key"] == "trained")["label"] == "Trained model"
    found = client.get(f"/api/accounts/{abc['account_id']}/trained?review={review}")
    assert found.status_code == 200 and found.json() == trained.company(conn, abc, review, access.find("daniel"))
    # another leader's company is not opened
    other = conn.execute("SELECT account_id FROM accounts WHERE owner != 'Daniel Reyes' AND owner != '' LIMIT 1").fetchone()[0]
    assert client.get(f"/api/accounts/{other}/trained?review={review}").status_code == 404


# -- the testers' findings, December 12, 2026


def _table(rows: list[tuple]) -> sqlite3.Connection:
    """A list of moments of one's own: (account_id, review_date, stage, priority_score, priority_json)."""
    found = sqlite3.connect(":memory:")
    found.row_factory = sqlite3.Row
    found.execute("CREATE TABLE account_assessments (account_id TEXT, review_date TEXT, stage TEXT, priority_score REAL, priority_json TEXT)")
    found.executemany("INSERT INTO account_assessments VALUES (?, ?, ?, ?, ?)", rows)
    return found


def _copy(conn) -> list[tuple]:
    return [tuple(row) for row in conn.execute("SELECT account_id, review_date, stage, priority_score, priority_json FROM account_assessments")]


def test_weekly_review_dates_add_no_moment_and_move_no_number(conn):
    """T2-01: the weekly data packages add review dates a few days apart. "Signed by the next review date" then counted
    the same companies again each week as not signed, and every number drifted while nothing about a company changed.
    The answer is read on the first review date at least horizon_days later, so a week's copies are not learned from."""
    last = reviews(conn)[-1]
    rows = _copy(conn)
    later = [(date.fromisoformat(last) + timedelta(days=days)).isoformat() for days in (5, 12, 19, 26, 33)]
    week = _table(rows + [(row[0], day, *row[2:]) for day in later for row in rows if row[1] == last])
    before, after = trained.learn(conn, last), trained.learn(week, later[-1])
    assert (after["moments"], after["signed"], after["last"]) == (before["moments"], before["signed"], before["last"]) == (293, 21, "2026-05-12")
    assert after["learned"] == before["learned"] and after["test"] == before["test"]


def _against() -> sqlite3.Connection:
    """Signings only at the early stages: the model orders the companies against the written points."""
    first, second = "2025-01-06", "2025-07-07"
    rows = []
    for number, (stage, points, signs) in enumerate([("Target", 4, 5)] * 20 + [("Aware", 8, 10)] * 20 + [("Proposal / RFP", 40, 0)] * 20):
        company = f"X-{number:03d}"
        signed = number % 20 < signs
        rows.append((company, first, stage, points, "{}"))
        rows.append((company, second, "Signed Agreement" if signed else stage, points, "{}"))
    return _table(rows)


def test_a_model_that_orders_against_the_written_points_shows_no_learned_points():
    """T2-03 and T4: least squares put the weights on the written points' scale with a factor below zero, which turned
    every sign round (a stage that never signed showed more learned points than one that often did). Now it is said."""
    found = _against()
    learned = trained.learn(found, "2025-07-07")
    assert (learned["enough"], learned["why"]) == (False, "against") and learned["signed"] == 15
    out = trained.company(found, {"account_id": "X-045", "stage": "Proposal / RFP"}, "2025-07-07")
    assert out["empty"] == WORDS["against"] and out["figures"] == [] and out["rows"] == [] and out["test"] == []


def test_every_moment_signed_and_odd_components_are_said_plainly():
    """T2-10: when every moment signed the sentence said too few signings; a component that is not a block raised."""
    rows = []
    for number in range(10):
        rows += [(f"Y-{number}", "2025-01-06", "Aware", 8, "[1, 2]"), (f"Y-{number}", "2025-07-07", "Signed Agreement", 8, '{"components": [{"x": 1}]}')]
    found = _table(rows)
    assert trained.learn(found, "2025-07-07")["why"] == "unsigned"
    assert trained.company(found, {"account_id": "Y-1", "stage": "Aware"}, "2025-07-07")["empty"] == WORDS["none_unsigned"]


def test_a_setting_the_model_cannot_use_is_one_sentence_before_a_start():
    """SET-1 (tester 5): test_rounds 0 and shrink 0 passed the settings check and then raised on the button."""
    trained.check()  # the settings as they come
    for key, value, what in (("test_rounds", 0, "2 or more"), ("test_rounds", 1.5, "whole number"), ("shrink", 0, "above 0"), ("max_share", 2, "at most 1"), ("horizon_days", "abc", "days")):
        cfg = copy.deepcopy(load_all())
        cfg["trained_model"][key] = value
        with pytest.raises(SettingsError) as found:
            trained.check(cfg)
        assert "config/trained_model.yaml" in str(found.value) and key in str(found.value) and what in str(found.value)
    cfg = copy.deepcopy(load_all())
    cfg["trained_model"]["words"]["info"] = "It learned from {moments} and {nothing}."
    with pytest.raises(SettingsError, match="info"):
        trained.check(cfg)
    cfg = copy.deepcopy(load_all())
    del cfg["trained_model"]["words"]["parts"]["PRI-ICP"]
    with pytest.raises(SettingsError, match="PRI-ICP"):
        trained.check(cfg)
