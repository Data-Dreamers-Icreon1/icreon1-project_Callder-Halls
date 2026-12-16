"""The look of the dashboard: one style sheet, two typefaces that come with the dashboard itself, and nothing
fetched from the internet, so the pages look the same in a room with no connection."""

from __future__ import annotations

import html
import re
from pathlib import Path

from dashboard import ui


def test_the_style_sheet_fetches_nothing_from_the_internet():
    css = ui.CSS
    assert "@import" not in css and "<link" not in css
    # the only pictures are drawn inside the style sheet itself
    for match in re.finditer(r"url\(", css):
        rest = css[match.end() : match.end() + 40]
        assert rest.startswith(('"data:image/svg+xml,', "%23")), rest
    assert not re.findall(r"https?://(?!www\.w3\.org/2000/svg)", css)


def test_the_six_pencils_are_the_same_in_the_settings_and_in_the_react_pages_tokens():
    """The build specification, decision 24 and section 4.2: Today's six attention colours are written twice, in
    config/today.yaml (the Streamlit backup and the handover sheet read them) and in web/src/styles/tokens.css (the
    React pages, --mark-act to --mark-rest). They must not part ways: a mark always means one of Today's words."""
    import pytest

    from calder_abm.config_loader import load_all
    from calder_abm.paths import PROJECT

    colours = load_all()["today"]["my_monday"]["colours"]
    assert set(colours) == {"act", "push", "find", "last_call", "changed", "rest"}
    assert all(re.fullmatch(r"#[0-9a-f]{6}", str(value)) for value in colours.values()), colours
    tokens = PROJECT / "web" / "src" / "styles" / "tokens.css"
    if not tokens.exists():
        pytest.skip("web/src/styles/tokens.css comes with the foundation package (F); until then there is one file to compare")
    css = tokens.read_text(encoding="utf-8")
    found = {key: re.search(rf"--mark-{key.replace('_', '-')}:\s*(#[0-9a-fA-F]{{6}})\s*;", css) for key in colours}
    assert all(found.values()), [key for key, match in found.items() if not match]
    assert {key: match.group(1).lower() for key, match in found.items()} == colours


def test_both_typefaces_come_with_the_dashboard():
    """The serif is named first in one setting, and the files for it are in the installed dashboard package:
    if an upgrade ever drops them, this fails here and not in front of an audience."""
    import streamlit

    serif = re.search(r"--ch-serif: ([^;]+);", ui.CSS).group(1)
    assert serif.startswith('"Source Serif Pro", ') and serif.endswith("serif")
    media = Path(streamlit.__file__).parent / "static" / "static" / "media"
    names = [path.name for path in media.glob("*.woff2")]
    for face in ("SourceSerifPro-SemiBold.", "SourceSerifPro-Italic.", "SourceSansPro-Regular.", "SourceSansPro-SemiBold."):
        assert any(name.startswith(face) for name in names), face
    # every other rule names the serif through that one setting
    assert not re.findall(r"font-family: (?!var\(--ch-serif\)|inherit)[^;]*serif", ui.CSS.replace(serif, ""))


def test_movement_and_focus_respect_the_person():
    css = ui.CSS
    # the marks of the week draw in once; a person who asked for less movement gets none
    assert "@keyframes ch-rise" in css
    assert re.search(r"@media \(prefers-reduced-motion: reduce\) \{ \.ch-week \.m i \{ animation: none; \} \}", css)
    # a key press shows where it is
    assert ":focus-visible { outline: 2px solid" in css


def test_the_four_answers_are_shown_only_on_the_one_user_sign_in(built, monkeypatch):
    """With every kind of user offered, the screen says what each of them sees and leaves the account leader's
    four questions out."""
    from streamlit import config
    from streamlit.testing.v1 import AppTest

    from calder_abm.paths import PROJECT

    monkeypatch.setenv("CALDER_SIGN_IN", "all")
    config.get_config_options(options_from_flags={"global.developmentMode": False})
    at = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
    page = html.unescape("\n".join(row.value for row in list(at.main.markdown) + list(at.main.caption)))
    assert not at.exception and len(at.selectbox[0].options) == 7
    assert 'class="ch-four"' not in page and "Who do I call?" not in page
    assert "Each person sees only what their work needs" in page


