"""The forecast (dashboard/forecast.py): a small model learned from past sales, on the company's page only.

It must never read anything after its date, not even to learn; it must decide and store nothing; it must say what
it is, how it was made and how it did, on past moments of companies it had not seen and forward; and an account
leader's totals add up only their own companies. Prithvi's decision of November 27, 2026 (RULES.md rules 1 and 34).
The independent review of November 27, 2026 found twenty faults in the first version; the tests from "Found by the
review" on hold the fixes."""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
import warnings
from datetime import date, timedelta

import pytest

from calder_abm.db import connect, init_db
from calder_abm.paths import PROJECT
from dashboard import access, book, forecast
from dashboard.queries import pipeline_rows, reviews
from server import app as service

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"
FROM_THE_PAGE = {"X-Calder": "1"}
WORDS = forecast.settings()["words"]


@pytest.fixture
def conn(built):
    found = connect(book.current_db())
    yield found
    found.close()


def _row(conn, name: str) -> dict:
    return dict(conn.execute("SELECT account_id, account_name FROM accounts WHERE account_name = ?", (name,)).fetchone())


def _tables(conn) -> dict[str, str]:
    out = {}
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall():
        rows = conn.execute(f"SELECT * FROM {table}").fetchall()
        out[table] = hashlib.sha256(repr(sorted(tuple(row) for row in rows)).encode()).hexdigest()
    return out


def _small(tmp_path, records: list[tuple], name: str = "small.db") -> sqlite3.Connection:
    """A list of one company, Harbor Clinic (A1): records are (kind, happened, arrived, match, opportunity)."""
    conn = init_db(tmp_path / name)
    conn.execute("INSERT INTO accounts (account_id, account_name, relationship) VALUES ('A1', 'Harbor Clinic', 'new')")
    for index, (kind, happened, arrived, match, opportunity) in enumerate(records, start=1):
        conn.execute(
            "INSERT INTO signals (signal_id, account_id, record_id, opportunity_id, signal_type, occurred_at, received_at, match_confidence, counts_for_stage, source_file, summary) "
            "VALUES (?, 'A1', ?, ?, ?, ?, ?, ?, 1, 'test', '')",
            (index, index, opportunity, kind, happened, arrived, match),
        )
    return conn


def test_nothing_after_the_date_is_read_not_even_to_learn(built, conn, tmp_path):
    """The same list with every record dated or received after the review date taken out gives the same chances, the
    same tests and the same forward check, to the last digit."""
    checked = 0
    for review in reviews(conn)[:-1]:  # the dates with records after them
        cut = tmp_path / f"cut-{review}.db"
        shutil.copy2(book.current_db(), cut)
        trimmed = sqlite3.connect(cut)
        gone = trimmed.execute("DELETE FROM signals WHERE substr(occurred_at, 1, 10) > ? OR substr(received_at, 1, 10) > ?", (review, review)).rowcount
        trimmed.execute("DELETE FROM opportunities WHERE substr(opened_at, 1, 10) > ?", (review,))
        trimmed.commit()
        trimmed.close()
        assert gone > 0, review
        before = connect(cut)
        try:
            whole, alone = forecast.learn(conn, review), forecast.learn(before, review)
            assert (whole["moments"], whole["companies"], whole["signed"], whole["enough"]) == (alone["moments"], alone["companies"], alone["signed"], alone["enough"])
            if whole["enough"]:
                checked += 1
                assert whole["test"] == alone["test"] and list(whole["weights"]) == list(alone["weights"])
                assert forecast.chances(conn, review) == forecast.chances(before, review) != {}
                assert forecast.forward(conn, review) == forecast.forward(before, review)
        finally:
            before.close()
    assert checked >= 1


