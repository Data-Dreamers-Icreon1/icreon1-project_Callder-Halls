"""Pre-flight for the live comparison: the real provider packages, a stand-in server, no key, no network.

Runs only when the packages in requirements-ai.txt are installed. It sends every model's request
through its real SDK to a stand-in server, checks what would go over the wire, parses the SDK's own
response objects, and then runs the whole comparison end to end. Run it before spending anything:

    pip install -r requirements-ai.txt
    python -m pytest -q tests/test_ai_sdk_preflight.py
"""

from __future__ import annotations

import csv
import json

import pytest

anthropic = pytest.importorskip("anthropic")
openai = pytest.importorskip("openai")
genai = pytest.importorskip("google.genai")

try:  # the 2026 SDKs ship their own HTTP library; fall back to httpx for older ones
    import httpx2 as httpx  # noqa: E402
except ImportError:  # pragma: no cover
    import httpx  # noqa: E402

from calder_abm import ai_reader  # noqa: E402
from calder_abm.ai_adapters import parse_response, request_for, send  # noqa: E402
from calder_abm.config_loader import load_all  # noqa: E402
from calder_abm.evaluate import _notes_truth  # noqa: E402
from calder_abm.paths import PROJECT  # noqa: E402

FIXTURE = PROJECT / "tests" / "fixtures" / "notes_reworded.csv"


def _answer_for(body: str, by_body: dict) -> str:
    expected = by_body.get(body) or {}
    if expected.get("category") == "known":
        quote = " ".join(body.split()[:4])
        return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": True}]})
    if expected.get("category") == "hedge":
        quote = " ".join(body.split()[:4])
        return json.dumps({"findings": [{"signal_type": expected["signal"], "quote": quote, "certain": False}]})
    return json.dumps({"findings": []})


