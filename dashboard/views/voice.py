"""The voice note in Write back, as plain data: the words of the button "Speak the note" and of every state it can
be in (asked by Prithvi on November 28, 2026: after a call Daniel speaks for ten seconds instead of typing; "is it
that accurate?": he sees the words before anything is saved, and corrects them).

The tool hears nothing itself. The browser's own speech recognition turns the speech into text (in Chrome and Edge
the sound goes to Google's or Microsoft's speech service over the internet, in Safari to Apple's), and the page says
so before it listens for the first time. The words go into the note box as typed words would; only "Save the note"
saves them, and the rules read the note as they read any other (AGENTS.md rules 15 and 22). Nothing here calls a
model, reads a record or decides anything, and no sound or word reaches the service before the note is saved.

Every word is in config/voice.yaml, which is not part of the build stamp. CALDER_VOICE=off (in the environment or as
a line in .env, read as CALDER_AI_LIVE is) switches the part off: the page then gets no words and draws no button.
"""

from __future__ import annotations

import os
import string

from calder_abm.config_loader import SettingsError, load_all, no_match_text

FILE = "voice"
SETTING = "CALDER_VOICE"
# the sentences the page draws as they are, and the browsers the page can tell apart for where the sound goes
WORDS = ("label", "stop", "start", "listening", "stopped", "unsupported", "failed", "denied", "heard_nothing", "mac_dictation")
BROWSERS = ("chrome", "edge", "safari")
# what the sentence about where the sound goes may name: the form's own button and this part's
MAY_NAME = ("save", "label", "start")


def allowed() -> bool:
    """Is the voice note switched on? On by default. Any value of CALDER_VOICE but on, yes, true, 1 or nothing
    switches it off, so a mistyped value never turns the microphone's button on for a firm that wanted it off."""
    from calder_abm.ai_reader import _load_env_file

    _load_env_file()
    return (os.environ.get(SETTING) or "").strip().lower() in ("", "on", "yes", "true", "1")


def _sentence(block: dict, key: str, at: tuple) -> str:
    text = block[key]  # a word that is not there names the file and the key
    if not isinstance(text, str) or not text.strip():
        raise SettingsError(no_match_text(FILE, (*at, key), text, "a sentence in words"))
    return text.strip()


def _filled(text: str, at: tuple, facts: dict[str, str]) -> str:
    """The sentence with the names of the two buttons put in. Anything else in braces is refused with its place."""
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError:
        raise SettingsError(no_match_text(FILE, at, text, "a sentence whose braces are closed")) from None
    for _literal, name, spec, conversion in parsed:
        if name is not None and (name not in MAY_NAME or spec or conversion):
            raise SettingsError(no_match_text(FILE, at, "{" + str(name) + "}", f"one of {', '.join('{' + item + '}' for item in MAY_NAME)}"))
    return text.format(**facts)


def words(save: str) -> dict | None:
    """The words of the voice note for a form whose button is `save` ("Save the note"), or None when the part is
    switched off. `privacy` is the sentence for a browser the page cannot name, `privacy_by` the sentence for each it
    can; the page picks one and writes none of its own."""
    if not allowed():
        return None
    block = load_all()[FILE]["voice"]
    out = {key: _sentence(block, key, ("voice",)) for key in WORDS}
    facts = {"save": save, "label": out["label"], "start": out["start"]}
    out["privacy"] = _filled(_sentence(block, "privacy", ("voice",)), ("voice", "privacy"), facts)
    by = block["privacy_by"]
    out["privacy_by"] = {name: _filled(_sentence(by, name, ("voice", "privacy_by")), ("voice", "privacy_by", name), facts) for name in BROWSERS}
    out["lang"] = _sentence(block, "lang", ("voice",))
    return out


def check() -> None:
    """Every word is there and names only what it may, whether or not the part is switched on: read before a start
    (calder_abm/check_settings.py), so a mistake in the file is said then and not on a company's page."""
    block = load_all()[FILE]["voice"]
    for key in (*WORDS, "lang"):
        _sentence(block, key, ("voice",))
    facts = dict.fromkeys(MAY_NAME, "")
    _filled(_sentence(block, "privacy", ("voice",)), ("voice", "privacy"), facts)
    for name in BROWSERS:
        _filled(_sentence(block["privacy_by"], name, ("voice", "privacy_by")), ("voice", "privacy_by", name), facts)
