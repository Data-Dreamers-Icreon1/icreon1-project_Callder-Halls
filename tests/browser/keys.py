"""The pages with the keyboard only: the six steps of docs/demo-daniel.md, and what the accessibility test found.

    python3 tests/browser/keys.py [--url http://127.0.0.1:8760] [--only walk,a1] [--list] [--shots FOLDER] [--most 120]

Nothing here uses the mouse: every act is a key on the keyboard (Tab, Shift+Tab, Enter, Space, Escape, the arrows,
and the product's own keys: j, k, /, ?). Every press is counted. "Said" means the words were written into one of the
app's two live regions (#live-polite, #live-alert: ui/announce.ts), which is what a screen reader reads out; no real
screen reader runs here.

The cases:
  walk   the six demo steps, with the count of presses for each (the accessibility tester counted 213 on
         November 28, 2026); it fails when the count is over --most, when a press loses the focus to the page's
         body, or when a result is not said
  a1..   one case for each finding of reports5/test-t-a11y.md that was fixed (see --list)

Without --url it starts the service on a list of its own, as walk.py does. With --url the list at that address is
started again first (every added file is taken off): give it a copy with a private list, never the one to present
from. Each case prints pass or FAIL with what happened; exit 1 when one fails.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import LONG, PROJECT, Browser, Person, Service, Stuck, need_playwright, project_python, themed  # noqa: E402

DEFAULT_SHOTS = Path("/tmp/calder-shots/keys")
PERSON, PASSCODE = "Daniel Reyes", "daniel-2026"
NOTE = "Chased the risk partner. Conflict check cleared."
WEEKS = ["2026-11-16 Week 1.xlsx", "2026-11-23 Week 2.xlsx", "2026-11-30 Week 3.xlsx"]
COUNTED = 213  # the presses the accessibility tester needed for the six steps on November 28, 2026

# Every sentence written into the app's two live regions, in order (what a screen reader is given to read out).
HEARD = """
(() => {
  window.__heard = [];
  const start = () => {
    new MutationObserver(() => {
      for (const id of ["live-polite", "live-alert"]) {
        const region = document.getElementById(id);
        const text = region ? region.textContent.trim().replace(/\\s+/g, " ") : "";
        if (text && window.__heard[window.__heard.length - 1] !== id + ": " + text) window.__heard.push(id + ": " + text);
      }
    }).observe(document.documentElement, { subtree: true, childList: true, characterData: true });
  };
  if (document.documentElement) start(); else document.addEventListener("DOMContentLoaded", start);
})();
"""

# Where the focus is: its tag, its role, the name a person would call it by, and whether it can be seen.
FOCUS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return { body: true, name: "", tag: "body", text: "the page's body" };
  const labelled = (el.getAttribute("aria-labelledby") || "").split(" ").map((id) => document.getElementById(id)?.innerText || "").join(" ").trim();
  const name = (el.getAttribute("aria-label") || labelled || (el.labels && el.labels[0] && el.labels[0].innerText) || el.innerText || el.value || el.title || "").trim().replace(/\\s+/g, " ");
  const box = el.getBoundingClientRect();
  const style = getComputedStyle(el);
  return { body: false, name, tag: el.tagName.toLowerCase(), role: el.getAttribute("role") || "", id: el.id || "",
    off: el.disabled === true, seen: box.width > 0 && box.height > 0 && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth,
    // look B's lines draw their ring on the link's ::after, round the whole line (ui/LineRow.tsx, a stretched link)
    ring: (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || style.boxShadow !== "none" || ((after) => after.outlineStyle !== "none" && parseFloat(after.outlineWidth) > 0)(getComputedStyle(el, "::after")),
    text: el.tagName.toLowerCase() + " “" + name.slice(0, 70) + "”" };
}"""

# How many Tab stops lie between the focus and the first control with this name, forwards and backwards.
STOPS = """(name) => {
  const all = [...document.querySelectorAll('a[href], button, input, select, textarea, summary, iframe, [tabindex]')].filter((el) => {
    if (el.tabIndex < 0 || el.disabled || el.closest("[inert]")) return false;
    const style = getComputedStyle(el);
    return el.getClientRects().length > 0 && style.visibility !== "hidden";
  });
  const called = (el) => (el.getAttribute("aria-label") || el.innerText || "").trim().replace(/\\s+/g, " ");
  const now = all.indexOf(document.activeElement);
  const to = all.findIndex((el) => called(el) === name);
  if (to < 0) return null;
  if (now < 0) return { forward: true };
  return { forward: to > now ? to - now <= now + all.length - to + 3 : false };
}"""


CASES: list[tuple[str, str, object]] = []


def case(tag: str, title: str):
    def add(run):
        CASES.append((tag, title, run))
        return run

    return add


class Failed(Exception):
    """A case's check that did not hold. The words say what happened."""


def check(ok: bool, said: str) -> None:
    if not ok:
        raise Failed(said)


