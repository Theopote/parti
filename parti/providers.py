"""Multi-provider tool-calling layer — BYOK, stdlib only, mock-first.

Adopted 2026-12-24 from external concepts 14-15 (Gemini tool calling
as the worked example; the user explicitly requires many AI API
providers), merged with the existing LLM translation layer
(parti/llm.py) and tool registry (parti/tools.py). See
docs/multi-provider-tools.md for the full evaluation.

Discipline carried over, unchanged:

- No vendor SDK in core. Each provider is a pure request-builder +
  response-parser pair over stdlib HTTP; adding a provider is adding
  an adapter, not a dependency. OpenAI-compatible endpoints (the
  llm.py route) cover many vendors already; Gemini and Anthropic
  get native adapters because their tool-calling wire formats differ.
- Key/endpoint binding: every provider reads ONLY its own
  ``PARTI_LLM_<PROVIDER>_API_KEY`` (the legacy generic
  ``PARTI_LLM_API_KEY`` belongs to openai_compatible only). A Gemini
  key can never be picked up for an Anthropic endpoint or vice
  versa, and a custom base_url is only accepted for
  openai_compatible — pointing a named provider's key at a foreign
  endpoint is rejected before any network call. Keys travel in
  headers, never in URL query strings (URLs land in logs).
- No key / unknown provider / malformed reply: named error, no
  fallback to another provider, no mock in disguise. MockProvider
  exists for tests/demos and labels every receipt ``mock_provider``.
- Tool schema single source: TOOL_ARG_SCHEMAS below, exported to
  OpenAI / Gemini / Anthropic formats. The registry in tools.py
  stays the authority on which tools exist and their status.
- Multi-tool rounds are transactional by default: ALL calls are
  validated first (unknown tool named, every error collected, ids
  checked against the skeleton — prompt pleading is not a check),
  then executed; any rejection rolls the batch back (dna, plan
  facade/materials, state_version) and the receipt says so.
  ``best_effort`` mode exists but partial success is explicit.
- A text-only reply applies nothing and is receipted as such
  (capability-gap channel), never silently dropped.
- Usage is receipted (calls + tokens when the provider reports
  them); money cost is computed only from a caller-supplied price
  table — Parti never invents a price or hardcodes a model name.
- Transient transport failures (timeout / connection error /
  HTTP 429 / 5xx) retry a bounded number of times
  (``max_retries``, default 2) with exponential backoff, honoring
  a capped ``Retry-After``; every retry is named in the reply's
  ``retry_notes`` and the receipt counts actual attempts, never a
  hardcoded 1. Non-transient failures (other 4xx, non-JSON body,
  malformed reply shape) never retry. Honest boundary: a retried
  POST may double-bill if the provider processed the first attempt
  but its response was lost — set ``max_retries=0`` to opt out.

Nothing here has been run against a real provider; real smoke
needs the user's key. Wire formats follow the vendors' public
shapes as of writing and must be verified at first real call.
"""
from __future__ import annotations

import copy
import http.client
import json
import math
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

from .llm import LlmConfigError, LlmTransportError
from .review import MAX_ROUNDS, estimate_review_cost, parse_critique
from .skeleton import (DAYLIGHT_PRIORITIES, PRIVACY_LEVELS,
                       derive_skeleton)
from .style import PRESETS
from .tools import (ANCHOR_KINDS, GRID_AXES, PATCHABLE_PATHS,
                    SCULPT_OPERATIONS, TOOLS, ToolSession,
                    validate_tool_call, execute_tool)

# --------------------------------------------------------------------------
# Tool argument schemas — single source, exported per provider
# --------------------------------------------------------------------------

_S = {"type": "string"}
_N = {"type": "number"}


def _obj(props: dict, required: list) -> dict:
    return {"type": "object", "additionalProperties": False,
            "properties": props, "required": required}


# Every tool also carries the mandatory reason (design-log entry);
# it is part of the wire schema so models emit it natively.
_REASON = {"reason": {"type": "string",
                      "description": "architectural rationale; shown "
                                     "in the design log / viewport"}}

# Increment 239: every enum/range below mirrors validate_tool_call
# exactly (same constants where one exists), and the optional
# declaration args the schema always promised (level_id, zone
# function/daylight/privacy) are now in ToolSpec.optional_args, so
# following the schema can no longer earn an "unknown arg" refusal.
# test_providers pins properties == required+optional+reason and
# required == required+reason per tool, so the two cannot drift.
TOOL_ARG_SCHEMAS = {
    "modify_structural_grid": _obj(
        {"axis": {"type": "string", "enum": list(GRID_AXES)},
         "index": {"type": "integer"}, "position_m": _N, **_REASON},
        ["axis", "index", "position_m", "reason"]),
    "update_level_heights": _obj(
        {"level": _S,
         "height_m": {"type": "number", "minimum": 2.4,
                      "maximum": 6.0}, **_REASON},
        ["level", "height_m", "reason"]),
    "sculpt_slab_massing": _obj(
        {"operation": {"type": "string",
                       "enum": list(SCULPT_OPERATIONS)},
         "level_id": _S, **_REASON}, ["operation", "reason"]),
    "assign_spatial_zone": _obj(
        {"zone_id": _S, "function": _S,
         "daylight_priority": {"type": "string",
                               "enum": list(DAYLIGHT_PRIORITIES)},
         "privacy_level": {"type": "string",
                           "enum": list(PRIVACY_LEVELS)},
         **_REASON},
        ["zone_id", "reason"]),
    "place_semantic_anchor": _obj(
        {"segment_id": _S,
         "kind": {"type": "string", "enum": list(ANCHOR_KINDS)},
         "u_position": {"type": "number", "minimum": 0, "maximum": 1},
         **_REASON}, ["segment_id", "kind", "u_position", "reason"]),
    "switch_style_preset": _obj(
        {"preset_id": {"type": "string", "enum": sorted(PRESETS)},
         **_REASON}, ["preset_id", "reason"]),
    "patch_style_dna": _obj(
        {"patch": {"type": "array", "items": _obj(
            {"op": {"type": "string", "enum": ["replace", "add"]},
             "path": {"type": "string",
                      "enum": sorted(PATCHABLE_PATHS)},
             "value": _N}, ["op", "path", "value"])},
         **_REASON}, ["patch", "reason"]),
    "blend_style_dna": _obj(
        {"preset_a": {"type": "string", "enum": sorted(PRESETS)},
         "preset_b": {"type": "string", "enum": sorted(PRESETS)},
         "t": {"type": "number", "minimum": 0, "maximum": 1},
         **_REASON}, ["preset_a", "preset_b", "t", "reason"]),
    "request_bespoke_genai_asset": _obj(
        {"anchor": _S, **_REASON}, ["anchor", "reason"]),
    "query_site_context": _obj({**_REASON}, ["reason"]),
    "run_physical_compliance_check": _obj({**_REASON}, ["reason"]),
    "capture_critique_views": _obj({**_REASON}, ["reason"]),
}

