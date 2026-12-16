"""What Daniel's week showed on the pages (the exploratory tester, November 28, 2026), played again in Chromium
against a copy that already runs:

    python3 tests/browser/pages.py URL [--shots FOLDER] [--only handover,way,email,notes,sheet,write,pipeline] [--axe PATH]
        [--other "Tom Becker:tom-2026"] [--cover "Maya Okafor:maya-2026"] [--management "Anne Calder:anne-2026"]

It signs in as the demonstration's person and checks, at 1440x900 and 1280x720 (pictures at 390x844 too):

  handover  Today's "Your handover sheet" opens the page /handover/<leader> (Python's href); the page draws the sheet's
            head, the open companies by Today's words, "How <leader> works" with its parts, each open company with the
            way to its own page, and the download; no part is wider than the window; axe finds nothing serious.
            With --other (an account leader who may not read it): Python's one sentence and the way back, and no
            company. With --cover (a colleague who covers the leader on that copy): the cover bar's link opens it.
  way       A company's "Background and proof": the tabs are one Tab stop, the arrow keys move between them, and the
            last tab, "Way of working", draws what the service sends (never an empty panel).

  email     A company's email (N7, N20): a line typed into the email is still there after another person is chosen
            in "To" (only the greeting and the address change, and the page says so); "Write it again for …" brings
            Python's email back; "Copy the email" copies the text of the email and no "To:" or "Subject:" line.
  notes     My notes on a company's page (N10, A7, A8): four notes are all drawn whole, with no scroll inside the box;
            Add, Save and Delete say their result (shown, and through the live region) and the focus is kept; Escape
            leaves the edit box; the box says nothing of AI where it has no AI button; the box comes after the step's
            actions in the page itself, as it is drawn: beside the step on a wide window (look B), under it on a
            narrow one. The notes it adds are deleted again.
  sheet     Prepare the call (N9; look B: a drawer drawn from the sheet as data): it opens with the focus on its Close,
            its last line (the rules' sentence) is drawn whole in the window, the step and the records are in it, the
            download is the sheet's file and Print is there, and Escape closes it and gives the focus back.
  write     Write back (N18): when the form opens it is whole in the window, its note box and “Save the note”
            together; it is headed with what it is, and its heading is not the heading of “My notes”.
  marketing With --management "Anne Calder:anne-2026" (N11): on Marketing, an explanation that ends in “…” opens in
            full on a click and on Enter, and closes again; none is left only in a tooltip.
            Also with --management, at all three sizes (NEW-1): on Overview and Marketing a table that scrolls
            sideways is a named Tab stop the arrows can scroll, one that fits is no stop, and axe finds nothing
            serious (Overview's stage table scrolls once the demonstration's weeks are added).
  pipeline  Pipeline at 1280x720 (N26): the Next step is the widest column and no step takes more than three lines.
            A stage in the strip pressed lists only its companies and says how many, pressed again every stage;
            pointing at a company lights its stage; a change chip stays inside its column (December 1, 2026).

One line a check; exit 1 when one fails. Not collected by pytest. The service must already run at URL (with the
weeks the demonstration adds, or without: the checks read the page's own words).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a11y  # noqa: E402

SIZES = {"1440x900": (1440, 900), "1280x720": (1280, 720), "390x844": (390, 844)}
CHECKED = ("1440x900", "1280x720")  # the sizes the checks are made at; the third is pictures and width only
PARTS = ("handover", "way", "email", "notes", "sheet", "write", "pipeline")
WIDER = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


class Run:
    def __init__(self, shots: Path | None) -> None:
        self.failed: list[str] = []
        self.shots = shots

    def check(self, size: str, what: str, ok: bool, more: str = "") -> bool:
        print(f"{'pass' if ok else 'FAIL'}  {size}  {what}{'  [' + more + ']' if more and not ok else ''}", flush=True)
        if not ok:
            self.failed.append(f"{size}: {what}")
        return bool(ok)

    def shot(self, page, size: str, name: str, full: bool = False) -> None:
        if self.shots:
            page.screenshot(path=str(self.shots / f"{name}-{size}.png"), full_page=full)


def serious(page, source: str) -> str:
    bad = [item for item in a11y.axe_on(page, source) if item["impact"] in a11y.SERIOUS]
    return "; ".join(f"{item['id']}: {item['nodes'][0]['target'] if item['nodes'] else ''}" for item in bad)


def handover(page, base: str, size: str, run: Run, source: str) -> None:
    checked = size in CHECKED
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    page.goto(base + "/today", wait_until="domcontentloaded")
    a11y.settle(page)
    link = page.get_by_role("link", name="Your handover sheet", exact=True)
    if not check("Today offers “Your handover sheet” as a link", link.count() == 1):
        return
    href = link.get_attribute("href") or ""
    check("the link is the handover page's address, as Python sends it", href.startswith("/handover/") and "review=" in href, href)
    link.scroll_into_view_if_needed()
    run.shot(page, size, "n1-today-foot")
    link.click()
    page.wait_for_url("**/handover/**", timeout=15_000)
    sheet = page.locator("section.handover-sheet")
    try:
        sheet.wait_for(timeout=60_000)
    except Exception:
        pass
    if not check("the handover page draws the sheet (not a placeholder)", sheet.count() == 1):
        run.shot(page, size, "n1-handover")
        return
    a11y.settle(page)
    leader = page.get_by_role("heading", level=1).inner_text().strip()
    first = leader.split(" ")[0]
    check("the sheet is headed with the leader's name", bool(leader))
    way = page.get_by_role("heading", level=2, name=f"How {first} works", exact=True)
    check(f"“How {first} works” is on the page", way.count() == 1 and way.first.is_visible())
    # December 5, 2026: "How <leader> works" is folded under its heading; a press on the heading opens it
    fold = page.locator("details.handover-way-fold")
    check("“How … works” is folded until its heading is pressed", fold.count() == 1 and fold.evaluate("(el) => !el.open"))
    way.first.click()
    page.wait_for_function("() => document.querySelector('details.handover-way-fold')?.open === true", timeout=10_000)
    parts = page.locator(".handover-way h3").all_inner_texts()
    check("its parts are drawn: the way, each open company, the finished sales, what the records do not say", len(parts) == 4, " | ".join(parts))
    check("the way of working has its sections, each with a heading", page.locator(".handover-way .way-section h4").count() >= 5)
    labelled = page.locator(".handover-way .way-line .way-kind")
    check("each statement carries its label (On the record, Inferred, Not known)", labelled.count() > 10 and all(text.strip() for text in labelled.all_text_contents()))
    folds = page.locator(".handover-way details.handover-more")
    check("each open company and finished sale opens to its lines", folds.count() >= 1)
    if folds.count():
        folds.first.locator("summary").click()
        page.wait_for_timeout(300)
        check("a company's lines open on a press, with the way to its page", folds.first.locator(".way-line").count() >= 1 and folds.first.get_by_role("link").count() == 1)
    companies = page.locator("section.handover-co")
    names = page.locator(".handover-names li").count()
    check("each open company named at the top has its own part below", companies.count() == names and names > 0, f"{companies.count()} parts, {names} names")
    # NEW-6 (the final browser check): the companies start many screens down, so each name at the top leads to its part
    ways = page.evaluate("""() => [...document.querySelectorAll('.handover-names li')].map((li) => { const a = li.querySelector('a[href*="#"]'); const here = a && new URL(a.href).pathname === location.pathname && new URL(a.href).search === location.search;
        const to = here && document.getElementById(new URL(a.href).hash.slice(1));
        return { name: li.textContent.trim(), link: Boolean(a), part: Boolean(to && to.closest('section.handover-co')), same: Boolean(to) && to.textContent.trim() === li.textContent.trim() }; })""")
    lost = [item["name"] for item in ways if not (item["link"] and item["part"] and item["same"])]
    check("each name at the top is a link to that company's own part of the page", bool(ways) and not lost, f"not so for {lost[:4]} of {len(ways)}")
    last = page.locator(".handover-names li a").last
    if last.count():
        named = last.inner_text().strip()
        last.scroll_into_view_if_needed()
        last.click()
        page.wait_for_timeout(400)
        at = page.evaluate("""(name) => { const head = [...document.querySelectorAll('section.handover-co h3')].find((h) => h.textContent.trim() === name); const box = head.getBoundingClientRect();
            return { top: Math.round(box.top), bottom: Math.round(box.bottom), window: window.innerHeight, sheet: document.querySelectorAll('section.handover-sheet').length }; }""", named)
        check(f"a press on the last name (“{named}”) brings that company's heading into the window, on the same page", at["sheet"] == 1 and 0 <= at["top"] and at["bottom"] <= at["window"], str(at))
        run.shot(page, size, "new6-handover-after-name")
        page.keyboard.press("Tab")
        inside = page.evaluate("""(name) => { const part = [...document.querySelectorAll('section.handover-co')].find((s) => s.querySelector('h3').textContent.trim() === name); return Boolean(part && part.contains(document.activeElement)); }""", named)
        check("the next Tab goes on inside that company's part", inside)
        page.go_back()
        page.wait_for_timeout(400)
        check("Back comes up to the names again, on the same date", page.locator(".handover-names li a").last.evaluate("(el) => { const box = el.getBoundingClientRect(); return box.top >= 0 && box.bottom <= window.innerHeight; }") and page.locator("section.handover-sheet").count() == 1 and "review=" in page.url, page.url)
    opens = page.locator("a.handover-co-open")
    check("each company's part opens the company's page", opens.count() == companies.count() and (opens.first.get_attribute("href") or "").startswith("/account/"))
    download = page.get_by_role("link", name="Download the handover sheet", exact=True)
    check("the sheet's download is there", download.count() == 1 and download.get_attribute("download") is not None and "/sheet?" in (download.get_attribute("href") or ""))
    check("Print this sheet is a button", page.get_by_role("button", name="Print this sheet", exact=True).count() == 1)
    wider = page.evaluate(WIDER)
    check("nothing is wider than the window", wider <= 0, f"{wider} px")
    run.shot(page, size, "n1-handover")
    run.shot(page, size, "n1-handover-full", full=True)
    if checked:
        check("axe: the handover page has no serious or critical problem", not (bad := serious(page, source)), bad)
        back = page.locator("a.handover-back")
        target = back.get_attribute("href") or ""
        back.click()
        page.wait_for_url(f"**{target}**", timeout=15_000)
        check("the way back opens the person's first page", True)


def refused(page, base: str, size: str, run: Run, leader: str) -> None:
    """An account leader who may not read it: Python's sentence, the way back, and nothing of the sheet."""
    page.goto(f"{base}/handover/{leader}", wait_until="domcontentloaded")
    a11y.settle(page)
    said = page.locator(".said-problem")
    run.check(size, "another leader gets Python's one sentence", said.count() == 1 and "The handover page is for its account leader" in said.inner_text(), page.locator("main").inner_text()[:200])
    run.check(size, "and the way back, and no sheet", page.locator("a.handover-back").count() == 1 and page.locator("section.handover-sheet").count() == 0)
    run.shot(page, size, "n1-handover-refused")


