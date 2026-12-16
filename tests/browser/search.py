"""The browser check of the search across a person's companies: Find a company's part "In the records" and the page
/search, at 1440x900 and 1280x720 (and pictures at 390x844), with axe-core on both.

    python3 tests/browser/search.py URL [--shots FOLDER] [--person "Daniel Reyes"] [--passcode daniel-2026]

The service must already run at URL, on a list where the person has records (the demonstration is enough; after
Week 3 of the demo the pictures show the owner's question). It signs in, opens Find a company with the key "/", types
a question, checks that the records part and "See all" are drawn, opens a record with the arrow keys and Enter (the
company's Full history, the record marked), opens "See all" (the page /search), searches there, and reads the
sentence for nothing found. It prints one line a check and exits 1 when one fails, when the console said an error,
or when axe finds a serious or critical problem. Not collected by pytest; run it with an interpreter that has
Playwright (see README.md).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a11y  # noqa: E402

SIZES = {"1440x900": (1440, 900), "1280x720": (1280, 720), "390x844": (390, 844)}
CHECKED = ("1440x900", "1280x720")  # the sizes the checks are made at; the third is pictures only
QUESTION = "last contract"
OWNERS = "Hey, what was the last deal's contract or what was the information?"  # the owner's own sentence (finding N3)
NO_WORD = "what was the information"
NARROW = "abc proposal"
NOTHING = "zzzqqq"


class Run:
    def __init__(self, shots: Path | None) -> None:
        self.failed: list[str] = []
        self.shots = shots

    def check(self, size: str, what: str, ok: bool, more: str = "") -> None:
        print(f"{'pass' if ok else 'FAIL'}  {size}  {what}{'  ' + more if more and not ok else ''}")
        if not ok:
            self.failed.append(f"{size}: {what}")

    def shot(self, page, size: str, name: str) -> None:
        if self.shots:
            page.screenshot(path=str(self.shots / f"{name}-{size}.png"))


def open_find(page, label: str) -> None:
    page.locator("body").press("/")
    if not page.get_by_role("combobox", name=label).count():  # a narrow window, or the single keys turned off
        page.get_by_role("button", name=label).click()
    page.get_by_role("combobox", name=label).wait_for(timeout=10_000)


def play(page, base: str, size: str, run: Run, source: str, checked: bool) -> None:
    check = (lambda what, ok, more="": run.check(size, what, ok, more)) if checked else (lambda *_: None)
    page.goto(base + "/today", wait_until="domcontentloaded")
    a11y.settle(page)
    label = page.locator("button.find-open").get_attribute("aria-label") or ""
    check("the frame offers Find a company", bool(label))

    # 0. the owner's sentence: the first record is a signed agreement, and its line shows the kind of record, the day
    # and Python's line under the fact (the deal, its fee and the kind of contract)
    open_find(page, label)
    field = page.get_by_role("combobox", name=label)
    field.fill(OWNERS)
    part = page.get_by_role("group", name="In the records")
    part.wait_for(timeout=15_000)
    top = part.locator(".find-hit").first
    check("the owner's sentence: the first record is a signed agreement", top.locator(".tag").first.inner_text() == "Signed" and "signed agreements first" in part.locator(".find-part").inner_text(), top.inner_text())
    under = top.locator(".hit-under")
    check("the record's line shows its day and, under the fact, the deal and the kind of contract", bool(top.locator(".hit-day").inner_text().strip()) and under.count() == 1 and under.is_visible() and " · " in under.inner_text(), top.inner_text())
    run.shot(page, size, "0-palette-owners-sentence")
    field.fill(NO_WORD)
    page.locator(".find-none", has_text="You can search companies, people, deals, contracts and notes.").wait_for(timeout=15_000)
    check("a question with nothing to look for says what can be searched", part.count() == 0)
    # finding A9: the sentence is written into a live region inside the box, which was there before the sentence
    live = page.locator("dialog.find [aria-live=polite], .find-inline [aria-live=polite]")
    check("“nothing to look for” is said through a live region of the box", live.count() == 1 and live.locator(".find-none").count() >= 1, f"{live.count()} live regions")
    field.fill(NOTHING)
    page.locator(".find-none", has_text="Nothing found in the records").wait_for(timeout=15_000)
    check("“Nothing found” in the palette is said through the same live region", live.locator(".find-none", has_text="Nothing found in the records").count() == 1)
    # finding N21: two records that say the same thing (a note and a call log of one verbal yes) are one line
    field.fill("abc")
    part.wait_for(timeout=15_000)
    read = [" | ".join(line.inner_text().split("\n")) for line in part.locator(".find-hit").all()]
    check("no line of the palette is there twice", len(read) == len(set(read)) and len(read) >= 2, " // ".join(read))
    said_count = part.locator(".find-part .quiet").inner_text()
    check("the count of records found is in the live region too", live.locator(".unseen").count() == 1 and live.locator(".unseen").inner_text() == said_count and bool(said_count), said_count)
    run.shot(page, size, "0-palette-no-word")

    # 1. the palette: the records part under the companies
    field.fill(QUESTION)
    part = page.get_by_role("group", name="In the records")
    part.locator(".find-part", has_text="The latest in each company").wait_for(timeout=15_000)  # this question's answer, not the one before
    hits = part.get_by_role("option")
    check("the part “In the records” is drawn with records and “See all”", hits.count() >= 2 and "See all" in hits.last.inner_text(), f"{hits.count()} options")
    said = part.locator(".find-part").inner_text()
    check("the count is Python's sentence", "The latest in each company" in said, said)
    run.shot(page, size, "1-palette-last-contract")
    if checked:
        bad = [item for item in a11y.axe_on(page, source) if item["impact"] in a11y.SERIOUS]
        check("axe: the open palette has no serious or critical problem", not bad, "; ".join(f"{item['id']}: {item['nodes'][0]['target'] if item['nodes'] else ''}" for item in bad))

    # 2. the keys: the arrow moves into the records, Enter opens the record in the company's Full history
    companies = page.get_by_role("listbox").locator(":scope > [role=option]").count()
    for _ in range(companies):
        field.press("ArrowDown")
    first = hits.first
    check("the arrow keys reach the first record", first.get_attribute("aria-selected") == "true")
    company = first.locator("b").inner_text()
    field.press("Enter")
    page.wait_for_url("**/account/**tab=history**record=**", timeout=15_000)
    marked = page.locator("li[aria-current=true]")
    marked.first.wait_for(timeout=20_000)
    check("Enter opens the company's Full history with the record marked", marked.first.is_visible() and page.get_by_role("heading", level=1).inner_text().strip() == company.split(" (")[0])
    check("the palette is closed", page.locator("dialog.find[open]").count() == 0)
    # finding A23: the record asked for has the focus, so a reader starts there and Tab goes on from it
    check("the record opened from the search has the focus", page.evaluate("() => { const at = document.activeElement; return Boolean(at && at.matches('li.asked-for[aria-current=true]')); }"), page.evaluate("() => document.activeElement?.tagName + '.' + document.activeElement?.className"))
    page.wait_for_timeout(300)
    run.shot(page, size, "2-record-in-full-history")

    # 3. "See all": the page /search
    open_find(page, label)
    field = page.get_by_role("combobox", name=label)
    field.fill(NARROW)
    part = page.get_by_role("group", name="In the records")
    part.wait_for(timeout=15_000)
    page.wait_for_function("() => document.querySelectorAll('dialog.find [role=option]').length >= 3")
    run.shot(page, size, "3-palette-abc-proposal")
    options = page.get_by_role("listbox").get_by_role("option").count()
    for _ in range(options + 2):  # past the end: the last one stays chosen
        field.press("ArrowDown")
    check("the last option is “See all”", part.get_by_role("option").last.get_attribute("aria-selected") == "true")
    field.press("Enter")
    page.wait_for_url("**/search?q=abc+proposal**", timeout=15_000)
    page.locator("section.hits").first.wait_for(timeout=15_000)  # the heading of the page before is still drawn while the answer comes
    a11y.settle(page)
    groups = page.locator("section.hits")
    check("the page /search lists the records by company", groups.count() == 1 and groups.first.get_by_role("heading", level=2).inner_text() == "ABC Corp" and groups.first.locator("li.hit").count() >= 3)
    check("the page says the count and what was looked for", page.locator(".search-count").inner_text().startswith(f"{groups.first.locator('li.hit').count()} records in 1 of") and "Looked for abc, proposal (also quote, rfp)." in page.locator(".search-said").inner_text())
    run.shot(page, size, "4-search-page-abc-proposal")

    # 4. a question typed on the page; then nothing found
    box = page.get_by_role("searchbox")
    box.fill(QUESTION)
    box.press("Enter")
    page.wait_for_url("**/search?q=last+contract**", timeout=15_000)
    page.wait_for_function("() => document.querySelectorAll('section.hits').length > 1", timeout=15_000)
    a11y.settle(page)
    check("a question typed on the page is answered there", groups.count() > 1 and "The latest in each company." in page.locator(".search-said").inner_text())
    lone = [groups.nth(index).locator("li.hit").count() for index in range(groups.count())]
    check("“last” gives one record a company", set(lone) == {1}, str(lone))
    overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check("nothing is wider than the window", overflow <= 0, f"{overflow}px")
    run.shot(page, size, "5-search-page-last-contract")
    if self_full := run.shots:
        page.screenshot(path=str(self_full / f"5-search-page-last-contract-{size}-whole.png"), full_page=True)
    if checked:
        bad = [item for item in a11y.axe_on(page, source) if item["impact"] in a11y.SERIOUS]
        check("axe: the page /search has no serious or critical problem", not bad, "; ".join(f"{item['id']}: {item['nodes'][0]['target'] if item['nodes'] else ''}" for item in bad))
    link = groups.first.locator("a.hit-open").first
    check("a record's link opens it in the company's page", "tab=history" in (link.get_attribute("href") or "") and "record=" in (link.get_attribute("href") or ""))
    # finding A22: each record's link says which record it opens (its visible words first)
    links = page.locator("a.hit-open")
    names = [links.nth(at).get_attribute("aria-label") or "" for at in range(links.count())]
    texts = {links.nth(at).inner_text().strip() for at in range(links.count())}
    check("every record's link has a name of its own", len(names) >= 2 and len(set(names)) == len(names) and all(any(name.startswith(text + ": ") for text in texts) for name in names), f"{len(names)} links, {len(set(names))} names")
    box.fill(NOTHING)
    page.get_by_role("button", name="Search", exact=True).click()
    page.wait_for_url(f"**/search?q={NOTHING}**", timeout=15_000)
    page.locator(".empty-say").wait_for(timeout=15_000)
    check("nothing found is Python's sentence", page.locator(".empty-say").inner_text().startswith("Nothing found in the records of") and groups.count() == 0)
    # finding A9: the same sentence is written into the app's live region
    try:
        page.wait_for_function("() => (document.getElementById('live-polite')?.textContent || '').startsWith('Nothing found in the records of')", timeout=5_000)
        spoken = True
    except Exception:
        spoken = False
    check("“Nothing found” on the page is said through the live region", spoken, page.locator("#live-polite").inner_text())
    run.shot(page, size, "6-search-page-nothing")


def main(argv: list[str] | None = None) -> int:
    person, passcode = a11y.demo_sign_in()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("url")
    parser.add_argument("--shots")
    parser.add_argument("--person", default=person)
    parser.add_argument("--passcode", default=passcode)
    parser.add_argument("--axe", default=str(a11y.AXE))
    args = parser.parse_args(argv)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("This needs Playwright: run it with /usr/local/bin/python3 and PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers.")
    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    source = Path(args.axe).read_text(encoding="utf-8")
    run = Run(shots)
    base = args.url.rstrip("/")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for size, (width, height) in SIZES.items():
            context = browser.new_context(viewport={"width": width, "height": height})
            a11y.themed(context)
            page = context.new_page()
            said: list[str] = []
            page.on("console", lambda message, said=said: said.append(message.text) if message.type == "error" else None)
            page.on("pageerror", lambda error, said=said: said.append(str(error)))
            a11y.sign_in(page, base, args.person, args.passcode)
            try:
                play(page, base, size, run, source, size in CHECKED)
            except Exception as exc:  # a wait that ran out: said as a failed check, with a picture of where it stopped
                run.check(size, "the walk could go on", False, f"{type(exc).__name__}: {str(exc).splitlines()[0]}")
                run.shot(page, size, "stopped")
            run.check(size, "the console said no error", not said, " | ".join(said[:3]))
            context.close()
        browser.close()
    print(f"\n{len(run.failed)} failed" if run.failed else "\nAll passed.")
    return 1 if run.failed else 0


if __name__ == "__main__":
    sys.exit(main())