def test_a_record_counts_once_it_had_happened_and_arrived_and_a_probable_match_never(tmp_path):
    conn = _small(
        tmp_path,
        [
            ("crm_stage_claim", "2026-01-05", "2026-01-05", "confident", "A1-1"),
            ("discovery_meeting", "2026-02-01", "2026-02-01", "confident", "A1-1"),
            ("verbal_yes", "2026-03-01", "2026-04-20", "confident", "A1-1"),  # happened before the date, arrived after it
            ("proposal_sent", "2026-03-02", "2026-03-02", "probable", "A1-1"),  # a probable match never counts (rule 7)
            ("agreement_signed", "2026-05-01", "2026-05-01", "confident", "A1-1"),  # after the date
        ],
    )
    conf = forecast.settings()
    sale = forecast.history(conn, "2026-04-01", conf)["A1"][0]
    assert [record[0] for record in sale["records"]] == ["crm_stage_claim", "discovery_meeting"] and sale["end"] is None and sale["start"] == date(2026, 1, 5)
    values = dict(zip(forecast.INPUTS, forecast.inputs(sale, date(2026, 4, 1), conf)))
    assert values["discovery"] == 1.0 and values["verbal"] == 0.0 and values["proposal"] == 0.0
    later = forecast.history(conn, "2026-05-01", conf)["A1"]
    assert dict(zip(forecast.INPUTS, forecast.inputs(later[0], date(2026, 4, 25), conf)))["verbal"] == 1.0
    assert later[0]["ended"] == "signed" and later[0]["end"] == date(2026, 5, 1) and forecast.status(later) == "signed"
    # a moment is learned from only when its whole horizon had passed by the date
    assert forecast.moments({"A1": [sale]}, "2026-04-01", conf) == []
    conn.close()


def test_it_decides_nothing_and_stores_nothing(conn):
    review = reviews(conn)[-1]
    before, changes = _tables(conn), conn.total_changes
    for name in ("ABC Corp", "South Line Bank", "Hart & Voss Logistics", "Alcott Insurance"):
        forecast.company(conn, _row(conn, name), review, access.find("daniel"))
    assert conn.total_changes == changes and _tables(conn) == before


def test_the_same_list_gives_the_same_forecast(conn):
    review = reviews(conn)[-1]
    first = forecast.chances(conn, review)
    forecast._KEPT.clear()
    again = forecast.chances(conn, review)
    assert first == again and len(first) > 20 and all(0 < value < 1 for value in first.values())


def test_the_tab_says_what_it_is_how_it_was_made_and_how_it_did(conn):
    review = reviews(conn)[-1]
    page = forecast.company(conn, _row(conn, "ABC Corp"), review, access.find("daniel"))
    assert (page["title"], page["tag"], page["empty"]) == ("Forecast for this company", "Forecast", "")
    assert page["line"].endswith("that ABC Corp signs by May 10, 2027.") and page["line"].startswith(("About ", "Less than ", "More than "))
    assert page["not"] == WORDS["not"] and "can be wrong" in page["not"] and "does not change the next step" in page["not"]
    assert page["moved"] and page["moved_note"] == WORDS["moved_note"] and "It is not why a client signs." in page["moved_note"]
    assert all(item["effect"] in (WORDS["raises"], WORDS["lowers"]) for item in page["moved"]) and len(page["moved"]) <= forecast.settings()["shown_reasons"]
    assert len(page["how"]) == 3 and "made up" in page["how"][0] and "only what was on the record then" in page["how"][0]
    assert page["how"][1].startswith("Tested in 5 rounds on past moments of companies it had not seen.")
    assert page["how"][2].startswith("Given one moment that led to a signing and one that did not")
    # the forward check: six months before, learning only from what was on the record then
    checked = forecast.forward(conn, review)
    assert checked["enough"] and checked["day"] == "2026-05-15"
    assert page["forward"] == WORDS["forward"].format(day="May 15, 2026", count=checked["count"], expected=forecast._expected(checked["expected"], WORDS), months=6, signed=checked["signed"])
    # it is never worded from the stage labels' percentages, and it names no rule code or score
    text = " ".join([page["line"], page["not"], page["forward"], page["moved_note"], *page["how"], *(item["text"] for item in page["moved"]), *page["totals"]])
    for banned in ("%", "STG-", "ACT-", "A5", "priority", "points", "probability", "will sign", "referral"):
        assert banned not in text, banned
    # a company that signed, was lost or has no open opportunity has nothing to forecast, and says why
    lost = forecast.company(conn, _row(conn, "Alcott Insurance"), review)
    assert lost["empty"] == "Alcott Insurance's opportunity was lost. There is nothing to forecast." and not lost["line"] and not lost["moved"]
    learned = forecast.learn(conn, review)
    nobody = next(row for row in pipeline_rows(conn, review) if row["account_id"] not in learned["sales"])
    assert forecast.company(conn, nobody, review)["empty"].endswith("has no open opportunity on this date, so there is nothing to forecast.")
    signed = next(row for row in pipeline_rows(conn, review) if forecast.status(learned["sales"].get(row["account_id"])) == "signed")
    assert forecast.company(conn, signed, review)["empty"] == f"{signed['account_name']} has signed. There is nothing to forecast."


