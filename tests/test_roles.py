"""Sign-in and one view per kind of user. The rules are in config/roles.yaml. No network."""

from __future__ import annotations

import csv
import html
import re

from calder_abm.config_loader import load_all
from dashboard import access

LEADERS = ["Maya Okafor", "Daniel Reyes", "Sofia Lindqvist", "Tom Becker"]


def _text(at) -> str:
    return html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption) + list(at.main.subheader)))


def test_every_listed_company_has_one_owner_and_off_list_companies_have_none(messy):
    owners = {row[0]: row[1] for row in messy.execute("SELECT owner, COUNT(*) FROM accounts WHERE on_target_list = 1 GROUP BY owner")}
    assert owners == {name: 30 for name in LEADERS}
    assert messy.execute("SELECT COUNT(*) FROM accounts WHERE on_target_list = 0 AND COALESCE(owner, '') != ''").fetchone()[0] == 0
    names = [user["name"] for user in load_all()["roles"]["users"] if user["role"] == "account_leader"]
    assert names == LEADERS


def test_the_passcode_is_checked_and_a_wrong_one_opens_nothing(built, monkeypatch):
    assert access.check("maya", "maya-2026")["name"] == "Maya Okafor"
    for user_id, code in (("maya", "daniel-2026"), ("maya", ""), ("maya", None), ("nobody", "maya-2026"), (None, "")):
        assert access.check(user_id, code) is None
    # a space before or after it, or Caps Lock, is not a wrong passcode (the browser test hard.py, case 10); a space
    # inside it, or another person's, still is, and a passcode written with a capital letter is typed exactly
    for typed in ("maya-2026 ", " maya-2026", "\tmaya-2026\n", "MAYA-2026", " Maya-2026 "):
        assert access.check("maya", typed)["name"] == "Maya Okafor", typed
    for typed in ("maya -2026", "maya-2026x", "DANIEL-2026", " ", "maya2026"):
        assert access.check("maya", typed) is None, typed
    monkeypatch.setitem(access.find("maya"), "passcode", "Maya-2026")
    assert access.check("maya", " Maya-2026 ") and not access.check("maya", "maya-2026") and not access.check("maya", "MAYA-2026")
    monkeypatch.undo()
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT

    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
    # before sign-in: no menu, no table, no company
    assert not at.radio and not at.dataframe and 'class="ch-hero"' not in _text(at)
    at.selectbox[0].set_value("anne").run()
    at.text_input[0].set_value("wrong").run()
    next(button for button in at.button if button.label == "Sign in").click().run()
    assert [e.value for e in at.error] == ["That passcode does not match. Nothing was opened."]
    assert not at.radio and not at.dataframe
    # the passcodes are never written on the page
    page = _text(at) + "\n".join(str(box.options) for box in at.selectbox)
    assert not any(user["passcode"] in page for user in access.users())


def test_who_sees_which_companies():
    rows = [{"account_name": "A", "owner": "Maya Okafor"}, {"account_name": "B", "owner": "maya okafor "}, {"account_name": "C", "owner": "Tom Becker"}, {"account_name": "D", "owner": ""}]
    assert [r["account_name"] for r in access.visible(access.find("maya"), rows)] == ["A", "B"]
    assert [r["account_name"] for r in access.visible(access.find("tom"), rows)] == ["C"]
    assert access.visible(access.find("anne"), rows) == rows
    assert access.visible(access.find("hannah"), rows) == [] and access.visible(access.find("sam"), rows) == []
    # a company with no owner belongs to no account leader
    assert not access.owns(access.find("maya"), "") and not access.owns(access.find("maya"), None)