class Keys:
    """A person with a keyboard and no mouse. Every press is counted, and noted under the step it belongs to."""

    def __init__(self, browser: Browser, shots: Path) -> None:
        self.browser = browser
        self.person = Person(browser)
        self.page = browser.page
        # File choosers are handed to this check from the start. Asked for only an instant before a key press (as
        # expect_file_chooser does), the press can reach the page first, and the chooser then opens where nothing
        # sees it: a4 failed that way about half the time in the light theme, with the page's events the same
        # (November 30, 2026).
        self.page.on("filechooser", lambda chooser: None)
        self.shots = shots
        self.total = 0
        self.steps: list[tuple[str, int]] = []
        self.lost: list[str] = []

    # -- pressing

    def key(self, key: str, wait: int = 40) -> None:
        self.page.keyboard.press(key)
        self.total += 1
        self.page.wait_for_timeout(wait)  # the browser moves the focus; nothing else can be waited on

    def type(self, text: str) -> None:
        """Words the script dictates (a passcode, a note): typed, not counted as presses."""
        self.page.keyboard.type(text)

    def focus(self) -> dict:
        return self.page.evaluate(FOCUS)

    def tab_to(self, want: str | re.Pattern, most: int = 150, back: bool | None = None, tag: str | None = None) -> int:
        """Tab (or Shift+Tab, when that way is shorter) until the focus is on the control with this name."""
        # a person whose focus is already there presses nothing (Write back puts it in the note box when it opens,
        # December 1, 2026): Tab first would walk the whole page round to come back
        now = self.focus()
        if not now["body"]:
            fits = bool(want.search(now["name"])) if isinstance(want, re.Pattern) else now["name"] == want
            if fits and (tag is None or tag in (now["tag"], now["role"])):
                return 0
        if back is None:
            way = self.page.evaluate(STOPS, want) if isinstance(want, str) else None
            back = bool(way) and not way["forward"]
        for presses in range(1, most + 1):
            self.key("Shift+Tab" if back else "Tab")
            now = self.focus()
            if now["body"]:
                continue
            fits = bool(want.search(now["name"])) if isinstance(want, re.Pattern) else now["name"] == want
            if fits and (tag is None or tag in (now["tag"], now["role"])):
                check(now["seen"], f"the focus is on {now['text']}, which is not on the screen")
                return presses
        raise Failed(f"{most} presses of Tab did not reach “{want if isinstance(want, str) else want.pattern}”; the focus is on {self.focus()['text']}")

    def row_to(self, name: str, most: int = 40) -> int:
        """Press j (the next company in the list) until the focus is on this company's Open."""
        for presses in range(1, most + 1):
            self.key("j")
            if self.focus()["name"] == name:
                return presses
        raise Failed(f"{most} presses of j did not reach “{name}”; the focus is on {self.focus()['text']}")

    # -- what a screen reader was given, and where the focus went

    def heard(self) -> list[str]:
        """What was written into the live regions since this was last asked."""
        return self.page.evaluate("() => { const heard = window.__heard || []; window.__heard = []; return heard; }")

    def wait_heard(self, words: str | re.Pattern, what: str, timeout: float = LONG) -> str:
        got: list[str] = []

        def came() -> bool:
            got.extend(self.heard())
            return any((words.search(line) if isinstance(words, re.Pattern) else words in line) for line in got)

        try:
            self.person.until(what, came, timeout=timeout)
        except Stuck as exc:
            raise Failed(f"{what}: not said to a screen reader ({exc}); said instead: {got or 'nothing'}") from None
        return next(line for line in got if (words.search(line) if isinstance(words, re.Pattern) else words in line))

    def wait_text(self, words: str, what: str, timeout: float = LONG) -> None:
        try:
            self.person.until(what, lambda: words in " ".join(self.page.inner_text("body").split()), timeout=timeout)
        except Stuck as exc:
            raise Failed(str(exc)) from None

    def kept(self, what: str, on: str | re.Pattern | None = None) -> dict:
        """The focus is still on something (never the page's body), and on `on` when that is named."""
        now = self.focus()
        check(not now["body"], f"{what}: the focus dropped to the page's body")
        if on is not None:
            fits = bool(on.search(now["name"])) if isinstance(on, re.Pattern) else now["name"] == on
            check(fits, f"{what}: the focus is on {now['text']}, not on “{on if isinstance(on, str) else on.pattern}”")
        return now

    def step(self, name: str, since: int) -> int:
        self.steps.append((name, self.total - since))
        return self.total - since

    def shot(self, name: str) -> None:
        self.shots.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(self.shots / f"{name}.png"))

    # -- setting a case up (the service, asked with this browser's sign-in; never a step of the walk)

    def clean(self, weeks: int = 0) -> None:
        """The demonstration list, then this many weekly packages added."""
        status, reply = self.person.api("POST", "/api/monday/start-again")
        check(status == 200, f"could not start again before the case: {status} {reply}")
        for name in WEEKS[:weeks]:
            status, reply = self.person.api("POST", "/api/monday/package", {"name": name})
            check(status == 200, f"could not add {name} before the case: {status} {reply}")

    def open(self, path: str) -> None:
        self.page.goto(self.browser.base + path, wait_until="domcontentloaded")
        self.person.until(f"opening {path}", lambda: bool(self.person.heading()))
        self.heard()

    def sign_in(self) -> None:
        self.person.open_site()
        if self.person.visible(self.page.get_by_label("Passcode")):
            self.person.sign_in(PERSON, PASSCODE)

    def sign_out(self) -> None:
        self.person.api("DELETE", "/api/session")
        self.page.goto(self.browser.base + "/", wait_until="domcontentloaded")
        self.person.until("the sign-in screen", lambda: self.person.visible(self.page.get_by_label("Passcode")))


