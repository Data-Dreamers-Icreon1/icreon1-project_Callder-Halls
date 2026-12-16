"""An export is read as the kind its headings fit best, and never taken for a list of companies.

Prithvi chose six files of a CRM-style export in Add new data on November 24, 2026. Four of them were taken for
the target list, because the target list needs nothing but a company name and each file had one heading the
rules did not know. Their test companies would have been added to the list. These tests hold the same headings."""
from __future__ import annotations

from pathlib import Path

from calder_abm import intake

FILES = {
    "Company_export_2026-11-22.csv": (
        "Company ID,Company name,Domain name\n"
        "C-1001,TEST Harborlight Components,harborlight.example\n"
        "C-1002,TEST Willowbend Care Network,willowbend.example\n"
    ),
    "Activity_export_2026-11-22.csv": (
        "Activity ID,Company name,Associated company ID,Activity date,Logged date,Activity type,Outcome,Subject,Notes,Contact ID\n"
        "A-1,TEST Harborlight Components,C-1001,2026-11-17,2026-11-18,Discovery meeting,Held,Scoping call,,K-1\n"
        "A-2,TEST Willowbend Care Network,C-1002,2026-11-18,2026-11-18,Meeting with decision maker,Held,Terms,,K-2\n"
        "A-3,TEST Willowbend Care Network,C-1002,2026-11-19,2026-11-20,Meeting requested,Open,Follow-up,,K-2\n"
    ),
    "Contact_export_2026-11-22.csv": (
        "Contact ID,Associated company ID,First name,Last name,Job title,Email\n"
        "K-1,C-1001,Mara,Quill,CFO,mara@harborlight.example\n"
    ),
    "Deal_export_2026-11-22.csv": (
        "Deal ID,Deal name,Company name,Associated company ID,Pipeline,Deal stage,Amount,Currency,Last modified date,Expected close date\n"
        "D-1,AI assurance review,TEST Harborlight Components,C-1001,New business,Discovery,340000,USD,2026-11-18,2027-02-01\n"
    ),
    "Email_export_2026-11-22.csv": (
        "Message ID,Company name,From,To,Date sent,Subject,Body\n"
        "M-1,TEST Harborlight Components,mara@harborlight.example,daniel@calderhollis.example,2026-11-20,Next steps,We would like to go ahead.\n"
    ),
}


def _screen(tmp_path: Path, names) -> dict[str, dict]:
    for name in names:
        (tmp_path / name).write_text(FILES[name], encoding="utf-8")
    return {table["name"]: table for table in intake.screen(tmp_path)}


def test_an_activities_export_with_logged_date_is_read_as_activities(tmp_path):
    table = _screen(tmp_path, ["Activity_export_2026-11-22.csv"])["Activity_export_2026-11-22.csv"]
    assert table["kind"] == "crm_activities.csv" and table["rows_used"] == 3 and table["rows_not_used"] == 0
    # "Outcome" is read since November 28 (intake > outcomes): it says whether the meeting took place
    assert table["unused"] == ["Activity ID", "Associated company ID", "Notes", "Contact ID"]


def test_a_company_export_is_still_the_target_list(tmp_path):
    table = _screen(tmp_path, ["Company_export_2026-11-22.csv"])["Company_export_2026-11-22.csv"]
    assert table["kind"] == "target_accounts.csv" and table["rows_used"] == 2


def test_a_deals_export_with_only_last_modified_date_is_read_as_deals_and_never_as_a_list_of_companies(tmp_path):
    """Step 2 (November 28, 2026): the day the deal was last changed is the day its stage counts from, at the latest,
    under the setting intake > stage_date. Before, the table was not read (and before step 1, it was a company list)."""
    table = _screen(tmp_path, ["Deal_export_2026-11-22.csv"])["Deal_export_2026-11-22.csv"]
    assert table["kind"] == "crm_opportunities.csv" and table["rows_used"] == 1
    assert "It carries Associated company ID, but no company file was among these files" in " ".join(table["lines"])


def test_with_the_setting_off_a_deals_export_with_no_stage_day_is_not_read_and_not_a_list_of_companies(tmp_path):
    from calder_abm.config_loader import load_all

    load_all.cache_clear()
    load_all()["source_mappings"]["intake"]["stage_date"]["only_last_modified"] = "not_read"
    try:
        table = _screen(tmp_path, ["Deal_export_2026-11-22.csv"])["Deal_export_2026-11-22.csv"]
    finally:
        load_all.cache_clear()
    assert table["kind"] == "" and table["rows_used"] == 0
    assert table["nearest"] == "crm_opportunities.csv" and table["missing"] == ["occurred_at"]
    line = " ".join(table["lines"])
    assert "Its headings come closest to opportunities" in line and "It was not read as the target list: only 1 of its headings fit that." in line


def test_an_email_export_is_read_as_client_messages_and_never_as_a_list_of_companies(tmp_path):
    table = _screen(tmp_path, ["Email_export_2026-11-22.csv"])["Email_export_2026-11-22.csv"]
    assert table["kind"] == "client_replies.csv" and table["rows_used"] == 1


def test_the_whole_set_adds_no_company_from_a_file_that_is_not_a_company_list(tmp_path):
    tables = _screen(tmp_path, list(FILES))
    assert {name: table["kind"] for name, table in tables.items()} == {
        "Activity_export_2026-11-22.csv": "crm_activities.csv",
        "Company_export_2026-11-22.csv": "target_accounts.csv",
        "Contact_export_2026-11-22.csv": "crm_contacts.csv",
        "Deal_export_2026-11-22.csv": "crm_opportunities.csv",
        "Email_export_2026-11-22.csv": "client_replies.csv",
    }
    # only the company file is a list of companies
    assert [name for name, table in tables.items() if table["kind"] == "target_accounts.csv"] == ["Company_export_2026-11-22.csv"]
    # the company list is read once, from the company file: no "appeared again" from the other files
    assert not [line for table in tables.values() for line in table["lines"] if "appeared again" in line]
    # every row is linked by its company's id, and the contact gives the meeting its person
    assert tables["Activity_export_2026-11-22.csv"]["links"]["by_id"] == 3 and tables["Deal_export_2026-11-22.csv"]["links"]["by_id"] == 1
