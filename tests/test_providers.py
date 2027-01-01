import json
import tempfile
import unittest
from pathlib import Path

from parti.examples import house
from parti.ir import BuildingPlan
from parti.llm import LlmConfigError, LlmTransportError
from parti.providers import (
    CritiqueLoop, HttpProvider, MockProvider, ProviderConfig,
    ProviderReply, build_agent_context, build_request,
    decode_proposed_calls, execute_tool_batch, export_tool_schemas,
    load_capture_images, parse_reply, run_agent_directive)
from parti.review import plan_cameras
from parti.solver import solve
from parti.tools import TOOLS, ToolSession


def session():
    prog = house()
    return ToolSession(plan=BuildingPlan(program=prog,
                                         plan=solve(prog)))


class TestSchemaExport(unittest.TestCase):
    def test_three_formats_same_registry(self):
        oai = export_tool_schemas("openai_compatible")
        gem = export_tool_schemas("gemini")
        ant = export_tool_schemas("anthropic")
        self.assertEqual(len(oai), len(TOOLS))
        self.assertEqual(
            {t["function"]["name"] for t in oai}, set(TOOLS))
        self.assertEqual(
            {t["name"] for t in gem[0]["function_declarations"]},
            set(TOOLS))
        self.assertEqual({t["name"] for t in ant}, set(TOOLS))
        for t in ant:  # reason mandatory on the wire
            self.assertIn("reason",
                          t["input_schema"]["required"])

    def test_unknown_provider_named(self):
        with self.assertRaises(LlmConfigError):
            export_tool_schemas("some_vendor")

    def test_schema_matches_validate_boundary(self):
        # Increment 239: schema properties/required must equal the
        # ToolSpec required+optional (+reason) the boundary enforces,
        # so following the schema cannot earn "unknown arg" and the
        # schema cannot understate what validation demands.
        from parti.providers import TOOL_ARG_SCHEMAS
        from parti.tools import validate_tool_call
        self.assertEqual(set(TOOL_ARG_SCHEMAS), set(TOOLS))
        for name, spec in TOOLS.items():
            schema = TOOL_ARG_SCHEMAS[name]
            self.assertEqual(
                set(schema["properties"]),
                set(spec.required_args) | set(spec.optional_args)
                | {"reason"}, name)
            self.assertEqual(set(schema["required"]),
                             set(spec.required_args) | {"reason"},
                             name)
            self.assertFalse(schema["additionalProperties"], name)
        # Enum/range mirrors the boundary enforces.
        self.assertEqual(
            TOOL_ARG_SCHEMAS["place_semantic_anchor"]
            ["properties"]["kind"]["enum"],
            ["entrance", "window_zone"])
        height = TOOL_ARG_SCHEMAS["update_level_heights"][
            "properties"]["height_m"]
        self.assertEqual((height["minimum"], height["maximum"]),
                         (2.4, 6.0))
        self.assertTrue(validate_tool_call(
            "update_level_heights",
            {"level": "L1", "height_m": 7.0}, "r"))
        patch_item = TOOL_ARG_SCHEMAS["patch_style_dna"][
            "properties"]["patch"]["items"]
        self.assertIn("/window_ratio_target",
                      patch_item["properties"]["path"]["enum"])
        self.assertEqual(
            patch_item["properties"]["value"]["type"], "number")


class TestProviderConfig(unittest.TestCase):
    def test_key_bound_to_provider(self):
        # Generic key must not be borrowed for Gemini.
        with self.assertRaises(LlmConfigError) as ctx:
            ProviderConfig.from_env({
                "PARTI_LLM_PROVIDER": "gemini",
                "PARTI_LLM_MODEL": "m",
                "PARTI_LLM_API_KEY": "generic-key"})
        self.assertIn("PARTI_LLM_GEMINI_API_KEY", str(ctx.exception))
        cfg = ProviderConfig.from_env({
            "PARTI_LLM_PROVIDER": "gemini", "PARTI_LLM_MODEL": "m",
            "PARTI_LLM_GEMINI_API_KEY": "g-key"})
        self.assertEqual(cfg.provider, "gemini")

    def test_named_provider_custom_endpoint_rejected(self):
        with self.assertRaises(LlmConfigError):
            ProviderConfig(provider="anthropic", model="m",
                           api_key="k",
                           base_url="https://evil.example/v1")

    def test_no_hardcoded_model(self):
        with self.assertRaises(LlmConfigError):
            ProviderConfig(provider="gemini", api_key="k")


