"""A company's page writes the email its step calls for, ready to send from the person's own email app, and a calendar
file for a meeting step (asked by Prithvi on November 28, 2026: "such that Daniel can send the emails and stuff like
this"). Every word, address and date comes from Python (dashboard/views/contact.py, config/emails.yaml); nothing is
sent from the tool. No network: the test client talks to the service in this process."""

from __future__ import annotations

import re
import shutil
import warnings

import pytest

import calder_abm.config_loader as loader
from calder_abm.paths import CONFIG
from dashboard import access
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
A_DATE = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}")
NOTHING = {"button": None, "invite": None, "note": "", "problem": ""}


def _signed_in(user_id: str) -> TestClient:
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": user_id, "passcode": access.find(user_id)["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    return client


def _ids(client) -> dict[str, str]:
    return {item["name"]: item["id"] for item in client.get("/api/accounts").json()["companies"]}


def _filled(step: str, **facts) -> tuple[str, str]:
    """The step's subject and body as config/emails.yaml writes them, filled with these facts: read from the file here,
    so the test holds that the page's email is the template's and nothing else."""
    emails = loader.read_settings("emails")
    entry = emails["steps"][step]
    return entry["subject"].format(**facts), entry["body"].strip().format(**facts) + "\n\n" + emails["closing"].strip().format(**facts)


def _unfolded(calendar: str) -> dict[str, str]:
    """A calendar file's lines, unfolded (RFC 5545, 3.1), by their name: {"SUMMARY": "SUMMARY:…"}."""
    lines = calendar.replace("\r\n ", "").split("\r\n")
    return {re.split(r"[;:]", line, maxsplit=1)[0]: line for line in lines if line}


def _text(value: str) -> str:
    """A TEXT value of a calendar file read back: \\n, \\, \\; and \\\\ as the letters they stand for."""
    return re.sub(r"\\(.)", lambda found: "\n" if found.group(1) in "nN" else found.group(1), value)


@pytest.fixture
def daniel(presenting_computer, monkeypatch):
    monkeypatch.delenv("CALDER_SIGN_IN")
    return _signed_in("daniel")


def test_abc_corp_after_week_3_writes_the_email_to_elena_voss(daniel):
    """The owner's case: after Week 3, ABC Corp's step is "Move the verbal yes to a signature." with Elena Voss, CFO,
    by email. The page offers "Email Elena Voss", the address from the contacts export, and the subject and body of
    the step's template with the verbal yes date the step's own reason says."""
    for name in ("2026-11-16 Week 1.xlsx", "2026-11-23 Week 2.xlsx", "2026-11-30 Week 3.xlsx"):
        assert daniel.post("/api/monday/package", json={"name": name}, headers=FROM_THE_PAGE).status_code == 200
    abc = _ids(daniel)["ABC Corp"]
    page = daniel.get(f"/api/accounts/{abc}").json()
    assert page["review"] == "2026-11-30" and page["next"]["step"] == "Move the verbal yes to a signature."
    assert (page["next"]["who"], page["next"]["role"], page["next"]["channel"]) == ("Elena Voss", "CFO", "Email")
    assert page["contact"] == {"button": {"label": "Email Elena Voss", "short": "Email", "person": "P-01216"}, "invite": None, "note": "", "problem": ""}
    elena = page["contact_actions"][0]
    assert {key: value for key, value in elena.items() if key != "actions"} == {
        "id": "P-01216",
        "name": "Elena Voss",
        "role": "CFO",
        "email": "elena.voss@abccorp.example",
        "note": "",
        "step": True,
        "choice": "Elena Voss, CFO",
    }
    subject, body = _filled("A9", first_name="Elena", company="ABC Corp", verbal_date="November 27, 2026", sender="Daniel Reyes", firm="Calder Hollis")
    assert elena["actions"] == [
        {
            "kind": "email",
            "label": "Email Elena Voss",
            "title": "Email to Elena Voss",
            "draft": {"to": "elena.voss@abccorp.example", "subject": subject, "body": body},
            "to_label": "To",
            "subject_label": "Subject",
            "body_label": "The email",
            "open_label": "Open in my email",
            "copy_label": "Copy the email",
            "copied": "The text of the email was copied. The address and the subject are in the boxes above.",
            "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
            "close_label": "Close",
            "line": "Nothing is sent from here: your own email app sends it.",
            # N7: another person chosen in "To" after the email was changed keeps the changed words, and says so
            "kept": "What you typed was kept. Only the greeting and the address changed.",
            "again_label": "Write it again for Elena Voss",
            "remember": "Attach the engagement letter in your email app before you send it.",
        }
    ]
    assert subject == "ABC Corp: the engagement letter to sign"
    assert body.startswith("Dear Elena,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\n")
    assert body.endswith("\n\nKind regards,\nDaniel Reyes\nCalder Hollis")
    # the email says what the step says: its one date is the verbal yes, the date the step's own reason gives
    assert A_DATE.findall(body) == ["November 27, 2026"] and "The verbal yes was on November 27, 2026" in page["next"]["why"]
    # then every other decision maker on the People tab, in its order, each with their own address and first name
    proof = daniel.get(f"/api/accounts/{abc}/proof").json()
    others = [person["name"] for person in proof["people"]["deciders"] if person["name"] != "Elena Voss"]
    assert [person["name"] for person in page["contact_actions"][1:]] == others and len(others) == 6
    for person in page["contact_actions"][1:]:
        [email] = person["actions"]
        assert not person["step"] and person["note"] == "" and person["email"].endswith("@abccorp.example")
        assert email["draft"]["to"] == person["email"] and email["draft"]["subject"] == subject and email["label"] == f"Email {person['name']}"
        assert email["draft"]["body"] == body.replace("Dear Elena,", f"Dear {person['name'].split()[0]},", 1)
        # N7: the page swaps the first line of one person's email for the other's; they differ in that line and no other
        assert email["draft"]["body"].split("\n", 1)[1] == body.split("\n", 1)[1] and email["again_label"] == f"Write it again for {person['name']}"
    # an email step offers no meeting
    refused = daniel.get(f"/api/accounts/{abc}/invite.ics?person=P-01216&review=2026-11-30")
    assert refused.status_code == 404 and refused.json() == {"problem": "There is no meeting to invite this person to on this date."}


