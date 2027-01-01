"""LLM translation layer tests. Fake transport only -- never the network."""
import io
import json
import os
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import parti.__main__ as cli
from parti.ir import RoomUse, Source
from parti.llm import (PROGRAM_JSON_SCHEMA, SYSTEM_PROMPT, CapabilityGap,
                       GapKind, LlmConfig, LlmConfigError, LlmTransportError,
                       ProgramParseError, parse_program_json,
                       to_building_plan, translate_description)

VALID = {
    "building_type": "house",
    "site": {"width_m": 12, "depth_m": 10, "entrance_edge": "south",
             "max_floors": 1, "floor_height_m": 3.0},
    "corridor_width_m": 1.2,
    "rooms": [
        {"id": "living", "use": "living", "target_area_m2": 28,
         "min_width_m": 3.6, "needs_daylight": True,
         "adjacent_to": ["kitchen"]},
        {"id": "kitchen", "use": "kitchen", "target_area_m2": 12,
         "adjacent_to": ["living"]},
        {"id": "bath", "use": "bathroom", "target_area_m2": 6,
         "min_width_m": 1.5, "needs_daylight": False},
    ],
    "capability_gaps": [
        {"kind": "unsupported_feature", "source_text": "弧形落地窗",
         "detail": "IR 没有弧形墙/窗,已按普通采光处理"},
        {"kind": "missing_info", "source_text": "小房子",
         "detail": "未给用地尺寸,假设 12x10 m"},
    ],
}

CONFIG = LlmConfig(base_url="https://example.invalid/v1",
                   model="test-model", api_key="sk-test-only")


def completion(text):
    return {"choices": [{"message": {"content": text}}]}


