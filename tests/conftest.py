"""Build the synthetic books in a temporary folder. Tests never touch data/."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

import pytest

_ROOT = Path(tempfile.mkdtemp(prefix="calder-abm-"))
# Taken away again when the run ends, as tempfile.TemporaryDirectory would: before, every run left its 15 to 50 MB
# here, and on November 27, 2026 the 1,112 left by an evening of runs filled the shared machine's disk (17 GB).
atexit.register(shutil.rmtree, _ROOT, True)
os.environ["CALDER_DATA_DIR"] = str(_ROOT)
os.environ["CALDER_PARTNER_OUT"] = str(_ROOT / "Calder-Hollis-Partner-View.html")
# The date "on this computer" for every test: the demonstration's last review date. A record dated later is
# then in the future, stored and not counted, so no test depends on the day it is run. A test that lets the
# review date follow added records sets CALDER_TODAY itself (tests/test_today.py).
os.environ["CALDER_TODAY"] = "2026-11-11"
# config/today.yaml lets the demonstration's practice files count a few days ahead of the computer's date
# (accept_until). The tests switch that off, so the date above is the only limit; a test that wants days
# ahead sets CALDER_ACCEPT_UNTIL itself.
os.environ["CALDER_ACCEPT_UNTIL"] = ""
# The sign-in screen offers one person (config/roles.yaml). The tests offer everyone, so every role is tested;
# a test of the setting itself takes this away.
os.environ["CALDER_SIGN_IN"] = "all"
# The tests are written for a clone of the project, where a sentence that says how to get a file back names
# "git checkout". A folder unzipped from GitHub's "Download ZIP" has no .git, and there the program rightly says
# "unzip the file you were sent again" instead. So in every test the project folder counts as a clone, wherever the
# tests run (found December 16, 2026: 36 tests failed in the unzipped copy only). A test of the other wording passes
# clone=False itself, or a folder of its own, which is still checked as it is.
from calder_abm import config_loader as _config_loader  # noqa: E402

_folder_is_a_clone = _config_loader.from_git
_config_loader.from_git = lambda folder=None: True if folder is None else _folder_is_a_clone(folder)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    import socket

    def blocked(*_args, **_kwargs):
        raise AssertionError("A test opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


@pytest.fixture(scope="session")
def built():
    from calder_abm.generate_data import generate
    from calder_abm.pipeline import run_pipeline

    generate()
    run_pipeline(write_partner=True, write_docs=True)
    return _ROOT


@pytest.fixture(scope="session")
def messy(built):
    from calder_abm.db import connect

    conn = connect(built / "calder_abm.db")
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def clean(built):
    from calder_abm.db import connect

    conn = connect(built / "calder_abm_clean.db")
    yield conn
    conn.close()


@pytest.fixture
def app_as():
    """Open the dashboard and sign in through the sign-in screen, as a user id from config/roles.yaml."""
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT
    from dashboard import access

    def _open(user_id: str = "anne", timeout: int = 30, page: str | None = None):
        """page: a page to open after signing in; without it the person stays on their first page."""
        config.get_config_options(options_from_flags={"global.developmentMode": False})
        at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=timeout).run()
        at.selectbox[0].set_value(user_id).run()
        at.text_input[0].set_value(access.find(user_id)["passcode"]).run()
        next(button for button in at.button if button.label == "Sign in").click().run()
        assert not at.exception, [x.message for x in at.exception]
        if page:
            at.radio[0].set_value(page).run()
            assert not at.exception, [x.message for x in at.exception]
        return at

    return _open


@pytest.fixture
def pipeline_table():
    """The Pipeline table as the page shows it, as a pandas table: one row a company, one column a heading.
    The page draws each company as a line of cells, each cell marked with its heading; this reads those back."""
    from html.parser import HTMLParser

    import pandas as pd

    class _Cells(HTMLParser):
        def __init__(self):
            super().__init__()
            self.cells, self.name, self.depth, self.text = {}, None, 0, []

        def handle_starttag(self, tag, attrs):
            found = dict(attrs)
            if self.name is None and tag == "span" and "data-l" in found and "c" in (found.get("class") or "").split():
                self.name, self.depth, self.text = found["data-l"], 1, []
            elif self.name is not None and tag == "span":
                self.depth += 1

        def handle_endtag(self, tag):
            if self.name is not None and tag == "span":
                self.depth -= 1
                if self.depth == 0:
                    self.cells[self.name] = " ".join("".join(self.text).split())
                    self.name = None

        def handle_data(self, data):
            if self.name is not None:
                self.text.append(data)

    def _read(at):
        rows = []
        for block in at.main.markdown:
            if 'class="ch-card ch-prow' not in block.value:
                continue
            reader = _Cells()
            reader.feed(block.value)
            reader.close()
            rows.append(reader.cells)
        table = pd.DataFrame(rows)
        if "Attention points" in table.columns:
            table["Attention points"] = table["Attention points"].astype(int)
        return table

    return _read


@pytest.fixture
def presenting_computer(tmp_path, monkeypatch):
    """The demonstration built with the saved AI answers, as the launcher builds it, with nothing added yet."""
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("CALDER_DATA_DIR", str(root))
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(root / "Calder-Hollis-Partner-View.html"))
    monkeypatch.setenv("CALDER_AI", "saved")
    # the presenting computer: its date is before the files' days, and config/today.yaml lets those days count
    monkeypatch.setenv("CALDER_TODAY", "2026-11-14")
    monkeypatch.delenv("CALDER_ACCEPT_UNTIL")  # the setting on file: accept_until in config/today.yaml
    from calder_abm.generate_data import generate
    from calder_abm.pipeline import run_pipeline
    from dashboard import book, open_data

    generate()
    run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
    monkeypatch.delenv("CALDER_AI")  # the dashboard is started without it
    assert book.current_db() == root / "calder_abm.db" and not open_data.list_runs()
    return root
