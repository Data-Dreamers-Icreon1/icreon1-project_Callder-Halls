"""Ask AI how to read a table the rules do not know (dashboard/headings.py, config/headings.yaml): what is sent
holds no value and no name; code checks the model's choice; a passed answer is saved and replayed; the intake
reads a table by headings a person confirmed and refuses ones that do not fit. No network: a stand-in answers
where the model would, and it is never called without the press that carried the cost."""

from __future__ import annotations

import importlib.util
import json

import pytest

from calder_abm import intake
from calder_abm.config_loader import load_all
from calder_abm.paths import PROJECT
from dashboard import headings

OTHER = PROJECT / "Data packages" / "Other formats"
CALL_LOG = "My call log.csv"
GOOD = {
    "tables": [
        {
            "table": 1,
            "kind": "crm_activities.csv",
            "columns": [
                {"heading": "Customer", "column": "company_name"},
                {"heading": "Day", "column": "occurred_at"},
                {"heading": "Day", "column": "received_at"},
                {"heading": "What we did", "column": "activity_type"},
                {"heading": "Spoke to", "column": "person_name"},
                {"heading": "Their job", "column": "role"},
                {"heading": "Remarks", "column": "subject"},
            ],
        }
    ]
}
USAGE = {"input": 900, "output": 200}


def _tables() -> list[dict]:
    return intake.screen(OTHER, {})


def _with(**changes) -> dict:
    table = {**GOOD["tables"][0], **changes}
    return {"tables": [table]}