def test_too_little_history_on_an_early_date_says_so_in_good_english(conn, tmp_path):
    first = reviews(conn)[0]
    page = forecast.company(conn, _row(conn, "ABC Corp"), first)
    assert page["empty"].startswith("Too little history on this date to learn from:") and not page["line"] and not page["how"] and not page["how_title"]
    one = _small(tmp_path, [("crm_stage_claim", "2025-01-06", "2025-01-06", "confident", "A1-1"), ("agreement_signed", "2025-03-03", "2025-03-03", "confident", "A1-1")])
    said = forecast.company(one, {"account_id": "A1", "account_name": "Harbor Clinic"}, "2026-01-05")["empty"]
    assert "1 company signed within 6 months" in said and "1 companies" not in said
    one.close()


def test_the_totals_add_up_only_the_persons_own_companies(conn):
    review = reviews(conn)[-1]
    every = forecast.chances(conn, review)
    daniel = access.find("daniel")
    mine = {row["account_id"] for row in access.visible(daniel, pipeline_rows(conn, review))}
    own = {account_id: value for account_id, value in every.items() if account_id in mine}
    page = forecast.company(conn, _row(conn, "ABC Corp"), review, daniel)
    assert page["totals_title"] == "Your companies"
    assert page["totals"][0].startswith(f"Your {len(own)} companies with an open opportunity on this date: ")
    assert page["totals"][1].startswith(f"Across the practice, {len(every)} companies with an open opportunity: ") and page["totals"][1].endswith("their chances added up.")
    expected = sum(own.values())
    assert (f"about {int(expected + 0.5)} of them" in page["totals"][0]) if expected >= 0.5 else ("fewer than 1 of them" in page["totals"][0])
    # management: the practice only, under its own heading; another leader's company is never named, in any line
    anne = forecast.company(conn, _row(conn, "ABC Corp"), review, access.find("anne"))
    assert anne["totals_title"] == "The practice" and anne["totals"] == [page["totals"][1]]
    others = {row["account_name"] for row in pipeline_rows(conn, review)} - {row["account_name"] for row in access.visible(daniel, pipeline_rows(conn, review))}
    assert not [name for name in others if name in " ".join(page["totals"])]


def test_the_company_page_has_the_tab_and_the_backup_draws_the_same_words(built, conn, app_as):
    review = reviews(conn)[-1]
    client = TestClient(service.create_app(), base_url=HOME)
    assert client.post("/api/session", json={"person": "daniel", "passcode": access.find("daniel")["passcode"]}, headers=FROM_THE_PAGE).status_code == 200
    abc = _row(conn, "ABC Corp")
    found = client.get(f"/api/accounts/{abc['account_id']}/forecast?review={review}").json()
    page = client.get(f"/api/accounts/{abc['account_id']}?review={review}").json()
    proof = client.get(f"/api/accounts/{abc['account_id']}/proof?review={review}").json()
    # December 1, 2026: the Forecast is the last action at the top of the page, read on its own address; it is no
    # longer a tab of Background and proof, and the proof no longer carries it
    # (December 12, 2026, side branch trained-model: the Trained model comes after it, and decides nothing either)
    assert [action["key"] for action in page["actions"]][-2:] == ["forecast", "trained"] and "Forecast" not in proof["tabs"] and "forecast" not in proof
    proof = {"forecast": found}
    # the part is forecast.company's own answer, with its chance as ten marks beside it (the build specification, 4.3)
    added = ("chance", "both", "test_line", "how_bands", "n", "of", "tag_short", "by", "by_short", "figure_label", "moved_title_short")
    tab = {key: value for key, value in proof["forecast"].items() if key not in added}
    # each line's few words, and which way it moved the chance as a key and a glyph, added by the page's view
    tab["moved"] = [{key: value for key, value in item.items() if key not in ("short", "kind", "glyph")} for item in tab["moved"]]
    assert tab == forecast.company(conn, abc, review, access.find("daniel")) and proof["forecast"]["chance"]["of"] == 10
    # the backup dashboard: the same function, the same lines
    at = app_as("daniel", timeout=120, page="Account")
    shown = " ".join(item.value for item in at.main.markdown)
    assert proof["forecast"]["line"] in shown and proof["forecast"]["not"] in shown and proof["forecast"]["moved_note"] in shown and proof["forecast"]["forward"] in shown


# ----------------------------------------------------------------------------- found by the review of November 27