# ----------------------------------------------------------------------------- the six steps


@case("walk", "The six demo steps with the keyboard only, every press counted")
def walk(k: Keys, most: int) -> str:
    k.clean()
    k.sign_out()
    start = k.total

    # step 1: sign in, add Week 1
    at = k.total
    choice = k.page.get_by_role("combobox")
    if k.person.visible(choice):
        # a copy that offers every person (the presenting computer offers Daniel only, and the tester counted there):
        # the person is chosen for the walk, not counted
        choice.first.select_option(label=next(text for text in choice.first.locator("option").all_inner_texts() if text.strip().startswith(PERSON)))
        k.page.get_by_label("Passcode").focus()
    if k.focus()["name"] != "Passcode":
        k.tab_to("Passcode")
    k.type(PASSCODE)
    k.key("Enter")
    k.person.until("signing in", lambda: not k.person.visible(k.page.get_by_label("Passcode")) and bool(k.person.heading()))
    # which data? (December 6, 2026) The focus starts on the existing data's Open: one more Enter, counted
    k.person.until("the focus after signing in", lambda: bool(k.focus()["name"]) or not k.person.visible(k.page.locator("main.folders")), timeout=5)
    if k.focus()["name"] == "Open the existing data":
        asked = k.person.heading()
        k.key("Enter")
        k.person.until("opening the existing data", lambda: bool(k.person.heading()) and k.person.heading() != asked)
    k.heard()
    k.step("1 sign in", at)

    def add(week: int, step: str) -> None:
        at = k.total
        if k.focus()["name"] != "Add the data package":
            k.tab_to("Add the data package")
        k.key("Enter")
        k.wait_heard(f"{WEEKS[week - 1]} was added", f"adding Week {week}")
        k.kept(f"after adding Week {week}")
        k.step(step, at)

    def open_company(name: str, step: str) -> None:
        at = k.total
        k.row_to(f"Open {name}")
        k.key("Enter")
        k.person.until(f"opening {name}", lambda: k.person.heading().lower() == name.lower())
        k.step(step, at)

    def today(step: str) -> None:
        at = k.total
        k.tab_to("Today", tag="a")
        k.key("Enter")
        k.person.until("opening Today", lambda: "/today" in k.page.url and bool(k.person.heading()))
        k.step(step, at)

    add(1, "1 add Week 1")
    k.shot("walk-1-week-1")

    # step 2: open the quiet company, write back
    open_company("Hart & Voss Logistics", "2 open Hart & Voss Logistics")
    at = k.total
    k.tab_to("Write back what happened")
    k.key("Enter")
    k.person.until("opening Write back", lambda: k.person.is_open("Write back what happened"))
    k.tab_to(re.compile("What happened"), tag="textarea", back=False)
    k.type(NOTE)
    k.tab_to("Save the note", back=False)
    k.key("Enter")
    k.wait_heard("Your note was saved, and the list was built again.", "saving the note")
    k.kept("after saving the note")
    k.step("2 write back and save", at)
    k.shot("walk-2-note-saved")

    # step 3: Today, Week 2
    today("3 Today in the menu")
    add(2, "3 add Week 2")

    # step 4: South Line Bank, Ask AI, the question, the number 3
    open_company("South Line Bank", "4 open South Line Bank")
    at = k.total
    k.tab_to("Ask AI")
    k.key("Enter")
    k.person.until("opening Ask AI", lambda: k.person.is_open("Ask AI"))
    question = "What are we doing with South Line Bank?"
    k.tab_to(question, back=False)
    k.key("Enter")
    k.wait_heard(re.compile("South Line Bank"), "the answer")
    k.kept("after the answer")
    k.tab_to("3", back=False)
    k.key("Enter")
    check(k.page.evaluate("document.activeElement.getAttribute('aria-expanded')") == "true", "the number 3 did not open the record it rests on")
    k.step("4 Ask AI, the question, the number 3", at)
    k.shot("walk-4-answer")

    # step 5: Today, Week 3
    today("5 Today in the menu")
    add(3, "5 add Week 3")

    # step 6: ABC Corp, Prepare the call
    open_company("ABC Corp", "6 open ABC Corp")
    at = k.total
    k.tab_to("Prepare the call")
    k.key("Enter")
    k.person.until("opening Prepare the call", lambda: k.person.is_open("Prepare the call"))
    k.tab_to(re.compile("Download the call sheet"), back=False)
    k.step("6 Prepare the call, to Download the call sheet", at)
    k.shot("walk-6-call-sheet")

    count = k.total - start
    lines = "; ".join(f"{name}: {presses}" for name, presses in k.steps)
    check(count <= most, f"{count} presses, over the {most} allowed ({lines})")
    return f"{count} presses for the six steps (the tester counted {COUNTED}). {lines}"