def test_a_meeting_step_offers_a_calendar_file_that_proposes_a_time(built):
    """ABC Corp on November 11, 2026 (the named story, action A5): a walkthrough of the terms with Jordan Hale, General
    Counsel, by meeting. Beside the email, a calendar file: the step's subject as its title, Jordan Hale as its
    attendee, and the next working day after the review date, 10:00 to 10:30, said in the file to be a proposal."""
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    page = client.get(f"/api/accounts/{abc}").json()
    assert page["next"]["step"] == "Offer the General Counsel a walkthrough of the terms." and page["next"]["channel"] == "Meeting"
    href = f"/api/accounts/{abc}/invite.ics?person=P-01215&review=2026-11-11"
    assert page["contact"] == {
        # short: the few words drawn on each button beside the person's name (December 5, 2026)
        "button": {"label": "Email Jordan Hale", "short": "Email", "person": "P-01215"},
        "invite": {"kind": "invite", "label": "Invite Jordan Hale to a meeting", "short": "Invite", "href": href},
        "note": "",
        "problem": "",
    }
    jordan = page["contact_actions"][0]
    assert (jordan["name"], jordan["step"], [action["kind"] for action in jordan["actions"]]) == ("Jordan Hale", True, ["email", "invite"])
    email = jordan["actions"][0]
    subject, body = _filled("A5", first_name="Jordan", company="ABC Corp", proposal_date="June 1, 2026", legal_date="October 20, 2026", sender="Daniel Reyes", firm="Calder Hollis")
    assert email["draft"] == {"to": "jordan.hale@abccorp.example", "subject": subject, "body": body} and email["remember"] == ""
    assert all(date in page["next"]["why"] for date in A_DATE.findall(body))  # only the dates the step's reason gives

    reply = client.get(href)
    assert reply.status_code == 200 and reply.headers["content-type"] == "text/calendar; charset=utf-8"
    assert reply.headers["content-disposition"] == 'attachment; filename="Meeting-ABC-Corp-Jordan-Hale.ics"'
    calendar = reply.text
    assert calendar.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n") and calendar.endswith("END:VEVENT\r\nEND:VCALENDAR\r\n")
    assert "\n" not in calendar.replace("\r\n", "") and all(len(line.encode("utf-8")) <= 75 for line in calendar.split("\r\n"))
    field = _unfolded(calendar)
    assert field["ATTENDEE"] == 'ATTENDEE;CN="Jordan Hale";ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:jordan.hale@abccorp.example'
    # November 11, 2026 is a Wednesday: the next working day is Thursday, on the person's own clock (no time zone)
    assert (field["DTSTART"], field["DTEND"]) == ("DTSTART:20261112T100000", "DTEND:20261112T103000")
    assert field["SUMMARY"] == "SUMMARY:ABC Corp: a walkthrough of the terms" == "SUMMARY:" + subject
    proposal = "Proposed time: Thursday, November 12, 2026, 10:00 to 10:30. This time is only a proposal: move it in your calendar to one that suits."
    assert _text(field["DESCRIPTION"].removeprefix("DESCRIPTION:")) == proposal + "\n\n" + body
    assert field["STATUS"] == "STATUS:TENTATIVE" and field["UID"] == f"UID:{abc}-P-01215-2026-11-11-A5@calder-hollis.invalid"
    assert re.fullmatch(r"DTSTAMP:\d{8}T\d{6}Z", field["DTSTAMP"])
    # the step's reason is the firm's own sentence: it is never in a file the client may see; no organiser is invented
    assert page["next"]["why"] not in _text(calendar) and "ORGANIZER" not in field
    # another decision maker of ABC Corp may be invited too, with their own file
    owen = next(person for person in page["contact_actions"] if person["name"] == "Owen Fischer")
    invite = next(action for action in owen["actions"] if action["kind"] == "invite")
    assert invite["label"] == "Invite Owen Fischer to a meeting" and "mailto:owen.fischer@abccorp.example" in _unfolded(client.get(invite["href"]).text)["ATTENDEE"]


