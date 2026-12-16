"""A company's page through the service: its labels and next step, the three actions, Write back, Ask AI with a saved
answer and no key, and the call sheet. No network: the test client talks to the service in this process."""

from __future__ import annotations

import html
import re
import warnings

import pytest

from dashboard import access
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(client) -> dict[str, str]:
    return {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}


def test_the_company_page_says_what_the_dashboard_says(built, app_as):
    client = _signed_in("daniel")
    choice = client.get("/api/accounts").json()
    ids = {item["name"]: item["id"] for item in choice["companies"]}
    assert len(ids) == 30 and choice["first"] == ids["ABC Corp"]
    page = client.get(f"/api/accounts/{ids['ABC Corp']}").json()
    # the named story: ABC Corp on November 11, 2026 is Proposal, Progressing, High confidence, Act now, and the step is A5.
    # What it needs is said in Today's word with its kind, as on every page; the rules' own label is in the proof
    # (the build specification, decision 23 and section 4.3)
    assert page["review"] == "2026-11-11" and [chip["text"] for chip in page["chips"]][:4] == ["Proposal", "Progressing", "High confidence", "Act"]
    assert page["chips"][3] == {"text": "Act", "kind": "act", "look": "bad", "part": "need"}
    assert page["labels"] == {
        "back": "Back to Today",
        "date": "Review date",
        "before": "The review date before",
        "after": "The review date after",
        "close": "Close",
        "questions": "Questions to confirm before you call",
        "next": "Next step",
        "proof": "Background and proof",
    }
    # ABC Corp has an open sale, so the leader's way is an eleventh tab after Marketing spend (key "way"); the Forecast is
    # not a tab since December 1, 2026: it is the last action at the top of the page
    assert page["proof_label"] == "Time line, People, Tone and 8 more"  # the Forecast left the tabs on December 1, 2026
    proof = client.get(f"/api/accounts/{ids['ABC Corp']}/proof").json()
    assert proof["keys"] == ["time_line", "people", "tone", "priority", "how", "history", "deals", "facts", "team", "spend", "way"]
    assert len(proof["keys"]) == len(proof["tabs"]) and all(key in proof for key in proof["keys"]) and proof["tabs"][-1] == "Way of working"
    assert proof["way"]["title"] == "How Daniel works" and proof["way"]["open"] and not proof["way"]["empty"]
    # a company with nothing for the way to say keeps the eleven tabs
    blue = client.get(f"/api/accounts/{ids['Blue Gate Retail']}").json()
    assert blue["proof_label"] == "Time line, People, Tone and 7 more" and "way" not in client.get(f"/api/accounts/{ids['Blue Gate Retail']}/proof").json()
    # the fee on file by this date, as Pipeline's column says it (P2); and the walk along Today's list
    assert page["chips"][-1] == {"text": "Fee on file: $360,000", "icon": "money", "short": "$360,000", "part": "fee"} and not [chip for chip in blue["chips"] if chip["text"].startswith("Fee")]
    assert page["neighbours"] == {"prev": None, "next": {"id": ids["Golden Glen Clinics"], "name": "Golden Glen Clinics", "step": "Follow up on the proposal."}, "label": "Next on today's list"}
    today = [company["id"] for section in client.get("/api/monday").json()["weeks"][-1]["sections"] for company in [{"id": item} for item in section["ids"]]]
    walked, at = [], ids["ABC Corp"]
    while at and len(walked) < 9:
        walked.append(at)
        at = (client.get(f"/api/accounts/{at}").json()["neighbours"]["next"] or {}).get("id")
    assert walked == today[:9]
    assert proof["priority"]["attention"] == "The rules' attention label: Act now"
    # management's way back from a company is Pipeline, its list of companies
    assert _signed_in("anne").get(f"/api/accounts/{ids['ABC Corp']}").json()["labels"]["back"] == "Back to Pipeline"
    assert page["next"]["step"] == "Offer the General Counsel a walkthrough of the terms." and page["next"]["who"] == "Jordan Hale, General Counsel"
    assert [action["label"] for action in page["actions"]] == ["Prepare the call", "Ask AI", "Write back what happened", "Forecast", "Trained model"]
    assert page["write"]["form"]["button"] == "Save the note" and page["write"]["form"]["day"] == "2026-11-11"
    # N18: the form says what it is at its head, so beside "My notes" (which no rule reads) the two boxes are two things
    assert page["write"]["form"]["title"] == "Write back what happened"
    assert page["write"]["form"]["about"] == "This note goes on the company's record. The rules read it, and it can change the next step."
    # Write back's words while it works, and for taking a note back (the build specification, section 4.2)
    write = page["write"]
    assert write["form"]["busy"] == "Saving your note and building the list again…" and write["open_on"] == ""
    assert (write["delete"], write["delete_confirm"], write["delete_yes"], write["delete_no"], write["delete_busy"]) == (
        "Take the note back",
        "Take this note back? The list is built again without it.",
        "Take the note back",
        "Keep it",
        "Taking the note back…",
    )
    # the Streamlit page shows the same step and the same questions
    at = app_as("daniel", page="Account")
    blocks = "\n".join(html.unescape(row.value) for row in at.main.markdown)
    assert f'<p class="action">{page["next"]["step"]}</p>' in blocks
    if page["questions"]:
        assert page["questions"]["title"] in blocks and all(f"<li>{question}</li>" in blocks for question in page["questions"]["shown"])
    # an earlier review date: the page of that date, and no note can be written on it
    earlier = client.get(f"/api/accounts/{ids['ABC Corp']}?review=2025-11-11").json()
    assert earlier["review"] == "2025-11-11" and earlier["write"]["form"] is None and earlier["write"]["elsewhere"].startswith("Notes are written on the last review date")
    assert earlier["write"]["open_on"] == "Open it on November 11, 2026"
    # a date that is not on the list opens the last one
    assert client.get(f"/api/accounts/{ids['ABC Corp']}?review=2031-01-01").json()["review"] == "2026-11-11"