def covering(page, base: str, size: str, run: Run) -> None:
    """A colleague who covers: the cover bar's link opens the covered leader's handover page."""
    page.goto(base + "/today", wait_until="domcontentloaded")
    a11y.settle(page)
    bar = page.locator(".bar-cover")
    if not run.check(size, "the covering colleague's Today has the cover bar", bar.count() == 1):
        return
    link = bar.get_by_role("link")
    if not run.check(size, "the cover bar links to the covered leader's handover page", link.count() >= 1 and (link.first.get_attribute("href") or "").startswith("/handover/"), bar.inner_text()):
        return
    run.shot(page, size, "n1-cover-bar")
    link.first.click()
    page.wait_for_url("**/handover/**", timeout=15_000)
    try:
        page.locator("section.handover-sheet").wait_for(timeout=60_000)
    except Exception:
        pass
    a11y.settle(page)
    run.check(size, "it opens the page, with How the leader works", page.locator(".handover-way > h2").count() == 1)
    run.check(size, "the cover bar stays on the handover page", page.locator(".bar-cover").count() == 1)
    run.shot(page, size, "n1-handover-covering")


def way(page, base: str, size: str, run: Run, source: str) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    page.goto(base + "/today", wait_until="domcontentloaded")
    a11y.settle(page)
    page.get_by_role("link", name="Open ABC Corp").first.click()
    page.wait_for_url("**/account/**", timeout=15_000)
    a11y.settle(page)
    page.get_by_text("Background and proof", exact=True).first.click()
    tabs = page.get_by_role("tab")
    tabs.first.wait_for(timeout=30_000)
    a11y.settle(page)
    names = tabs.all_inner_texts()
    stops = page.locator("[role=tab][tabindex='0']").count()
    check("the tabs are one Tab stop (the chosen one)", stops == 1 and page.locator("[role=tab][tabindex='-1']").count() == len(names) - 1, f"{stops} stops of {len(names)}")
    tabs.first.focus()
    page.keyboard.press("ArrowRight")
    check("Arrow Right chooses the next tab and moves the focus to it", tabs.nth(1).get_attribute("aria-selected") == "true" and page.evaluate("() => document.activeElement?.textContent?.trim()") == names[1].strip())
    page.keyboard.press("End")
    last = tabs.nth(len(names) - 1)
    check("End goes to the last tab, “Way of working”", last.get_attribute("aria-selected") == "true" and names[-1].strip() == "Way of working", names[-1])
    panel = page.get_by_role("tabpanel")
    try:
        panel.locator(".way-line").first.wait_for(timeout=30_000)
    except Exception:
        pass
    text = panel.inner_text().strip()
    check("the tab “Way of working” draws what the service sends (not an empty panel)", len(text) > 100 and panel.locator(".way-line").count() >= 2, f"{len(text)} characters")
    check("its heading is “How … works”", panel.get_by_role("heading").first.inner_text().strip().startswith("How "))
    check("it says what it is not (not a score of a person)", "It is not a score of a person" in text)
    page.keyboard.press("Home")
    check("Home goes back to the first tab", tabs.first.get_attribute("aria-selected") == "true")
    page.keyboard.press("End")
    wider = page.evaluate(WIDER)
    check("nothing is wider than the window", wider <= 0, f"{wider} px")
    panel.scroll_into_view_if_needed()
    run.shot(page, size, "n2-way-of-working")
    if size in CHECKED:
        check("axe: the open tab has no serious or critical problem", not (bad := serious(page, source)), bad)