# ----------------------------------------------------------------------------- the findings, one case each


@case("a1", "Start again: the question takes the focus and is said; Keep them gives the focus back")
def a1(k: Keys, most: int) -> str:
    k.clean(weeks=1)
    k.open("/today")
    k.tab_to("Start again", back=True)
    k.key("Enter")
    k.tab_to("Take every added file off the list", back=False, most=3)
    k.key("Enter", wait=300)
    k.kept("after Take every added file off the list", on="Yes, take them all off")
    check(k.page.evaluate("Boolean(document.activeElement.closest('[role=alertdialog]'))"), "the focus is not inside the question")
    said = k.heard()
    check(any("live-" in line for line in said), f"the question was not said to a screen reader (said: {said or 'nothing'})")
    k.shot("a1-question")
    k.key("Tab")
    k.kept("Tab from Yes", on="Keep them")
    k.key("Enter", wait=300)
    k.kept("after Keep them", on="Take every added file off the list")
    k.key("Enter", wait=300)
    k.kept("asking again", on="Yes, take them all off")
    k.key("Enter")
    k.wait_text("What went back", "starting again")
    k.kept("after Yes, take them all off", on="What went back")
    return "1 press from the button to Yes; the question is said; Keep them gives the focus back; after Yes the focus is on What went back"


@case("a2", "j and k move from company to company on Today and on Pipeline")
def a2(k: Keys, most: int) -> str:
    k.clean()
    said = []
    for path in ("/today", "/pipeline"):
        k.open(path)
        seen = []
        for _ in range(3):
            k.key("j")
            seen.append(k.focus())
        names = [now["name"] for now in seen]
        check(all(name.startswith("Open ") for name in names) and len(set(names)) == 3, f"{path}: three presses of j put the focus on {[now['text'] for now in seen]}")
        check(all(now["seen"] and now["ring"] for now in seen), f"{path}: a company's Open took the focus out of sight or with no ring")
        k.key("k")
        check(k.focus()["name"] == names[1], f"{path}: k did not go back to “{names[1]}” (the focus is on {k.focus()['text']})")
        k.key("Enter")
        company = names[1][len("Open "):]
        k.person.until(f"opening {company}", lambda: k.person.heading().lower() == company.lower())
        said.append(f"{path}: j, j, j, k, Enter opens {company}")
    return "; ".join(said)


@case("a3", "The single keys can be switched on again: ? always opens the keys card, and the frame has a button for it")
def a3(k: Keys, most: int) -> str:
    k.clean()
    k.open("/today")
    card = k.page.locator("dialog[open]")
    try:
        k.key("?", wait=300)
        check(card.count() == 1, "? did not open the keys card")
        k.tab_to(re.compile("^Single keys"), most=6, back=False)
        switch = k.focus()["name"]
        check("?" not in switch, f"the switch still says it turns ? off: “{switch}”")
        k.key("Space", wait=200)
        k.key("Escape", wait=300)
        check(card.count() == 0, "Escape did not close the keys card")
        k.key("j")
        check(not k.focus()["name"].startswith("Open "), "j still moves with the single keys switched off")
        k.key("/", wait=300)
        check(card.count() == 0, "/ still opens Find a company with the single keys switched off")
        k.key("?", wait=300)
        check(card.count() == 1, "with the single keys off, ? no longer opens the keys card: they cannot be switched on again")
        k.tab_to(re.compile("^Single keys"), most=6, back=False)
        k.key("Space", wait=200)
        k.key("Escape", wait=300)
        k.key("j")
        check(k.focus()["name"].startswith("Open "), "j does not move after the single keys were switched on again")
        # the button in the frame, for a person who cannot press ?
        k.tab_to("Keys", back=True, tag="button")
        k.key("Enter", wait=300)
        check(card.count() == 1, "the frame's Keys button did not open the keys card")
        k.shot("a3-keys-card")
        k.key("Escape", wait=300)
        k.kept("after closing the keys card", on="Keys")
    finally:
        k.page.evaluate("() => window.localStorage.removeItem('calder.keys')")
    return "off, then ? opens the card and the switch turns them on again; the frame's Keys button opens it too and gets the focus back"


