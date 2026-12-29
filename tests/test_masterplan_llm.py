"""Increment 135: LLM masterplan composition contract.

The LLM reasons about layout + composition; solve_masterplan
checks/executes. Parser strictness mirrors parse_program_json:
nothing guessed, repaired or truncated. Fake transports only --
no network, no real provider, not an LLM result.
"""
import json
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.llm import LlmConfig, LlmTransportError
from parti.masterplan import solve_masterplan
from parti.masterplan_llm import (
    MasterplanParseError, build_masterplan_messages,
    composition_to_spec, parse_masterplan_json,
    translate_masterplan_description)

_GOOD = {
    "layout": "courtyard_complex",
    "rationale": "ceremonial axis, plaza framed on three sides",
    "buildings": [
        {"name": "Main Hall", "typology": "u_courtyard",
         "style_id": "neo_chinese", "program_template": "office2",
         "rationale": "north anchor closing the axis"},
        {"name": "West Pavilion", "typology": "l_wing",
         "style_id": "neo_chinese", "program_template": "house",
         "rationale": "frames the plaza west side"},
        {"name": "South Gatehouse", "typology": "bar",
         "style_id": "neo_chinese", "program_template": "cafe",
         "rationale": "threshold on the street edge"},
    ],
    "capability_gaps": [
        {"kind": "unsupported_feature",
         "source_text": "镜面水池",
         "detail": "reflecting pool not expressible; plaza kept"}],
}


class ParseTests(unittest.TestCase):
    def test_good_composition_parses(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        self.assertEqual(comp.layout, "courtyard_complex")
        self.assertEqual([b.name for b in comp.buildings],
                         ["Main Hall", "West Pavilion",
                          "South Gatehouse"])
        self.assertEqual(len(comp.capability_gaps), 1)
        self.assertEqual(comp.to_dict()["schema"],
                         "parti-masterplan-composition-v1")

    def test_unknowns_and_duplicates_collected(self):
        bad = json.loads(json.dumps(_GOOD))
        bad["layout"] = "radial_city"
        bad["extra"] = 1
        bad["buildings"][1]["name"] = "Main Hall"
        bad["buildings"][1]["typology"] = "castle"
        bad["buildings"][1]["style_id"] = "baroque"
        bad["buildings"][1]["program_template"] = "museum"
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(json.dumps(bad))
        joined = "; ".join(ctx.exception.errors)
        for needle in ("radial_city", "unknown field 'extra'",
                       "duplicate building name", "castle",
                       "baroque", "museum"):
            self.assertIn(needle, joined)

    def test_building_count_bound_not_truncated(self):
        bad = json.loads(json.dumps(_GOOD))
        bad["buildings"] = bad["buildings"] + [
            dict(bad["buildings"][0], name=f"Extra {i}")
            for i in range(2)]
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(json.dumps(bad))
        self.assertIn("places 2-4 building(s), got 5",
                      "; ".join(ctx.exception.errors))
        single = json.loads(json.dumps(_GOOD))
        single["layout"] = "single_plot"
        with self.assertRaises(MasterplanParseError):
            parse_masterplan_json(json.dumps(single))

    def test_fences_and_empty_rejected(self):
        with self.assertRaises(MasterplanParseError):
            parse_masterplan_json("```json\n{}\n```")
        with self.assertRaises(MasterplanParseError):
            parse_masterplan_json("  ")


class TranslateAndSpecTests(unittest.TestCase):
    def test_translate_uses_transport_and_prompt_vocabulary(self):
        seen = {}

        def fake_transport(cfg, payload):
            seen["payload"] = payload
            return {"choices": [{"message": {
                "content": json.dumps(_GOOD)}}]}

        cfg = LlmConfig(base_url="https://fake.invalid",
                        model="fake", api_key="fake-not-a-key")
        comp = translate_masterplan_description(
            "新中式建筑群", 48.0, 42.0, config=cfg,
            transport=fake_transport, style_context="GENES")
        self.assertEqual(comp.layout, "courtyard_complex")
        system = seen["payload"]["messages"][0]["content"]
        self.assertIn("courtyard_complex (2-4)", system)
        self.assertIn("GENES", system)
        self.assertIn("48m wide", seen["payload"]["messages"][1]
                      ["content"])

    def test_translate_bad_response_named(self):
        cfg = LlmConfig(base_url="https://fake.invalid",
                        model="fake", api_key="fake-not-a-key")
        with self.assertRaises(LlmTransportError):
            translate_masterplan_description(
                "建筑群", 48.0, 42.0, config=cfg,
                transport=lambda c, p: {"nope": 1})

    def test_composition_to_spec_names_templates_and_solves(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        spec, degs = composition_to_spec(comp, 48.0, 42.0,
                                         "neo_chinese")
        self.assertEqual([e[0] for e in spec.building_programs],
                         ["Main Hall", "West Pavilion",
                          "South Gatehouse"])
        self.assertEqual(len(degs), 3)
        self.assertTrue(all("example template" in d.detail
                            for d in degs))
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(result.metrics.building_count, 3)

    def test_messages_carry_site_and_brief(self):
        msgs = build_masterplan_messages("山地聚落", 60.0, 50.0)
        self.assertIn("山地聚落", msgs[1]["content"])
        self.assertIn("hillside_cluster (1-8)",
                      msgs[0]["content"])


class ArchitectWiringTests(unittest.TestCase):
    def test_llm_composition_built_and_recorded(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp) as mp:
            r = ArchitectSession("mp-llm").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        self.assertEqual(mp.call_count, 1)
        self.assertEqual(r.decision.source, "llm_planner")
        self.assertEqual(
            r.decision.masterplan_composition["layout"],
            "courtyard_complex")
        self.assertEqual(
            [b["name"] for b in
             r.decision.masterplan_composition["buildings"]],
            ["Main Hall", "West Pavilion", "South Gatehouse"])
        # LLM capability gap and template boundary both named.
        self.assertTrue(any("reflecting pool" in g
                            for g in r.decision.capability_gaps))
        self.assertTrue(any("example template" in d.detail
                            for d in r.degradations))
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("LLM-planned 3 building(s)", joined)
        self.assertIn("site strategies and iteration context "
                      "not yet supplied", joined)
        self.assertEqual(
            r.decision.gene_deepening_self_report["basis"],
            "masterplan_llm_consulted_no_gene_report_channel_yet")

    def test_layout_override_named(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp):
            r = ArchitectSession("mp-layout").design(DesignBrief(
                prompt="建筑群", use_llm=True,
                masterplan_layout="street_block",
                site_width_m=48.0, site_depth_m=42.0))
        self.assertEqual(r.decision.masterplan_layout,
                         "courtyard_complex")
        self.assertTrue(any("LLM composition chose" in a
                            for a in r.decision.assumptions))


if __name__ == "__main__":
    unittest.main()