class StandIn:
    """One stand-in server for all three providers. It records every request it receives."""

    def __init__(self, by_body: dict | None = None):
        self.by_body = by_body or {}
        self.requests = []

    def __call__(self, request):
        payload = json.loads(request.content or b"{}")
        host = request.url.host
        self.requests.append({"host": host, "path": request.url.path, "json": payload})
        if "anthropic" in host:
            body = payload["messages"][0]["content"]
            return httpx.Response(200, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": payload["model"],
                "content": [{"type": "text", "text": _answer_for(body, self.by_body)}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 700, "output_tokens": 40, "cache_read_input_tokens": 300, "cache_creation_input_tokens": 0},
            })
        if "openai" in host:
            body = payload["input"]
            return httpx.Response(200, json={
                "id": "resp_test", "object": "response", "created_at": 0, "status": "completed", "model": payload["model"],
                "output": [{"type": "message", "id": "msg_test", "status": "completed", "role": "assistant",
                            "content": [{"type": "output_text", "text": _answer_for(body, self.by_body), "annotations": []}]}],
                "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
                "usage": {"input_tokens": 1000, "output_tokens": 40, "total_tokens": 1040,
                          "input_tokens_details": {"cached_tokens": 300}, "output_tokens_details": {"reasoning_tokens": 0}},
            })
        if "googleapis" in host:
            contents = payload.get("contents")
            body = contents[0]["parts"][0]["text"] if isinstance(contents, list) else contents
            return httpx.Response(200, json={
                "candidates": [{"content": {"role": "model", "parts": [{"text": _answer_for(body, self.by_body)}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 40, "thoughtsTokenCount": 0, "totalTokenCount": 1040},
            })
        return httpx.Response(404, json={"error": "unknown host " + host})


def _client(model_id: str, handler):
    provider = model_id.split(":", 1)[0]
    transport = httpx.MockTransport(handler)
    if provider == "anthropic":
        return anthropic.Anthropic(api_key="test-key", http_client=httpx.Client(transport=transport), max_retries=0)
    if provider == "openai":
        return openai.OpenAI(api_key="test-key", http_client=httpx.Client(transport=transport), max_retries=0)
    if provider == "google":
        from google.genai import types

        return genai.Client(api_key="test-key", http_options=types.HttpOptions(httpx_client=httpx.Client(transport=transport)))
    raise AssertionError(model_id)


def _all_models():
    cfg = load_all()["ai_reader"]
    return [(group, model_id, row) for group in ("candidates", "step_up") for model_id, row in cfg[group].items()]


@pytest.mark.parametrize("group, model_id, row", _all_models(), ids=[m for _g, m, _r in _all_models()])
def test_each_model_request_goes_through_its_real_sdk(group, model_id, row):
    cfg = load_all()
    settings = cfg["ai_reader"]
    allowed = set(ai_reader.allowed_signal_types(cfg))
    schema = ai_reader.findings_schema_from(allowed)
    instructions = ai_reader.build_instructions(cfg)
    body = "Finance has signed off on the spend for this piece of work."
    stand_in = StandIn({body: {"category": "known", "signal": "budget_confirmed"}})
    payload = request_for(model_id, instructions, body, schema, int(settings["max_output_tokens"]), row.get("reasoning"))
    response = send(model_id, payload, _client(model_id, stand_in))
    text, usage, finish = parse_response(model_id, response)
    wire = stand_in.requests[-1]["json"]
    blob = json.dumps(wire)
    # what went over the wire: the note, the instructions, the schema, the shared limit, the written reasoning setting
    assert body in blob and "Signal types:" in blob and "budget_confirmed" in blob
    provider = model_id.split(":", 1)[0]
    reasoning = row.get("reasoning") or {}
    if provider == "anthropic":
        assert wire["max_tokens"] == settings["max_output_tokens"]
        assert wire["thinking"] == {"type": "disabled"}
        assert wire["output_config"]["effort"] == reasoning["effort"]
        assert wire["output_config"]["format"]["type"] == "json_schema"
        assert "temperature" not in wire
    elif provider == "openai":
        assert wire["max_output_tokens"] == settings["max_output_tokens"]
        assert wire["reasoning"]["effort"] == reasoning["effort"]
        assert wire["text"]["format"]["type"] == "json_schema" and wire["text"]["format"]["strict"] is True
        assert ("temperature" in wire) == (reasoning.get("effort") == "none")
    else:
        config = wire["generationConfig"]
        assert config["maxOutputTokens"] == settings["max_output_tokens"]
        thinking = config["thinkingConfig"]
        # the SDK sends this inner field in proto spelling (thinking_level); the API accepts either spelling
        level = thinking.get("thinkingLevel") or thinking.get("thinking_level")
        assert str(level).lower() == reasoning["thinking_level"]
        assert "thinkingBudget" not in thinking and "thinking_budget" not in thinking
        assert config["responseMimeType"] == "application/json"
        assert "responseJsonSchema" in config
    # and the SDK's own response object parses into the shared shape
    checked = ai_reader.check_answer(body, json.loads(text), allowed, cfg["notes_phrases"]["doubt_words"], cfg)
    assert [item["signal_type"] for item in checked["matched"]] == ["budget_confirmed"]
    assert set(usage) == {"input", "output", "cache_read", "cache_write", "thinking"}
    assert usage["output"] == 40 and finish


def test_the_whole_comparison_runs_end_to_end_through_the_real_sdks(built, tmp_path, monkeypatch):
    monkeypatch.setenv("CALDER_AI", "live")
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(name, "test-key")
    truth = _notes_truth()
    rows = list(csv.DictReader(FIXTURE.open(newline="", encoding="utf-8")))
    stand_in = StandIn({row["body"]: truth[row["note_id"]] for row in rows})
    monkeypatch.setattr(ai_reader, "live_client", lambda model_id, key: _client(model_id, stand_in))
    monkeypatch.setattr(ai_reader.time, "sleep", lambda _s: None)
    load_all.cache_clear()
    try:
        text = ai_reader.compare_models(FIXTURE, "candidates", 3, truth, runs_dir=tmp_path / "runs", out_dir=tmp_path / "out", confirm=False)
    finally:
        load_all.cache_clear()
    hosts = {r["host"] for r in stand_in.requests}
    assert len(stand_in.requests) == 134 * 3 * 3
    assert hosts == {"api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com"}
    assert len(list((tmp_path / "runs").glob("*.jsonl"))) == 9
    report = list(csv.DictReader((tmp_path / "out" / "compare_report.csv").open(newline="", encoding="utf-8")))
    assert len(report) == 134 * 9
    assert "Winner:" in text and "| complete |" in text
    assert (tmp_path / "out" / "compare_scoreboard.md").read_text(encoding="utf-8") == text
