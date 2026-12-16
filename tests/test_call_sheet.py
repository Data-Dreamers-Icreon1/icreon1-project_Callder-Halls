"""Prepare the call: one page that holds only what the company's page already shows. No AI, no decision."""

from __future__ import annotations

import html
import re

from dashboard import call_sheet, queries

LAST = "2026-11-11"


def _row(conn, name: str, review: str = LAST) -> dict:
    return next(row for row in queries.pipeline_rows(conn, review) if row["account_name"] == name)


def test_the_sheet_holds_what_the_page_shows_and_nothing_else(messy):
    row = _row(messy, "ABC Corp")
    sheet = call_sheet.content(messy, row, LAST)
    rec = messy.execute("SELECT title, who, channel, reason FROM recommendations WHERE account_id = ? AND review_date = ?", (row["account_id"], LAST)).fetchone()
    # the step, the person and the reason are the playbook's own words
    assert (sheet["step"], sheet["who"], sheet["channel"], sheet["why"]) == (rec["title"], rec["who"], rec["channel"], rec["reason"])
    assert sheet["state"] == ["Proposal", "Progressing", "High confidence", "Act"]  # Today's word, as the label on the company's page
    # the records behind the step are the ones "How we got here" shows for the next step
    behind = queries.trace(messy, row["account_id"], LAST)["action"]["records"]
    assert [(fact["when"], fact["what"]) for fact in sheet["facts"]] == [(record["when"], record["label"]) for record in behind]
    assert [fact["when"] for fact in sheet["facts"]] == ["June 1, 2026", "October 20, 2026"]
    # the questions are the page's open questions, in the page's order, without a rule code
    asked = [item["text"] for item in queries.statements(messy, row["account_id"], LAST) if item["kind"] == "UNKNOWN"]
    assert sheet["questions"] and len(sheet["questions"]) + len(sheet["not_known"]) == len(dict.fromkeys(asked))
    assert "Who else is in the process?" in sheet["questions"] and not any("UNK-" in question for question in sheet["questions"])
    # a statement of what is not on the file is not a question: it has no tick box (the tester's finding 23); it is
    # listed apart, in its own words, and nothing is dropped
    stated = "Reporting lines inside this company are not on the file. They are not estimated."
    assert all("?" in question for question in sheet["questions"]) and sheet["not_known"] == [stated] and sheet["not_known_title"] == "Also not known"
    drawn = call_sheet.build(messy, row, LAST)
    ticked = re.search(r'<ul class="ask">(.*?)</ul>', drawn, re.S).group(1)
    assert "Who else is in the process?" in ticked and "Reporting lines" not in ticked
    assert drawn.count(stated) == 1 and f'<p class="soft" style="margin:10px 0 2px">Also not known</p><ul><li class="soft">{stated}</li>' in drawn
    # the decision makers known by this date, and the three newest messages with how each was read
    people = [person["person_name"] for person in queries.contacts(messy, row["account_id"], LAST) if person["decision_maker"]]
    assert [person["name"] for person in sheet["people"]] == people and "Jordan Hale" in people
    assert [message["when"] for message in sheet["messages"]] == ["October 22, 2026", "August 21, 2026", "June 5, 2026"]
    assert [message["tone"] for message in sheet["messages"]] == ["Mixed", "Positive", "Positive"]
    assert sheet["tone_summary"] == "Tone: positive, cooling. 4 texts were read." and sheet["tone_caveat"] == "A reading of the words, not evidence."


def test_the_page_is_plain_and_says_what_it_is(messy):
    row = _row(messy, "ABC Corp")
    page = call_sheet.build(messy, row, LAST, prepared_for="Daniel Reyes")
    text = html.unescape(re.sub(r"<style>.*?</style>", "", page, flags=re.DOTALL))
    assert "<h1>ABC Corp</h1>" in page and "Prepared for <b>Daniel Reyes</b>" in page and "As of <b>November 11, 2026</b>" in page
    assert "Offer the General Counsel a walkthrough of the terms." in text
    assert "It was put together by written rules, not by AI, and it decides nothing." in text
    assert "What happened on the call" in text
    # no rule code, no AI draft, no score and no forecast words on the sheet
    for words in ("A5", "STG-", "UNK-", "CONF-", "Inferred (", "Draft:", "Why this step, in plain words", "attention points", "probab", "forecast"):
        assert words not in text, words
    # the only script is the Print button's one line; nothing is loaded from anywhere
    assert "<script" not in page and "http" not in page and page.count("onclick=") == 1
    assert call_sheet.file_name("Hart & Voss Logistics", LAST) == "Call-sheet-Hart-Voss-Logistics-2026-11-11.html"
    # N9: in the company's page the sheet sits in a closed frame; that copy alone tells the page how tall it is (one
    # number), so the frame is made as tall as the sheet and its last lines are not cut
    in_frame = call_sheet.framed(page)
    assert in_frame.count("<script") == 1 and in_frame.replace(call_sheet.TELLS_HEIGHT + "\n", "") == page
    assert "postMessage({calder_sheet_height:" in call_sheet.TELLS_HEIGHT and "http" not in call_sheet.TELLS_HEIGHT and "fetch" not in call_sheet.TELLS_HEIGHT


