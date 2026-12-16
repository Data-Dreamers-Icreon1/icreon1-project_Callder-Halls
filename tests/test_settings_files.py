"""A mistake in a settings file is named, never a silent wrong answer (found by the single-point-of-failure test of
November 26, 2026: a key written twice changed 231 values on the pages with no word, and a tab gave a traceback of
50 lines that never named the file)."""

from __future__ import annotations

import shutil

import pytest

import calder_abm.config_loader as loader
from calder_abm.paths import CONFIG


def test_every_settings_file_reads_strictly():
    for path in sorted(CONFIG.glob("*.yaml")):
        assert loader.read_settings(path.stem) is not None, path.name


@pytest.fixture
def copy(tmp_path, monkeypatch):
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    monkeypatch.setattr(loader, "CONFIG", folder)
    return folder


def test_a_key_written_twice_is_refused_with_the_file_and_the_line(copy):
    path = copy / "stage_rules.yaml"
    text = path.read_text()
    assert text.startswith("stall_quiet_days: 45\n")
    path.write_text("stall_quiet_days: 45\nstall_quiet_days: 30\n" + text.split("\n", 1)[1])
    with pytest.raises(loader.SettingsError) as said:
        loader.read_settings("stage_rules")
    assert str(said.value).startswith("The settings file config/stage_rules.yaml could not be read, line 2: the key 'stall_quiet_days' is written twice")
    assert "git checkout config/stage_rules.yaml" in str(said.value)


def test_a_tab_names_the_file_and_the_line(copy):
    path = copy / "today.yaml"
    lines = path.read_text().splitlines(keepends=True)
    number = next(index for index, line in enumerate(lines) if line.startswith("  "))
    lines[number] = "\t" + lines[number][2:]
    path.write_text("".join(lines))
    with pytest.raises(loader.SettingsError, match=rf"config/today.yaml could not be read, line {number + 1}: "):
        loader.read_settings("today")


def test_a_date_setting_that_cannot_be_read_is_one_sentence_and_the_service_does_not_start(monkeypatch, capsys):
    """accept_until or CALDER_TODAY written wrongly used to stop every page at the first data package, with no word
    of why; now the window says which setting, before any page is offered."""
    from dashboard import book
    from server.__main__ import main

    monkeypatch.setenv("CALDER_TODAY", "2026-12-9")
    with pytest.raises(book.BookError, match=r"The date '2026-12-9' in CALDER_TODAY cannot be read\. Write it as YYYY-MM-DD"):
        book.clock()
    assert main(["--port", "8854"]) == 1
    assert "CALDER_TODAY cannot be read" in capsys.readouterr().out
    monkeypatch.setenv("CALDER_TODAY", "2026-12-09")
    monkeypatch.setenv("CALDER_ACCEPT_UNTIL", "2026-12-41")
    with pytest.raises(book.BookError, match=r"in CALDER_ACCEPT_UNTIL cannot be read"):
        book.latest_day()


# -- A key the tool needs and does not find: the file, the key, and how to put the file back (November 27, 2026).
# Before: KeyError: 'insufficient_label' at the end of a traceback of 20 to 50 lines, the file not named; on a page,
# "Something went wrong on this computer."


@pytest.fixture
def settings_copy(tmp_path, monkeypatch):
    """A copy of config/ that a test may break. Every reader of the settings reads the copy until the test ends."""
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    monkeypatch.setattr(loader, "CONFIG", folder)
    loader.load_all.cache_clear()
    yield folder
    loader.load_all.cache_clear()


