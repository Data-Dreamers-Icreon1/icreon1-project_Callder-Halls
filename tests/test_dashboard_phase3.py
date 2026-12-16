"""Exercise the actual Streamlit screens against the generated review snapshots."""

import html
from calder_abm.config_loader import load_all


def test_every_page_of_every_role_opens_at_each_review(built, app_as):
    """One app, one view per role: each role's menu is its list in config/roles.yaml, and every page opens."""
    roles = load_all()["roles"]["roles"]
    for user_id, role in (("maya", "account_leader"), ("hannah", "marketing_leader"), ("anne", "management"), ("sam", "data_admin")):
        at = app_as(user_id)
        pages = roles[role]["pages"]
        if len(pages) > 1:
            assert list(at.sidebar.radio[0].options) == pages
        else:
            assert not at.radio
        for review in load_all()["scenario"]["review_dates"]:
            at.sidebar.selectbox[0].set_value(review).run()
            for page in pages:
                if len(pages) > 1:
                    at.sidebar.radio[0].set_value(page).run()
                assert not at.exception, (user_id, review, page, [x.message for x in at.exception])
                assert not at.error, (user_id, review, page)


def test_marketing_page_displays_the_selected_snapshot_and_program_windows(built, messy, app_as):
    at = app_as("hannah")  # the marketing leader: Marketing is the only page
    for review in load_all()["scenario"]["review_dates"]:
        at.sidebar.selectbox[0].set_value(review).run()
        assert not at.exception
        body = html.unescape("\n".join(row.value for row in at.markdown))
        for row in messy.execute(
            "SELECT * FROM marketing_measures WHERE review_date=? AND scope='firm'", (review,)
        ):
            assert row["value_text"] in body, (review, row["measure_key"], row["window_days"])
        table = at.dataframe[0].value
        assert len(table) == messy.execute("SELECT COUNT(*) FROM programs").fetchone()[0]
        for program in messy.execute("SELECT * FROM programs"):
            shown = table.loc[table["Program"] == program["program_name"]].iloc[0]
            for window in (30, 330):
                expected = messy.execute(
                    "SELECT value_num FROM marketing_measures WHERE review_date=? AND scope=? "
                    "AND measure_key='companies_touched' AND window_days=?",
                    (review, program["program_id"], window),
                ).fetchone()[0]
                assert shown[f"{window} days"] == int(expected)
            assert shown["Verdict"] == messy.execute(
                "SELECT verdict FROM budget_recommendations WHERE review_date=? AND program_id=?",
                (review, program["program_id"]),
            ).fetchone()[0]
            # the cost per lead and, beside it, the cost per signed company: the dollars, or the measure's words
            for key, column in (("cost_per_lead", "Cost per lead"), ("cost_per_signed", "Cost per signed company")):
                cost = messy.execute(
                    "SELECT value_num, value_text FROM marketing_measures WHERE review_date=? AND scope=? "
                    "AND measure_key=? AND window_days IS NULL",
                    (review, program["program_id"], key),
                ).fetchone()
                assert shown[column] == (f"${int(cost['value_num']):,}" if cost["value_num"] is not None else cost["value_text"])
        assert list(table.columns)[-2:] == ["Cost per lead", "Cost per signed company"]
        # the association sentence is said once on the page, not once per program
        said = body + "\n".join(html.unescape(row.value) for row in at.main.caption)
        assert said.count("They do not show that a program caused a sale.") == 1, review