def test_the_calendar_file_is_checked_as_every_address_of_a_company(built):
    """Same checks as every route (rule 31): signed in, a role with the company's page, the person's own company on
    the date, and only a person the page offers an invitation to."""
    daniel = _signed_in("daniel")
    abc = _ids(daniel)["ABC Corp"]
    href = f"/api/accounts/{abc}/invite.ics?person=P-01215&review=2026-11-11"
    nobody = TestClient(service.create_app(), base_url=HOME)
    assert nobody.get(href).status_code == 401 and nobody.get(href).json() == {"problem": "Sign in first."}
    # a download link is drawn by the browser itself: a problem is one small page
    small = nobody.get(href, headers={"accept": "text/html"})
    assert small.status_code == 401 and small.headers["content-type"].startswith("text/html") and "Sign in first." in small.text
    other = _signed_in("maya").get(href)
    assert other.status_code == 404 and other.json() == {"problem": "That company is not one of yours, or it is not on the list on this date."}
    assert _signed_in("hannah").get(href).json() == {"problem": "Account is not one of your pages."}
    for wrong in ("P-99999", "", "../P-01215", "P-01215%0D%0AX-Y:1", "P" * 5000):
        refused = daniel.get(f"/api/accounts/{abc}/invite.ics?person={wrong}&review=2026-11-11")
        assert refused.status_code == 404 and refused.json() == {"problem": "There is no meeting to invite this person to on this date."}, wrong
    # an earlier review date: its step is not today's, so no meeting is offered for it
    assert daniel.get(f"/api/accounts/{abc}/invite.ics?person=P-01215&review=2025-11-11").status_code == 404
    # management opens every company, and the file is theirs to send
    anne = _signed_in("anne").get(href)
    assert anne.status_code == 200 and "Anne" in _text(_unfolded(anne.text)["DESCRIPTION"])


