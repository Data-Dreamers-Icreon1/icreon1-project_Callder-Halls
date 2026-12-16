"""The marks that changed on Today's strip (dashboard/views/monday.py, mark_moved; web/src/Monday.tsx, Strip).

Python says which companies changed colour since the review date before; the page only draws a dot above the mark.
These tests hold that list to the groups themselves, and check the words for the dot are sent."""

from __future__ import annotations

from calder_abm.db import connect
from dashboard import access, book
from dashboard.views import monday


def _page(user_id: str) -> dict:
    conn = connect(book.current_db())
    try:
        return monday.page(conn, access.find(user_id))
    finally:
        conn.close()


def _kinds(week: dict) -> dict[str, str]:
    return {company_id: group["kind"] for group in week["strip"]["groups"] for company_id in group["ids"]}


def test_moved_is_every_company_whose_group_changed_and_nothing_else(built):
    weeks = [week for week in _page("daniel")["weeks"] if "strip" in week]
    assert len(weeks) >= 2
    assert weeks[0]["strip"]["moved"] == []  # the first date has nothing before it
    changed_somewhere = 0
    for before, now in zip(weeks, weeks[1:]):
        was, kinds = _kinds(before), _kinds(now)
        expected = [company_id for company_id, kind in kinds.items() if company_id in was and was[company_id] != kind]
        assert now["strip"]["moved"] == expected
        changed_somewhere += len(expected)
    assert changed_somewhere > 0  # the made-up list has companies that move between review dates


def test_moved_names_only_companies_on_that_dates_row(built):
    for week in _page("daniel")["weeks"]:
        if "strip" in week:
            assert set(week["strip"]["moved"]) <= set(_kinds(week))


def test_a_company_new_on_the_list_is_not_marked():
    weeks = [
        {"strip": {"groups": [{"kind": "act", "ids": ["a"]}, {"kind": "rest", "ids": ["b"]}]}},
        {"strip": {"groups": [{"kind": "act", "ids": ["a", "c"]}, {"kind": "push", "ids": ["b"]}]}},
        {"empty": "None of your companies are on the list."},
        {"strip": {"groups": [{"kind": "push", "ids": ["a"]}]}},
    ]
    monday.mark_moved(weeks)
    assert weeks[0]["strip"]["moved"] == []
    assert weeks[1]["strip"]["moved"] == ["b"]  # c is new on the list: nothing to compare with
    assert "strip" not in weeks[2]
    assert weeks[3]["strip"]["moved"] == []  # a date with no companies in between: nothing to compare with


def test_the_dot_has_its_words_from_python(built):
    assert _page("daniel")["labels"]["moved"] == "Changed since the review date before"