assert set(TOOL_ARG_SCHEMAS) == set(TOOLS), \
    "tool schema registry drifted from tools.TOOLS"


def export_tool_schemas(provider: str) -> list:
    """Registry -> provider wire format. One source, three shapes."""
    if provider == "openai_compatible":
        return [{"type": "function",
                 "function": {"name": name,
                              "description": TOOLS[name].description,
                              "parameters": TOOL_ARG_SCHEMAS[name]}}
                for name in TOOLS]
    if provider == "gemini":
        return [{"function_declarations": [
            {"name": name, "description": TOOLS[name].description,
             "parameters_json_schema": TOOL_ARG_SCHEMAS[name]}
            for name in TOOLS]}]
    if provider == "anthropic":
        return [{"name": name, "description": TOOLS[name].description,
                 "input_schema": TOOL_ARG_SCHEMAS[name]}
                for name in TOOLS]
    raise LlmConfigError(f"unknown provider {provider!r}; known: "
                         f"{sorted(PROVIDERS)}")


# --------------------------------------------------------------------------
# Provider configuration (BYOK, key bound to provider)
# --------------------------------------------------------------------------

PROVIDERS = {
    # provider -> (default endpoint template, key env var)
    "openai_compatible": (None, "PARTI_LLM_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta",
               "PARTI_LLM_GEMINI_API_KEY"),
    "anthropic": ("https://api.anthropic.com/v1",
                  "PARTI_LLM_ANTHROPIC_API_KEY"),
}


@dataclass(frozen=True)
class ProviderConfig:
    provider: str = ""
    model: str = ""
    api_key: str = field(default="", repr=False)
    base_url: str = ""          # openai_compatible only
    temperature: float = 0.2
    timeout_s: float = 60.0
    max_retries: int = 2        # transient failures only; 0 = never
    retry_backoff_s: float = 0.5
    # Increment 237: same explicit output cap as parti/llm.py
    # (increment 234). Anthropic previously hardcoded 4096 and the
    # other two adapters sent no cap at all, so a tool batch could
    # be cut at an unnamed provider default. The cap is a ceiling,
    # not spend; PARTI_LLM_MAX_TOKENS adjusts it without code.
    max_output_tokens: int = 8192

    def __post_init__(self):
        problems = []
        if self.provider not in PROVIDERS:
            problems.append(
                f"provider {self.provider!r} unknown; known: "
                f"{sorted(PROVIDERS)} (set PARTI_LLM_PROVIDER)")
        if not (self.model or "").strip():
            problems.append("model is missing (set PARTI_LLM_MODEL); "
                            "no hardcoded default model")
        if not (self.api_key or "").strip():
            env_name = PROVIDERS.get(self.provider, (None, "?"))[1]
            problems.append(
                f"api_key is missing (set {env_name}); keys are "
                "provider-bound and never borrowed across providers")
        elif any(c in self.api_key for c in " \t\r\n"):
            problems.append("api_key contains whitespace")
        if self.base_url and self.provider != "openai_compatible":
            problems.append(
                "custom base_url is only allowed for "
                "openai_compatible; a named provider's key must not "
                "be sent to a foreign endpoint")
        if self.provider == "openai_compatible":
            base = (self.base_url or "").strip().rstrip("/")
            parsed = urlparse(base)
            if parsed.scheme not in ("http", "https") \
                    or not parsed.netloc:
                problems.append("openai_compatible needs an http(s) "
                                "base_url (PARTI_LLM_BASE_URL)")
            elif parsed.username or parsed.password \
                    or parsed.query or parsed.fragment:
                problems.append("base_url must not embed credentials "
                                "or carry a query/fragment")
            object.__setattr__(self, "base_url", base)
        if not (isinstance(self.temperature, (int, float))
                and not isinstance(self.temperature, bool)
                and math.isfinite(self.temperature)
                and 0.0 <= self.temperature <= 2.0):
            problems.append("temperature must lie in [0, 2]")
        if not (isinstance(self.timeout_s, (int, float))
                and not isinstance(self.timeout_s, bool)
                and math.isfinite(self.timeout_s)
                and self.timeout_s > 0):
            problems.append("timeout_s must be a positive number")
        if not (isinstance(self.max_retries, int)
                and not isinstance(self.max_retries, bool)
                and 0 <= self.max_retries <= 5):
            problems.append("max_retries must be an int in [0, 5]")
        if (isinstance(self.max_output_tokens, bool)
                or not isinstance(self.max_output_tokens, int)
                or not 256 <= self.max_output_tokens <= 131072):
            problems.append(
                "max_output_tokens must be an integer in "
                f"[256, 131072], got {self.max_output_tokens!r} "
                "(set PARTI_LLM_MAX_TOKENS or pass "
                "max_output_tokens=); not coerced")
        if not (isinstance(self.retry_backoff_s, (int, float))
                and not isinstance(self.retry_backoff_s, bool)
                and math.isfinite(self.retry_backoff_s)
                and self.retry_backoff_s >= 0):
            problems.append(
                "retry_backoff_s must be a finite number >= 0")
        if problems:
            raise LlmConfigError("provider configuration incomplete: "
                                 + "; ".join(problems))

    @classmethod
    def from_env(cls, env: Optional[dict] = None) -> "ProviderConfig":
        env = os.environ if env is None else env
        provider = env.get("PARTI_LLM_PROVIDER", "openai_compatible")
        key_env = PROVIDERS.get(provider, (None, ""))[1]
        raw_cap = (env.get("PARTI_LLM_MAX_TOKENS", "") or "").strip()
        if raw_cap:
            # Strict, same as LlmConfig.from_env (increment 234):
            # a malformed cap is a named config error before any
            # call, never silently replaced by the default.
            if not raw_cap.isdigit():
                raise LlmConfigError(
                    "provider configuration incomplete: "
                    "PARTI_LLM_MAX_TOKENS must be a positive "
                    f"integer, got {raw_cap!r}; not coerced")
            cap = int(raw_cap)
        else:
            cap = 8192
        return cls(provider=provider,
                   model=env.get("PARTI_LLM_MODEL", ""),
                   api_key=env.get(key_env, "") if key_env else "",
                   base_url=env.get("PARTI_LLM_BASE_URL", ""),
                   max_output_tokens=cap)


