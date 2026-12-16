"""The voice note in Write back ("Speak the note"), played in Chromium with a stand-in for the browser's speech
recognition (no microphone and no speech service are used: the stand-in says what the test tells it to).

    python3 tests/browser/voice.py [--python PY] [--port 8907] [--folder DIR] [--shots DIR] [--axe PATH]

It builds its own list and starts the service (as walk.py does), signs in as the demonstration's person, opens
ABC Corp, Write back, and checks at 1440x900 and 1280x720 (and, for its width, 390x844): the button is there and nothing is said before a press;
the first press of a session says where the sound goes and hears nothing; the next press listens ("Listening…", the
button named "Stop", Save held); words still being heard are drawn in the note box and are not yet the note; fixed
words are the note; Stop stops; the corrected text is exactly what Save the note saves; Escape and a silence stop;
a refused microphone, a speech service that does not answer and a browser with no speech recognition each say their
one sentence; CALDER_VOICE=off draws no button; and axe finds nothing serious with the part open. Then, with no
stand-in, what this Chromium itself allows the page (secure context, the microphone policy, a made-up microphone).
Pictures go to --shots. Exit 0 only when every check passed. Not collected by pytest.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import a11y  # noqa: E402
import harness  # noqa: E402

# A stand-in for webkitSpeechRecognition: it starts, then says only what the test tells it to (window.__voice).
STAND_IN = """
(() => {
  const voice = { mode: 'ok', made: 0, started: 0, now: null, lang: '', continuous: null, interim: null };
  class StandIn {
    constructor() { voice.made += 1; this.results = []; this.on = false; }
    start() {
      voice.started += 1; voice.now = this; voice.lang = this.lang; voice.continuous = this.continuous; voice.interim = this.interimResults;
      setTimeout(() => {
        if (voice.mode === 'ok') { this.on = true; this.onstart && this.onstart(); return; }
        this.onerror && this.onerror({ error: voice.mode });
        this.onend && this.onend();
      }, 30);
    }
    say(text, final) {
      if (!this.on) return;
      const last = this.results.length - 1;
      const at = last >= 0 && !this.results[last].isFinal ? last : this.results.length;
      this.results[at] = { isFinal: !!final, 0: { transcript: text, confidence: 0.9 }, length: 1 };
      this.onresult && this.onresult({ resultIndex: at, results: this.results });
    }
    end(error) {
      if (!this.on) return;
      this.on = false;
      if (error) this.onerror && this.onerror({ error });
      this.onend && this.onend();
    }
    stop() { setTimeout(() => this.end(), 30); }
    abort() { setTimeout(() => this.end('aborted'), 0); }
  }
  delete window.SpeechRecognition;
  window.webkitSpeechRecognition = StandIn;
  window.__voice = voice;
})();
"""
NONE = "delete window.SpeechRecognition; delete window.webkitSpeechRecognition; Object.defineProperty(window, 'webkitSpeechRecognition', { value: undefined }); Object.defineProperty(window, 'SpeechRecognition', { value: undefined });"
FIRST = "Walked the General Counsel through the terms."
SECOND = "Legal has no more comments."
# what he corrects the heard words to, one text for each window size (the service refuses the same note twice)
CORRECTED = {"1440x900": "Walked Jordan Hale through the terms. Legal has no more comments.", "1280x720": "Walked Jordan Hale through the terms. Legal has nothing more to add."}


class Checks:
    def __init__(self) -> None:
        self.rows: list[tuple[bool, str, str]] = []

    def ok(self, what: str, passed: bool, said: str = "") -> bool:
        self.rows.append((bool(passed), what, said))
        print(("pass  " if passed else "FAIL  ") + what + (f"  [{said}]" if said and not passed else ""), flush=True)
        return bool(passed)

    def failed(self) -> int:
        return sum(1 for row in self.rows if not row[0])


class VoiceService(harness.Service):
    """The harness's service, with CALDER_VOICE as given (the harness hands the service no CALDER_ setting of ours)."""

    voice: str | None = None

    def env(self) -> dict[str, str]:
        env = super().env()
        if self.voice is not None:
            env["CALDER_VOICE"] = self.voice
        return env


