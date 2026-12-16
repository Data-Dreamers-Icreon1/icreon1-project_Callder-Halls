"""Pictures of every page and state, at 1440x900, 1280x720 and 390x844, with fixed names, to compare before and after.

    python3 tests/browser/look.py URL FOLDER      (URL "new": build a list of its own and start the service, as walk.py)

The states follow docs/demo-daniel.md (the names it presses come from it): the sign-in screen; Today clean, with a
file of one's own screened, and after each week's data package; the company's page with each action open, every tab
of Background and proof; Pipeline; For the partners and the box of a count; Start again asked and done; and, with a
service of its own, the program stopped and the sign-in after a restart. Each picture is the whole page
(NN-state-WxH.png). It checks nothing: walk.py and hard.py do.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import PLAY, PROJECT, SIZES, Browser, Person, Service, Stuck, bold, need_playwright, project_python, read_script  # noqa: E402

LOOK_SIZES = {**SIZES, "390x844": (390, 844)}


class Album:
    def __init__(self, me: Person, folder: Path) -> None:
        self.me, self.folder, self.number = me, folder, 0
        self.missed: list[str] = []

    def take(self, state: str) -> None:
        """The whole page at each size, as it stands, from its top."""
        self.number += 1
        page = self.me.page
        for size, (width, height) in LOOK_SIZES.items():
            page.set_viewport_size({"width": width, "height": height})
            self.me.settle()
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(self.folder / f"{self.number:02d}-{state}-{size}.png"), full_page=True)
        width, height = SIZES[PLAY]
        page.set_viewport_size({"width": width, "height": height})
        self.me.settle()

    def step(self, state: str, act) -> None:
        """Do one thing, then take the pictures; a thing that cannot be done is noted and the rest goes on."""
        try:
            act()
        except Stuck as exc:
            self.missed.append(f"{state}: {exc}")
        self.take(state)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("url", help='a running service, or "new" to start one of its own')
    parser.add_argument("folder", type=Path, help="where the pictures go")
    parser.add_argument("--python", help="the project's interpreter, which runs the service (default: CALDER_PY or .venv/bin/python)")
    args = parser.parse_args(argv)
    sync_playwright = need_playwright()
    python = project_python(args.python)
    script = read_script(python)
    steps, whole = script["steps"], Path(script["path"]).read_text(encoding="utf-8")
    person, passcode = re.search(r"Sign in as (.+?), passcode `(.+?)`", steps[1]["do"]).groups()
    add = re.search(r"Press \*\*(.+?)\*\*", steps[1]["do"]).group(1)
    under2, company2 = re.search(r'Under "(.+?)", press \*\*Open\*\* beside (.+?)\.(?:\s|$)', steps[2]["do"]).groups()
    write, save = [name for name in bold(steps[2]["do"]) if name != "Open"][:2]
    typed = re.search(r"Type: `(.+?)`", steps[2]["do"]).group(1)
    under4, company4 = re.search(r'Under "(.+?)", press \*\*Open\*\* beside (.+?)\.(?:\s|$)', steps[4]["do"]).groups()
    ask, question, number = [name for name in bold(steps[4]["do"]) if name != "Open"][:3]
    under6, company6 = re.search(r'Under "(.+?)", press \*\*Open\*\* beside (.+?)\.(?:\s|$)', steps[6]["do"]).groups()
    call = [name for name in bold(steps[6]["do"]) if name != "Open"][0]
    menu_today = re.search(r"Press \*\*(.+?)\*\* in the menu", steps[3]["do"]).group(1)
    menu_partners, count = bold(script["partners"]["do"])[:2]
    fold, press, yes = bold(script["after"])[:3]
    folder, files = re.search(r"in the folder `(.+?)`: `(.+?)` and `(.+?)`", whole).group(1), re.search(r"in the folder `.+?`: `(.+?)` and `(.+?)`", whole).groups()
    args.folder.mkdir(parents=True, exist_ok=True)
    for old in args.folder.glob("*.png"):
        old.unlink()
    service = None
    if args.url == "new":
        service = Service(python=python)
        service.build()
        service.start()
        base = service.base
    else:
        base = args.url.rstrip("/")
    try:
        with sync_playwright() as playwright:
            browser = Browser(playwright, base)
            me = Person(browser)
            album = Album(me, args.folder)
            try:
                album.step("sign-in", me.open_site)
                album.step("today", lambda: me.sign_in(person, passcode))
                album.step("today-own-files-screened", lambda: me.choose_files([PROJECT / folder / name for name in files]))
                album.step("today-week-1-added", lambda: (me.reload(), me.add_week(script["words"][0], add)))
                album.step("company", lambda: me.open_company(under2, company2))
                album.step("company-write-back", lambda: (me.open_action(write), me.write_note(typed)))
                album.step("company-note-saved", lambda: me.save_note(save))
                album.step("today-week-2-added", lambda: (me.go(menu_today), me.add_week(script["words"][1], add)))
                album.step("company-ask", lambda: (me.open_company(under4, company4), me.open_action(ask)))
                album.step("company-ask-answered", lambda: me.ask(question))
                album.step("company-ask-number-opened", lambda: me.open_cite(number))
                album.step("today-week-3-added", lambda: (me.go(menu_today), me.add_week(script["words"][2], add)))
                album.step("company-call-sheet", lambda: (me.open_company(under6, company6), me.open_action(call)))
                album.step("company-proof", lambda: me.open_fold("Background and proof"))
                for tab in me.tabs():
                    album.step(f"company-proof-{re.sub(r'[^a-z0-9]+', '-', tab.lower()).strip('-')}", lambda tab=tab: me.open_proof_tab(tab))
                album.step("pipeline", lambda: me.go(next(name for name in me.menu() if name.lower() == "pipeline")))
                album.step("partners", lambda: me.go(menu_partners))
                album.step("partners-box", lambda: me.open_count(count))
                album.step("today-week-5-added", lambda: (me.close_box(), me.go(menu_today), me.add_week(script["words"][3], add), me.add_week(script["words"][4], add)))
                album.step("today-start-again-asked", lambda: (me.open_fold(fold), me.press(me.button(press), press)))
                album.step("today-went-back", lambda: (me.reload(), me.start_again(fold, press, yes)))
                if service:
                    me.open_company(under2, company2)
                    service.stop()
                    try:
                        album.step("stopped-today", lambda: (me.press_menu(menu_today), me.wait(lambda: bool(me.alert()), timeout=8)))
                        album.step("stopped-save-the-note", lambda: (me.back(), me.open_action(write), me.write_note(typed), me.press(me.button(save), save), me.wait(lambda: bool(me.alert()), timeout=8)))
                    finally:
                        service.start()
                    album.step("signed-out-after-restart", lambda: (me.press(me.button(save), save), me.wait(me.signed_out, timeout=8)))
            finally:
                browser.close()
    finally:
        if service:
            service.close()
    print(f"{len(list(args.folder.glob('*.png')))} pictures in {args.folder}")
    for line in album.missed:
        print(f"not reached: {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