def _drop(path, line: str, nth: int = 1) -> None:
    """Remove the nth line that starts (after its indent) with these words, as a tired person deletes one."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    places = [index for index, text in enumerate(lines) if text.strip().startswith(line)]
    assert len(places) >= nth, (path.name, line)
    del lines[places[nth - 1]]
    path.write_text("".join(lines), encoding="utf-8")


def test_a_key_that_is_not_there_names_the_file_and_the_key_in_every_settings_file():
    for path in sorted(CONFIG.glob("*.yaml")):
        with pytest.raises(loader.MissingSetting) as said:
            loader.read_settings(path.stem)["no_such_key"]
        assert str(said.value) == f"The settings file config/{path.name} has no key 'no_such_key'. Put the file back as it was (git checkout config/{path.name}) and start again."
        assert isinstance(said.value, KeyError) and isinstance(said.value, loader.SettingsError)  # code that expects a KeyError goes on as before
    rules = loader.read_settings("action_playbook")["rules"]
    a5 = next(rule for rule in rules if rule["id"] == "A5")
    with pytest.raises(loader.MissingSetting, match=r"^The settings file config/action_playbook\.yaml has no key 'no_such_key' under rules > A5\. "):
        a5["no_such_key"]
    # a value read with .get() is not touched, and a block reads, compares and serialises like the dict it is
    assert a5.get("no_such_key") is None and a5 == dict(a5) and "no_such_key" not in a5
    import json

    assert json.loads(json.dumps(loader.read_settings("today"))) == loader.read_settings("today")


@pytest.mark.parametrize(
    "name, line, nth, read, said",
    [
        ("stage_rules", "insufficient_label:", 1, lambda cfg: cfg["stage_rules"]["insufficient_label"], "has no key 'insufficient_label'."),
        ("action_playbook", "title:", 5, lambda cfg: [rule["title"] for rule in cfg["action_playbook"]["rules"]], "has no key 'title' under rules > A5."),
        ("priority_rules", "recent_meeting_points:", 1, lambda cfg: cfg["priority_rules"]["recent_meeting_points"], "has no key 'recent_meeting_points'."),
    ],
)
def test_the_keys_the_check_of_november_26_removed_are_named_with_their_file(settings_copy, name, line, nth, read, said):
    _drop(settings_copy / f"{name}.yaml", line, nth)
    with pytest.raises(loader.MissingSetting) as found:
        read(loader.load_all())  # the rules read them this way (stages.py, recommend.py, priority.py)
    assert str(found.value) == f"The settings file config/{name}.yaml {said} Put the file back as it was (git checkout config/{name}.yaml) and start again."


@pytest.mark.parametrize(
    "name, line, address, also, said",
    [
        # Today's five words are said on Pipeline and on a company's page too (the build specification, decision 23:
        # one vocabulary), so those pages read the same key and say the same sentence; the Ask box does not read it
        ("today", "find: Verify", "/api/monday", ("/api/pipeline", "/api/accounts/{abc}"), "The settings file config/today.yaml has no key 'find' under my_monday > headings."),
        ("ask", "prompt_version:", "/api/accounts/{abc}/ask", (), "The settings file config/ask.yaml has no key 'prompt_version'."),
    ],
)
def test_a_page_whose_setting_is_missing_says_which_and_the_other_pages_go_on(built, settings_copy, name, line, address, also, said):
    """Today without one of its headings, Ask without its prompt_version: that page says the file and the key in one
    sentence (it said "Something went wrong on this computer."), and so does every page that reads the same key;
    every other page works."""
    import warnings

    from dashboard import access
    from server import app as service

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from fastapi.testclient import TestClient

    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760")
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers={"X-Calder": "1"}).status_code == 200
    abc = next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")
    _drop(settings_copy / f"{name}.yaml", line)
    loader.load_all.cache_clear()
    reply = client.get(address.format(abc=abc))
    assert reply.status_code == 503 and reply.json() == {"problem": f"{said} Put the file back as it was (git checkout config/{name}.yaml) and start again."}
    same = [item.format(abc=abc) for item in also]
    for other in same:
        assert client.get(other).json() == reply.json(), other
    for other in ("/api/monday", "/api/pipeline", f"/api/accounts/{abc}", f"/api/accounts/{abc}/ask"):
        if other != address.format(abc=abc) and other not in same:
            assert client.get(other).status_code == 200, other


def test_the_backup_dashboard_says_the_sentence_too(built, settings_copy):
    """The Streamlit backup (bash start.sh --old) shows the same sentence, not a Python traceback."""
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT
    from dashboard import access

    _drop(settings_copy / "today.yaml", "find: Verify")
    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=60).run()
    at.selectbox[0].set_value("daniel").run()
    at.text_input[0].set_value(access.find("daniel")["passcode"]).run()
    next(button for button in at.button if button.label == "Sign in").click().run()
    assert not at.exception, [item.message for item in at.exception]
    assert [item.value for item in at.error] == ["The settings file config/today.yaml has no key 'find' under my_monday > headings. Put the file back as it was (git checkout config/today.yaml) and start again."]


# -- One command that checks everything before a start (November 27, 2026).


def test_the_check_before_a_start_says_all_read_or_the_sentences(built, monkeypatch, capsys):
    import subprocess
    import sys

    from calder_abm import check_settings
    from calder_abm.paths import PROJECT
    from dashboard import access

    capsys.readouterr()
    assert check_settings.main([]) == 0 and capsys.readouterr().out == "Settings: all read.\n"
    # as a command, from the project folder, as the starter would run it
    done = subprocess.run([sys.executable, "-m", "calder_abm.check_settings"], cwd=PROJECT, capture_output=True, text=True, timeout=600)
    assert (done.returncode, done.stdout, done.stderr) == (0, "Settings: all read.\n", "")
    # a stop: its sentence, and no "all read"; a note: its sentence, then "all read" (the start goes on)
    monkeypatch.setitem(access.find("daniel"), "role", "account-leader")
    assert check_settings.main([]) == 1
    out = capsys.readouterr().out
    assert out.startswith("The settings file config/roles.yaml has 'account-leader' under users > daniel > role") and "all read" not in out
    monkeypatch.setitem(access.find("daniel"), "role", "account_leader")
    monkeypatch.setitem(loader.load_all()["today"]["data_packages"], "folder", "Data package")
    assert check_settings.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "The folder Data package, named in config/today.yaml, is not in the project folder, so no data package is offered.",
        "Settings: all read.",
    ]
    # --quiet, for a starter that runs the service next (the service says the notes): only what stops the start
    assert check_settings.main(["--quiet"]) == 0 and capsys.readouterr().out == ""
    monkeypatch.setitem(access.find("daniel"), "role", "account-leader")
    assert check_settings.main(["--quiet"]) == 1 and capsys.readouterr().out.startswith("The settings file config/roles.yaml has 'account-leader'")


def test_a_settings_file_that_cannot_be_read_is_the_only_sentence(settings_copy, capsys):
    from calder_abm import check_settings

    (settings_copy / "headings.yaml").write_text("\tkinds: []\n", encoding="utf-8")
    assert check_settings.main([]) == 1
    out = capsys.readouterr().out
    assert out.startswith("The settings file config/headings.yaml could not be read, line 1: found character '\\t' that cannot start any token.") and out.count("\n") == 1


def test_a_check_that_cannot_finish_never_stops_a_start(monkeypatch):
    from calder_abm import check_settings

    def broken():
        raise OSError("the disk said no")

    monkeypatch.setattr(check_settings, "_packages", broken)
    assert check_settings.problems() == ([], ["One check of the settings could not finish (packages: OSError: the disk said no). The start goes on."])


# -- config/source_mappings.yaml: a heading or a value removed, or an alias that points at nothing, stops the start
# with the file and the key (November 27, 2026). Before: silent. Week 1 still said "3 tables read, 5 rows used." and
# "Nimblepath Software moved from Qualified to Discovery." was gone from Changed.

MAPPINGS_BACK = "Put the file back as it was (git checkout config/source_mappings.yaml) and start again."
ACTIVITY_COLUMNS = "activity_id, company_name, person_name, role, activity_type, occurred_at, received_at, program_id, opportunity_id, subject, outcome"


def test_the_mappings_on_file_read_every_heading_and_value_of_the_data_packages():
    from calder_abm import check_settings

    assert check_settings.mapping_problems(loader.load_all()["source_mappings"]) == []
    assert len(check_settings.agreed_packages()) == 5 and check_settings.package_mapping_problems() == []


@pytest.mark.parametrize(
    "old, new, said",
    [
        (
            "      Activity Type: activity_type\n",
            "",
            "The settings file config/source_mappings.yaml does not read the heading 'Activity Type' of 2026-11-16 Week 1.xlsx, sheet Meetings (and 3 more data packages): "
            "it is not under intake > column_aliases > crm_activities.csv.",
        ),
        (
            "      Activity Type: activity_type\n",
            "      Activity Type: activity_typ\n",
            "The settings file config/source_mappings.yaml has 'activity_typ' under intake > column_aliases > crm_activities.csv > Activity Type, "
            f"which is not a column of crm_activities.csv ({ACTIVITY_COLUMNS}).",
        ),
        (
            "      discovery meeting: discovery_meeting\n",
            "",
            "The settings file config/source_mappings.yaml does not know the value 'Discovery meeting' in 2026-11-16 Week 1.xlsx, sheet Meetings: "
            "it is not under intake > value_aliases > crm_activities.csv.",
        ),
        (
            "      proposal sent: sent\n",
            "",
            "The settings file config/source_mappings.yaml does not know the value 'Proposal sent' in 2026-11-23 Week 2.xlsx, sheet Proposals: "
            "it is not under intake > value_aliases > proposals.csv.",
        ),
        (
            "      discovery meeting: discovery_meeting\n",
            "      discovery meeting: discovery_meting\n",
            "The settings file config/source_mappings.yaml has 'discovery_meting' under intake > value_aliases > crm_activities.csv > discovery meeting, which is not a word the rules "
            "know (discovery_meeting, inbound_inquiry, meeting_cancelled, meeting_decider, meeting_requested, meeting_staff, verbal_yes).",
        ),
        (
            "    crm_activities.csv: [company_name, occurred_at, received_at]",
            "    crm_activities.csv: [company_nam, occurred_at, received_at]",
            f"The settings file config/source_mappings.yaml has 'company_nam' under intake > essential > crm_activities.csv, which is not a column of crm_activities.csv ({ACTIVITY_COLUMNS}).",
        ),
        (
            "    crm_activities.csv:\n      Company: company_name\n",
            "    crm_activities.csv:\n",
            "The settings file config/source_mappings.yaml does not read 2026-11-16 Week 1.xlsx, sheet Meetings (and 3 more data packages): read as activities. Missing company_name. "
            "The sheet was not used, and nothing was filled in.",
        ),
    ],
    ids=["heading removed", "heading mistyped", "value removed", "proposal value removed", "value word mistyped", "essential mistyped", "company heading removed"],
)
def test_a_mapping_that_no_longer_reads_the_data_packages_stops_the_start(settings_copy, old, new, said):
    from calder_abm import check_settings

    path = settings_copy / "source_mappings.yaml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert check_settings.problems() == ([f"{said} {MAPPINGS_BACK}"], [])


def test_the_start_stops_on_the_heading_that_was_removed_in_silence(built, settings_copy, monkeypatch, capsys):
    import uvicorn

    from server import site
    from server.__main__ import main

    _drop(settings_copy / "source_mappings.yaml", "Activity Type: activity_type")
    monkeypatch.setattr(uvicorn, "run", lambda *_args, **_options: None)
    monkeypatch.setattr(site, "problem", lambda: "")
    capsys.readouterr()
    assert main(["--port", "8882"]) == 1
    assert capsys.readouterr().out.startswith("The settings file config/source_mappings.yaml does not read the heading 'Activity Type' of 2026-11-16 Week 1.xlsx, sheet Meetings")


# -- A value the rules cannot use: the file and its place (November 27, 2026). Before: a traceback of 26 to 30 lines
# ending "TypeError: bad operand type for unary -: 'str'" (windows: [30 330], a comma left out), "ValueError: Invalid
# isoformat string: '11/11/2026'", or "TypeError: Object of type date is not JSON serializable" (a day without quotes).


def _change(path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path.name, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_number_written_wrongly_is_named_where_the_rules_use_it(settings_copy):
    from calder_abm.marketing_measures import _in_window
    from calder_abm.util import add_days

    _change(settings_copy / "marketing_measures.yaml", "windows: [30, 330]", "windows: [30 330]")
    _change(settings_copy / "scenario.yaml", '  - "2026-11-11"', '  - "11/11/2026"')
    _change(settings_copy / "stage_rules.yaml", "stall_quiet_days: 45\n", "stall_quiet_days: 45 days\n")
    cfg = loader.load_all()
    review, window = cfg["scenario"]["review_dates"][0], cfg["marketing_measures"]["windows"][0]
    with pytest.raises(TypeError) as said:
        _in_window("2025-04-01", review, window)  # as the build calls it: the code that failed also holds a day
    assert loader.explain(said.value) == (
        "The settings file config/marketing_measures.yaml has '30 330' under windows > item 1, which is not a number. "
        "Put the file back as it was (git checkout config/marketing_measures.yaml) and start again."
    )
    with pytest.raises(ValueError) as said:
        add_days(cfg["scenario"]["review_dates"][-1], 1)
    assert loader.explain(said.value) == (
        "The settings file config/scenario.yaml has '11/11/2026' under review_dates > item 4, which is not a day written as YYYY-MM-DD, "
        "for example 2026-11-11. Put the file back as it was (git checkout config/scenario.yaml) and start again."
    )
    with pytest.raises(ValueError) as said:
        int(cfg["stage_rules"]["stall_quiet_days"])
    assert loader.explain(said.value).startswith("The settings file config/stage_rules.yaml has '45 days' under stall_quiet_days, which is not a number.")


def test_a_day_without_quotes_is_the_same_day(settings_copy):
    _change(settings_copy / "scenario.yaml", '  - "2026-11-11"', "  - 2026-11-11")
    assert loader.load_all()["scenario"]["review_dates"] == ["2025-05-12", "2025-11-11", "2026-05-12", "2026-11-11"]


def test_an_error_with_no_value_from_the_settings_keeps_its_traceback(settings_copy):
    """A fault of the code or of a data file is not blamed on a setting: explain says nothing, and the error stays."""
    loader.load_all()
    data = "".join(["30", " 330"])  # the same words as a setting, but from somewhere else
    with pytest.raises(TypeError) as said:
        -data
    assert loader.explain(said.value) is None
    with pytest.raises(ValueError) as said:
        int("not from the settings")
    assert loader.explain(said.value) is None
    assert loader.explain(KeyError("windows")) is None and loader.explain(TypeError("bad operand type for unary -: 'str'")) is None
    # a library's error that quotes words a settings file also holds ('yes' is a relationship alias) blames no setting
    assert loader.explain(ValueError("the answer 'yes' was not expected here")) is None
    assert loader.explain(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")) is None


def test_the_build_stops_with_the_sentence_not_a_traceback(settings_copy, tmp_path, monkeypatch, capsys):
    import sys

    from calder_abm import pipeline

    monkeypatch.setenv("CALDER_DATA_DIR", str(tmp_path / "data"))  # a list of its own: the session's list is not touched
    monkeypatch.setenv("CALDER_PARTNER_OUT", str(tmp_path / "partner.html"))
    monkeypatch.setattr(sys, "argv", ["calder_abm.pipeline", "--messy"])
    _change(settings_copy / "marketing_measures.yaml", "windows: [30, 330]", "windows: [30 330]")
    with pytest.raises(SystemExit) as stopped:
        pipeline.main()
    assert str(stopped.value.code).startswith("The settings file config/marketing_measures.yaml has '30 330' under windows > item 1, which is not a number.")


def test_a_page_whose_number_is_written_as_a_word_says_which(built, settings_copy):
    """A page-only setting that cannot be used (Today's look_back_days written "thirty"): that page says the file and
    the place; the service's own answer for a fault of the code is kept for every other error."""
    import warnings

    from dashboard import access
    from server import app as service

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from fastapi.testclient import TestClient

    _change(settings_copy / "today.yaml", "look_back_days: 30", "look_back_days: thirty")
    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760", raise_server_exceptions=False)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers={"X-Calder": "1"}).status_code == 200
    reply = client.get("/api/monday")
    assert reply.status_code == 503 and reply.json() == {
        "problem": "The settings file config/today.yaml has 'thirty' under day_by_day > look_back_days, which is not a number. "
        "Put the file back as it was (git checkout config/today.yaml) and start again."
    }
    assert client.get("/api/pipeline").status_code == 200


def test_a_value_error_that_is_not_a_setting_gets_the_services_own_answer(built, monkeypatch):
    import warnings

    from dashboard import access
    from dashboard.views import monday
    from server import app as service

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from fastapi.testclient import TestClient

    def broken(*_args, **_kwargs):
        raise ValueError("a fault of the code, not of a setting")

    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760", raise_server_exceptions=False)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers={"X-Calder": "1"}).status_code == 200
    monkeypatch.setattr(monday, "page", broken)
    reply = client.get("/api/monday")
    assert reply.status_code == 500 and reply.json()["problem"].startswith(service.WENT_WRONG.split(" The window")[0])


def test_the_backup_dashboard_names_a_number_written_as_a_word(built, settings_copy):
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT
    from dashboard import access

    _change(settings_copy / "today.yaml", "look_back_days: 30", "look_back_days: thirty")
    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=60).run()
    at.selectbox[0].set_value("daniel").run()
    at.text_input[0].set_value(access.find("daniel")["passcode"]).run()
    next(button for button in at.button if button.label == "Sign in").click().run()
    assert not at.exception, [item.message for item in at.exception]
    assert [item.value for item in at.error] == [
        "The settings file config/today.yaml has 'thirty' under day_by_day > look_back_days, which is not a number. "
        "Put the file back as it was (git checkout config/today.yaml) and start again."
    ]