def test_the_sheet_follows_the_review_date(messy):
    early = "2025-05-12"
    sheet = call_sheet.content(messy, _row(messy, "ABC Corp", early), early)
    # nobody and nothing from later than that date
    assert "Jordan Hale" not in [person["name"] for person in sheet["people"]]
    assert "Offer the General Counsel a walkthrough of the terms." != sheet["step"]
    page = call_sheet.build(messy, _row(messy, "ABC Corp", early), early)
    assert "2026" not in html.unescape(re.sub(r"<style>.*?</style>", "", page, flags=re.DOTALL))


def test_a_signed_company_has_no_call_questions_and_text_from_a_file_stays_text(messy):
    signed = messy.execute(
        "SELECT a.account_name FROM account_assessments s JOIN accounts a ON a.account_id = s.account_id WHERE s.review_date = ? AND s.stage = 'Signed Agreement' ORDER BY 1",
        (LAST,),
    ).fetchone()[0]
    sheet = call_sheet.content(messy, _row(messy, signed), LAST)
    assert sheet["questions"] == [] and sheet["channel"] == ""
    assert "No open question is on the page for this company." in call_sheet.build(messy, _row(messy, signed), LAST)
    row = dict(_row(messy, "ABC Corp"))
    row["account_name"] = 'Evil <script>alert(1)</script> & "Co"'
    row["reason"] = "<img src=x onerror=alert(1)>"
    page = call_sheet.build(messy, row, LAST, prepared_for="<b>x</b>")
    assert "<script" not in page and "<img" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page and "Prepared for <b>&lt;b&gt;x&lt;/b&gt;</b>" in page


def test_daniel_presses_prepare_the_call_on_the_company_he_has_open(built, app_as):
    at = app_as("daniel", page="Account")
    assert at.session_state["account"] == "ABC Corp"
    assert not at.get("download_button")
    press = next(button for button in at.main.button if button.label == "Prepare the call")
    press.click().run()
    assert not at.exception
    save = at.get("download_button")
    assert len(save) == 1 and save[0].label == "Download the call sheet"
    said = html.unescape("\n".join(row.value for row in at.main.caption))
    assert "One page with what this page shows on this date. Print it from inside the sheet, or download it." in said
    # it is one of three actions in a row; pressing it again puts the sheet away
    assert [button.label for button in at.main.button if button.key and button.key.startswith("act_")] == ["Prepare the call", "Ask AI", "Write back what happened"]
    next(button for button in at.main.button if button.key == "act_call").click().run()
    assert not at.get("download_button")
    next(button for button in at.main.button if button.key == "act_call").click().run()
    assert len(at.get("download_button")) == 1
    # opening another company puts the sheet away: it is always for the company on the page
    next(box for box in at.main.selectbox if box.label == "Company").set_value("Nimblepath Software").run()
    assert not at.get("download_button")


