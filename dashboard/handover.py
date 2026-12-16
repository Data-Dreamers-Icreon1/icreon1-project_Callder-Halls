"""The handover sheet: one page to print or download with every open company of one account leader, for the colleague
who covers while they are on holiday or ill. "The knowledge is in the records, not in Daniel's head."

It holds only what the Today page and each company's page already show on the chosen review date, in the Today
page's order (its headings Act, Push, Verify, Revive, then Hold; dashboard/views/monday.py): for each company the
labels, the next step, who to call and why, at most three questions to confirm, the decision makers, the last two
client messages with their tone, and the newest note written here. Signed and Closed lost companies are left out.
Like the call sheet (dashboard/call_sheet.py, AGENTS.md rule 19) it calls no model, shows no rule code or score,
adds no judgement and orders nothing itself. Text from a file is escaped (rule 16).
"""

from __future__ import annotations

import re

from calder_abm.config_loader import load_all
from dashboard import ui, write_back
from dashboard.call_sheet import CLOSED_STAGES, MAX_PEOPLE, _e
from dashboard.queries import account_tones, newer_records, reviews, statements, tone_texts
from dashboard.views import account, monday, proof
from dashboard.views.words import asked, plural

MAX_QUESTIONS = account.QUESTIONS_SHOWN  # the company's page shows three questions to confirm, and folds the rest
MAX_MESSAGES = 2
ON_RECORD = "Everything here is on the record; open each company in the tool for the proof."
ONLY_OWN = "The handover sheet is for an account leader's own companies."
NONE_OPEN = "No open company names you as its owner on this date."
TONE_CAVEAT = "The tone is a reading of the words, not evidence."
# The words of the sheet, shared by the sheet (render) and the handover page (dashboard/views/handover_page.py).
TITLE = "Handover sheet"
FIRM_LINE = "Calder Hollis · AI Assurance and Controls"
LEADER_LABEL = "Account leader"
AS_OF = "As of"
PRINT = "Print this sheet"
STEP = "The next step"
WHO = "Who to call:"
WHY = "Why:"
NO_WHY = "No reason is written."
QUESTIONS = "Questions to confirm"
NO_QUESTIONS = "No open question is on the page for this company."
PEOPLE = "Decision makers"
NO_PEOPLE = "No decision maker is named on the record."
MESSAGES = "The last two client messages, and their tone"
NOTE = "The newest note written here"
# How the leader works is on the handover page only: it holds what the forecast said of finished sales
# and figures checked against chance, and this sheet carries neither (rules 19 and 34). The sheet says where it is.
WAY_LINE = "How {who} works is on the handover page in the tool, with this sheet. It is not printed here."
FOOT = (
    "Everything on this sheet is on each company's page in the tool, as of the date above. It was put together by written "
    "rules, not by AI, and it decides nothing. The companies and records are synthetic."
)


def more_questions(count: int) -> str:
    return f"{plural(count, 'more question is', 'more questions are')} on the company's page." if count else ""


def more_people(count: int) -> str:
    return f"and {count} more on the company's page" if count else ""