def test_a_person_opens_only_their_own_companies(built):
    daniel, maya, anne = _signed_in("daniel"), _signed_in("maya"), _signed_in("anne")
    mayas = _ids(maya)
    other = next(iter(mayas.values()))
    for address in (f"/api/accounts/{other}", f"/api/accounts/{other}/call-sheet", f"/api/accounts/{other}/ask"):
        refused = daniel.get(address)
        assert refused.status_code == 404 and refused.json()["problem"].startswith("That company is not one of yours"), address
    refused = daniel.post(f"/api/accounts/{other}/notes", json={"text": "x", "day": "2026-11-11", "outcome": "", "review": "2026-11-11"}, headers=FROM_THE_PAGE)
    assert refused.status_code == 404
    # management opens every company and asks nothing it may not ask
    assert anne.get(f"/api/accounts/{other}").status_code == 200 and len(_ids(anne)) > 100
    assert _signed_in("hannah").get("/api/accounts").json() == {"problem": "Account is not one of your pages."}


def test_the_call_sheet_is_the_page_that_prints(built):
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    sheet = client.get(f"/api/accounts/{abc}/call-sheet")
    assert sheet.status_code == 200 and sheet.headers["content-type"].startswith("text/html")
    assert "Prepared for <b>Daniel Reyes</b>" in sheet.text and "It was put together by written rules, not by AI, and it decides nothing." in sheet.text
    assert sheet.headers["content-disposition"].startswith("inline;") and "frame-ancestors 'self'" in sheet.headers["content-security-policy"]
    saved = client.get(f"/api/accounts/{abc}/call-sheet?download=true")
    assert saved.headers["content-disposition"].startswith("attachment;")
    # N9: the copy the page frames tells the page its height (so the frame is as tall as the sheet and cuts no line);
    # the copy that is downloaded is the same sheet without that line
    from dashboard import call_sheet

    assert sheet.text.count("<script") == 1 and call_sheet.TELLS_HEIGHT in sheet.text and "<script" not in saved.text
    assert sheet.text.replace(call_sheet.TELLS_HEIGHT + "\n", "") == saved.text


def _week(client, name: str) -> None:
    assert client.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    return _signed_in("daniel")