def test_a_contact_who_left_gets_no_email(built):
    """Oldwick Mutual: the champion left and the contacts are stale. Its CFO on the contacts export left on April 26,
    2024: she gets no email action, and her note says so; with no one else to write to, nothing stands beside the
    step."""
    tom = _signed_in("tom")
    page = tom.get(f"/api/accounts/{_ids(tom)['Oldwick Mutual']}").json()
    assert page["next"]["step"] == "Find the new CFO or General Counsel before any campaign." and page["next"]["channel"] == "Call"
    assert page["contact"] == NOTHING
    assert page["contact_actions"] == [
        {"id": "P-01492", "name": "Priya Shah", "role": "CFO", "email": "", "note": "Left the company on April 26, 2024.", "step": False, "choice": "Priya Shah, CFO", "actions": []}
    ]
    # Daniel may not open it at all: another leader's company gives nothing, as today
    refused = _signed_in("daniel").get(f"/api/accounts/{_ids(tom)['Oldwick Mutual']}")
    assert refused.status_code == 404 and "contact_actions" not in refused.json()


def test_a_step_by_phone_with_only_an_email_says_that_no_phone_number_is_on_file(daniel):
    """N28 (the exploratory tester, November 28, 2026): a step that says "call", with a handset, whose only button is
    "Email <person>". No export the tool reads carries a phone number, so no call button can be offered; the page says
    so beside the email button. A step by email or by meeting says nothing of it."""
    seen = {"Call": 0, "other": 0}
    for name, key in _ids(daniel).items():
        page = daniel.get(f"/api/accounts/{key}").json()
        if not page["contact"]["button"]:
            continue
        if page["next"]["channel"] == "Call":
            seen["Call"] += 1
            assert page["contact"]["note"] in ("No phone number is on file, so there is no call button.", page["contact_actions"][0]["note"]), name
            if not (page["contact_actions"][0]["step"] and page["contact_actions"][0]["note"]):
                assert page["contact"]["note"] == "No phone number is on file, so there is no call button.", name
        else:
            seen["other"] += 1
            assert "phone" not in page["contact"]["note"], name
    assert seen["Call"] >= 1 and seen["other"] >= 1, seen


def test_who_may_be_written_to():
    """Only a confident row of the contacts export gives an address (rule 7), one mailbox and nothing a mail program
    would read as another address or a header; a stale or departed contact gets the sentence that says why."""
    from dashboard.views.contact import _why_not

    sure = {"record_id": 1, "email": "ana.ruiz@x.example", "stale": False, "left_date": "", "contact_id": "P-1", "confident": True}
    assert _why_not([sure], "X Corp") == ("ana.ruiz@x.example", "")
    assert _why_not([{**sure, "confident": False}], "X Corp") == ("", "Only a probable match links this contact to X Corp, so the address is not used.")
    assert _why_not([{**sure, "confident": False, "email": "other@y.example"}, sure], "X Corp") == ("ana.ruiz@x.example", "")
    assert _why_not([{**sure, "left_date": "2026-03-03"}], "X Corp") == ("", "Left the company on March 3, 2026.")
    assert _why_not([{**sure, "stale": True}], "X Corp") == ("", "The CRM marks this contact as out of date.")
    assert _why_not([], "X Corp") == ("", "No email address is on file.")
    assert _why_not([{**sure, "email": ""}], "X Corp") == ("", "No email address is on file.")
    assert _why_not([sure, {**sure, "email": "ana@x.example"}], "X Corp") == ("", "More than one email address is on file, so none is used.")
    for bad in ("ana@x", "ana@x.example?bcc=b@y.example", "ana ruiz@x.example", "ana@x.example,b@y.example", "mailto:ana@x.example", "ana@x.example\n", "<ana@x.example>"):
        assert _why_not([{**sure, "email": bad}], "X Corp") == ("", "The email address on file cannot be used."), bad
    # a percent sign is never in an address that is used: a calendar or mail program decodes what follows mailto:,
    # and %0d%0a would be a line break there (the security test of November 28, 2026, finding 3)
    for bad in ("elena%0d%0abcc@evilco.example", "elena%0D%0Abcc@evilco.example", "a%40b@x.example", "ana%@x.example"):
        assert _why_not([{**sure, "email": bad}], "X Corp") == ("", "The email address on file cannot be used."), bad
    assert _why_not([{**sure, "email": "ana.ruiz+calder_1-2@x-y.example"}], "X Corp") == ("ana.ruiz+calder_1-2@x-y.example", "")


