"""Increment 234: output truncation named, failure cause in receipt.

The 2027-01-01 channel run lost a case to finish_reason=length at
21329 chars (overlong capability_gaps cut mid-JSON by the provider
default cap). It surfaced as a generic parse failure, and the
decision assumptions named the fallback but not its cause. Fake
transports only -- never the network.
"""
import json
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.byok_eval import classify_llm_failure
from parti.llm import (LlmConfig, LlmConfigError, LlmTransportError,
                       extract_llm_content, translate_description,
                       urllib_transport)
from parti.examples import house
from parti.masterplan_llm import (parse_masterplan_json,
                                  translate_masterplan_description)

CONFIG = LlmConfig(base_url="https://example.invalid/v1",
                   model="test-model", api_key="sk-test-only")


def truncated(text='{"building_type": "house", "capability_gaps": ['):
    return {"choices": [{"message": {"content": text},
                         "finish_reason": "length"}]}


class TruncationNamedTests(unittest.TestCase):
    def test_single_building_truncation_named_not_parse_failure(self):
        with self.assertRaises(LlmTransportError) as ctx:
            translate_description(
                "a house", config=CONFIG,
                transport=lambda c, p: truncated())
        msg = str(ctx.exception)
        self.assertIn("output_truncated", msg)
        self.assertIn("finish_reason=length", msg)
        self.assertIn("PARTI_LLM_MAX_TOKENS", msg)
        self.assertIn("no retry was made", msg)

    def test_masterplan_truncation_named(self):
        with self.assertRaises(LlmTransportError) as ctx:
            translate_masterplan_description(
                "a campus", 60.0, 40.0, config=CONFIG,
                transport=lambda c, p: truncated('{"layout":'))
        self.assertIn("output_truncated", str(ctx.exception))

    def test_stop_finish_reason_passes_content_through(self):
        resp = {"choices": [{"message": {"content": "{}"},
                             "finish_reason": "stop"}]}
        self.assertEqual(extract_llm_content(resp), "{}")

    def test_missing_finish_reason_passes_content_through(self):
        resp = {"choices": [{"message": {"content": "{}"}}]}
        self.assertEqual(extract_llm_content(resp), "{}")

    def test_anthropic_stop_reason_normalized_to_length(self):
        cfg = LlmConfig(base_url="https://api.anthropic.com/v1",
                        model="test-model", api_key="sk-test-only")
        body = json.dumps({
            "content": [{"type": "text", "text": '{"partial":'}],
            "stop_reason": "max_tokens"}).encode()

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return body

        with mock.patch("parti.llm.urllib.request.urlopen",
                        return_value=FakeResponse()):
            resp = urllib_transport(
                cfg, {"model": "test-model",
                      "messages": [{"role": "user",
                                    "content": "hi"}]})
        self.assertEqual(resp["choices"][0]["finish_reason"], "length")
        with self.assertRaises(LlmTransportError) as ctx:
            extract_llm_content(resp)
        self.assertIn("output_truncated", str(ctx.exception))


class ExplicitCapTests(unittest.TestCase):
    def test_payload_carries_explicit_default_cap(self):
        seen = {}

        def fake(config, payload):
            seen.update(payload)
            return truncated()

        with self.assertRaises(LlmTransportError):
            translate_description("a house", config=CONFIG,
                                  transport=fake)
        self.assertEqual(seen["max_tokens"], 8192)

    def test_masterplan_payload_carries_cap(self):
        seen = {}

        def fake(config, payload):
            seen.update(payload)
            return truncated()

        cfg = LlmConfig(base_url="https://example.invalid/v1",
                        model="test-model", api_key="sk-test-only",
                        max_output_tokens=4096)
        with self.assertRaises(LlmTransportError):
            translate_masterplan_description(
                "a campus", 60.0, 40.0, config=cfg, transport=fake)
        self.assertEqual(seen["max_tokens"], 4096)

    def test_env_cap_parsed_and_malformed_named(self):
        env = {"PARTI_LLM_BASE_URL": "https://example.invalid/v1",
               "PARTI_LLM_MODEL": "m", "PARTI_LLM_API_KEY": "k",
               "PARTI_LLM_MAX_TOKENS": "4096"}
        self.assertEqual(LlmConfig.from_env(env).max_output_tokens,
                         4096)
        env["PARTI_LLM_MAX_TOKENS"] = "lots"
        with self.assertRaises(LlmConfigError) as ctx:
            LlmConfig.from_env(env)
        self.assertIn("PARTI_LLM_MAX_TOKENS", str(ctx.exception))
        self.assertIn("not coerced", str(ctx.exception))

    def test_cap_validation_not_coerced(self):
        for bad in (True, 8192.0, "8192", 100, 200000):
            with self.assertRaises(LlmConfigError, msg=repr(bad)):
                LlmConfig(base_url="https://example.invalid/v1",
                          model="m", api_key="k",
                          max_output_tokens=bad)


class ClassifyTests(unittest.TestCase):
    def test_output_truncated_classified_parse_not_discipline(self):
        # The fallback reason text carries both markers; truncation
        # must win or every truncated fallback reads as discipline.
        text = ("LLM planning unavailable (output_truncated: LLM "
                "stopped at the output-token cap "
                "(finish_reason=length) after 21329 chars); fell "
                "back to the rule planner")
        got = classify_llm_failure(text)
        self.assertEqual(got["category"], "parse")
        self.assertEqual(got["subcategory"], "output_truncated")


class FailureCauseInAssumptionsTests(unittest.TestCase):
    def test_single_building_reason_verbatim_in_assumptions(self):
        reason = ("output_truncated: LLM stopped at the "
                  "output-token cap (finish_reason=length) after "
                  "21329 chars")
        with mock.patch.object(
                agent, "translate_description",
                side_effect=LlmTransportError(reason)):
            r = ArchitectSession("t234-single").design(
                DesignBrief(prompt="一栋住宅", use_llm=True))
        self.assertEqual(r.decision.source, "rule_planner")
        self.assertTrue(any(
            "llm planning failed" in a and reason in a
            for a in r.decision.assumptions),
            r.decision.assumptions)

    def test_masterplan_reason_verbatim_in_assumptions(self):
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmTransportError("fake provider down")):
            r = ArchitectSession("t234-mp").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            max_floors=4))
        self.assertTrue(any(
            "llm masterplan planning failed" in a
            and "fake provider down" in a
            for a in r.decision.assumptions),
            r.decision.assumptions)


    def test_bespoke_reason_verbatim_in_assumptions(self):
        comp = parse_masterplan_json(json.dumps({
            "layout": "courtyard_complex",
            "rationale": "axis",
            "buildings": [
                {"name": "Main Hall", "typology": "u_courtyard",
                 "style_id": "neo_chinese",
                 "program_template": "office2",
                 "rationale": "north anchor"},
                {"name": "West Pavilion", "typology": "l_wing",
                 "style_id": "neo_chinese",
                 "program_template": "house",
                 "rationale": "west side"}],
            "capability_gaps": []}))

        def flaky(prompt, style_context=None):
            if "West Pavilion --" in prompt:
                raise LlmTransportError("output_truncated: cut")
            return house(), []

        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(agent, "translate_description",
                                  flaky):
            r = ArchitectSession("t234-bespoke").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0, site_depth_m=42.0))
        self.assertTrue(any(
            "West Pavilion: bespoke llm translation failed" in a
            and "output_truncated: cut" in a
            for a in r.decision.assumptions),
            r.decision.assumptions)


if __name__ == "__main__":
    unittest.main()