def words_of(page, account: str) -> dict:
    return page.evaluate("async (id) => (await (await fetch('/api/accounts/' + id)).json()).write", account)


def open_write_back(person: harness.Person, account: str) -> None:
    person.goto(f"/account/{account}")
    person.open_action("Write back what happened")
    person.one(person.page.locator("textarea:not(aside textarea)"), "the box for the note")


def box(page) -> str:
    return page.locator("textarea:not(aside textarea)").first.input_value()


def seen(person: harness.Person, words: str) -> bool:
    return person.shows(words)


def say(page, text: str, final: bool) -> None:
    page.evaluate("([text, final]) => window.__voice.now.say(text, final)", [text, final])
    page.wait_for_timeout(120)


def button(page, name: str):
    return page.get_by_role("button", name=harness.exact(name))


def play(playwright, service, account: str, size: str, shots: Path, check: Checks, axe: str | None) -> None:
    browser = harness.Browser(playwright, service.base, size=size, init=STAND_IN)
    person = harness.Person(browser)
    page = person.page
    at = f"{size}: "
    try:
        person.open_site()
        person.sign_in(*a11y.demo_sign_in())
        voice = words_of(page, account)["voice"]
        open_write_back(person, account)
        # ---- before
        check.ok(at + "the button “Speak the note” is beside the note box", person.visible(button(page, voice["label"])))
        check.ok(at + "nothing is said before a press", not page.locator(".voice-line").count() and not page.locator(".voice-state").count())
        check.ok(at + "one text box in Write back (the harness finds the note by it)", page.locator("textarea:not(aside textarea)").count() == 1)
        page.screenshot(path=str(shots / f"1-before-{size}.png"))
        if axe:
            found = [v for v in a11y.axe_on(page, axe) if v["impact"] in a11y.SERIOUS]
            check.ok(at + "axe, the part open, before: nothing serious or critical", not found, json.dumps(found)[:600])
        # ---- the first press of the session: where the sound goes, and nothing is heard
        button(page, voice["label"]).click()
        page.wait_for_timeout(200)
        check.ok(at + "the first press says where the sound goes, in Chrome's sentence", seen(person, voice["privacy_by"]["chrome"]), page.locator(".voice-line").all_inner_texts().__repr__())
        check.ok(at + "the first press hears nothing", page.evaluate("window.__voice.started") == 0)
        check.ok(at + "the sentence is said to a screen reader (the page's own live region)", page.locator("#live-polite").inner_text().strip() == voice["privacy_by"]["chrome"])
        page.screenshot(path=str(shots / f"2-first-press-{size}.png"))
        # N4 (the exploratory tester, 1280x720): the answer to the first press is in the window, not under its foot,
        # and the button's word says what the next press does
        in_view = page.evaluate("""() => { const inside = (el) => { if (!el) return false; const r = el.getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.bottom <= window.innerHeight; };
            return [inside(document.querySelector('.voice-line')), inside(document.querySelector('.voice-button'))]; }""")
        check.ok(at + "the first press's sentence is in the window at once, with its button", in_view == [True, True], str(in_view))
        # NEW-5 (the final checker): the sentence makes the form taller, and “Save the note” was cut by the window's foot
        save = page.evaluate("""() => { const el = document.querySelector('.write-form button[type=submit]'); if (!el) return null; const r = el.getBoundingClientRect();
            return { top: Math.round(r.top), bottom: Math.round(r.bottom), window: window.innerHeight, whole: r.height > 0 && r.top >= 0 && r.bottom <= window.innerHeight }; }""")
        check.ok(at + "after the first press the form's last button, “Save the note”, is still whole in the window", bool(save and save["whole"]), str(save))
        check.ok(at + "the button now says what the next press does (“Start listening”), and the sentence names it", person.visible(button(page, voice["start"])) and not button(page, voice["label"]).count() and voice["start"] in voice["privacy_by"]["chrome"])
        # ---- the next press listens
        button(page, voice["start"]).click()
        page.wait_for_timeout(250)
        asked = page.evaluate("[window.__voice.started, window.__voice.lang, window.__voice.continuous, window.__voice.interim]")
        check.ok(at + "the next press listens: English, continuous, with the words still being heard", asked == [1, voice["lang"], True, True], str(asked))
        check.ok(at + "“Listening…” is seen and the button is named “Stop”", seen(person, voice["listening"]) and person.visible(button(page, voice["stop"])) and not button(page, voice["label"]).count())
        check.ok(at + "“Listening…” is said to a screen reader", page.locator("#live-polite").inner_text().strip() == voice["listening"])
        check.ok(at + "Save the note is held while the browser listens", button(page, "Save the note").is_disabled())
        check.ok(at + "the line about where the sound goes is put away while it listens", not seen(person, voice["privacy_by"]["chrome"]))
        say(page, "walked the general", False)
        ghost = page.locator(".voice-interim")
        check.ok(at + "words still being heard are drawn in the box, and are not yet the note", ghost.count() == 1 and ghost.inner_text().strip() == "walked the general" and box(page) == "", f"{ghost.all_inner_texts()} / {box(page)!r}")
        inside = page.evaluate("""() => { const a = document.querySelector('.voice-interim').getBoundingClientRect(), b = document.querySelector('textarea:not(aside textarea)').getBoundingClientRect();
            return a.left >= b.left && a.right <= b.right + 1 && a.top >= b.top && a.bottom <= b.bottom + 1; }""")
        lighter = page.evaluate("() => [getComputedStyle(document.querySelector('.voice-interim')).color, getComputedStyle(document.querySelector('textarea:not(aside textarea)')).color]")
        check.ok(at + "they are inside the note box, in a lighter ink than the note", inside and lighter[0] != lighter[1], f"{inside} {lighter}")
        say(page, FIRST, True)
        check.ok(at + "fixed words are the note", box(page) == FIRST and not page.locator(".voice-interim").count(), repr(box(page)))
        say(page, "legal has no more", False)
        same_line = page.evaluate("""() => { const range = document.createRange(), ghost = document.querySelector('.voice-interim').getBoundingClientRect(), t = document.querySelector('textarea:not(aside textarea)');
            return [Math.round(ghost.top - t.getBoundingClientRect().top), Math.round(ghost.left - t.getBoundingClientRect().left)]; }""")
        check.ok(at + "the next words still being heard follow the note in the box", page.locator(".voice-interim").inner_text().strip() == "legal has no more" and box(page) == FIRST, str(same_line))
        page.screenshot(path=str(shots / f"3-listening-{size}.png"))
        if axe:
            found = [v for v in a11y.axe_on(page, axe) if v["impact"] in a11y.SERIOUS]
            check.ok(at + "axe, listening: nothing serious or critical", not found, json.dumps(found)[:600])
        page.emulate_media(reduced_motion="reduce")
        still = page.evaluate("() => getComputedStyle(document.querySelector('.voice-pulse'), '::after').animationName")
        page.screenshot(path=str(shots / f"3-listening-still-{size}.png"))
        page.emulate_media(reduced_motion="no-preference")
        moving = page.evaluate("() => getComputedStyle(document.querySelector('.voice-pulse'), '::after').animationName")
        check.ok(at + "the microphone pulses, and is still for a person who asked for less movement", moving == "voice-ring" and still == "none", f"{moving} / {still}")
        say(page, SECOND, True)
        # ---- Stop
        button(page, voice["stop"]).click()
        page.wait_for_timeout(250)
        check.ok(at + "Stop stops: the button is “Speak the note” again and the page says to read the note", person.visible(button(page, voice["label"])) and seen(person, voice["stopped"]) and not seen(person, voice["listening"]))
        check.ok(at + "the note is the two sentences, one space between them", box(page) == f"{FIRST} {SECOND}", repr(box(page)))
        check.ok(at + "nothing was saved by speaking", words_of(page, account)["notes"] == [] or all(FIRST not in note["body"] for note in words_of(page, account)["notes"]))
        check.ok(at + "Save the note can be pressed again", not button(page, "Save the note").is_disabled())
        page.screenshot(path=str(shots / f"4-after-{size}.png"))
        if axe:
            found = [v for v in a11y.axe_on(page, axe) if v["impact"] in a11y.SERIOUS]
            check.ok(at + "axe, after: nothing serious or critical", not found, json.dumps(found)[:600])
        # ---- he corrects the words, and Save the note saves exactly them
        person.write_note(CORRECTED[size])
        person.save_note()
        bodies = [note["body"] for note in words_of(page, account)["notes"]]
        check.ok(at + "Save the note saves exactly the corrected text", CORRECTED[size] in bodies and f"{FIRST} {SECOND}" not in bodies, str(bodies))
        page.screenshot(path=str(shots / f"5-saved-{size}.png"))
        # ---- later in the session: no line again; Escape stops; typed words are kept and heard words follow them
        open_write_back(person, account)
        person.write_note("Typed first.")
        button(page, voice["label"]).click()
        page.wait_for_timeout(250)
        check.ok(at + "later in the session the first press listens, and the line is not said again", page.evaluate("window.__voice.now.on") is True and not page.locator(".voice-line").count())
        say(page, "then spoken", True)
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        check.ok(at + "Escape stops listening, and the part stays open", person.visible(button(page, voice["label"])) and person.is_open("Write back what happened"))
        check.ok(at + "heard words follow the typed ones", box(page) == "Typed first. then spoken", repr(box(page)))
        # ---- a silence: the browser stops by itself, no word was heard
        person.write_note("")
        button(page, voice["label"]).click()
        page.wait_for_timeout(250)
        page.evaluate("window.__voice.now.end('no-speech')")
        page.wait_for_timeout(200)
        check.ok(at + "after a silence it stops, and says that no words were heard", person.visible(button(page, voice["label"])) and seen(person, voice["heard_nothing"]) and box(page) == "")
        # ---- words shown and never fixed are kept when the browser stops
        button(page, voice["label"]).click()
        page.wait_for_timeout(250)
        say(page, "half a sentence", False)
        page.evaluate("window.__voice.now.end()")
        page.wait_for_timeout(200)
        check.ok(at + "words that were shown and never fixed are kept in the box", box(page) == "half a sentence", repr(box(page)))
        # ---- the microphone refused, and a speech service that does not answer
        for mode, key in (("not-allowed", "denied"), ("network", "failed"), ("audio-capture", "failed")):
            person.write_note("")
            page.evaluate("(mode) => { window.__voice.mode = mode; }", mode)
            button(page, voice["label"]).click()
            page.wait_for_timeout(300)
            line = " ".join(page.locator(".voice-line").all_inner_texts())
            check.ok(at + f"{mode}: its one calm sentence, then the Mac's own dictation", line == f"{voice[key]} {voice['mac_dictation']}" and seen(person, voice[key]) and seen(person, voice["mac_dictation"]), line)
            check.ok(at + f"{mode}: no sentence names the error", mode not in page.locator("main, body").first.inner_text())
            if mode == "not-allowed":
                page.screenshot(path=str(shots / f"6-microphone-refused-{size}.png"))
            if mode == "network":
                page.screenshot(path=str(shots / f"7-no-internet-{size}.png"))
        if axe:
            found = [v for v in a11y.axe_on(page, axe) if v["impact"] in a11y.SERIOUS]
            check.ok(at + "axe, a sentence shown: nothing serious or critical", not found, json.dumps(found)[:600])
        trouble = browser.take()
        check.ok(at + "no console error, no failed request, nothing asked off this computer", not trouble.bad(), "; ".join(trouble.bad())[:600])
    finally:
        browser.close()