def test_the_practice_files_are_the_ones_the_script_writes(tmp_path):
    spec = importlib.util.spec_from_file_location("make_other_formats", PROJECT / "practice" / "make_other_formats.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    made = module.write(tmp_path)
    assert sorted(path.name for path in made) == sorted(path.name for path in OTHER.iterdir()) == ["HubSpot meetings.csv", CALL_LOG]
    for path in made:
        assert path.read_bytes() == (OTHER / path.name).read_bytes(), path.name


def test_the_settings_name_only_exports_and_columns_the_intake_reads():
    cfg = load_all()
    mappings = cfg["source_mappings"]
    essential = mappings["intake"]["essential"]
    kinds = headings.kinds(cfg)
    # every export the intake recognises by its headings can be chosen, and nothing else
    assert sorted(kinds) == sorted(essential) and sorted(cfg["headings"]["kinds"]) == sorted(essential)
    for name, kind in kinds.items():
        columns = mappings["files"][name]["columns"]
        assert set(kind["columns"]) <= set(columns), name
        assert set(cfg["headings"]["kinds"][name]["columns"]) <= set(columns), name
        # every column the intake needs is offered and marked, each with a label and a line for the model
        needed = {column for column, words in kind["columns"].items() if words["needed"]}
        assert needed == set(essential[name]), name
        assert all(words["label"] and words["what"] for words in kind["columns"].values()), name
    # the settings change what a page offers, not what a build writes
    from calder_abm import db

    assert "headings.yaml" in db._NOT_IN_BUILD


def test_the_rules_screen_the_files_first_and_say_what_they_cannot_read():
    by_name = {table["name"]: table for table in _tables()}
    hubspot, own = by_name["HubSpot meetings.csv"], by_name[CALL_LOG]
    assert (hubspot["kind"], hubspot["rows_used"], hubspot["rows_not_used"], hubspot["unused"]) == ("crm_activities.csv", 1, 0, [])
    assert own["kind"] == "" and own["headings"] == ["Customer", "Day", "What we did", "Spoke to", "Their job", "Remarks"]
    assert "not recognised" in own["lines"][0] and own["lines"][0].endswith("It was not read.")
    # only the table the rules did not read is put to the model
    assert [table["name"] for table in headings.asked(_tables())] == [CALL_LOG]
    assert not headings.needs_help(hubspot) and headings.needs_help(own)


def test_what_is_sent_holds_the_headings_and_no_value_no_name():
    chosen = headings.asked(_tables())
    sent = headings.packet(chosen)
    body = headings.body_text(sent)
    assert [column["heading"] for column in sent["tables"][0]["columns"]] == ["Customer", "Day", "What we did", "Spoke to", "Their job", "Remarks"]
    looks = {column["heading"]: column["looks"] for column in sent["tables"][0]["columns"]}
    assert looks["Day"] == "dates, written in more than one form" and looks["Customer"] == "short text, different in every row"
    assert looks["Their job"] == "short text, 1 different value in 4 rows"
    # no cell of the file, and not the file's name, is in what is sent
    whole = json.dumps(sent) + body + load_all()["headings"]["instructions"]
    with (OTHER / CALL_LOG).open(encoding="utf-8") as handle:
        cells = [cell for line in handle.read().splitlines()[1:] for cell in line.split(",")]
    assert len(cells) == 24
    for cell in cells:
        if cell != "CFO":  # the instructions name CFO as an example of a job title; the file's cell is still not sent
            assert cell not in whole, cell
    assert "CFO" not in json.dumps(sent) and "call log" not in whole.lower()
    # the model is told every export and column it may choose, with the needed ones marked
    assert 'kind "crm_activities.csv" (activities)' in body and 'column "received_at" (needed)' in body
    assert "TABLE 1 (4 rows; the tool's own rules: not recognised)" in body


def test_a_table_whose_first_row_is_data_is_never_put_to_the_model(tmp_path):
    (tmp_path / "No headings.csv").write_text("Blue Gate Retail,2026-11-12,Meeting requested,Dana Ortiz\nOak Line Bank,2026-11-13,Meeting held,Sam Reed\n", encoding="utf-8")
    (tmp_path / "Amounts.csv").write_text("Oak Line Bank,\"$360,000\",Discovery\nBlue Gate Retail,\"$410,000\",Qualified\n", encoding="utf-8")
    tables = intake.screen(tmp_path, {})
    assert [table["kind"] for table in tables] == ["", ""] and all(headings.first_row_is_data(table) for table in tables)
    assert headings.asked(tables) == [] and not any(headings.needs_help(table) for table in tables)
    assert headings.propose(tables, allow_live=True, sender=lambda body: pytest.fail("the model was called"), path=tmp_path / "h.jsonl")["status"] == "nothing"
    from dashboard.views import add_data

    screen = add_data.screening(tables)
    assert screen["ask"] is None and screen["no_ai"] == "" and not screen["add"]["ready"]
    for view in screen["tables"]:
        assert view["head"] == add_data.NO_HEADINGS and view["lines"] == []  # the row is not repeated on the page
    for value in ("2026-11-12", "11/14/2026", "2026-11-12 09:30", "a@b.example", "$360,000", "42", "3.5", "brightwater.example", "www.kestrel.io/about", "https://oakline.bank", "x" * 61):
        assert headings.like_a_value(value), value
    for name in ("Customer", "Day", "What we did", "Amount (USD)", "Deal ID", "Close Date", "E-mail", "Q4 2026 fee", "No. of calls", "Account.Name", "close.date", "", None):
        assert not headings.like_a_value(name), name


def test_looks_says_the_kind_of_value_and_never_a_value():
    assert headings.looks([]) == headings.looks(["", None, "  "]) == "empty"
    assert headings.looks(["2026-11-12", "2026-11-13"]) == "dates written YYYY-MM-DD"
    assert headings.looks(["2026-11-12 09:30:00", "2026-11-13T10:00:00Z"]) == "dates with a time of day"
    assert headings.looks(["11/14/2026", "06/30/2026"]) == "dates in another form"
    assert headings.looks(["2026-11-12", "2026-11-13", "2026-11-13", "11/14/2026"]) == "dates, written in more than one form"
    assert headings.looks(["a@b.example", "c@d.example"]) == "email addresses"
    assert headings.looks(["$360,000", "410k"]) == "amounts of money"
    assert headings.looks(["12", "7", "3.5"]) == "numbers"
    assert headings.looks(["yes", "No", "Y"]) == "yes or no"
    assert headings.looks(["brightwater.example", "kestrel.example"]) == "web addresses"
    assert headings.looks(["Their lawyers have the draft engagement letter and are going through the indemnity wording."]) == "sentences"
    assert headings.looks(["CFO", "CFO", "GC"]) == "short text, 2 different values in 3 rows"


def test_code_checks_the_models_choice():
    chosen = headings.asked(_tables())
    passed = headings.check(GOOD, chosen)
    assert passed["problems"] == [] and list(passed["proposals"]) == [CALL_LOG]
    assert passed["proposals"][CALL_LOG]["kind"] == "crm_activities.csv" and ["Day", "received_at"] in passed["proposals"][CALL_LOG]["columns"]
    pairs = GOOD["tables"][0]["columns"]
    wrong = {
        "not a list of tables": {"table": 1},
        "is not one of the kinds": _with(kind="invoices.csv"),
        "is not a column of crm_activities.csv": _with(columns=[*pairs[:-1], {"heading": "Remarks", "column": "program_id"}]),
        "the table has no heading Client": _with(columns=[{"heading": "Client", "column": "company_name"}, *pairs[1:]]),
        "two headings were given for subject": _with(columns=[*pairs, {"heading": "Their job", "column": "subject"}][:6] + [{"heading": "Their job", "column": "subject"}, {"heading": "Remarks", "column": "subject"}]),
        "the heading Customer was given for more than one column": _with(columns=[*pairs, {"heading": "Customer", "column": "activity_id"}]),
        "received_at is missing": _with(columns=[pair for pair in pairs if pair["column"] != "received_at"]),
        "table 2 was not asked about": {"tables": [GOOD["tables"][0], {"table": 2, "kind": "none", "columns": []}]},
        "table 1 is answered twice": {"tables": [GOOD["tables"][0], GOOD["tables"][0]]},
        "table 1 has no answer": {"tables": []},
        "the columns are not pairs": _with(columns=["Customer"]),
        "no heading was given": _with(columns=[]),
    }
    for said, answer in wrong.items():
        found = headings.check(answer, chosen)
        assert found["proposals"] == {} and any(said in problem for problem in found["problems"]), (said, found["problems"])
    # the model may say a table is none of the exports; that is an answer, not a problem
    none = headings.check(_with(kind="none", columns=[]), chosen)
    assert none == {"problems": [], "proposals": {}, "none": [CALL_LOG], "same": []}


def test_a_passed_answer_is_saved_and_replayed_and_a_failed_one_is_asked_again(tmp_path):
    path = tmp_path / "headings.jsonl"
    bodies = []

    def model(body):
        bodies.append(body)
        return (json.dumps(_with(kind="invoices.csv")) if len(bodies) == 1 else json.dumps(GOOD)), USAGE, "stop"

    found = headings.propose(_tables(), allow_live=True, sender=model, path=path)
    # the first answer failed the check, so it was asked once more with what was wrong, and only the passed one is kept
    assert found["status"] == "proposed" and found["calls"] == 2 and not found["saved"] and list(found["proposals"]) == [CALL_LOG]
    assert "Your last answer was not accepted" in bodies[1] and "is not one of the kinds" in bodies[1]
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1 and json.loads(rows[0]["raw_text"]) == GOOD and rows[0]["prompt_version"] == "headings-v1"
    # the same headings again: the saved answer, with no call
    again = headings.propose(_tables(), allow_live=False, sender=lambda body: pytest.fail("the model was called"), path=path)
    assert again["status"] == "proposed" and again["saved"] and again["calls"] == 0 and again["proposals"] == found["proposals"]
    # an answer that never passes is not kept and nothing is proposed
    never = tmp_path / "never.jsonl"
    failed = headings.propose(_tables(), allow_live=True, sender=lambda body: ("not json", USAGE, "stop"), path=never)
    assert failed["status"] == "failed" and failed["calls"] == 2 and failed["proposals"] == {} and not never.exists()


class ConnectError(Exception):
    """Named as httpx names a refused connection or an unknown host."""


class ReadTimeout(Exception):
    """Named as httpx names a call past the time limit."""


class ClientError(Exception):
    """Shaped as google-genai's 4xx error: the status in .code, the provider's own text in the message."""

    def __init__(self, code: int, text: str):
        super().__init__(f"{code} {text}")
        self.code = code


AFTER = "Nothing more was sent and nothing was saved; the list is as it was, and Add to the list still adds what the rules can read."


def test_a_call_that_fails_or_an_answer_that_fails_the_check_is_one_plain_sentence(tmp_path):
    """Never the error's name (found November 26, 2026: "The AI could not be reached (ClientError). Nothing was read."),
    never the provider's text, and the page shows that sentence as its problem; Add to the list still adds what the
    rules read."""
    from dashboard.views import add_data

    path = tmp_path / "headings.jsonl"
    tables = _tables()
    cases = [
        (ConnectError("[Errno 111] Connection refused"), "offline", "The AI could not be reached: this computer may be offline."),
        (ClientError(429, "RESOURCE_EXHAUSTED. https://developers.generativeai.google/"), "refused", "The AI service refused the request or is busy."),
        (ReadTimeout("The read operation timed out"), "slow", "The AI did not answer within 30 seconds."),
    ]
    for error, kind, said in cases:

        def down(_body, error=error):
            raise error

        found = headings.propose(tables, allow_live=True, sender=down, path=path)
        assert (found["status"], found["failed"], found["why"]) == ("unavailable", kind, f"{said} {AFTER}")
        screen = add_data.screening(tables, {**found, "asked": True})
        assert screen["problem"] == found["why"] and screen["add"]["ready"]
        shown = json.dumps(screen)
        assert type(error).__name__ not in shown and str(error) not in shown and "https://" not in shown
    cut = headings.propose(tables, allow_live=True, sender=lambda body: (json.dumps(GOOD)[:40], USAGE, "MAX_TOKENS"), path=path)
    wrong = headings.propose(tables, allow_live=True, sender=lambda body: (json.dumps(_with(kind="invoices.csv")), USAGE, "stop"), path=path)
    for found in (cut, wrong):
        checked = "The AI's answer came back cut off or did not pass the check, so it is not used."
        assert (found["status"], found["failed"], found["why"], found["calls"]) == ("failed", "check", f"{checked} {AFTER}", 2) and found["problems"]
        screen = add_data.screening(tables, {**found, "asked": True})
        assert screen["problem"] == found["why"] and "invoices.csv" not in json.dumps(screen) and "JSON" not in json.dumps(screen)
    assert not path.exists()


def test_saved_answers_only_asks_nothing_even_by_hand_and_a_saved_reading_still_replays(tmp_path, monkeypatch):
    """CALDER_AI_LIVE=off. The route POST /api/monday/screen?ai=true passes ai straight to propose, so propose itself
    must refuse: no call, not even to a stand-in, and the page offers no button with a cost and says saved only."""
    from dashboard.views import add_data

    saved_only = "Saved answers only on this computer: nothing new is sent to the AI."
    path, other = tmp_path / "headings.jsonl", tmp_path / "other.jsonl"
    monkeypatch.delenv("CALDER_AI_LIVE", raising=False)
    assert headings.propose(_tables(), allow_live=True, sender=lambda body: (json.dumps(GOOD), USAGE, "stop"), path=path)["status"] == "proposed"
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    assert headings.state()["ready"] is False and headings.state()["why"] == "this computer shows saved answers only (CALDER_AI_LIVE is off)"
    never = lambda body: pytest.fail("the model was called")  # noqa: E731
    refused = headings.propose(_tables(), allow_live=True, sender=never, path=other)
    assert (refused["status"], refused["why"], refused["calls"], refused["saved_only"]) == ("unavailable", saved_only, 0, True) and not other.exists()
    replayed = headings.propose(_tables(), allow_live=True, sender=never, path=path)
    assert replayed["status"] == "proposed" and replayed["saved"] and replayed["calls"] == 0
    screen = add_data.screening(_tables(), None)
    assert screen["ask"] is None and screen["no_ai"] == saved_only


def test_nothing_is_sent_without_the_press_or_without_a_key(tmp_path, monkeypatch):
    path = tmp_path / "headings.jsonl"
    called = []
    monkeypatch.setattr(headings, "call_model", lambda *args, **kwargs: called.append(1) or ("{}", USAGE, "stop"))
    monkeypatch.setattr(headings, "live_client", lambda *args, **kwargs: called.append(1))
    not_pressed = headings.propose(_tables(), allow_live=False, path=path)
    assert not_pressed["status"] == "unavailable" and not_pressed["why"] == "No saved answer fits these headings."
    monkeypatch.setattr(headings, "_key_for", lambda model, cfg: "")
    no_key = headings.propose(_tables(), allow_live=True, path=path)
    assert no_key["status"] == "unavailable" and no_key["why"].startswith("The key for ") and no_key["why"].endswith("is not on this computer.")
    assert called == [] and not path.exists()
    # a file the rules read whole needs no model
    assert headings.propose([table for table in _tables() if table["kind"]], allow_live=True, path=path)["status"] == "nothing"


def test_the_intake_reads_a_table_by_the_headings_a_person_confirmed(tmp_path):
    given = headings.check(GOOD, headings.asked(_tables()))["proposals"][CALL_LOG]
    confirmed = {CALL_LOG: {**given, "by": "Daniel Reyes", "proposed_by": "google:gemini-3.1-flash-lite"}}
    own = next(table for table in intake.screen(OTHER, confirmed) if table["name"] == CALL_LOG)
    # the rules still read every row: the one with its date the other way round is refused
    assert (own["kind"], own["rows_used"], own["rows_not_used"], own["unused"], own["confirmed"]) == ("crm_activities.csv", 3, 1, [], True)
    assert own["lines"][0] == (
        f"- {CALL_LOG}: read as activities, by headings the AI proposed (google:gemini-3.1-flash-lite) and Daniel Reyes confirmed: "
        "Customer as company_name, Day as occurred_at, Day as received_at, What we did as activity_type, Spoke to as person_name, Their job as role and Remarks as subject."
    )
    assert f'- {CALL_LOG}: the date "11/14/2026" is not YYYY-MM-DD. That row was not used.' in own["lines"]
    # kept beside the files, they are read when the folder is run; a name that starts with a dot is never a table
    folder = tmp_path / "in"
    folder.mkdir()
    for path in OTHER.iterdir():
        (folder / path.name).write_bytes(path.read_bytes())
    (folder / intake.HEADINGS_FILE).write_text(json.dumps(confirmed), encoding="utf-8")
    assert intake.confirmed_headings(folder) == confirmed and [table["name"] for table in intake.screen(folder)] == ["HubSpot meetings.csv", CALL_LOG]
    assert next(table for table in intake.screen(folder) if table["name"] == CALL_LOG)["rows_used"] == 3
    # headings that do not fit the table are not used, and the report says so
    for bad, why in (
        ({"kind": "crm_activities.csv", "columns": [["Customer", "company_name"], ["Nope", "occurred_at"]]}, "the table has no heading Nope"),
        ({"kind": "crm_contacts.csv", "columns": [["Customer", "company_name"]]}, "the export it should be read as is not one this tool reads"),
        ({"kind": "crm_activities.csv", "columns": [["Customer", "company_name"], ["Day", "occurred_at"]]}, "received_at is missing"),
        ({"kind": "crm_activities.csv", "columns": "all of them"}, "no heading was given"),
    ):
        refused = next(table for table in intake.screen(OTHER, {CALL_LOG: bad}) if table["name"] == CALL_LOG)
        assert refused["kind"] == "" and not refused["confirmed"]
        assert refused["lines"][0] == f"- {CALL_LOG}: the confirmed headings do not fit this table ({why}). It was read by the rules alone."
    (folder / intake.HEADINGS_FILE).write_text("not json", encoding="utf-8")
    assert intake.confirmed_headings(folder) == {}


def test_a_proposal_carries_a_seal_only_this_process_can_make():
    table = next(table for table in _tables() if table["name"] == CALL_LOG)
    given = headings.check(GOOD, headings.asked(_tables()))["proposals"][CALL_LOG]
    mark = headings.seal(CALL_LOG, table["headings"], given)
    assert headings.sealed(CALL_LOG, table["headings"], given, mark)
    changed = {**given, "columns": [*given["columns"][:-1], ["Remarks", "activity_id"]]}
    assert not headings.sealed(CALL_LOG, table["headings"], changed, mark)
    assert not headings.sealed("Another file.csv", table["headings"], given, mark)
    assert not headings.sealed(CALL_LOG, [*table["headings"], "One more"], given, mark)
    assert not headings.sealed(CALL_LOG, table["headings"], given, None) and not headings.sealed(CALL_LOG, table["headings"], given, "")