def test_write_back_says_what_the_rules_answer_before_and_after(daniel):
    _week(daniel, "2026-11-16 Week 1.xlsx")
    hv = _ids(daniel)["Hart & Voss Logistics"]
    page = daniel.get(f"/api/accounts/{hv}").json()
    form = page["write"]["form"]
    for body, problem in (({"text": "   ", "outcome": ""}, "Type what happened, or pick an outcome."), ({"text": "A call.", "outcome": "Something else"}, "That outcome is not one of the words the rules know.")):
        refused = daniel.post(f"/api/accounts/{hv}/notes", json={**body, "day": form["day"], "review": page["review"]}, headers=FROM_THE_PAGE)
        assert refused.status_code == 400 and refused.json() == {"problem": problem}, body
    saved = daniel.post(f"/api/accounts/{hv}/notes", json={"text": "Chased the risk partner. Conflict check cleared.", "day": form["day"], "outcome": "No outcome to add", "review": page["review"]}, headers=FROM_THE_PAGE)
    written = saved.json()["written"]
    assert written["head"] == "Your note was saved, and the list was built again."
    assert written["count"] == "4 of 7 answers changed. The written rules decided each one."
    # the page shows the four that changed and folds the rest under these words
    assert written["same_title"] == "3 answers are the same as before" and [item["changed"] for item in written["items"]].count(False) == 3
    lines = [f"{item['what']}: {item['text']}" for item in written["items"]]
    assert "Next step: was Resolve the open conflict check before the next meeting, now One revival call, then stop spending." in lines
    assert "Who: was the risk partner, now Xavier Novak." in lines
    assert "was read as a step the rules know: conflict check cleared." in written["extra"][0]["text"]
    # a second press, a refresh or a second tab sends the same note again: it is refused and stored once
    # (the browser test of November 26, 2026 found it stored twice, and step 2 then said nothing changed)
    again = daniel.post(f"/api/accounts/{hv}/notes", json={"text": "Chased the risk partner. Conflict check cleared.", "day": form["day"], "outcome": "No outcome to add", "review": page["review"]}, headers=FROM_THE_PAGE)
    assert again.status_code == 400 and again.json() == {"problem": "This note is already saved on this company for that day, so it was not saved a second time."}
    assert len(daniel.get(f"/api/accounts/{hv}").json()["write"]["notes"]) == 1
    # an outcome picked with no words typed is a note too (the Save button no longer waits for typed words)
    assert "Type what happened" not in str(daniel.post(f"/api/accounts/{hv}/notes", json={"text": "", "day": form["day"], "outcome": form["outcomes"][1], "review": page["review"]}, headers=FROM_THE_PAGE).json())
    note = next(item for item in daniel.get(f"/api/accounts/{hv}").json()["write"]["notes"] if "Conflict check cleared" in item["body"])
    for other in daniel.get(f"/api/accounts/{hv}").json()["write"]["notes"]:
        if other["id"] != note["id"]:
            daniel.delete(f"/api/accounts/{hv}/notes/{other['id']}?review={page['review']}", headers=FROM_THE_PAGE)
    assert note["head"].endswith("written at the firm by Daniel Reyes") and note["mine"] and note["body"] == "Chased the risk partner. Conflict check cleared."
    gone = daniel.delete(f"/api/accounts/{hv}/notes/{note['id']}?review={page['review']}", headers=FROM_THE_PAGE).json()["written"]
    assert gone["head"] == "Your note was deleted, and the list was built again without it."
    assert daniel.get(f"/api/accounts/{hv}").json()["write"]["notes"] == []