@case("a4", "The main presses keep the focus and their results are said: package, Earlier, Save and Delete a note, Ask, Choose files, Cancel")
def a4(k: Keys, most: int) -> str:
    k.clean()
    k.open("/today")
    done = []
    # the week's data package: the focus stays on the button while the list is built and after
    k.tab_to("Add the data package")
    k.key("Enter", wait=500)
    k.kept("0.5 s after Enter on Add the data package")
    k.wait_heard(f"{WEEKS[0]} was added", "adding Week 1")
    k.kept("after Week 1 was added", on="Add the data package")
    done.append("package")
    # Earlier, in the review dates: the button leaves the line, a date takes the focus
    if k.page.get_by_role("button", name="Earlier").count():
        k.tab_to("Earlier", back=False)
        k.key("Enter", wait=300)
        now = k.kept("after Enter on Earlier")
        check(k.page.evaluate("Boolean(document.activeElement.closest('nav'))"), f"after Earlier the focus is on {now['text']}, not on a review date")
        done.append("Earlier")
    # a note: Save keeps the focus while the list is built; then the result's heading has it
    k.open("/today")
    k.row_to("Open Hart & Voss Logistics")
    k.key("Enter")
    k.person.until("opening Hart & Voss Logistics", lambda: k.person.heading().lower() == "hart & voss logistics")
    k.tab_to("Write back what happened")
    k.key("Enter")
    k.person.until("opening Write back", lambda: k.person.is_open("Write back what happened"))
    k.tab_to("Save the note", back=False)
    k.key("Enter", wait=300)
    check(not k.heard() and not k.page.get_by_text("Your note was saved").count(), "Save the note saved an empty note")
    k.tab_to(re.compile("What happened"), tag="textarea", back=True)
    k.type(NOTE)
    k.tab_to("Save the note", back=False)
    k.key("Enter", wait=500)
    k.kept("0.5 s after Enter on Save the note")
    k.wait_heard("Your note was saved, and the list was built again.", "saving the note")
    k.kept("after the note was saved", on="Your note was saved, and the list was built again.")
    k.tab_to(k.page.locator(".note-line button").first.inner_text().strip(), back=False)
    k.key("Enter", wait=500)
    k.kept("0.5 s after Enter on Delete")
    k.wait_heard("Your note was deleted", "deleting the note")
    k.person.settle()
    k.page.wait_for_timeout(400)
    k.kept("after the note was deleted")
    done.append("Save and Delete a note")
    # Ask AI: the offered question becomes its answer, which takes the focus and is said
    k.tab_to("Ask AI", back=True)
    k.key("Enter")
    k.person.until("opening Ask AI", lambda: k.person.is_open("Ask AI"))
    question = k.page.locator(".offered button").first.inner_text().strip()
    k.heard()
    k.tab_to(question, back=False)
    k.key("Enter", wait=300)
    k.wait_heard(question, "the answer")
    k.kept("after the answer", on=re.compile(re.escape(question)))
    check(k.focus()["tag"] == "p", "after the answer the focus is not on the answer")
    done.append("Ask")
    # a file of one's own: the screening takes the focus and is said; Cancel gives it back to Choose files
    k.open("/today")
    k.tab_to("Choose files")
    with k.page.expect_file_chooser(timeout=30_000) as chooser:
        k.key("Enter")
    chooser.value.set_files([str(path) for path in sorted((PROJECT / "Data packages" / "Other formats").glob("*.csv"))])
    k.wait_heard("What the tool can read", "reading the chosen files")
    k.kept("after the files were read", on="What the tool can read")
    k.key("Tab")
    first = k.focus()
    check(first["name"] != "Add the data package" and k.page.evaluate("Boolean(document.activeElement.closest('.screen'))"), f"the first Tab after the screening is on {first['text']}, outside it")
    if first["name"] != "Cancel":
        k.tab_to("Cancel", back=False, most=12)
    k.shot("a4-screening")
    k.key("Enter", wait=300)
    k.kept("after Cancel", on="Choose files")
    done.append("Choose files and Cancel")
    return "the focus is kept and the result said for: " + ", ".join(done)