def open_company(page, base: str, name: str = "ABC Corp") -> None:
    page.goto(base + "/today", wait_until="domcontentloaded")
    a11y.settle(page)
    page.get_by_role("link", name=f"Open {name}").first.click()
    page.wait_for_url("**/account/**", timeout=15_000)
    a11y.settle(page)


def email(page, base: str, size: str, run: Run) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    open_company(page, base)
    opener = page.locator("[aria-controls='part-email']")
    if not check("the company's step offers an email", opener.count() == 1):
        return
    opener.click()
    mail = page.locator("section.mail")
    mail.wait_for(timeout=15_000)
    body = mail.locator("textarea")
    to = mail.locator("select")
    if not check("more than one person can be written to", to.count() == 1 and to.locator("option").count() > 1):
        return
    before = body.input_value()
    address = mail.locator(".mail-address").inner_text()
    typed = "PS. I will bring the signed copy on Thursday."
    body.fill(before + "\n\n" + typed)
    other = to.locator("option").nth(1)
    to.select_option(value=other.get_attribute("value"))
    page.wait_for_timeout(200)
    after = body.input_value()
    check("what was typed is still in the email after another person is chosen in To", after.endswith(typed), after[-80:])
    check("only the greeting and the address changed", after.split("\n", 1)[0] != before.split("\n", 1)[0] and after.split("\n", 1)[1] == (before + "\n\n" + typed).split("\n", 1)[1] and mail.locator(".mail-address").inner_text() != address)
    kept = mail.locator(".mail-kept")
    check("the page says that the words were kept", kept.count() == 1 and kept.is_visible() and "kept" in kept.inner_text())
    run.shot(page, size, "n7-email-kept")
    mail.get_by_role("button", name="Copy the email", exact=True).click()
    page.wait_for_timeout(300)
    copied = page.evaluate("() => navigator.clipboard.readText()")
    check("Copy the email copies the text of the email as shown, with no To or Subject line", copied == after and not copied.startswith("To:"), copied[:60])
    kept.get_by_role("button").click()
    page.wait_for_timeout(200)
    again = body.input_value()
    check("“Write it again for …” brings Python's email for that person, and the sentence goes", typed not in again and again.split("\n", 1)[1] == before.split("\n", 1)[1] and mail.locator(".mail-kept").count() == 0)
    # going back to the first person: the words typed for them are still theirs
    to.select_option(index=0)
    page.wait_for_timeout(200)
    check("the first person's email still holds what was typed for them", body.input_value() == before + "\n\n" + typed)


