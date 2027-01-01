"""Provider tool-path output truncation (increment 237).

Increment 234 named truncation on the llm.py program path, but the
providers.py tool path ignored every finish/stop signal: Anthropic
hardcoded max_tokens=4096, the other two adapters sent no cap, and
parse_reply never looked at finish_reason / finishReason /
stop_reason. A reply cut at the cap was filed as a generic shape
error when tool-call arguments were truncated, or -- worse -- parsed
as a complete batch when the calls before the cut were whole, and
the partial directive executed as if complete.
"""

import json
import unittest

from parti.llm import LlmConfigError, LlmTransportError
from parti.providers import (HttpProvider, ProviderConfig,
                             build_request, parse_reply)


def _cfg(provider, **kw):
    base = {"model": "m", "api_key": "k"}
    if provider == "openai_compatible":
        base["base_url"] = "https://api.example.com/v1"
    base.update(kw)
    return ProviderConfig(provider=provider, **base)


class TruncationNamedTests(unittest.TestCase):
    def test_openai_length_with_whole_call_still_rejected(self):
        # The dangerous case: first call is whole, the cut took the
        # rest. Returning it would execute a partial directive.
        with self.assertRaises(LlmTransportError) as ctx:
            parse_reply("openai_compatible", {
                "choices": [{
                    "finish_reason": "length",
                    "message": {"content": "", "tool_calls": [
                        {"function": {
                            "name": "query_site_context",
                            "arguments": json.dumps(
                                {"reason": "check"})}}]}}]})
        self.assertIn("output_truncated", str(ctx.exception))
        self.assertIn("finish_reason=length", str(ctx.exception))
        self.assertIn("not parsed or executed", str(ctx.exception))

    def test_openai_length_truncated_arguments_not_shape_error(self):
        with self.assertRaises(LlmTransportError) as ctx:
            parse_reply("openai_compatible", {
                "choices": [{
                    "finish_reason": "length",
                    "message": {"content": "", "tool_calls": [
                        {"function": {
                            "name": "query_site_context",
                            "arguments": '{"reason": "che'}}]}}]})
        self.assertIn("output_truncated", str(ctx.exception))
        self.assertNotIn("shape not recognised", str(ctx.exception))

    def test_gemini_max_tokens_named(self):
        with self.assertRaises(LlmTransportError) as ctx:
            parse_reply("gemini", {
                "candidates": [{
                    "finishReason": "MAX_TOKENS",
                    "content": {"parts": [
                        {"functionCall": {
                            "name": "query_site_context",
                            "args": {"reason": "check"}}}]}}]})
        self.assertIn("output_truncated", str(ctx.exception))
        self.assertIn("finishReason=MAX_TOKENS", str(ctx.exception))

    def test_anthropic_max_tokens_named(self):
        with self.assertRaises(LlmTransportError) as ctx:
            parse_reply("anthropic", {
                "stop_reason": "max_tokens",
                "content": [{"type": "tool_use",
                             "name": "query_site_context",
                             "input": {"reason": "check"}}]})
        self.assertIn("output_truncated", str(ctx.exception))
        self.assertIn("stop_reason=max_tokens", str(ctx.exception))

    def test_normal_finish_signals_parse(self):
        oai = parse_reply("openai_compatible", {
            "choices": [{"finish_reason": "tool_calls",
                         "message": {"content": "hi"}}]})
        gem = parse_reply("gemini", {
            "candidates": [{"finishReason": "STOP",
                            "content": {"parts": [{"text": "hi"}]}}]})
        ant = parse_reply("anthropic", {
            "stop_reason": "tool_use",
            "content": [{"type": "text", "text": "hi"}]})
        self.assertEqual([r.text for r in (oai, gem, ant)],
                         ["hi", "hi", "hi"])

    def test_http_provider_truncation_not_retried(self):
        # Parse happens after the transport retry loop: a truncated
        # reply is one billed call, never silently re-asked.
        calls = []

        def fake(url, headers, payload, timeout):
            calls.append(1)
            return {"candidates": [{
                "finishReason": "MAX_TOKENS",
                "content": {"parts": [{"text": "partial"}]}}]}

        with self.assertRaises(LlmTransportError):
            HttpProvider(_cfg("gemini"),
                         transport=fake).complete("s", "u")
        self.assertEqual(len(calls), 1)


class OutputCapTests(unittest.TestCase):
    def test_cap_sent_to_all_three_providers(self):
        _, _, oai = build_request(_cfg("openai_compatible"), "s", "u")
        _, _, gem = build_request(_cfg("gemini"), "s", "u")
        _, _, ant = build_request(_cfg("anthropic"), "s", "u")
        self.assertEqual(oai["max_tokens"], 8192)
        self.assertEqual(
            gem["generationConfig"]["maxOutputTokens"], 8192)
        # Was hardcoded 4096 before increment 237.
        self.assertEqual(ant["max_tokens"], 8192)

    def test_custom_cap_and_validation(self):
        _, _, ant = build_request(
            _cfg("anthropic", max_output_tokens=4096), "s", "u")
        self.assertEqual(ant["max_tokens"], 4096)
        for bad in (True, 255, 131073, "8192", 8192.0):
            with self.assertRaises(LlmConfigError):
                _cfg("gemini", max_output_tokens=bad)

    def test_from_env_cap_strict(self):
        env = {"PARTI_LLM_PROVIDER": "gemini",
               "PARTI_LLM_MODEL": "m",
               "PARTI_LLM_GEMINI_API_KEY": "k",
               "PARTI_LLM_MAX_TOKENS": "4096"}
        self.assertEqual(
            ProviderConfig.from_env(env).max_output_tokens, 4096)
        env["PARTI_LLM_MAX_TOKENS"] = "lots"
        with self.assertRaises(LlmConfigError) as ctx:
            ProviderConfig.from_env(env)
        self.assertIn("not coerced", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