def test_a_settings_file_that_is_gone_emptied_or_not_text_is_one_sentence(settings_copy):
    """Before: FileNotFoundError, UnicodeDecodeError, or "'NoneType' object is not subscriptable" far from the file."""
    (settings_copy / "tone.yaml").unlink()
    with pytest.raises(loader.SettingsError, match=r"^The settings file config/tone\.yaml is not there\. Put the file back as it was \(git checkout config/tone\.yaml\) and start again\.$"):
        loader.read_settings("tone")
    (settings_copy / "icp.yaml").write_text("", encoding="utf-8")
    with pytest.raises(loader.SettingsError, match=r"^The settings file config/icp\.yaml holds no settings: it is empty, or it is not written as keys and values\. "):
        loader.read_settings("icp")
    (settings_copy / "icp.yaml").write_text("just one line of text\n", encoding="utf-8")
    with pytest.raises(loader.SettingsError, match=r"config/icp\.yaml holds no settings"):
        loader.read_settings("icp")
    (settings_copy / "trace.yaml").write_bytes("label: Café\n".encode("cp1252"))  # saved by a Windows editor
    with pytest.raises(loader.SettingsError, match=r"^The settings file config/trace\.yaml is not saved as UTF-8 text\. "):
        loader.read_settings("trace")