def test_an_account_leader_sees_only_their_own_companies(built, messy, app_as, pipeline_table):
    mine = {row[0] for row in messy.execute("SELECT account_name FROM accounts WHERE owner = 'Maya Okafor'")}
    at = app_as("maya")
    assert list(at.radio[0].options) == ["Today", "Pipeline", "Account", "For the partners"]
    at.radio[0].set_value("Pipeline").run()
    assert "Your 30 companies" in _text(at)
    table = pipeline_table(at)
    assert set(table["Company"]) == mine and "ABC Corp" not in mine
    assert "Account leader" not in table.columns
    at.radio[0].set_value("Account").run()
    box = next(box for box in at.main.selectbox if box.label == "Company")
    assert set(box.options) == mine
    assert at.session_state["account"] in mine
    # nothing of marketing, the overview, the files or the export
    body = _text(at) + "\n".join(row.value for row in at.sidebar.caption)
    for words in ("Marketing programs", "Budget", "Open data", "Data health", "Account leaders"):
        assert words not in body, words
    assert not at.sidebar.get("download_button")
    # ABC Corp belongs to Daniel Reyes, and he gets it
    theirs = app_as("daniel", page="Pipeline")
    assert "ABC Corp" in set(pipeline_table(theirs)["Company"])
    assert theirs.session_state["user_id"] == "daniel"


def test_the_marketing_leader_sees_programs_and_touched_companies_but_no_company_page(built, messy, app_as):
    at = app_as("hannah")
    assert not at.radio  # one page only
    body = _text(at)
    assert "Marketing on November 11, 2026" in body and "Which companies a program touched" in body
    assert 'class="ch-hero"' not in body and "Questions to confirm before you call" not in body
    assert not at.sidebar.get("download_button")
    program = next(box for box in at.main.selectbox if box.label == "Program")
    when = next(box for box in at.main.selectbox if box.label == "When")
    names = {row["program_name"]: row["program_id"] for row in messy.execute("SELECT program_name, program_id FROM programs")}
    for name in ("Research reports", "Executive roundtables"):
        program.set_value(name).run()
        for label, window in (("Last 30 days", 30), ("Last 330 days", 330)):
            when.set_value(label).run()
            expected = int(messy.execute(
                "SELECT value_num FROM marketing_measures WHERE review_date = '2026-11-11' AND scope = ? AND measure_key = 'companies_touched' AND window_days = ?",
                (names[name], window),
            ).fetchone()[0])
            shown = len(at.dataframe[1].value) if len(at.dataframe) > 1 else 0
            assert shown == expected, (name, window)
            if shown:
                assert list(at.dataframe[1].value.columns) == ["Company", "Stage on this date", "First touch", "Last touch", "Touches"]


def test_management_sees_everything_with_the_owner_and_can_drill_down(built, app_as, pipeline_table):
    at = app_as("anne")
    assert list(at.radio[0].options) == ["Overview", "For the partners", "Pipeline", "Account", "Marketing"]
    leaders = next(frame.value for frame in at.dataframe if "Account leader" in frame.value.columns)
    assert list(leaders["Account leader"]) == sorted(LEADERS) + ["No owner named"]
    assert list(leaders["Companies"]) == [30, 30, 30, 30, 3]
    verdicts = next(frame.value for frame in at.dataframe if list(frame.value.columns) == ["Program", "Budget", "Verdict"])
    assert len(verdicts) == 12
    assert at.sidebar.get("download_button")
    at.radio[0].set_value("Pipeline").run()
    assert len(pipeline_table(at)) == 123

    def choose(name: str) -> None:
        # the box is found again each time: after a run, the one found before belongs to the page as it was
        next(box for box in at.main.selectbox if box.label == "Account leader").set_value(name).run()

    choose("Sofia Lindqvist")
    table = pipeline_table(at)
    assert len(table) == 30 and set(table["Account leader"]) == {"Sofia Lindqvist"} and "Ivenbrook Energy" in set(table["Company"])
    choose("No owner named")
    assert len(pipeline_table(at)) == 3 and at.session_state["page"] == "Pipeline"


def test_the_data_admin_sees_the_files_and_no_company(built, app_as):
    at = app_as("sam")
    assert not at.radio and not at.dataframe[0].value.empty
    body = _text(at)
    assert 'class="ch-hero"' not in body and "Marketing on" not in body
    assert "Add to the account list" in [button.label for button in at.button]


def test_sign_out_forgets_the_person_and_what_they_had_open(built, app_as, pipeline_table):
    at = app_as("daniel")
    at.radio[0].set_value("Account").run()
    assert at.session_state["account"] == "ABC Corp"
    next(button for button in at.sidebar.button if button.label == "Sign out").click().run()
    assert "user_id" not in at.session_state and "account" not in at.session_state
    assert not at.radio and [box.label for box in at.selectbox] == ["Who are you?"]
    # the next person starts on their own first page, not on the last person's company
    at.selectbox[0].set_value("maya").run()
    at.text_input[0].set_value("maya-2026").run()
    next(button for button in at.button if button.label == "Sign in").click().run()
    assert at.session_state["page"] == "Today" and "ABC Corp" not in _text(at)
    at.radio[0].set_value("Pipeline").run()
    assert "ABC Corp" not in set(pipeline_table(at)["Company"])