@case("a5", "Today: Skip to the list is drawn on the first Tab; the cubes of the week are one Tab stop, the arrows walk them")
def a5(k: Keys, most: int) -> str:
    k.clean()
    k.open("/today")
    k.page.evaluate("() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); }")
    k.key("Tab")
    first = k.kept("the first Tab on Today", on="Skip to the list")
    check(first["seen"], "Skip to the list has the focus but is not drawn")
    k.shot("a5-skip-link")
    k.key("Enter", wait=200)
    check(k.page.evaluate("document.activeElement.id") == "band-first", f"Enter on Skip to the list put the focus on {k.focus()['text']}, not on the list")
    check("#" not in k.page.url, f"the skip link left a # in the address: {k.page.url}")
    k.key("Tab")
    check(k.page.evaluate("Boolean(document.activeElement.closest('#band-first'))"), f"the first Tab after the skip is on {k.focus()['text']}, outside the list")
    # look B (November 30, 2026): the picture of the week is the 30 cubes, each a link to its company
    stops = k.page.evaluate("() => [...document.querySelectorAll('.cubes [data-cube]')].filter((el) => el.tabIndex >= 0).length")
    marks = k.page.evaluate("() => document.querySelectorAll('.cubes [data-cube]').length")
    check(stops == 1, f"the cubes of the week have {stops} Tab stops for their {marks} cubes, not 1")
    date = k.page.locator(".date-step-date").first.inner_text()
    k.open("/today")
    k.tab_to(re.compile(r"^ABC Corp\b"), most=30, back=False)
    check(k.page.evaluate("Boolean(document.activeElement.closest('.cubes'))"), f"the first “ABC Corp” on the way is {k.focus()['text']}, not its cube")
    seen = [k.focus()["name"]]
    for key in ("ArrowRight", "ArrowRight", "ArrowLeft", "End", "Home"):
        k.key(key)
        now = k.kept(f"{key} in the cubes of the week")
        check(k.page.evaluate("Boolean(document.activeElement.closest('.cubes'))"), f"{key} took the focus out of the cubes, to {now['text']}")
        seen.append(now["name"])
    check(len({seen[0], seen[1], seen[2]}) == 3 and seen[3] == seen[1] and seen[5] == seen[0] and seen[4] not in seen[:3], f"the arrows did not walk the cubes: {seen}")
    check(k.page.locator(".date-step-date").first.inner_text() == date, "an arrow changed the review date")
    k.key("Tab")
    check(not k.page.evaluate("Boolean(document.activeElement.closest('[data-cube]'))"), "Tab from a cube stayed on the cubes of the week")
    k.open("/today")
    k.page.evaluate("() => { document.activeElement && document.activeElement.blur(); }")
    all_stops, first_stop = 0, None
    for _ in range(200):  # counted as the tester did: Tab from the top until the focus leaves the page or comes round
        k.key("Tab", wait=10)
        now = k.focus()
        if now["body"] or now["text"] == first_stop:
            break
        first_stop = first_stop or now["text"]
        all_stops += 1
    check(all_stops <= 60, f"Today has {all_stops} Tab stops (81 before; 30 of them were the marks)")
    return f"Skip to the list is the first Tab and puts the focus on the list; {marks} cubes are 1 Tab stop, walked with the arrows, Home and End; Today has {all_stops} Tab stops (81 before)"


@case("a10", "Today at 390x844: every Tab stop is on the screen; no cube is a target under 24 px; the drawer of what changed opens with the focus on Close and Escape gives it back")
def a10(k: Keys, most: int) -> str:
    k.clean(weeks=1)
    size = k.page.viewport_size
    try:
        k.page.set_viewport_size({"width": 390, "height": 844})
        k.open("/today")
        # look B: on a phone the cubes are a picture only (each company is a line further down); a cube that is a
        # link must be 24 px for a finger
        small = k.page.evaluate("() => [...document.querySelectorAll('a.cube, button.cube, .cubes a[data-cube]')].map((el) => el.getBoundingClientRect()).filter((box) => box.width < 24 || box.height < 24).length")
        check(small == 0, f"{small} cubes of the week are targets under 24 px for a finger")
        k.page.evaluate("() => { document.activeElement && document.activeElement.blur(); }")
        names, hidden = [], []
        for _ in range(120):
            k.key("Tab")
            now = k.focus()
            if now["body"] or (names and now["text"] == names[0]):
                break
            names.append(now["text"])
            if not now["seen"]:
                hidden.append(now["text"])
        check(not hidden, f"{len(hidden)} Tab stops are off the screen: {hidden[:6]}")
        k.open("/today")
        k.tab_to(re.compile(r"new records$"), most=40, back=False)
        opener = k.focus()["name"]
        k.key("Enter", wait=600)
        now = k.kept("after opening the drawer of what changed", on="Close")
        check(now["seen"], "the drawer's Close has the focus but is off the screen")
        check(k.page.evaluate("() => { const box = document.querySelector('[role=dialog]').getBoundingClientRect(); return box.left <= 1 && box.right >= window.innerWidth - 1; }"), "on a phone the drawer does not take the whole width of the window")
        k.shot("a10-drawer-open-390")
        k.key("Escape", wait=500)
        k.kept("after Escape on the drawer", on=opener)
        check(not k.page.locator("[role=dialog]").count(), "Escape did not close the drawer")
    finally:
        k.page.set_viewport_size(size)
    return f"{len(names)} Tab stops, each on the screen; no cube is a small target; the drawer opens with the focus on Close and Escape gives it back to “{opener}”"


