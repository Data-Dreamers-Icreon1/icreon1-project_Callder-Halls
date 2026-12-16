"""Write practice/linked/: two small CRM exports whose files point to each other by ID, not by company name.

Synthetic data only (.example addresses). The companies are companies of the demonstration's own target list, so
each one is a real company on the list, and the people are the demonstration's own contacts. The ids are the CRM's
own and are not on the list: the company file is what ties an id to a company.

- hubspot/: six files with the headings of the six files Prithvi chose on November 24, 2026 (companies, contacts,
  deals, activities, emails, a document register), HubSpot's deal stages (appointmentscheduled, qualifiedtobuy,
  presentationscheduled, decisionmakerboughtin, contractsent, closedwon, closedlost) and a deals file that carries
  only "Last modified date". The document register's headings are assumed: his own file was not at hand.
- salesforce/: Account, Contact, Opportunity, Task, Event and EmailMessage as the Data Loader and the weekly export
  write them (API field names, 18-character ids, dates with a time of day), Salesforce's stage names, and a few
  15-character ids, as a report writes them.

Each set has rows made to go wrong on purpose: a company named otherwise than the company file names it (a
renamed company), an id that points nowhere, a contact who left, a row with no id at all (linked by its name),
a row with only a contact's or a deal's id, values the settings do not know, and rows about another account
leader's companies. tests/test_linked_exports.py holds what the tool must make of them.

Run from the project folder:  python practice/linked/make_linked.py
"""

from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
FIRM = "calderhollis.example"