class TestWireAdapters(unittest.TestCase):
    def test_key_in_header_never_url(self):
        for provider, kw in (
                ("gemini", {}), ("anthropic", {}),
                ("openai_compatible",
                 {"base_url": "https://api.example.com/v1"})):
            cfg = ProviderConfig(provider=provider, model="m",
                                 api_key="secret-key", **kw)
            url, headers, payload = build_request(cfg, "sys", "hi")
            self.assertNotIn("secret-key", url)
            self.assertIn("secret-key", json.dumps(headers))

    def test_parse_three_reply_shapes(self):
        oai = parse_reply("openai_compatible", {
            "choices": [{"message": {"content": "",
                                     "tool_calls": [{"function": {
                                         "name": "query_site_context",
                                         "arguments": json.dumps(
                                             {"reason": "check"})}}]}}],
            "usage": {"prompt_tokens": 10,
                      "completion_tokens": 5}})
        gem = parse_reply("gemini", {
            "candidates": [{"content": {"parts": [
                {"functionCall": {"name": "query_site_context",
                                  "args": {"reason": "check"}}}]}}],
            "usageMetadata": {"promptTokenCount": 10,
                              "candidatesTokenCount": 5}})
        ant = parse_reply("anthropic", {
            "content": [{"type": "tool_use",
                         "name": "query_site_context",
                         "input": {"reason": "check"}}],
            "usage": {"input_tokens": 10, "output_tokens": 5}})
        for reply in (oai, gem, ant):
            self.assertEqual(reply.tool_calls[0]["name"],
                             "query_site_context")
            self.assertEqual(reply.tool_calls[0]["reason"], "check")
            self.assertEqual(reply.usage["input_tokens"], 10)

    def test_unknown_tool_kept_for_batch_to_name(self):
        reply = parse_reply("gemini", {
            "candidates": [{"content": {"parts": [
                {"functionCall": {"name": "make_pretty",
                                  "args": {"reason": "x"}}}]}}]})
        self.assertEqual(reply.tool_calls[0]["name"], "make_pretty")

    def test_tool_call_args_and_reason_not_coerced(self):
        # Increment 240: _split_reason coerced -- a list of pairs
        # became an args object, a numeric/object reason became
        # design-log text, list args crashed uncaught. Present
        # non-object args and non-string reason (null included)
        # are named transport errors on all three wires.
        bad = [
            ("openai_compatible", {"choices": [{"message": {
                "content": "", "tool_calls": [{"function": {
                    "name": "x",
                    "arguments": '[["reason", "hi"]]'}}]}}]}),
            ("openai_compatible", {"choices": [{"message": {
                "content": "", "tool_calls": [{"function": {
                    "name": "x", "arguments": ""}}]}}]}),
            ("gemini", {"candidates": [{"content": {"parts": [
                {"functionCall": {"name": "x",
                                  "args": {"reason": 123}}}]}}]}),
            ("gemini", {"candidates": [{"content": {"parts": [
                {"functionCall": {"name": "x",
                                  "args": {"reason": None}}}]}}]}),
            ("gemini", {"candidates": [{"content": {"parts": [
                {"functionCall": {"name": "x", "args": None}}]}}]}),
            ("anthropic", {"content": [
                {"type": "tool_use", "name": "x",
                 "input": ["reason"]}]}),
        ]
        for provider, data in bad:
            with self.assertRaises(LlmTransportError, msg=provider):
                parse_reply(provider, data)
        # Absent args stays {} for the batch layer to name the
        # missing reason; absent is not present-but-null.
        reply = parse_reply("gemini", {"candidates": [{"content": {
            "parts": [{"functionCall": {"name": "x"}}]}}]})
        self.assertEqual(reply.tool_calls[0]["args"], {})
        self.assertEqual(reply.tool_calls[0]["reason"], "")

    def test_reply_containers_and_text_not_coerced(self):
        # Increment 240: non-object containers crashed with
        # uncaught AttributeError and a content-parts list landed
        # in reply.text verbatim. All named; null OpenAI content
        # beside tool_calls (the wire norm) still parses.
        bad = [
            ("anthropic", {"content": ["hi"]}),
            ("anthropic", {"content": [], "usage": [1]}),
            ("gemini", {"candidates": [{"content": {"parts": [
                {"functionCall": "x"}]}}]}),
            ("gemini", {"candidates": [{"content": {"parts": [
                {"text": 5}]}}]}),
            ("openai_compatible", {"choices": [{"message": {
                "content": [{"type": "text", "text": "hi"}]}}]}),
            ("openai_compatible", {"choices": [{"message": {
                "content": "", "tool_calls": [{"function": "x"}]}}]}),
        ]
        for provider, data in bad:
            with self.assertRaises(LlmTransportError, msg=provider):
                parse_reply(provider, data)
        reply = parse_reply("openai_compatible", {"choices": [
            {"message": {"content": None, "tool_calls": [
                {"function": {"name": "x",
                              "arguments": '{"reason": "r"}'}}]}}]})
        self.assertEqual(reply.text, "")
        self.assertEqual(reply.tool_calls[0]["reason"], "r")

    def test_http_provider_injected_transport(self):
        cfg = ProviderConfig(provider="gemini", model="m",
                             api_key="k")
        seen = {}

        def fake(url, headers, payload, timeout):
            seen["url"] = url
            return {"candidates": [{"content": {"parts": [
                {"text": "hello"}]}}]}

        reply = HttpProvider(cfg, transport=fake).complete("s", "u")
        self.assertEqual(reply.text, "hello")
        self.assertFalse(reply.mock_provider)


