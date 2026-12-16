"""The voice note in Write back: "Speak the note" beside the note box (asked by Prithvi on November 28, 2026). Every
word comes from Python (dashboard/views/voice.py, config/voice.yaml); the browser's own speech recognition does the
listening, the words become an ordinary typed note, and CALDER_VOICE=off takes the part away. No network: the test
client talks to the service in this process."""

from __future__ import annotations

import shutil
import warnings

import pytest

import calder_abm.config_loader as loader
from calder_abm.paths import CONFIG
from dashboard import access
from dashboard.views import voice
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
END = " Nothing is saved until you press Save the note. Press Start listening to begin."
WORDS = {
    "lang": "en-US",
    "label": "Speak the note",
    "stop": "Stop",
    "start": "Start listening",
    "listening": "Listening…",
    "stopped": "Stopped listening. Read the note and correct it before you save it.",
    "privacy": "Your browser turns your speech into text, with its maker's speech service, over the internet." + END,
    "privacy_by": {
        "chrome": "Your browser turns your speech into text (in Chrome, with Google's service, over the internet)." + END,
        "edge": "Your browser turns your speech into text (in Edge, with Microsoft's service, over the internet)." + END,
        "safari": "Your browser turns your speech into text (in Safari, with Apple's service; on some Macs the speech never leaves the Mac)." + END,
    },
    "unsupported": "This browser cannot turn speech into text.",
    "failed": "The browser could not turn speech into text just now (no internet, or no microphone). Type the note, or try again.",
    "denied": "The browser was not allowed to use the microphone. Type the note, or allow the microphone for this page and try again.",
    "heard_nothing": "No words were heard. Type the note, or try again.",
    "mac_dictation": "On a Mac you can also press the Fn key twice to dictate into the box.",
}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _abc(client) -> str:
    return next(item["id"] for item in client.get("/api/accounts").json()["companies"] if item["name"] == "ABC Corp")


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    monkeypatch.delenv("CALDER_VOICE", raising=False)
    return _signed_in("daniel")


@pytest.fixture
def settings_copy(tmp_path, monkeypatch):
    """A copy of config/ that a test may break. Every reader of the settings reads the copy until the test ends."""
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    monkeypatch.setattr(loader, "CONFIG", folder)
    loader.load_all.cache_clear()
    yield folder
    loader.load_all.cache_clear()


def test_write_back_carries_the_words_of_the_voice_note(daniel):
    """The company's page sends every word of the part, beside the form: the button, each state, where the sound goes
    (for each browser the page can tell apart, naming the form's own button), and the Mac's own dictation."""
    abc = _abc(daniel)
    write = daniel.get(f"/api/accounts/{abc}").json()["write"]
    assert write["form"]["button"] == "Save the note" and write["voice"] == WORDS
    # N4 (the exploratory tester, November 28, 2026): after the first press the button's word says what the next press
    # does, and the sentence about where the sound goes names that word, never "press ... again"
    assert all(line.endswith("Press Start listening to begin.") and "again" not in line for line in [write["voice"]["privacy"], *write["voice"]["privacy_by"].values()])
    # nothing new about saving: the form is the same form, and no sentence names an error's class
    assert set(write["voice"]) == {"lang", "label", "stop", "start", "listening", "stopped", "privacy", "privacy_by", "unsupported", "failed", "denied", "heard_nothing", "mac_dictation"}
    said = " ".join([*(value for value in write["voice"].values() if isinstance(value, str)), *write["voice"]["privacy_by"].values()])
    for word in ("Error", "Exception", "not-allowed", "no-speech", "audio-capture", "SpeechRecognition", "NotAllowed"):
        assert word not in said
    # an earlier review date has no note box, so nothing to speak into
    earlier = daniel.get(f"/api/accounts/{abc}?review=2025-11-11").json()["write"]
    assert earlier["form"] is None and earlier["voice"] is None


def test_calder_voice_off_removes_the_part_and_nothing_else(daniel, monkeypatch, tmp_path):
    """CALDER_VOICE=off, in the environment or as a line in .env: the page gets no words, so no button is drawn. The
    form stays. A mistyped value is off too, never on; on, yes, true, 1 and nothing are on."""
    from calder_abm import ai_reader

    abc = _abc(daniel)
    with_it = daniel.get(f"/api/accounts/{abc}").json()["write"]
    for value in ("off", "OFF", "no", "0", "of", "false"):
        monkeypatch.setenv("CALDER_VOICE", value)
        assert not voice.allowed() and voice.words("Save the note") is None
        without = daniel.get(f"/api/accounts/{abc}").json()["write"]
        assert without["voice"] is None and {key: item for key, item in without.items() if key != "voice"} == {key: item for key, item in with_it.items() if key != "voice"}
    for value in ("on", "On", "yes", "true", "1", "", " on "):
        monkeypatch.setenv("CALDER_VOICE", value)
        assert voice.allowed() and daniel.get(f"/api/accounts/{abc}").json()["write"]["voice"] == WORDS
    # as a line in .env, read the way CALDER_AI_LIVE is (the environment wins over the file)
    monkeypatch.delenv("CALDER_VOICE")
    (tmp_path / ".env").write_text("# a careful firm\nCALDER_VOICE=off\n", encoding="utf-8")
    monkeypatch.setattr(ai_reader, "PROJECT", tmp_path)
    assert not voice.allowed() and daniel.get(f"/api/accounts/{abc}").json()["write"]["voice"] is None
    monkeypatch.setenv("CALDER_VOICE", "on")
    assert voice.allowed()