# --------------------------------------------------------------------------
# Wire adapters: pure build/parse, transport injectable
# --------------------------------------------------------------------------

@dataclass
class ProviderReply:
    text: str = ""
    tool_calls: list = field(default_factory=list)  # [{name,args,reason}]
    usage: dict = field(default_factory=dict)       # tokens if reported
    mock_provider: bool = False
    attempts: int = 1               # actual HTTP attempts made
    retry_notes: list = field(default_factory=list)  # one per retry


class ProviderTransportError(LlmTransportError):
    """Transport failure classified for the retry policy.

    ``retryable`` is True only for transient failures (timeout,
    connection error, HTTP 429/5xx). Plain ``LlmTransportError``
    from an injected transport carries no classification and is
    treated as non-retryable — unknown failures are not retried
    on a guess."""

    def __init__(self, message, *, retryable=False, status=None,
                 retry_after_s=None):
        super().__init__(message)
        self.retryable = retryable
        self.status = status
        self.retry_after_s = retry_after_s


def build_request(cfg: ProviderConfig, system: str, user: str,
                  images: Optional[list] = None) -> tuple:
    """(url, headers, payload). Images: [(mime, base64)] vision input.
    Key always in a header, never in the URL."""
    tools = export_tool_schemas(cfg.provider)
    if cfg.provider == "openai_compatible":
        content = [{"type": "text", "text": user}]
        for mime, b64 in images or []:
            content.append({"type": "image_url", "image_url": {
                "url": f"data:{mime};base64,{b64}"}})
        url = cfg.base_url
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        return url, {"Authorization": f"Bearer {cfg.api_key}"}, {
            "model": cfg.model, "temperature": cfg.temperature,
            "max_tokens": cfg.max_output_tokens,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": content}],
            "tools": tools}
    if cfg.provider == "gemini":
        parts = [{"text": user}]
        for mime, b64 in images or []:
            parts.append({"inline_data": {"mime_type": mime,
                                          "data": b64}})
        base = PROVIDERS["gemini"][0]
        return (f"{base}/models/{cfg.model}:generateContent",
                {"x-goog-api-key": cfg.api_key}, {
                    "system_instruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": parts}],
                    "tools": tools,
                    "generationConfig":
                        {"temperature": cfg.temperature,
                         "maxOutputTokens":
                             cfg.max_output_tokens}})
    # anthropic
    content = [{"type": "text", "text": user}]
    for mime, b64 in images or []:
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": mime, "data": b64}})
    base = PROVIDERS["anthropic"][0]
    return (f"{base}/messages",
            {"x-api-key": cfg.api_key,
             "anthropic-version": "2023-06-01"}, {
                "model": cfg.model, "temperature": cfg.temperature,
                "max_tokens": cfg.max_output_tokens, "system": system,
                "messages": [{"role": "user", "content": content}],
                "tools": tools})


_ABSENT = object()


def _split_reason(args, where: str) -> tuple:
    """Tool-call args object -> (args without reason, reason).

    Increment 240: this used to coerce -- dict(args or {}) turned a
    list of pairs into an args object nobody sent, str(...) turned
    a numeric/object reason into design-log text the model never
    wrote, and a list/string args crashed with an uncaught
    ValueError (parse_reply catches shape errors, not that one).
    Absent args stays {} so the batch layer names
    the missing reason/required args; a present non-object, and a
    present non-string reason (null included), are named transport
    shape errors -- never coerced, never crashed on."""
    if args is _ABSENT:
        return {}, ""
    if not isinstance(args, dict):
        raise LlmTransportError(
            f"{where}: tool-call args must be an object, got "
            f"{type(args).__name__}; the reply was not executed")
    args = dict(args)
    reason = args.pop("reason", "")
    if not isinstance(reason, str):
        raise LlmTransportError(
            f"{where}: tool-call reason must be a string, got "
            f"{type(reason).__name__}; the reply was not executed")
    return args, reason