def test_the_sheet_as_data_says_what_the_sheet_that_prints_says(messy):
    """Look B draws the call sheet itself, as a drawer (dashboard/views/sheet.py, GET /api/accounts/<id>/sheet). The
    data holds what the sheet that prints holds, in the same words, so every title and line of it is on the printed
    sheet; beside them the same thing in a few words (the short titles, where a record came from, the day, "1 note",
    "Written rules, not AI. It decides nothing."). Nothing is added: no score, no rule code, no judgement."""
    import json

    from dashboard.views import sheet

    def text_of(page: str) -> str:
        body = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S)
        return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())

    def said(words: str, printed: str) -> bool:
        return " ".join(words.split()) in printed

    for name in ("ABC Corp", "Hart & Voss Logistics", "Golden Line Bank", "Brightspan Utilities", "Drumlin Foods"):
        row = _row(messy, name)
        data = sheet.page(messy, row, LAST, prepared_for="Daniel Reyes", cover=["Covering for Daniel Reyes until December 14, 2026"])
        printed = text_of(call_sheet.build(messy, row, LAST, prepared_for="Daniel Reyes", cover=["Covering for Daniel Reyes until December 14, 2026"]))
        held = call_sheet.content(messy, row, LAST)
        long_words = [
            data["title"], data["company"], data["state_line"], data["firm"], data["prepared"], *data["cover"], data["as_of"], data["print"]["label"],
            data["step"]["label"], data["step"]["step"], data["step"]["why"], data["step"]["who"],
            data["records"]["title"], *[item["line"] for item in data["records"]["items"]], *[item["quote"] for item in data["records"]["items"]], *[item["basis"] for item in data["records"]["items"]],
            data["records"]["more"], data["records"]["empty"],
            data["questions"]["title"], *data["questions"]["items"], data["questions"]["empty"], data["questions"]["also_title"], *data["questions"]["also"],
            data["people"]["title"], *[f"{person['name']} · {person['role']}" for person in data["people"]["items"]], data["people"]["more"], data["people"]["empty"],
            data["messages"]["title"], *[item["line"] for item in data["messages"]["items"]], *[item["body"] for item in data["messages"]["items"]], data["messages"]["empty"],
            data["messages"]["summary"], data["messages"]["caveat"], data["write"]["title"], data["foot"], data["rules"],
        ]
        missing = [words for words in long_words if words and not said(words, printed)]
        assert not missing, (name, missing)
        # the same items as the sheet, in its order
        assert [(item["when"], item["what"]) for item in data["records"]["items"]] == [(fact["when"], fact["what"]) for fact in held["facts"]]
        assert data["questions"]["items"] == held["questions"] and data["questions"]["also"] == held["not_known"] and data["state"] == [part for part in held["state"] if part]
        assert [person["name"] for person in data["people"]["items"]] == [person["name"] for person in held["people"]]
        # the short words rest on the long ones
        assert data["questions"]["notes"] == len(held["not_known"]) and data["questions"]["notes_label"] == ("1 note" if len(held["not_known"]) == 1 else f"{len(held['not_known'])} notes" if held["not_known"] else "")
        for item in data["records"]["items"]:
            assert item["basis_short"] and len(item["basis_short"]) <= len(item["basis"]) and item["icon"]
        for item in [*data["records"]["items"], *data["messages"]["items"]]:
            # "Jun 1" of "June 1, 2026"; a day of another year than the review date's says its year ("Oct 21, 2025")
            month, day, *year = item["when_short"].replace(",", "").split()
            assert item["when"].startswith(month) and f" {day}," in item["when"]
            assert year == ([] if item["when"].endswith(LAST[:4]) else [item["when"][-4:]])
        for item in data["messages"]["items"]:
            assert not item["who"] or f"({item['who']})" in item["by"]
            assert item["tone_kind"] in ("good", "bad", "warn", "")
        assert (data["short"], data["print"]["short"], data["download"]["short"], data["questions"]["short"], data["records"]["short"]) == ("Call sheet", "Print", "Download", "To confirm", "The records")
        assert data["rules_short"] == "Written rules, not AI. It decides nothing." and data["rules"] in data["foot"]
        assert data["as_of"] == "As of November 11, 2026" and data["as_of_short"] == "Nov 11, 2026" and data["need"]["word"] == data["state"][-1]
        # no score, no rule code and no word of forecast, as on the sheet that prints
        text = json.dumps(data)
        assert not re.search(r"\b(STG|TRD|CONF|INS|UNK|INF)-[A-Z]", text) and "priority" not in text and "attention points" not in text and "chance" not in text
    abc = sheet.page(messy, _row(messy, "ABC Corp"), LAST)
    assert abc["prepared"] == "" and abc["own"] is None and abc["step"]["step_short"] == "Walk the GC through the terms"
    assert [(item["line"], item["basis_short"]) for item in abc["records"]["items"]][0][0] == "June 1, 2026 · " + abc["records"]["items"][0]["what"]
    # a company that signed has no question to confirm, and says so in the sheet's own words
    signed = sheet.page(messy, _row(messy, "Brightspan Utilities"), LAST)
    assert signed["questions"]["items"] == [] and signed["questions"]["empty"] == "No open question is on the page for this company."