def _demo(name: str) -> list[dict]:
    with (PROJECT / "data" / "clean" / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


_COMPANIES = {row["account_id"]: row for row in _demo("target_accounts.csv")}
_CONTACTS = _demo("crm_contacts.csv")


def company(account_id: str) -> dict:
    """A company of the demonstration's target list, by its id on the list: never typed here."""
    return _COMPANIES[account_id]


def who(account_id: str, role: str = "CFO") -> dict:
    """This company's contact in this role, as the demonstration's contact list has them."""
    name = company(account_id)["company_name"]
    for row in _CONTACTS:
        if row["company_name"] == name and row["role"] == role:
            first, _, last = row["person_name"].partition(" ")
            return {"first": first, "last": last, "name": row["person_name"], "role": role, "email": row["email"]}
    raise LookupError(f"{name} has no {role} on the contact list.")


def write(folder: Path, name: str, headings: list[str], rows: list[list]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(headings)
        for row in rows:
            assert len(row) == len(headings), (name, row)
            writer.writerow(row)


# ----------------------------------------------------------------------------- HubSpot

# The CRM's id for each company -> the company on the list. The last two belong to another account leader.
HUB = {
    "C-2001": "ACC-009",  # Brightspan Utilities
    "C-2002": "ACC-013",  # Drumlin Foods
    "C-2003": "ACC-017",  # Bramble Payments
    "C-2004": "ACC-021",  # Nimblepath Software
    "C-2005": "ACC-085",  # Blue Gate Retail
    "C-2006": "ACC-105",  # Oak Line Bank
    "C-2007": "ACC-006",  # Sable Harbor Bank (Sofia Lindqvist)
    "C-2008": "ACC-014",  # Keswick Retail Group (Sofia Lindqvist)
}
RENAMED = "Bramble Pay Ltd"  # what older rows still call Bramble Payments
NOWHERE = "Harrow Vale Mills"  # a company whose id is not in the company file
DAY = "2026-11-22"  # the day of the export


def hubspot(folder: Path) -> None:
    def name(cid: str) -> str:
        return company(HUB[cid])["company_name"]

    def site(cid: str) -> str:
        return company(HUB[cid])["website_domain"]

    # the company file writes Oak Line Bank as one word: it is the same company by its website
    companies = [[cid, "Oakline Bank" if cid == "C-2006" else name(cid), site(cid)] for cid in HUB]
    write(folder, f"Company_export_{DAY}.csv", ["Company ID", "Company name", "Domain name"], companies)

    people = [
        ("K-3001", "C-2001", "CFO", ""),
        ("K-3002", "C-2002", "CFO", ""),
        ("K-3003", "C-2002", "General Counsel", ""),
        ("K-3004", "C-2003", "CFO", ""),
        ("K-3005", "C-2004", "CFO", ""),
        ("K-3006", "C-2004", "Director of IT", "2026-11-13"),  # left the company
        ("K-3007", "C-2005", "CFO", ""),
        ("K-3008", "C-2006", "CFO", ""),
        ("K-3009", "C-2007", "CFO", ""),
    ]
    contacts = []
    for kid, cid, role, left in people:
        person = who(HUB[cid], role)
        contacts.append([kid, cid, person["first"], person["last"], role, person["email"], left])
    contacts.append(["K-3010", "C-9999", "Petra", "Lindholm", "COO", "petra.lindholm@harrowvale.example", ""])  # its company id points nowhere
    write(folder, f"Contact_export_{DAY}.csv", ["Contact ID", "Associated company ID", "First name", "Last name", "Job title", "Email", "Left company date"], contacts)

    deals = [
        ["D-4001", "AI assurance review", name("C-2001"), "C-2001", "New business", "presentationscheduled", "310000", "USD", "2026-11-17", "2027-02-15"],
        ["D-4002", "Controls readiness", name("C-2002"), "C-2002", "New business", "contractsent", "280000", "USD", "2026-11-18", "2027-01-20"],
        ["D-4003", "AI assurance review", RENAMED, "C-2003", "New business", "qualifiedtobuy", "150000", "USD", "2026-11-16", "2027-03-01"],
        ["D-4004", "Model risk controls", name("C-2004"), "C-2004", "New business", "decisionmakerboughtin", "260000", "USD", "2026-11-19", "2027-01-31"],
        ["D-4005", "AI assurance review", name("C-2005"), "C-2005", "New business", "appointmentscheduled", "", "USD", "2026-11-17", "2027-04-01"],
        ["D-4006", "AI assurance review", name("C-2007"), "C-2007", "New business", "closedlost", "300000", "USD", "2026-11-18", "2026-11-18"],
        ["D-4007", "Controls readiness", name("C-2008"), "C-2008", "New business", "closedwon", "340000", "USD", "2026-11-19", "2026-11-19"],
        ["D-4008", "AI assurance review", NOWHERE, "C-8888", "New business", "qualifiedtobuy", "200000", "USD", "2026-11-17", "2027-03-15"],  # id points nowhere
        ["D-4009", "AI assurance review", name("C-2006"), "C-2006", "New business", "Legal review", "180000", "USD", "2026-11-18", "2027-02-01"],  # a stage of the firm's own
        ["D-4010", "Second phase", name("C-2002"), "", "New business", "qualifiedtobuy", "90000", "USD", "2026-11-19", "2027-05-01"],  # no id: by its name
    ]
    write(folder, f"Deal_export_{DAY}.csv", ["Deal ID", "Deal name", "Company name", "Associated company ID", "Pipeline", "Deal stage", "Amount", "Currency", "Last modified date", "Expected close date"], deals)

    activities = [
        ["A-5001", name("C-2001"), "C-2001", "2026-11-16", "2026-11-17", "Meeting with decision maker", "Held", "Terms and timing", "", "K-3001"],
        ["A-5002", "", "C-2002", "2026-11-17", "2026-11-17", "Discovery meeting", "Held", "Scoping call", "", "K-3002"],  # no name: the id alone
        ["A-5003", RENAMED, "C-2003", "2026-11-16", "2026-11-16", "Meeting requested", "Open", "Asked for a first meeting", "", "K-3004"],  # the name differs
        ["A-5004", "", "", "2026-11-18", "2026-11-19", "Discovery meeting", "Held", "First scoping conversation", "", "K-3005"],  # only a contact's id
        ["A-5005", name("C-2005"), "", "2026-11-17", "2026-11-18", "Meeting requested", "Open", "Asked for a meeting", "", ""],  # no id: by its name
        ["A-5006", NOWHERE, "C-8888", "2026-11-17", "2026-11-17", "Discovery meeting", "Held", "Scoping call", "", ""],  # id points nowhere
        ["A-5007", name("C-2007"), "C-2007", "2026-11-18", "2026-11-18", "Discovery meeting", "Held", "Scoping call", "", "K-3009"],
        ["A-5008", name("C-2006"), "C-2006", "2026-11-18", "2026-11-18", "CALL", "Connected", "Checked in", "", "K-3008"],  # HubSpot's own word
        ["A-5009", name("C-2002"), "C-2002", "2026-11-19", "2026-11-19", "EMAIL", "Sent", "Sent the draft terms", "", "K-3003"],
        ["A-5010", name("C-2004"), "C-2004", "2026-11-19", "2026-11-20", "MEETING", "Held", "Follow-up", "", "K-7777"],  # the contact's id points nowhere
        ["A-5011", name("C-2008"), "C-2008", "2026-11-19", "2026-11-19", "Meeting with decision maker", "Held", "Signing", "", ""],
        ["A-5012", name("C-2002"), "C-2001", "2026-11-20", "2026-11-20", "Meeting requested", "Open", "Asked for a walkthrough", "", "K-3001"],  # the name is another company's
    ]
    write(folder, f"Activity_export_{DAY}.csv", ["Activity ID", "Company name", "Associated company ID", "Activity date", "Logged date", "Activity type", "Outcome", "Subject", "Notes", "Contact ID"], activities)

    daniel = f"daniel.reyes@{FIRM}"
    emails = [
        ["M-6001", name("C-2001"), who(HUB["C-2001"])["email"], daniel, "2026-11-17", "Re: terms", "Thank you. The terms look right to us and we are pleased with the plan."],
        ["M-6002", "", who(HUB["C-2002"])["email"], daniel, "2026-11-18", "Re: draft", "We have the draft. I will come back to you after our committee meets."],  # no name: the sender's address
        ["M-6003", name("C-2001"), daniel, who(HUB["C-2001"])["email"], "2026-11-18", "Next steps", "Thank you for your time on Monday. I have attached the timetable."],  # sent by the firm
        ["M-6004", name("C-2007"), who(HUB["C-2007"])["email"], f"sofia.lindqvist@{FIRM}", "2026-11-18", "Re: proposal", "We have decided not to go ahead this year. Thank you for your work."],
        ["M-6005", RENAMED, who(HUB["C-2003"])["email"], daniel, "2026-11-19", "Meeting", "Could we find a time next week? I would like our controller to join."],  # the old name, a known sender
        ["M-6006", name("C-2005"), "g.vargas.home@mailbox.example", daniel, "2026-11-19", "Re: seminar", "Happy to meet. Tuesday or Wednesday would suit me."],  # an address the contacts file does not have
    ]
    write(folder, f"Email_export_{DAY}.csv", ["Message ID", "Company name", "From", "To", "Date sent", "Subject", "Body"], emails)

    documents = [
        ["DOC-7001", "Proposal - controls readiness", "Proposal", "Sent", name("C-2002"), "C-2002", "D-4002", "2026-11-18", "2026-11-18", "Daniel Reyes"],
        ["DOC-7002", "Engagement letter", "Engagement letter", "Signed", name("C-2008"), "C-2008", "D-4007", "2026-11-19", "2026-11-19", "Sofia Lindqvist"],  # a status the settings do not know
        ["DOC-7003", "Proposal - AI assurance review", "Proposal", "Draft", name("C-2001"), "C-2001", "D-4001", "", "2026-11-17", "Daniel Reyes"],  # not sent yet: no day
        ["DOC-7004", "Proposal - model risk controls", "Proposal", "Sent", "", "", "D-4004", "2026-11-19", "2026-11-19", "Daniel Reyes"],  # only a deal's id
        ["DOC-7005", "Mutual NDA", "NDA", "Sent", name("C-2005"), "C-2005", "D-4005", "2026-11-17", "2026-11-17", "Daniel Reyes"],
        ["DOC-7006", "Proposal - AI assurance review", "Proposal", "Sent", name("C-2007"), "", "D-9999", "2026-11-12", "2026-11-12", "Sofia Lindqvist"],  # the deal's id points nowhere
    ]
    write(folder, f"Document_export_{DAY}.csv", ["Document ID", "Document name", "Document type", "Document status", "Company name", "Associated company ID", "Related deal ID", "Sent date", "Last modified date", "Owner"], documents)


# ----------------------------------------------------------------------------- Salesforce

_B62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_SUFFIX = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


def sf15(prefix: str, number: int) -> str:
    """A 15-character Salesforce id: the object's three characters, then twelve more."""
    tail = ""
    n = number * 7919 + 104729  # spread the letters, upper and lower case, as real ids have them
    while n:
        n, rest = divmod(n, 62)
        tail = _B62[rest] + tail
    return prefix + "Hs" + tail.rjust(10, "0")


def sf18(prefix: str, number: int) -> str:
    """The same id as an export writes it: 18 characters, the last three worked out from the capitals of the first
    fifteen (Salesforce's own rule), so it can be compared without minding upper and lower case."""
    short = sf15(prefix, number)
    suffix = ""
    for start in (0, 5, 10):
        bits = sum(1 << index for index, char in enumerate(short[start : start + 5]) if char.isupper())
        suffix += _SUFFIX[bits]
    return short + suffix


# The CRM's account number -> the company on the list. The last two belong to another account leader.
SF = {
    1: "ACC-045",  # South Line Bank
    2: "ACC-061",  # Silver Gate Retail
    3: "ACC-077",  # Golden Glen Clinics
    4: "ACC-093",  # Red Line Bank
    5: "ACC-117",  # River Peak Health
    6: "ACC-003",  # Alcott Insurance (Tom Becker)
    7: "ACC-007",  # (Tom Becker)
}
SF_RENAMED = "Silvergate Stores"  # what an older record still calls Silver Gate Retail


def salesforce(folder: Path) -> None:
    def acc(n: int) -> str:
        return sf18("001", n)

    def name(n: int) -> str:
        return company(SF[n])["company_name"]

    def stamp(day: str, clock: str = "09:30:00") -> str:
        return f"{day}T{clock}.000Z"

    accounts = []
    for n in SF:
        row = company(SF[n])
        # the CRM writes Red Line Bank with its legal ending: the same company
        accounts.append([acc(n), name(n) + ", Inc." if n == 4 else name(n), row["website_domain"], "Prospect", row["industry"], row["account_owner"]])
    write(folder, "Account.csv", ["Id", "Name", "Website", "Type", "Industry", "Owner.Name"], accounts)

    people = [(1, 1, "CFO", ""), (2, 2, "CFO", ""), (3, 3, "CFO", ""), (4, 4, "CFO", "2026-11-12"), (5, 5, "CFO", ""), (6, 6, "CFO", "")]
    contacts = []
    for k, n, role, left in people:
        person = who(SF[n], role)
        contacts.append([sf18("003", k), acc(n), person["first"], person["last"], role, person["email"], left])
    contacts.append([sf18("003", 9), sf18("001", 99), "Petra", "Lindholm", "COO", "petra.lindholm@harrowvale.example", ""])  # its account id points nowhere
    write(folder, "Contact.csv", ["Id", "AccountId", "FirstName", "LastName", "Title", "Email", "Left_Company_Date__c"], contacts)

    def opp(n: int) -> str:
        return sf18("006", n)

    opportunities = [
        [opp(1), acc(1), "South Line Bank - AI assurance", "Proposal/Price Quote", "320000", "2027-01-29", "2026-11-17", stamp("2026-11-17", "16:05:00"), "false", "false", "Daniel Reyes"],
        [opp(2), acc(2), "Silver Gate Retail - controls", "Needs Analysis", "210000", "2027-03-31", "2026-11-16", stamp("2026-11-18"), "false", "false", "Daniel Reyes"],
        [opp(3), acc(3), "Golden Glen Clinics - AI assurance", "Qualification", "", "2027-04-30", "2026-11-18", stamp("2026-11-18"), "false", "false", "Daniel Reyes"],
        [opp(4), acc(4), "Red Line Bank - AI assurance", "Negotiation/Review", "275000", "2026-12-18", "2026-11-19", stamp("2026-11-19"), "false", "false", "Daniel Reyes"],
        [opp(5), acc(6), "Alcott Insurance - renewal", "Closed Lost", "250000", "2026-11-18", "2026-11-18", stamp("2026-11-18"), "true", "false", "Tom Becker"],
        [opp(6), sf18("001", 98), "Harrow Vale Mills - AI assurance", "Prospecting", "100000", "2027-06-30", "2026-11-17", stamp("2026-11-17"), "false", "false", "Daniel Reyes"],  # id points nowhere
        [opp(7), acc(5), "River Peak Health - AI assurance", "Security Review", "190000", "2027-02-26", "2026-11-19", stamp("2026-11-20"), "false", "false", "Daniel Reyes"],  # a stage of the firm's own
    ]
    write(folder, "Opportunity.csv", ["Id", "AccountId", "Name", "StageName", "Amount", "CloseDate", "LastStageChangeDate", "LastModifiedDate", "IsClosed", "IsWon", "Owner.Name"], opportunities)

    def con(k: int) -> str:
        return sf18("003", k)

    tasks = [
        [sf18("00T", 1), con(1), opp(1), acc(1), "Call the CFO about the quote", "2026-11-16", stamp("2026-11-16"), "Call", "Completed", "Daniel Reyes"],
        [sf18("00T", 2), con(2), sf15("006", 2), "", "Email: agenda for the working session", "2026-11-17", stamp("2026-11-17"), "Email", "Completed", "Daniel Reyes"],  # a 15-character id, no account id
        [sf18("00T", 3), con(3), "", "", "Follow up after the seminar", "2026-11-18", stamp("2026-11-18"), "Task", "Completed", "Daniel Reyes"],  # only a contact's id
        [sf18("00T", 4), "", sf18("006", 97), "", "Call back", "2026-11-18", stamp("2026-11-18"), "Call", "Completed", "Daniel Reyes"],  # WhatId points nowhere
        [sf18("00T", 5), con(6), opp(5), acc(6), "Call about the decision", "2026-11-18", stamp("2026-11-19"), "Call", "Completed", "Tom Becker"],
    ]
    write(folder, "Task.csv", ["Id", "WhoId", "WhatId", "AccountId", "Subject", "ActivityDate", "CreatedDate", "TaskSubtype", "Status", "Owner.Name"], tasks)

    events = [
        [sf18("00U", 1), con(1), opp(1), acc(1), "Terms with the CFO", stamp("2026-11-17", "15:00:00"), stamp("2026-11-17", "17:10:00"), "Executive Meeting", "Daniel Reyes"],
        [sf18("00U", 2), con(2), "", "", "Scoping", stamp("2026-11-16", "10:00:00"), stamp("2026-11-16", "12:00:00"), "Discovery Meeting", "Daniel Reyes"],  # only a contact's id
        [sf18("00U", 3), "", acc(3), "", "First conversation", stamp("2026-11-18", "11:00:00"), stamp("2026-11-18", "13:00:00"), "Discovery Meeting", "Daniel Reyes"],  # WhatId is the account
        [sf18("00U", 4), con(4), opp(4), acc(4), "Review", stamp("2026-11-19", "09:00:00"), stamp("2026-11-19", "10:00:00"), "Meeting", "Daniel Reyes"],  # Salesforce's own word
        [sf18("00U", 5), con(6), "", acc(6), "Decision call", stamp("2026-11-18", "14:00:00"), stamp("2026-11-18", "15:00:00"), "Executive Meeting", "Tom Becker"],
        [sf18("00U", 6), "", "", sf18("001", 98), "Scoping", stamp("2026-11-17", "10:00:00"), stamp("2026-11-17", "11:00:00"), "Discovery Meeting", "Daniel Reyes"],  # id points nowhere
    ]
    write(folder, "Event.csv", ["Id", "WhoId", "WhatId", "AccountId", "Subject", "ActivityDateTime", "CreatedDate", "Type", "Owner.Name"], events)

    daniel = f"daniel.reyes@{FIRM}"
    emails = [
        [sf18("02s", 1), opp(1), who(SF[1])["email"], who(SF[1])["name"], daniel, "true", stamp("2026-11-18", "08:12:00"), "Re: quote", "Thank you for the quote. It is clear and we are glad to move ahead."],
        [sf18("02s", 2), acc(2), who(SF[2])["email"], who(SF[2])["name"], daniel, "true", stamp("2026-11-17", "18:40:00"), "Re: agenda", "The agenda works. Please add our controller to the invitation."],
        [sf18("02s", 3), opp(1), daniel, "Daniel Reyes", who(SF[1])["email"], "false", stamp("2026-11-18", "09:00:00"), "Re: quote", "Thank you. I will send the engagement letter today."],  # sent by the firm
        [sf18("02s", 4), "", who(SF[5])["email"], who(SF[5])["name"], daniel, "true", stamp("2026-11-19", "12:30:00"), "Security review", "Our security team has a few questions before we can go on."],  # no id: the sender's address
        [sf18("02s", 5), opp(5), who(SF[6])["email"], who(SF[6])["name"], f"tom.becker@{FIRM}", "true", stamp("2026-11-18", "16:00:00"), "Re: renewal", "We are sorry to say we will not renew."],
    ]
    write(folder, "EmailMessage.csv", ["Id", "RelatedToId", "FromAddress", "FromName", "ToAddress", "Incoming", "MessageDate", "Subject", "TextBody"], emails)


def main() -> None:
    hubspot(HERE / "hubspot")
    salesforce(HERE / "salesforce")
    print(f"Wrote {HERE / 'hubspot'} and {HERE / 'salesforce'}")


if __name__ == "__main__":
    main()