def notes(page, base: str, size: str, run: Run, source: str) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    open_company(page, base, "Nimblepath Software")
    box = page.locator("aside.my-notes")
    try:
        box.wait_for(timeout=15_000)
    except Exception:
        pass
    if not check("the company's page has the box “My notes”", box.count() == 1):
        return
    live = lambda: page.locator("#live-polite").inner_text().strip()  # noqa: E731
    focused = lambda: page.evaluate("() => (document.activeElement?.textContent || '').trim()")  # noqa: E731
    # where the box is, for the eye and for the keyboard
    place = page.evaluate("""() => { const box = document.querySelector('aside.my-notes'), acts = document.querySelector('.company .acts'), step = document.querySelector('.company .step-card');
        const after = (a, b) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
        return { boxAfterActions: after(acts, box), boxBeforeStep: after(box, step), drawnUnderActions: box.getBoundingClientRect().top >= acts.getBoundingClientRect().bottom - 1, drawnBesideStep: box.getBoundingClientRect().left >= step.getBoundingClientRect().right - 1 }; }""")
    if SIZES[size][0] <= 900:
        check("narrow window: the box is drawn under the step's actions and comes after them in the page itself", place["drawnUnderActions"] and place["boxAfterActions"], str(place))
    else:
        check("wide window: the box stands beside the step, and after the step's actions in the page", place["drawnBesideStep"] and place["boxAfterActions"], str(place))
    add = box.locator("form.my-notes-add textarea")
    texts = [f"Note {number} of the check: Grace prefers calls before nine, and the board meets on the first Monday." for number in range(1, 5)]
    for text in texts:
        add.fill(text)
        box.get_by_role("button", name="Add", exact=True).click()
        box.locator(".my-notes-text", has_text=text[:22]).first.wait_for(timeout=15_000)
        page.wait_for_timeout(600)  # a button holds a second press for half a second (ui/Button.tsx)
    page.wait_for_timeout(250)
    check("Add says its result through the live region, and in the box", live() == "Your note was added." and box.locator(".my-notes-said").inner_text().strip() == "Your note was added.", live())
    whole = page.evaluate("""() => { const list = document.querySelector('aside.my-notes .my-notes-list'), box = document.querySelector('aside.my-notes').getBoundingClientRect();
        const cut = [...list.children].filter((li) => { const r = li.getBoundingClientRect(); return r.bottom > box.bottom + 1 || r.top < box.top - 1; }).length;
        return { scrolls: list.scrollHeight - list.clientHeight, overflow: getComputedStyle(list).overflowY, cut, notes: list.children.length }; }""")
    check("four notes are drawn whole: no note is cut and nothing scrolls inside the box", whole["notes"] >= 4 and whole["cut"] == 0 and whole["scrolls"] <= 0 and whole["overflow"] == "visible", str(whole))
    check("the box says nothing of AI where it has no AI button", box.locator(".my-notes-ai").count() == 1 or "AI" not in box.inner_text(), box.inner_text()[-200:])
    box.scroll_into_view_if_needed()
    run.shot(page, size, "n10-my-notes")
    first = box.locator(".my-notes-list > li").first
    first.get_by_role("button", name="Edit", exact=True).click()
    edit = first.locator("textarea")
    edit.wait_for(timeout=5_000)
    edit.press("Escape")
    page.wait_for_timeout(150)
    check("Escape leaves the edit box and the focus goes back to Edit", first.locator("textarea").count() == 0 and focused() == "Edit", focused())
    first.get_by_role("button", name="Edit", exact=True).click()
    first.locator("textarea").fill(texts[-1] + " Edited.")
    first.locator("textarea").press("Tab")
    page.keyboard.press("Enter")
    first.locator(".my-notes-text", has_text="Edited.").wait_for(timeout=15_000)
    page.wait_for_timeout(250)
    check("Save says its result and the focus goes back to Edit", live() == "Your note was saved." and focused() == "Edit", f"{live()} / {focused()}")
    first.get_by_role("button", name="Edit", exact=True).click()
    first.get_by_role("button", name="Cancel", exact=True).click()
    page.wait_for_timeout(150)
    check("Cancel gives the focus back to Edit", focused() == "Edit", focused())
    first.get_by_role("button", name="Delete", exact=True).click()
    first.get_by_role("button", name="Keep it", exact=True).click()
    page.wait_for_timeout(150)
    check("“Keep it” gives the focus back to Delete", focused() == "Delete", focused())
    if size in CHECKED:
        check("axe: the page with the notes has no serious or critical problem", not (bad := serious(page, source)), bad)
    # the notes of the check are taken away again
    said = ""
    for _ in range(40):
        row = box.locator(".my-notes-list > li", has_text="of the check").first
        if not row.count():
            break
        row.get_by_role("button", name="Delete", exact=True).click()
        row.get_by_role("button", name="Yes, delete it", exact=True).click()
        page.wait_for_timeout(700)
        said = said or live()
    check("Delete says its result, and the focus is on the box's heading", said == "Your note was deleted." and focused() == "My notes", f"{said} / {focused()}")
    check("the notes of the check are gone", box.locator(".my-notes-text", has_text="of the check").count() == 0)


