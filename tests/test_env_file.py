"""The key file (.env) and the two switches a line in it turns off: CALDER_AI_LIVE (live AI calls, which cost money)
and CALDER_VOICE (Speak the note). Found by the launch tester on November 28, 2026: "export CALDER_AI_LIVE=off", and
the plain line in a file saved with a byte-order mark, were passed over in silence, so live calls stayed allowed.

Every file here is made up in a temporary folder; the "key" in it is not a key, and nothing is sent anywhere."""

from __future__ import annotations

import os

import pytest

from calder_abm import ai_reader
from calder_abm.config_loader import load_all
from dashboard.views import voice

MODEL = "google:gemini-3.1-flash-lite"
NOT_A_KEY = "made-up-not-a-key"
KEY_LINE = f"GEMINI_API_KEY={NOT_A_KEY}\n"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    """Write a .env in an empty folder and read it as the tool does. The environment is put back afterwards."""
    before = dict(os.environ)
    for name in ("CALDER_AI_LIVE", "CALDER_VOICE", "GEMINI_API_KEY"):
        os.environ.pop(name, None)
    monkeypatch.setattr(ai_reader, "PROJECT", tmp_path)

    def write(body: str | bytes) -> None:
        (tmp_path / ".env").write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))

    yield write
    os.environ.clear()
    os.environ.update(before)
    ai_reader._FROM_FILE.clear()


OFF_LINES = {
    "plain": "CALDER_AI_LIVE=off\n",
    "export": "export CALDER_AI_LIVE=off\n",
    "export and a tab": "export\tCALDER_AI_LIVE=off\n",
    "a byte-order mark": b"\xef\xbb\xbfCALDER_AI_LIVE=off\n",
    "a byte-order mark and export": b"\xef\xbb\xbfexport CALDER_AI_LIVE=off\n",
    "Windows line ends": "CALDER_AI_LIVE=off\r\n",
    "double quotes": 'CALDER_AI_LIVE="off"\n',
    "single quotes": "CALDER_AI_LIVE='off'\n",
    "export and quotes": 'export CALDER_AI_LIVE="Off"\n',
    "spaces": "  CALDER_AI_LIVE = OFF  \n",
    "a comment after it": "CALDER_AI_LIVE=off  # no live call in class\n",
    "no": "CALDER_AI_LIVE=no\n",
    "false": "CALDER_AI_LIVE=false\n",
    "0": "CALDER_AI_LIVE=0\n",
    "set, as on Windows": "set CALDER_AI_LIVE=off\n",
    "saved as Unicode (UTF-16)": "CALDER_AI_LIVE=off\r\n".encode("utf-16"),
}
# not understood: each counts as off, and each is said
UNCLEAR_LINES = {
    "a mistyped word": "CALDER_AI_LIVE=of\n",
    "a mistyped on": "CALDER_AI_LIVE=onn\n",
    "a colon": "CALDER_AI_LIVE: off\n",
    "no sign at all": "CALDER_AI_LIVE off\n",
    "lower case": "calder_ai_live=off\n",
    "lower case, on": "calder_ai_live=on\n",
    "two settings on one line": f"CALDER_AI_LIVE=off GEMINI_API_KEY={NOT_A_KEY}\n",
    "PowerShell": '$env:CALDER_AI_LIVE="off"\n',
}


@pytest.mark.parametrize("how", [*OFF_LINES, *UNCLEAR_LINES])
def test_every_way_of_writing_the_line_off_stops_every_live_call(env_file, how):
    """With a key in the same file: no live call is allowed and the key is not handed to anyone, whichever way the
    line is written, and whether it stands before or after the key."""
    line = {**OFF_LINES, **UNCLEAR_LINES}[how]
    for body in ((line + KEY_LINE.encode("utf-16")[2:] if line.startswith(b"\xff\xfe") else line + KEY_LINE.encode()) if isinstance(line, bytes) else line + KEY_LINE,
                 None if isinstance(line, bytes) else KEY_LINE + "\n# the switch\n" + line):
        if body is None:
            continue
        env_file(body)
        assert not ai_reader.live_allowed(), how
        assert ai_reader._key_for(MODEL, load_all()) == "", how
        with pytest.raises(ai_reader.SavedOnly):
            ai_reader._require_key(MODEL, load_all())
        said = ai_reader.env_notes()
        if how in UNCLEAR_LINES:  # said in one sentence that names the switch and the line, never what the line holds
            assert len(said) == 1 and "CALDER_AI_LIVE" in said[0] and "counts as off" in said[0], said
            assert NOT_A_KEY not in said[0] and "line " in said[0]
        else:
            assert said == [], said


