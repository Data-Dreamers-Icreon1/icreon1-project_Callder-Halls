"""What Daniel's week showed on the pages (the exploratory tester, November 28, 2026): the parts of each fix that can be
held without a browser. The pages themselves are played in Chromium by tests/browser/pages.py (not collected here)."""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web" / "src"


def _source(name: str) -> str:
    """A page's source without its comments."""
    text = (WEB / name).read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


def test_background_and_proof_draws_a_panel_for_every_tab_python_can_send():
    """N2: the tab "Way of working" opened an empty panel, because the page drew panels 0 to 10 by their place. The page
    now picks each panel by Python's key, and has one for every key proof.py can send; the tabs are ui/Tabs (A12: one
    Tab stop, the arrows move between them)."""
    from dashboard.views import proof

    page = _source("Proof.tsx")
    for key in [*proof.KEYS, proof.WAY_KEY]:
        assert f'keys[tab] === "{key}"' in page, key
    # ten since December 1, 2026: the Forecast left the tabs for the actions at the top, and the page draws it there
    assert len(proof.KEYS) == 10 and "forecast" not in proof.KEYS and proof.WAY_KEY == "way"
    assert 'open === "forecast"' in _source("Account.tsx") and "export function ForecastPart" in page
    assert "<Tabs " in page and 'role="tab"' not in page
    tabs = _source("ui/Tabs.tsx")
    assert "tabIndex={tab.key === chosen ? 0 : -1}" in tabs and "ArrowRight" in tabs


def test_my_notes_never_scroll_inside_the_page_and_stand_where_they_are_drawn():
    """N10 and A8: the list of My notes had a height of its own and scrolled inside the page's scroll, cutting a note
    in half; and on a narrow window CSS `order` drew the box under the step's actions while the page still held it
    before them. The list has no height or scroll of its own, no rule reorders the box for a narrow window (the page
    moves it there itself, MyNotes.tsx), and the page marks the place right after the actions."""
    css = _source("styles/my-notes.css")
    assert "max-height" not in css and "overflow-y" not in css
    narrow = css[css.index("@media (max-width: 900px)") :]
    assert "order:" not in narrow
    part = _source("ui/MyNotes.tsx")
    assert "(max-width: 900px)" in part and "export function MyNotesUnder" in part and "ai_line &&" not in part
    page = _source("Account.tsx")
    # look B: the box stands beside the step, and in the page itself it comes after the step's actions at every width
    assert page.index("<Actions") < page.index("<MyNotes ") < page.index("<EmailDraft ") and "<MyNotesUnder" not in page


def test_marketing_never_leaves_the_rest_of_a_sentence_to_a_tooltip():
    """N11: 23 explanations on Marketing ended in "…" and the rest was only in a tooltip under the pointer. A line that
    is cut is now pressed open (a click, Enter or Space) and no tile's sentence is put in a title."""
    page = _source("pages/marketing/index.tsx")
    assert "title={item.detail}" not in page
    assert "aria-expanded={press ? open : undefined}" in page and 'event.key !== "Enter" && event.key !== " "' in page
    assert '[aria-expanded="true"]' in _source("pages/marketing/marketing.css")


def test_pipelines_widest_column_is_the_next_step_for_every_count_of_columns():
    """N26: Pipeline's widest track was its eighth, which is Days quiet on the React page; the Next step, the tenth,
    wrapped to four or five lines at 1280x720. Look B (November 30, 2026) draws the table in web/src/pages/pipeline/,
    the trend over the confidence in one track: for each number of columns Python can send (ten, with Account leader,
    with From your files) and at both widths of the table, the Next step's track (the ninth) has the largest share and
    the largest least width, and the line ends in the Open's own track."""
    from dashboard.views import pipeline

    assert pipeline.COLUMNS.index("Next step") == 9 and len(pipeline.COLUMNS) == 10
    css = _source("pages/pipeline/pipeline.css")
    templates = re.findall(r"--pl-cols: ([^;]+);", css)
    assert len(templates) == 6, templates
    for tracks in templates:
        found = re.findall(r"minmax\((\d+)px, ([\d.]+)fr\)|(\d+)px", tracks)
        least = [int(low or fixed) for low, _share, fixed in found]
        shares = [float(share) if share else 0.0 for _low, share, _fixed in found]
        assert len(found) in (10, 11, 12) and tracks.strip().endswith("28px"), tracks
        assert shares.index(max(shares)) == 8 and least.index(max(least)) == 8, tracks
    assert 'import "./pipeline.css";' in _source("pages/pipeline/index.tsx")


def test_a_table_that_can_scroll_sideways_can_be_reached_with_the_keyboard():
    """NEW-1 (the final browser check, November 28, 2026): once weeks are added, Overview's stage table has a column
    for each review date and scrolls sideways at 1280x720 and 390x844, in a plain box no key could reach (axe:
    scrollable-region-focusable; the last heading was cut). Every such box on the pages is now the shared
    ui/ScrollRegion (a named Tab stop while it scrolls, as For the partners already had): no page draws the plain
    box itself."""
    plain = 'className="table-scroll"'
    drawn = [path for path in sorted(WEB.rglob("*.tsx")) if plain in _source(str(path.relative_to(WEB)))]
    assert [path.name for path in drawn] == ["ScrollRegion.tsx"]
    for name, count in (("pages/overview/index.tsx", 2), ("pages/marketing/index.tsx", 2), ("Proof.tsx", 1), ("pages/partners/index.tsx", 2)):
        page = _source(name)
        assert page.count("<ScrollRegion name={") == count == page.count("</ScrollRegion>"), name
    region = _source("ui/ScrollRegion.tsx")
    assert 'tabIndex: 0, role, "aria-label": name' in region and 'role = "region"' in region and "scrollWidth > el.clientWidth" in region
    # on Overview each table stands in a section its heading already names: the box is a group there, so the page
    # has no two regions of one name (axe: landmark-unique)
    assert _source("pages/overview/index.tsx").count('<ScrollRegion name={') == _source("pages/overview/index.tsx").count(' role="group">') == 2


def test_the_voice_notes_answer_brings_the_whole_form_into_view():
    """NEW-5 (the final browser check): the first press of "Speak the note" draws a sentence that makes the form
    taller, and "Save the note" was cut by the window's foot at 1280x720 and 1440x900. The answer now brings the form
    it stands in into view whole (tests/browser/voice.py measures it in Chromium)."""
    part = _source("ui/VoiceNote.tsx")
    assert 'part.closest("form")' in part and "window.innerHeight ? form : part" in part
    assert 'whole.scrollIntoView({ block: "nearest"' in part