def sheet(page, base: str, size: str, run: Run) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    open_company(page, base)
    opener = page.get_by_role("button", name="Prepare the call", exact=True)
    opener.click()
    drawer = page.get_by_role("dialog", name="Call sheet")
    drawer.wait_for(timeout=30_000)
    foot = drawer.locator(".drawer-foot")
    foot.wait_for(timeout=30_000)
    page.wait_for_timeout(500)
    focused = page.evaluate("() => document.activeElement?.getAttribute('aria-label') || ''")
    check("the drawer opens with the focus on its Close", focused == "Close", focused)
    at = foot.evaluate("(el) => { const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), window: window.innerHeight, cut: el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1, text: el.innerText.trim() }; }")
    check("its last line, the rules' sentence, is drawn whole in the window", at["top"] >= 0 and at["bottom"] <= at["window"] and not at["cut"] and "written rules" in at["text"], str(at))
    body = drawer.locator(".drawer-body")
    check("the step and the records are in it", drawer.locator(".co-sheet-step").count() == 1 and drawer.locator(".tile").count() >= 1)
    download = drawer.get_by_role("link", name="Download the call sheet", exact=True)
    check("Download is the sheet's file", download.count() == 1 and "download=true" in (download.get_attribute("href") or "") and download.get_attribute("download") is not None)
    check("Print is there", drawer.get_by_role("button", name="Print this sheet", exact=True).count() == 1)
    body.evaluate("(el) => el.scrollTo(0, el.scrollHeight)")
    page.wait_for_timeout(200)
    run.shot(page, size, "n9-call-sheet-foot")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check("Escape closes it and gives the focus back to Prepare the call", drawer.count() == 0 and page.evaluate("() => (document.activeElement?.textContent || '').trim()").startswith("Prepare the call"))


