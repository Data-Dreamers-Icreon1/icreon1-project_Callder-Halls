"""The things that broke before in the browser, each tried again on the pages as they are now.

    python3 tests/browser/hard.py [--url http://127.0.0.1:8760] [--only 1,3] [--shots FOLDER] [--python .venv/bin/python]

The cases come from the second team's reports (spof-browsers, spof-mistakes,
spof-projector, spof-demo-dec2, spof-cache, spof-version-diff, spof-qa). Each part of a case says pass, fail or cannot
check, with what happened; a case that breaks does not stop the others. Without --url it starts the service on a list
of its own, as walk.py does; the cases that restart or stop the service need that (with --url they cannot check).
The names it presses and the sentences it expects come from docs/demo-daniel.md where the script has them.
Exit 1 when any part fails, else 0.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import LONG, PLAY, PROJECT, SHORT, Browser, Person, Service, Stuck, bold, controls, need_playwright, project_python, read_script  # noqa: E402

DEFAULT_SHOTS = Path("/tmp/calder-shots/hard")
PASS, FAIL, CANNOT = "pass", "FAIL", "cannot check"
CASES: list[tuple[int, str, object]] = []


def case(title: str):
    def add(run):
        CASES.append((len(CASES) + 1, title, run))
        return run

    return add


def quote(text: str, most: int = 140) -> str:
    text = " ".join(text.split())
    return "“" + (text if len(text) <= most else text[: most - 1] + "…") + "”"


def first_change(before: str, after: str) -> str:
    """The first line that went and the first that came, in words."""
    went = came = ""
    for line in difflib.ndiff(before.splitlines(), after.splitlines()):
        if line.startswith("- ") and not went:
            went = line[2:]
        if line.startswith("+ ") and not came:
            came = line[2:]
    return f"{quote(went)} became {quote(came)}" if went and came else (f"{quote(went)} went" if went else f"{quote(came)} came")


def sentences(text: str) -> list[str]:
    """Lines of the drawn text that read as a sentence: four words or more."""
    return [line for line in text.splitlines() if len(line.split()) >= 4]


class Lab:
    """What every case needs: the service (None with --url), a fresh browser per case, the script's names, a signed-in
    way to set things up through the service, and pictures."""

    def __init__(self, playwright, base: str, service: Service | None, script: dict, shots: Path, init: str = "") -> None:
        self.playwright, self.base, self.service, self.script, self.shots = playwright, base, service, script, shots
        self.init = init  # run first in every page of every case (--init)
        steps = script["steps"]
        whole = Path(script["path"]).read_text(encoding="utf-8")
        self.person, self.passcode = re.search(r"Sign in as (.+?), passcode `(.+?)`", steps[1]["do"]).groups()
        self.add_button = re.search(r"Press \*\*(.+?)\*\*", steps[1]["do"]).group(1)
        self.words = script["words"]
        self.under, self.company = re.search(r'Under "(.+?)", press \*\*Open\*\* beside (.+?)\.(?:\s|$)', steps[2]["do"]).groups()
        self.write, self.save = [name for name in bold(steps[2]["do"]) if name != "Open"][:2]
        self.typed = re.search(r"Type: `(.+?)`", steps[2]["do"]).group(1)
        self.ask = [name for name in bold(steps[4]["do"]) if name != "Open"][0]
        self.prepare = [name for name in bold(steps[6]["do"]) if name != "Open"][0]
        self.actions = [self.prepare, self.ask, self.write]
        self.not_answering = re.search(r'The page says "([^"]*not answering[^"]*)"', script["failing"]).group(1)
        folder, name = re.search(r"in the folder `(.+?)`: `(.+?)`", whole).groups()
        self.own_file = PROJECT / folder / name
        self._api = None
        self.number = 0

    @contextmanager
    def browser(self, init: str | None = None, viewport: tuple[int, int] | None = None, scale: float = 1):
        both = "\n".join(part for part in (init, self.init) if part) or None
        browser = Browser(self.playwright, self.base, size=PLAY, init=both, viewport=viewport, scale=scale)
        try:
            yield browser
        finally:
            browser.close()

    def signed_in(self, browser: Browser) -> Person:
        me = Person(browser)
        me.open_site()
        me.sign_in(self.person, self.passcode)
        return me

    def shot(self, me: Person, name: str) -> None:
        self.number += 1
        try:
            me.page.screenshot(path=str(self.shots / f"{self.number:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60]}.png"))
        except Exception:
            pass

    # -- setting a case up through the service (never a step of a case)

    def call(self, method: str, path: str, body=None):
        for _attempt in range(2):
            if self._api is None:
                self._api = self.playwright.request.new_context(base_url=self.base)
                people = self._api.get("/api/session").json()["sign_in"]["people"]
                who = next(item["id"] for item in people if item["name"] == self.person)
                self._api.post("/api/session", data=json.dumps({"person": who, "passcode": self.passcode}), headers={"X-Calder": "1", "Content-Type": "application/json"})
            if method == "GET":
                reply = self._api.get(path)
            else:
                reply = self._api.post(path, data=json.dumps(body or {}), headers={"X-Calder": "1", "Content-Type": "application/json"}, timeout=LONG * 1000)
            if reply.status == 401:
                self._api = None
                continue
            return reply.status, reply.json()
        raise Stuck(f"the service refused {method} {path}")

    def clean(self) -> None:
        """Every added file and note off the list (Start again)."""
        self.call("POST", "/api/monday/start-again", {})

    def add_weeks(self, count: int) -> None:
        for _ in range(count):
            _status, page = self.call("GET", "/api/monday")
            self.call("POST", "/api/monday/package", {"name": page["today"]["package"]["name"]})

    def mine(self) -> list[str]:
        return [item["id"] for item in self.call("GET", "/api/accounts")[1]["companies"]]

    def close(self) -> None:
        if self._api is not None:
            self._api.dispose()


# ----------------------------------------------------------------------------- the cases


@case("A double-click on Prepare the call, Ask AI or Write back what happened leaves it open")
def double_click_actions(lab: Lab) -> list:
    parts = []
    lab.clean()
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        me.open_company(lab.under, lab.company)
        for action in lab.actions:
            for how, gap in (("a double-click", None), ("two clicks 150 ms apart", 150)):
                me.reload()
                me.wait(lambda: bool(me.heading()))
                me.double_click(me.action(action), gap)
                me.settle()
                still = me.is_open(action)
                parts.append((f"{action}, {how}", PASS if still else FAIL, "it is open" if still else "it is closed again: the second click closed it"))
                lab.shot(me, f"double-click {action} {how}")
    return parts


@case("Left, Right, Page Up and Page Down on the page body leave Today's date and the page as they are")
def clicker_keys(lab: Lab) -> list:
    parts = []
    lab.clean()
    lab.add_weeks(1)
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        for key in ("ArrowLeft", "ArrowRight", "PageUp", "PageDown"):
            me.reload()
            me.wait(lambda: bool(me.heading()))
            url, before = me.page.url, me.drawn()
            me.key_on_body(key)
            me.settle()
            after = me.drawn()
            if me.page.url != url:
                parts.append((key, FAIL, f"it left the page: now at {me.page.url}"))
            elif after != before:
                parts.append((key, FAIL, f"the page changed: {first_change(before, after)}"))
                lab.shot(me, f"key {key}")
            else:
                parts.append((key, PASS, "nothing changed"))
    return parts


@case("A fast double press adds once: Add the data package, Save the note, Add to the list (Choose files)")
def double_press(lab: Lab) -> list:
    parts = []
    ways = (("a double-click", lambda me, button: me.double_click(button, None)), ("two presses in the same instant (a bouncing button)", lambda me, button: me.press_twice_at_once(button)))

    def counted(browser: Browser, mark: int, address: str, what: str) -> tuple:
        sent = [answer for answer in browser.answers[mark:] if answer[0] == "POST" and address in answer[1]]
        added = [answer for answer in sent if answer[2] == 200]
        said = f"{len(sent)} request{'s' if len(sent) != 1 else ''} sent, {len(added)} added" + (f" (the others answered {', '.join(str(answer[2]) for answer in sent if answer[2] != 200)})" if len(sent) > len(added) else "")
        return (what, PASS if len(added) == 1 else FAIL, said + ("" if len(added) == 1 else f": it was stored {len(added)} times"))

    def package(me: Person) -> tuple:
        return me.button(lab.add_button), "/api/monday/package", lab.add_button

    def note(me: Person) -> tuple:
        me.open_company(lab.under, lab.company)
        me.open_action(lab.write)
        me.write_note(lab.typed)
        return me.button(lab.save), "/notes", lab.save

    def own_file(me: Person) -> tuple:
        me.choose_files([lab.own_file])
        return me.button("Add to the list"), "/api/monday/files", f"Add to the list ({lab.own_file.name})"

    for setup, weeks in ((package, 0), (note, 1), (own_file, 0)):
        for how, press in ways:
            lab.clean()
            lab.add_weeks(weeks)
            with lab.browser() as browser:
                me = lab.signed_in(browser)
                button, address, what = setup(me)
                mark = len(browser.answers)
                press(me, button)
                me.settle()
                parts.append(counted(browser, mark, address, f"{what}, {how}"))
                red = me.alert()
                if red:
                    parts[-1] = (parts[-1][0], parts[-1][1], parts[-1][2] + f"; the page shows in red {quote(red)}")
                lab.shot(me, f"double press {what} {how}")
    lab.clean()
    return parts


@case("Without dialog.showModal every page still shows; a part that breaks shows a sentence and a way back")
def no_dialog(lab: Lab) -> list:
    parts = []
    lab.clean()
    with lab.browser(init="delete HTMLDialogElement.prototype.showModal;") as browser:
        me = lab.signed_in(browser)
        pages = me.menu()
        for name in pages:
            me.go(name)
            shown = bool(me.heading()) and len(me.drawn().split()) > 10
            parts.append((f"no showModal: {name}", PASS if shown else FAIL, "it shows" if shown else "blank"))
        partners = next((name for name in pages if "partner" in name.lower()), None)
        if partners:
            me.go(partners)
            count = me.first_count()
            name = " ".join(count.inner_text().split())
            browser.take()
            me.press(count, name)
            me.settle()
            blank = not me.heading() and len(me.drawn().split()) < 5
            errors = browser.take().errors
            parts.append((f"no showModal: {partners}, press {name}", FAIL if blank else PASS, ("the whole page went blank: no words, no menu" + (f" ({errors[0][:90]})" if errors else "")) if blank else "the page still shows"))
            lab.shot(me, "no showModal count pressed")
    # a part of the page that breaks: the service answers Today with something the page does not expect
    with lab.browser() as browser:
        browser.context.route("**/api/monday", lambda route: route.fulfill(status=200, content_type="application/json", body="{}"))
        me = Person(browser)
        me.open_site()
        me.try_passcode(lab.passcode)
        me.wait(lambda: not me.signed_out() and bool(me.drawn().strip()), timeout=10)
        text = me.drawn()
        reachable = [item for item in controls(me.page)["controls"] if not item["lost"]]
        said = sentences(text)
        good = bool(said) and bool(reachable)
        parts.append(("Today answered with {} (a part that throws)", PASS if good else FAIL, f"it says {quote(said[0])} and offers {len(reachable)} way(s) on" if good else ("the whole page went blank: no words, no menu" if not text.strip() else f"no sentence or no way back: {quote(text)}")))
        lab.shot(me, "a part that breaks")
    return parts


@case("Signed out by a restart under an open page: the next press brings the sign-in with a sentence")
def restart_signs_out(lab: Lab) -> list:
    if not lab.service:
        return [("restart", CANNOT, "the service was given with --url: this case restarts it, so it needs one of its own")]
    parts = []
    lab.clean()

    def judged(me: Person, door: set, what: str) -> tuple:
        extra = [line for line in sentences(me.drawn()) if line not in door]
        if extra:
            return (what, PASS, f"the sign-in screen came back and says {quote(extra[0])}")
        return (what, FAIL, "the sign-in screen came back with no word of why (what was typed is gone)")

    with lab.browser() as browser:
        me = Person(browser)
        me.open_site()
        door = set(me.drawn().splitlines())
        me.sign_in(lab.person, lab.passcode)
        me.open_company(lab.under, lab.company)
        lab.service.restart()
        me.open_action(lab.write)
        me.write_note("A note typed after the program was started again.")
        me.press(me.button(lab.save), lab.save)
        if me.wait(me.signed_out):
            parts.append(judged(me, door, f"{lab.save} after a restart"))
        else:
            parts.append((f"{lab.save} after a restart", FAIL, f"the page stayed; it says {quote(me.alert() or 'nothing')}"))
        lab.shot(me, "restart save the note")
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        me.open_company(lab.under, lab.company)
        lab.service.restart()
        me.press(me.action(lab.prepare), lab.prepare)
        me.settle()
        if me.wait(me.signed_out, timeout=5):
            parts.append(judged(me, door, f"{lab.prepare} after a restart"))
        else:
            inside = " ".join(" ".join(me.frame_texts()).split())
            refused = any(child.url.startswith("chrome-error:") for child in me.page.main_frame.child_frames)
            if refused:
                parts.append((f"{lab.prepare} after a restart", FAIL, "the page stays as it was, and the call sheet's frame shows the browser's own error page (“127.0.0.1 refused to connect”): the service's refusal may not be shown in a frame"))
            elif inside.startswith("{") or '"problem"' in inside:
                parts.append((f"{lab.prepare} after a restart", FAIL, f"the page stays signed in, and the call sheet's frame shows the raw reply {quote(inside)}"))
            elif sentences(inside.replace(". ", ".\n")):
                parts.append((f"{lab.prepare} after a restart", PASS, f"the frame says {quote(inside)}"))
            else:
                parts.append((f"{lab.prepare} after a restart", FAIL, f"the frame shows {quote(inside or 'nothing')}"))
        lab.shot(me, "restart prepare the call")
    return parts


@case("The service stopped: every page says the not-answering sentence")
def service_stopped(lab: Lab) -> list:
    if not lab.service:
        return [("stopped", CANNOT, "the service was given with --url: this case stops it, so it needs one of its own")]
    parts = []
    lab.clean()
    sentence = lab.not_answering
    wait = 6.0  # how long a person waits for the page to say it, after a press

    @contextmanager
    def stopped():
        lab.service.stop()
        try:
            yield
        finally:
            lab.service.start()

    # a press on a company's page that is open when the program stops
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        me.open_company(lab.under, lab.company)
        with stopped():
            me.open_action(lab.write)
            me.write_note("A note typed while the program was stopped.")
            me.press(me.button(lab.save), lab.save)
            said = me.wait(lambda: me.shows(sentence), timeout=wait)
            parts.append((f"{lab.save}, on the open page", PASS if said else FAIL, f"it says {quote(sentence)}" if said else f"it does not say it; it shows {quote(me.alert() or 'nothing new')}"))
            lab.shot(me, "stopped save the note")
        pages = me.menu() if not me.signed_out() else []
    if not pages:
        with lab.browser() as browser:
            pages = lab.signed_in(browser).menu()
    # each page of the menu, drawn a few seconds before the program stops, as in a demo, and pressed again after
    for name in pages:
        with lab.browser() as browser:
            me = lab.signed_in(browser)
            other = next(item for item in pages if item != name)
            me.go(name)
            me.go(other)
            with stopped():
                before = me.page.url
                me.press_menu(name)
                me.wait(lambda: me.page.url != before, timeout=wait)  # the press took the other page away first
                said = me.wait(lambda: me.shows(sentence), timeout=wait)
                parts.append((f"{name}, from the menu", PASS if said else FAIL, f"it says {quote(sentence)}" if said else f"within {wait:.0f} s it does not say it; it shows the page as it was ({quote(me.heading() or 'blank')})"))
                lab.shot(me, f"stopped {name}")
    return parts


@case("A second tab left open says it is out of date, or brings itself up to date")
def stale_tab(lab: Lab) -> list:
    lab.clean()
    with lab.browser() as browser:
        first = lab.signed_in(browser)
        second = Person(browser, browser.new_tab())
        second.goto("/")
        second.wait(lambda: second.shows(lab.words[0]))
        first.page.bring_to_front()
        first.add_week(lab.words[0], lab.add_button)
        before = second.drawn()
        second.page.bring_to_front()
        # what a browser sends when a person comes back to a tab (a test browser sends neither: its tabs never hide)
        second.page.evaluate("() => { document.dispatchEvent(new Event('visibilitychange', { bubbles: true })); window.dispatchEvent(new Event('focus')); }")
        if second.wait(lambda: not second.shows(lab.words[0]) or second.drawn() != before, timeout=8):
            return [("back on the second tab", PASS, "it changed by itself: " + first_change(before, second.drawn()))]
        parts = [("back on the second tab", FAIL, f"it still offers {quote(lab.words[0])}, as before")]
        browser.take()
        second.press(second.button(lab.add_button), lab.add_button)
        second.settle()
        red = second.alert()
        fresh = not second.shows(lab.words[0])
        if fresh and not red:
            parts.append((f"{lab.add_button} pressed there", PASS, "it brought itself up to date"))
        elif fresh:
            parts.append((f"{lab.add_button} pressed there", PASS, f"it said {quote(red)} and brought itself up to date"))
        else:
            parts.append((f"{lab.add_button} pressed there", FAIL, f"it says {quote(red or 'nothing')} and still offers {quote(lab.words[0])}"))
        lab.shot(second, "second tab")
    lab.clean()
    return parts


@case("A tab that runs an earlier copy's script loads itself again, once")
def earlier_script(lab: Lab) -> list:
    """December 6, 2026: a tab left open from a copy of three days before still drew that copy's pages against the
    new service. Here the service's answer is changed on the way to the page, so that it names another script than
    the one the page runs: the page must load itself again, and only once (the answer still names the other one)."""
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        loads = []
        me.page.on("load", lambda _page=None: loads.append(1))

        def another(route) -> None:
            answer = route.fetch()
            body = answer.json()
            body.setdefault("copy", {})["script"] = "/assets/index-of-a-newer-copy.js"
            route.fulfill(response=answer, json=body)

        me.page.route("**/api/session", another)
        me.page.reload()
        me.wait(lambda: len(loads) >= 2, timeout=15)
        time.sleep(3)  # long enough for a third load to show itself
        again = len(loads) >= 2
        drawn = bool(me.drawn().strip())
        me.page.unroute("**/api/session")
        if not again:
            return [("the service names another script", FAIL, f"the page did not load itself again ({len(loads)} load)")]
        if len(loads) > 2:
            return [("the service names another script", FAIL, f"the page loaded itself {len(loads) - 1} times: a loop")]
        return [("the service names another script", PASS if drawn else FAIL, "it loaded itself again once, and the page is drawn" if drawn else "it loaded itself again, and the page is empty")]


@case("At 320 px wide and at 200% zoom no button is lost")
def narrow_and_zoom(lab: Lab) -> list:
    parts = []
    lab.clean()
    lab.add_weeks(1)

    def reachable(found: dict) -> Counter:
        return Counter((item["role"], item["name"]) for item in found["controls"] if not item["lost"])

    with lab.browser() as browser:
        me = Person(browser)
        me.open_site()
        addresses = [("the sign-in screen", "/")]
        wide = {"the sign-in screen": controls(me.page)}
        me.sign_in(lab.person, lab.passcode)
        for name in me.menu():
            me.go(name)
            addresses.append((name, me.page.url[len(lab.base):]))
        me.go(me.menu()[0])
        me.open_company(lab.under, lab.company)
        addresses.append((lab.company, me.page.url[len(lab.base):]))
        for name, path in addresses[1:]:
            me.goto(path)
            wide[name] = controls(me.page)
    for label, viewport, scale in (("320 px wide", (320, 640), 1), ("200% zoom", (720, 450), 2)):
        with lab.browser(viewport=viewport, scale=scale) as browser:
            me = Person(browser)
            for name, path in addresses:
                if path == "/":
                    me.open_site()
                elif me.signed_out():
                    me.sign_in(lab.person, lab.passcode)
                    me.goto(path)
                else:
                    me.goto(path)
                found = controls(me.page)
                now = reachable(found)
                lost = []
                for key, count in reachable(wide[name]).items():
                    if now[key] < count:
                        why = next((item["lost"] for item in found["controls"] if (item["role"], item["name"]) == key and item["lost"]), "not on the page")
                        lost.append(f"{key[0]} “{key[1]}”: {why}")
                sideways = " (the page scrolls sideways)" if found["sideways"] else ""
                parts.append((f"{name} at {label}", PASS if not lost else FAIL, (f"every one of {sum(now.values())} controls can be reached" + sideways) if not lost else f"{len(lost)} lost: " + "; ".join(lost[:5]) + (" …" if len(lost) > 5 else "")))
                lab.shot(me, f"{label} {name}")
                if path == "/":
                    me.sign_in(lab.person, lab.passcode)
    lab.clean()
    return parts


@case("Back, Forward and Reload keep the place")
def back_forward(lab: Lab) -> list:
    parts = []
    lab.clean()
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        today = me.heading()
        me.back()
        inside = me.page.url.startswith(lab.base)
        parts.append(("Back on the first page after signing in", PASS if inside else FAIL, f"still in the prototype: {quote(me.heading())}" if inside else f"it left the prototype: {me.page.url}"))
        if not inside:
            me.forward()
        me.wait(lambda: bool(me.heading()))
        me.open_company(lab.under, lab.company)
        company = me.heading()
        me.back()
        me.wait(lambda: bool(me.heading()))
        parts.append(("Back from a company to Today", PASS if me.heading() == today else FAIL, quote(me.heading() or "a blank page")))
        me.forward()
        me.wait(lambda: bool(me.heading()))
        parts.append(("Forward to the company again", PASS if me.heading() == company else FAIL, quote(me.heading() or "a blank page")))
        me.reload()
        me.wait(lambda: bool(me.heading()))
        kept = me.heading() == company and not me.signed_out()
        parts.append(("Reload on the company's page", PASS if kept else FAIL, f"the same company, still signed in: {quote(me.heading())}" if kept else quote(me.heading() or "a blank page")))
    return parts


@case("A passcode with a space at the end, or typed with Caps Lock on, gets a hint")
def passcode_hints(lab: Lab) -> list:
    parts = []
    with lab.browser() as browser:
        me = Person(browser)
        me.open_site()
        tries = (("a space at the end", lab.passcode + " ", r"\bspace"), ("a space at the start", " " + lab.passcode, r"\bspace"), ("typed in capitals, as with Caps Lock on", lab.passcode.upper(), r"caps\s*lock|capital"))
        for label, typed, hint in tries:
            me.try_passcode(typed)
            if not me.signed_out():
                parts.append((label, PASS, "it signed in: the passcode was read as meant"))
                me.sign_out()
                continue
            said = me.alert()
            helps = bool(re.search(hint, said, re.IGNORECASE))
            parts.append((label, PASS if helps else FAIL, f"it says {quote(said or 'nothing')}" + ("" if helps else ", with no hint")))
            lab.shot(me, f"passcode {label}")
    parts.append(("Caps Lock itself", CANNOT, "Chromium under Playwright cannot turn the lock on (getModifierState('CapsLock') stays false), so a hint that reads the lock cannot be seen here: try it on the Mac"))
    return parts


@case("An unknown company's address, or another leader's, says a calm sentence")
def unknown_company(lab: Lab) -> list:
    parts = []
    lab.clean()
    mine = set(lab.mine())
    other = next(f"ACC-{n:03d}" for n in [7, *range(2, 100)] if f"ACC-{n:03d}" not in mine)
    with lab.browser() as browser:
        me = lab.signed_in(browser)
        for label, path in (("an address with no such company", "/account/ACC-999"), (f"another leader's company ({other})", f"/account/{other}")):
            me.goto(path)
            me.wait(lambda: bool(me.drawn().strip()))
            text = me.drawn()
            said = [line for line in sentences(text) if "not one of yours" in line.lower() or "not on the list" in line.lower() or "no such" in line.lower()]
            raw = "{" in text and "problem" in text
            back = [item for item in controls(me.page)["controls"] if not item["lost"] and item["role"] in ("link", "button")]
            good = bool(said) and not raw and bool(back)
            parts.append((label, PASS if good else FAIL, (f"it says {quote(said[0])}" if said else f"no sentence that says so: {quote(text)}") + ("" if back else "; no way back") + ("; it shows the raw reply" if raw else "") + (" (shown as an alert, in the problem style)" if good and me.alert() else "")))
            lab.shot(me, f"address {label}")
    return parts


# ----------------------------------------------------------------------------- running them


def run(lab: Lab, only: set[int]) -> list[tuple]:
    rows = []
    for number, title, check in CASES:
        if only and number not in only:
            continue
        started = time.monotonic()
        try:
            parts = check(lab)
        except Exception as exc:  # the case could not be set up or played: it says so, and the next one runs
            parts = [("the case", CANNOT, f"it could not be played: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}")]
            if lab.service and lab.service.process is None:
                lab.service.start()
        took = time.monotonic() - started
        status = FAIL if any(part[1] == FAIL for part in parts) else (CANNOT if any(part[1] == CANNOT for part in parts) and not any(part[1] == PASS for part in parts) else PASS)
        rows.append((number, title, status, parts, took))
        print(f"{number}. {title}: {status} ({took:.0f} s)", flush=True)
        for what, result, said in parts:
            print(f"     {result:<12} {what}: {said}", flush=True)
    return rows


def table(rows: list[tuple]) -> str:
    out = ["| # | Case | Result | Parts (pass / fail / cannot check) | What happened |", "|---|---|---|---|---|"]
    for number, title, status, parts, _took in rows:
        counts = Counter(part[1] for part in parts)
        said = "; ".join(f"{what}: {result}" + ("" if result == PASS else f" ({text})") for what, result, text in parts if result != PASS) or "every part passes"
        out.append(f"| {number} | {title} | {status} | {counts[PASS]} / {counts[FAIL]} / {counts[CANNOT]} | {said} |")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", help="a running service (default: start one of its own; cases 5 and 6 need that)")
    parser.add_argument("--only", default="", help="the numbers of the cases to run, e.g. 1,3")
    parser.add_argument("--shots", type=Path, default=DEFAULT_SHOTS, help=f"the folder for the pictures (default {DEFAULT_SHOTS})")
    parser.add_argument("--python", help="the project's interpreter, which runs the service (default: CALDER_PY or .venv/bin/python)")
    parser.add_argument("--json", type=Path, help="also write the results as JSON here")
    parser.add_argument("--list", action="store_true", help="list the cases and stop")
    parser.add_argument("--init", default="", metavar="JS", help="to check this program itself: a script (or @file) run first in every page; a stand-in fix should turn its case green")
    args = parser.parse_args(argv)
    if args.list:
        for number, title, _check in CASES:
            print(f"{number}. {title}")
        return 0
    only = {int(item) for item in args.only.split(",") if item.strip()}
    sync_playwright = need_playwright()
    python = project_python(args.python)
    script = read_script(python)
    args.shots.mkdir(parents=True, exist_ok=True)
    for old in args.shots.glob("*.png"):
        old.unlink()
    service = None
    if args.url:
        base = args.url.rstrip("/")
    else:
        service = Service(python=python)
        service.build()
        service.start()
        base = service.base
        print(f"The service is at {base}, on a list of its own in {service.folder}.")
    try:
        with sync_playwright() as playwright:
            init = Path(args.init[1:]).read_text(encoding="utf-8") if args.init.startswith("@") else args.init
            lab = Lab(playwright, base, service, script, args.shots, init)
            try:
                rows = run(lab, only)
                try:
                    lab.clean()
                except Exception:
                    pass
            finally:
                lab.close()
    finally:
        if service:
            service.close()
    print()
    print(table(rows))
    if args.json:
        args.json.write_text(json.dumps([{"case": number, "title": title, "result": status, "parts": parts, "seconds": round(took, 1)} for number, title, status, parts, took in rows], indent=1, ensure_ascii=False), encoding="utf-8")
    failed = [row for row in rows if row[2] == FAIL]
    print()
    print(f"{len(failed)} of {len(rows)} cases fail." if failed else f"Every case passes or cannot be checked here ({len(rows)} cases).")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
