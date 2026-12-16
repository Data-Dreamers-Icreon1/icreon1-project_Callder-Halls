"""The demo script, played on the days it will really be given.

The other demo tests fix the computer's date at November 14, 2026, before every data package's day. A rehearsal and
the speed run happen later: by Tuesday, November 24 the days of Week 1 and Week 2 have already passed and those of
Week 3 to Week 5 have not. The script must play the same on each of those days, on the React pages and on the earlier
dashboard that is kept as the backup. One wrong date would stop the demo, and no other test would have seen it.
"""

from __future__ import annotations

import importlib.util

import pytest

from calder_abm.paths import PROJECT

# a rehearsal and the speed run (Tuesday, November 24, 2026); rehearsals in the first week of December; the week of the
# final presentation (the second week of December, December 7 to 11, 2026: Week 1 to Week 4 have passed, Week 5 has
# not); and December 14, the day of Week 5 and the last day of accept_until in config/today.yaml
DAYS = ["2026-11-24", "2026-11-30", "2026-12-02", "2026-12-07", "2026-12-09", "2026-12-11", "2026-12-14"]


def _other_test(name: str):
    spec = importlib.util.spec_from_file_location(f"on_the_day_{name}", PROJECT / "tests" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def computer_on(tmp_path, monkeypatch):
    """The presenting computer on a given day: the demonstration built as the launcher builds it, nothing added."""

    def build(day: str):
        root = tmp_path / "data"
        root.mkdir()
        monkeypatch.setenv("CALDER_DATA_DIR", str(root))
        monkeypatch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
        monkeypatch.setenv("CALDER_AI", "saved")
        monkeypatch.setenv("CALDER_TODAY", day)
        monkeypatch.delenv("CALDER_ACCEPT_UNTIL", raising=False)  # the setting on file: accept_until in config/today.yaml
        from calder_abm.generate_data import generate
        from calder_abm.pipeline import run_pipeline
        from dashboard import book, open_data

        generate()
        run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
        monkeypatch.delenv("CALDER_AI")  # the pages are started without it
        assert book.current_db() == root / "calder_abm.db" and not open_data.list_runs()
        return root

    return build


@pytest.mark.parametrize("day", DAYS)
def test_the_script_plays_on_the_react_pages_on_the_day(day, computer_on, monkeypatch):
    react = _other_test("test_demo_script_react")
    monkeypatch.setenv("CALDER_SIGN_IN", "all")  # the test it borrows removes this itself
    react.test_the_whole_script_plays_on_the_react_pages(computer_on(day), monkeypatch)


@pytest.mark.parametrize("day", ["2026-11-24", "2026-12-09"])
def test_the_backup_dashboard_plays_the_script_on_the_day_of_the_speed_run(day, computer_on, app_as):
    streamlit = _other_test("test_demo_script")
    streamlit.test_every_line_and_number_in_the_script_is_on_the_page(computer_on(day), app_as)
