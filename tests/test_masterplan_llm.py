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
from parti.llm import LlmConfig, LlmConfigError, LlmTransportError
from parti.site import NeighborBuilding, Setbacks, SiteContext
from parti.masterplan import solve_masterplan
from parti.examples import house
from parti.masterplan_llm import (
    MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN, MasterplanParseError,
    bespoke_building_brief, build_masterplan_messages,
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
    def setUp(self):
        # Increment 137: bespoke per-building translation must
        # never reach a real provider from these tests.
        patcher = mock.patch.object(
            agent, "translate_description",
            return_value=(house(), []))
        patcher.start()
        self.addCleanup(patcher.stop)
    def test_llm_composition_built_and_recorded(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        # Increment 137: each building then goes through the
        # single-building translation for its bespoke program.
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp) as mp, \
                mock.patch.object(
                    agent, "translate_description",
                    return_value=(house(), [])) as single:
            r = ArchitectSession("mp-llm").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        self.assertEqual(mp.call_count, 1)
        self.assertEqual(single.call_count, 3)
        receipt = r.decision.masterplan_building_programs
        self.assertEqual(receipt["llm_calls_spent"], 4)
        self.assertEqual(
            [row["source"] for row in receipt["buildings"]],
            ["llm_bespoke"] * 3)
        self.assertEqual(r.decision.source, "llm_planner")
        self.assertEqual(
            r.decision.masterplan_composition["layout"],
            "courtyard_complex")
        self.assertEqual(
            [b["name"] for b in
             r.decision.masterplan_composition["buildings"]],
            ["Main Hall", "West Pavilion", "South Gatehouse"])
        # LLM capability gap named; bespoke programs landed, so
        # no template stand-in degradation remains (increment
        # 137 flips the step-1 template pin).
        self.assertTrue(any("reflecting pool" in g
                            for g in r.decision.capability_gaps))
        self.assertFalse(any("example template" in d.detail
                             for d in r.degradations))
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("LLM-planned 3 building(s)", joined)
        # Increment 136: no site_context / previous round --
        # absence named, none invented (was "not yet supplied").
        self.assertIn("no site_context supplied", joined)
        self.assertIn("carries no iteration context", joined)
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


class ContextSupplyTests(unittest.TestCase):
    """Increment 136: site strategies + iteration context join
    the masterplan prompt; disposition receipts check what was
    actually supplied instead of enumerating not_consulted."""

    def setUp(self):
        patcher = mock.patch.object(
            agent, "translate_description",
            return_value=(house(), []))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_messages_carry_contexts_and_refuse_empty(self):
        msgs = build_masterplan_messages(
            "建筑群", 48.0, 42.0, site_strategy_context="STRAT",
            iteration_context="ITER")
        system = msgs[0]["content"]
        self.assertIn("STRAT", system)
        self.assertIn("name the strategy id", system)
        self.assertIn("ITER", system)
        self.assertIn("no gene_deepening_reports", system)
        for kw in ("style_context", "site_strategy_context",
                   "iteration_context"):
            with self.assertRaises(ValueError):
                build_masterplan_messages(
                    "建筑群", 48.0, 42.0, **{kw: "  "})

    def _ctx(self):
        return SiteContext(
            48, 42, setbacks=Setbacks(south=4, north=1, east=1,
                                      west=1),
            street_edges=("south",),
            preferred_main_orientation="S", max_coverage=0.5)

    def test_site_strategies_supplied_and_disposition_checked(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        captured = {}

        def fake(prompt, w, d, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None):
            captured["site"] = site_strategy_context
            captured["iter"] = iteration_context
            return comp

        tower = NeighborBuilding("SouthTower", 5, -20, 15, -6, 30)
        with mock.patch.object(
                agent, "translate_masterplan_description", fake):
            r = ArchitectSession("mp-ctx").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0,
                site_context=self._ctx(), site_neighbors=[tower],
                entrance_edge="south", view_compass="S"))
        self.assertIn("borrow_view_s_blocked", captured["site"])
        self.assertIsNotNone(r.decision.site_strategy_prompt)
        disp = r.decision.site_strategy_disposition
        self.assertEqual(
            disp["basis"],
            "llm_capability_gaps_checked_for_strategy_id")
        self.assertEqual(disp["counts"]["not_consulted"], 0)

    def test_second_round_carries_iteration_context(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        captured = []

        def fake(prompt, w, d, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None):
            captured.append(iteration_context)
            return comp

        session = ArchitectSession("mp-iter")
        brief = DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0, site_depth_m=42.0)
        with mock.patch.object(
                agent, "translate_masterplan_description", fake):
            session.design(brief)
            r2 = session.design(brief)
        self.assertIsNone(captured[0])
        self.assertIsNotNone(captured[1])
        self.assertIsNotNone(r2.decision.iteration_context_prompt)

    def test_fallback_marks_contexts_not_consumed(self):
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmConfigError("no key")):
            r = ArchitectSession("mp-fb").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0,
                site_context=self._ctx(), entrance_edge="south"))
        self.assertEqual(
            r.decision.site_strategy_prompt["consumed_by_fallback"],
            False)
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("fixed-composition fallback did not "
                      "consume it", joined)
        disp = r.decision.site_strategy_disposition
        self.assertIn("did_not_consume", disp["basis"])


class BespokeProgramTests(unittest.TestCase):
    """Increment 137: per-building bespoke programs, named
    per-building template fallback, call accounting."""

    def test_brief_carries_role_siblings_and_template(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        text = bespoke_building_brief(
            comp, comp.buildings[0], "新中式建筑群")
        self.assertIn("Main Hall", text)
        self.assertIn("north anchor closing the axis", text)
        self.assertIn("West Pavilion", text)
        self.assertIn("'office2' example template", text)
        with self.assertRaises(ValueError):
            bespoke_building_brief(comp, comp.buildings[0], "  ")

    def test_spec_uses_bespoke_and_names_rest(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        prog = house()
        spec, degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese",
            programs={"Main Hall": prog})
        self.assertIs(spec.building_programs[0][1], prog)
        self.assertEqual(len(degs), 2)
        self.assertTrue(all("example template" in d.detail
                            for d in degs))
        with self.assertRaises(ValueError):
            composition_to_spec(
                comp, 48.0, 42.0, "neo_chinese",
                programs={"Ghost": prog})

    def test_call_bound_is_composition_plus_buildings(self):
        self.assertEqual(MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN, 9)

    def test_one_building_failure_falls_back_named(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        calls = []

        def flaky(prompt, style_context=None):
            calls.append(prompt)
            if "West Pavilion --" in prompt:
                raise LlmTransportError("fake provider down")
            return house(), []

        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(agent, "translate_description",
                                  flaky):
            r = ArchitectSession("mp-bespoke-fb").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0, site_depth_m=42.0))
        self.assertEqual(r.decision.source, "llm_planner")
        rows = {row["name"]: row for row in
                r.decision.masterplan_building_programs["buildings"]}
        self.assertEqual(rows["Main Hall"]["source"],
                         "llm_bespoke")
        self.assertEqual(rows["West Pavilion"]["source"],
                         "template_fallback_named")
        self.assertIn("fake provider down",
                      rows["West Pavilion"]["reason"])
        self.assertTrue(any(
            "West Pavilion" in d.detail
            and "example template" in d.detail
            for d in r.degradations))
        self.assertEqual(
            r.decision.masterplan_building_programs
            ["llm_calls_spent"], 4)


if __name__ == "__main__":
    unittest.main()