STYLE = """
* { box-sizing: border-box; }
body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #1a2230; margin: 0; background: #f4f5f7; font-size: 13px; line-height: 1.42; }
.sheet { background: #fff; max-width: 860px; margin: 18px auto; padding: 30px 36px 26px; border: 1px solid #d8dde3; }
.top { display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; border-bottom: 2px solid #123450; padding-bottom: 10px; margin-bottom: 12px; }
.kind { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: #5f6b7a; margin: 0 0 2px; }
h1 { font-size: 26px; margin: 0 0 4px; letter-spacing: -0.01em; }
.state { margin: 0; color: #1e4a6e; font-weight: 600; }
.meta { text-align: right; color: #5f6b7a; font-size: 12.5px; margin: 0; }
.meta b { color: #1a2230; font-weight: 600; }
.record { margin: 0 0 4px; font-weight: 600; }
.soft { color: #5f6b7a; font-size: 12px; }
.order { margin: 10px 0 18px; padding: 10px 14px; border: 1px solid #d8dde3; border-radius: 5px; }
.order p { margin: 2px 0; }
.group { margin: 22px 0 4px; padding: 0 0 4px 10px; border-left: 5px solid #6b7482; font-size: 17px; break-after: avoid; }
.group .n { font-size: 13px; font-weight: 400; color: #5f6b7a; }
.line { margin: 0 0 10px; color: #5f6b7a; font-size: 12.5px; break-after: avoid; }
.co { border: 1px solid #d8dde3; border-radius: 5px; padding: 12px 16px 6px; margin: 0 0 12px; break-inside: avoid; }
.co-top { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; }
h3 { font-size: 17px; margin: 0; }
.as-of { margin: 0; color: #5f6b7a; font-size: 12px; white-space: nowrap; }
.labels { margin: 2px 0 8px; color: #1e4a6e; font-weight: 600; font-size: 12.5px; }
.newer { margin: 0 0 8px; color: #8a540c; font-size: 12.5px; }
.step { border-left: 4px solid #123450; background: #f3f6f9; padding: 8px 12px; margin: 0 0 10px; }
.step .label { font-size: 10.5px; letter-spacing: 0.12em; text-transform: uppercase; color: #5f6b7a; margin: 0 0 2px; }
.step .action { font-size: 15px; font-weight: 600; margin: 0 0 3px; }
.step p { margin: 0 0 2px; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 0 24px; }
h4 { font-size: 10.5px; letter-spacing: 0.12em; text-transform: uppercase; color: #1e4a6e; margin: 0 0 4px; padding-bottom: 3px; border-bottom: 1px solid #d8dde3; }
.part { margin: 0 0 10px; }
ul { list-style: none; margin: 0; padding: 0; }
li { padding: 3px 0; border-bottom: 1px solid #eef0f3; }
li:last-child { border-bottom: 0; }
.when { color: #5f6b7a; }
.ask li { padding-left: 20px; position: relative; }
.ask li::before { content: ""; position: absolute; left: 0; top: 6px; width: 11px; height: 11px; border: 1.5px solid #5f6b7a; border-radius: 2px; }
.ask li.soft { padding-left: 0; }
.ask li.soft::before { display: none; }
.people li { display: inline; padding: 0; border: 0; }
.people b { white-space: nowrap; }
.people li:not(:last-child)::after { content: "; "; color: #5f6b7a; }
.body { white-space: pre-wrap; overflow-wrap: anywhere; }
.foot { color: #5f6b7a; font-size: 11.5px; border-top: 1px solid #d8dde3; padding-top: 8px; margin: 8px 0 0; }
.print { text-align: right; max-width: 860px; margin: 14px auto -6px; }
.print button { font: inherit; padding: 6px 16px; border: 1px solid #123450; background: #123450; color: #fff; border-radius: 5px; cursor: pointer; }
@page { size: letter; margin: 12mm; }
@media print {
  body { background: #fff; font-size: 11px; line-height: 1.36; }
  .sheet { border: 0; margin: 0; padding: 0; max-width: none; }
  .print { display: none; }
  .step, .group { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  h1 { font-size: 22px; }
  .co { padding: 9px 12px 4px; margin-bottom: 9px; }
}
"""


def file_name(leader: str, review: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9]+", "-", leader or "account-leader").strip("-") or "account-leader"
    return f"Handover-sheet-{safe}-{review}.html"


def in_order(found: monday.Sorted) -> list[tuple[str, list[dict]]]:
    """The person's open companies under the Today page's headings, in the Today page's own order: Act, Push, Verify
    and Revive each most attention points first (monday.sort_out), then Hold as the page lists it, under the step
    the rules chose (monday.hold). Signed and Closed lost companies are left out, and so are the companies of a leader
    the person covers for (found.owners): the sheet hands over the person's own companies, and a cover is never
    passed on (dashboard/access.py). Nothing is ordered here."""
    keep = lambda row: row["stage"] not in CLOSED_STAGES and row["account_id"] not in found.owners  # noqa: E731
    out = [(key, [row for row in found.groups[key] if keep(row)]) for key in monday.NEEDED]
    rest = {row["account_id"]: row for row in found.groups["rest"] if keep(row)}
    out.append(("rest", [rest[item["id"]] for group in monday.hold(list(rest.values())) for item in group["companies"]]))
    return [(key, rows) for key, rows in out if rows]