def _require_dict(value, where: str) -> dict:
    if not isinstance(value, dict):
        raise LlmTransportError(
            f"{where} must be an object, got "
            f"{type(value).__name__}; the reply was not executed")
    return value


def _require_list(value, where: str) -> list:
    if not isinstance(value, list):
        raise LlmTransportError(
            f"{where} must be a list, got "
            f"{type(value).__name__}; the reply was not executed")
    return value


def _require_text(value, where: str) -> str:
    if not isinstance(value, str):
        raise LlmTransportError(
            f"{where} must be a string, got "
            f"{type(value).__name__}; the reply was not executed")
    return value


def _usage_dict(data: dict, key: str, where: str) -> dict:
    usage = data.get(key)
    if usage is None:
        return {}
    return _require_dict(usage, f"{where} {key}")


def _truncation_signal(provider: str, data: dict):
    """The provider's own output-cap signal, or None.

    Increment 237: each adapter previously ignored its finish/stop
    signal, so a reply cut at the output cap was either filed as a
    generic shape error (truncated tool-call arguments) or -- worse
    -- parsed as a complete batch when the calls before the cut
    happened to be whole, and execute_tool_batch then applied a
    partial directive as if it were the whole one. Signals:
    OpenAI-compatible finish_reason=length, Gemini
    finishReason=MAX_TOKENS, Anthropic stop_reason=max_tokens.
    Malformed shapes return None here and keep their existing
    named shape error in parse_reply."""
    try:
        if provider == "openai_compatible":
            choice = data["choices"][0]
            if isinstance(choice, dict) \
                    and choice.get("finish_reason") == "length":
                return "finish_reason=length"
        elif provider == "gemini":
            cand = data["candidates"][0]
            if isinstance(cand, dict) \
                    and cand.get("finishReason") == "MAX_TOKENS":
                return "finishReason=MAX_TOKENS"
        elif provider == "anthropic":
            if data.get("stop_reason") == "max_tokens":
                return "stop_reason=max_tokens"
    except (KeyError, IndexError, TypeError):
        return None
    return None


def parse_reply(provider: str, data: dict) -> ProviderReply:
    """Provider JSON -> ProviderReply. Malformed shapes raise named
    transport errors; unknown tool names are KEPT (the batch layer
    names and rejects them — never silently skipped here)."""
    if not isinstance(data, dict):
        raise LlmTransportError("provider response is not an object")
    signal = _truncation_signal(provider, data)
    if signal is not None:
        # Named before any tool call is parsed: a partial batch is
        # never returned, so nothing downstream can execute it as
        # complete. No retry -- a retry is another billed call and
        # the cap is a human decision (PARTI_LLM_MAX_TOKENS), same
        # discipline as extract_llm_content (increment 234).
        raise LlmTransportError(
            "output_truncated: provider stopped at the output-token "
            f"cap ({signal}); the partial reply and any tool calls "
            "in it were not parsed or executed and no retry was "
            "made -- raise PARTI_LLM_MAX_TOKENS or shorten the "
            "directive, then re-run as a human decision")
    reply = ProviderReply()
    try:
        if provider == "openai_compatible":
            msg = _require_dict(data["choices"][0]["message"],
                                "openai_compatible message")
            content = msg.get("content")
            # null content beside tool_calls is the wire norm; a
            # present non-string (e.g. content-parts list) used to
            # land in reply.text verbatim, breaking its type.
            reply.text = "" if content is None else _require_text(
                content, "openai_compatible message content")
            calls = msg.get("tool_calls")
            for call in ([] if calls is None else _require_list(
                    calls, "openai_compatible tool_calls")):
                fn = _require_dict(
                    _require_dict(call, "openai_compatible "
                                  "tool_call")["function"],
                    "openai_compatible tool_call function")
                if "arguments" not in fn:
                    args = _ABSENT
                else:
                    raw = fn["arguments"]
                    # An empty-string arguments used to read as {}
                    # via `or "{}"`; present-but-empty is malformed
                    # JSON and is named as such below.
                    args = json.loads(raw) \
                        if isinstance(raw, str) else raw
                args, reason = _split_reason(
                    args, "openai_compatible tool_call")
                reply.tool_calls.append(
                    {"name": fn["name"], "args": args,
                     "reason": reason})
            u = _usage_dict(data, "usage", "openai_compatible")
            reply.usage = {"input_tokens": u.get("prompt_tokens"),
                           "output_tokens": u.get("completion_tokens")}
        elif provider == "gemini":
            parts = _require_list(
                _require_dict(data["candidates"][0]["content"],
                              "gemini candidate content")["parts"],
                "gemini candidate parts")
            for part in parts:
                part = _require_dict(part, "gemini part")
                if "text" in part:
                    reply.text += _require_text(part["text"],
                                                "gemini part text")
                elif "functionCall" in part:
                    fc = _require_dict(part["functionCall"],
                                       "gemini functionCall")
                    # Present-but-null args is malformed, not
                    # absent: only a missing key reads as no args.
                    args, reason = _split_reason(
                        fc["args"] if "args" in fc else _ABSENT,
                        "gemini functionCall")
                    reply.tool_calls.append(
                        {"name": fc["name"], "args": args,
                         "reason": reason})
            u = _usage_dict(data, "usageMetadata", "gemini")
            reply.usage = {"input_tokens": u.get("promptTokenCount"),
                           "output_tokens":
                               u.get("candidatesTokenCount")}
        elif provider == "anthropic":
            for block in _require_list(data["content"],
                                       "anthropic content"):
                block = _require_dict(block, "anthropic block")
                if block.get("type") == "text":
                    reply.text += _require_text(
                        block["text"] if "text" in block else "",
                        "anthropic text block text")
                elif block.get("type") == "tool_use":
                    args, reason = _split_reason(
                        block["input"] if "input" in block
                        else _ABSENT, "anthropic tool_use")
                    reply.tool_calls.append(
                        {"name": block["name"], "args": args,
                         "reason": reason})
            u = _usage_dict(data, "usage", "anthropic")
            reply.usage = {"input_tokens": u.get("input_tokens"),
                           "output_tokens": u.get("output_tokens")}
        else:
            raise LlmConfigError(f"unknown provider {provider!r}")
    except LlmConfigError:
        raise
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) \
            as exc:
        raise LlmTransportError(
            f"{provider} response shape not recognised ({exc}); "
            f"top-level keys: {sorted(data)}") from None
    return reply


