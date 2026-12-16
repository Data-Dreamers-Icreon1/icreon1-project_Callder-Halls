"""The CRM stage on each record is the stage from that row, not a leftover {placeholder}."""

import html
import re


from calder_abm.util import loads

_PLACEHOLDER = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")


def test_crm_stage_comes_from_the_row_and_no_placeholder_is_on_the_page(built, messy):
    claims = messy.execute(
        "SELECT summary, attributes_json FROM signals WHERE signal_type = 'crm_stage_claim'"
    ).fetchall()
    assert len(claims) == 347
    for row in claims:
        stage = (loads(row["attributes_json"]).get("crm_stage") or "").strip()
        assert stage
        assert stage in row["summary"]
        assert "{crm_stage}" not in row["summary"]
        assert "The CRM listed the stage as " in row["summary"]
    for row in messy.execute("SELECT summary FROM signals"):
        assert not _PLACEHOLDER.search(row["summary"] or ""), row["summary"]
    page = (built / "Calder-Hollis-Partner-View.html").read_text(encoding="utf-8")
    found = _PLACEHOLDER.findall(page)
    assert not found, found
    assert "{crm_stage}" not in page
    assert "The CRM listed the stage as Qualified Lead" in page or "The CRM listed the stage as Proposal / RFP" in page


def test_account_page_record_uses_the_crm_stage(built, app_as):
    at = app_as("anne")
    at.radio[0].set_value("Account").run()
    body = html.unescape("\n".join(row.value for row in at.markdown))
    assert "{crm_stage}" not in body
    assert not _PLACEHOLDER.search(body)
    assert "The CRM listed the stage as " in body
    assert "The CRM listed the stage as {crm_stage}" not in body