class TestBatchTransaction(unittest.TestCase):
    def test_atomic_validation_collects_all_errors(self):
        s = session()
        out = execute_tool_batch(s, [
            {"name": "make_pretty", "args": {}, "reason": "x"},
            {"name": "place_semantic_anchor",
             "args": {"segment_id": "wall_nope", "kind": "entrance",
                      "u_position": 0.5},
             "reason": "x"},
            {"name": "switch_style_preset",
             "args": {"preset_id": "neo_chinese"}, "reason": "x"}])
        self.assertEqual(out["status"], "rejected")
        self.assertGreaterEqual(len(out["errors"]), 2)
        self.assertEqual(s.state_version, 0)  # nothing executed
        self.assertNotEqual(s.dna.id, "neo_chinese")

    def test_atomic_rollback_on_execution_rejection(self):
        s = session()
        before = s.dna.id
        out = execute_tool_batch(s, [
            {"name": "switch_style_preset",
             "args": {"preset_id": "neo_chinese"}, "reason": "x"},
            {"name": "request_bespoke_genai_asset",
             "args": {"anchor": "gate"}, "reason": "x"}])
        self.assertEqual(out["status"], "rolled_back")
        self.assertEqual(s.dna.id, before)
        self.assertEqual(s.state_version, 0)

    def test_batch_shape_named_not_coerced_or_crashed(self):
        # Increment 241: present falsy args read as {} (no-arg
        # tool applied), unknown call keys dropped, non-object
        # call / non-list batch / truthy non-object args crashed
        # with no receipt.
        for calls in (
                [{"name": "query_site_context", "args": "",
                  "reason": "r"}],
                [{"name": "query_site_context", "args": None,
                  "reason": "r"}],
                [{"name": "query_site_context", "args": False,
                  "reason": "r"}],
                [{"name": "query_site_context", "args": {},
                  "reason": "r", "auto_execute": True}],
                ["query_site_context"],
                {"name": "query_site_context"},
                None,
                [{"name": "place_semantic_anchor", "args": "x",
                  "reason": "r"}],
                [{"name": "blend_style_dna", "args": [1],
                  "reason": "r"}]):
            for mode in ("atomic", "best_effort"):
                s = session()
                out = execute_tool_batch(s, calls, mode=mode)
                self.assertEqual(out["status"], "rejected",
                                 msg=f"{calls!r} {mode}")
                self.assertTrue(out["errors"],
                                msg=f"{calls!r} {mode}")
                self.assertEqual(out["receipts"], [])
                self.assertEqual(s.state_version, 0)
        # Absent args is not present-null: still named downstream
        # (missing required arg), and a well-shaped batch applies.
        s = session()
        out = execute_tool_batch(s, [
            {"name": "switch_style_preset", "reason": "r"}])
        self.assertEqual(out["status"], "rejected")
        self.assertTrue(any("preset_id" in e
                            for e in out["errors"]))
        out = execute_tool_batch(s, [
            {"name": "query_site_context", "args": {},
             "reason": "r"}])
        self.assertEqual(out["status"], "applied")

    def test_best_effort_partial_explicit(self):
        s = session()
        out = execute_tool_batch(s, [
            {"name": "switch_style_preset",
             "args": {"preset_id": "neo_chinese"}, "reason": "x"},
            {"name": "request_bespoke_genai_asset",
             "args": {"anchor": "gate"}, "reason": "x"}],
            mode="best_effort")
        self.assertEqual(out["status"], "partial")
        self.assertEqual(s.dna.id, "neo_chinese")


class TestAgentDirective(unittest.TestCase):
    def test_mock_multi_tool_round_labelled(self):
        s = session()
        mock = MockProvider([ProviderReply(tool_calls=[
            {"name": "switch_style_preset",
             "args": {"preset_id": "neo_chinese"},
             "reason": "Tang roof"},
            {"name": "query_site_context", "args": {},
             "reason": "verify"}],
            usage={"input_tokens": 100, "output_tokens": 50})])
        out = run_agent_directive(s, "换唐风", mock)
        self.assertTrue(out["mock_provider"])
        self.assertEqual(out["status"], "applied")
        self.assertIsNone(out["cost"])  # no invented price
        out2 = run_agent_directive(
            s, "再查",
            MockProvider([ProviderReply(
                tool_calls=[{"name": "query_site_context",
                             "args": {}, "reason": "v"}],
                usage={"input_tokens": 1000,
                       "output_tokens": 1000})]),
            price_table={"input_per_1k": 1.0,
                         "output_per_1k": 2.0})
        self.assertEqual(out2["cost"], 3.0)

    def test_text_only_applies_nothing_and_says_so(self):
        s = session()
        out = run_agent_directive(
            s, "做个曲面屋顶",
            MockProvider([ProviderReply(text="做不到")]))
        self.assertEqual(out["status"], "text_only")
        self.assertEqual(s.state_version, 0)

    def test_context_light_and_truncation_named(self):
        s = session()
        ctx = build_agent_context(s, max_segments=2)
        self.assertIn("segments_truncated", ctx)
        self.assertNotIn("materials", json.dumps(ctx))