# Transport: (url, headers, payload, timeout) -> decoded JSON dict.
HttpTransport = Callable[[str, dict, dict, float], dict]


def _urllib_post(url, headers, payload, timeout):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json", **headers},
        method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) \
                as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        excerpt = ""
        try:
            excerpt = exc.read().decode("utf-8", "replace")[:500]
        except Exception:
            pass
        retry_after = None
        raw = exc.headers.get("Retry-After") if exc.headers else None
        if raw is not None:
            try:
                retry_after = float(raw)
            except (TypeError, ValueError):
                retry_after = None  # HTTP-date form: not honored
        raise ProviderTransportError(
            f"provider endpoint returned HTTP {exc.code}: "
            f"{excerpt}",
            retryable=exc.code == 429 or exc.code >= 500,
            status=exc.code, retry_after_s=retry_after) from None
    except http.client.HTTPException as exc:
        # Increment 166: IncompleteRead & friends are not OSError;
        # unwrapped they escaped HttpProvider's bounded, named
        # retry loop entirely. Truncated response = retryable
        # connection failure, still capped by max_retries.
        raise ProviderTransportError(
            f"connection dropped while reading provider endpoint "
            f"response ({type(exc).__name__}: {exc}); the response "
            f"was truncated and no partial body was used",
            retryable=True) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderTransportError(
            f"could not reach provider endpoint: {exc}",
            retryable=True) from None
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise ProviderTransportError(
            "provider returned a non-JSON body") from None


class HttpProvider:
    """Real provider client. Never exercised without the user's key;
    tests inject a fake transport or use MockProvider."""

    def __init__(self, cfg: ProviderConfig,
                 transport: Optional[HttpTransport] = None,
                 sleeper: Callable[[float], None] = time.sleep):
        self.cfg = cfg
        self.transport = transport or _urllib_post
        self.sleeper = sleeper
        self.calls = 0

    def complete(self, system: str, user: str,
                 images: Optional[list] = None) -> ProviderReply:
        url, headers, payload = build_request(
            self.cfg, system, user, images)
        notes = []
        attempt = 0
        while True:
            attempt += 1
            self.calls += 1
            try:
                data = self.transport(
                    url, headers, payload, self.cfg.timeout_s)
                break
            except LlmTransportError as exc:
                retryable = getattr(exc, "retryable", False)
                if not retryable or attempt > self.cfg.max_retries:
                    if notes:
                        raise ProviderTransportError(
                            f"{exc} (gave up after {attempt} "
                            f"attempt(s), max_retries="
                            f"{self.cfg.max_retries}; earlier "
                            f"failures: {'; '.join(notes)})",
                            retryable=retryable,
                            status=getattr(exc, "status", None),
                            retry_after_s=getattr(
                                exc, "retry_after_s", None)) from None
                    raise
                retry_after = getattr(exc, "retry_after_s", None)
                if retry_after is not None \
                        and math.isfinite(retry_after) \
                        and retry_after >= 0:
                    delay = min(retry_after, 30.0)
                else:
                    delay = self.cfg.retry_backoff_s \
                        * (2 ** (attempt - 1))
                notes.append(
                    f"attempt {attempt} failed transiently "
                    f"({exc}); retrying in {delay:g}s")
                self.sleeper(delay)
        reply = parse_reply(self.cfg.provider, data)
        reply.attempts = attempt
        reply.retry_notes = notes
        return reply


class MockProvider:
    """Scripted replies for tests/demos. Labelled in every receipt;
    not an agent and never a silent fallback."""

    def __init__(self, replies: list):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, system: str, user: str,
                 images: Optional[list] = None) -> ProviderReply:
        if not self.replies:
            raise LlmTransportError(
                "mock provider script exhausted (labelled mock, "
                "not a real provider failure)")
        self.calls += 1
        reply = self.replies.pop(0)
        reply.mock_provider = True
        return reply


# --------------------------------------------------------------------------
# Agent context: light, id-complete, truncation named
# --------------------------------------------------------------------------

def build_agent_context(session: ToolSession,
                        selected_ids: Optional[list] = None,
                        max_segments: int = 64) -> dict:
    """What the model may reference. Style DNA travels as id + key
    laws, not the full document (token cost); every id the model is
    allowed to name is listed, and execution re-checks existence —
    the prompt rule 'do not invent ids' is backed by a check, not
    trusted. Truncation, if any, is stated in the context itself."""
    skeleton = derive_skeleton(session.plan)
    segments = [{"id": s.id, "edge": s.edge,
                 "orientation": s.edge,
                 "hierarchy": s.facade_hierarchy, "floor": s.floor}
                for s in skeleton.envelope_segments]
    truncated = max(0, len(segments) - max_segments)
    dna = session.dna
    context = {
        "style_id": dna.id,
        "style_key_laws": {
            "window_ratio_target": dna.window_ratio_target,
            "roof": dna.roof,
            "roof_pitch_deg": dna.roof_pitch_deg,
            "eave_depth_m": dna.eave_depth_m,
            "wall_reveal_depth_m": dna.wall_reveal_depth_m},
        "levels": [{"index": lv.index,
                    "elevation_m": lv.elevation_m,
                    "floor_height_m": lv.floor_height_m}
                   for lv in skeleton.levels],
        "segments": segments[:max_segments],
        "zones": [{"id": z.id, "use": z.use,
                   "daylight_priority": z.daylight_priority}
                  for z in skeleton.zones],
        "selected_ids": list(selected_ids or []),
        "state_version": session.state_version,
    }
    if truncated:
        context["segments_truncated"] = (
            f"{truncated} further segments omitted from context; "
            "they exist and remain addressable by id")
    context["approx_context_tokens"] = \
        len(json.dumps(context)) // 4  # chars/4 estimate, labelled
    return context