@pytest.mark.parametrize("line", ["CALDER_AI_LIVE=on", "export CALDER_AI_LIVE=on", 'CALDER_AI_LIVE="yes"', "CALDER_AI_LIVE=1", "CALDER_AI_LIVE=true  # live", "CALDER_AI_LIVE=", "# CALDER_AI_LIVE=off", ""])
def test_on_is_still_on_and_a_commented_line_sets_nothing(env_file, line):
    env_file(f"export GEMINI_API_KEY='{NOT_A_KEY}'\n{line}\n")
    assert ai_reader.live_allowed() and ai_reader.env_notes() == []
    assert ai_reader._key_for(MODEL, load_all()) == NOT_A_KEY  # "export" and quotes are taken off a key's line too


def test_the_voice_switch_is_read_the_same_way(env_file):
    for body in ("export CALDER_VOICE=off\n", b"\xef\xbb\xbfCALDER_VOICE=off\n", 'CALDER_VOICE="off"\n', "CALDER_VOICE = Off\n"):
        env_file(body)
        assert not voice.allowed() and ai_reader.live_allowed() and ai_reader.env_notes() == []
    env_file("calder_voice=off\n")
    assert not voice.allowed() and ai_reader.live_allowed()
    assert ai_reader.env_notes() == ["The key file (.env) has a line for CALDER_VOICE that could not be understood (line 1). It counts as off: no Speak the note. Write it as CALDER_VOICE=off or CALDER_VOICE=on, on a line of its own."]
    env_file("export CALDER_VOICE=on\n")
    assert voice.allowed()


def test_on_and_off_in_one_file_is_off_and_said(env_file):
    env_file("CALDER_AI_LIVE=on\n" + KEY_LINE + "CALDER_AI_LIVE=off\n")
    assert not ai_reader.live_allowed()
    assert ai_reader.env_notes() == ["The key file (.env) sets CALDER_AI_LIVE more than once, on and off (lines 1 and 3). It counts as off: saved answers only, no live AI call. Keep one line."]
    env_file("CALDER_AI_LIVE=off\nexport CALDER_AI_LIVE=off\n")  # twice the same: nothing to say
    assert not ai_reader.live_allowed() and ai_reader.env_notes() == []


def test_a_file_that_cannot_be_read_is_off_and_said_not_a_traceback(env_file):
    for body in (b"\x00\x01\x02CALDER_AI_LIVE=on\n", "CALDER_AI_LIVE=on\n".encode("utf-16-le"), b"\xff\xfeC\x00\x00\xd8"):
        env_file(body)
        assert not ai_reader.live_allowed() and not voice.allowed()
        said = ai_reader.env_notes()
        assert len(said) == 2 and all("could not be read" in line and "counts as off" in line for line in said)
    env_file(b"GEMINI_API_KEY=caf\xe9\nCALDER_AI_LIVE=on\n")  # one letter that is not UTF-8
    assert not ai_reader.live_allowed()


def test_the_environment_wins_over_the_file_and_then_nothing_is_said(env_file, monkeypatch):
    env_file("calder_ai_live=off\nCALDER_VOICE=off\n")
    monkeypatch.setenv("CALDER_AI_LIVE", "on")
    monkeypatch.setenv("CALDER_VOICE", "on")
    assert ai_reader.live_allowed() and voice.allowed() and ai_reader.env_notes() == []
    monkeypatch.setenv("CALDER_AI_LIVE", "off")
    env_file("CALDER_AI_LIVE=on\n")
    assert not ai_reader.live_allowed()


def test_a_line_changed_while_the_copy_runs_counts_on_the_next_page(env_file):
    """Before, the first value read stayed until the restart: "on" changed to "off" in the file left live calls
    allowed in the running copy."""
    env_file(KEY_LINE + "CALDER_AI_LIVE=on\n")
    assert ai_reader.live_allowed() and ai_reader._key_for(MODEL, load_all()) == NOT_A_KEY
    env_file(KEY_LINE + "CALDER_AI_LIVE=off\n")
    assert not ai_reader.live_allowed() and ai_reader._key_for(MODEL, load_all()) == ""
    env_file(KEY_LINE)  # the line taken out: back to the default
    assert ai_reader.live_allowed()
    env_file("")  # the key taken out
    assert ai_reader._key_for(MODEL, load_all()) == "" and "GEMINI_API_KEY" not in os.environ


def test_the_start_says_a_line_that_was_not_understood_and_goes_on(env_file, capsys):
    """python -m calder_abm.check_settings and the service's start print the sentence; it is a note, not a stop."""
    from calder_abm import check_settings

    env_file(f"CALDER_AI_LIVE=off;\nGEMINI_API_KEY={NOT_A_KEY}\n")
    stops, notes = check_settings.problems()
    sentence = "The key file (.env) has a line for CALDER_AI_LIVE that could not be understood (line 1). It counts as off: saved answers only, no live AI call. Write it as CALDER_AI_LIVE=off or CALDER_AI_LIVE=on, on a line of its own."
    assert stops == [] and sentence in notes
    assert check_settings.main([]) == 0
    out = capsys.readouterr().out
    assert sentence in out and NOT_A_KEY not in out
    env_file("export CALDER_AI_LIVE=off\n")
    assert not any(".env" in line for line in check_settings.problems()[1])