def write(page, base: str, size: str, run: Run) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    open_company(page, base, "Hart & Voss Logistics")
    page.get_by_role("button", name="Write back what happened", exact=True).click()
    form = page.locator("form.write-form")
    form.wait_for(timeout=15_000)
    page.wait_for_timeout(600)  # look B: the part opens downward (240 ms), then it is brought into the window
    # the part's own heading (look B: "Write back what happened", beside its Close), and Python's line under it
    seen = page.evaluate("""() => { const at = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return b.top >= 0 && b.bottom <= window.innerHeight; };
        return { box: at('.write-form textarea'), save: at('.write-form button[type=submit]'), head: at('.part:has(.write-form) .part-title') && at('.write-form .write-head') }; }""")
    check("the note box and “Save the note” are in the window together when the form opens", seen["box"] and seen["save"], str(seen))
    head = page.locator(".part:has(.write-form)").get_by_role("heading").first.inner_text().strip()
    # December 5, 2026: Python's line stands behind the ⓘ "About this" in the form's head; a press shows it
    tip = form.locator(".write-head .info-button")
    tip.click()
    about = form.locator(".write-head .info-note").inner_text().strip()
    tip.click()
    mine = page.locator("aside.my-notes")
    other = mine.get_by_role("heading").first.inner_text().strip() if mine.count() else ""
    check("the form is headed with what it is, in other words than “My notes”", bool(head) and bool(about) and head != other and seen["head"], f"{head} / {about} / {other}")
    run.shot(page, size, "n18-write-back")


def marketing(page, base: str, size: str, run: Run, source: str) -> None:
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    page.goto(base + "/marketing", wait_until="domcontentloaded")
    page.locator(".m-tile").first.wait_for(timeout=60_000)
    a11y.settle(page)
    page.wait_for_timeout(300)
    state = page.evaluate("""() => { const all = [...document.querySelectorAll('.m-tile .m-detail')]; const cut = all.filter((el) => el.scrollHeight > el.clientHeight + 1);
        return { all: all.length, cut: cut.length, pressable: cut.filter((el) => el.getAttribute('role') === 'button' && el.tabIndex === 0 && el.getAttribute('aria-expanded') === 'false').length, tooltips: all.filter((el) => el.title).length }; }""")
    check("every explanation that is cut can be pressed, and none is left to a tooltip", state["cut"] > 0 and state["pressable"] == state["cut"] and state["tooltips"] == 0, str(state))
    cut = page.locator(".m-tile .m-detail[aria-expanded='false']")
    first = cut.first
    first.scroll_into_view_if_needed()
    run.shot(page, size, "n11-marketing-cut")
    first.click()
    page.wait_for_timeout(150)
    opened = page.locator(".m-tile .m-detail[aria-expanded='true']").first
    whole = opened.evaluate("(el) => el.scrollHeight <= el.clientHeight + 1")
    check("a click opens the explanation in full", page.locator(".m-tile .m-detail[aria-expanded='true']").count() == 1 and whole)
    run.shot(page, size, "n11-marketing-open")
    opened.press("Enter")
    page.wait_for_timeout(150)
    check("Enter closes it again", page.locator(".m-tile .m-detail[aria-expanded='true']").count() == 0)
    second = page.locator(".m-tile .m-detail[aria-expanded='false']").nth(1)
    second.focus()
    page.keyboard.press("Space")
    page.wait_for_timeout(150)
    check("from the keyboard: Tab reaches it and Space opens it", page.locator(".m-tile .m-detail[aria-expanded='true']").count() == 1)
    if size in CHECKED:
        check("axe: Marketing has no serious or critical problem", not (bad := serious(page, source)), bad)