def test_each_opportunity_is_its_own_sale(conn, tmp_path):
    """Lantern & Coe's first opportunity signed; on November 11, 2025 its second was open, and it is forecast."""
    page = forecast.company(conn, _row(conn, "Lantern & Coe"), "2025-11-11")
    assert page["line"].startswith(("About ", "Less than ", "More than ")) and "Lantern & Coe signs by May 10, 2026." in page["line"]
    sales = forecast.learn(conn, "2025-11-11")["sales"][_row(conn, "Lantern & Coe")["account_id"]]
    assert [sale["opportunity"] for sale in sales] == ["LANTERN-1", "LANTERN-2"] and sales[0]["ended"] == "signed" and sales[1]["end"] is None
    # a loss recorded before the company's opportunity opened does not close it
    small = _small(
        tmp_path,
        [("opportunity_lost", "2025-02-01", "2025-02-01", "confident", ""), ("crm_stage_claim", "2025-03-03", "2025-03-03", "confident", "A1-1")],
    )
    assert forecast.status(forecast.history(small, "2025-06-01", forecast.settings())["A1"]) == "open"
    small.close()


def test_an_opportunity_starts_only_once_its_crm_record_counted(tmp_path):
    conf = forecast.settings()
    late = _small(tmp_path, [("crm_stage_claim", "2025-03-03", "2025-06-10", "confident", "A1-1")])
    assert "A1" not in forecast.history(late, "2025-06-01", conf) and forecast.history(late, "2025-06-10", conf)["A1"][0]["known"] == date(2025, 6, 10)
    late.close()
    (tmp_path / "small.db").unlink()
    probable = _small(tmp_path, [("crm_stage_claim", "2025-03-03", "2025-03-03", "probable", "A1-1")])
    assert forecast.history(probable, "2025-06-01", conf) == {}
    probable.close()


def test_time_since_is_from_the_day_it_happened_and_zero_days_are_said_as_this_date(tmp_path):
    conn = _small(
        tmp_path,
        [("crm_stage_claim", "2026-01-05", "2026-01-05", "confident", "A1-1"), ("meeting_decider", "2026-03-27", "2026-03-31", "confident", "A1-1")],
    )
    sale = forecast.history(conn, "2026-03-31", forecast.settings())["A1"][0]
    assert forecast._reason("since_client", sale, date(2026, 3, 31), forecast.settings()) == "The client last took part 4 days before this date."
    conn.close()
    (tmp_path / "small.db").unlink()
    fresh = _small(tmp_path, [("crm_stage_claim", "2026-03-31", "2026-03-31", "confident", "A1-1")])
    sale = forecast.history(fresh, "2026-03-31", forecast.settings())["A1"][0]
    assert forecast._reason("since_step", sale, date(2026, 3, 31), forecast.settings()) == WORDS["since_step_none_today"]
    assert forecast._reason("since_client", sale, date(2026, 3, 31), forecast.settings()) == WORDS["since_client_none_today"]
    fresh.close()


def test_an_open_check_is_not_also_a_setback_and_no_program_is_read():
    conf = forecast.settings()
    opens_and_holds = {kind for pair in conf["checks"] for kind in pair} | {"conflict_open", "acceptance_held"}
    assert not set(conf["setbacks"]) & opens_and_holds
    read = set(conf["step_forward"]) | set(conf["client_took_part"]) | set(conf["setbacks"]) | {kind for pair in conf["checks"] for kind in pair}
    for kind in ("referral_received", "event_attend", "webinar_attend", "content_download", "outreach_sent", "ad_impression", "website_visit"):
        assert kind not in read, kind


def test_what_moved_it_most_names_the_inputs_that_moved_it_most(conn):
    review = reviews(conn)[-1]
    conf = forecast.settings()
    learned = forecast.learn(conn, review)
    for name in ("Fenwick Goods", "ABC Corp", "Hart & Voss Logistics", "South Line Bank"):
        row = _row(conn, name)
        sale = forecast.open_sale(learned["sales"][row["account_id"]])
        import numpy as np

        effects = learned["weights"][1:] * (np.array(forecast.inputs(sale, date.fromisoformat(review), conf)) - learned["average"])
        largest = [index for index in sorted(range(len(forecast.INPUTS)), key=lambda index: -abs(effects[index])) if abs(effects[index]) >= conf["min_effect"]][: conf["shown_reasons"]]
        said = [item["text"] for item in forecast.company(conn, row, review)["moved"]]
        assert said == [forecast._reason(forecast.INPUTS[index], sale, date.fromisoformat(review), conf) for index in largest], name