class ParseTests(unittest.TestCase):
    def test_valid_program_and_gaps(self):
        program, gaps = parse_program_json(json.dumps(VALID))
        self.assertEqual(program.building_type, "house")
        self.assertEqual([r.id for r in program.rooms],
                         ["living", "kitchen", "bath"])
        self.assertEqual(program.rooms[0].use, RoomUse.LIVING)
        self.assertEqual(program.rooms[0].source, Source.LLM)
        self.assertEqual(program.rooms[1].min_width_m, 2.4)  # IR default
        self.assertEqual(program.validate(), [])
        self.assertEqual(len(gaps), 2)
        self.assertIsInstance(gaps[0], CapabilityGap)
        self.assertEqual(gaps[0].kind, GapKind.UNSUPPORTED_FEATURE)
        self.assertEqual(gaps[0].source_text, "弧形落地窗")
        self.assertEqual(gaps[1].kind, GapKind.MISSING_INFO)

    def test_gaps_land_on_building_plan(self):
        program, gaps = parse_program_json(json.dumps(VALID))
        plan = to_building_plan(program, gaps)
        self.assertEqual(plan.capability_gaps, gaps)
        self.assertEqual(plan.capability_gaps[0].to_dict()["kind"],
                         "unsupported_feature")

    def test_no_gaps_field_means_empty_list(self):
        data = {k: v for k, v in VALID.items() if k != "capability_gaps"}
        _, gaps = parse_program_json(json.dumps(data))
        self.assertEqual(gaps, [])

    def test_present_null_optional_channels_named_not_omission(self):
        # Increment 243: stair_core/capability_gaps/
        # gene_deepening_reports/parti_decision present as null
        # used to read exactly like omission (empty gaps, no
        # core, decision withheld with no named reason).
        for key in ("stair_core", "capability_gaps",
                    "gene_deepening_reports"):
            data = json.loads(json.dumps(VALID))
            data[key] = None
            with self.assertRaises(ProgramParseError) as ctx:
                parse_program_json(json.dumps(data))
            self.assertIn(f"{key}:", "; ".join(ctx.exception.errors))
            self.assertIn("null is not omission",
                          "; ".join(ctx.exception.errors))
        # parti_decision null: program stands, decision withheld
        # with the reason named (increment 170 channel).
        data = json.loads(json.dumps(VALID))
        data["parti_decision"] = None
        result = parse_program_json(json.dumps(data))
        self.assertIsNone(result.parti_decision)
        self.assertEqual(len(result.parti_decision_errors), 1)
        self.assertIn("null is not omission",
                      result.parti_decision_errors[0])
        # Absence still means omission, unchanged.
        data = {k: v for k, v in VALID.items()
                if k != "capability_gaps"}
        result = parse_program_json(json.dumps(data))
        self.assertEqual(result.capability_gaps, [])
        self.assertEqual(result.parti_decision_errors, ())

    def test_invalid_json_and_fences_rejected(self):
        for text in ("not json", "```json\n{}\n```", "", "[1,2]"):
            with self.assertRaises(ProgramParseError, msg=text):
                parse_program_json(text)

    def test_unknown_field_rejected_not_kept(self):
        data = json.loads(json.dumps(VALID))
        data["style"] = "modern"
        data["rooms"][0]["window_count"] = 3
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        joined = " ".join(ctx.exception.errors)
        self.assertIn("unknown field 'style'", joined)
        self.assertIn("unknown field 'window_count'", joined)

    def test_unknown_use_and_building_type_rejected(self):
        data = json.loads(json.dumps(VALID))
        data["building_type"] = "museum"
        data["rooms"][0]["use"] = "sauna"
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        joined = " ".join(ctx.exception.errors)
        self.assertIn("museum", joined)
        self.assertIn("unknown use 'sauna'", joined)

    def test_errors_are_collected_not_first_only(self):
        data = json.loads(json.dumps(VALID))
        data["rooms"][1]["id"] = "living"            # duplicate id
        data["rooms"][1]["adjacent_to"] = ["ghost"]  # dangling reference
        data["rooms"][2]["target_area_m2"] = 0       # non-positive area
        data["rooms"][2]["needs_daylight"] = "yes"   # wrong type
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        self.assertGreaterEqual(len(ctx.exception.errors), 4)
        joined = " ".join(ctx.exception.errors)
        for needle in ("duplicate room id", "ghost", "target_area_m2",
                       "needs_daylight"):
            self.assertIn(needle, joined)

    def test_self_adjacency_and_bool_area_rejected(self):
        data = json.loads(json.dumps(VALID))
        data["rooms"][0]["adjacent_to"] = ["living"]
        data["rooms"][1]["target_area_m2"] = True
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        joined = " ".join(ctx.exception.errors)
        self.assertIn("itself", joined)
        self.assertIn("finite number", joined)

    def test_duplicate_keys_and_nan_rejected(self):
        with self.assertRaises(ProgramParseError):
            parse_program_json('{"building_type": "house",'
                               ' "building_type": "cafe"}')
        data = json.dumps(VALID).replace('"target_area_m2": 28',
                                         '"target_area_m2": NaN')
        with self.assertRaises(ProgramParseError):
            parse_program_json(data)

    def test_bad_gap_entries_rejected(self):
        data = json.loads(json.dumps(VALID))
        data["capability_gaps"] = [
            {"kind": "whatever", "source_text": "x", "detail": "y"},
            {"kind": "ambiguous", "source_text": "", "detail": "y"},
            {"kind": "ambiguous", "source_text": "x"},
        ]
        with self.assertRaises(ProgramParseError) as ctx:
            parse_program_json(json.dumps(data))
        self.assertGreaterEqual(len(ctx.exception.errors), 3)

    def test_schema_enums_match_ir(self):
        # Guards against schema/IR drift: the prompt contract and the
        # parser must name exactly the same vocabularies.
        room_schema = (PROGRAM_JSON_SCHEMA["properties"]["rooms"]
                       ["items"]["properties"])
        self.assertEqual(room_schema["use"]["enum"],
                         [u.value for u in RoomUse])
        gap_schema = (PROGRAM_JSON_SCHEMA["properties"]["capability_gaps"]
                      ["items"]["properties"])
        self.assertEqual(gap_schema["kind"]["enum"],
                         [k.value for k in GapKind])
        self.assertIn("capability_gaps", SYSTEM_PROMPT)
        self.assertIn(json.dumps(PROGRAM_JSON_SCHEMA, indent=2),
                      SYSTEM_PROMPT)