def sideways(page, base: str, size: str, run: Run, source: str, address: str, name: str, ready: str) -> None:
    """NEW-1 (the final browser check): a table that scrolls sideways is a named Tab stop the arrows can scroll, and one
    that fits is no stop (on Overview the stage table has a column for each review date once weeks are added)."""
    check = lambda what, ok, more="": run.check(size, what, ok, more)  # noqa: E731
    page.goto(base + address, wait_until="domcontentloaded")
    page.locator(ready).first.wait_for(timeout=60_000)
    a11y.settle(page)
    page.wait_for_timeout(300)
    boxes = page.evaluate("""() => [...document.querySelectorAll('.table-scroll')].map((el) => ({ scrolls: el.scrollWidth > el.clientWidth + 1, stop: el.tabIndex >= 0,
        name: el.getAttribute('aria-label') || '', role: el.getAttribute('role') || '', over: el.scrollWidth - el.clientWidth }))""")
    wide = [box for box in boxes if box["scrolls"]]
    check(f"{name}: a table that fits is no Tab stop ({len(boxes) - len(wide)} of {len(boxes)} fit)", bool(boxes) and not [box for box in boxes if box["stop"] and not box["scrolls"]], str(boxes))
    if wide:
        check(f"{name}: each table that scrolls sideways ({len(wide)}) is a named Tab stop", all(box["stop"] and box["name"] and box["role"] in ("region", "group") for box in wide), str(wide))
        first = page.locator(".table-scroll[tabindex='0']").first
        if first.count():
            first.focus()
            page.keyboard.press("ArrowRight")
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(300)
            check(f"{name}: the arrows scroll it (“{first.get_attribute('aria-label')}”)", first.evaluate("(el) => el.scrollLeft") > 0)
            first.scroll_into_view_if_needed()
            run.shot(page, size, f"new1-{name.lower()}-scrolled")
    else:
        print(f"note  {size}  {name}: no table scrolls sideways at this size on this copy", flush=True)
    found = a11y.axe_on(page, source)
    bad = "; ".join(f"{item['id']}: {item['nodes'][0]['target'] if item['nodes'] else ''}" for item in found if item["impact"] in a11y.SERIOUS)
    check(f"axe: {name} has no serious or critical problem", not bad, bad)
    twice = [item["id"] for item in found if item["id"] == "landmark-unique"]
    check(f"axe: {name} has no two parts of one name (landmark-unique)", not twice)
    page.evaluate("window.scrollTo(0, 0)")
    run.shot(page, size, f"new1-{name.lower()}", full=True)