def test_every_class_the_pages_use_has_its_style():
    """A page names a look by a class beginning with ch-. Each one that is used is written in the style sheet,
    so a rule cannot go missing without this saying so. (A few are only marks for the tests and the layout.)"""
    from calder_abm.paths import PROJECT

    marks = {"ch-days", "ch-day", "ch-ai", "ch-written", "ch-files", "ch-tone", "ch-trace", "ch-chart"}
    used = set()
    for path in [PROJECT / "app.py", *sorted((PROJECT / "dashboard").glob("*.py"))]:
        text = path.read_text(encoding="utf-8")
        for classes in re.findall(r'class="([^"{}]*)', text):
            used |= {name for name in classes.split() if name.startswith("ch-")}
    styled = set(re.findall(r"\.(ch-[a-z0-9-]+)", ui.CSS))
    missing = sorted(used - styled - marks)
    assert not missing, missing
    assert len(used) > 40


def test_the_pipeline_is_a_table_with_every_column_on_the_page(built, app_as, pipeline_table):
    """No grid that scrolls sideways and no column of tick boxes: each company is one line whose words wrap,
    with every heading's value in it and an Open button that opens that company."""
    at = app_as("daniel", page="Pipeline")
    assert not at.main.dataframe
    table = pipeline_table(at)
    assert list(table.columns) == ["Company", "Stage", "Attention points", "Trend", "Confidence", "Attention", "Tone", "Next step"]
    assert len(table) == 30 and list(table["Attention points"]) == sorted(table["Attention points"], reverse=True)
    first = table.iloc[0]
    assert first["Company"] == "ABC Corp" and first["Stage"] == "Proposal" and first["Attention"] == "Act now"
    assert first["Next step"] == "Offer the General Counsel a walkthrough of the terms."
    # the headings once, above the lines, in the same order
    head = next(html.unescape(row.value) for row in at.main.markdown if 'class="ch-prow ch-phead' in row.value)
    assert re.findall(r'<span class="c"[^>]*>([^<]+)</span>', head) == list(table.columns)
    # words wrap inside a column and the page is never wider than the window
    assert re.search(r"\.ch-prow \.c \{ min-width: 0; overflow-wrap: break-word; \}", ui.CSS)
    # one Open button for each company, and it opens that company
    opens = [button for button in at.main.button if button.label == "Open"]
    assert len(opens) == 30
    opens[0].click().run()
    assert not at.exception and at.session_state["page"] == "Account" and at.session_state["account"] == "ABC Corp"
    # the search and the switch still narrow the lines
    at = app_as("daniel", page="Pipeline")
    next(box for box in at.main.text_input if box.label == "Search companies").set_value("bank").run()
    found = pipeline_table(at)
    assert len(found) >= 2 and all("bank" in name.lower() for name in found["Company"])
    assert len([button for button in at.main.button if button.label == "Open"]) == len(found)


def test_the_pages_are_a_menu_and_signing_out_is_a_quiet_link(built, app_as):
    """The sidebar: the pages are one menu with no round marks to tick, signing out is a link beside the name,
    and a file of one's own is folded under the week's data package."""
    at = app_as("daniel")
    assert list(at.sidebar.radio[0].options) == ["Today", "Pipeline", "Account", "For the partners"]
    css = ui.CSS
    assert '.st-key-page [role="radiogroup"] > label > div:first-child { display: none; }' in css  # the round mark
    assert '.st-key-page [role="radiogroup"] > label:has(input:checked)' in css and ".st-key-sign_out button" in css
    assert next(button.label for button in at.sidebar.button) == "Sign out"
    folded = [box.label for box in at.sidebar.expander]
    assert folded[0] == "Add a file of your own" and "How it works" in folded
    assert len(at.sidebar.get("file_uploader")) == 1