def test_a_supplied_target_list_names_its_own_owners(tmp_path, monkeypatch):
    """An "Owner" heading on a supplied export is read as the company's owner; a blank stays blank."""
    from calder_abm import intake
    from calder_abm.db import connect

    monkeypatch.setenv("CALDER_AI", "off")
    folder = tmp_path / "in"
    folder.mkdir()
    with (folder / "accounts_export.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Account Name", "Website", "Account Owner"])
        writer.writerow(["Juniper Grain Cooperative", "junipergrain.example", "Tom Becker"])
        writer.writerow(["Larch Street Clinics", "larchstreet.example", ""])
    report = intake.run(folder, tmp_path / "out")
    assert "unused headings" not in report
    conn = connect(tmp_path / "out" / "calder_abm.db")
    try:
        assert dict(conn.execute("SELECT account_name, owner FROM accounts").fetchall()) == {"Juniper Grain Cooperative": "Tom Becker", "Larch Street Clinics": ""}
    finally:
        conn.close()


def test_the_sign_in_screen_offers_one_person_and_the_others_are_kept(built, monkeypatch):
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT

    # the setting on file: the presentation shows one user, the account leader Daniel Reyes
    monkeypatch.delenv("CALDER_SIGN_IN")
    assert load_all()["roles"]["sign_in"] == {"offer": ["daniel"]}
    assert [user["id"] for user in access.offered()] == ["daniel"]
    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
    assert list(at.selectbox[0].options) == ["Daniel Reyes · Account leader"] and at.selectbox[0].value == "daniel"
    page = _text(at)
    assert "You sign in as Daniel Reyes, account leader. This is a demonstration sign-in, not real security." in page
    assert not [user["name"] for user in access.users() if user["id"] != "daniel" and user["name"] in page]
    # beside the form: the four answers the tool gives an account leader for each company
    panel = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-four"' in row.value)
    assert re.findall(r"<li>(.*?)</li>", panel) == ["Who do I call?", "What do I do next?", "Why?", "What do we still not know?"]
    assert "For each of your companies, every week:" in panel and "Every answer shows the record it came from." in panel
    at.text_input[0].set_value(access.find("daniel")["passcode"]).run()
    next(button for button in at.button if button.label == "Sign in").click().run()
    assert not at.exception and list(at.sidebar.radio[0].options) == ["Today", "Pipeline", "Account", "For the partners"]

    # nothing else about the other six changed: they are all still there, with their roles and passcodes
    assert [user["id"] for user in access.users()] == ["maya", "daniel", "sofia", "tom", "hannah", "anne", "sam"]
    assert access.check("anne", "anne-2026")["role"] == "management" and access.pages(access.find("sam")) == ["Open data"]
    # and they can be offered again: everyone, or the people named
    monkeypatch.setenv("CALDER_SIGN_IN", "all")
    assert [user["id"] for user in access.offered()] == [user["id"] for user in access.users()]
    monkeypatch.setenv("CALDER_SIGN_IN", "daniel, sam")
    assert [user["id"] for user in access.offered()] == ["daniel", "sam"]
    # an account leader can start again from the sidebar; the data admin does it on Open data
    assert [user["id"] for user in access.users() if access.can_start_again(user)] == ["maya", "daniel", "sofia", "tom"]


# -- A setting in config/roles.yaml that matches nothing is named at the start (November 27, 2026). Before: a wrong id
# in sign_in.offer offered all seven people; a wrong role gave "This role has no pages." after the sign-in; a name
# typed wrongly gave an empty Today ("No company on the list names you as its owner"), and the window said nothing.

ROLES_BACK = "Put the file back as it was (git checkout config/roles.yaml) and start again."
EVERY_ID = "maya, daniel, sofia, tom, hannah, anne, sam"