def test_the_chance_is_ten_marks_that_say_what_the_sentence_says(conn):
    """The build specification, section 4.3 and decision 20: the chance is drawn as ten marks, the filled ones together.
    The number filled is the number the sentence says ("About 4 in 10" is 4 of 10); "Less than 1 in 20" fills none and
    "More than 19 in 20" fills all ten, so the marks never say more than the words. No chance, no marks."""
    from dashboard.views import proof

    review = reviews(conn)[-1]
    daniel = access.find("daniel")
    seen = 0
    for row in access.visible(daniel, pipeline_rows(conn, review), review):
        tab = proof.forecast_tab(conn, row, review, daniel)
        if not tab["line"]:
            assert tab["chance"] is None, row["account_name"]
            continue
        seen += 1
        said = re.match(r"(About (\d) in 10|Less than 1 in 20|More than 19 in 20) that ", tab["line"])
        n = int(said.group(2)) if said.group(2) else 0 if said.group(1).startswith("Less") else 10
        assert tab["chance"] == {"n": n, "of": 10}, row["account_name"]
    assert seen >= 5
    assert [proof.tenths(value)["n"] for value in (0.04, 0.05, 0.149, 0.15, 0.66, 0.95, 0.96)] == [0, 1, 1, 2, 7, 9, 10]


def test_both_sides_and_the_test_by_band_are_the_tabs_own_numbers(conn, monkeypatch):
    """The build specification, 4.3 and decision 20: beside the ten marks, what the ten are and both sides ("both");
    its test as three bars (how_bands), the same counts as its sentence "Tested in 5 rounds …"; and the line for the
    band this company's chance is in (test_line). A role that is not shown the test is not shown the bars either."""
    from dashboard.views import proof

    review = reviews(conn)[-1]
    daniel = access.find("daniel")
    tab = proof.forecast_tab(conn, _row(conn, "ABC Corp"), review, daniel)
    n = tab["chance"]["n"]
    assert tab["line"].startswith(f"About {n} in 10 that ABC Corp signs by ")
    assert tab["both"] == f"Of 10 moments like this one, about {n} would be followed by a signing within 6 months and about {10 - n} would not."
    bands = forecast.learn(conn, review)["test"]["bands"]
    assert [item["label"] for item in tab["how_bands"]] == ["About 2 in 10 or less", "About 3 to 6 in 10", "About 7 in 10 or more"]
    assert [item["said"] for item in tab["how_bands"]] == [f"{band['signed']} of {band['said']}" for band in bands]
    assert [item["share"] for item in tab["how_bands"]] == [round(100 * band["signed"] / band["said"]) for band in bands]
    assert all(f"{band['signed']} of {band['said']} times" in tab["how"][1] for band in bands)
    here = 0 if n <= 2 else 1 if n <= 6 else 2
    assert [bool(item.get("this")) for item in tab["how_bands"]] == [index == here for index in range(3)]
    band = bands[here]
    assert tab["test_line"] == f"When it said {tab['how_bands'][here]['label'][:1].lower()}{tab['how_bands'][here]['label'][1:]}, the company signed within 6 months {band['signed']} of {band['said']} times."
    # the extremes say both sides in twentieths, as the sentence does
    low = proof.forecast_tab(conn, _row(conn, "Golden Line Bank"), review, daniel)
    if low["chance"] == {"n": 0, "of": 10}:
        assert low["both"] == "Of 20 moments like this one, fewer than 1 would be followed by a signing within 6 months."
    # no chance, no marks and no line for a band; the test is about the model, so its bars stay
    lost = proof.forecast_tab(conn, _row(conn, "Alcott Insurance"), review, daniel)
    assert (lost["chance"], lost["both"], lost["test_line"]) == (None, "", "") and not [item for item in lost["how_bands"] if item.get("this")]
    monkeypatch.setattr(access, "sees_practice", lambda user: False)
    alone = proof.forecast_tab(conn, _row(conn, "ABC Corp"), review, daniel)
    assert alone["how"] == [] and alone["how_bands"] == [] and alone["test_line"] == "" and alone["both"] == tab["both"]


