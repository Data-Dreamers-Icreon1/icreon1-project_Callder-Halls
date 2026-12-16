"""One request shape per provider. The SDKs are imported only when a live call is made.

Every provider gets the same instructions, the same note body, the same JSON schema and the
same output limit. The only per-model differences are the reasoning settings written in
config/ai_reader.yaml, which are the lowest each provider documents for that model.
"""

from __future__ import annotations


import errno


class AIReaderError(RuntimeError):
    """A live run stopped before it wrote an answer."""


class SavedOnly(AIReaderError):
    """This computer shows saved answers only (CALDER_AI_LIVE=off), so no model is called (calder_abm/ai_reader.py,
    live_allowed)."""


USAGE_KEYS = ("input", "output", "cache_read", "cache_write", "thinking")

# The kinds of failed call a page names in plain words (config/ask.yaml, ai_failed). "check" is not an error: it is an
# answer that came back cut off or failed the code check, and the code that checks it says so itself.
FAILURE_KINDS = ("offline", "refused", "slow", "check", "saved_only", "other")
_NO_ROUTE = {errno.ECONNREFUSED, errno.ECONNRESET, errno.ECONNABORTED, errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTDOWN, errno.EHOSTUNREACH}


def _chain(exc: BaseException) -> list[BaseException]:
    """The error and every error behind it (raised from it, or while handling it)."""
    found, todo = [], [exc]
    while todo:
        item = todo.pop(0)
        if item is None or any(item is seen for seen in found):
            continue
        found.append(item)
        todo += [item.__cause__, item.__context__]
    return found


def _status(exc: BaseException) -> int | None:
    """The HTTP status a provider answered with, when the error carries one: status_code (Anthropic, OpenAI, httpx's
    response), code (Google's APIError). Never the message."""
    for value in (getattr(exc, "status_code", None), getattr(exc, "code", None), getattr(getattr(exc, "response", None), "status_code", None)):
        if isinstance(value, int) and not isinstance(value, bool) and 400 <= value <= 599:
            return value
    return None


def failure_kind(exc: BaseException) -> str:
    """Which kind of failure a call that raised was, from the kind of error alone, never its message (a provider's
    message can hold a web address, a quota or a key's name):
      slow       no answer within the time limit (TIMEOUT_SECONDS below)
      refused    the provider answered with a refusal or said it is busy: a rate limit, a 4xx or a 5xx
      offline    the provider could not be reached: no connection, no name, a connection that broke
      saved_only this computer shows saved answers only (CALDER_AI_LIVE=off), so nothing was sent
      other      anything else (a provider package that is missing, a bug)
    It reads class names and status codes, so it needs no provider package (httpx, google-genai, anthropic, openai
    all name their errors this way)."""
    chain = _chain(exc)
    if any(isinstance(item, SavedOnly) for item in chain):
        return "saved_only"
    names = [cls.__name__.lower() for item in chain for cls in type(item).__mro__]
    if any("timeout" in name or "timedout" in name or "deadline" in name for name in names):
        return "slow"
    if any(_status(item) for item in chain):
        return "refused"
    if any(
        "connect" in name or "network" in name or "proxy" in name or "protocolerror" in name or name in ("gaierror", "herror")
        for name in names
    ) or any(getattr(item, "errno", None) in _NO_ROUTE for item in chain):
        return "offline"
    return "other"


def split_model(model_id: str) -> tuple[str, str]:
    provider, _, name = model_id.partition(":")
    if not provider or not name:
        raise AIReaderError(f"A model id must look like provider:model. Got {model_id!r}.")
    return provider, name


def findings_schema(signal_types: list[str]) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["findings"],
        "properties": {
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["signal_type", "quote", "certain"],
                    "properties": {
                        "signal_type": {"type": "string", "enum": signal_types},
                        "quote": {"type": "string"},
                        "certain": {"type": "boolean"},
                    },
                },
            }
        },
    }


def request_for(
    model_id: str,
    instructions: str,
    body: str,
    schema: dict,
    max_output_tokens: int,
    reasoning: dict | None = None,
) -> dict:
    """The payload that would be sent. It holds the instructions and the note body only.

    reasoning comes from the model's row in config/ai_reader.yaml:
      anthropic: {"effort": "low", "thinking": "disabled"}
      openai:    {"effort": "none" | "low", "temperature": 0 (only with effort none)}
      google:    {"thinking_level": "minimal"}
    """
    provider, name = split_model(model_id)
    reasoning = dict(reasoning or {})
    if provider == "anthropic":
        payload = {
            "model": name,
            "max_tokens": int(max_output_tokens),
            "system": [
                {
                    "type": "text",
                    "text": instructions,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            "messages": [{"role": "user", "content": body}],
            "output_config": {
                "effort": reasoning.get("effort", "low"),
                "format": {"type": "json_schema", "schema": schema},
            },
        }
        if reasoning.get("thinking") == "disabled":
            payload["thinking"] = {"type": "disabled"}
        return payload
    if provider == "openai":
        payload = {
            "model": name,
            "instructions": instructions,
            "input": body,
            "max_output_tokens": int(max_output_tokens),
            "reasoning": {"effort": reasoning.get("effort", "none")},
            "prompt_cache_key": "calder-notes-reader",
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "note_findings",
                    "strict": True,
                    "schema": schema,
                }
            },
        }
        if "temperature" in reasoning and payload["reasoning"]["effort"] == "none":
            payload["temperature"] = reasoning["temperature"]
        return payload
    if provider == "google":
        return {
            "model": name,
            "contents": body,
            "config": {
                "system_instruction": instructions,
                "temperature": 0,
                "max_output_tokens": int(max_output_tokens),
                "response_mime_type": "application/json",
                "response_json_schema": schema,
                "thinking_config": {"thinking_level": reasoning.get("thinking_level", "minimal")},
            },
        }
    raise AIReaderError(f"No adapter for provider {provider}.")