def company(conn, row: dict, review: str, user: dict, info: dict, last: str, tones: dict) -> dict:
    """One company as the sheet shows it. Every item is one the company's page shows on this date."""
    rules = load_all()["tone"]
    account_id = row["account_id"]
    said = statements(conn, account_id, review)
    # the questions, as the company's page lists them: a statement of what is not on the file is not one (words.asked)
    questions = asked(list(dict.fromkeys(ui.plain(item["text"]) for item in said if item["kind"] == "UNKNOWN")))[0]
    people = proof.people(conn, account_id, review).get("deciders") or []
    texts = tone_texts(conn, account_id, review, int(rules["window_days"])) if (tones.get(account_id) or {}).get("readings") else []
    client = [text for text in texts if text["source"] == "client_reply"][:MAX_MESSAGES]
    # oldest first: the last is the note dated last, and of one day's notes the one written last
    notes = write_back.notes_on(conn, account_id, review)
    newer = newer_records(conn, account_id) if review == last else 0
    labels = [chip["text"] for chip in account.chips(conn, row, review, user, info) if chip.get("text")]
    return {
        "id": account_id,
        "name": row["account_name"],
        "labels": labels,
        "tone_shown": any(label.startswith("Tone:") for label in labels) or bool(client),
        "newer": f"{plural(newer, 'record is', 'records are')} dated after {ui.long_date(review)}. {'It is' if newer == 1 else 'They are'} not counted on this sheet."
        if newer
        else "",
        "step": row["title"] or "No action was chosen.",
        "who": row["who"] or "Not named",
        "channel": row["channel"] if row.get("channel") and row["channel"] != "None" else "",
        "why": row["reason"] or "",
        "questions": questions[:MAX_QUESTIONS],
        "more_questions": max(0, len(questions) - MAX_QUESTIONS),
        "more_questions_words": more_questions(max(0, len(questions) - MAX_QUESTIONS)),
        "people": [{"name": person["name"], "role": person["role"], "tags": person["tags"]} for person in people[:MAX_PEOPLE]],
        "more_people": max(0, len(people) - MAX_PEOPLE),
        "more_people_words": more_people(max(0, len(people) - MAX_PEOPLE)),
        "as_of": f"{AS_OF} {ui.long_date(review)}",
        "messages": [
            {
                "when": proof.tone_line(text, rules["labels"])["when"],
                "tone": text["tone"],
                "probable": "probable match" if text.get("probable") else "",
                "body": text["body"] or "",
            }
            for text in client
        ],
        "no_message": f"No message from the client is on the record in the {rules['window_days']} days before {ui.long_date(review)}.",
        "note": {"head": f"{ui.long_date(notes[-1]['day'])} · written at the firm by {notes[-1]['author'] or 'a person not named'}", "body": notes[-1]["body"]} if notes else None,
        "no_note": "No note was written here on this company.",
    }


def _first_name(leader: str) -> str:
    """The name How the leader works uses for them, "Daniel": the first name, or the whole name when it is one word or
    has a comma. The same rule as that part's own (its short name; tests/test_handover.py holds the two together):
    written again here because nothing but the handover page and the company's tab may read that part (rule 13)."""
    parts = (leader or "").split()
    return (parts[0] if len(parts) > 1 and "," not in leader else (leader or "").strip()) or "the account leader"


def content(conn, user: dict, review: str, info: dict | None = None) -> dict:
    """What the sheet holds, as plain data: whose companies, the review date, how many, and each open company under
    the Today page's heading, in the Today page's order."""
    info = info or {}
    dates = reviews(conn)
    said = monday.words()
    head, colour, lines = said["headings"], said["colours"], said["lines"]
    tones = account_tones(conn, review)
    last = dates[-1] if dates else review
    found = monday.sort_out(conn, dates, review, user)
    # each heading carries the number Today gives it (Today numbers every heading it draws; Hold has none), counted
    # without the companies of a leader the person covers for, which the sheet leaves out
    drawn = [key for key in monday.NEEDED if any(row["account_id"] not in found.owners for row in found.groups[key])]
    numbers = {key: index for index, key in enumerate(drawn, start=1)}
    groups = []
    for key, rows in in_order(found):
        groups.append(
            {
                "kind": key,
                "heading": f"{numbers[key]}. {head[key]}" if key in numbers else head[key],
                "word": f"{len(rows)} to {head[key].lower()}",
                "colour": colour.get(key, monday.GREY),
                "count": plural(len(rows), "company", "companies"),
                "line": lines.get(key) or f"{plural(len(rows), 'company needs', 'companies need')} nothing this week.",
                "companies": [company(conn, row, review, user, info, last, tones) for row in rows],
            }
        )
    total = sum(len(group["companies"]) for group in groups)
    closed = len([row for row in found.rows if row["account_id"] not in found.owners]) - total
    return {
        "leader": user.get("name") or "",
        "review": review,
        "review_words": ui.long_date(review),
        "count": total,
        "state": f"{plural(total, 'open company', 'open companies')}, in the order of the Today page: " + ", ".join(group["word"] for group in groups) + "."
        if total
        else NONE_OPEN,
        "left_out": f"{plural(closed, 'company that is', 'companies that are')} Signed or Closed lost {'is' if closed == 1 else 'are'} not on this sheet." if closed else "",
        # the same count as a number, for the handover page's figure (look B); the sheet itself prints the sentence
        "left_out_n": closed,
        "on_record": ON_RECORD,
        "way_line": WAY_LINE.format(who=_first_name(user.get("name") or "")),
        "groups": groups,
    }