def test_an_attention_label_today_needs_is_named_with_its_file(settings_copy):
    """The playbook's words are settings (RULES.md rule 9), and Today needs three of its labels. One renamed ("Act now" to
    "Act today") gave a bare KeyError: 'Act now' and Today said "Something went wrong"; now the start stops on it."""
    from calder_abm import check_settings

    _change(settings_copy / "action_playbook.yaml", "label: Act now", "label: Act today")
    assert check_settings.problems() == (
        ["The settings file config/action_playbook.yaml has no key 'Act now' under attention_order. Put the file back as it was (git checkout config/action_playbook.yaml) and start again."],
        [],
    )


def test_in_a_folder_that_is_not_a_clone_no_sentence_says_git_checkout(copy, tmp_path, monkeypatch):
    """Found by the launch tester on November 28, 2026: in the folder a teammate unzipped, every settings sentence
    ended "(git checkout config/….yaml)". That folder is not a clone, and on a Mac without the developer tools typing
    git opens a box that offers to install them. There the sentence says where the file comes from: the zip."""
    assert loader.from_git()  # the tests run in a clone: its sentences keep the command (every test above)
    assert loader.from_git(tmp_path) is False
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")  # a worktree's .git is a file
    assert loader.from_git(tmp_path) is True
    monkeypatch.setattr(loader, "from_git", lambda folder=None: False)
    back = ("Put the file back as it was (unzip the file you were sent again and copy config/today.yaml from it into this folder, "
            "or take it from the shared copy) and start again.")
    assert loader.put_back("today") == back
    path = copy / "today.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\tdays: 3\n", encoding="utf-8")
    with pytest.raises(loader.SettingsError) as said:
        loader.read_settings("today")
    assert str(said.value).startswith("The settings file config/today.yaml could not be read, line ") and str(said.value).endswith(back)
    assert "git" not in str(said.value)
    with pytest.raises(loader.MissingSetting) as gone:
        loader.read_settings("roles")["no_such_key"]
    assert "git" not in str(gone.value) and "copy config/roles.yaml from it" in str(gone.value)