def send(model_id: str, payload: dict, client) -> object:
    provider, _name = split_model(model_id)
    if provider == "anthropic":
        return client.messages.create(**payload)
    if provider == "openai":
        return client.responses.create(**payload)
    if provider == "google":
        return client.models.generate_content(**payload)
    raise AIReaderError(f"No adapter for provider {provider}.")


def empty_usage() -> dict:
    return {key: 0 for key in USAGE_KEYS}


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def parse_response(model_id: str, response) -> tuple[str, dict, str]:
    """Return (text, usage, finish_reason). usage keeps every bucket the provider reports.

    input       prompt tokens the provider billed as ordinary input
    cache_read  prompt tokens served from a cache
    cache_write prompt tokens written to a cache
    output      answer tokens (for OpenAI this already includes reasoning tokens)
    thinking    reasoning tokens reported separately (Google) or inside output (OpenAI)
    """
    provider, _name = split_model(model_id)
    usage = empty_usage()
    if provider == "anthropic":
        text = "".join(getattr(block, "text", "") for block in response.content)
        raw = response.usage
        usage["input"] = _int(getattr(raw, "input_tokens", 0))
        usage["output"] = _int(getattr(raw, "output_tokens", 0))
        usage["cache_read"] = _int(getattr(raw, "cache_read_input_tokens", 0))
        usage["cache_write"] = _int(getattr(raw, "cache_creation_input_tokens", 0))
        return text, usage, str(getattr(response, "stop_reason", "") or "")
    if provider == "openai":
        raw = response.usage
        usage["input"] = _int(getattr(raw, "input_tokens", 0))
        usage["output"] = _int(getattr(raw, "output_tokens", 0))
        details_in = getattr(raw, "input_tokens_details", None)
        details_out = getattr(raw, "output_tokens_details", None)
        usage["cache_read"] = _int(getattr(details_in, "cached_tokens", 0))
        usage["thinking"] = _int(getattr(details_out, "reasoning_tokens", 0))
        # OpenAI counts cached tokens inside input_tokens. Keep input as the uncached part.
        usage["input"] = max(0, usage["input"] - usage["cache_read"])
        status = str(getattr(response, "status", "") or "")
        incomplete = getattr(response, "incomplete_details", None)
        reason = str(getattr(incomplete, "reason", "") or "")
        return response.output_text, usage, reason or status
    if provider == "google":
        raw = response.usage_metadata
        usage["input"] = _int(getattr(raw, "prompt_token_count", 0))
        usage["output"] = _int(getattr(raw, "candidates_token_count", 0))
        usage["cache_read"] = _int(getattr(raw, "cached_content_token_count", 0))
        usage["thinking"] = _int(getattr(raw, "thoughts_token_count", 0))
        usage["input"] = max(0, usage["input"] - usage["cache_read"])
        finish = ""
        candidates = getattr(response, "candidates", None) or []
        if candidates:
            finish = str(getattr(candidates[0], "finish_reason", "") or "")
        return response.text or "", usage, finish
    raise AIReaderError(f"No adapter for provider {provider}.")


# The longest a page waits for the provider. The chosen model answered in 0.9 s in the middle of about 440 measured
# calls and in 24 s at worst (November 7, 2026); with no limit (the SDKs' own default for Google) one silent provider
# froze every page for as long as it kept the line open (found November 26, 2026). Past this, the call fails and the
# page says the AI could not be reached; nothing is saved. Retries on a rate limit stay in ai_reader.call_model.
TIMEOUT_SECONDS = 30


def live_client(model_id: str, api_key: str):
    """Import a provider SDK. Call this only from live mode."""
    provider, _name = split_model(model_id)
    if provider == "anthropic":
        import anthropic

        return anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0)
    if provider == "openai":
        import openai

        return openai.OpenAI(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0)
    if provider == "google":
        from google import genai
        from google.genai import types

        return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000))
    raise AIReaderError(f"No adapter for provider {provider}.")