@case("a13", "Today after Week 1: in the drawer of what changed, a record is one button that opens its row of the file; no control in a fold's own line; axe finds nothing serious (contrast included)")
def a13(k: Keys, most: int) -> str:
    import a11y

    k.clean(weeks=1)
    k.open("/today")
    inside = k.page.evaluate("() => document.querySelectorAll('summary button, summary a, summary input').length")
    check(inside == 0, f"{inside} controls stand inside a fold's own line (one control inside another)")
    k.tab_to(re.compile(r"new records$"), most=40, back=False)
    k.key("Enter", wait=600)
    k.kept("after opening the drawer of what changed", on="Close")
    sentence = k.page.locator(".today-record-line").first.inner_text().strip()
    k.tab_to(re.compile("^" + re.escape(" ".join(sentence.split()[:3]))), tag="button", most=40, back=False)
    check(k.page.evaluate("document.activeElement.getAttribute('aria-expanded')") == "false", "the record's fold does not say it is closed")
    k.key("Enter", wait=200)
    now = k.kept("after Enter on a record's fold")
    check(k.page.evaluate("document.activeElement.getAttribute('aria-expanded')") == "true" and k.page.locator(".today-record-row .today-fields").count() == 1, "Enter did not open the record's row of the file")
    k.shot("a13-record-open")
    k.key("Escape", wait=400)
    if not a11y.AXE.is_file():
        return f"the record “{now['name'][:40]}…” opens with Enter; axe-core is not on this computer, so the pages were not checked with it"
    source, bad = a11y.AXE.read_text(encoding="utf-8"), []
    for path in ("/today", "/today|drawer", "/partners", "/pipeline"):
        k.open(path.split("|")[0])
        if path.endswith("|drawer"):
            k.page.get_by_role("button", name=re.compile(r"new records$")).first.click()
            k.page.wait_for_selector("[role=dialog]")
        a11y.settle(k.page)
        for found in a11y.axe_on(k.page, source):
            if found["impact"] in a11y.SERIOUS:
                bad.append(f"{path}: {found['id']} ({len(found['nodes'])}: {found['nodes'][0]['target'] if found['nodes'] else ''})")
    check(not bad, "axe, serious or critical: " + "; ".join(bad))
    return f"the record “{now['name'][:40]}…” opens its row with Enter; axe finds nothing serious on Today (and its drawer), For the partners and Pipeline"


@case("a15", "The channel's word is drawn beside its drawing while the keyboard is on the line, and on a touch screen")
def a15(k: Keys, most: int) -> str:
    k.clean()
    k.open("/today")
    word = """() => { const el = document.querySelector('.today-lanes .line .channel-wordless > .unseen'); const box = el.getBoundingClientRect(); return { text: el.innerText.trim(), drawn: box.width > 8 && box.height > 8 }; }"""
    before = k.page.evaluate(word)
    check(not before["drawn"], "the channel's word is drawn with no focus on the line (the look for a mouse changed)")
    k.key("j")
    after = k.page.evaluate(word)
    check(after["drawn"] and after["text"], f"with the keyboard on the first line, the channel's word “{after['text']}” is still hidden")
    k.shot("a15-word-on-focus")
    touch = k.browser.browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, storage_state=k.page.context.storage_state())
    themed(touch)
    try:
        page = touch.new_page()
        page.goto(k.browser.base + "/today", wait_until="domcontentloaded")
        page.wait_for_selector(".today-lanes .line .channel-wordless")
        finger = page.evaluate(word)
        page.screenshot(path=str(k.shots / "a15-touch-390.png"))
        check(finger["drawn"], "on a touch screen the channel's word is hidden (a finger cannot point at the drawing)")
    finally:
        touch.close()
    return f"“{after['text']}” is drawn beside its drawing while the keyboard is on the line, and always on a touch screen; with a mouse the page is as it was"


@case("t7", "For the partners at 390x844: a table that scrolls sideways is a named Tab stop the arrows can scroll; at 1280 it is no stop")
def t7(k: Keys, most: int) -> str:
    k.clean()
    size = k.page.viewport_size
    wide = """() => [...document.querySelectorAll('.partners .table-scroll')].filter((el) => el.scrollWidth > el.clientWidth + 1)"""
    try:
        k.open("/partners")
        stops = k.page.evaluate("() => [...document.querySelectorAll('.table-scroll')].filter((el) => el.tabIndex >= 0 && el.scrollWidth <= el.clientWidth + 1).length")
        check(stops == 0, f"at {size['width']} px {stops} tables that do not scroll are Tab stops")
        k.page.set_viewport_size({"width": 390, "height": 844})
        k.open("/partners")
        k.page.wait_for_timeout(300)
        found = k.page.evaluate(wide + ".map((el) => ({ stop: el.tabIndex >= 0, name: el.getAttribute('aria-label') || '', role: el.getAttribute('role') || '' }))")
        check(found, "no table scrolls sideways at 390 px: nothing to check")
        check(all(item["stop"] and item["name"] and item["role"] == "region" for item in found), f"a table that scrolls sideways cannot be reached with the keyboard, or has no name: {found}")
        k.tab_to(found[0]["name"], tag="region", most=80, back=False)
        k.key("ArrowRight", wait=300)
        k.key("ArrowRight", wait=300)
        check(k.page.evaluate("document.activeElement.scrollLeft") > 0, "the arrows do not scroll the table")
        k.shot("t7-partners-390")
    finally:
        k.page.set_viewport_size(size)
    return f"“{found[0]['name']}” takes the focus at 390 px and the arrows scroll it; at {size['width']} px it is no Tab stop"