def test_the_tabs_short_fields_say_the_same_as_its_long_ones(conn):
    """The owner's asks of November 28 (fields only, while he decides whether the forecast stays): the chance as n of
    10, the tag in a few words, and each "What moved it most" line in a few words, read by the forecast's own _reason
    with its short words from the same facts as the long line."""
    from datetime import date

    from dashboard.views import proof

    review = reviews(conn)[-1]
    daniel = access.find("daniel")
    tab = proof.forecast_tab(conn, _row(conn, "ABC Corp"), review, daniel)
    assert (tab["n"], tab["of"]) == (tab["chance"]["n"], 10) and tab["tag_short"] == "Forecast · may be wrong"
    learned = forecast.learn(conn, review)
    sale = forecast.open_sale(learned["sales"][_row(conn, "ABC Corp")["account_id"]])
    conf = forecast.settings()
    short = {**conf, "words": {**conf["words"], **conf["words_short"]}}
    assert tab["moved"] and all(item["key"] in forecast.INPUTS for item in tab["moved"])
    for item in tab["moved"]:
        assert item["text"] == forecast._reason(item["key"], sale, date.fromisoformat(review), conf)
        assert item["short"] == forecast._reason(item["key"], sale, date.fromisoformat(review), short) and item["short"] != item["text"]
    # every long word has its short one, so no short line can fall back to a long sentence
    assert {key for key in conf["words"] if key.split("_")[0] in {name.split("_")[0] for name in forecast.INPUTS} and not key.endswith("_what")} <= set(conf["words_short"])
    # no chance, no figure
    lost = proof.forecast_tab(conn, _row(conn, "Alcott Insurance"), review, daniel)
    assert (lost["n"], lost["of"]) == (None, None) and lost["tag_short"] == "Forecast · may be wrong"
    assert (lost["by"], lost["by_short"], lost["figure_label"], lost["moved_title_short"]) == ("", "", "", "")


def test_look_b_cuts_the_tabs_own_sentence_short_and_changes_no_number(conn):
    """Look B (November 30): the figure's words, the day and the title over "What moved it most" are cut from what
    the forecast already says, for every company on every review date: the sentence is the figure's words, the
    company and the day; each line's key and glyph say what its own words say ("raises it"); and the title is "Raised
    by" only when every line raises it. The forecast's own answer (forecast.company) is in the tab unchanged, so no
    rule and no number of it moved."""
    from dashboard.views import proof

    daniel = access.find("daniel")
    seen, titles = 0, set()
    for review in reviews(conn):
        for row in access.visible(daniel, pipeline_rows(conn, review), review):
            own = forecast.company(conn, row, review, daniel)
            tab = proof.forecast_tab(conn, row, review, daniel)
            # everything the forecast itself said is still said, word for word
            for key, value in own.items():
                if key == "moved":
                    assert [{name: item[name] for name in ("text", "effect", "key")} for item in tab["moved"]] == value
                else:
                    assert tab[key] == value, (review, row["account_name"], key)
            if not tab["line"]:
                assert (tab["by"], tab["by_short"], tab["figure_label"], tab["n"]) == ("", "", "", None)
                continue
            seen += 1
            assert tab["line"] == f"{tab['figure_label']} that {row['account_name']} signs by {tab['by']}."
            assert tab["by_short"][:3] == tab["by"][:3] and tab["by_short"].endswith(tab["by"][-4:])
            if tab["figure_label"].startswith("About "):
                assert tab["figure_label"] == f"About {tab['n']} in 10" and tab["of"] == 10
            for item in tab["moved"]:
                assert (item["kind"], item["glyph"]) == (("raises", "▲") if item["effect"] == "raises it" else ("lowers", "▼"))
            ways = {item["kind"] for item in tab["moved"]}
            assert tab["moved_title_short"] == {frozenset(): "", frozenset({"raises"}): "Raised by", frozenset({"lowers"}): "Lowered by", frozenset({"raises", "lowers"}): "Moved by"}[frozenset(ways)]
            titles.add(tab["moved_title_short"])
            assert tab["moved_title"] == "What moved it most"
    assert seen and titles - {""}


@pytest.mark.parametrize("value", [0.05, 0.24, 0.26, 0.29, 0.5, 0.64, 0.66, 0.69, 0.95])
def test_the_band_a_chance_is_counted_in_holds_the_words_the_page_says(value):
    low, high = forecast.settings()["bands"]
    said = int(value * 10 + 0.5)
    band = 0 if value < low else 1 if value < high else 2
    assert (said <= 2) == (band == 0) and (said >= 7) == (band == 2), (value, said, band)


def test_an_input_no_learned_moment_had_is_said(conn):
    """On November 11, 2025 no moment it learned from had a verbal yes: a company with one is told so."""
    learned = forecast.learn(conn, "2025-11-11")
    assert not learned["seen"][forecast.INPUTS.index("verbal")]
    page = forecast.company(conn, _row(conn, "Silver Wood Holdings"), "2025-11-11")
    assert page["unseen"] == ["No moment it learned from had a verbal yes, so it could not weigh this company's."]