def test_the_invitation_never_proposes_a_day_already_past(built, monkeypatch):
    """The file leaves for a real calendar: the day is the next working day after the later of the review date and
    the date on the computer (the exploratory test of November 28, 2026, finding 5: Tuesday proposed on Wednesday)."""
    from datetime import date

    from dashboard.views.contact import next_working_day

    assert next_working_day("2026-11-30", "2026-12-02") == date(2026, 12, 3)  # the tester's case: not December 1
    assert next_working_day("2026-11-30", "2026-11-14") == date(2026, 12, 1)  # the computer's date is earlier: the review date counts
    assert next_working_day("2026-11-30", "2026-11-30") == date(2026, 12, 1)
    assert next_working_day("2026-11-30", "2026-12-04") == date(2026, 12, 7)  # a Friday: the Monday after
    assert next_working_day("2026-11-30", "2026-12-05") == date(2026, 12, 7) and next_working_day("2026-11-30", "2026-12-06") == date(2026, 12, 7)
    monkeypatch.setenv("CALDER_TODAY", "2026-11-13")  # a Friday, two days after the review date
    assert next_working_day("2026-11-11") == date(2026, 11, 16)
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    reply = client.get(f"/api/accounts/{abc}/invite.ics?person=P-01215&review=2026-11-11")
    assert reply.status_code == 200
    field = _unfolded(reply.text)
    assert (field["DTSTART"], field["DTEND"]) == ("DTSTART:20261116T100000", "DTEND:20261116T103000")
    assert _text(field["DESCRIPTION"]).startswith("DESCRIPTION:Proposed time: Monday, November 16, 2026, 10:00 to 10:30. This time is only a proposal")


def test_an_earlier_date_or_a_step_inside_the_firm_writes_no_email(built):
    """An earlier review date's step is not today's: the page says where emails are written. A step done inside the
    firm (Internal), or with nothing to send, writes none (config/emails.yaml, channels)."""
    client = _signed_in("daniel")
    ids = _ids(client)
    earlier = client.get(f"/api/accounts/{ids['ABC Corp']}?review=2026-05-12").json()
    assert earlier["next"]["channel"] in ("Email", "Call", "Meeting")
    assert earlier["contact"] == {**NOTHING, "note": "Emails are written on the last review date, November 11, 2026."} and earlier["contact_actions"] == []
    signed = client.get(f"/api/accounts/{ids['Brightspan Utilities']}").json()
    assert (signed["next"]["step"], signed["next"]["channel"]) == ("Nothing to chase. Record what was signed.", "")
    inside = client.get(f"/api/accounts/{ids['Hart & Voss Logistics']}").json()
    assert inside["next"]["channel"] == "Internal"
    for page in (signed, inside):
        assert page["contact"] == NOTHING and page["contact_actions"] == []
    # a step that names no one who can be written to, while decision makers are on file: one of them may be
    nimble = client.get(f"/api/accounts/{ids['Nimblepath Software']}").json()
    assert nimble["next"]["who"] == "a CFO or General Counsel" and nimble["contact"]["button"]["label"] == "Email a decision maker"
    assert nimble["contact"]["button"]["person"] == nimble["contact_actions"][0]["id"] and not any(person["step"] for person in nimble["contact_actions"])


@pytest.fixture
def settings_copy(tmp_path, monkeypatch):
    """A copy of config/ that a test may break. Every reader of the settings reads the copy until the test ends."""
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    monkeypatch.setattr(loader, "CONFIG", folder)
    loader.load_all.cache_clear()
    yield folder
    loader.load_all.cache_clear()