# -- A key the tool does not read, and a value that is not of its kind (the launch tester, November 28, 2026).


def test_the_shape_on_file_fits_the_settings_files_as_they_came():
    """After adding a key to a settings file on purpose, write the shape again:
    python -m calder_abm.check_settings --write-shape   (and commit calder_abm/settings_shape.json)."""
    from calder_abm import settings_shape

    hint = "a settings file has a new key: run  python -m calder_abm.check_settings --write-shape  and commit calder_abm/settings_shape.json"
    assert settings_shape.problems() == ([], []), hint
    kept = settings_shape.kept()
    assert sorted(kept) == sorted(path.stem for path in CONFIG.glob("*.yaml")), hint
    assert kept["today"]["closed"] and kept["today"]["keys"]["follow_added_files"] == "bool" and kept["today"]["keys"]["days_kept"] == "number"
    # a table a person adds to stays open: the headings of an export
    assert kept["source_mappings"]["keys"]["intake"]["keys"]["column_aliases"]["keys"]["notes.csv"]["closed"] is False


@pytest.mark.parametrize(
    "name, old, new, said",
    [
        ("today", "days_kept: 7\n", "days_kept: 7\ndays_kep: 3\n", "has the key 'days_kep', which the tool does not read. The nearest key it reads is 'days_kept'."),
        ("today", "follow_added_files: true", "follow_added_files: maybe", "has 'maybe' under follow_added_files, which is not true or false."),
        ("today", "days_kept: 7\n", "days_kept: seven\n", "has 'seven' under days_kept, which is not a number."),
        ("today", "data_packages:\n", "data_packages: none here\ndata_packs:\n", "has the key 'data_packs', which the tool does not read. The nearest key it reads is 'data_packages'."),
        ("stage_rules", "stall_quiet_days: 45\n", "stall_quiet_days: 45\nstall_quite_days: 30\n", "has the key 'stall_quite_days', which the tool does not read. The nearest key it reads is 'stall_quiet_days'."),
        ("roles", "sign_in:\n", "sign_in: daniel\nsign_inn:\n", "has the key 'sign_inn', which the tool does not read. The nearest key it reads is 'sign_in'."),
    ],
)
def test_a_misspelt_key_and_a_value_of_the_wrong_kind_stop_the_start_with_one_sentence(settings_copy, capsys, name, old, new, said):
    from calder_abm import check_settings

    assert check_settings.main([]) == 0 and capsys.readouterr().out == "Settings: all read.\n"
    _change(settings_copy / f"{name}.yaml", old, new)
    loader.load_all.cache_clear()
    assert check_settings.main([]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f"The settings file config/{name}.yaml {said} Put the file back as it was (git checkout config/{name}.yaml) and start again."
    assert "all read" not in lines and not any("could not finish" in line for line in lines)  # sentences only
    assert check_settings.main(["--quiet"]) == 1


def test_a_key_deeper_in_a_file_is_a_note_and_an_added_heading_is_nothing(settings_copy, capsys):
    from calder_abm import check_settings

    _change(settings_copy / "today.yaml", "  days_shown: 7\n", "  days_shwn: 7\n")
    _change(settings_copy / "source_mappings.yaml", "    notes.csv:\n", "    notes.csv:\n      A heading of my own: body\n")
    _change(settings_copy / "today.yaml", "days_kept: 7\n", "days_kept:\n")  # left empty: not held to a kind (the tool has its own word for it)
    loader.load_all.cache_clear()
    assert "A heading of my own" in loader.load_all()["source_mappings"]["intake"]["column_aliases"]["notes.csv"]
    assert check_settings.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "The settings file config/today.yaml has the key 'days_shwn' under day_by_day, which the tool does not read. If 'days_shown' was meant, correct it. The start goes on.",
        "Settings: all read.",
    ]
    assert check_settings.main(["--quiet"]) == 0 and capsys.readouterr().out == ""


