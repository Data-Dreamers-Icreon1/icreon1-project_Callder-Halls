"""The AI notes reader, with no network and no provider SDK."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from calder_abm.ai_adapters import parse_response, request_for, send
from calder_abm.ai_reader import (
    AIReaderError,
    apply_pick_rule,
    body_sha256,
    check_answer,
    compare_models,
    fixture_problems,
    read_compare_report,
    read_flagged_review,
    read_run_file,
    rebuild_from_runs,
    report_rows_from_runs,
    run,
    scoreboard_from_rows,
    validate_findings,
    write_compare_report,
    write_flagged_review,
)
from calder_abm.config_loader import load_all
from calder_abm.db import init_db
from calder_abm.evaluate import _notes_truth
from calder_abm.paths import PROJECT
from calder_abm.util import dumps

FIXTURE = PROJECT / "tests" / "fixtures" / "notes_reworded.csv"


def _conn(tmp_path, bodies):
    conn = init_db(tmp_path / "notes.db")
    conn.execute("INSERT INTO accounts (account_id, account_name) VALUES ('A1', 'Harbor Clinic')")
    for index, body in enumerate(bodies, start=1):
        conn.execute(
            """
            INSERT INTO records (
                record_id, source_file, record_type, occurred_at, received_at,
                person_name, role, opportunity_id, attributes_json
            ) VALUES (?, 'notes.csv', 'note', '2026-10-20', '2026-10-21', '', '', '', ?)
            """,
            (index, dumps({"note_body": body, "source_id": f"NOTE-{index}"})),
        )
        conn.execute(
            """
            INSERT INTO identity_matches (record_id, account_id, method, confidence, score, detail)
            VALUES (?, 'A1', 'test', 'confident', 1, '')
            """,
            (index,),
        )
        conn.execute(
            """
            INSERT INTO notes_findings (
                record_id, account_id, note_id, occurred_at, category, phrase, signal_type, sentence
            ) VALUES (?, 'A1', ?, '2026-10-20', 'unmatched', '', '', ?)
            """,
            (index, f"NOTE-{index}", body[:80]),
        )
    conn.commit()
    return conn


def _allowed():
    cfg = load_all()
    return {row["signal"] for row in cfg["notes_phrases"]["phrases"]}, cfg["notes_phrases"]["doubt_words"]


def _usage(n_in=4, n_out=5, **more):
    usage = {"input": n_in, "output": n_out, "cache_read": 0, "cache_write": 0, "thinking": 0}
    usage.update(more)
    return usage


# ----------------------------------------------------------------------------- the fixture


def test_reworded_fixture_is_the_locked_file(built):
    cfg = load_all()
    settings = cfg["ai_reader"]
    assert FIXTURE.exists(), "tests/fixtures/notes_reworded.csv is missing"
    rows = list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8")))
    ids = [row["note_id"] for row in rows]
    assert len(rows) == settings["fixture_rows"] == 134
    assert len(set(ids)) == 134
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == settings["fixture_sha256"]
    truth = _notes_truth()
    assert all(i in truth for i in ids)
    categories = [truth[i]["category"] for i in ids]
    assert categories.count("known") == 120 and categories.count("hedge") == 1 and categories.count("paraphrase") == 13
    assert fixture_problems(FIXTURE, truth, cfg) == []


def test_a_changed_fixture_is_refused(built, tmp_path):
    cfg = load_all()
    truth = _notes_truth()
    rows = list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8")))
    short = tmp_path / "short.csv"
    with short.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows[:-1]:
            writer.writerow(row)
    problems = fixture_problems(short, truth, cfg)
    assert any("133 rows" in p for p in problems)
    assert any("sha256" in p for p in problems)
    missing = tmp_path / "missing.csv"
    assert "not in the project" in fixture_problems(missing, truth, cfg)[0]


# ----------------------------------------------------------------------------- the checker


def test_checker_drops_invented_quotes_unknown_types_and_doubt():
    allowed, doubt = _allowed()
    body = "Legal was reviewing the terms. We could sign next week."
    checked = check_answer(
        body,
        {
            "findings": [
                {"signal_type": "legal_review", "quote": "not in the note", "certain": True},
                {"signal_type": "made_up_signal", "quote": "Legal was reviewing the terms", "certain": True},
                {"signal_type": "verbal_yes", "quote": "We could sign next week", "certain": True},
                {"signal_type": "legal_review", "quote": "Legal was reviewing the terms", "certain": False},
            ]
        },
        allowed,
        doubt,
    )
    assert checked["matched"] == []
    assert any(item["reason"] == "quote not in note" for item in checked["rejected"])
    assert any(item["reason"] == "unknown signal type" for item in checked["rejected"])
    assert len(checked["hedged"]) == 2


def test_schema_is_checked_exactly():
    assert validate_findings({"findings": []}) == []
    assert validate_findings({"findings": [{"signal_type": "legal_review", "quote": "x", "certain": True}]}) == []
    assert validate_findings({"findings": [{"signal_type": "legal_review", "quote": "x", "certain": True, "why": "extra"}]})
    assert validate_findings({"findings": [{"signal_type": "legal_review", "quote": "x"}]})
    assert validate_findings({"findings": [{"signal_type": "legal_review", "quote": "x", "certain": "yes"}]})
    assert validate_findings({"findings": [], "note": "extra top-level"})
    assert validate_findings({"findings": {}})
    assert validate_findings(["findings"])
    allowed, doubt = _allowed()
    checked = check_answer("Legal has the draft.", {"findings": [{"signal_type": "legal_review", "quote": "Legal has the draft", "certain": True, "why": "x"}]}, allowed, doubt)
    assert checked["invalid"] is True and checked["matched"] == []


def test_negation_guard_drops_turned_around_facts():
    allowed, doubt = _allowed()
    body = "Oral go-ahead received; this is not an executed agreement. There is no budget freeze. Finance has signed off on the spend."
    checked = check_answer(
        body,
        {
            "findings": [
                {"signal_type": "agreement_signed", "quote": "an executed agreement", "certain": True},
                {"signal_type": "budget_freeze", "quote": "budget freeze", "certain": True},
                {"signal_type": "budget_confirmed", "quote": "Finance has signed off on the spend", "certain": True},
            ]
        },
        allowed,
        doubt,
    )
    accepted = {item["signal_type"] for item in checked["matched"]}
    negated = {item["signal_type"] for item in checked["rejected"] if item["reason"] == "negated"}
    assert accepted == {"budget_confirmed"}
    assert negated == {"agreement_signed", "budget_freeze"}


def test_negation_inside_a_forward_quote_and_short_stage_quotes():
    allowed, doubt = _allowed()
    body = "They have not signed the engagement letter. Proposal went out on Monday. They were not shortlisted."
    checked = check_answer(
        body,
        {
            "findings": [
                {"signal_type": "agreement_signed", "quote": "not signed the engagement letter", "certain": True},
                {"signal_type": "proposal_sent", "quote": "Proposal went out", "certain": True},
                {"signal_type": "proposal_sent", "quote": "Proposal", "certain": True},
                {"signal_type": "lost_at_shortlist", "quote": "not shortlisted", "certain": True},
            ]
        },
        allowed,
        doubt,
    )
    reasons = {(item["signal_type"], item["reason"]) for item in checked["rejected"]}
    assert ("agreement_signed", "negated") in reasons
    assert ("lost_at_shortlist", "quote too short") in reasons  # a loss needs three words too
    assert [item["signal_type"] for item in checked["matched"]] == ["proposal_sent"]


def test_quote_matching_allows_only_case_quotes_dashes_and_spaces():
    allowed, doubt = _allowed()
    body = "The GC said: “the paper is with counsel” — and  nothing   else."
    ok = check_answer(body, {"findings": [{"signal_type": "legal_review", "quote": 'The gc said: "the paper is with counsel" - and nothing else', "certain": True}]}, allowed, doubt)
    assert ok["matched"] and ok["matched"][0]["signal_type"] == "legal_review"
    bad = check_answer(body, {"findings": [{"signal_type": "legal_review", "quote": "the paper is with the counsel", "certain": True}]}, allowed, doubt)
    assert bad["rejected"][0]["reason"] == "quote not in note"


# ----------------------------------------------------------------------------- the pipeline step


def test_duplicates_collapse_and_dates_come_from_the_note(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "saved")
    body = "Legal was reviewing the terms."
    path = tmp_path / "answers.jsonl"
    path.write_text(
        json.dumps(
            {
                "note_id": "NOTE-1",
                "body_sha256": body_sha256(body),
                "model": "openai:gpt-6-luna",
                "prompt_version": "reader-v1",
                "run": 1,
                "raw_text": json.dumps(
                    {
                        "findings": [
                            {"signal_type": "legal_review", "quote": "Legal was reviewing the terms", "certain": True},
                            {"signal_type": "legal_review", "quote": "Legal was reviewing the terms", "certain": True},
                        ]
                    }
                ),
                "usage": _usage(),
                "created_at": "2026-11-02T00:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    load_all.cache_clear()
    load_all()["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    try:
        conn = _conn(tmp_path, [body])
        run(conn, answers_path=path, sleeper=lambda _seconds: None)
        signals = [dict(row) for row in conn.execute("SELECT * FROM signals")]
        assert len(signals) == 1
        assert signals[0]["occurred_at"] == "2026-10-20"
        assert signals[0]["received_at"] == "2026-10-21"
        assert signals[0]["source_file"] == "notes.csv"
        attrs = json.loads(signals[0]["attributes_json"])
        assert attrs["read_by"] == "ai"
        assert attrs["quote"] == "Legal was reviewing the terms"
    finally:
        load_all.cache_clear()


def test_saved_mode_logs_a_missing_answer_and_makes_no_call(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "saved")
    calls = {"n": 0}

    def sender(_body):
        calls["n"] += 1
        return '{"findings": []}', _usage(1, 1), "stop"

    load_all.cache_clear()
    load_all()["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    try:
        conn = _conn(tmp_path, ["A fact written another way."])
        run(conn, sender=sender, answers_path=tmp_path / "empty.jsonl", sleeper=lambda _seconds: None)
        categories = [row["category"] for row in conn.execute("SELECT category FROM notes_findings")]
        assert "ai_missing" in categories
        assert calls["n"] == 0
        assert conn.execute("SELECT COUNT(*) AS n FROM signals").fetchone()["n"] == 0
    finally:
        load_all.cache_clear()


def test_a_saved_answer_cut_off_mid_way_is_invalid_and_the_list_still_builds(tmp_path, monkeypatch):
    """A reader answer cut off by the provider was saved as it came. Replaying it is an invalid answer, as when it
    arrived, never a build that stops; a line of the file cut off when it was written is skipped. Found by the
    single-point-of-failure test of November 26, 2026: it stopped every later data package."""
    from calder_abm.ai_reader import body_sha256

    monkeypatch.setenv("CALDER_AI", "saved")
    load_all.cache_clear()
    cfg = load_all()["ai_reader"]
    cfg["reader_model"] = "openai:gpt-6-luna"
    try:
        body = "Finance signed off on the spend."
        answers = tmp_path / "answers.jsonl"
        row = {"note_id": "NOTE-1", "body_sha256": body_sha256(body), "model": "openai:gpt-6-luna", "prompt_version": cfg["prompt_version"], "run": 1, "raw_text": '{"findings": [{"quote": "Finance signed', "findings": []}
        answers.write_text(json.dumps(row) + "\n" + '{"note_id": "NOTE-2", "body_sha2' + "\n", encoding="utf-8")
        conn = _conn(tmp_path, [body])
        run(conn, answers_path=answers, sleeper=lambda _seconds: None)
        assert [row["category"] for row in conn.execute("SELECT category FROM notes_findings") if row["category"].startswith("ai_")] == ["ai_invalid"]
        assert conn.execute("SELECT COUNT(*) AS n FROM signals").fetchone()["n"] == 0
    finally:
        load_all.cache_clear()


def test_live_without_a_key_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_all.cache_clear()
    load_all()["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    try:
        conn = _conn(tmp_path, ["Legal was reviewing the terms."])
        with pytest.raises(AIReaderError, match="OPENAI_API_KEY"):
            run(conn, sleeper=lambda _seconds: None)
        assert conn.execute("SELECT COUNT(*) AS n FROM signals").fetchone()["n"] == 0
        assert "ai_" not in " ".join(row["category"] for row in conn.execute("SELECT category FROM notes_findings"))
    finally:
        load_all.cache_clear()


def test_live_call_cap_and_raw_answers_are_saved(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-used")
    calls = {"n": 0}

    def sender(_body):
        calls["n"] += 1
        return '{"findings": []}', _usage(2, 2, cache_read=7), "stop"

    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["reader_model"] = "openai:gpt-6-luna"
    cfg["ai_reader"]["max_calls_per_run"] = 1
    try:
        conn = _conn(tmp_path, ["First unmatched note.", "Second unmatched note."])
        result = run(conn, sender=sender, answers_path=tmp_path / "live.jsonl", sleeper=lambda _seconds: None)
        assert calls["n"] == 1
        assert result["calls"] == 1
        assert result["usage"]["cache_read"] == 7
        missing = conn.execute("SELECT COUNT(*) AS n FROM notes_findings WHERE category = 'ai_missing'").fetchone()["n"]
        assert missing == 1
        saved = read_run_file(tmp_path / "live.jsonl")
        assert saved[0]["raw_text"] == '{"findings": []}'
        assert saved[0]["usage"]["cache_read"] == 7
        assert saved[0]["finish_reason"] == "stop" and saved[0]["schema_sha256"]
    finally:
        load_all.cache_clear()


def test_off_mode_imports_no_provider_and_adds_no_signal(tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "off")
    conn = _conn(tmp_path, ["Legal was reviewing the terms."])
    before = [name for name in sys.modules if name.startswith(("anthropic", "openai", "google"))]
    run(conn)
    after = [name for name in sys.modules if name.startswith(("anthropic", "openai", "google"))]
    assert after == before
    assert conn.execute("SELECT COUNT(*) AS n FROM signals").fetchone()["n"] == 0


# ----------------------------------------------------------------------------- the adapters


def test_every_adapter_request_is_equal_except_the_written_reasoning_setting():
    cfg = load_all()
    instructions = "Read one note. Use only the listed signal types."
    body = "Legal was reviewing the terms."
    schema = {"type": "object", "properties": {"findings": {"type": "array"}}}
    secret = "SECRET_COMPANY"
    for group in ("candidates", "step_up"):
        for model_id, row in cfg["ai_reader"][group].items():
            payload = request_for(model_id, instructions, body, schema, 1024, row.get("reasoning"))
            blob = json.dumps(payload)
            assert instructions in blob and body in blob
            assert secret not in blob and "note_class" not in blob and "opportunity_id" not in blob and "2026-10-20" not in blob
            limit = payload.get("max_tokens") or payload.get("max_output_tokens") or payload.get("config", {}).get("max_output_tokens")
            assert limit == 1024, f"{model_id} does not carry the shared output limit"
    claude = request_for("anthropic:claude-haiku-5-5", instructions, body, schema, 1024, {"effort": "low", "thinking": "disabled"})
    luna = request_for("openai:gpt-6-luna", instructions, body, schema, 1024, {"effort": "none", "temperature": 0})
    sol = request_for("openai:gpt-6.1-sol", instructions, body, schema, 1024, {"effort": "low"})
    google = request_for("google:gemini-3.1-flash-lite", instructions, body, schema, 1024, {"thinking_level": "minimal"})
    assert "temperature" not in claude
    assert claude["thinking"] == {"type": "disabled"}
    assert claude["output_config"]["effort"] == "low"
    assert claude["output_config"]["format"]["type"] == "json_schema"
    assert luna["temperature"] == 0 and luna["reasoning"]["effort"] == "none"
    assert "temperature" not in sol and sol["reasoning"]["effort"] == "low"
    assert google["config"]["temperature"] == 0
    assert google["config"]["thinking_config"] == {"thinking_level": "minimal"}
    assert "thinking_budget" not in json.dumps(google)

    class Messages:
        def __init__(self):
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(
                content=[SimpleNamespace(text='{"findings": []}')],
                usage=SimpleNamespace(input_tokens=8, output_tokens=3, cache_read_input_tokens=100, cache_creation_input_tokens=50),
                stop_reason="end_turn",
            )

    messages = Messages()
    response = send("anthropic:claude-haiku-5-5", claude, SimpleNamespace(messages=messages))
    assert messages.kwargs["messages"][0]["content"] == body
    text, usage, finish = parse_response("anthropic:claude-haiku-5-5", response)
    assert text == '{"findings": []}' and finish == "end_turn"
    assert usage == {"input": 8, "output": 3, "cache_read": 100, "cache_write": 50, "thinking": 0}

    class Responses:
        def __init__(self):
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(
                output_text='{"findings": []}',
                usage=SimpleNamespace(
                    input_tokens=105, output_tokens=21,
                    input_tokens_details=SimpleNamespace(cached_tokens=100),
                    output_tokens_details=SimpleNamespace(reasoning_tokens=20),
                ),
                status="completed",
                incomplete_details=None,
            )

    responses = Responses()
    sent = send("openai:gpt-6-luna", luna, SimpleNamespace(responses=responses))
    assert responses.kwargs["input"] == body and responses.kwargs["instructions"] == instructions
    _text, usage, finish = parse_response("openai:gpt-6-luna", sent)
    assert usage == {"input": 5, "output": 21, "cache_read": 100, "cache_write": 0, "thinking": 20} and finish == "completed"

    class Models:
        def __init__(self):
            self.kwargs = None

        def generate_content(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(
                text="{}",
                usage_metadata=SimpleNamespace(prompt_token_count=6, candidates_token_count=2, thoughts_token_count=9, cached_content_token_count=0),
                candidates=[SimpleNamespace(finish_reason="STOP")],
            )

    models = Models()
    sent = send("google:gemini-3.1-flash-lite", google, SimpleNamespace(models=models))
    assert models.kwargs["contents"] == body and models.kwargs["config"]["system_instruction"] == instructions
    _text, usage, finish = parse_response("google:gemini-3.1-flash-lite", sent)
    assert usage == {"input": 6, "output": 2, "cache_read": 0, "cache_write": 0, "thinking": 9} and finish == "STOP"


# ----------------------------------------------------------------------------- the comparison


def _fake_sender(behaviour):
    """behaviour(model_id, note_id, body) -> list of findings, or the string 'invalid'/'extra'."""
    counts = {}

    def sender(model_id, body):
        counts[model_id] = counts.get(model_id, 0) + 1
        return behaviour(model_id, body), _usage(400, 30, cache_read=600, thinking=5 if model_id.startswith("google") else 0), "stop"

    sender.counts = counts
    return sender


def _truth_by_body():
    truth = _notes_truth()
    rows = list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8")))
    return {row["body"]: truth[row["note_id"]] for row in rows}, {row["body"]: row["note_id"] for row in rows}


def test_comparison_on_saved_fake_answers_is_recomputed_from_the_run_files(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    cfg = load_all()
    by_body, ids = _truth_by_body()

    def behaviour(model_id, body):
        expected = by_body[body]
        quote = " ".join(body.split()[:4])  # four exact words from the note
        if expected["category"] == "hedge":
            # haiku turns the hedge into a fact; the others hold it back
            certain = model_id.startswith("anthropic")
            return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": certain}]})
        if expected["category"] == "known":
            if model_id.startswith("google") and ids[body].endswith("6"):
                return "not json {"  # invalid answers for gemini on some notes
            return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": True}]})
        return json.dumps({"findings": []})

    sender = _fake_sender(behaviour)
    runs_dir = tmp_path / "runs"
    out_dir = tmp_path / "out"
    text = compare_models(FIXTURE, "candidates", 3, _notes_truth(), sender=sender, runs_dir=runs_dir, out_dir=out_dir)
    assert sender.counts == {m: 134 * 3 for m in cfg["ai_reader"]["candidates"]}
    run_files = sorted(runs_dir.glob("*.jsonl"))
    assert len(run_files) == 9
    first = read_run_file(run_files[0])
    assert len(first) == 134 and first[0]["raw_text"] and first[0]["fixture_sha256"] == cfg["ai_reader"]["fixture_sha256"]
    assert first[0]["usage"]["cache_read"] == 600 and first[0]["finish_reason"] == "stop"
    report = read_compare_report(out_dir / "compare_report.csv")
    assert len(report) == 134 * 9
    assert set(report[0].keys()) >= {"truth_signal", "truth_category", "cache_read_tokens", "thinking_tokens", "cost_estimate", "run_file"}
    # recompute from the run files alone, with no network, and compare every number
    rebuilt = rebuild_from_runs(run_files, FIXTURE, _notes_truth(), "candidates")
    board_live = scoreboard_from_rows(report, {m: cfg["ai_reader"]["candidates"][m]["price_per_million"] for m in cfg["ai_reader"]["candidates"]}, expected_runs=3, note_count=134)
    notes = list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8")))
    board_rebuilt = scoreboard_from_rows(report_rows_from_runs(run_files, notes, _notes_truth(), cfg), {m: cfg["ai_reader"]["candidates"][m]["price_per_million"] for m in cfg["ai_reader"]["candidates"]}, expected_runs=3, note_count=134)
    assert sorted(board_live, key=lambda r: r["model"]) == sorted(board_rebuilt, key=lambda r: r["model"])
    by_model = {row["model"]: row for row in board_live}
    haiku, luna, gemini = by_model["anthropic:claude-haiku-5-5"], by_model["openai:gpt-6-luna"], by_model["google:gemini-3.1-flash-lite"]
    assert haiku["hedged_held_every_run"] is False and luna["hedged_held_every_run"] is True
    assert luna["known_median"] == 120 and luna["status"] == "complete" and luna["agreement"] == 1.0
    assert gemini["invalid_max"] > 2
    # the full token count is priced: 134 notes x (1000 prompt-side x 0.10 + 30 output x 0.50) per million
    assert luna["cost_median"] == pytest.approx(134 * (1000 * 0.10 + 30 * 0.50) / 1_000_000, rel=1e-6)
    assert gemini["cost_median"] > luna["cost_median"]
    assert "out, rule 1" in text and "Winner: openai:gpt-6-luna" in text
    assert "Rule 3" in rebuilt
    assert (out_dir / "compare_scoreboard.md").exists()


def test_incomplete_runs_and_missing_keys_cannot_win(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    load_all.cache_clear()
    cfg = load_all()
    cfg["ai_reader"]["max_calls_per_run"] = 10
    try:
        by_body, _ids = _truth_by_body()

        def behaviour(_model_id, body):
            expected = by_body[body]
            if expected["category"] == "known":
                return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": " ".join(body.split()[:4]), "certain": True}]})
            return json.dumps({"findings": []})

        text = compare_models(FIXTURE, "candidates", 2, _notes_truth(), sender=_fake_sender(behaviour), runs_dir=tmp_path / "runs", out_dir=tmp_path / "out")
        assert "incomplete" in text.lower()
        assert "Winner" not in text
        # a model with no key is "not run", neither in nor out
        board = scoreboard_from_rows([], {}, not_run=["google:gemini-3.1-flash-lite"], expected_runs=3)
        verdict = apply_pick_rule(board, cfg, "candidates", flagged_verdicts=None)
        assert board[0]["status"] == "not run" and verdict["pending"] is True and verdict["winner"] == ""
    finally:
        load_all.cache_clear()


def test_pick_rule_tie_break_and_flagged_review(tmp_path):
    cfg = load_all()
    base = {"status": "complete", "complete_runs": 3, "incomplete_runs": [], "known_range": "", "known_by_run": [], "invalid_median": 0,
            "invalid_max": 0, "invalid_range": "", "rejected_median": 0, "rejected_range": "", "negated_median": 0, "flagged_median": 0,
            "flagged_max": 0, "flagged_range": "", "cost_range": "", "seconds_median": 0, "seconds_range": "", "hedged_held_every_run": True,
            "hedge_seen": 3, "agreement": 1.0}
    a = dict(base, model="anthropic:claude-haiku-5-5", known_median=116, cost_median=0.0150)
    b = dict(base, model="openai:gpt-6-luna", known_median=114, cost_median=0.0149)
    c = dict(base, model="google:gemini-3.1-flash-lite", known_median=110, cost_median=0.0100)
    verdict = apply_pick_rule([a, b, c], cfg, "candidates", flagged_verdicts={})
    assert verdict["winner"] == "openai:gpt-6-luna"  # within 3 of the best and cheaper; gemini is 6 behind
    assert any("Rule 4" in step for step in verdict["steps"])
    # the 108 bar: nobody reaches it, so the step-up list runs
    low = [dict(a, known_median=100), dict(b, known_median=99)]
    verdict = apply_pick_rule(low, cfg, "candidates", flagged_verdicts={})
    assert verdict["winner"] == "" and "step-up" in verdict["outcome"]
    verdict = apply_pick_rule(low, cfg, "step_up", flagged_verdicts={})
    assert "stays off" in verdict["outcome"]
    # flagged extras wait for a person's marks, then too many wrong ones put a model out
    flagged = dict(a, flagged_max=3, flagged_median=3)
    verdict = apply_pick_rule([flagged, b], cfg, "candidates", flagged_verdicts=None)
    assert verdict["pending"] is True and "Provisional" in verdict["outcome"]
    review = tmp_path / "flagged_review.csv"
    write_flagged_review(review, [{"note_id": "N", "model": a["model"], "run": 1, "signal": "verbal_yes", "quote": "q", "note_body": "b", "verdict": "wrong", "checked_by": "p"}] * 3)
    marks = read_flagged_review(review)
    assert marks[(a["model"], 1)]["wrong"] == 3
    verdict = apply_pick_rule([flagged, b], cfg, "candidates", flagged_verdicts=marks)
    assert verdict["winner"] == "openai:gpt-6-luna" and any("out, rule 2" in step for step in verdict["steps"])


def test_scoreboard_matches_the_report_file(tmp_path):
    rows = []
    for run_number in (1, 2):
        rows.append({"note_id": "N1", "model": "openai:gpt-6-luna", "run": run_number, "accepted_signals": "legal_review" if run_number == 1 else "",
                     "flagged_extras": "" if run_number == 1 else "budget_freeze", "truth_signal": "legal_review", "truth_category": "known",
                     "invalid": 0 if run_number == 1 else 1, "input_tokens": 1000, "output_tokens": 100, "seconds": 1})
        rows.append({"note_id": "N2", "model": "openai:gpt-6-luna", "run": run_number, "accepted_signals": "", "held_back": "verbal_yes",
                     "rejected": "verbal_yes=negated|legal_review=quote not in note", "truth_signal": "verbal_yes", "truth_category": "hedge",
                     "invalid": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0})
    path = tmp_path / "compare_report.csv"
    write_compare_report(path, rows)
    prices = {"openai:gpt-6-luna": {"input": 0.10, "output": 0.50}}
    board = scoreboard_from_rows(read_compare_report(path), prices, expected_runs=2, note_count=2)
    again = scoreboard_from_rows(read_compare_report(path), prices, expected_runs=2, note_count=2)
    assert board == again
    row = board[0]
    assert row["status"] == "complete" and row["known_median"] == 0.5 and row["invalid_max"] == 1
    assert row["hedged_held_every_run"] is True and row["negated_median"] == 1 and row["rejected_median"] == 1
    assert row["agreement"] == 0.5  # N2 agrees, N1 does not


def test_one_provider_failing_does_not_stop_the_others_and_only_reruns_it(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    by_body, _ids = _truth_by_body()
    broken = {"on": True}

    def behaviour(model_id, body):
        if model_id.startswith("google") and broken["on"]:
            raise RuntimeError("400 thinking_level is not supported for this model")
        expected = by_body[body]
        quote = " ".join(body.split()[:4])
        if expected["category"] == "known":
            return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": True}]})
        if expected["category"] == "hedge":
            return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": False}]})
        return json.dumps({"findings": []})

    runs_dir, out_dir = tmp_path / "runs", tmp_path / "out"
    first = compare_models(FIXTURE, "candidates", 3, _notes_truth(), sender=_fake_sender(behaviour), runs_dir=runs_dir, out_dir=out_dir)
    assert "## Errors" in first and "--only google:gemini-3.1-flash-lite" in first
    assert "Provisional" in first  # a model that stopped keeps the result open
    assert len(list(runs_dir.glob("*anthropic*.jsonl"))) == 3 and len(list(runs_dir.glob("*openai*.jsonl"))) == 3
    assert len(list(runs_dir.glob("*google*.jsonl"))) == 1  # stopped on its first run; no more money spent on it
    broken["on"] = False
    import time as _time

    _time.sleep(1.1)  # a new stamp
    second = compare_models(FIXTURE, "candidates", 3, _notes_truth(), sender=_fake_sender(behaviour), runs_dir=runs_dir, out_dir=out_dir,
                            only=["google:gemini-3.1-flash-lite"])
    assert "## Errors" not in second and "Provisional" not in second
    assert second.count("| complete |") == 3
    assert "Winner:" in second


def test_the_cost_estimate_comes_first_and_no_means_nothing_is_spent(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(name, "test-key-not-used")
    import calder_abm.ai_reader as reader

    def no_client(*_args):
        raise AssertionError("a client was created before the user said yes")

    monkeypatch.setattr(reader, "live_client", no_client)
    asked = []
    text = compare_models(FIXTURE, "candidates", 3, _notes_truth(), runs_dir=tmp_path / "runs", out_dir=tmp_path / "out",
                          ask=lambda prompt: asked.append(prompt) or "no")
    assert asked and "Stopped before any call" in text
    assert not (tmp_path / "runs").exists() or not list((tmp_path / "runs").glob("*"))
    estimate = reader.estimate_run(load_all(), list(load_all()["ai_reader"]["candidates"]), list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8"))), 3)
    assert sum(row["calls"] for row in estimate) == 134 * 3 * 3
    assert 0 < sum(row["cost"] for row in estimate) < 2  # under $2 at most for the whole first field


def test_unknown_only_model_is_refused(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    text = compare_models(FIXTURE, "candidates", 3, _notes_truth(), sender=lambda *_a: None, runs_dir=tmp_path, out_dir=tmp_path,
                          only=["openai:not-a-model"])
    assert "Not in the candidates list" in text
