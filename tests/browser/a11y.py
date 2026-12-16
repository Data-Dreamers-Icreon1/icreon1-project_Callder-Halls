"""The accessibility check of the pages (axe-core), at one window size: serious and critical problems only.

    python3 tests/browser/a11y.py URL ADDRESS [ADDRESS ...] [--person "Daniel Reyes"] [--passcode daniel-2026]
        [--size 1280x720] [--axe PATH] [--all]

It signs in (the person and passcode of docs/demo-daniel.md unless given), opens each address and runs axe-core on
the page and on each frame drawn in it (the call sheet). An address may name what to press after it opens, each
after a "|": a button, a tab, or the words of a fold, as a person finds them by their name:

    python3 tests/browser/a11y.py http://127.0.0.1:8893 /today "/account/ACC-001|Prepare the call" "/partners|Proposal · 3"

It prints, for each address, every serious and critical violation (the rule, how many elements, the first few, and
why), and the count of the lesser ones (with --all, those too). Exit 1 when any serious or critical violation is
found, else 0. Run with an interpreter that has Playwright (here /usr/local/bin/python3, with
PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers); the service must already run at URL (walk.py and hard.py start their
own; this one checks the copy it is given). axe-core is put in through the debugger, as the pages' own rule forbids
inline scripts (CSP script-src 'self'); nothing is fetched from the internet. CALDER_THEME=light (or dark) in the
environment checks that theme (look B: the dark deck and its light twin; run both).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(HERE))
from harness import themed  # noqa: E402

AXE = Path.home() / "axe" / "node_modules" / "axe-core" / "axe.min.js"
SERIOUS = ("critical", "serious")

RUN = """async () => {
  const result = await axe.run(document, { resultTypes: ["violations"] });
  return result.violations.map((v) => ({
    id: v.id, impact: v.impact || "minor", help: v.help,
    nodes: v.nodes.map((n) => ({ target: n.target.join(" "), why: [...n.any, ...n.all, ...n.none].map((c) => c.message).join(" | ") })),
  }));
}"""


def demo_sign_in() -> tuple[str, str]:
    """The person and passcode the demonstration script signs in with."""
    text = (PROJECT / "docs" / "demo-daniel.md").read_text(encoding="utf-8")
    found = re.search(r"Sign in as (.+?), passcode `(.+?)`", text)
    return (found.group(1), found.group(2)) if found else ("Daniel Reyes", "daniel-2026")


def sign_in(page, base: str, person: str, passcode: str) -> None:
    page.goto(base + "/", wait_until="domcontentloaded")
    page.get_by_label("Passcode").wait_for(timeout=30_000)
    choice = page.get_by_role("combobox")
    if choice.count() and choice.first.is_visible():
        option = next((text for text in choice.first.locator("option").all_inner_texts() if text.strip().lower().startswith(person.lower())), None)
        if option is None:
            raise SystemExit(f"{person} is not offered on the sign-in screen at {base}")
        choice.first.select_option(label=option)
    page.get_by_label("Passcode").fill(passcode)
    page.get_by_role("button", name="Sign in", exact=True).click()
    # an account leader is asked which data to work on (December 6, 2026): the checks go on with the existing data
    page.wait_for_function("() => !document.querySelector('input[type=password]') && (document.querySelector('main')?.innerText || '').trim().length > 0", timeout=30_000)
    go_on = page.get_by_role("button", name="Open the existing data", exact=True)
    if go_on.count() and go_on.first.is_visible():
        go_on.first.click()
        page.wait_for_function("() => !document.querySelector('main.folders')", timeout=30_000)
    page.wait_for_function("() => !document.querySelector('input[type=password]')", timeout=30_000)


def settle(page) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:  # a page that keeps asking (a wait) is looked at as it stands
        pass
    page.wait_for_timeout(600)  # a waiting line shows after 0.4 s; anything that moves in has moved in


def press(page, name: str) -> None:
    """Press what a person would find by this name: a button, a tab, a link, or the words of a fold."""
    for locator in (page.get_by_role("button", name=name, exact=True), page.get_by_role("tab", name=name, exact=True), page.get_by_role("link", name=name, exact=True), page.get_by_text(name, exact=True)):
        if locator.count() and locator.first.is_visible():
            locator.first.click()
            settle(page)
            return
    raise SystemExit(f"could not find “{name}” to press on {page.url}")


def axe_on(page, source: str) -> list[dict]:
    found = []
    for frame in page.frames:
        try:
            if not frame.evaluate("() => typeof window.axe !== 'undefined'"):
                frame.evaluate(source)
            for violation in frame.evaluate(RUN):
                violation["frame"] = frame != page.main_frame
                found.append(violation)
        except Exception as exc:  # a frame that is still loading, or one the browser drew itself
            found.append({"id": "frame-not-checked", "impact": "minor", "help": f"a frame could not be checked ({type(exc).__name__})", "nodes": [], "frame": True})
    return found


def main(argv: list[str] | None = None) -> int:
    person, passcode = demo_sign_in()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("url")
    parser.add_argument("addresses", nargs="+")
    parser.add_argument("--person", default=person)
    parser.add_argument("--passcode", default=passcode)
    parser.add_argument("--size", default="1280x720")
    parser.add_argument("--axe", default=str(AXE))
    parser.add_argument("--all", action="store_true", help="print the moderate and minor violations too")
    args = parser.parse_args(argv)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("This needs Playwright: run it with /usr/local/bin/python3 and PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers.")
    source = Path(args.axe).read_text(encoding="utf-8")
    width, height = (int(n) for n in args.size.split("x"))
    base = args.url.rstrip("/")
    bad = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": width, "height": height})
        themed(context)  # CALDER_THEME=light|dark: the theme a person chose with the header's switch
        page = context.new_page()
        sign_in(page, base, args.person, args.passcode)
        for address in args.addresses:
            path, *presses = [part.strip() for part in address.split("|")]
            page.goto(base + path, wait_until="domcontentloaded")
            settle(page)
            for name in presses:
                press(page, name)
            found = axe_on(page, source)
            serious = [v for v in found if v["impact"] in SERIOUS]
            lesser = [v for v in found if v["impact"] not in SERIOUS]
            bad += len(serious)
            print(f"{address}: {len(serious)} serious or critical, {len(lesser)} lesser")
            for violation in serious + (lesser if args.all else []):
                where = " (in a frame)" if violation.get("frame") else ""
                print(f"  {violation['impact']:<9} {violation['id']}{where}: {violation['help']} ({len(violation['nodes'])})")
                for node in violation["nodes"][:4]:
                    print(f"      {node['target'][:110]}")
                    if node["why"]:
                        print(f"        {node['why'][:220]}")
        browser.close()
    print("No serious or critical violation." if not bad else f"{bad} serious or critical violation(s).")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