def test_ask_shows_the_saved_answer_with_no_key_and_never_sends_without_one(daniel):
    _week(daniel, "2026-11-16 Week 1.xlsx")
    hv = _ids(daniel)["Hart & Voss Logistics"]
    page = daniel.get(f"/api/accounts/{hv}").json()
    daniel.post(f"/api/accounts/{hv}/notes", json={"text": "Chased the risk partner. Conflict check cleared.", "day": page["write"]["form"]["day"], "outcome": "", "review": page["review"]}, headers=FROM_THE_PAGE)
    _week(daniel, "2026-11-23 Week 2.xlsx")
    slb = _ids(daniel)["South Line Bank"]
    box = daniel.get(f"/api/accounts/{slb}/ask").json()
    assert box["intro"] == "Answers come only from this company's record as of November 23, 2026. Names are replaced before anything is sent."
    assert box["ready"] is False and box["agree"] == "" and box["saved_only"].startswith("Only saved answers show on this computer. A saved answer is here")
    assert box["offered"][0] == "What are we doing with South Line Bank?" and "key" not in str(box).lower().replace("keep", "")
    for live in (False, True):  # with no key on this computer, "live" sends nothing
        answer = daniel.post(f"/api/accounts/{slb}/ask", json={"question": box["offered"][0], "review": "2026-11-23", "live": live}, headers=FROM_THE_PAGE).json()
        assert answer["status"] == "answered" and answer["tag"] == "Draft" and answer["sources_title"].startswith("Sources (")
        assert "Why is this the next step for South Line Bank?" in answer["next"] and box["offered"][0] not in answer["next"]
        assert all(set(sentence["cites"]) <= {item["n"] for item in answer["cited"]} for sentence in answer["sentences"])
        assert "No call was made now." in answer["made"]
    other = daniel.post(f"/api/accounts/{slb}/ask", json={"question": "Who painted the office?", "review": "2026-11-23", "live": True}, headers=FROM_THE_PAGE).json()
    assert other["status"] == "unavailable" and other["send"] == "" and other["hint"] == "A new answer needs the key on this computer."
    assert not re.search(r"(?i)api[_ ]?key\s*[:=]", str(other))


def test_the_time_line_is_also_a_picture_of_its_records(built):
    """The build specification, decision 19 and section 4.3: the Time line tab's records as a picture: the stage as
    steps, every record of the list as a mark of its kind (a real step restarts the rules' quiet clock; exposure is
    not interest), and each stretch of 45 days or more with no real step, with its days. Nothing that the list under
    it does not say."""
    from calder_abm.config_loader import load_all
    from dashboard.views import proof as proof_view
    from dashboard.views.words import long_dates

    client = _signed_in("daniel")
    ids = _ids(client)
    tab = client.get(f"/api/accounts/{ids['ABC Corp']}/proof").json()["time_line"]
    picture = tab["picture"]
    assert (picture["label"], picture["start"], picture["end"]) == ("The record on a time line", "2024-12-01", "2026-11-11")
    assert [mark["said"] for mark in picture["marks"]] == [long_dates(event["summary"]) for event in tab["events"]]
    assert [stage["label"] for stage in picture["stages"]] == [stage["stage"] for stage in tab["stages"]]
    assert {"from": "2025-02-27", "to": "2025-07-10", "label": "133 days quiet", "running": False} in picture["quiet"]
    assert picture["legend"]["quiet"] == "Quiet: 45 days or more with no real step" and set(picture["legend"]) == {"real", "fact", "exposure", "quiet"}
    assert {mark["kind"] for mark in picture["marks"]} == {"real", "fact", "exposure"} and picture["lanes"] == {"real": "Real steps", "exposure": "Not interest"}
    assert [tick["label"] for tick in picture["ticks"]][:2] == ["Jan 2025", "Apr 2025"] and all(picture["start"] <= tick["iso"] <= picture["end"] for tick in picture["ticks"])
    # the kinds are the rules' own: no kind of exposure restarts the quiet clock, and each is in the signal model
    model = load_all()["signal_by_id"]
    assert all(kind in model and not model[kind].get("resets_quiet") for kind in proof_view.EXPOSURE)
    # each quiet stretch runs between two real steps (or the last one and the date), with no real step inside it
    real = sorted({mark["iso"] for mark in picture["marks"] if mark["kind"] == "real" and not mark.get("probable")})
    for stretch in picture["quiet"]:
        assert stretch["from"] in real and not [day for day in real if stretch["from"] < day < stretch["to"]]
    # a company quiet to this day: the stretch is still running
    quiet = client.get(f"/api/accounts/{ids['Golden Line Bank']}/proof").json()["time_line"]["picture"]["quiet"]
    assert quiet[-1]["running"] and quiet[-1]["to"] == "2026-11-11" and quiet[-1]["label"].endswith(" days quiet")


