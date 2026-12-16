"""Icons, not descriptions (asked by Prithvi on November 28, 2026). Python names the drawing that stands for a word
(dashboard/views/icons.py) and the page draws it; a drawing never carries a fact alone: its word stays in the answer.
These tests hold every name Python can send against the icon set the pages draw (web/src/ui/Icons.tsx), and the
fields of the pages that carry a drawing. No network: the test client talks to the service in this process."""

from __future__ import annotations

import re
import warnings
from pathlib import Path

from calder_abm.config_loader import load_all
from dashboard import access
from dashboard.views import icons
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
SET = Path(__file__).resolve().parent.parent / "web" / "src" / "ui" / "Icons.tsx"


def the_set() -> set[str]:
    """The names of the drawings in the pages' icon set: the keys of `const ICONS = { ... };`."""
    source = SET.read_text(encoding="utf-8")
    body = source[source.index("const ICONS = {") : source.index("\n};", source.index("const ICONS = {"))]
    return set(re.findall(r'^  "?([a-z][a-z0-9-]*)"?: ', body, flags=re.MULTILINE))


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def test_every_drawing_python_names_is_in_the_set():
    drawn = the_set()
    assert {"mail", "phone", "meeting", "note", "letter", "proposal", "guard", "verbal-yes", "signed", "lost", "stalled"} <= drawn
    assert {"trend-up", "trend-flat", "trend-down", "confidence-1", "confidence-2", "confidence-3", "quiet", "changed", "record", "people", "money"} <= drawn
    assert {"calendar", "forecast", "ask-ai", "write-back", "prepare-call", "down", "print", "find", "info"} <= drawn
    assert set(icons.NAMES) <= drawn, sorted(set(icons.NAMES) - drawn)


def test_every_word_the_rules_use_has_a_drawing():
    settings = load_all()
    # every kind of record the signal model knows has a drawing; one it does not know is a row of a file
    assert set(settings["signal_by_id"]) <= set(icons.SIGNAL), sorted(set(settings["signal_by_id"]) - set(icons.SIGNAL))
    assert icons.signal("a_kind_added_later") == "record" and icons.signal(None) == "record"
    # the three bars follow the confidence, and the arrow the trend
    assert [icons.confidence(word) for word in ("Low", "Medium", "High", "Insufficient evidence")] == ["confidence-1", "confidence-2", "confidence-3", "confidence-0"]
    assert [icons.trend(word) for word in ("Progressing", "Steady", "Slowing", "Stalled")] == ["trend-up", "trend-flat", "trend-down", "stalled"]
    # a word with no drawing draws nothing: the page then shows the word
    assert icons.trend("") == "" and icons.confidence(None) == "" and icons.channel("Carrier pigeon") == "" and icons.tab("a_tab_added_later") == ""
    # the six kinds of the day-by-day card (views/monday.py, record_kind)
    assert {icons.record(kind) for kind in ("meeting", "verbal_yes", "note", "message", "proposal", "record")} == {"meeting", "verbal-yes", "note", "message", "proposal", "record"}


def test_a_company_page_names_its_drawings_and_keeps_every_word(built, app_as):
    client = _signed_in("daniel")
    ids = {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}
    page = client.get(f"/api/accounts/{ids['ABC Corp']}").json()
    drawn = the_set()
    chips = {chip["text"]: chip for chip in page["chips"]}
    # the labels: the whole label stays as the text; the drawing and the short word are beside it
    assert chips["Progressing"]["icon"] == "trend-up"
    assert chips["High confidence"]["icon"] == "confidence-3" and chips["High confidence"]["short"] == "High"
    assert chips["Fee on file: $360,000"] == {"text": "Fee on file: $360,000", "icon": "money", "short": "$360,000", "part": "fee"}
    tone = next(chip for chip in page["chips"] if chip["text"].startswith("Tone: "))
    assert tone["icon"] == "tone" and tone["text"] == "Tone: " + tone["short"].lower() and tone["title"] == "A reading of the words, not evidence"
    # a short word never holds a fact its label does not hold
    assert all(chip["short"].lower() in chip["text"].lower() for chip in page["chips"] if chip.get("short"))
    # what the company needs keeps its shape (the mark of its kind) and no other drawing
    assert chips["Act"] == {"text": "Act", "kind": "act", "look": "bad", "part": "need"}
    # the person's channel: the word stays, the drawing is named beside it
    assert page["next"]["channel"] == "Meeting" and page["next"]["channel_icon"] == "meeting"
    # the four actions, each with its drawing (the Forecast, last, since December 1, 2026)
    assert [(action["key"], action["icon"]) for action in page["actions"]] == [("call", "prepare-call"), ("ask", "ask-ai"), ("write", "write-back"), ("forecast", "forecast"), ("trained", "chart")]
    assert page["call"]["note"] and page["call"]["note_label"] == "About the call sheet"
    assert all(chip["icon"] in drawn for chip in page["chips"] if chip.get("icon"))

    proof = client.get(f"/api/accounts/{ids['ABC Corp']}/proof").json()
    assert len(proof["tab_icons"]) == len(proof["tabs"]) == len(proof["keys"]) and set(proof["tab_icons"]) <= drawn
    assert dict(zip(proof["keys"], proof["tab_icons"]))["spend"] == "money" and "forecast" not in proof["keys"]
    events = proof["time_line"]["events"]
    assert events and all(event["icon"] in drawn and event["summary"] and event["date"] for event in events)
    assert next(event["icon"] for event in events if "sent a proposal" in event["summary"] or "Proposal sent" in event["summary"]) == "proposal"
    assert all(event["icon"] in drawn and event["summary"] for event in proof["history"]["events"])
    assert [event["icon"] for event in proof["history"]["events"]] == [event["icon"] for event in reversed(events)]


def test_today_names_a_drawing_for_each_channel_label_and_record(built, app_as):
    client = _signed_in("daniel")
    drawn = the_set()
    weeks = client.get("/api/monday").json()["weeks"]
    week = weeks[-1]
    for company in week["companies"]:
        assert company["channel_icon"] == icons.channel(company["channel"]) and (company["channel_icon"] in drawn or not company["channel_icon"])
        for chip in company["chips"]:
            assert chip["text"] and chip.get("icon", "trend-up") in drawn
    abc = next(company for company in week["companies"] if company["name"] == "ABC Corp")
    assert abc["channel"] == "Meeting" and abc["channel_icon"] == "meeting"
    assert [chip.get("icon") for chip in abc["chips"]][:3] == [None, "trend-up", "confidence-3"]
    assert abc["chips"][2] == {"text": "High confidence", "icon": "confidence-3", "short": "High", "part": "confidence", "level": 3}
    for day in week["days"]["days"]:
        for record in day["records"]:
            assert record["icon"] in drawn and record["said"]
