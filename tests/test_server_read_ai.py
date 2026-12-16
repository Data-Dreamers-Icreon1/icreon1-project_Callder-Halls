"""Read the new notes with AI, through the service: a note in words the rules do not know is counted, the button is
offered only with a key on this computer, nothing is sent without one, and a live read runs the notes reader only
(the next-step drafts replay their saved answers). The model is asked before the list is locked; when it fails the
card says so in plain words and nothing changes; saved answers only sends nothing anywhere. Also Read with AI on the
Streamlit backup's Open data. No network: a stand-in answers where the provider would, and no real model is called."""

from __future__ import annotations

import os
import warnings

import pytest

from calder_abm import ai_mode
from dashboard import access, book
from dashboard.views import read_ai
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def test_live_mode_can_be_narrowed_to_the_notes_reader(monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    monkeypatch.delenv(ai_mode.STEPS, raising=False)
    assert ai_mode.mode() == "live" and ai_mode.mode("adviser") == "live"
    monkeypatch.setenv(ai_mode.STEPS, "reader")
    assert ai_mode.mode() == "live" and ai_mode.mode("reader") == "live" and ai_mode.mode("adviser") == "saved"
    monkeypatch.setenv("CALDER_AI", "saved")
    assert ai_mode.mode("adviser") == "saved"


def test_a_reworded_note_is_offered_to_the_ai_and_nothing_is_sent_without_a_key(presenting_computer, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = _signed_in("daniel")
    # nothing added yet: no card
    assert client.get("/api/monday").json()["read_ai"] is None
    name = client.get("/api/monday").json()["today"]["package"]["name"]
    assert client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200
    card = client.get("/api/monday").json()["read_ai"]
    # the package's notes were read by the rules or by a saved answer: nothing to read, no button
    assert card["label"] == "Read the new notes with AI" and card["count"] == 0 and card["line"] == read_ai.ALL_READ and not card["button"]
    # a note in words the rules do not know
    ids = {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}
    page = client.get(f"/api/accounts/{ids['Blue Gate Retail']}").json()
    reply = client.post(f"/api/accounts/{ids['Blue Gate Retail']}/notes", json={"text": "Finance signed off on the spend.", "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)
    assert reply.status_code == 200
    card = reply.json()["read_ai"]
    # the note is kept and not counted, never "counts for nothing" (the build specification, 5.1 row 2)
    assert card["count"] == 1 and card["line"] == "1 note is in words the rules do not know. It is kept on the record, and the rules do not count it." and card["more"] == read_ai.MORE
    assert read_ai.unread_line(2) == "2 notes are in words the rules do not know. They are kept on the record, and the rules do not count them."
    assert card["cost"].startswith("about $0.00") and card["ready"] is False and card["why"] == read_ai.NO_KEY and not card["button"]
    assert client.get("/api/monday").json()["read_ai"]["count"] == 1
    # without a key the service refuses, and no list was built again
    before = book.manifest()
    refused = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
    assert refused.status_code == 409 and refused.json()["problem"] == read_ai.NO_KEY
    assert book.manifest() == before
    # only a person who adds files may ask
    assert _signed_in("anne").post("/api/monday/read-with-ai", headers=FROM_THE_PAGE).status_code == 403


NOTE = "Finance signed off on the spend."
MODEL = "google:gemini-3.1-flash-lite"


def _a_note_the_rules_cannot_read(client) -> None:
    name = client.get("/api/monday").json()["today"]["package"]["name"]
    assert client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200
    ids = {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}
    page = client.get(f"/api/accounts/{ids['Blue Gate Retail']}").json()
    reply = client.post(f"/api/accounts/{ids['Blue Gate Retail']}/notes", json={"text": NOTE, "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)
    assert reply.status_code == 200, reply.text


def _a_key_and_a_stand_in_provider(monkeypatch, answer):
    """A dummy key and the provider's package found (it is not installed here), and a stand-in where the provider's
    client would be: answer(payload) gives the model's text or raises the provider's error. No network."""
    from calder_abm import ai_reader
    from dashboard import open_data

    monkeypatch.setenv("GEMINI_API_KEY", "dummy-not-a-key")
    monkeypatch.setattr(open_data, "ai_state", lambda cfg=None: {"ready": True, "model": MODEL, "why": ""})
    monkeypatch.setattr(ai_reader, "live_client", lambda model_id, key: "a stand-in client")
    calls = []

    def call_model(model_id, payload, client, sleeper=None):
        calls.append({"payload": payload, "list_locked": service.LIST_LOCK.locked()})
        return answer(payload)

    monkeypatch.setattr(ai_reader, "call_model", call_model)
    return calls


def _project_readings() -> str:
    from calder_abm.paths import PROJECT

    return (PROJECT / "ai_answers" / "reader.jsonl").read_text(encoding="utf-8")


def test_the_model_is_asked_before_the_list_is_locked_and_other_pages_answer_meanwhile(presenting_computer, monkeypatch, capsys):
    """Found November 26, 2026: Read with AI held the list's lock through the calls and the build, and every page
    waited with it (116.6 s for a second tab's Today). Now the notes reader is asked first, with no lock, with the very
    request a live build sends; the lock is taken only to build the list from the saved reading, and no call is made
    under it. The next-step drafts replay their saved answers: the build is in saved mode."""
    import json
    import threading
    import time

    from calder_abm import ai_reader
    from calder_abm.ai_adapters import request_for
    from calder_abm.config_loader import load_all
    from calder_abm.db import connect
    from calder_abm.paths import data_root

    client = _signed_in("daniel")
    _a_note_the_rules_cannot_read(client)
    entered, release = threading.Event(), threading.Event()

    def slow_model(payload):
        entered.set()
        release.wait(30)  # the provider is slow: it answers only when the test lets it
        return json.dumps({"findings": [{"signal_type": "budget_confirmed", "quote": "Finance signed off on the spend", "certain": True}]}), {"input": 900, "output": 40}, "STOP"

    calls = _a_key_and_a_stand_in_provider(monkeypatch, slow_model)
    project_before, built_before = _project_readings(), book.manifest()["built_at"]
    card = client.get("/api/monday").json()["read_ai"]
    assert card["ready"] and card["count"] == 1 and card["button"] == f"Read it with AI ({card['cost']})"
    reply = {}
    pressed = threading.Thread(target=lambda: reply.update(done=client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)))
    pressed.start()
    try:
        assert entered.wait(120), "the model was never asked"
        # while the model waits, every other page answers (before: each waited for the model, up to its 30 s here)
        took = {}
        for path in ("/api/monday", "/api/accounts", "/api/pipeline"):
            start = time.monotonic()
            assert client.get(path).status_code == 200
            took[path] = time.monotonic() - start
        assert max(took.values()) < 20 and calls and calls[0]["list_locked"] is False, took
        # and a second press is refused, not queued, so nothing is sent twice
        again = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
        assert (again.status_code, again.json()) == (409, {"problem": read_ai.BUSY})
        assert not release.is_set()
    finally:
        release.set()
        pressed.join(180)
    with capsys.disabled():
        print("\nWhile the model waited, other pages answered in " + ", ".join(f"{path} {seconds:.2f} s" for path, seconds in took.items()))
    assert reply["done"].status_code == 200, reply["done"].text
    said = reply["done"].json()["said"]
    assert said["label"] == "Read with AI." and "notes were read by AI" in said["after"] and said["after"].endswith(read_ai.AFTER)
    # one call, with no lock held, and exactly the request a live build sends for this note
    cfg = load_all()
    reasoning = ai_reader._model_settings(cfg, MODEL).get("reasoning") or {}
    schema = ai_reader.findings_schema_from(set(ai_reader.allowed_signal_types(cfg)))
    assert len(calls) == 1 and calls[0]["list_locked"] is False
    assert calls[0]["payload"] == request_for(MODEL, ai_reader.build_instructions(cfg), NOTE, schema, int(cfg["ai_reader"]["max_output_tokens"]), reasoning)
    # the reading is saved beside the data, never in the project's file; the list was built again in saved mode with it
    own = [json.loads(line) for line in (data_root() / "ai_answers" / "reader.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [row["body_sha256"] for row in own] == [ai_reader.body_sha256(NOTE)] and _project_readings() == project_before
    info = book.manifest()
    assert info["built_at"] != built_before and info["ai_mode"] == "saved" and book.read_with_ai()
    conn = connect(book.current_db())
    try:
        read = conn.execute("SELECT f.category, f.signal_type FROM notes_findings f JOIN records r ON r.record_id = f.record_id WHERE r.attributes_json LIKE ? AND f.category LIKE 'ai_%'", (f"%{NOTE}%",)).fetchall()
    finally:
        conn.close()
    assert [tuple(row) for row in read] == [("ai_matched", "budget_confirmed")]
    assert client.get("/api/monday").json()["read_ai"]["line"] == read_ai.ALL_READ and ai_mode.STEPS not in os.environ


SAID = {
    "offline": "The AI could not be reached: this computer may be offline.",
    "refused": "The AI service refused the request or is busy.",
    "slow": "The AI did not answer within 30 seconds.",
    "check": "The AI's answer came back cut off or did not pass the check, so it is not used.",
}
AFTER_READ = "Nothing more was sent and nothing was saved; the list is as it was, and every note read before still counts."


class ConnectError(Exception):
    """Named as httpx names a refused connection or an unknown host."""


class ReadTimeout(Exception):
    """Named as httpx names a call past the time limit."""


class ClientError(Exception):
    """Shaped as google-genai's 4xx error: the status in .code, the provider's own text in the message."""

    def __init__(self, code: int, text: str):
        super().__init__(f"{code} {text}")
        self.code = code


def test_when_the_ai_fails_the_card_says_so_in_plain_words_and_nothing_changes(presenting_computer, monkeypatch):
    """Found November 26, 2026: "The list could not be built. The previous list was left as it was. (ClientError: 429
    RESOURCE_EXHAUSTED. {'error': …})". Now one calm sentence for each kind, and it is true: one call, nothing more
    sent, no reading saved, the list as it was, and the card still offers the read."""
    from calder_abm.paths import data_root

    client = _signed_in("daniel")
    _a_note_the_rules_cannot_read(client)
    failures = [
        ("offline", ConnectError("[Errno 111] Connection refused")),
        ("refused", ClientError(429, "RESOURCE_EXHAUSTED. {'error': {'message': 'https://developers.generativeai.google/'}}")),
        ("slow", ReadTimeout("The read operation timed out")),
        ("check", '{"findings": [{"signal_type": "budget_confi'),  # cut off at the provider's limit
    ]
    for kind, failure in failures:

        def answer(_payload, failure=failure):
            if isinstance(failure, Exception):
                raise failure
            return failure, {"input": 900, "output": 40}, "MAX_TOKENS"

        calls = _a_key_and_a_stand_in_provider(monkeypatch, answer)
        before, project_before = book.manifest(), _project_readings()
        reply = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
        assert (reply.status_code, reply.json()) == (502, {"problem": f"{SAID[kind]} {AFTER_READ}"}), kind
        shown = reply.text
        assert "Errno" not in shown and "RESOURCE_EXHAUSTED" not in shown and "could not be built" not in shown and "findings" not in shown
        assert not isinstance(failure, Exception) or type(failure).__name__ not in shown
        assert len(calls) == 1 and book.manifest() == before and _project_readings() == project_before
        assert not (data_root() / "ai_answers" / "reader.jsonl").exists() and not book.read_with_ai()
        card = client.get("/api/monday").json()["read_ai"]
        assert card["count"] == 1 and card["button"] == f"Read it with AI ({card['cost']})"



def test_a_press_that_reads_is_a_row_in_the_record_and_a_refused_press_is_not(presenting_computer, monkeypatch):
    """Joined November 27, 2026: the record of what was done writes a row when "Read the new notes with AI" is pressed
    (RULES.md rule 35); with the model asked before the lock (this file) the service still writes it. A read the AI
    failed says so in the card's plain sentence; a read that finished says what changed; a press refused before
    anything was sent (nothing is waiting) writes no row."""
    import json

    from dashboard import record

    client = _signed_in("daniel")
    _a_note_the_rules_cannot_read(client)
    rows = lambda: [row for row in record.rows() if row["Action"] == record.READ_NOTES_AI]  # noqa: E731

    def offline(_payload):
        raise ConnectError("[Errno 111] Connection refused")

    _a_key_and_a_stand_in_provider(monkeypatch, offline)
    card = client.get("/api/monday").json()["read_ai"]
    asked = f"{card['line']} Cost shown: {card['cost']}."
    assert client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE).status_code == 502
    assert [row["Details"] for row in rows()] == [f"{asked} The read did not finish: {SAID['offline']} {AFTER_READ}"]

    def reads(_payload):
        return json.dumps({"findings": [{"signal_type": "budget_confirmed", "quote": "Finance signed off on the spend", "certain": True}]}), {"input": 900, "output": 40}, "STOP"

    _a_key_and_a_stand_in_provider(monkeypatch, reads)
    done = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
    assert done.status_code == 200, done.text
    said, found = done.json()["said"], rows()
    assert len(found) == 2 and found[-1]["Details"] == asked and found[-1]["What changed"] == f"{said['label']} {said['after']}"
    assert found[-1]["Person id"] == "daniel" and "dummy-not-a-key" not in record.path().read_text(encoding="utf-8-sig")
    # nothing is waiting now: the press is refused before anything is sent, and no row is written
    again = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
    assert again.status_code == 409 and len(rows()) == 2


def test_saved_answers_only_offers_no_read_anywhere_and_a_hand_made_press_sends_nothing(presenting_computer, app_as, monkeypatch):
    """CALDER_AI_LIVE=off on a computer with a key: the card on Today and after Write back, and Open data on the
    Streamlit backup, offer no button with a cost and say saved answers only; a press made by hand, the page's own
    read and the whole live build all send nothing."""
    from calder_abm import ai_reader
    from calder_abm.paths import data_root
    from dashboard import ask, open_data
    from dashboard.views import read_ai as card_words

    saved_only = "Saved answers only on this computer: nothing new is sent to the AI."
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-not-a-key")
    monkeypatch.setattr(ask, "PROVIDER_PACKAGE", {"google": "json"})  # a package that is installed, standing in for the provider's
    monkeypatch.setattr(ai_reader, "live_client", lambda model_id, key: pytest.fail("a client was made"))
    monkeypatch.setattr(ai_reader, "call_model", lambda *args, **kwargs: pytest.fail("the model was called"))
    client = _signed_in("daniel")
    _a_note_the_rules_cannot_read(client)
    monkeypatch.delenv("CALDER_AI_LIVE", raising=False)
    assert client.get("/api/monday").json()["read_ai"]["button"]  # with a key and live calls allowed, the read is offered
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    # Today: no button, and the card says so
    card = client.get("/api/monday").json()["read_ai"]
    assert (card["count"], card["ready"], card["button"], card["why"]) == (1, False, "", saved_only)
    # after Write back: the same card
    ids = {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}
    page = client.get(f"/api/accounts/{ids['Hart & Voss Logistics']}").json()
    written = client.post(f"/api/accounts/{ids['Hart & Voss Logistics']}/notes", json={"text": "Lunch with their CFO went well.", "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)
    assert written.status_code == 200 and written.json()["read_ai"]["why"] == saved_only and not written.json()["read_ai"]["button"]
    # a press made by hand, the page's own read, and the whole live build: nothing is sent
    before = book.manifest()
    pressed = client.post("/api/monday/read-with-ai", headers=FROM_THE_PAGE)
    assert (pressed.status_code, pressed.json()) == (409, {"problem": saved_only})
    assert ai_reader.read_waiting(book.book_db())["failed"] == "saved_only"
    with pytest.raises(card_words.NotRead) as stopped:
        card_words.read_everything()
    assert stopped.value.text == f"{saved_only} {AFTER_READ}" and book.manifest() == before
    assert not (data_root() / "ai_answers" / "reader.jsonl").exists() and not book.read_with_ai()
    # Open data on the Streamlit backup: the button is not offered and the page says saved answers only
    assert open_data.ai_state() == {"ready": False, "model": MODEL, "why": saved_only}
    at = app_as("sam", timeout=300)
    assert not at.exception and [button.disabled for button in at.button if button.label == "Read with AI"] == [True]
    assert saved_only in [caption.value for caption in at.caption]


def test_read_with_ai_on_open_data_says_the_same_and_keeps_nothing_when_a_call_fails_part_way(presenting_computer, app_as, monkeypatch):
    """The data admin's Read with AI (the Streamlit backup) builds the whole list live: the note is read, then the
    first next-step draft fails. Before: the provider's message in the list's sentence ("… (ConnectError: [Errno 111]
    Connection refused)"), and the reading that had come back was kept. Now the same plain sentence as Today, and
    nothing is kept: no reading, no draft, the list as it was."""
    import json

    from calder_abm import ai_adviser, ai_reader
    from calder_abm.paths import PROJECT, data_root

    client = _signed_in("daniel")
    _a_note_the_rules_cannot_read(client)
    calls = _a_key_and_a_stand_in_provider(
        monkeypatch, lambda _p: (json.dumps({"findings": [{"signal_type": "budget_confirmed", "quote": "Finance signed off on the spend", "certain": True}]}), {"input": 900, "output": 40}, "STOP")
    )
    drafts = []

    def adviser_down(model_id, payload, client, sleeper=None):
        drafts.append(payload)
        raise ConnectError("[Errno 111] Connection refused")

    monkeypatch.setattr(ai_adviser, "live_client", lambda model_id, key: "a stand-in client")
    monkeypatch.setattr(ai_adviser, "call_model", adviser_down)
    before, drafts_before = book.manifest(), (PROJECT / "ai_answers" / "adviser.jsonl").read_text(encoding="utf-8")
    at = app_as("sam", timeout=300)  # the data admin: Open data is the only page
    next(box for box in at.checkbox if box.label.startswith("Yes, spend up to about")).check().run()
    next(button for button in at.button if button.label == "Read with AI").click().run()
    assert not at.exception, [item.message for item in at.exception]
    assert [error.value for error in at.error] == [f"{SAID['offline']} {AFTER_READ}"]
    assert len(calls) == 1 and len(drafts) == 1  # the note was read, then the first draft failed, and nothing more was sent
    assert book.manifest() == before and not book.read_with_ai()
    assert not (data_root() / "ai_answers" / "reader.jsonl").exists() and (PROJECT / "ai_answers" / "adviser.jsonl").read_text(encoding="utf-8") == drafts_before