def test_the_doc_says_what_the_demonstration_shows(presenting_computer):
    """docs/forecast.md gives the numbers of the list the launcher builds (with the saved AI answers)."""
    found = connect(book.current_db())
    try:
        learned = forecast.learn(found, "2026-11-11")
        checked = forecast.forward(found, "2026-11-11")
    finally:
        found.close()
    doc = " ".join((PROJECT / "docs" / "forecast.md").read_text(encoding="utf-8").split())  # the lines as one
    bands = learned["test"]["bands"]
    for band, label in zip(bands, ("About 2 in 10 or less", "About 3 to 6 in 10", "About 7 in 10 or more")):
        assert re.search(rf"\| {label} \| {band['said']:,} \| {band['signed']} \(", doc), (label, band)
    assert f"{learned['companies']} companies, {learned['moments']:,} moments, {learned['signed']} companies that signed" in doc
    assert f"{int(learned['test']['order'] * 100 + 0.5)} times in 100" in doc
    assert f"the {checked['count']} companies with an open opportunity on May 15, 2026" in doc and f"{checked['signed']} of them signed" in doc


# ----------------------------------------------------------------------------- found by the review's re-check


def _point_in_time_differences(db, review: str) -> list:
    """For every moment learned from on `review`: its inputs as read from the history of `review`, against the same
    opportunity's inputs read from the history as of the moment itself. A difference is something read at a moment
    before it was on the record. (From the independent review of November 27, 2026.)"""
    conf = forecast.settings()
    horizon, step, on = timedelta(days=int(conf["horizon_days"])), timedelta(days=int(conf["snapshot_every_days"])), date.fromisoformat(review)
    sales, then, out = forecast.history(db, review, conf), {}, []
    for account_id in sorted(sales):
        for sale in sales[account_id]:
            moment = sale["known"]
            while moment + horizon <= on:
                if sale["end"] is not None and sale["end"] <= moment:
                    break
                then.setdefault(moment, forecast.history(db, moment.isoformat(), conf))
                same = next((other for other in then[moment].get(account_id, []) if other["opportunity"] == sale["opportunity"]), None)
                if same is None or same["end"] is not None or forecast.inputs(sale, moment, conf) != forecast.inputs(same, moment, conf):
                    out.append((account_id, sale["opportunity"], moment.isoformat()))
                moment += step
    return out


def test_every_moment_learned_from_was_open_and_read_as_known_then(conn):
    assert not _point_in_time_differences(conn, reviews(conn)[-1])


def test_a_later_outcome_does_not_reopen_the_past_and_one_outcome_ends_one_opportunity(tmp_path):
    lost_first = _small(
        tmp_path,
        [("crm_stage_claim", "2025-01-06", "2025-01-06", "confident", "A1-1"), ("opportunity_lost", "2025-03-03", "2025-03-03", "confident", ""), ("agreement_signed", "2025-06-02", "2025-06-02", "confident", "A1-1")],
        "lost-first.db",
    )
    assert not _point_in_time_differences(lost_first, "2026-01-05")
    assert forecast.history(lost_first, "2026-01-05", forecast.settings())["A1"][0]["ended"] == "lost"
    lost_first.close()
    two = _small(
        tmp_path,
        [("crm_stage_claim", "2025-01-06", "2025-01-06", "confident", "A1-1"), ("crm_stage_claim", "2025-02-03", "2025-02-03", "confident", "A1-2"), ("agreement_signed", "2025-04-01", "2025-04-01", "confident", "")],
        "two.db",
    )
    sales = forecast.history(two, "2026-01-05", forecast.settings())["A1"]
    assert [(sale["opportunity"], sale["ended"]) for sale in sales] == [("A1-1", ""), ("A1-2", "signed")]
    two.close()