def test_the_templates_are_read_strictly(built, settings_copy):
    """A step with no template, or a template that names a fact its step's reason does not use, is one sentence with
    the file and the place: on the company's page where the email would be (the rest of the page works on), and as
    the answer of the calendar file's address. Never a traceback, never an email with a fact made up."""
    client = _signed_in("daniel")
    abc = _ids(client)["ABC Corp"]
    path = settings_copy / "emails.yaml"
    text = path.read_text(encoding="utf-8")
    cases = [
        (text.replace("\n  A5:\n", "\n  A5_gone:\n"), "The settings file config/emails.yaml has no key 'A5' under steps."),
        (
            text.replace("on {proposal_date}, and I understand", "on {fee_text}, and I understand"),
            "The settings file config/emails.yaml has '{fee_text}' under steps > A5 > body, which is not a fact this step's reason uses (gc_name, legal_date, proposal_date) or one of first_name, company, sender, firm.",
        ),
        (text.replace('subject: "{company}: our proposal"', 'subject: "{company!r}: our proposal"'), "The settings file config/emails.yaml has '{company!r}' under steps > A15 > subject, which is not a placeholder the page can fill (a name in braces, such as {first_name})."),
        (text.replace("Kind regards,\n  {sender}", "Kind regards,\n  {sender\n"), "The settings file config/emails.yaml has a brace that is not closed under closing."),
        (text.replace("email: [Email, Call, Meeting]", "email: [Email, Post]"), "The settings file config/emails.yaml has 'Post' under channels > email, which is not a channel of config/action_playbook.yaml (Call, Email, Internal, Meeting)."),
        (text.replace('start: "10:00"', 'start: "10 am"'), "The settings file config/emails.yaml has '10 am' under invite > start, which is not a time of day written as HH:MM, for example 10:00."),
        (text.replace('  open: "Open in my email"\n', ""), "The settings file config/emails.yaml has no key 'open' under words."),
    ]
    for broken, said in cases:
        path.write_text(broken, encoding="utf-8")
        loader.load_all.cache_clear()
        said += " Put the file back as it was (git checkout config/emails.yaml) and start again."
        page = client.get(f"/api/accounts/{abc}")
        assert page.status_code == 200 and page.json()["next"]["step"] == "Offer the General Counsel a walkthrough of the terms.", said
        assert page.json()["contact"] == {**NOTHING, "problem": said} and page.json()["contact_actions"] == [], said
        reply = client.get(f"/api/accounts/{abc}/invite.ics?person=P-01215&review=2026-11-11")
        assert reply.status_code == 503 and reply.json() == {"problem": said}, said
    path.write_text(text, encoding="utf-8")
    loader.load_all.cache_clear()
    assert client.get(f"/api/accounts/{abc}").json()["contact"]["button"] == {"label": "Email Jordan Hale", "short": "Email", "person": "P-01215"}


def test_every_step_has_its_email_and_the_file_is_words_only(tmp_path, monkeypatch):
    """One subject and body for each step of the playbook, each naming only what it may; and like config/forecast.yaml,
    a change of a word in config/emails.yaml rebuilds nothing (it is read by the pages, not by the build)."""
    from calder_abm import db
    from dashboard.views import contact

    contact.check()
    steps = loader.read_settings("emails")["steps"]
    assert sorted(steps) == sorted(rule["id"] for rule in loader.load_all()["action_playbook"]["rules"])
    before = db.build_stamp()
    folder = tmp_path / "config"
    shutil.copytree(CONFIG, folder)
    (folder / "emails.yaml").write_text((CONFIG / "emails.yaml").read_text(encoding="utf-8").replace("Kind regards,", "Best wishes,"), encoding="utf-8")
    monkeypatch.setattr(db, "CONFIG", folder)
    assert "emails.yaml" in db._NOT_IN_BUILD and db.build_stamp() == before


def test_a_calendar_line_is_folded_and_never_inside_a_letter():
    """RFC 5545: at most 75 octets a line; a name in letters of several bytes is folded between letters."""
    from dashboard.views.contact import _fold
    from dashboard.views.contact import _text as escaped

    words = "Zoë Ångström, Søren Ødegård; and Łucja Żak: 10:00 to 10:30.\n" * 4
    line = "DESCRIPTION:" + escaped(words)
    folded = _fold(line)
    assert all(len(part.encode("utf-8")) <= 75 for part in folded.split("\r\n"))
    assert folded.replace("\r\n ", "") == line and "\\;" in line and "\\," in line and "\\n" in line
    assert _text(line.removeprefix("DESCRIPTION:")) == words


def test_the_pages_safety_headers_let_a_mailto_link_open_the_email_app():
    """"Open in my email" is a link to mailto:, a navigation the browser hands to the email app. The pages' policy has
    no directive that governs where a link may go (form-action governs forms only), so it is allowed; the browser
    check presses it with the policy on (scratch5/ui-email/browser_check.py)."""
    directives = {part.split()[0] for part in service.CSP.split(";") if part.strip()}
    assert "navigate-to" not in directives and "sandbox" not in directives and "default-src" in directives