def test_the_top_of_a_company_is_a_strip_a_figure_and_short_words(built):
    """The owner's asks of November 28 (BRIEF8): the stage drawn as a strip (the rules' stages, done, now, next; a
    stalled or lost company said as it is), the step and ONE reason line in a few words with the person's role and
    initials, big figures with short labels (the attention points, the count of tabs), the actions' short words and
    the date in a few words. Every existing field stays as it was."""
    client = _signed_in("daniel")
    ids = _ids(client)
    page = client.get(f"/api/accounts/{ids['ABC Corp']}").json()
    assert [(item["short"], item["state"]) for item in page["stage_strip"]] == [
        ("Aware", "done"), ("Interested", "done"), ("Qualified", "done"), ("Discovery", "done"), ("Proposal", "now"), ("Verbal win", "next"), ("Signed", "next"),
    ]
    assert page["stage_strip"][4] == {"stage": "Proposal / RFP", "short": "Proposal", "full": "Proposal", "state": "now"}
    assert (page["next"]["step_short"], page["next"]["reason_short"]) == ("Walk the GC through the terms", "Proposal sent · Jun 1, 2026 · legal still reviewing")
    assert (page["next"]["role"], page["next"]["initials"]) == ("General Counsel", "JH") and page["next"]["who"] == "Jordan Hale, General Counsel"
    assert [action["short"] for action in page["actions"]] == ["Prepare the call", "Ask AI", "Write back", "Forecast", "Trained model"] and [action["label"] for action in page["actions"]][2] == "Write back what happened"
    assert (page["review_short"], page["proof_count"]) == ("Nov 11, 2026", 11)  # ten tabs and the way; the Forecast is an action
    proof = client.get(f"/api/accounts/{ids['ABC Corp']}/proof").json()
    assert (proof["priority"]["score"], proof["priority"]["short"]) == ("88", "attention points") and proof["priority"]["band"].startswith("attention points · ")
    assert proof["tab_count"] == len(proof["tabs"]) == page["proof_count"]
    # a stalled company: the stages it reached, then Stalled, then what it could still reach
    stalled = client.get(f"/api/accounts/{ids['Golden Line Bank']}").json()
    assert [(item["short"], item["state"]) for item in stalled["stage_strip"]] == [
        ("Aware", "done"), ("Interested", "done"), ("Qualified", "done"), ("Stalled", "now"), ("Discovery", "next"), ("Proposal", "next"), ("Verbal win", "next"), ("Signed", "next"),
    ]
    assert stalled["next"]["reason_short"].startswith("Quiet · ") and stalled["next"]["reason_short"].endswith(" days")
    # a lost company: the stages it reached, then Closed lost, and nothing after it
    lost = client.get(f"/api/accounts/{ids['Silver Glen Clinics']}").json()
    assert [(item["short"], item["state"]) for item in lost["stage_strip"]][-2:] == [("Proposal", "done"), ("Closed lost", "now")]
    assert lost["next"]["reason_short"] == "Lost · Oct 14, 2025" and "October 14, 2025" in lost["next"]["why"]
    # a signed company: every stage done, Signed now
    signed = client.get(f"/api/accounts/{ids['Brightspan Utilities']}").json()
    assert {item["state"] for item in signed["stage_strip"][:-1]} == {"done"} and signed["stage_strip"][-1]["state"] == "now"
    # a step that names a role at the firm, not a person: no initials
    hv = client.get(f"/api/accounts/{ids['Hart & Voss Logistics']}").json()
    assert (hv["next"]["who"], hv["next"]["role"], hv["next"]["initials"]) == ("the risk partner", "", "")
    assert hv["next"]["reason_short"] == "Conflict check open · since Jun 25, 2026" and "June 25, 2026" in hv["next"]["why"]


