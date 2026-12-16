"""The folder of data packages: only the packages the settings and the folder agree on are offered, and what does not
agree is said in one calm sentence in the box, never stopping the week's work (RULES.md rule 26, config/today.yaml).

Found by the single-point-of-failure check of November 26, 2026: with Week 2 missing the page offered Week 3 after
Week 1 with no word; a second download, "2026-11-16 Week 1 (1).xlsx", was offered first; a dated CSV at the top of the
folder was offered as a package; with the folder's name mistyped in the settings the box lost its package, silently."""

from __future__ import annotations

import importlib.util
import shutil
import warnings

import pytest

from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT
from dashboard import access
from dashboard.views import today

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

FOLDER = PROJECT / "Data packages"
WEEKS = ["2026-11-16 Week 1.xlsx", "2026-11-23 Week 2.xlsx", "2026-11-30 Week 3.xlsx", "2026-12-07 Week 4.xlsx", "2026-12-14 Week 5.xlsx"]
FROM_THE_PAGE = {"X-Calder": "1"}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A folder of data packages of the test's own, named in the settings as the project's is."""
    here = tmp_path / "Data packages"
    here.mkdir()
    monkeypatch.setitem(load_all()["today"]["data_packages"], "folder", str(here))
    return here


def _put(folder, *names: str) -> None:
    for name in names:
        shutil.copy(FOLDER / name, folder / name)


def test_the_packages_are_the_five_weeks_the_settings_name_in_their_order():
    script = importlib.util.spec_from_file_location("make_packages", PROJECT / "practice" / "make_packages.py")
    module = importlib.util.module_from_spec(script)
    script.loader.exec_module(module)
    assert today.package_files() == WEEKS == list(module.WEEKS)  # the settings name what the script writes
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == WEEKS and state["note"] == "" and state["found"]
    assert [path for _name, path in state["waiting"]] == [FOLDER / name for name in WEEKS]
    # the folder that comes with the tool also holds "Other formats" (files for Add new data): not a package, not said
    assert (FOLDER / "Other formats").is_dir()


def test_a_week_that_is_not_in_the_folder_is_said_and_the_weeks_after_it_are_still_offered(folder):
    _put(folder, WEEKS[0], *WEEKS[2:])
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == [WEEKS[0], *WEEKS[2:]]
    assert state["note"] == "Week 2, November 23, 2026 is not in the folder Data packages."
    (folder / WEEKS[4]).unlink()
    assert today.package_state()["note"] == "Week 2, November 23, 2026 and Week 5, December 14, 2026 are not in the folder Data packages."


def test_a_second_download_or_a_stray_file_is_said_and_never_offered(folder):
    _put(folder, *WEEKS)
    shutil.copy(FOLDER / WEEKS[0], folder / "2026-11-16 Week 1 (1).xlsx")  # the Mac's name for a second download
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == WEEKS
    assert state["note"] == "2026-11-16 Week 1 (1).xlsx is not a data package, so it is not offered."
    (folder / "2026-11-20 call log.csv").write_text("Company,Date,Logged,Subject\nABC Corp,2026-11-20,2026-11-20,Call\n", encoding="utf-8")
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == WEEKS
    assert state["note"] == "2026-11-16 Week 1 (1).xlsx and 2026-11-20 call log.csv are not data packages, so they are not offered."
    # Finder's and Excel's own files, a text, a zip and a folder are not packages and are not worth a word
    for name in (".DS_Store", "~$2026-11-16 Week 1.xlsx", "Read me.txt", "plan.pdf", "2026-11-16 Week 1.xlsx.zip"):
        (folder / name).write_bytes(b"x")
    (folder / "Other formats").mkdir()
    assert today.package_state()["note"] == state["note"]


def test_a_week_written_in_other_letters_is_the_same_week(folder):
    """The Mac and Windows find a file whatever the case of its letters; so does the tool."""
    _put(folder, *WEEKS[1:])
    shutil.copy(FOLDER / WEEKS[0], folder / WEEKS[0].lower())
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == WEEKS and state["note"] == ""
    assert state["waiting"][0][1] == folder / WEEKS[0].lower()


def test_without_the_list_of_files_every_csv_or_excel_file_is_a_package(folder, monkeypatch):
    monkeypatch.delitem(load_all()["today"]["data_packages"], "files")
    _put(folder, WEEKS[1], WEEKS[0])
    (folder / "notes.txt").write_text("x", encoding="utf-8")
    state = today.package_state()
    assert [name for name, _path in state["waiting"]] == WEEKS[:2] and state["note"] == ""


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    from server import app as service

    monkeypatch.delenv("CALDER_SIGN_IN")
    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760")
    signed = client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE)
    assert signed.status_code == 200
    return client


def test_the_box_says_a_missing_week_and_offers_the_next(daniel, folder):
    """The old failure, played through the service: Week 2 gone, Week 1 added, Week 3 offered with no word. Now the box
    still offers Week 3 (the week's work goes on) and says, beside it, that Week 2 is not in the folder."""
    _put(folder, WEEKS[0], *WEEKS[2:])
    box = daniel.get("/api/monday").json()["today"]
    assert box["package"]["name"] == WEEKS[0] and box["package_note"] == "Week 2, November 23, 2026 is not in the folder Data packages."
    assert "said" in daniel.post("/api/monday/package", json={"name": WEEKS[0]}, headers=FROM_THE_PAGE).json()
    box = daniel.get("/api/monday").json()["today"]
    assert box["package"]["words"] == "Week 3, November 30, 2026" and box["package_note"] == "Week 2, November 23, 2026 is not in the folder Data packages."
    # a stray file cannot be added by its name either
    shutil.copy(FOLDER / WEEKS[0], folder / "2026-11-16 Week 1 (1).xlsx")
    refused = daniel.post("/api/monday/package", json={"name": "2026-11-16 Week 1 (1).xlsx"}, headers=FROM_THE_PAGE)
    assert refused.status_code == 409


def test_a_mistyped_folder_is_said_in_the_box_and_the_rest_of_the_box_stays(daniel, monkeypatch):
    monkeypatch.setitem(load_all()["today"]["data_packages"], "folder", "Data package")
    box = daniel.get("/api/monday").json()["today"]
    assert box["package"] is None and box["all_added"] == ""
    assert box["package_note"] == "The folder Data package, named in config/today.yaml, is not in the project folder, so no data package is offered."
    assert box["add"]["title"] == "Add new data"  # a file of one's own can still be added


def test_every_week_on_the_list_is_said_only_when_it_is_true(daniel, folder):
    _put(folder, WEEKS[0])
    assert "said" in daniel.post("/api/monday/package", json={"name": WEEKS[0]}, headers=FROM_THE_PAGE).json()
    box = daniel.get("/api/monday").json()["today"]
    assert box["package"] is None and box["all_added"] == ""  # it said "Every data package is on the list."
    assert box["package_note"] == "Week 2, November 23, 2026, Week 3, November 30, 2026, Week 4, December 7, 2026 and Week 5, December 14, 2026 are not in the folder Data packages."