class ConfigTests(unittest.TestCase):
    def test_missing_everything_names_what_is_missing(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(LlmConfigError) as ctx:
                LlmConfig.from_env()
        message = str(ctx.exception)
        for needle in ("PARTI_LLM_BASE_URL", "PARTI_LLM_MODEL",
                       "PARTI_LLM_API_KEY", "no fallback"):
            self.assertIn(needle, message)

    def test_from_env_and_url_joining(self):
        env = {"PARTI_LLM_BASE_URL": "https://api.example.com/v1/",
               "PARTI_LLM_MODEL": "m", "PARTI_LLM_API_KEY": "k"}
        cfg = LlmConfig.from_env(env)
        self.assertEqual(cfg.chat_completions_url,
                         "https://api.example.com/v1/chat/completions")
        cfg2 = LlmConfig(base_url="https://x.example/chat/completions",
                         model="m", api_key="k")
        self.assertEqual(cfg2.chat_completions_url,
                         "https://x.example/chat/completions")

    def test_bad_base_url_rejected(self):
        for url in ("ftp://x.example", "https://user:pw@x.example",
                    "https://x.example/v1?key=abc"):
            with self.assertRaises(LlmConfigError, msg=url):
                LlmConfig(base_url=url, model="m", api_key="k")

    def test_key_not_in_repr(self):
        self.assertNotIn("sk-test-only", repr(CONFIG))


class TranslateTests(unittest.TestCase):
    def test_fake_transport_round_trip(self):
        seen = {}

        def fake_transport(config, payload):
            seen["config"] = config
            seen["payload"] = payload
            return completion(json.dumps(VALID))

        program, gaps = translate_description("带弧形落地窗的小房子",
                                              config=CONFIG,
                                              transport=fake_transport)
        self.assertEqual(program.building_type, "house")
        self.assertEqual(len(gaps), 2)
        self.assertIs(seen["config"], CONFIG)
        self.assertEqual(seen["payload"]["model"], "test-model")
        messages = seen["payload"]["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("capability_gaps", messages[0]["content"])
        self.assertEqual(messages[1]["content"], "带弧形落地窗的小房子")
        # The key travels in the Authorization header only, never payload.
        self.assertNotIn("sk-test-only", json.dumps(seen["payload"]))

    def test_no_key_never_calls_transport(self):
        def forbidden(config, payload):
            raise AssertionError("transport must not be called without key")

        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(LlmConfigError):
                translate_description("a house", transport=forbidden)

    def test_empty_description_rejected(self):
        with self.assertRaises(ValueError):
            translate_description("  ", config=CONFIG,
                                  transport=lambda c, p: completion("{}"))

    def test_bad_response_shape_speaks(self):
        for response in ({}, {"choices": []},
                         {"choices": [{"message": {"content": 42}}]}):
            with self.assertRaises(LlmTransportError, msg=repr(response)):
                translate_description("a house", config=CONFIG,
                                      transport=lambda c, p, r=response: r)

    def test_model_contract_break_speaks(self):
        with self.assertRaises(ProgramParseError):
            translate_description(
                "a house", config=CONFIG,
                transport=lambda c, p: completion("sure! here is a house"))


class HttpTransportTests(unittest.TestCase):
    """The real urllib transport, with urlopen mocked out."""

    def test_http_error_speaks_with_status(self):
        error = urllib.error.HTTPError(
            CONFIG.chat_completions_url, 401, "Unauthorized", None,
            io.BytesIO(b'{"error": "bad key sk-test-only"}'))
        with mock.patch("parti.llm.urllib.request.urlopen",
                        side_effect=error):
            with self.assertRaises(LlmTransportError) as ctx:
                translate_description("a house", config=CONFIG)
        self.assertIn("HTTP 401", str(ctx.exception))
        self.assertNotIn("sk-test-only", str(ctx.exception))  # redacted

    def test_unreachable_endpoint_speaks(self):
        with mock.patch("parti.llm.urllib.request.urlopen",
                        side_effect=urllib.error.URLError("no route")):
            with self.assertRaises(LlmTransportError) as ctx:
                translate_description("a house", config=CONFIG)
        self.assertIn("could not reach", str(ctx.exception))

    def test_request_shape_and_key_destination(self):
        captured = {}

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return json.dumps(completion(json.dumps(VALID))).encode()

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["auth"] = request.get_header("Authorization")
            captured["body"] = request.data.decode()
            captured["timeout"] = timeout
            return FakeResponse()

        with mock.patch("parti.llm.urllib.request.urlopen", fake_urlopen):
            program, _ = translate_description("a house", config=CONFIG)
        self.assertEqual(program.building_type, "house")
        self.assertEqual(captured["url"],
                         "https://example.invalid/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer sk-test-only")
        self.assertNotIn("sk-test-only", captured["body"])


class CliDescribeTests(unittest.TestCase):
    def test_describe_prints_gaps_then_plan(self):
        program, gaps = parse_program_json(json.dumps(VALID))
        out = io.StringIO()
        with mock.patch.object(cli, "translate_description",
                               return_value=(program, gaps)), \
                redirect_stdout(out):
            cli.main(["--describe", "带弧形落地窗的小房子"])
        text = out.getvalue()
        self.assertIn("capability gaps", text)
        self.assertIn("unsupported_feature", text)
        self.assertIn("弧形落地窗", text)
        self.assertIn("score:", text)

    def test_describe_without_key_exits_loudly(self):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), \
                redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--describe", "a house"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("PARTI_LLM_API_KEY", err.getvalue())


if __name__ == "__main__":
    unittest.main()