def test_every_true_or_false_and_every_number_in_every_settings_file_is_held_to_its_kind():
    """In memory, on a copy: each switch set to a word and each number to a word is one sentence that names its place."""
    import copy as copying

    from calder_abm import settings_shape

    kept = settings_shape.kept()
    cfg = loader.load_all()
    seen = {"bool": 0, "number": 0}

    def places(node, at=()):
        if isinstance(node, dict):
            for key, value in node.items():
                yield from places(value, (*at, key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                yield from places(value, (*at, index))
        elif isinstance(node, (bool, int, float)):
            yield at, node

    for name in kept:
        plain = copying.deepcopy(cfg[name])
        for at, value in list(places(plain))[:40]:  # the first forty of a file are enough to hold the walk
            changed = copying.deepcopy(plain)
            block = changed
            for part in at[:-1]:
                block = block[part]
            if isinstance(block, list) and len({settings_shape.kind_of(item) for item in block}) > 1:
                continue  # a list of mixed kinds is held to nothing
            dict.__setitem__(block, at[-1], "maybe") if isinstance(block, dict) else block.__setitem__(at[-1], "maybe")
            stops, _notes = settings_shape.compare(name, changed, kept[name])
            kind = settings_shape.kind_of(value)
            if not stops:
                continue  # a key whose kind differs from item to item in one list is held to nothing
            seen[kind] += 1
            assert len(stops) == 1 and stops[0].startswith(f"The settings file config/{name}.yaml has 'maybe' under "), (name, at, stops)
            assert f"which is not {settings_shape.KINDS[kind]}. Put the file back" in stops[0], (name, at, stops)
    assert seen["bool"] > 20 and seen["number"] > 100, seen