AGENT_SYSTEM = """\
You are Parti's design agent, operating a parametric building through
atomic tools. Rules:
- Use tools for every design change; one directive may need several
  tool calls in one round. Every call carries a short architectural
  `reason` (shown to the architect).
- Only reference ids present in the context. Invented level/segment/
  zone ids are rejected at execution and reported.
- If the request cannot be expressed with these tools, reply in text
  saying exactly what cannot be done; do not approximate silently.
- Storey-height changes and other program decisions are proposals:
  the tool layer will record them as capability gaps needing the
  architect's confirmation, never apply them silently."""


# --------------------------------------------------------------------------
# Multi-tool batch: validate-all-first, transactional by default
# --------------------------------------------------------------------------

def _batch_shape_errors(calls) -> list:
    """Entry shape of one tool batch (increment 241).

    The batch is the last gate before execution, and it used to
    coerce or crash on malformed shape: ``call.get("args") or {}``
    read a present ``""``/``False``/``None`` args as an empty
    object (a no-arg tool then applied as if the model had sent
    ``{}``), unknown call keys (an invented ``auto_execute``) were
    silently dropped, a non-object call or non-list batch crashed
    with AttributeError/TypeError and no receipt, and a truthy
    non-object args crashed _prevalidate's id checks. Shape
    errors reject the whole batch in both modes -- best_effort
    partial success is for validation-level rejections, which
    still get per-call receipts; a call whose shape cannot be
    read has no honest receipt. Absent args stays absent here
    and is named downstream (missing required arg / reason);
    present non-object args is a different statement."""
    if not isinstance(calls, list):
        return [f"tool calls must be a list, got {calls!r}"]
    errors = []
    for i, call in enumerate(calls):
        if not isinstance(call, dict):
            errors.append(
                f"call[{i}] must be an object with "
                f"['name', 'args', 'reason'], got {call!r}")
            continue
        unknown = sorted(
            set(call) - {"name", "args", "reason"}, key=repr)
        if unknown:
            errors.append(
                f"call[{i}]: unknown field(s) {unknown}; "
                "known: ['name', 'args', 'reason'] (unknown "
                "fields are rejected, never silently dropped)")
        if "args" in call and not isinstance(call["args"], dict):
            errors.append(
                f"call[{i}].args must be an object, got "
                f"{call['args']!r}; not read as empty")
    return errors


def _prevalidate(session: ToolSession, calls: list) -> list:
    """Every error, collected: unknown tools named (not skipped),
    boundary validation, and id existence against the skeleton."""
    skeleton = derive_skeleton(session.plan)
    seg_ids = {s.id for s in skeleton.envelope_segments}
    zone_ids = {z.id for z in skeleton.zones}
    errors = []
    for i, call in enumerate(calls):
        name, args = call.get("name", ""), call.get("args", {})
        for err in validate_tool_call(name, args, call.get("reason", "")):
            errors.append(f"call[{i}] {name or '?'}: {err}")
        if name == "place_semantic_anchor" \
                and args.get("segment_id") not in seg_ids:
            errors.append(
                f"call[{i}] place_semantic_anchor: unknown segment "
                f"{args.get('segment_id')!r} (not in skeleton)")
        if name == "assign_spatial_zone" \
                and args.get("zone_id") not in zone_ids:
            errors.append(
                f"call[{i}] assign_spatial_zone: unknown zone "
                f"{args.get('zone_id')!r} (not in skeleton)")
        if name == "switch_style_preset" \
                and args.get("preset_id") not in PRESETS:
            errors.append(
                f"call[{i}] switch_style_preset: unknown preset "
                f"{args.get('preset_id')!r}; known {sorted(PRESETS)}")
        if name == "blend_style_dna":
            for key in ("preset_a", "preset_b"):
                if args.get(key) not in PRESETS:
                    errors.append(
                        f"call[{i}] blend_style_dna: unknown preset "
                        f"{args.get(key)!r}")
    return errors