def _company_html(item: dict, review_words: str) -> str:
    who = _e(item["who"]) + (f" · {_e(item['channel'])}" if item["channel"] else "")
    questions = "".join(f"<li>{_e(question)}</li>" for question in item["questions"])
    if item["more_questions"]:
        questions += f'<li class="soft">{_e(more_questions(item["more_questions"]))}</li>'
    if not questions:
        questions = f'<li class="soft">{_e(NO_QUESTIONS)}</li>'
    people = "".join(
        f'<li><b>{_e(person["name"])}</b> · {_e(person["role"])}' + (f' <span class="soft">({_e(person["tags"])})</span>' if person["tags"] else "") + "</li>"
        for person in item["people"]
    )
    if item["more_people"]:
        people += f'<li class="soft">{_e(more_people(item["more_people"]))}</li>'
    if not people:
        people = f'<li class="soft">{_e(NO_PEOPLE)}</li>'
    messages = "".join(
        f'<li><span class="when">{_e(message["when"])} · {_e(message["tone"])}'
        + (f" · {_e(message['probable'])}" if message["probable"] else "")
        + f'</span><br><span class="body">“{_e(message["body"])}”</span></li>'
        for message in item["messages"]
    ) or f'<li class="soft">{_e(item["no_message"])}</li>'
    caveat = f'<p class="soft" style="margin:4px 0 0">{_e(TONE_CAVEAT)}</p>' if item["tone_shown"] else ""
    note = (
        f'<li><span class="when">{_e(item["note"]["head"])}</span><br><span class="body">“{_e(item["note"]["body"])}”</span></li>'
        if item["note"]
        else f'<li class="soft">{_e(item["no_note"])}</li>'
    )
    newer = f'<p class="newer">{_e(item["newer"])}</p>' if item["newer"] else ""
    return f"""
  <section class="co">
    <div class="co-top"><h3>{_e(item["name"])}</h3><p class="as-of">{_e(AS_OF)} {_e(review_words)}</p></div>
    <p class="labels">{_e(" · ".join(item["labels"]))}</p>
    {newer}
    <div class="step">
      <p class="label">{_e(STEP)}</p>
      <p class="action">{_e(item["step"])}</p>
      <p>{_e(WHO)} <b>{who}</b></p>
      <p>{_e(WHY)} {_e(item["why"]) or _e(NO_WHY)}</p>
    </div>
    <div class="cols">
      <div>
        <div class="part"><h4>{_e(QUESTIONS)}</h4><ul class="ask">{questions}</ul></div>
        <div class="part"><h4>{_e(PEOPLE)}</h4><ul class="people">{people}</ul></div>
      </div>
      <div>
        <div class="part"><h4>{_e(MESSAGES)}</h4><ul>{messages}</ul>{caveat}</div>
        <div class="part"><h4>{_e(NOTE)}</h4><ul>{note}</ul></div>
      </div>
    </div>
  </section>"""


def render(sheet: dict) -> str:
    """The sheet as one HTML page. Every piece of text is escaped; the only script is the Print button's one line."""
    order = "".join(
        f'<p><b>{_e(group["heading"])}</b> ({_e(group["count"])}): {_e(", ".join(item["name"] for item in group["companies"]))}.</p>' for group in sheet["groups"]
    )
    body = "".join(
        f'<h2 class="group" style="border-left-color:{_e(group["colour"])}">{_e(group["heading"])} <span class="n">· {_e(group["count"])}</span></h2>'
        f'<p class="line">{_e(group["line"])}</p>' + "".join(_company_html(item, sheet["review_words"]) for item in group["companies"])
        for group in sheet["groups"]
    )
    left_out = f'<p class="soft">{_e(sheet["left_out"])}</p>' if sheet["left_out"] else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(TITLE)}: {_e(sheet["leader"])}, {_e(sheet["review_words"])}</title>
<style>{STYLE}</style>
</head>
<body>
<div class="print"><button type="button" onclick="window.print()">{_e(PRINT)}</button></div>
<div class="sheet">
  <div class="top">
    <div>
      <p class="kind">{_e(TITLE)}</p>
      <h1>{_e(sheet["leader"])}</h1>
      <p class="state">{_e(sheet["state"])}</p>
    </div>
    <p class="meta">{_e(FIRM_LINE)}<br>{_e(LEADER_LABEL)} <b>{_e(sheet["leader"])}</b><br>{_e(AS_OF)} <b>{_e(sheet["review_words"])}</b></p>
  </div>
  <p class="record">{_e(sheet["on_record"])}</p>
  {left_out}
  {f'<div class="order">{order}</div>' if order else ""}
  {body}
  <p class="foot">{_e(sheet["way_line"])}</p>
  <p class="foot">{_e(FOOT)}</p>
</div>
</body>
</html>
"""


def build(conn, user: dict, review: str, info: dict | None = None) -> str:
    """The handover sheet of the person signed in, as one HTML page that prints."""
    return render(content(conn, user, review, info))
