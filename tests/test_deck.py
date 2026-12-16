"""Look B's small helps (dashboard/views/deck.py): a key for each word a page colours, and the short words.

A page draws by these keys and never by reading a word (rule 31), so each key must exist for every word the rules
can write, and must say nothing the word does not. The heartbeat line is tested where it is shown
(tests/test_views_monday.py)."""

from __future__ import annotations

from calder_abm.config_loader import load_all
from dashboard import ui
from dashboard.views import deck, icons, monday


def test_every_stage_trend_confidence_and_verdict_the_rules_write_has_a_key():
    cfg = load_all()
    stages = [item["id"] for item in cfg["stages"]["stages"]]
    assert sorted(stages) == sorted(ui.STAGE_ORDER) == sorted(deck.STAGE_KEYS)
    keys = [deck.stage_key(stage) for stage in stages]
    assert all(keys) and len(set(keys)) == len(keys) and all(key.isalpha() and key.islower() for key in keys)
    assert deck.stage_key("Verbal Commitment") == "verbal" and deck.stage_key(None) == "" and deck.stage_key("A stage added later") == ""
    # the place on the way is the settings' own; Stalled and Closed lost are not a step of it
    assert [deck.stage_rank(stage) for stage in ("Target", "Signed Agreement", "Stalled", "Lost")] == [0, 7, None, None]
    assert deck.stage_by_label()["Verbal win"] == "Verbal Commitment"
    assert set(deck.TREND_KINDS) == set(ui.TREND_LOOK) == set(icons.TREND) and deck.trend_kind(None) == ""
    assert deck.CONFIDENCE_LEVELS == ui.CONFIDENCE_DOTS and deck.confidence_level("") is None
    assert all(icons.confidence(word) == f"confidence-{level}" for word, level in deck.CONFIDENCE_LEVELS.items())
    assert set(cfg["budget_rules"]["verdicts"]) == set(deck.VERDICT_KINDS) and deck.verdict_kind("") == ""
    assert [deck.label_kind(word) for word in ("Known", "Inferred", "Unknown", "")] == ["known", "inferred", "unknown", ""]


def test_an_attention_label_is_the_kind_of_todays_heading_only_where_the_label_decides_it():
    """Act now, Push and Find out are Today's Act, Push and Verify whatever the stage (monday.kind_of); every other
    label is "rest" here, because Revive is decided by the stage (a stalled company), not by the label."""
    for label in ui.ATTENTION_ORDER:
        kind = deck.attention_kind(label)
        assert kind == monday.kind_of({"attention": label, "stage": "Qualified Lead"})
        if kind != "rest":
            assert kind == monday.kind_of({"attention": label, "stage": "Stalled"})
    assert deck.attention_kind(None) == "rest" and monday.kind_of({"attention": "Reduce spend", "stage": "Stalled"}) == "last_call"


def test_the_short_words_are_in_the_settings_and_say_what_the_line_is():
    said = deck.words()
    assert said["pulse_days"] == 182 and deck.weeks() == 26
    line = deck.pulse_words()
    assert line == {"quiet": "Quiet", "quiet_info": line["quiet_info"], "from": "26 weeks", "to": "now", "days": 182}
    # the same words as the time line's legend and Pipeline's help for what restarts the quiet clock
    assert "a reply, a click, an event, a meeting, a proposal step or a verbal yes" in line["quiet_info"]
    from dashboard.views import pipeline, proof

    assert "a reply, a click, an event, a meeting, a proposal step or a verbal yes" in proof.PICTURE_LEGEND["real"] and "a reply, a click, an event, a meeting, " in pipeline.HELP["Days quiet"]
    assert (deck.quiet_label(1), deck.quiet_label(0), deck.quiet_label(62), deck.quiet_label(None)) == ("day quiet", "days quiet", "days quiet", "days quiet")
    assert deck.pulse_name([]) == "The last 26 weeks: no record."
    assert deck.pulse_name([[3, 2, True], [3, 1, False], [9, 1, False]]) == "The last 26 weeks: 1 day with a real step, 2 days with another record."
    assert deck.figure("quiet", 3, "days quiet", info="x") == {"key": "quiet", "n": 3, "short": "days quiet", "info": "x"}
    # every basis of a record the trace can name has its few words for the call sheet
    assert set(load_all()["trace"]["sources"]) <= set(said["sheet"]["basis"])
