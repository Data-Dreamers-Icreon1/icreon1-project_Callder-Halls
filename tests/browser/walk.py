"""Daniel's week in a real browser: docs/demo-daniel.md played as a presenter plays it, pressing the real buttons.

    python3 tests/browser/walk.py [--url http://127.0.0.1:8760] [--shots FOLDER] [--python .venv/bin/python]

Without --url it builds a list of its own in a temporary folder and starts the service on a free port, as the
presenting computer does (the date on the computer December 9, 2026; saved AI answers; no key; the sign-in screen
offers Daniel only). With --url it plays against a running service; when that list already has added files, it first
starts again, as the script's "Before class" says.

The steps, the names of what is pressed, the note that is typed and every quoted line come from the document itself,
read by tests/test_demo_script.py's own reading. At each step it asserts that (a) every quoted line is visible: drawn
text of a displayed element, not display:none, not in a closed fold, not zero-sized, not aria-hidden, not cut away,
not behind an open box, compared without case and without spaces (tests/browser/seen.js); at 1440x900, where it is
played, and at 1280x720; (b) no console error, no error in the page, no failed or refused request, nothing fetched
from off this computer; (c) the page is not blank (it has a main heading). It reports (d) each wait's time, and, as
information only, whether each line is on the first screen (the window at the top of the page) at each size.
A picture of every moment at both sizes goes to --shots. It prints a table and exits 0 only when every line a person
must see was seen and nothing went wrong.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import PLAY, SIZES, Browser, Person, Service, Stuck, bold, look, need_playwright, project_python, read_script, with_style  # noqa: E402

DEFAULT_SHOTS = Path("/tmp/calder-shots/walk")


@dataclass
class Step:
    name: str
    lines: list[str]
    play: object  # (person, take) -> None; take(label) records a moment of the step
    checks: list[str] = field(default_factory=list)  # things that went wrong that are not a line (an empty tab)


@dataclass
class Seen:
    """A line over the moments of its step: seen at a size in at least one moment, where it hid when it was not,
    and whether it was on the first screen at each size in the first moment it was seen."""

    line: str
    seen: dict = field(default_factory=dict)  # size -> bool
    on: dict = field(default_factory=dict)  # size -> bool
    hiding: dict = field(default_factory=dict)  # size -> list of reasons
    present: bool = False
    frame: str = ""


def one(pattern: str, text: str, what: str) -> tuple[str, ...]:
    found = re.search(pattern, text)
    if not found:
        raise SystemExit(f"The script's step does not say {what} the way this walk reads it ({pattern!r} in “{text}”). Change walk.py with the script.")
    return found.groups()


def plan(script: dict) -> list[Step]:
    """The steps of the walk, every name and line from the script."""
    steps = script["steps"]
    whole = Path(script["path"]).read_text(encoding="utf-8")

    def open_from(do: str) -> tuple[str, str]:
        return one(r'Under "(.+?)", press \*\*Open\*\* beside (.+?)\.(?:\s|$)', do, "which company to open")

    def records_of(do: str) -> str:
        """Look B: after the add, "Then press **6 new records**" opens the drawer of what changed (the quoted lines)."""
        found = re.search(r"Then press \*\*(.+?)\*\*", do)
        return found.group(1) if found else ""

    def look_at_records(me: Person, take, records: str) -> None:
        if records:
            me.open_count(records)
            take("records open")
            me.close_box()

    # 1. sign in and add Week 1
    do1 = steps[1]["do"]
    person, passcode = one(r"Sign in as (.+?), passcode `(.+?)`", do1, "who signs in")
    (week1,) = one(r"shows \*\*(.+?)\*\*", do1, "which week is offered")
    (add,) = one(r"Press \*\*(.+?)\*\*", do1, "which button adds the week")
    records1 = records_of(do1)

    def play1(me: Person, take) -> None:
        me.open_site()
        take("sign-in screen")
        me.sign_in(person, passcode)
        take("signed in")
        me.add_week(week1, add)
        take("week added")
        look_at_records(me, take, records1)

    # 2. open the quiet company, write back
    do2 = steps[2]["do"]
    under2, company2 = open_from(do2)
    write, save = [name for name in bold(do2) if name != "Open"][:2]
    (typed,) = one(r"Type: `(.+?)`", do2, "what is typed")

    def play2(me: Person, take) -> None:
        me.open_company(under2, company2)
        take("company opened")
        me.open_action(write)
        me.write_note(typed)
        take("note typed")
        me.save_note(save)
        take("note saved")

    def week_step(number: int):
        do = steps[number]["do"]
        (menu,) = one(r"Press \*\*(.+?)\*\* in the menu", do, "which menu item")
        (words,) = one(r"shows \*\*(.+?)\*\*", do, "which week is offered")
        records = records_of(do)

        def play(me: Person, take) -> None:
            me.go(menu)
            take("today")
            me.add_week(words, add)
            take("week added")
            look_at_records(me, take, records)

        return play

    # 4. ask the AI
    do4 = steps[4]["do"]
    under4, company4 = open_from(do4)
    ask, question, number = [name for name in bold(do4) if name != "Open"][:3]

    def play4(me: Person, take) -> None:
        me.open_company(under4, company4)
        take("company opened")
        me.open_action(ask)
        take("ask open")
        me.ask(question)
        take("answered")
        me.open_cite(number)
        take("number opened")

    # 6. prepare the call
    do6 = steps[6]["do"]
    under6, company6 = open_from(do6)
    (call,) = [name for name in bold(do6) if name != "Open"][:1]

    def play6(me: Person, take) -> None:
        me.open_company(under6, company6)
        take("company opened")
        me.open_action(call)
        take("call sheet")

    # Background and proof: the tabs the script names. The Forecast is not a tab since December 1, 2026: it is the last
    # action at the top of a company's page (rule 34), played as its own step after the tabs
    (fold,) = one(r"under \*\*(Background and proof)\*\*", whole, "where the proof is")
    tabs = list(dict.fromkeys(re.findall(r"the tab \*\*(.+?)\*\*", whole)))
    proof = Step(f"{fold}: the tabs {', '.join(tabs)}", [], None)

    def play_proof(me: Person, take) -> None:
        for tab in tabs:
            me.open_proof_tab(tab, fold)
            if not me.tab_text():
                proof.checks.append(f"the tab {tab} shows nothing")
            take(f"tab {tab}")

    proof.play = play_proof

    forecast = Step("Forecast: the last action at the top of the company's page", [], None)

    def play_forecast(me: Person, take) -> None:
        me.open_action("Forecast")
        if not me.part_text("Forecast"):
            forecast.checks.append("the Forecast shows nothing")
        take("forecast")

    forecast.play = play_forecast

    # the partner question
    partners = script["partners"]
    menu_p, count = bold(partners["do"])[:2]

    def play_partners(me: Person, take) -> None:
        me.go(menu_p)
        take("page")
        me.open_count(count)
        take("box open")
        me.close_box()

    # two more weeks
    def more_week(name: str):
        do = script["more"][name]["do"]
        (menu,) = one(r"On the (\w+) page", do, "which page")
        (words,) = bold(do)[:1]
        records = records_of(do)

        def play(me: Person, take) -> None:
            me.go(menu)
            take("today")
            me.add_week(words, add)
            take("week added")
            look_at_records(me, take, records)

        return play

    # after the demo: start again, and Week 1 is offered again
    fold_a, press_a, yes_a = bold(script["after"])[:3]
    (offered,) = one(r"must offer \*\*(.+?)\*\*", script["before"], "which week a clean list offers")

    def play_again(me: Person, take) -> None:
        me.start_again(fold_a, press_a, yes_a)
        take("went back")

    return [
        Step("1. Week 1: sign in, add the data package", steps[1]["shows"], play1),
        Step(f"2. Week 1: open {company2}, write back", steps[2]["shows"], play2),
        Step("3. Week 2: the data package", steps[3]["shows"], week_step(3)),
        Step(f"4. Week 2: {company4}, {ask}", steps[4]["shows"], play4),
        Step("5. Week 3: the data package", steps[5]["shows"], week_step(5)),
        Step(f"6. Week 3: {company6}, {call}", steps[6]["shows"], play6),
        proof,
        forecast,
        Step(f"{menu_p} and {count}", partners["shows"], play_partners),
        Step("Week 4", script["more"]["Week 4"]["shows"], more_week("Week 4")),
        Step("Week 5", script["more"]["Week 5"]["shows"], more_week("Week 5")),
        Step(f"{fold_a}: the list goes back", [offered], play_again),
    ]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


class Walk:
    def __init__(self, me: Person, shots: Path) -> None:
        self.me, self.shots = me, shots
        self.number = 0

    def take(self, step: Step, label: str, seen: dict[str, Seen], blank: list[str]) -> None:
        """One moment of a step: the lines as they stand, at each size, at the top of the page; a picture of each."""
        page = self.me.page
        self.number += 1
        x, y = page.evaluate("[window.scrollX, window.scrollY]")
        for size, (width, height) in [(PLAY, SIZES[PLAY]), *[(name, value) for name, value in SIZES.items() if name != PLAY]]:
            if size != PLAY:
                page.set_viewport_size({"width": width, "height": height})
                self.me.settle()
            page.evaluate("window.scrollTo(0, 0)")
            sights, _text, heading = look(page, step.lines)
            page.screenshot(path=str(self.shots / f"{self.number:02d}-{slug(step.name)}-{slug(label)}-{size}.png"))
            if not heading:
                blank.append(f"{label} at {size}: no main heading (a blank page?)")
            for line, sight in sights.items():
                item = seen[line]
                item.present = item.present or sight.present
                if sight.seen and not item.seen.get(size):
                    item.seen[size] = True
                    item.on[size] = sight.on
                    item.frame = item.frame or sight.frame
                elif not sight.seen and not item.seen.get(size):
                    item.hiding[size] = sight.hiding or (["the words are not on the page"] if not sight.present else ["not seen"])
        page.set_viewport_size({"width": SIZES[PLAY][0], "height": SIZES[PLAY][1]})
        self.me.settle()
        page.evaluate(f"window.scrollTo({x}, {y})")


def play(walk: Walk, steps: list[Step]) -> list[dict]:
    rows = []
    stopped = ""
    for step in steps:
        row = {"step": step.name, "lines": step.lines, "seen": {}, "waits": [], "trouble": [], "blank": [], "stuck": "", "checks": step.checks}
        if stopped:
            row["stuck"] = f"not played: {stopped}"
            rows.append(row)
            continue
        seen = {line: Seen(line) for line in step.lines}
        walk.me.browser.take()
        walk.me.waits = []
        started = time.monotonic()
        try:
            step.play(walk.me, lambda label: walk.take(step, label, seen, row["blank"]))
        except Stuck as exc:
            row["stuck"] = str(exc)
            stopped = f"step “{step.name}” could not be played"
            try:
                walk.take(step, "stuck", seen, row["blank"])
            except Exception as again:  # the page is gone
                row["blank"].append(f"after the failure the page could not be looked at ({type(again).__name__})")
        row["seconds"] = round(time.monotonic() - started, 1)
        row["waits"] = [(what, round(took, 1)) for what, took in walk.me.waits]
        trouble = walk.me.browser.take()
        row["trouble"] = trouble.bad()
        row["cancelled"] = trouble.cancelled
        row["seen"] = {line: item.__dict__ for line, item in seen.items()}
        rows.append(row)
    return rows


def ok(row: dict) -> bool:
    every = all(all(item["seen"].get(size) for size in SIZES) for item in row["seen"].values())
    return every and not row["trouble"] and not row["blank"] and not row["stuck"] and not row["checks"] and len(row["seen"]) == len(row["lines"])


def table(rows: list[dict]) -> str:
    out = []
    head = ["step", "lines", "visible", "first screen 1440x900", "first screen 1280x720", "seconds", "result"]
    body = []
    for row in rows:
        items = list(row["seen"].values())
        n = len(row["lines"])
        visible = sum(1 for item in items if all(item["seen"].get(size) for size in SIZES))
        firsts = [sum(1 for item in items if item["on"].get(size)) for size in SIZES]
        waited = sum(took for _what, took in row["waits"])
        body.append([row["step"], str(n), f"{visible}/{n}" if items else ("-" if not n else "0/" + str(n)), f"{firsts[0]}/{n}" if n else "-", f"{firsts[1]}/{n}" if n else "-", f"{waited:.1f}" if row["waits"] else "-", "ok" if ok(row) else "FAIL"])
    widths = [max(len(head[i]), *(len(line[i]) for line in body)) for i in range(len(head))]
    out.append("  ".join(head[i].ljust(widths[i]) for i in range(len(head))))
    out.append("  ".join("-" * widths[i] for i in range(len(head))))
    out.extend("  ".join(line[i].ljust(widths[i]) for i in range(len(head))) for line in body)
    return "\n".join(out)


def details(rows: list[dict]) -> str:
    out = []
    for row in rows:
        lines = []
        if row["stuck"]:
            lines.append(f"  could not go on: {row['stuck']}")
        for line, item in row["seen"].items():
            for size in SIZES:
                if not item["seen"].get(size):
                    lines.append(f"  NOT VISIBLE at {size}: “{line}”: {'; '.join(item['hiding'].get(size) or ['not seen'])}")
        lines += [f"  {problem}" for problem in row["checks"]]
        lines += [f"  {problem}" for problem in row["blank"]]
        lines += [f"  {problem}" for problem in row["trouble"]]
        info = [f"“{line}” ({', '.join(size for size in SIZES if item['seen'].get(size) and not item['on'].get(size))})" for line, item in row["seen"].items() if any(item["seen"].get(size) and not item["on"].get(size) for size in SIZES)]
        if info:
            lines.append("  information, not on the first screen: " + "; ".join(info))
        if row["waits"]:
            lines.append("  waits: " + "; ".join(f"{what} {took:.1f} s" for what, took in row["waits"]))
        if lines:
            out.append(row["step"])
            out.extend(lines)
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", help="a running service to walk (default: start one of its own on a free port)")
    parser.add_argument("--shots", type=Path, default=DEFAULT_SHOTS, help=f"the folder for the pictures (default {DEFAULT_SHOTS})")
    parser.add_argument("--python", help="the project's interpreter, which runs the service (default: CALDER_PY or .venv/bin/python)")
    parser.add_argument("--json", type=Path, help="also write the results as JSON here")
    parser.add_argument("--keep", action="store_true", help="keep the temporary folder of the list (it says where)")
    parser.add_argument("--break", dest="broken", metavar="CSS", help="to check the walk itself: styles added to every page (hide a line on purpose and see the walk fail)")
    args = parser.parse_args(argv)
    sync_playwright = need_playwright()
    python = project_python(args.python)
    script = read_script(python)
    steps = plan(script)
    args.shots.mkdir(parents=True, exist_ok=True)
    for old in args.shots.glob("*.png"):
        old.unlink()
    service = None
    if args.url:
        base = args.url.rstrip("/")
    else:
        service = Service(python=python, keep=args.keep)
        built = service.build()
        started = service.start()
        base = service.base
        print(f"The list was built in {built:.1f} s and the service started in {started:.1f} s at {base} (its folder: {service.folder}).")
    print(f"Playing {script['path']} at {PLAY} (and looking at {', '.join(size for size in SIZES if size != PLAY)}); pictures in {args.shots}.")
    try:
        with sync_playwright() as playwright:
            browser = Browser(playwright, base, init=with_style(args.broken) if args.broken else None)
            me = Person(browser)
            try:
                if args.url:
                    clean(me, script, steps)
                rows = play(Walk(me, args.shots), steps)
            finally:
                browser.close()
    finally:
        if service:
            service.close()
            if args.keep:
                print(f"The list and the service's window are kept in {service.folder}.")
    print()
    print(table(rows))
    said = details(rows)
    if said:
        print()
        print(said)
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    good = all(ok(row) for row in rows)
    print()
    print("The walk is green: every line a person must see was seen, and nothing went wrong." if good else "The walk FAILED: see the lines above.")
    return 0 if good else 1


def clean(me: Person, script: dict, steps: list[Step]) -> None:
    """Before class (the script's step 2): signed in, a list that shows Start again is started again; then sign out."""
    person, passcode = one(r"Sign in as (.+?), passcode `(.+?)`", script["steps"][1]["do"], "who signs in")
    me.open_site()
    me.sign_in(person, passcode)
    fold, press, yes = bold(script["after"])[:3]
    if me.shows(fold):
        me.start_again(fold, press, yes)
        print("The list had added files: it was started again first, as the script's Before class says.")
    me.page.context.clear_cookies()
    me.browser.take()


if __name__ == "__main__":
    raise SystemExit(main())