def pipeline(page, base: str, size: str, run: Run) -> None:
    page.goto(base + "/pipeline", wait_until="domcontentloaded")
    page.locator(".pl-line").first.wait_for(timeout=60_000)
    a11y.settle(page)
    # look B (web/src/pages/pipeline/): the head's cells, and each line's step (its words, without the cell's padding)
    found = page.evaluate("""() => { const head = [...document.querySelectorAll('.pl-head > [role="columnheader"]')].map((cell) => [cell.textContent.trim(), Math.round(cell.getBoundingClientRect().width)]);
        const lines = [...document.querySelectorAll('.pl-line .pl-st')].map((cell) => Math.round(cell.getBoundingClientRect().height / parseFloat(getComputedStyle(cell).lineHeight)));
        return { head, most: Math.max(...lines), wider: document.documentElement.scrollWidth - window.innerWidth }; }""")
    widest = max(found["head"], key=lambda cell: cell[1])[0] if found["head"] else ""
    run.check(size, "Pipeline: the Next step is the widest column", widest == "Next step", str(found["head"]))
    run.check(size, "Pipeline: no step takes more than three lines, and nothing is wider than the window", found["most"] <= 3 and found["wider"] <= 0, str(found))
    run.shot(page, size, "n26-pipeline")
    # December 1, 2026: a stage in the strip is a button. Pressed, only that stage's companies are listed and the page says
    # how many; pressed again, every stage. Pointing at a company lights its stage in the strip. The change chip under a
    # name stays inside its column.
    every = page.locator(".pl-line").count()
    over = page.evaluate("""() => [...document.querySelectorAll('.move-chip')].filter((chip) => chip.getBoundingClientRect().right > chip.closest('.pl-c').getBoundingClientRect().right + 1).length""")
    run.check(size, "Pipeline: each change chip stays inside the Company column", over == 0, f"{over} run over")
    line = page.locator(".pl-line").nth(1)
    line.hover()
    page.wait_for_timeout(200)
    lit = page.evaluate("() => document.querySelector('.pl-sg[data-hot]')?.getAttribute('data-stage') || ''")
    its = line.locator(".sg-chip").first.get_attribute("data-stage") or ""
    run.check(size, "Pipeline: pointing at a company lights its stage in the strip", bool(lit) and lit == its, f"lit {lit!r}, the line's {its!r}")
    press = page.locator(".pl-sg-press").nth(0)
    label = press.get_attribute("title") or ""  # what the press does; the button's name is its count and stage, as drawn
    want = int(label.split()[2]) if label.startswith("Show the ") else -1
    press.click()
    page.wait_for_function("(want) => document.querySelectorAll('.pl-line').length === want && document.querySelector('.pl-stage-on')", arg=want, timeout=30_000)
    said = page.locator(".pl-stage-on").inner_text()
    run.check(size, "Pipeline: a stage pressed lists only its companies and says how many", press.get_attribute("aria-pressed") == "true" and said.startswith(f"{want} "), f"{label} / {said!r}")
    press.click()
    page.wait_for_function("(every) => document.querySelectorAll('.pl-line').length === every && !document.querySelector('.pl-stage-on')", arg=every, timeout=30_000)
    run.check(size, "Pipeline: pressed again, every stage is listed", page.locator(".pl-line").count() == every and press.get_attribute("aria-pressed") == "false", str(every))


def main(argv: list[str] | None = None) -> int:
    person, passcode = a11y.demo_sign_in()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("url")
    parser.add_argument("--shots")
    parser.add_argument("--only", default=",".join(PARTS))
    parser.add_argument("--axe", default=str(a11y.AXE))
    parser.add_argument("--other", help='an account leader who may not read the handover page, "Name:passcode"')
    parser.add_argument("--management", help='a person who sees Marketing, "Name:passcode" (the check of N11)')
    parser.add_argument("--cover", help='a colleague who covers the leader on that copy, "Name:passcode"')
    args = parser.parse_args(argv)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("This needs Playwright: run it with /usr/local/bin/python3 and PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers.")
    source = Path(args.axe).read_text(encoding="utf-8")
    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    base = args.url.rstrip("/")
    only = [part.strip() for part in args.only.split(",") if part.strip()]
    run = Run(shots)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()

        def signed_in(size: str, who: str, code: str):
            width, height = SIZES[size]
            context = browser.new_context(viewport={"width": width, "height": height})
            a11y.themed(context)
            context.grant_permissions(["clipboard-read", "clipboard-write"])
            page = context.new_page()
            a11y.sign_in(page, base, who, code)
            return page

        for size in SIZES:
            page = signed_in(size, person, passcode)
            if "handover" in only:
                handover(page, base, size, run, source)
            if "way" in only and size in CHECKED:
                way(page, base, size, run, source)
            if "email" in only and size in CHECKED:
                email(page, base, size, run)
            if "notes" in only:
                notes(page, base, size, run, source)
            if "sheet" in only:
                sheet(page, base, size, run)
            if "write" in only and size in CHECKED:
                write(page, base, size, run)
            if "pipeline" in only and size in CHECKED:
                pipeline(page, base, size, run)
            page.context.close()
            if args.management:
                page = signed_in(size, *args.management.split(":", 1))
                if size in CHECKED:
                    marketing(page, base, size, run, source)
                sideways(page, base, size, run, source, "/overview", "Overview", ".stage-history")
                sideways(page, base, size, run, source, "/marketing", "Marketing", ".m-tile")
                page.context.close()
            if "handover" in only and size in CHECKED:
                leader = person.split(" ")[0].lower()
                if args.other:
                    page = signed_in(size, *args.other.split(":", 1))
                    refused(page, base, size, run, leader)
                    page.context.close()
                if args.cover:
                    page = signed_in(size, *args.cover.split(":", 1))
                    covering(page, base, size, run)
                    page.context.close()
        browser.close()
    print("Every check passed." if not run.failed else f"{len(run.failed)} failed: " + "; ".join(run.failed))
    return 1 if run.failed else 0


if __name__ == "__main__":
    sys.exit(main())