def _start(monkeypatch, capsys) -> tuple[int, list[str]]:
    """python -m server as the starter runs it, without listening: what it returns and what the window says."""
    import uvicorn

    from server import site
    from server.__main__ import main

    monkeypatch.setattr(uvicorn, "run", lambda *_args, **_options: None)
    monkeypatch.setattr(site, "problem", lambda: "")
    capsys.readouterr()
    code = main(["--port", "8882"])
    return code, capsys.readouterr().out.strip().splitlines()


def test_the_roles_on_file_match_everything_they_name():
    assert access.problems() == []


def test_a_mistyped_id_on_the_sign_in_offers_no_one_more_and_the_start_names_it(built, monkeypatch, capsys):
    monkeypatch.delenv("CALDER_SIGN_IN")
    sign_in = load_all()["roles"]["sign_in"]
    monkeypatch.setitem(sign_in, "offer", ["danial"])
    assert access.offered() == []  # it was all seven people, Maya first
    said = f"The settings file config/roles.yaml has 'danial' under sign_in > offer, which is not the id of a person in the file ({EVERY_ID}). {ROLES_BACK}"
    assert access.problems() == [said]
    assert _start(monkeypatch, capsys) == (1, [said])  # the window says it, and no page is offered
    monkeypatch.setitem(sign_in, "offer", ["danial", "daniel"])
    assert [user["id"] for user in access.offered()] == ["daniel"] and access.problems() == [said]
    monkeypatch.setitem(sign_in, "offer", "daniel")  # one id written without the brackets
    assert [user["id"] for user in access.offered()] == ["daniel"] and access.problems() == []
    monkeypatch.setitem(sign_in, "offer", 5)  # a number where an id belongs
    assert access.offered() == [] and access.problems()[0].startswith("The settings file config/roles.yaml has '5' under sign_in > offer, which is not the id of a person")
    monkeypatch.setenv("CALDER_SIGN_IN", "danial")
    assert access.offered() == []
    assert access.problems() == [f"CALDER_SIGN_IN names 'danial', which is not the id of a person in config/roles.yaml ({EVERY_ID}). The sign-in offers no one by that name."]


def test_a_role_or_a_page_that_is_not_one_is_named_at_the_start(built, monkeypatch, capsys):
    daniel = access.find("daniel")
    monkeypatch.setitem(daniel, "role", "account-leader")
    said = f"The settings file config/roles.yaml has 'account-leader' under users > daniel > role, which is not one of its roles (account_leader, marketing_leader, management, data_admin). {ROLES_BACK}"
    assert access.problems() == [said] and access.pages(daniel) == []
    assert _start(monkeypatch, capsys) == (1, [said])
    monkeypatch.setitem(daniel, "role", "account_leader")
    leader = load_all()["roles"]["roles"]["account_leader"]
    monkeypatch.setitem(leader, "pages", ["Today", "Pipline", "Account", "For the partners"])
    assert access.problems() == [
        f"The settings file config/roles.yaml has 'Pipline' under roles > account_leader > pages, which is not a page of the tool (Today, Pipeline, Account, Overview, For the partners, Marketing, Open data). {ROLES_BACK}"
    ]
    monkeypatch.setitem(leader, "pages", ["Today", "Pipeline", "Account", "For the partners"])
    monkeypatch.setitem(access.find("sam"), "id", "daniel")
    assert access.problems() == [f"The settings file config/roles.yaml has the id 'daniel' twice under users. {ROLES_BACK}"]


def test_an_account_leader_who_owns_no_company_is_a_line_in_the_window_not_a_stop(built, monkeypatch, capsys):
    from calder_abm import check_settings

    monkeypatch.setitem(access.find("daniel"), "name", "Danial Reyes")
    said = "No company on the account list names Danial Reyes as its owner (users > daniel > name in config/roles.yaml), so they see no company."
    assert check_settings.problems() == ([], [said])
    code, window = _start(monkeypatch, capsys)
    assert code == 0 and window[0] == said and window[-1].startswith("Calder Hollis: http://127.0.0.1:8882")