def test_the_words_are_a_settings_file_that_rebuilds_nothing(tmp_path, monkeypatch):
    """Like config/emails.yaml and config/forecast.yaml: config/voice.yaml is read by the pages, not by the build, so
    a change of a word changes no build stamp."""
    from calder_abm import db

    voice.check()
    before = db.build_stamp()
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    (folder / "voice.yaml").write_text((CONFIG / "voice.yaml").read_text(encoding="utf-8").replace('label: "Speak the note"', 'label: "Say the note"'), encoding="utf-8")
    monkeypatch.setattr(db, "CONFIG", folder)
    assert "voice.yaml" in db._NOT_IN_BUILD and db.build_stamp() == before


def test_the_words_are_read_strictly(settings_copy, monkeypatch):
    """A word that is not there, an empty one, or a sentence that names anything but the two buttons is one sentence
    with the file and the place, before a start (check_settings) and whether or not the part is switched on."""
    from calder_abm import check_settings

    monkeypatch.delenv("CALDER_VOICE", raising=False)
    path = settings_copy / "voice.yaml"
    text = path.read_text(encoding="utf-8")
    back = " Put the file back as it was (git checkout config/voice.yaml) and start again."
    for broken, said in [
        (text.replace('  stop: "Stop"\n', ""), "The settings file config/voice.yaml has no key 'stop' under voice."),
        (text.replace('listening: "Listening…"', 'listening: ""'), "The settings file config/voice.yaml has no key 'listening' under voice."),
        (text.replace("    edge:", "    edge_gone:"), "The settings file config/voice.yaml has no key 'edge' under voice > privacy_by."),
        (text.replace("with its maker's speech service", "with {maker}'s speech service"), "The settings file config/voice.yaml has '{maker}' under voice > privacy, which is not one of {save}, {label}, {start}."),
    ]:
        assert broken != text
        path.write_text(broken, encoding="utf-8")
        loader.load_all.cache_clear()
        with pytest.raises(loader.SettingsError) as found:
            voice.words("Save the note")
        assert str(found.value) == said + back
        monkeypatch.setenv("CALDER_VOICE", "off")  # switched off, the page is not touched by the mistake; the start still says it
        assert voice.words("Save the note") is None and check_settings.problems()[0] == [said + back]
        monkeypatch.delenv("CALDER_VOICE")
    path.write_text(text, encoding="utf-8")
    loader.load_all.cache_clear()
    assert voice.words("Save the note") == WORDS


def test_a_spoken_note_is_saved_and_read_as_any_typed_note(daniel):
    """Nothing new about saving: the words the browser wrote into the box are sent as a typed note is, by the same
    address, and the rules read them the same way: a sentence that only asks makes no step (rule 15)."""
    abc = _abc(daniel)
    page = daniel.get(f"/api/accounts/{abc}").json()
    spoken = "Called Jordan Hale after the walkthrough. Is the budget approved?"
    reply = daniel.post(f"/api/accounts/{abc}/notes", json={"text": spoken, "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)
    assert reply.status_code == 200
    note = daniel.get(f"/api/accounts/{abc}").json()["write"]["notes"][0]
    assert note["body"] == spoken and note["mine"] is True
    # the question makes no step: "The budget is approved" is a fact only when a sentence states it
    assert note["read_as"] == "The rules found no step they know in this note. It is kept on the record; the rules count only the words they know."


def test_the_pages_safety_headers_leave_the_microphone_to_the_page_itself():
    """The browser lets a page use the microphone unless a Permissions-Policy header takes it away, and never lets
    another origin's frame use it unless the page hands it on. The service says so itself (the security test of
    November 28, 2026, finding 8): the page's own origin may ask for the microphone (the browser still asks the
    person), nothing else may, and no page uses the camera or the location. Every other safety header is as it
    was (rule 31)."""
    assert service.HEADERS == {
        "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    }
    client = TestClient(service.create_app(), base_url=HOME)
    for address in ("/", "/api/health", "/api/accounts", "/nothing-here", "/assets/nothing.js"):  # a page, an answer, a 401, the pages' own index, a 404
        reply = client.get(address)
        assert reply.headers["permissions-policy"] == "microphone=(self), camera=(), geolocation=()"
        assert reply.headers.get("feature-policy") is None
        for name, value in service.HEADERS.items():
            assert reply.headers[name] == value