def test_look_b_the_heartbeat_row_the_labels_keys_and_the_call_sheet_as_data(built):
    """Look B, "Command deck" (the owner's choice of November 30): under the step, the company's heartbeat line with
    two figures (the attention points and the days quiet); each label says which one it is and carries a key to draw
    it by; the questions say their title in a few words and how many notes stand under "Also not known"; and the call
    sheet comes as data for the drawer, for the same person by the same check as the sheet that prints. Every number
    is one another page says, and every field sent before is still sent."""
    client = _signed_in("daniel")
    ids = _ids(client)
    today = {company["id"]: company for company in client.get("/api/monday").json()["weeks"][-1]["companies"]}
    for name in ("ABC Corp", "Golden Line Bank", "Brightspan Utilities", "Hart & Voss Logistics"):
        page = client.get(f"/api/accounts/{ids[name]}").json()
        row = today[ids[name]]
        proof = client.get(f"/api/accounts/{ids[name]}/proof").json()
        # the line and its number are Today's, and the nearest real step on it is the days quiet
        assert (page["quiet"], page["quiet_label"], page["pulse"], page["pulse_name"]) == (row["quiet"], row["quiet_label"], row["pulse"], row["pulse_name"])
        assert page["pulse_labels"] == {"quiet": "Quiet", "quiet_info": page["pulse_labels"]["quiet_info"], "from": "26 weeks", "to": "now", "days": 182}
        points, quiet = page["figures"]
        assert (points["key"], str(points["n"]), points["short"]) == ("points", proof["priority"]["score"], proof["priority"]["short"]) and points["info"].endswith("Not a probability.")
        assert (quiet["key"], quiet["n"], quiet["short"], quiet["info"]) == ("quiet", page["quiet"], page["quiet_label"], page["pulse_labels"]["quiet_info"])
        # the four labels of the top, then the others: each says which it is
        parts = [chip["part"] for chip in page["chips"]]
        assert parts[:4] == ["stage", "trend", "confidence", "need"] and set(parts[4:]) <= {"tone", "off_list", "files", "fee", "owner"}
        stage, trend, confidence, need = page["chips"][:4]
        assert stage["stage_key"] == page["stage_key"] == row["stage_key"] and trend["trend_kind"] in ("up", "flat", "down", "stalled", "unclear", "")
        assert confidence["icon"] == f"confidence-{confidence['level']}" and page["need"] == {"kind": need["kind"], "word": need["text"]} and page["need"]["kind"] == row["kind"]
        # the call sheet's short words and its three addresses
        assert (page["call"]["short"], page["call"]["download_short"], page["call"]["print_short"]) == ("Call sheet", "Download", "Print") and page["call"]["download"] == "Download the call sheet"
        sheet = client.get(page["call"]["sheet"])
        assert sheet.status_code == 200 and sheet.json()["company"] == name and sheet.json()["prepared"] == "Prepared for Daniel Reyes"
        assert client.get(page["call"]["href"]).headers["content-disposition"].startswith("inline;") and client.get(page["call"]["download_href"]).headers["content-disposition"].startswith("attachment;")
        if page["questions"]:
            assert page["questions"]["short"] == "To confirm" and page["questions"]["notes"] == len(page["questions"]["also"])
            assert page["questions"]["notes_label"] == ("1 note" if len(page["questions"]["also"]) == 1 else "")
            assert sheet.json()["questions"]["also"] == page["questions"]["also"]
    abc = client.get(f"/api/accounts/{ids['ABC Corp']}").json()
    assert (abc["stage_key"], abc["need"], abc["figures"][0]["n"]) == ("proposal", {"kind": "act", "word": "Act"}, 88)
    assert client.get(f"/api/accounts/{ids['Golden Line Bank']}").json()["stage_key"] == "stalled"
    # the sheet as data is refused where the sheet that prints is: another leader's company, and nobody signed in
    other = next(item["id"] for item in _signed_in("anne").get("/api/accounts").json()["companies"] if item["id"] not in ids.values())
    assert client.get(f"/api/accounts/{other}/sheet").status_code == 404 and client.get(f"/api/accounts/{other}/call-sheet").status_code == 404
    assert TestClient(service.create_app(), base_url=HOME).get(f"/api/accounts/{ids['ABC Corp']}/sheet").status_code == 401