def test_a_bill_counts_once_it_had_arrived_and_a_record_of_another_opportunity_is_not_read(tmp_path):
    late = _small(
        tmp_path,
        [("crm_stage_claim", "2025-01-06", "2025-01-06", "confident", "A1-1"), ("discovery_meeting", "2025-02-03", "2025-02-03", "confident", "A1-1"), ("billing_history", "2024-06-01", "2025-09-01", "confident", "")],
        "late-bill.db",
    )
    assert not _point_in_time_differences(late, "2026-01-05")
    sale = forecast.history(late, "2026-01-05", forecast.settings())["A1"][0]
    client = forecast.INPUTS.index("client")
    assert forecast.inputs(sale, date(2025, 8, 1), forecast.settings())[client] == 0.0 and forecast.inputs(sale, date(2025, 9, 1), forecast.settings())[client] == 1.0
    late.close()
    overlap = _small(
        tmp_path,
        [("crm_stage_claim", "2025-01-06", "2025-01-06", "confident", "A1-1"), ("crm_stage_claim", "2025-02-03", "2025-02-03", "confident", "A1-2"), ("proposal_sent", "2025-03-03", "2025-03-03", "confident", "A1-1")],
        "overlap.db",
    )
    sales = forecast.history(overlap, "2025-06-01", forecast.settings())["A1"]
    proposal = forecast.INPUTS.index("proposal")
    assert [forecast.inputs(sale, date(2025, 6, 1), forecast.settings())[proposal] for sale in sales] == [1.0, 0.0]
    overlap.close()


def test_no_record_of_a_marketing_program_is_read(conn):
    conf = forecast.settings()
    read = set().union(*[set(conf[group]) for group in ("step_forward", "client_took_part", "discovery", "decision_maker", "need", "proposal", "verbal", "setbacks", "bills")])
    read |= {kind for pair in conf["checks"] for kind in pair} | {conf["opens"]} | set(conf["signed"]) | set(conf["lost"])
    found = conn.execute("SELECT DISTINCT signal_type FROM signals WHERE program_id IS NOT NULL AND program_id != ''").fetchall()
    assert not [row["signal_type"] for row in found if row["signal_type"] in read]


def test_the_practices_counts_are_only_for_a_role_that_sees_its_totals(conn, monkeypatch):
    review = reviews(conn)[-1]
    daniel = access.find("daniel")
    assert forecast.company(conn, _row(conn, "ABC Corp"), review, daniel)["forward"]
    monkeypatch.setattr(access, "sees_practice", lambda user: False)
    page = forecast.company(conn, _row(conn, "ABC Corp"), review, daniel)
    assert (page["forward"], page["how"], page["how_title"]) == ("", [], "") and len(page["totals"]) == 1 and page["totals"][0].startswith("Your ")


def test_the_list_is_read_once_for_many_dates_and_answers_the_same(conn, tmp_path):
    """Found by the final browser check on November 28, 2026 (NEW-6): the handover page took 3.6 seconds on its first
    opening after an add. How the leader works asks what was on the record on some 430 earlier dates, and the whole
    list was read again for each. The list's records are now read once for an open list and kept while it is open
    and unchanged; which of them a date reads is still asked for each date. So: one reading for many dates, the same
    answer as a fresh reading on every date, and a row written since is read at once."""
    conf = forecast.settings()
    days = [(date(2026, 11, 11) - timedelta(days=14 * step)).isoformat() for step in range(30)]
    read: list[str] = []
    conn.set_trace_callback(lambda text: read.append(text) if "FROM signals" in text else None)
    held = getattr(forecast, "_READ", {})
    held.clear()
    kept = [forecast.history(conn, day, conf) for day in days]
    conn.set_trace_callback(None)
    assert len(read) == 1, f"the list was read {len(read)} times for {len(days)} dates"
    fresh = []
    for day in days:
        held.clear()
        fresh.append(forecast.history(conn, day, conf))
    assert kept == fresh and len(kept[0]) > len(kept[-1]) > 0
    # a row this connection writes is read at the next asking, and so is a row another connection has written
    small = _small(tmp_path, [("crm_stage_claim", "2026-01-05", "2026-01-05", "confident", "A1-1")])
    assert forecast.history(small, "2026-06-01", conf)["A1"][0]["end"] is None
    small.execute(
        "INSERT INTO signals (signal_id, account_id, record_id, opportunity_id, signal_type, occurred_at, received_at, match_confidence, counts_for_stage, source_file, summary) "
        "VALUES (9, 'A1', 9, 'A1-1', 'agreement_signed', '2026-03-01', '2026-03-01', 'confident', 1, 'test', '')"
    )
    assert forecast.history(small, "2026-06-01", conf)["A1"][0]["ended"] == "signed"
    small.commit()
    other = connect(tmp_path / "small.db")
    assert forecast.history(other, "2026-06-01", conf)["A1"][0]["ended"] == "signed" and forecast.history(other, "2026-02-01", conf)["A1"][0]["end"] is None
    other.close()
    small.close()