@case("small", "Small ones: a company's title names it; Back to Today and a citation are 24 px; Write back fits 320 px; Find is a magnifying glass on a phone")
def small(k: Keys, most: int) -> str:
    k.clean(weeks=3)  # ABC Corp has a saved answer as of November 30
    size = k.page.viewport_size
    said = []
    try:
        k.open("/account/ACC-001")
        k.page.wait_for_timeout(300)
        name, title = k.person.heading(), k.page.title()
        check(title.lower().startswith(name.lower() + " · "), f"the window's title on {name}'s page is “{title}”")
        said.append(f"the title is “{title}”")
        back = k.page.locator("a.back-link").first.bounding_box()
        check(back and back["height"] >= 24, f"Back to Today is {back and round(back['height'])} px high, under 24")
        k.tab_to("Ask AI")
        k.key("Enter")
        k.person.until("opening Ask AI", lambda: k.person.is_open("Ask AI"))
        k.tab_to(k.page.locator(".offered button").first.inner_text().strip(), back=False)
        k.key("Enter", wait=300)
        k.person.until("the answer", lambda: k.page.locator(".answer .cite").count() > 0)
        boxes = [cite.bounding_box() for cite in k.page.locator(".answer .cite").all()]
        check(all(box["width"] >= 24 and box["height"] >= 24 for box in boxes), f"a citation's number is under 24 px: {[(round(box['width']), round(box['height'])) for box in boxes][:4]}")
        said.append(f"Back to Today is {round(back['height'])} px high and the {len(boxes)} citation numbers are 24 px")
        k.page.set_viewport_size({"width": 320, "height": 640})
        k.open("/account/ACC-001")
        k.tab_to("Write back what happened")
        k.key("Enter")
        k.person.until("opening Write back", lambda: k.person.is_open("Write back what happened"))
        over = k.page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check(over <= 0, f"with Write back open at 320 px the page is {over} px wider than the window")
        k.shot("small-write-back-320")
        said.append("Write back fits a 320 px window")
        k.page.set_viewport_size({"width": 390, "height": 844})
        k.open("/today")
        find = k.page.evaluate("() => { const b = document.querySelector('.find-open'); const seen = (el) => Boolean(el) && el.getClientRects().length > 0; return { glass: seen(b.querySelector('svg')), key: seen(b.querySelector('kbd')), w: b.getBoundingClientRect().width, h: b.getBoundingClientRect().height }; }")
        check(find["glass"] and not find["key"] and find["w"] >= 24 and find["h"] >= 24, f"Find a company on a phone: {find}")
        said.append("Find a company is a magnifying glass at 390 px")
    finally:
        k.page.set_viewport_size(size)
    return "; ".join(said)


def run(lab: Keys, only: set[str], most: int) -> list[tuple[str, str, bool, str]]:
    rows = []
    for tag, title, check_case in CASES:
        if only and tag not in only:
            continue
        try:
            lab.sign_in()  # a case may leave the person signed out
            said, ok = check_case(lab, most), True
        except (Failed, Stuck) as exc:
            said, ok = str(exc), False
            try:
                lab.shot(f"{tag}-failed")
            except Exception:
                pass
        except Exception as exc:  # the browser or the page broke: said, and the other cases go on
            said, ok = f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}", False
        rows.append((tag, title, ok, said))
        print(f"{'pass' if ok else 'FAIL'}  {tag}: {title}\n      {said}", flush=True)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", help="a running copy with a private list (default: start one of its own)")
    parser.add_argument("--only", default="", help="the cases to run, e.g. walk,a1")
    parser.add_argument("--list", action="store_true", help="list the cases and stop")
    parser.add_argument("--shots", type=Path, default=DEFAULT_SHOTS)
    parser.add_argument("--most", type=int, default=120, help="the most presses the six steps may cost (default 120)")
    parser.add_argument("--size", default="1280x720")
    parser.add_argument("--python", help="the project's interpreter, which runs the service")
    args = parser.parse_args(argv)
    if args.list:
        for tag, title, _run in CASES:
            print(f"{tag}: {title}")
        return 0
    only = {item.strip() for item in args.only.split(",") if item.strip()}
    sync_playwright = need_playwright()
    service = None
    if args.url:
        base = args.url.rstrip("/")
    else:
        service = Service(python=project_python(args.python))
        service.build()
        service.start()
        base = service.base
        print(f"The service is at {base}, on a list of its own in {service.folder}.")
    width, height = (int(n) for n in args.size.split("x"))
    try:
        with sync_playwright() as playwright:
            browser = Browser(playwright, base, init=HEARD, viewport=(width, height))
            try:
                lab = Keys(browser, args.shots)
                lab.sign_in()
                rows = run(lab, only, args.most)
                try:
                    lab.sign_in()
                    lab.clean()
                except Exception:
                    pass
            finally:
                browser.close()
    finally:
        if service:
            service.close()
    failed = [row for row in rows if not row[2]]
    print(f"\n{len(failed)} of {len(rows)} cases fail." if failed else f"\nEvery case passes ({len(rows)}).")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