def test_the_backup_dashboard_says_a_mistyped_id_on_its_sign_in(built, monkeypatch):
    """bash start.sh --old runs no start check: its sign-in screen says the sentence instead of offering no one."""
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT

    monkeypatch.delenv("CALDER_SIGN_IN")
    monkeypatch.setitem(load_all()["roles"]["sign_in"], "offer", ["danial"])
    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
    assert not at.exception and list(at.selectbox[0].options) == []
    assert [item.value for item in at.error] == [f"The settings file config/roles.yaml has 'danial' under sign_in > offer, which is not the id of a person in the file ({EVERY_ID}). {ROLES_BACK}"]


# ---------------------------------------------------------------- the Ask AI box names only one's own companies

SAVED_FOR_DANIEL = "Only saved answers show on this computer. Saved answers need no key. There is one for Hart & Voss Logistics as of November 16, 2026, South Line Bank as of November 23, 2026 and ABC Corp as of November 30, 2026."
NONE_OF_YOURS = "Only saved answers show on this computer. No answer is saved for your companies yet."


def _service_as(user_id: str):
    import warnings

    from server import app as service

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient

    client = TestClient(service.create_app(), base_url="http://127.0.0.1:8760")
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers={"X-Calder": "1"}).status_code == 200
    return client


def test_the_ask_box_names_saved_answers_only_for_companies_the_person_may_open(built, messy, monkeypatch):
    """The saved answers are one file for everyone (ai_answers/ask.jsonl), and the ones that come with the tool are
    all about Daniel's companies. With no key on the computer the box says where a saved answer is: to Daniel by
    name, and to Maya, Sofia and Tom never by name (rule 13), on every one of their companies."""
    monkeypatch.setenv("CALDER_AI_LIVE", "off")  # saved answers only, whatever is on this computer; the same line as with no key
    owner = {row["account_name"]: row["owner"] or "" for row in messy.execute("SELECT account_name, owner FROM accounts")}
    for user_id in ("maya", "sofia", "tom"):
        client = _service_as(user_id)
        mine = client.get("/api/accounts").json()["companies"]
        not_mine = [name for name, who in owner.items() if who != access.find(user_id)["name"]]
        assert len(mine) == 30 and len(not_mine) >= 90
        for company in mine:
            said = client.get(f"/api/accounts/{company['id']}/ask").json()["saved_only"]
            assert said == NONE_OF_YOURS, (user_id, company["name"])
            assert not [name for name in not_mine if name in said]
    # Daniel's box says what it said before, on a company of his with no saved answer on this date
    daniel = _service_as("daniel")
    ids = {item["name"]: item["id"] for item in daniel.get("/api/accounts").json()["companies"]}
    assert daniel.get(f"/api/accounts/{ids['Blue Gate Retail']}/ask").json()["saved_only"] == SAVED_FOR_DANIEL
    # management opens every company and does not ask: no box, as before
    anne = _service_as("anne")
    assert anne.get(f"/api/accounts/{ids['ABC Corp']}/ask").status_code == 403


def test_the_saved_answers_line_follows_who_may_open_the_company_on_the_answers_date(messy, monkeypatch):
    """The function behind both pages (React and the backup dashboard). Management sees every company, so the line is
    whole; a colleague who covers for Daniel is told of his saved answers only on the dates of the cover, and each of
    those companies says whose it is."""
    from dashboard.views import ask_ai

    blue = messy.execute("SELECT account_id FROM accounts WHERE account_name = 'Blue Gate Retail'").fetchone()[0]
    whole = SAVED_FOR_DANIEL.removeprefix("Only saved answers show on this computer. ")
    assert ask_ai.saved_hint(messy, blue, "2026-11-11", access.find("daniel")) == whole
    assert ask_ai.saved_hint(messy, blue, "2026-11-11", access.find("anne")) == whole
    for user_id in ("maya", "sofia", "tom", "hannah", "sam"):
        assert ask_ai.saved_hint(messy, blue, "2026-11-11", access.find(user_id)) == "No answer is saved for your companies yet."
    monkeypatch.setitem(load_all()["roles"], "cover", [{"for": "daniel", "by": "maya", "from": "2026-11-10", "to": "2026-11-20", "reason": "holiday"}])
    assert ask_ai.saved_hint(messy, blue, "2026-11-11", access.find("maya")) == "Saved answers need no key. There is one for Hart & Voss Logistics (Daniel Reyes) as of November 16, 2026."
    assert ask_ai.saved_hint(messy, blue, "2026-11-11", access.find("sofia")) == "No answer is saved for your companies yet."