def none_there(playwright, service, account: str, shots: Path, check: Checks) -> None:
    browser = harness.Browser(playwright, service.base, size="1440x900", init=NONE)
    person = harness.Person(browser)
    try:
        person.open_site()
        person.sign_in(*a11y.demo_sign_in())
        voice = words_of(person.page, account)["voice"]
        open_write_back(person, account)
        line = " ".join(person.page.locator(".voice-line").all_inner_texts())
        check.ok("a browser with no speech recognition: the sentence, the Mac's dictation, and no button", line == f"{voice['unsupported']} {voice['mac_dictation']}" and seen(person, voice["unsupported"]) and not button(person.page, voice["label"]).count(), line)
        person.write_note("Typed as before.")
        check.ok("there the note is typed as before", not button(person.page, "Save the note").is_disabled())
        person.page.screenshot(path=str(shots / "8-no-speech-recognition-1440x900.png"))
    finally:
        browser.close()


def narrow(playwright, service, account: str, shots: Path, check: Checks) -> None:
    """A phone's width: the part stays inside the window while it listens."""
    browser = harness.Browser(playwright, service.base, init=STAND_IN, viewport=(390, 844))
    person = harness.Person(browser)
    page = person.page
    try:
        person.open_site()
        person.sign_in(*a11y.demo_sign_in())
        voice = words_of(page, account)["voice"]
        open_write_back(person, account)
        button(page, voice["label"]).click()
        page.wait_for_timeout(200)
        first = page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth && document.querySelector('.voice').getBoundingClientRect().right <= window.innerWidth")
        button(page, voice["start"]).click()
        page.wait_for_timeout(250)
        say(page, FIRST, True)
        say(page, "legal has no more comments and the letter can go out", False)
        button(page, voice["stop"]).scroll_into_view_if_needed()
        fits = page.evaluate("""() => { const t = document.querySelector('textarea:not(aside textarea)').getBoundingClientRect(), g = document.querySelector('.voice-interim').getBoundingClientRect();
            return document.documentElement.scrollWidth <= window.innerWidth && g.left >= t.left && g.right <= t.right + 1 && g.bottom <= t.bottom + 1; }""")
        check.ok("390x844: the part and the words being heard stay inside the window and the box", first and fits, f"{first} {fits}")
        page.screenshot(path=str(shots / "3-listening-390x844.png"))
    finally:
        browser.close()