def execute_tool_batch(session: ToolSession, calls: list,
                       mode: str = "atomic") -> dict:
    """Execute one round of tool calls with a batch receipt.

    atomic (default): validate all first; on any validation error
    nothing executes. If execution still rejects mid-batch, dna /
    plan facade+materials / state_version roll back and the receipt
    says ``rolled_back`` — earlier calls in the round do not stay
    applied behind the architect's back. Capability gaps do not
    roll back (they applied nothing) but are itemised.
    best_effort: sequential, partial success explicit in the receipt.
    """
    if mode not in ("atomic", "best_effort"):
        raise ValueError(f"unknown batch mode {mode!r}")
    shape_errors = _batch_shape_errors(calls)
    if shape_errors:
        return {"status": "rejected", "mode": mode,
                "detail": "batch shape invalid; nothing executed",
                "errors": shape_errors, "receipts": [],
                "state_version": session.state_version}
    if mode == "atomic":
        errors = _prevalidate(session, calls)
        if errors:
            return {"status": "rejected", "mode": mode,
                    "detail": "batch validation failed; nothing "
                              "executed",
                    "errors": errors, "receipts": [],
                    "state_version": session.state_version}
    snapshot = (copy.deepcopy(session.dna),
                copy.deepcopy(session.plan.facade),
                copy.deepcopy(session.plan.materials),
                session.state_version,
                copy.deepcopy(session.anchors))
    receipts = []
    for call in calls:
        r = execute_tool(session, call.get("name", ""),
                         call.get("args", {}),
                         reason=call.get("reason", ""))
        receipts.append({"tool": r.tool, "status": r.status,
                         "detail": r.detail, "reason": r.reason,
                         "state_version": r.state_version})
    rejected = [r for r in receipts if r["status"] == "rejected"]
    applied = [r for r in receipts if r["status"] == "applied"]
    gaps = [r for r in receipts if r["status"] == "capability_gap"]
    if mode == "atomic" and rejected:
        (session.dna, session.plan.facade, session.plan.materials,
         session.state_version, session.anchors) = snapshot
        return {"status": "rolled_back", "mode": mode,
                "detail": f"{len(rejected)} call(s) rejected during "
                          "execution; whole batch rolled back to "
                          f"state_version {session.state_version}",
                "receipts": receipts,
                "state_version": session.state_version}
    status = ("applied" if applied and not rejected else
              "partial" if applied else
              "capability_gap" if gaps and not rejected else
              "rejected")
    return {"status": status, "mode": mode,
            "detail": f"{len(applied)} applied, {len(gaps)} "
                      f"capability_gap, {len(rejected)} rejected",
            "receipts": receipts,
            "state_version": session.state_version}


def run_agent_directive(session: ToolSession, directive: str,
                        provider, selected_ids: Optional[list] = None,
                        mode: str = "atomic",
                        price_table: Optional[dict] = None) -> dict:
    """One natural-language directive -> provider -> tool batch ->
    receipt. Text-only replies apply nothing and say so. Cost is
    computed only from a caller price table
    {input_per_1k, output_per_1k}; otherwise tokens+calls only."""
    if not directive or not directive.strip():
        raise ValueError("directive must be non-empty")
    context = build_agent_context(session, selected_ids)
    user = ("Current building context (JSON):\n"
            + json.dumps(context, ensure_ascii=False)
            + f"\n\nArchitect directive: {directive}")
    reply = provider.complete(AGENT_SYSTEM, user)
    receipt = {"mock_provider": reply.mock_provider,
               "provider_calls": reply.attempts,
               "provider_attempts": reply.attempts,
               "retry_notes": list(reply.retry_notes),
               "usage": reply.usage,
               "model_text": reply.text}
    if price_table and reply.usage.get("input_tokens") is not None:
        receipt["cost"] = round(
            reply.usage["input_tokens"] / 1000
            * price_table.get("input_per_1k", 0)
            + (reply.usage.get("output_tokens") or 0) / 1000
            * price_table.get("output_per_1k", 0), 6)
    else:
        receipt["cost"] = None
        receipt["cost_note"] = ("no caller price table / no usage "
                                "reported; Parti does not invent "
                                "prices")
    if not reply.tool_calls:
        receipt.update(
            status="text_only",
            detail="model replied without tool calls; nothing "
                   "applied. If the reply declines or cannot "
                   "express the request, treat it as a capability "
                   "gap for the architect, not a silent no-op",
            state_version=session.state_version)
        return receipt
    batch = execute_tool_batch(session, reply.tool_calls, mode=mode)
    receipt.update(batch)
    return receipt


# --------------------------------------------------------------------------
# Visual critique loop (concept 15) — per-session, confirmation-gated
# --------------------------------------------------------------------------

def decode_proposed_calls(raw_calls: list) -> list:
    """Structured-output adapters: some providers' response_schema
    forbids free-form dicts, so arguments travel as a JSON string
    (``arguments_json``) and are decoded + re-validated here. The
    string trick is adopted; what it must not become is a bypass —
    decoded args go through the same batch validation as any call.
    Decode failures are collected, not printed and skipped.

    Increment 238: normalisation must not silently drop intent
    either. Unknown proposal keys (e.g. an invented
    ``auto_execute``), args and arguments_json both present
    (ambiguous which the model meant), a non-object args, and
    tool/name disagreeing are named errors; a falsy non-object
    args (``false``/``0``/``""``) is not quietly read as ``{}``.
    Absent args with no arguments_json stays ``{}`` here and is
    named by parse_critique / validate_tool_call downstream.
    Increment 241: present tool/name/reason must be strings (a
    numeric tool or null reason used to pass through decode
    untouched), and name selection is by presence, not truthiness
    (``tool: ""`` no longer falls through to ``name`` silently --
    it disagrees by name above)."""
    calls, errors = [], []
    if raw_calls is not None and not isinstance(raw_calls, list):
        return [], [f"proposed_tool_calls must be a list, got "
                    f"{raw_calls!r}"]
    for i, raw in enumerate(raw_calls or []):
        if not isinstance(raw, dict):
            errors.append(f"proposal[{i}]: not an object")
            continue
        unknown = sorted(
            set(raw) - {"tool", "name", "args", "arguments_json",
                        "reason"}, key=repr)
        if unknown:
            errors.append(
                f"proposal[{i}]: unknown field(s) {unknown}; "
                "known: ['tool', 'name', 'args', "
                "'arguments_json', 'reason'] (unknown fields "
                "are rejected, never silently dropped)")
            continue
        bad_type = [key for key in ("tool", "name", "reason")
                    if key in raw
                    and not isinstance(raw[key], str)]
        if bad_type:
            errors.append(
                f"proposal[{i}]: field(s) {bad_type} must be "
                f"strings, got "
                f"{ {k: raw[k] for k in bad_type} !r}; "
                "not coerced, null is not absent")
            continue
        if "tool" in raw and "name" in raw \
                and raw["tool"] != raw["name"]:
            errors.append(
                f"proposal[{i}]: tool {raw['tool']!r} and name "
                f"{raw['name']!r} disagree; send one")
            continue
        if "args" in raw and "arguments_json" in raw:
            errors.append(
                f"proposal[{i}]: both args and arguments_json "
                "present; ambiguous which the model meant, "
                "send one")
            continue
        args = raw.get("args")
        if "args" in raw and not isinstance(args, dict):
            errors.append(
                f"proposal[{i}].args must be an object, got "
                f"{args!r}; not read as empty")
            continue
        if args is None and "arguments_json" in raw:
            try:
                args = json.loads(raw["arguments_json"])
            except (json.JSONDecodeError, TypeError) as exc:
                errors.append(
                    f"proposal[{i}] arguments_json undecodable: {exc}")
                continue
            if not isinstance(args, dict):
                errors.append(
                    f"proposal[{i}] arguments_json must decode "
                    f"to an object, got {args!r}")
                continue
        calls.append({"name": raw["tool"] if "tool" in raw
                      else raw.get("name", ""),
                      "args": args if args is not None else {},
                      "reason": raw.get("reason", "")})
    return calls, errors


