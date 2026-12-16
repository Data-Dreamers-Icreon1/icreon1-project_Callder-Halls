"""What walk.py, hard.py and look.py share: the service on a list of its own, a browser that reaches nothing but this
computer, the eyes (seen.js: what a person can see) and the driver (how a person finds and presses things).

Run with an interpreter that has Playwright and its Chromium (here /usr/local/bin/python3, with the browsers in
PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers). The service itself runs with the project's interpreter: CALDER_PY, or
--python, or .venv/bin/python in the project (or in the main checkout of this git worktree). Nothing here is
collected by pytest: this folder holds no test_*.py.

THE DRIVER. Only the methods under "the driver" below find elements on the page, and they find them as a person does:
by role and visible name, or by visible words. This is everything they rely on. When a rebuilt page changes one of
these, change the driver here, in one place, and say so in the commit.
  - Sign in: a text box named "Passcode" and a button named "Sign in". When more than one person is offered, a list
    whose options begin with the person's name.
  - The menu: a link named as the page ("Today", "For the partners") inside a navigation landmark (any link with that
    exact name when there is no such landmark).
  - Every page has one main heading (h1, or role heading of level 1). A company's page has the company's name as its
    main heading (compared without case).
  - Today: the week's data package is shown in the words the script uses ("Week 1, November 16, 2026"), with a button
    named "Add the data package". When the package is added, a status message (role status) appears and the
    package's words leave the page. Look B: then a button named as the script's figure ("6 new records") opens a
    dialog (the drawer of what changed), closed by its "Close". Each company has a link named "Open <company>" that stands under the heading
    holding the script's word ("Act", "Verify"), before the next heading of that heading's level or higher.
  - A company's page: the actions are buttons named as the script names them ("Prepare the call", "Ask AI",
    "Write back what happened", and "Forecast", whose part is a region named by its heading "Forecast"); an open action is a button with aria-expanded="true". Prepare the call opens the
    call sheet as a drawer (role dialog, closed by its button "Close"), which is closed before Background and proof. Write back: one multi-line
    text box (a textarea) outside the person's own notes (the box "My notes" is an aside, with text boxes of its
    own), a button named "Save the note", and a status message once it is saved. Ask AI: a button
    named as the offered question; the number beside a sentence is a button named by that number.
    Background and proof: its words open it (a fold), and each part is a tab (role tab) named as the script or the
    task names it ("Marketing spend"), with a tab panel (role tabpanel).
  - For the partners: a count is a button named as the script names it ("Proposal · 3"). It opens a dialog (role
    dialog), closed by a button named "Close" in it, or by Escape.
  - Start again: its words open it (a fold), then buttons named "Take every added file off the list" and
    "Yes, take them all off". A status message says what went back.
  - Add new data: a file box reached through the words "Choose files", then a button named "Add to the list".
  - A problem the service sends is shown in an element with role alert.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
SEEN = (HERE / "seen.js").read_text(encoding="utf-8")
SIZES = {"1440x900": (1440, 900), "1280x720": (1280, 720)}
PLAY = "1440x900"  # the size the walk plays at; the other sizes are looked at after each step
TODAY = "2026-12-09"  # the date on the computer: a day in the week of the final
LONG = 300.0  # seconds: the longest a wait may take (a rebuild of the list on a busy machine)
SHORT = 30.0  # seconds: the longest an ordinary press may take to show its answer
# never handed to the service: a key, a token or a secret of any kind, whatever its name
SECRET = re.compile(r"(API_?KEY|_KEY$|TOKEN|SECRET|PASSWORD)", re.IGNORECASE)
LOCAL = {"127.0.0.1", "localhost"}
# Look B has two themes, the dark deck and its light twin, and every check runs in both: CALDER_THEME=light (or dark)
# before any of these checks gives its browser that theme, as a person's browser has it after pressing the switch in
# the header (web/src/theme.ts keeps the choice under calder.theme). With nothing set, the pages open in the theme of
# the settings (config/today.yaml, look > theme).
THEME = os.environ.get("CALDER_THEME", "").strip().lower()

BUILD = """
from calder_abm.generate_data import generate
from calder_abm.pipeline import run_pipeline
generate()
run_pipeline(messy=True, clean_twin=False, do_evaluate=False, write_partner=False, write_docs=False)
"""


OLDER = ("The pages in web/dist were built from older sources than web/src, so these checks would test the old pages. "
         "In the folder web run: npm run build (then run this again).")


class Stuck(Exception):
    """A press that a person could not make, or a page that did not answer in time. The words say which."""


def squash(text: str) -> str:
    """A line as the eyes compare it: without any space and in small letters (seen.js does the same)."""
    return re.sub(r"\s+", "", text).lower()


def exact(words: str) -> re.Pattern:
    """A name, whole, without case."""
    return re.compile(r"^\s*" + re.escape(words.strip()) + r"\s*$", re.IGNORECASE)


# ----------------------------------------------------------------------------- the service


def main_checkout() -> Path | None:
    """The main checkout of this git worktree (where the project's .venv usually is), or None."""
    try:
        common = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(common).parent if common else None


def project_python(given: str | None = None) -> str:
    """The interpreter that runs the service: --python, CALDER_PY, or the project's .venv."""
    if given or os.environ.get("CALDER_PY"):
        return given or os.environ["CALDER_PY"]
    for base in (PROJECT, main_checkout()):
        for name in ("bin/python", "Scripts/python.exe"):
            if base and (base / ".venv" / name).exists():
                return str(base / ".venv" / name)
    raise SystemExit("No interpreter for the service: give --python, or set CALDER_PY to the project's .venv/bin/python.")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def plain_get(url: str, timeout: float = 5.0) -> tuple[int, str]:
    """A GET to this computer, never through a proxy. (0, why) when nothing answers."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=timeout) as reply:
            return reply.status, reply.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, str(exc)


class Service:
    """The prototype's service on a free port, with a list of its own in a folder of its own (never the project's
    data/ or supplied/), the date on the computer fixed, saved AI answers only, and no key in its environment.
    sign_in: None for the presenting computer's sign-in screen (Daniel only), "all" for every person."""

    def __init__(self, python: str | None = None, port: int | None = None, folder: Path | None = None, sign_in: str | None = None, today: str = TODAY, keep: bool = False) -> None:
        self.python = project_python(python)
        self.port = port or free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.own_folder = folder is None
        self.folder = Path(folder) if folder else Path(tempfile.mkdtemp(prefix="calder-browser-"))
        self.data = self.folder / "data"
        self.log_path = self.folder / "service.log"
        self.sign_in, self.today, self.keep = sign_in, today, keep
        self.process: subprocess.Popen | None = None
        self.started = 0.0

    def env(self) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if not SECRET.search(key) and not key.startswith("CALDER_")}
        env |= {
            "CALDER_DATA_DIR": str(self.data),
            "CALDER_PARTNER_OUT": str(self.data / "Calder-Hollis-Partner-View.html"),
            "CALDER_TODAY": self.today,
            "CALDER_AI": "saved",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if self.sign_in:
            env["CALDER_SIGN_IN"] = self.sign_in
        return env

    def build(self) -> float:
        """The demonstration list, built as the presenting computer builds it (saved AI answers), nothing added."""
        started = time.monotonic()
        if self.data.exists():
            shutil.rmtree(self.data)
        self.data.mkdir(parents=True)
        done = subprocess.run([self.python, "-c", BUILD], cwd=PROJECT, env=self.env(), capture_output=True, text=True, timeout=LONG)
        if done.returncode:
            raise SystemExit(f"The list could not be built:\n{done.stdout[-2000:]}\n{done.stderr[-3000:]}")
        return time.monotonic() - started

    def start(self) -> float:
        started = time.monotonic()
        log = open(self.log_path, "a", encoding="utf-8")  # noqa: SIM115 (kept open for the process)
        self.process = subprocess.Popen([self.python, "-m", "server", "--port", str(self.port)], cwd=PROJECT, env=self.env(), stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        while time.monotonic() - started < LONG:
            if self.process.poll() is not None:
                raise SystemExit(f"The service stopped at once. Its window said:\n{self.log_path.read_text(encoding='utf-8')[-3000:]}")
            status, _ = plain_get(self.base + "/api/session", timeout=2)
            if status == 200:
                self.started = time.monotonic()
                said = self.log_path.read_text(encoding="utf-8")
                if "built from older sources" in said:  # server/site.py OLDER: web/dist is not what web/src says
                    self.close()  # nothing in its folder is worth keeping: the list was never used
                    raise SystemExit(OLDER)
                return self.started - started
            time.sleep(0.2)  # the process is starting; nothing in this program can be waited on instead
        raise SystemExit(f"The service did not answer within {LONG:.0f} s. See {self.log_path}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait(timeout=20)
        self.process = None

    def restart(self) -> float:
        """Stopped and started again on the same port, on the same list: everyone signed in is signed out."""
        self.stop()
        return self.start()

    def close(self) -> None:
        self.stop()
        if self.own_folder and not self.keep:
            shutil.rmtree(self.folder, ignore_errors=True)


# ----------------------------------------------------------------------------- the browser


def themed(context) -> None:
    """Give a browser context the theme of CALDER_THEME, as the header's switch leaves it. Call it on every new
    context, before its first page."""
    if THEME in ("dark", "light"):
        context.add_init_script("try { window.localStorage.setItem('calder.theme', '%s'); } catch (error) { /* a browser that keeps nothing */ }" % THEME)
    elif THEME:
        raise SystemExit(f"CALDER_THEME is {THEME!r}: it is dark or light, or not set.")


@dataclass
class Trouble:
    """What went wrong in the browser since it was last asked: console errors, errors in the page, requests that
    failed or were refused, and any request that tried to leave this computer."""

    console: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    outside: list[str] = field(default_factory=list)
    cancelled: list[str] = field(default_factory=list)

    def bad(self) -> list[str]:
        return [*self.errors, *self.console, *self.failed, *self.refused, *self.outside]


class Browser:
    """One Chromium with one context (one person's browser: one cookie jar, its tabs). Every request that is not for
    this computer is stopped and noted. init: a script to run in every page before its own (to break something)."""

    def __init__(self, playwright, base: str, size: str = PLAY, init: str | None = None, scale: float = 1, viewport: tuple[int, int] | None = None) -> None:
        self.base = base
        self.browser = playwright.chromium.launch()
        width, height = viewport or SIZES[size]
        self.context = self.browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale, accept_downloads=True)
        themed(self.context)
        if init:
            self.context.add_init_script(init)
        self.trouble = Trouble()
        self.flying: set = set()
        self.sent = 0  # requests the pages sent so far (fetch and documents)
        self.answers: list[tuple[str, str, int]] = []  # every answer: method, address, status (0: none came)
        self.context.route("**/*", self._route)
        self.context.on("request", self._sent)
        self.context.on("requestfinished", self._landed)
        self.context.on("requestfailed", self._failed)
        self.context.on("response", self._answered)
        self.page = self.new_tab()

    def new_tab(self):
        tab = self.context.new_page()
        tab.on("console", lambda message: self.trouble.console.append(f"console {message.type}: {message.text}") if message.type == "error" else None)
        tab.on("pageerror", lambda error: self.trouble.errors.append(f"error in the page: {error}"))
        tab.set_default_timeout(SHORT * 1000)
        return tab

    def _route(self, route) -> None:
        url = route.request.url
        host = urllib.parse.urlsplit(url).hostname if url.startswith("http") else None
        if host is None or host in LOCAL:
            route.continue_()
        else:
            self.trouble.outside.append(f"a request off this computer was stopped: {url}")
            route.abort()

    def _sent(self, request) -> None:
        if request.resource_type in ("fetch", "xhr", "document"):
            self.flying.add(request)
            self.sent += 1

    def _landed(self, request) -> None:
        self.flying.discard(request)

    def _failed(self, request) -> None:
        self.flying.discard(request)
        self.answers.append((request.method, self.short(request.url), 0))
        why = request.failure or ""
        said = f"{request.method} {self.short(request.url)} failed ({why})"
        if "ERR_ABORTED" in why:
            self.trouble.cancelled.append(said)
        elif not any(request.url in line for line in self.trouble.outside):
            self.trouble.failed.append(said)

    def _answered(self, response) -> None:
        self.answers.append((response.request.method, self.short(response.url), response.status))
        if response.status >= 400:
            self.trouble.refused.append(f"{response.request.method} {self.short(response.url)} answered {response.status}")

    def short(self, url: str) -> str:
        return url[len(self.base):] if url.startswith(self.base) else url

    def take(self) -> Trouble:
        """What went wrong since the last take."""
        taken, self.trouble = self.trouble, Trouble()
        return taken

    def close(self) -> None:
        try:
            self.context.close()
        finally:
            self.browser.close()



# ----------------------------------------------------------------------------- the eyes


def _wrap(call: str) -> str:
    return "(arg) => {\n" + SEEN + "\n;return (" + call + ");\n}"


SEEN_LINES = _wrap("seen({...arg, lines: (arg.lines || []).map(squash)})")
SEEN_FRAME = _wrap("frame(arg)")
SEEN_CONTROLS = _wrap("controls()")
SEEN_HEADING = _wrap("heading()")
MOVING = """() => document.getAnimations().filter((a) => a.playState === "running" && Number.isFinite(a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming().endTime : Infinity)).length + (document.fonts && document.fonts.status !== "loaded" ? 1 : 0)"""


@dataclass
class Sight:
    """Where one line stands on the page: seen (drawn, can be reached), on (on the screen as the page stands), and,
    when it is not seen, what hides it; present: the words are in the page at all."""

    seen: bool
    on: bool
    hiding: list[str]
    present: bool
    frame: str = ""


def _inside(box, reach) -> bool:
    return bool(box) and box[0] >= reach[0] - 1 and box[1] >= reach[1] - 1 and box[2] <= reach[2] + 1 and box[3] <= reach[3] + 1


def look(page, lines: list[str]) -> tuple[dict[str, Sight], str, str]:
    """Each line as a person sees it now, in the page and in each frame drawn in it (the call sheet); the drawn text of
    the page; and its main heading."""
    main = page.main_frame
    found = main.evaluate(SEEN_LINES, {"lines": lines})
    sights = {line: Sight(item["seen"], item["on"], [why for why in item.get("hiding") or [] if why], bool(item.get("present", item["seen"]))) for line, item in zip(lines, found["lines"])}
    text = found["text"]
    for child in main.child_frames:
        try:
            where = main.evaluate(SEEN_FRAME, child.frame_element())
            inner = child.evaluate(SEEN_LINES, {"lines": lines})
        except Exception as exc:  # a frame that is still loading or was just taken away
            text += f"\n(a frame could not be read: {type(exc).__name__})"
            continue
        text += "\n" + inner["text"]
        for line, item in zip(lines, inner["lines"]):
            if sights[line].seen or not (item["seen"] or item.get("present")):
                continue
            if item["seen"] and not where["hid"]:
                box = item.get("box")
                shifted = [box[0] + where["inside"][0], box[1] + where["inside"][1], box[2] + where["inside"][0], box[3] + where["inside"][1]] if box else None
                sights[line] = Sight(True, bool(item["on"]) and _inside(shifted, where["reach"]), [], True, child.url)
            else:
                hiding = [f"its frame is hidden: {where['hid']}"] if where["hid"] else [why for why in item.get("hiding") or [] if why]
                sights[line] = Sight(False, False, hiding, True, child.url)
    return sights, text, main.evaluate(SEEN_HEADING, None)


def controls(page) -> dict:
    """Everything a person can press or fill in on the page, and why each cannot be reached when it cannot."""
    return page.main_frame.evaluate(SEEN_CONTROLS, None)


# ----------------------------------------------------------------------------- a person in the browser, and the driver


class Person:
    """A person at the browser: what they do (the driver), how long each wait took, and what they see."""

    def __init__(self, browser: Browser, page=None) -> None:
        self.browser = browser
        self.page = page or browser.page
        self.base = browser.base
        self.waits: list[tuple[str, float]] = []

    # -- waiting, as a person does: until the page has stopped changing

    def settle(self, timeout: float = LONG) -> None:
        """Until no request is in flight, nothing moves and the fonts are in, for 0.3 s together."""
        end = time.monotonic() + timeout
        quiet = None
        while True:
            busy = bool(self.browser.flying)
            moving = 0
            if not busy:
                try:
                    moving = self.page.evaluate(MOVING)
                except Exception:  # the page is being replaced
                    moving = 1
            if not busy and not moving:
                quiet = quiet or time.monotonic()
                if time.monotonic() - quiet >= 0.3:
                    return
            else:
                quiet = None
            if time.monotonic() > end:
                raise Stuck(f"the page was still changing after {timeout:.0f} s")
            self.page.wait_for_timeout(50)  # lets the browser's events in; the loop ends on the condition above

    def until(self, what: str, check, timeout: float = LONG) -> float:
        """Wait until check() is true (polled), then until the page settles. A problem the page shows ends the wait."""
        started = time.monotonic()
        while not check():
            said = self.alert()
            if said:
                raise Stuck(f"{what}: the page said “{said}”")
            if time.monotonic() - started > timeout:
                raise Stuck(f"{what}: nothing happened within {timeout:.0f} s")
            self.page.wait_for_timeout(100)
        self.settle()
        took = time.monotonic() - started
        self.waits.append((what, took))
        return took

    def alert(self) -> str:
        """The words of a problem the page shows (role alert), or ""."""
        for item in self.page.get_by_role("alert").all():
            try:
                if item.is_visible() and item.inner_text().strip():
                    return " ".join(item.inner_text().split())
            except Exception:
                continue
        return ""

    def statuses(self) -> list[str]:
        """The words of every status message the page shows now (role status)."""
        said = []
        for item in self.page.get_by_role("status").all():
            try:
                if item.is_visible():
                    said.append(" ".join(item.inner_text().split()))
            except Exception:
                continue
        return said

    def new_status(self, before: list[str]) -> bool:
        """A status message is shown that was not there before the press."""
        return any(text and text not in before for text in self.statuses())

    def visible(self, locator) -> bool:
        try:
            return locator.first.is_visible()
        except Exception:
            return False

    def shows(self, words: str) -> bool:
        """The words are seen on the page now (the eyes, not the DOM)."""
        sights, _text, _heading = look(self.page, [words])
        return sights[words].seen

    def heading(self) -> str:
        return look(self.page, [])[2]

    def press(self, locator, what: str) -> None:
        try:
            locator.scroll_into_view_if_needed(timeout=SHORT * 1000)
            locator.click(timeout=SHORT * 1000)
        except Exception as exc:
            raise Stuck(f"{what}: could not press it ({type(exc).__name__}: {str(exc).splitlines()[0]})") from exc

    def one(self, locator, what: str):
        """The first of these that a person can see; Stuck when there is none."""
        try:
            locator.first.wait_for(state="visible", timeout=SHORT * 1000)
        except Exception as exc:
            raise Stuck(f"{what}: not on the page") from exc
        for item in locator.all():
            if item.is_visible():
                return item
        raise Stuck(f"{what}: not on the page")

    # -- the driver: the only code that finds things on the page

    def open_site(self) -> float:
        started = time.monotonic()
        self.page.goto(self.base + "/", wait_until="domcontentloaded")
        self.until("the first page", lambda: bool(self.heading()))
        return time.monotonic() - started

    def sign_in(self, person: str, passcode: str) -> float:
        """On the sign-in screen: choose the person when there is a choice, type the passcode, press Sign in."""
        if not self.visible(self.page.get_by_label("Passcode")):
            self.open_site()
        choice = self.page.get_by_role("combobox")
        if self.visible(choice):
            option = next((text for text in choice.first.locator("option").all_inner_texts() if text.strip().lower().startswith(person.lower())), None)
            if option is None:
                raise Stuck(f"sign in: {person} is not offered")
            choice.first.select_option(label=option)
        self.page.get_by_label("Passcode").fill(passcode)
        self.press(self.page.get_by_role("button", name=exact("Sign in")), "Sign in")
        took = self.until("signing in", lambda: not self.visible(self.page.get_by_label("Passcode")) and bool(self.heading()), timeout=SHORT)
        return took + self.existing_data()

    def existing_data(self) -> float:
        """After a sign-in an account leader is asked which data to work on (December 6, 2026): go on with the
        existing data, as every check here means to. Nothing to do when the page does not ask."""
        go_on = self.page.get_by_role("button", name=exact("Open the existing data"))
        if not self.visible(go_on):
            return 0.0
        asked = self.heading()
        self.press(go_on, "Open the existing data")
        return self.until("opening the existing data", lambda: bool(self.heading()) and self.heading() != asked, timeout=SHORT)

    def press_menu(self, name: str) -> None:
        """Press a page's name in the menu at the top (and do not wait)."""
        menu = self.page.get_by_role("navigation").get_by_role("link", name=exact(name))
        link = menu if self.visible(menu) else self.page.get_by_role("link", name=exact(name))
        self.press(self.one(link, f"the menu's {name}"), f"the menu's {name}")

    def go(self, name: str) -> float:
        """Press a page's name in the menu at the top; wait until the page is drawn."""
        self.press_menu(name)
        return self.until(f"opening {name}", lambda: bool(self.heading()))

    def add_week(self, words: str, button: str = "Add the data package") -> float:
        """Press Add the data package while the page offers the week by its words; wait until it is added."""
        if not self.shows(words):
            raise Stuck(f"add the data package: the page does not offer “{words}”")
        before = self.statuses()
        self.press(self.one(self.page.get_by_role("button", name=exact(button)), button), button)
        return self.until(f"adding {words}", lambda: not self.shows(words) and self.new_status(before))

    def company_link(self, under: str, name: str):
        """The link Open <name> that stands under the heading with the word `under` (the script's "Under 'Act'")."""
        # the word alone, as a person reads it: a count drawn right after it ("Verify4" in the text) still counts
        pattern = re.compile(r"(^|[^a-z])" + re.escape(under) + r"([^a-z]|$)", re.IGNORECASE)
        for link in self.page.get_by_role("link", name=exact(f"Open {name}")).all():
            if link.is_visible() and link.evaluate(UNDER, pattern.pattern):
                return link
        raise Stuck(f"no link “Open {name}” under the heading “{under}”")

    def open_company(self, under: str, name: str) -> float:
        link = self.company_link(under, name)
        self.press(link, f"Open {name}")
        return self.until(f"opening {name}", lambda: self.heading().lower() == name.lower())

    def action(self, name: str):
        return self.one(self.page.get_by_role("button", name=exact(name)), name)

    def is_open(self, name: str) -> bool:
        try:
            return self.action(name).get_attribute("aria-expanded") == "true"
        except Stuck:
            return False

    def open_action(self, name: str) -> float:
        """Press one of the company's actions and wait until it is open and its contents have come."""
        self.press(self.action(name), name)
        return self.until(f"opening {name}", lambda: self.is_open(name))

    def write_note(self, text: str) -> None:
        # not a text box of "My notes" (an aside at the side of the page: the person's own notes, which no rule reads)
        box = self.one(self.page.locator("textarea:not(aside textarea)"), "the box for the note")
        box.fill(text)

    def save_note(self, button: str = "Save the note") -> float:
        before = self.statuses()
        self.press(self.one(self.page.get_by_role("button", name=exact(button)), button), button)
        return self.until("saving the note", lambda: self.new_status(before))

    def ask(self, question: str) -> float:
        """Press the offered question; wait until the service has answered it and the page has drawn the answer."""
        mark = self.browser.sent
        self.press(self.one(self.page.get_by_role("button", name=exact(question)), f"the question “{question}”"), question)
        return self.until("the answer", lambda: self.browser.sent > mark and not self.browser.flying)

    def open_cite(self, number: str) -> float:
        cite = self.one(self.page.get_by_role("button", name=exact(number)), f"the number {number}")
        self.press(cite, f"the number {number}")
        return self.until(f"opening {number}", lambda: cite.get_attribute("aria-expanded") == "true")

    def open_fold(self, words: str) -> float:
        """Press the words of a folded part (a details summary, or a button that says them) to open it."""
        fold = self.page.get_by_text(exact(words))
        self.press(self.one(fold, words), words)
        return self.until(f"opening {words}", lambda: True)

    def open_proof_tab(self, name: str, fold: str = "Background and proof") -> float:
        # the call sheet is a drawer over the page (look B): a person closes it before reaching the page under it
        if self.visible(self.page.get_by_role("dialog")):
            self.close_box()
        tab = self.page.get_by_role("tab", name=exact(name))
        if not self.visible(tab):
            self.open_fold(fold)
        tab = self.one(self.page.get_by_role("tab", name=exact(name)), f"the tab {name}")
        self.press(tab, f"the tab {name}")
        return self.until(f"the tab {name}", lambda: tab.get_attribute("aria-selected") == "true" and self.visible(self.page.get_by_role("tabpanel")))

    def tabs(self) -> list[str]:
        """The names of the tabs on the page (Background and proof, when it is open)."""
        return [" ".join(name.split()) for name in self.page.get_by_role("tab").all_inner_texts() if name.strip()]

    def part_text(self, name: str) -> str:
        """The words of the part an action opened: a region (section) named by its heading, the action's name."""
        part = self.page.get_by_role("region", name=exact(name))
        return " ".join(part.first.inner_text().split()) if self.visible(part) else ""

    def tab_text(self) -> str:
        panel = self.page.get_by_role("tabpanel")
        return " ".join(panel.first.inner_text().split()) if self.visible(panel) else ""

    def open_count(self, name: str) -> float:
        self.press(self.one(self.page.get_by_role("button", name=exact(name)), name), name)
        return self.until(f"the box of {name}", lambda: self.visible(self.page.get_by_role("dialog")))

    def close_box(self) -> float:
        box = self.page.get_by_role("dialog")
        close = box.get_by_role("button", name=exact("Close"))
        if self.visible(close):
            self.press(close.first, "Close")
        else:
            self.page.keyboard.press("Escape")
        return self.until("closing the box", lambda: not self.visible(self.page.get_by_role("dialog")))

    def start_again(self, fold: str = "Start again", press: str = "Take every added file off the list", yes: str = "Yes, take them all off") -> float:
        """At the foot of Today: open Start again, take every added file off, say yes; wait for what went back."""
        self.open_fold(fold)
        self.press(self.one(self.page.get_by_role("button", name=exact(press)), press), press)
        before = self.statuses()
        self.press(self.one(self.page.get_by_role("button", name=exact(yes)), yes), yes)
        return self.until("starting again", lambda: self.new_status(before))

    def choose_files(self, paths: list[Path], words: str = "Choose files") -> float:
        """Choose files with the page's own file box, as a person picks them in the file window."""
        with self.page.expect_file_chooser(timeout=SHORT * 1000) as chooser:
            self.press(self.one(self.page.get_by_text(exact(words)), words), words)
        chooser.value.set_files([str(path) for path in paths])
        return self.until("reading the chosen files", lambda: self.visible(self.page.get_by_role("button", name=exact("Add to the list"))))

    def double_click(self, locator, gap_ms: int | None = None) -> None:
        """A double-click as a mouse sends it: a click, then a second click that the browser counts as the second of
        two (event.detail 2, then dblclick). gap_ms None: at once; else the gap of a hand's two clicks."""
        locator.scroll_into_view_if_needed()
        box = locator.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        mouse = self.page.mouse
        mouse.move(x, y)
        mouse.down(click_count=1)
        mouse.up(click_count=1)
        if gap_ms:
            self.page.wait_for_timeout(gap_ms)  # the gap between a hand's two clicks: the thing under test
        mouse.down(click_count=2)
        mouse.up(click_count=2)

    def press_twice_at_once(self, locator) -> None:
        """Two presses in the same instant, as a bouncing mouse button or a clicker can send them: the second comes
        before the page has drawn anything after the first, so only a real guard stops it."""
        locator.scroll_into_view_if_needed()
        locator.evaluate("(el) => { el.click(); el.click(); }")

    def key_on_body(self, key: str) -> None:
        """A key pressed while nothing on the page has the focus, as a slide clicker sends it."""
        self.page.evaluate("() => { if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); }")
        self.page.keyboard.press(key)

    def wait(self, check, timeout: float = SHORT) -> bool:
        """Until check() is true (then until the page settles): True; or False when the time is up. Never raises."""
        started = time.monotonic()
        while time.monotonic() - started < timeout:
            try:
                if check():
                    self.settle(timeout=SHORT)
                    return True
            except Exception:  # the page is being replaced, or a frame went away
                pass
            self.page.wait_for_timeout(100)
        return False

    def goto(self, path: str) -> None:
        """An address typed in the address bar."""
        self.page.goto(self.base + path, wait_until="domcontentloaded")
        self.settle()

    def back(self) -> None:
        self.page.go_back(wait_until="domcontentloaded")
        self.settle()

    def forward(self) -> None:
        self.page.go_forward(wait_until="domcontentloaded")
        self.settle()

    def reload(self) -> None:
        self.page.reload(wait_until="domcontentloaded")
        self.settle()

    def drawn(self) -> str:
        """Every text a person can see on the page (and in its frames), one piece a line."""
        return look(self.page, [])[1]

    def frame_texts(self) -> list[str]:
        """The text drawn inside each frame of the page (the call sheet)."""
        texts = []
        for child in self.page.main_frame.child_frames:
            try:
                texts.append(child.evaluate(SEEN_LINES, {"lines": []})["text"])
            except Exception as exc:
                texts.append(f"(the frame could not be read: {type(exc).__name__})")
        return texts

    def menu(self) -> list[str]:
        """The names of the pages in the menu at the top."""
        return [" ".join(name.split()) for name in self.page.get_by_role("navigation").get_by_role("link").all_inner_texts() if name.strip()]

    def first_count(self):
        """The first count on For the partners: a button named "<words> · <number>"."""
        return self.one(self.page.get_by_role("button", name=re.compile(r"^[^·]+ · \d+$")), "a count")

    def signed_out(self) -> bool:
        return self.visible(self.page.get_by_label("Passcode"))

    def sign_out(self) -> None:
        self.press(self.one(self.page.get_by_role("button", name=exact("Sign out")), "Sign out"), "Sign out")
        self.wait(self.signed_out)

    def try_passcode(self, passcode: str) -> None:
        """On the sign-in screen: type a passcode and press Sign in (it may be refused)."""
        self.page.get_by_label("Passcode").fill(passcode)
        self.press(self.page.get_by_role("button", name=exact("Sign in")), "Sign in")
        self.settle()

    def button(self, name: str):
        return self.one(self.page.get_by_role("button", name=exact(name)), name)

    def api(self, method: str, path: str, body=None) -> tuple[int, dict | str]:
        """The service, asked with this browser's own sign-in (for setting up a case, never for a step of the walk)."""
        call = getattr(self.page.request, method.lower())
        if method == "GET":
            reply = call(self.base + path)
        else:
            reply = call(self.base + path, headers={"X-Calder": "1", "Accept": "application/json", "Content-Type": "application/json"}, data=json.dumps(body if body is not None else {}))
        try:
            return reply.status, reply.json()
        except Exception:
            return reply.status, reply.text()


# Whether an element stands under a heading whose words match: the nearest such heading before it, with no heading of
# the same level or higher between them (reading order, as a person reads a page).
UNDER = """(el, pattern) => {
  const re = new RegExp(pattern, "i");
  const level = (h) => Number(h.getAttribute("aria-level")) || Number(h.tagName.slice(1)) || 2;
  const before = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6, [role="heading"]')].filter((h) => !h.contains(el) && h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING);
  for (let i = before.length - 1; i >= 0; i -= 1) {
    if (re.test(before[i].textContent || "")) return before.slice(i + 1).every((h) => level(h) > level(before[i]));
  }
  return false;
}"""


# ----------------------------------------------------------------------------- the script, read by the tests' own reading


READ_SCRIPT = """
import importlib.util, json, sys
from calder_abm.paths import PROJECT
spec = importlib.util.spec_from_file_location("demo_script", PROJECT / "tests" / "test_demo_script.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)
text = demo.SCRIPT.read_text(encoding="utf-8")
def part(start, end):
    return text.split(start, 1)[1].split(end, 1)[0]
print(json.dumps({
    "steps": demo._steps(),
    "more": demo._more_days(),
    "partners": demo._parts(part("## If they ask: is the money working?", "## After the demo")),
    "before": part("## Before class, once", "## The three weeks"),
    "after": part("## After the demo", "## If someone asks what is not real"),
    "failing": part("## If something fails", "## If they ask: can it read a note in other words?"),
    "words": demo.WORDS,
    "question": demo.QUESTION,
    "path": str(demo.SCRIPT),
}))
"""


def read_script(python: str) -> dict:
    """docs/demo-daniel.md as tests/test_demo_script.py reads it: its steps, each with Do, Say and the lines the page
    shows; the two more weeks; the partner question; and the parts before and after (run in the project's interpreter,
    so the reading is the tests' own)."""
    done = subprocess.run([python, "-c", READ_SCRIPT], cwd=PROJECT, capture_output=True, text=True, timeout=120, env={key: value for key, value in os.environ.items() if not SECRET.search(key)})
    if done.returncode:
        raise SystemExit(f"The script could not be read by tests/test_demo_script.py:\n{done.stderr[-3000:]}")
    found = json.loads(done.stdout.strip().splitlines()[-1])
    found["steps"] = {int(key): value for key, value in found["steps"].items()}
    return found


def with_style(css: str) -> str:
    """A script that adds these styles to every page before it is drawn, through the CSS object model, so the page's
    own Content-Security-Policy stays on. Used to break a page on purpose and show that the checks see it."""
    return "(() => { const sheet = new CSSStyleSheet(); sheet.replaceSync(" + json.dumps(css) + "); document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet]; })();"


def bold(text: str) -> list[str]:
    """The names the script sets in bold: what is pressed or shown."""
    return re.findall(r"\*\*(.+?)\*\*", text)


def chromium_path() -> None:
    """Point Playwright at the browsers on this machine when nothing else says where they are."""
    if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH") and Path("/opt/pw-browsers").is_dir():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/opt/pw-browsers"


def need_playwright():
    chromium_path()
    try:
        from playwright.sync_api import sync_playwright
    except ModuleNotFoundError:
        raise SystemExit(f"{sys.executable} has no Playwright. Run this with an interpreter that has it (python3 -m pip install playwright; python3 -m playwright install chromium).") from None
    return sync_playwright