def switched_off(playwright, service, account: str, shots: Path, check: Checks) -> None:
    browser = harness.Browser(playwright, service.base, size="1440x900", init=STAND_IN)
    person = harness.Person(browser)
    try:
        person.open_site()
        person.sign_in(*a11y.demo_sign_in())
        check.ok("CALDER_VOICE=off: Python sends no words", words_of(person.page, account)["voice"] is None)
        open_write_back(person, account)
        check.ok("CALDER_VOICE=off: no button, no line, and the note box as before", not person.page.locator(".voice, .voice-line").count() and not button(person.page, "Speak the note").count() and person.page.locator("textarea:not(aside textarea)").count() == 1)
        person.page.screenshot(path=str(shots / "9-switched-off-1440x900.png"))
    finally:
        browser.close()


def this_chromium(playwright, service, account: str, check: Checks) -> list[str]:
    """With no stand-in: what this Chromium allows the page itself, under the service's own headers."""
    notes = []
    chromium = playwright.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
    try:
        context = chromium.new_context(viewport={"width": 1440, "height": 900})
        harness.themed(context)
        context.grant_permissions(["microphone"], origin=service.base)  # the person said yes to the microphone before
        page = context.new_page()
        a11y.sign_in(page, service.base, *a11y.demo_sign_in())
        found = page.evaluate("""async () => {
          const out = { secure: window.isSecureContext, speech: typeof (window.SpeechRecognition || window.webkitSpeechRecognition),
            policy: document.featurePolicy ? document.featurePolicy.allowsFeature('microphone') : null,
            list: document.featurePolicy ? document.featurePolicy.getAllowlistForFeature('microphone') : null };
          try { const s = await navigator.mediaDevices.getUserMedia({ audio: true }); out.microphone = s.getAudioTracks().length; s.getTracks().forEach((t) => t.stop()); }
          catch (e) { out.microphone = 'refused'; }
          return out;
        }""")
        notes.append(f"this Chromium on {service.base}: {json.dumps(found)}")
        check.ok("no stand-in: 127.0.0.1 is a secure context for the page", found["secure"] is True, str(found))
        check.ok("no stand-in: the headers leave the microphone to the page's own origin and no other", found["policy"] is True and found["list"] == [service.base], str(found))
        check.ok("no stand-in: the page gets a (made-up) microphone when it asks", found["microphone"] == 1, str(found))
        # the real recogniser of this Chromium: it has no speech service here, so the part must end calmly
        page.goto(service.base + f"/account/{account}", wait_until="domcontentloaded")
        a11y.settle(page)
        a11y.press(page, "Write back what happened")
        page.get_by_role("button", name="Speak the note", exact=True).click()
        early = " ".join(page.locator(".voice-line, .voice-state").all_inner_texts())
        page.get_by_role("button", name="Start listening", exact=True).click()
        page.wait_for_timeout(12500)
        said = " ".join(page.locator(".voice-line, .voice-state").all_inner_texts())
        voice = words_of(page, account)["voice"]
        notes.append(f"this Chromium's own speech recognition, pressed for real: the first press said “{early}”; 12.5 s after the second the page said “{said}”")
        # this headless Chromium's recogniser gives no sign at all (no start, no error): the part must not wait for ever
        check.ok("no stand-in: a recogniser that listens goes on, and one that never answers ends in Python's sentence", voice["listening"] in said or said == f"{voice['failed']} {voice['mac_dictation']}", said)
    finally:
        chromium.close()
    return notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--python")
    parser.add_argument("--port", type=int)
    parser.add_argument("--folder")
    parser.add_argument("--shots", default=str(harness.PROJECT / "tests" / "browser" / "shots-voice"))
    parser.add_argument("--axe", default=str(a11y.AXE))
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    shots = Path(args.shots)
    shots.mkdir(parents=True, exist_ok=True)
    axe = Path(args.axe).read_text(encoding="utf-8") if Path(args.axe).exists() else None
    check = Checks()
    if axe is None:
        check.ok(f"axe-core is at {args.axe}", False)
    service = VoiceService(python=args.python, port=args.port, folder=Path(args.folder) if args.folder else None)
    notes: list[str] = []
    try:
        service.build()
        service.start()
        with sync_playwright() as playwright:
            first = harness.Browser(playwright, service.base)
            try:
                me = harness.Person(first)
                me.open_site()
                me.sign_in(*a11y.demo_sign_in())
                account = first.page.evaluate("async () => (await (await fetch('/api/accounts')).json()).companies.find((c) => c.name === 'ABC Corp').id")
            finally:
                first.close()
            for size in harness.SIZES:
                play(playwright, service, account, size, shots, check, axe)
            narrow(playwright, service, account, shots, check)
            none_there(playwright, service, account, shots, check)
            notes = this_chromium(playwright, service, account, check)
            service.voice = "off"
            service.restart()
            switched_off(playwright, service, account, shots, check)
    except harness.Stuck as stuck:
        check.ok(f"could not go on: {stuck}", False)
    finally:
        service.close()
    for note in notes:
        print("note  " + note)
    print(f"{len(check.rows) - check.failed()} of {len(check.rows)} checks passed." + ("" if not check.failed() else f" {check.failed()} FAILED."))
    return 1 if check.failed() else 0


if __name__ == "__main__":
    sys.exit(main())