class TestCritiqueLoop(unittest.TestCase):
    def loop(self):
        s = session()
        marks = plan_cameras(s.plan).mark_targets
        return CritiqueLoop(session=s, mark_targets=marks), marks

    def critique(self, marks, **extra):
        target = next(iter(marks))
        data = {"dimension_scores": {"proportion": 8},
                "critique_summary": "ok",
                "visual_annotations_3d": [
                    {"target_id": target, "severity": "low",
                     "label": "check"}],
                "proposed_tool_calls": [
                    {"tool": "switch_style_preset",
                     "arguments_json": json.dumps(
                         {"preset_id": "neo_chinese"}),
                     "reason": "roof"}]}
        data.update(extra)
        return data

    def test_overall_score_rejected_no_auto_execute(self):
        loop, marks = self.loop()
        with self.assertRaises(ValueError):
            loop.submit_critique(
                self.critique(marks, overall_score=7.2,
                              pass_threshold=8.5))
        out = loop.submit_critique(self.critique(marks))
        self.assertEqual(out["status"], "pending_confirmation")
        self.assertEqual(loop.session.state_version, 0)
        done = loop.confirm_pending()
        self.assertEqual(done["status"], "applied")
        self.assertEqual(loop.session.dna.id, "neo_chinese")
        picked = loop.pick_snapshot(1)
        self.assertEqual(picked["status"], "applied")

    def test_arguments_json_decode_failure_collected(self):
        calls, errors = decode_proposed_calls(
            [{"tool": "switch_style_preset",
              "arguments_json": "{not json", "reason": "x"}])
        self.assertEqual(calls, [])
        self.assertEqual(len(errors), 1)

    def test_decode_proposed_calls_no_silent_drops(self):
        # Increment 238: normalisation dropped unknown keys,
        # read falsy args as {}, and let args+arguments_json
        # ambiguity pass silently.
        for raw in (
                [{"tool": "query_site_context", "args": {},
                  "reason": "r", "auto_execute": True}],
                [{"tool": "query_site_context", "args": False,
                  "reason": "r"}],
                [{"tool": "query_site_context", "args": {},
                  "arguments_json": "{}", "reason": "r"}],
                [{"tool": "query_site_context",
                  "name": "switch_style_preset", "args": {},
                  "reason": "r"}],
                [{"tool": "query_site_context",
                  "arguments_json": "[1]", "reason": "r"}],
                {"tool": "query_site_context"}):
            calls, errors = decode_proposed_calls(raw)
            self.assertEqual(calls, [], msg=str(raw))
            self.assertTrue(errors, msg=str(raw))
        calls, errors = decode_proposed_calls(
            [{"tool": "query_site_context", "args": {},
              "reason": "r"}])
        self.assertEqual(errors, [])
        self.assertEqual(calls[0]["name"], "query_site_context")

    def test_decode_proposed_calls_field_types_named(self):
        # Increment 241: numeric tool / null-or-numeric reason
        # passed through decode untouched.
        for raw in (
                [{"tool": 123, "args": {}, "reason": "r"}],
                [{"name": None, "args": {}, "reason": "r"}],
                [{"tool": "query_site_context", "args": {},
                  "reason": 123}],
                [{"tool": "query_site_context", "args": {},
                  "reason": None}]):
            calls, errors = decode_proposed_calls(raw)
            self.assertEqual(calls, [], msg=str(raw))
            self.assertTrue(errors, msg=str(raw))
        calls, errors = decode_proposed_calls(
            [{"name": "query_site_context", "args": {},
              "reason": "r"}])
        self.assertEqual(errors, [])
        self.assertEqual(calls[0]["name"], "query_site_context")

    def test_capture_path_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "captures"
            root.mkdir()
            (root / "a.jpg").write_bytes(b"\xff\xd8fake")
            images, errors = load_capture_images(
                ["a.jpg", "../secret.jpg", "missing.png"], str(root))
            self.assertEqual(len(images), 1)
            self.assertEqual(len(errors), 2)
            self.assertTrue(any("escapes" in e for e in errors))
            self.assertTrue(any("missing" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