def load_capture_images(paths: list, allowed_root: str) -> tuple:
    """Local capture files -> [(mime, base64)]. Path safety: every
    path must resolve inside allowed_root (the UE Saved/captures
    dir); traversal or outside paths are named errors, missing
    files are named errors — never silently skipped. Cloud mode
    (signed URLs) is a different adapter, not this function."""
    import base64
    root = Path(allowed_root).resolve()
    images, errors = [], []
    for p in paths or []:
        resolved = (root / p).resolve() if not Path(p).is_absolute() \
            else Path(p).resolve()
        if root not in resolved.parents and resolved != root:
            errors.append(f"capture path {p!r} escapes allowed root "
                          f"{str(root)!r}; refused")
            continue
        if not resolved.is_file():
            errors.append(f"capture image missing: {p!r}")
            continue
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png"}.get(resolved.suffix.lower())
        if mime is None:
            errors.append(f"capture image {p!r}: unsupported type "
                          f"{resolved.suffix!r}")
            continue
        images.append((mime, base64.b64encode(
            resolved.read_bytes()).decode("ascii")))
    return images, errors


@dataclass
class CritiqueLoop:
    """Per-session critique state (the source concept's global
    critique_session would cross-contaminate editor windows).

    Standing discipline, not negotiable by code completeness:
    itemised dimension scores only (overall_score / pass threshold
    rejected by parse_critique), proposals execute ONLY after
    explicit confirmation, snapshots are kept for the architect to
    pick (no Best-of-N auto-rollback by model score), no sleep
    theatre, round cap + cost estimate stated before spending."""
    session: ToolSession
    mark_targets: dict
    round: int = 0
    history: list = field(default_factory=list)   # confirmed rounds
    pending: Optional[dict] = None                # unconfirmed critique
    snapshots: list = field(default_factory=list)  # (round, version, dna)

    def submit_critique(self, data: dict) -> dict:
        """Validate one critique payload; store as pending proposals.
        Executes nothing."""
        if self.round >= MAX_ROUNDS:
            return {"status": "rejected",
                    "detail": f"round cap {MAX_ROUNDS} reached; "
                              "architect picks a snapshot or starts "
                              "a new loop explicitly"}
        calls, decode_errors = decode_proposed_calls(
            data.get("proposed_tool_calls"))
        if decode_errors:
            return {"status": "rejected", "errors": decode_errors,
                    "detail": "proposal arguments undecodable; "
                              "nothing stored, nothing executed"}
        normalised = dict(data)
        normalised["proposed_tool_calls"] = [
            {"tool": c["name"], "args": c["args"],
             "reason": c["reason"]} for c in calls]
        receipt = parse_critique(normalised, self.mark_targets)
        self.pending = {"receipt": receipt, "calls": calls}
        return {"status": "pending_confirmation",
                "round": self.round + 1,
                "dimension_scores": receipt.dimension_scores,
                "dimension_ratings": receipt.dimension_ratings,
                "annotations": receipt.annotations,
                "proposals": calls,
                "cost_estimate": estimate_review_cost(
                    rounds=self.round + 1),
                "detail": "proposals NOT executed; confirm "
                          "explicitly to apply"}

    def confirm_pending(self, mode: str = "atomic") -> dict:
        if self.pending is None:
            return {"status": "rejected",
                    "detail": "no pending critique to confirm"}
        calls = self.pending["calls"]
        batch = execute_tool_batch(self.session, calls, mode=mode)
        self.snapshots.append(
            (self.round + 1, self.session.state_version,
             copy.deepcopy(self.session.dna)))
        self.history.append(
            {"round": self.round + 1,
             "dimension_scores":
                 self.pending["receipt"].dimension_scores,
             "dimension_ratings":
                 self.pending["receipt"].dimension_ratings,
             "batch_status": batch["status"]})
        self.round += 1
        self.pending = None
        return {"status": batch["status"], "round": self.round,
                "batch": batch,
                "detail": "snapshot kept; architect may pick any "
                          "round — no auto-rollback by score"}

    def pick_snapshot(self, round_no: int) -> dict:
        for rnd, version, dna in self.snapshots:
            if rnd == round_no:
                self.session.dna = copy.deepcopy(dna)
                self.session.state_version = version
                return {"status": "applied", "round": rnd,
                        "state_version": version,
                        "detail": "architect-selected snapshot "
                                  "restored"}
        return {"status": "rejected",
                "detail": f"no snapshot for round {round_no}; kept: "
                          f"{[s[0] for s in self.snapshots]}"}
