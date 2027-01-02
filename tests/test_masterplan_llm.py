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
from parti.llm import (GeneDeepeningReport, LlmConfig,
                       LlmConfigError, LlmTransportError,
                       PartiDecisionChoice, ProgramTranslation)
from parti.site import NeighborBuilding, Setbacks, SiteContext
from parti.masterplan import solve_masterplan
from parti.ir import Site
from parti.typology import (TYPOLOGIES, TYPOLOGY_CATALOGUE,
                            generate_typology_massing,
                            typology_catalogue)
from parti.examples import house
from parti.masterplan_llm import (
    MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN, MasterplanParseError,
    bespoke_building_brief, build_masterplan_messages,
    composition_to_spec, declared_vs_actual_receipt,
    masterplan_style_catalogue,
    parse_masterplan_json,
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

    def test_present_null_channels_named_not_omission(self):
        # Increment 243: shared gaps/reports channels present
        # as null used to read as omission; buildings null was
        # misreported as a missing field.
        for key in ("capability_gaps", "gene_deepening_reports",
                    "buildings"):
            bad = json.loads(json.dumps(_GOOD))
            bad[key] = None
            with self.assertRaises(MasterplanParseError) as ctx:
                parse_masterplan_json(json.dumps(bad))
            joined = "; ".join(ctx.exception.errors)
            self.assertIn(key, joined)
            self.assertIn("null is not omission", joined)
            self.assertNotIn("missing required field", joined)
        # Absence still means omission, unchanged.
        data = {k: v for k, v in _GOOD.items()
                if k != "capability_gaps"}
        comp = parse_masterplan_json(json.dumps(data))
        self.assertEqual(comp.capability_gaps, ())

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
        # Increment 139 flips the no-channel basis pin: the
        # composition now carries gene_deepening_reports.
        self.assertEqual(
            r.decision.gene_deepening_self_report["basis"],
            "masterplan_llm_gene_deepening_reports_checked_"
            "against_supplied_partial_genes")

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
        # Increment 139 flips the no-field pin: iteration
        # context now points at the composition channel.
        self.assertIn("gene_deepening_reports", system)
        self.assertIn("building:[<name>]", system)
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
                 iteration_context=None, layout_prior=None):
            captured["layout_prior"] = layout_prior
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
        # Increment 261: rule-resolved layout prior supplied
        # to the composition call as a check.
        self.assertEqual(captured["layout_prior"],
                         "courtyard_complex")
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
                 iteration_context=None, layout_prior=None):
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


class CompositionSelfReportTests(unittest.TestCase):
    """Increment 139: composition gene self-report channel."""

    def setUp(self):
        patcher = mock.patch.object(
            agent, "translate_description",
            return_value=(house(), []))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _comp(self, reports):
        data = json.loads(json.dumps(_GOOD))
        data["gene_deepening_reports"] = reports
        return parse_masterplan_json(json.dumps(data))

    def _design(self, comp):
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp):
            return ArchitectSession("mp-sr").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))

    def test_parse_strict_shape_and_duplicates(self):
        comp = self._comp([{
            "gene_id": "roof_hierarchy", "deepening": "d",
            "program_evidence":
                "layout=courtyard_complex building:[Main Hall]"}])
        self.assertEqual(
            comp.to_dict()["gene_deepening_reports"][0]["gene_id"],
            "roof_hierarchy")
        with self.assertRaises(MasterplanParseError):
            self._comp([{"gene_id": "roof_hierarchy",
                         "deepening": "d"}])
        with self.assertRaises(MasterplanParseError) as ctx:
            self._comp([
                {"gene_id": "roof_hierarchy", "deepening": "d",
                 "program_evidence": "layout=courtyard_complex"},
                {"gene_id": "roof_hierarchy", "deepening": "d2",
                 "program_evidence": "layout=courtyard_complex"}])
        self.assertIn("duplicate report",
                      "; ".join(ctx.exception.errors))

    def test_credited_against_supplied_and_composition(self):
        r = self._design(self._comp([{
            "gene_id": "roof_hierarchy",
            "deepening": "main hall roof carries the hierarchy",
            "program_evidence":
                "layout=courtyard_complex "
                "building:[Main Hall] building:[South Gatehouse]"}]))
        sr = r.decision.gene_deepening_self_report
        self.assertEqual(sr["counts"]["self_reported"], 1)
        self.assertEqual(
            sr["evidence_composition_check_counts"]["verified"], 1)
        self.assertEqual(sr["composition_layout"],
                         "courtyard_complex")
        # Seven program faces stay program_unavailable, named
        # as not applicable to composition evidence.
        self.assertEqual(
            sr["evidence_room_check_counts"]
            ["program_unavailable"], 1)
        self.assertIn("composition evidence",
                      "\n".join(r.decision.assumptions))

    def test_gap_and_unknown_building_named_not_credited(self):
        r = self._design(self._comp([
            {"gene_id": "painting_caisson", "deepening": "d",
             "program_evidence":
                 "layout=courtyard_complex building:[Main Hall]"},
            {"gene_id": "roof_hierarchy", "deepening": "d",
             "program_evidence": "building:[Ghost Tower]"}]))
        sr = r.decision.gene_deepening_self_report
        rows = {row["gene_id"]: row for row in sr["reports"]}
        self.assertEqual(rows["painting_caisson"]["status"],
                         "invalid_not_partial")
        self.assertEqual(rows["roof_hierarchy"]["status"],
                         "self_reported")
        self.assertEqual(
            rows["roof_hierarchy"]
            ["evidence_composition_check"]["status"],
            "unknown_building_cited")
        self.assertTrue(any(
            "painting_caisson" in d.detail
            and "not credited" in d.detail
            for d in r.degradations))
        self.assertTrue(any(
            "composition evidence check unknown_building_cited"
            in d.detail for d in r.degradations))

    def test_prompt_carries_channel_rules(self):
        system = build_masterplan_messages(
            "建筑群", 48.0, 42.0)[0]["content"]
        self.assertIn("gene_deepening_reports is a", system)
        self.assertIn("layout=<layout>", system)
        self.assertIn("never report a gap", system)


class StyleCatalogueTests(unittest.TestCase):
    """Increment 177: the composition call chooses a style per
    building; its catalogue now carries the compact gene index
    (176 did the single-building decision), index only, and an
    indexed gene never counts as supplied for self-reports."""

    def setUp(self):
        patcher = mock.patch.object(
            agent, "translate_description",
            return_value=(house(), []))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_prompt_catalogue_carries_index_not_bare_ids(self):
        system = build_masterplan_messages(
            "建筑群", 48.0, 42.0)[0]["content"]
        self.assertIn("compact culture-gene", system)
        self.assertIn("- neo_chinese:", system)
        self.assertIn("- plain: no gene set yet", system)
        self.assertIn("/gap]", system)
        self.assertIn("not supplied knowledge for", system)
        # The bare id list is gone.
        self.assertNotIn("Style ids:", system)

    def test_catalogue_receipt_shape(self):
        text, receipt = masterplan_style_catalogue()
        self.assertEqual(receipt["basis"],
                         "compact_gene_index_only_not_full_brief")
        self.assertEqual(len(receipt["styles_indexed"]), 12)
        self.assertEqual(receipt["styles_without_gene_set"],
                         ["plain"])
        self.assertEqual(receipt["chars"], len(text))
        self.assertTrue(receipt["supplied_to_llm_prompt"])

    def test_receipt_on_decision_and_fallback_not_consumed(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp):
            r = ArchitectSession("mp-cat").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        cat = r.decision.masterplan_style_catalogue
        self.assertIsNotNone(cat)
        self.assertNotIn("consumed_by_fallback", cat)
        self.assertIn("style catalogue: compact culture-gene",
                      "\n".join(r.decision.assumptions))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmTransportError("connection dropped")):
            r2 = ArchitectSession("mp-cat-fb").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        cat2 = r2.decision.masterplan_style_catalogue
        self.assertIs(cat2["consumed_by_fallback"], False)
        self.assertIn("did not consume it",
                      "\n".join(r2.decision.assumptions))
        # Fixed composition ran, named -- catalogue not credited.
        self.assertIsNone(r2.decision.masterplan_composition)


class TypologyCatalogueTests(unittest.TestCase):
    """Increment 178: per-building typology choice carried bare
    ids only; the catalogue (spatial idea, volumes, open space,
    engine limits) is one source shared with the single-building
    decision, pinned against solver behaviour so it cannot drift
    into claims the solver does not build."""

    def setUp(self):
        patcher = mock.patch.object(
            agent, "translate_description",
            return_value=(house(), []))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_catalogue_covers_every_typology(self):
        self.assertEqual(set(TYPOLOGY_CATALOGUE), set(TYPOLOGIES))
        text, receipt = typology_catalogue()
        for tid in TYPOLOGIES:
            self.assertIn(f"- {tid}:", text)
        self.assertEqual(receipt["typologies"], list(TYPOLOGIES))
        self.assertEqual(receipt["chars"], len(text))

    def test_catalogue_limits_match_solver_behaviour(self):
        # podium_tower / stepped_terrace claim >= 2 storeys: a
        # 1-storey site must actually name that degradation.
        for tid in ("podium_tower", "stepped_terrace"):
            self.assertIn(">= 2 storeys",
                          TYPOLOGY_CATALOGUE[tid]["engine_limits"])
            _v, _c, _fp, degs = generate_typology_massing(
                Site(30.0, 24.0, max_floors=1), tid)
            self.assertTrue(any(
                "needs >= 2 storeys" in d.detail for d in degs),
                tid)
        # o_courtyard claims a real footprint hole.
        _v, courts, fp, _d = generate_typology_massing(
            Site(36.0, 30.0, max_floors=2), "o_courtyard")
        self.assertEqual(len(fp.holes_m), 1)
        self.assertEqual(courts[0].kind, "interior_courtyard")

    def test_prompt_and_receipt_and_fallback(self):
        system = build_masterplan_messages(
            "建筑群", 48.0, 42.0)[0]["content"]
        self.assertIn("- u_courtyard: three wings embracing",
                      system)
        self.assertNotIn("Typologies: bar,", system)
        comp = parse_masterplan_json(json.dumps(_GOOD))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp):
            r = ArchitectSession("mp-typo-cat").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        cat = r.decision.masterplan_typology_catalogue
        self.assertIsNotNone(cat)
        self.assertNotIn("consumed_by_fallback", cat)
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmTransportError("connection dropped")):
            r2 = ArchitectSession("mp-typo-cat-fb").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0, site_depth_m=42.0))
        cat2 = r2.decision.masterplan_typology_catalogue
        self.assertIs(cat2["consumed_by_fallback"], False)
        self.assertIn("typology catalogue: supplied to the "
                      "attempted LLM masterplan call only",
                      "\n".join(r2.decision.assumptions))


class BespokePartiDecisionDispositionTests(unittest.TestCase):
    """Increment 179: a bespoke parti_decision that disagrees
    with the composition (or is malformed) surfaces in
    assumptions by building name; agreement/omission counted in
    the receipt only. Composition decision always kept."""

    def _run(self, translations):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        seq = iter(translations)
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(
                    agent, "translate_description",
                    side_effect=lambda *a, **k: next(seq)):
            return ArchitectSession("mp-disp").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))

    def test_disagree_malformed_agree_named_and_counted(self):
        # Main Hall: agrees (neo_chinese/u_courtyard).
        # West Pavilion: disagrees on style only.
        # South Gatehouse: malformed decision, program kept.
        r = self._run([
            ProgramTranslation(
                house(), [],
                parti_decision=PartiDecisionChoice(
                    "neo_chinese", "u_courtyard", "axis holds")),
            ProgramTranslation(
                house(), [],
                parti_decision=PartiDecisionChoice(
                    "nordic_timber", "l_wing",
                    "timber suits the west light")),
            ProgramTranslation(
                house(), [],
                parti_decision_errors=(
                    "parti_decision.style_id: missing",)),
        ])
        receipt = r.decision.masterplan_building_programs
        rows = {row["name"]: row for row in receipt["buildings"]}
        self.assertEqual(
            rows["Main Hall"]["parti_decision_disposition"]
            ["status"],
            "agrees_with_composition_not_applied")
        west = rows["West Pavilion"]["parti_decision_disposition"]
        self.assertEqual(
            west["status"],
            "disagrees_with_composition_not_applied")
        self.assertEqual(west["differing_fields"], [{
            "field": "style_id",
            "composition_value": "neo_chinese",
            "bespoke_value": "nordic_timber"}])
        self.assertEqual(
            rows["South Gatehouse"]
            ["parti_decision_disposition"]["status"],
            "malformed_named_not_applied")
        self.assertEqual(
            receipt["parti_decision_disposition_counts"], {
                "agrees_with_composition_not_applied": 1,
                "disagrees_with_composition_not_applied": 1,
                "malformed_named_not_applied": 1})
        joined = "\n".join(r.decision.assumptions)
        # Disagreement named with both values + rationale;
        # malformed named with its error; agreement one summary
        # line, no per-building noise.
        self.assertIn("West Pavilion argued for "
                      "style_id='nordic_timber' over composition "
                      "'neo_chinese'", joined)
        self.assertIn("timber suits the west light", joined)
        self.assertIn("South Gatehouse returned a malformed "
                      "parti_decision", joined)
        self.assertIn("parti_decision.style_id: missing", joined)
        self.assertIn("1 building(s) returned a parti_decision "
                      "agreeing", joined)
        self.assertNotIn("Main Hall argued", joined)
        # Composition kept: scene style/typology per building
        # unchanged in the composition record.
        comp_rows = {b["name"]: b for b in
                     r.decision.masterplan_composition["buildings"]}
        self.assertEqual(comp_rows["West Pavilion"]["style_id"],
                         "neo_chinese")

    def test_omission_counted_not_flagged(self):
        r = self._run([(house(), [])] * 3)
        receipt = r.decision.masterplan_building_programs
        self.assertEqual(
            receipt["parti_decision_disposition_counts"],
            {"not_returned": 3})
        joined = "\n".join(r.decision.assumptions)
        self.assertNotIn("bespoke parti_decision", joined)


class BespokeGeneReportDispositionTests(unittest.TestCase):
    """Increment 180: bespoke gene self-reports were counted
    only -- claim text and validity dropped. Now classified per
    building against the supplied partial set, verbatim in the
    row, invalid named in assumptions, still uncredited."""

    def _run(self, translations):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        seq = iter(translations)
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(
                    agent, "translate_description",
                    side_effect=lambda *a, **k: next(seq)):
            return ArchitectSession("mp-gene-disp").design(
                DesignBrief(
                    prompt="新中式建筑群", use_llm=True,
                    site_width_m=48.0, site_depth_m=42.0))

    def test_supplied_gap_and_not_supplied_named(self):
        # neo_chinese supplied partial subset for this brief
        # includes roof_hierarchy; painting_caisson is gap;
        # axis_courtyard is partial but not in the subset.
        r = self._run([
            ProgramTranslation(house(), [], gene_deepening_reports=(
                GeneDeepeningReport(
                    "roof_hierarchy", "stepped roof tiers",
                    "room:living carries the main tier"),)),
            ProgramTranslation(house(), [], gene_deepening_reports=(
                GeneDeepeningReport(
                    "painting_caisson", "painted ceiling",
                    "room:living"),)),
            ProgramTranslation(house(), [], gene_deepening_reports=(
                GeneDeepeningReport(
                    "axis_courtyard", "axial court",
                    "room:entry"),)),
        ])
        receipt = r.decision.masterplan_building_programs
        rows = {row["name"]: row for row in receipt["buildings"]}
        main = rows["Main Hall"]["gene_report_disposition"]
        self.assertIn("roof_hierarchy",
                      main["supplied_partial_ids"])
        self.assertEqual(main["reports"][0]["status"],
                         "supplied_partial_uncredited")
        self.assertEqual(main["reports"][0]["deepening"],
                         "stepped roof tiers")
        self.assertIn(
            "evidence_room_check",
            main["reports"][0]["evidence_check_statuses"])
        self.assertEqual(
            rows["West Pavilion"]["gene_report_disposition"]
            ["reports"][0]["status"], "invalid_not_partial")
        self.assertEqual(
            rows["South Gatehouse"]["gene_report_disposition"]
            ["reports"][0]["status"], "invalid_not_supplied")
        self.assertEqual(
            receipt["gene_report_disposition_counts"], {
                "supplied_partial_uncredited": 1,
                "invalid_not_partial": 1,
                "invalid_not_supplied": 1})
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("West Pavilion reported gene "
                      "'painting_caisson'", joined)
        self.assertIn("South Gatehouse reported gene "
                      "'axis_courtyard'", joined)
        self.assertIn("1 report(s) named a partial gene "
                      "supplied", joined)
        # Count field retained for tally-only readers.
        self.assertEqual(
            rows["Main Hall"]
            ["gene_deepening_reports_uncredited"], 1)

    def test_duplicate_reports_malformed_named_not_crash(self):
        dup = GeneDeepeningReport(
            "roof_hierarchy", "tiers", "room:living")
        r = self._run([
            ProgramTranslation(
                house(), [], gene_deepening_reports=(dup, dup)),
            (house(), []), (house(), []),
        ])
        receipt = r.decision.masterplan_building_programs
        rows = {row["name"]: row for row in receipt["buildings"]}
        main = rows["Main Hall"]["gene_report_disposition"]
        self.assertIn("duplicate", main["error"])
        self.assertEqual(main["reports"], [])
        self.assertEqual(
            receipt["gene_report_disposition_counts"],
            {"malformed_named_uncredited": 1})
        joined = "\n".join(r.decision.assumptions)
        self.assertIn("Main Hall returned malformed "
                      "gene_deepening_reports", joined)
        # Bespoke program kept despite the malformed channel.
        self.assertEqual(rows["Main Hall"]["source"],
                         "llm_bespoke")


class DensityChannelTests(unittest.TestCase):
    """Increment 227: composition density intent.

    MasterplanSpec always honoured min_building_spacing_m /
    max_coverage_ratio, but the composition contract had no
    field for either, so LLM-planned complexes silently ran
    the 4.0m / 0.55 defaults. Declared values must reach the
    solver, omission must record not-declared, and invalid
    values are collected contract errors, never coerced.
    """

    def _street(self, **extra):
        data = {
            "layout": "street_block",
            "rationale": "dense street wall",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "cafe",
                 "rationale": "frontage"}
                for name in ("A", "B")],
        }
        data.update(extra)
        return data

    def test_declared_density_parses_and_reaches_spec(self):
        comp = parse_masterplan_json(json.dumps(self._street(
            min_building_spacing_m=10, max_coverage_ratio=0.3)))
        self.assertEqual(comp.min_building_spacing_m, 10.0)
        self.assertEqual(comp.max_coverage_ratio, 0.3)
        self.assertEqual(
            comp.to_dict()["min_building_spacing_m"], 10.0)
        spec, _degs = composition_to_spec(
            comp, 60.0, 42.0, "neo_chinese")
        self.assertEqual(spec.min_building_spacing_m, 10.0)
        self.assertEqual(spec.max_coverage_ratio, 0.3)

    def test_omitted_density_is_not_declared_defaults_apply(self):
        comp = parse_masterplan_json(
            json.dumps(self._street()))
        self.assertIsNone(comp.min_building_spacing_m)
        self.assertIsNone(comp.max_coverage_ratio)
        self.assertIsNone(
            comp.to_dict()["max_coverage_ratio"])
        spec, _degs = composition_to_spec(
            comp, 60.0, 42.0, "neo_chinese")
        self.assertEqual(spec.min_building_spacing_m, 4.0)
        self.assertEqual(spec.max_coverage_ratio, 0.55)

    def test_invalid_density_collected_not_coerced(self):
        bad = self._street(min_building_spacing_m=True,
                           max_coverage_ratio=1.5)
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(json.dumps(bad))
        joined = "; ".join(ctx.exception.errors)
        self.assertIn("$.min_building_spacing_m", joined)
        self.assertIn("$.max_coverage_ratio", joined)
        for extra in ({"min_building_spacing_m": -1},
                      {"min_building_spacing_m": "wide"},
                      {"max_coverage_ratio": 0}):
            with self.assertRaises(MasterplanParseError):
                parse_masterplan_json(
                    json.dumps(self._street(**extra)))
        # 1e999 parses to inf in Python json; finite check names it.
        raw = json.dumps(self._street()).replace(
            '"rationale": "dense street wall"',
            '"rationale": "x", '
            '"min_building_spacing_m": 1e999')
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(raw)
        self.assertIn("finite", "; ".join(ctx.exception.errors))

    def test_declared_spacing_moves_geometry_coverage_named(self):
        comp = parse_masterplan_json(json.dumps(self._street(
            min_building_spacing_m=10, max_coverage_ratio=0.3)))
        spec, _degs = composition_to_spec(
            comp, 60.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        slots = {b.name: b for b in result.buildings}
        # Default 4m gap gives 26m slots; declared 10m gap
        # narrows slots to 23m and pushes B east.
        self.assertEqual(slots["A"].w_m, 23.0)
        self.assertEqual(slots["B"].x_m, 35.0)
        self.assertTrue(any(
            "exceeds max_coverage_ratio" in d.detail
            for d in result.degradations))

    def test_single_plot_spacing_named_not_applied(self):
        data = self._street(min_building_spacing_m=9)
        data["layout"] = "single_plot"
        data["buildings"] = data["buildings"][:1]
        comp = parse_masterplan_json(json.dumps(data))
        _spec, degs = composition_to_spec(
            comp, 40.0, 36.0, "neo_chinese")
        self.assertTrue(any(
            "no building pair to govern in single_plot"
            in d.detail for d in degs))

    def test_prompt_asks_density_decision_with_defaults(self):
        system = build_masterplan_messages(
            "宽松校园", 60.0, 50.0)[0]["content"]
        self.assertIn("Density is your decision", system)
        self.assertIn('"min_building_spacing_m"', system)
        self.assertIn('"max_coverage_ratio"', system)
        self.assertIn("4.0m spacing, 0.55 coverage", system)
        self.assertIn("recorded as not declared", system)



class SkylineChannelTests(unittest.TestCase):
    """Increment 228: composition skyline hierarchy intent.

    The solver has honoured skyline_gradient/principal_lead_m
    since WP-2, but the composition contract had no field for
    either, so hierarchy rationale was never enforced and equal
    eaves could not be told from a decided equal-height design.
    """

    def _courtyard(self, **extra):
        data = {
            "layout": "courtyard_complex",
            "rationale": "north hall leads, wings step down",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "office2",
                 "rationale": "hierarchy"}
                for name in ("Hall", "West", "East", "Gate")],
        }
        data.update(extra)
        return data

    def test_declared_hierarchy_parses_and_reaches_spec(self):
        comp = parse_masterplan_json(json.dumps(self._courtyard(
            skyline_gradient=True, principal_lead_m=2.5)))
        self.assertIs(comp.skyline_gradient, True)
        self.assertEqual(comp.principal_lead_m, 2.5)
        self.assertIs(
            comp.to_dict()["skyline_gradient"], True)
        spec, _degs = composition_to_spec(
            comp, 80.0, 70.0, "neo_chinese")
        self.assertIs(spec.skyline_gradient, True)
        self.assertEqual(spec.principal_lead_m, 2.5)

    def test_omitted_hierarchy_not_declared_gradient_off(self):
        comp = parse_masterplan_json(
            json.dumps(self._courtyard()))
        self.assertIsNone(comp.skyline_gradient)
        self.assertIsNone(comp.principal_lead_m)
        self.assertIsNone(comp.to_dict()["skyline_gradient"])
        spec, degs = composition_to_spec(
            comp, 80.0, 70.0, "neo_chinese")
        self.assertIs(spec.skyline_gradient, False)
        self.assertEqual(spec.principal_lead_m, 1.5)
        self.assertFalse(any(
            "skyline" in d.detail for d in degs))

    def test_declared_false_is_decided_equal_height(self):
        comp = parse_masterplan_json(json.dumps(self._courtyard(
            skyline_gradient=False)))
        self.assertIs(comp.skyline_gradient, False)
        spec, _degs = composition_to_spec(
            comp, 80.0, 70.0, "neo_chinese")
        self.assertIs(spec.skyline_gradient, False)
        result = solve_masterplan(spec, seed=0)
        # No cap: every office2 keeps both floors.
        self.assertEqual(
            [b.max_floors for b in result.buildings],
            [2, 2, 2, 2])

    def test_invalid_hierarchy_collected_not_coerced(self):
        bad = self._courtyard(skyline_gradient=1,
                              principal_lead_m=-1)
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(json.dumps(bad))
        joined = "; ".join(ctx.exception.errors)
        self.assertIn("$.skyline_gradient", joined)
        self.assertIn("$.principal_lead_m", joined)
        for extra in ({"skyline_gradient": "true"},
                      {"principal_lead_m": True},
                      {"principal_lead_m": "high"}):
            with self.assertRaises(MasterplanParseError):
                parse_masterplan_json(
                    json.dumps(self._courtyard(**extra)))
        raw = json.dumps(self._courtyard()).replace(
            '"rationale": "north hall leads, wings step down"',
            '"rationale": "x", "principal_lead_m": 1e999')
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(raw)
        self.assertIn("finite", "; ".join(ctx.exception.errors))

    def test_declared_gradient_caps_floors_lead_named(self):
        comp = parse_masterplan_json(json.dumps(self._courtyard(
            skyline_gradient=True, principal_lead_m=4.0)))
        spec, _degs = composition_to_spec(
            comp, 80.0, 70.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        # Principal keeps 2 floors; secondary capped to 1,
        # tertiary floored at 1 -- caps named, not silent.
        self.assertEqual(
            [b.max_floors for b in result.buildings],
            [2, 1, 1, 1])
        self.assertTrue(any(
            "skyline gradient caps West" in d.detail
            for d in result.degradations))
        # Declared 4.0m lead exceeds the actual 3.0m eave
        # difference: inversion named per building.
        self.assertTrue(any(
            "skyline hierarchy inverted: West" in d.detail
            and "4.00m" in d.detail
            for d in result.degradations))

    def test_lead_without_gradient_and_single_plot_named(self):
        comp = parse_masterplan_json(json.dumps(self._courtyard(
            principal_lead_m=3.0)))
        _spec, degs = composition_to_spec(
            comp, 80.0, 70.0, "neo_chinese")
        self.assertTrue(any(
            "without skyline_gradient=true governs nothing"
            in d.detail for d in degs))
        data = self._courtyard(skyline_gradient=True)
        data["layout"] = "single_plot"
        data["buildings"] = data["buildings"][:1]
        comp = parse_masterplan_json(json.dumps(data))
        _spec, degs = composition_to_spec(
            comp, 40.0, 36.0, "neo_chinese")
        self.assertTrue(any(
            "no hierarchy to govern in single_plot"
            in d.detail for d in degs))

    def test_prompt_asks_hierarchy_decision(self):
        system = build_masterplan_messages(
            "合院主殿领衔", 80.0, 70.0)[0]["content"]
        self.assertIn("Hierarchy is likewise your decision",
                      system)
        self.assertIn('"skyline_gradient"', system)
        self.assertIn('"principal_lead_m"', system)
        self.assertIn("recorded as not declared", system)
        self.assertIn("unenforced", system)


class BespokeFootprintRefitTests(unittest.TestCase):
    """Increment 229: bespoke declared footprint refit named.

    _place_slot refits every program to its layout slot, silently
    overwriting a bespoke program's declared site width/depth.
    Template placeholder sizes refit the same way but nobody
    declared them, so only bespoke buildings are marked and named.
    """

    def _street(self, names=("A", "B")):
        return parse_masterplan_json(json.dumps({
            "layout": "street_block",
            "rationale": "street wall",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "house",
                 "rationale": "frontage"}
                for name in names]}))

    def _single(self):
        return parse_masterplan_json(json.dumps({
            "layout": "single_plot",
            "rationale": "one house",
            "buildings": [
                {"name": "A", "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "house",
                 "rationale": "the house"}]}))

    def test_bespoke_refit_named_template_not_named(self):
        comp = self._street()
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese",
            programs={"A": house()})
        result = solve_masterplan(spec, seed=0)
        refits = [d.detail for d in result.degradations
                  if "refit to masterplan slot" in d.detail]
        # house() declares 12x10m; the street slot is 26x20.8m.
        self.assertEqual(len(refits), 1)
        self.assertIn("A bespoke program declared footprint "
                      "12.00x10.00m", refits[0])
        self.assertIn("26.00x20.80m", refits[0])
        self.assertIn("not honored as placed", refits[0])
        # B kept the house template: its placeholder refit is not
        # reported as a decision nobody made.
        self.assertFalse(any(d.startswith("B bespoke")
                             for d in refits))

    def test_exact_declared_footprint_no_refit_named(self):
        comp = self._single()
        spec, _degs = composition_to_spec(
            comp, 16.0, 14.0, "neo_chinese",
            programs={"A": house()})
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.w_m, b.d_m) for b in result.buildings],
            [(12.0, 10.0)])
        self.assertFalse(any(
            "refit to masterplan slot" in d.detail
            for d in result.degradations))

    def test_single_plot_clipped_footprint_named(self):
        comp = self._single()
        spec, _degs = composition_to_spec(
            comp, 14.0, 12.0, "neo_chinese",
            programs={"A": house()})
        result = solve_masterplan(spec, seed=0)
        self.assertTrue(any(
            "declared footprint 12.00x10.00m refit to "
            "masterplan slot 10.00x8.00m" in d.detail
            for d in result.degradations))

    def test_only_bespoke_buildings_marked_on_spec(self):
        comp = self._street()
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese",
            programs={"B": house()})
        self.assertEqual(spec.bespoke_program_buildings, ("B",))
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        self.assertEqual(spec.bespoke_program_buildings, ())

    def test_bespoke_brief_tells_model_slot_is_assigned(self):
        comp = self._street()
        brief = bespoke_building_brief(
            comp, comp.buildings[0], "临街小店")
        self.assertIn("footprint slot is assigned by the "
                      "deterministic solver", brief)
        self.assertIn("refit is named in the receipt", brief)

    def test_invalid_bespoke_marking_refused_by_name(self):
        comp = self._street()
        for marking in (("Nope",), ("A", "A"), "A", (1,)):
            spec, _degs = composition_to_spec(
                comp, 60.0, 40.0, "neo_chinese",
                programs={"A": house()})
            spec.bespoke_program_buildings = marking
            with self.assertRaises(ValueError) as ctx:
                solve_masterplan(spec, seed=0)
            self.assertIn("bespoke_program_buildings",
                          str(ctx.exception))


class DeclaredFootprintChannelTests(unittest.TestCase):
    """Increment 252: per-building footprint declaration.

    Composition buildings may declare footprint_width_m /
    footprint_depth_m; the solver honours the size inside the
    layout anchor, caps-and-names an oversize declaration, and
    omission keeps the layout slot recorded as not declared.
    """

    def _comp(self, buildings, layout="street_block"):
        return parse_masterplan_json(json.dumps({
            "layout": layout, "rationale": "idea",
            "buildings": buildings}))

    def _building(self, name, **extra):
        building = {"name": name, "typology": "bar",
                    "style_id": "neo_chinese",
                    "program_template": "house",
                    "rationale": "role"}
        building.update(extra)
        return building

    def test_declared_footprint_honored_on_street_frontage(self):
        comp = self._comp([
            self._building("A", footprint_width_m=14,
                           footprint_depth_m=12),
            self._building("B")])
        self.assertEqual(comp.buildings[0].footprint_width_m, 14.0)
        self.assertIsNone(comp.buildings[1].footprint_width_m)
        self.assertEqual(comp.to_dict()["buildings"][0][
            "footprint_depth_m"], 12.0)
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        self.assertEqual(spec.declared_footprints,
                         (("A", 14.0, 12.0),))
        result = solve_masterplan(spec, seed=0)
        a, b = result.buildings
        # Centred in its 26m street cell, frontage line kept.
        self.assertEqual((a.x_m, a.y_m, a.w_m, a.d_m),
                         (8.0, 5.0, 14.0, 12.0))
        self.assertEqual((b.w_m, b.d_m), (26.0, 20.8))
        receipt, text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(
            [f["verdict"] for f in receipt["footprints"]],
            ["honored_as_declared",
             "not_declared_layout_slot_applies"])
        self.assertIn("A 14x12m vs actual 14x12m", text)

    def test_live_receipt_names_missing_courtyard_anchors(self):
        # Increment 270: completeness was probe-archive only
        # (268/269); a live two-building courtyard receipt
        # must name the absent east wing / gatehouse to the
        # user receiving it, without grading the composition.
        comp = self._comp([
            self._building("Hall", footprint_width_m=24,
                           footprint_depth_m=16),
            self._building("West")],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        receipt, text = declared_vs_actual_receipt(
            comp, spec, result)
        completeness = receipt["completeness"]
        self.assertEqual(
            completeness["composition_building_count"], 2)
        self.assertEqual(
            completeness["placed_building_count"], 2)
        self.assertEqual(
            completeness["undeclared_footprint_count"], 1)
        self.assertEqual(
            [b["anchor_role"]
             for b in completeness["buildings"]],
            ["north_main_hall", "west_wing"])
        self.assertEqual(completeness["missing_anchor_roles"],
                         ["east_wing", "south_gatehouse"])
        self.assertEqual(
            completeness["verdict"],
            "missing_anchor_roles_named_not_graded")
        self.assertIn("missing anchor roles "
                      "['east_wing', 'south_gatehouse']", text)

    def test_live_receipt_completeness_complete_and_street(self):
        comp = self._comp([
            self._building(name) for name in
            ("Hall", "West", "East", "Gate")],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, solve_masterplan(spec, seed=0))
        self.assertEqual(
            receipt["completeness"]["missing_anchor_roles"], [])
        self.assertEqual(
            receipt["completeness"]["verdict"],
            "all_courtyard_anchor_roles_present_not_graded")
        street = self._comp([self._building("A"),
                             self._building("B")])
        spec, _degs = composition_to_spec(
            street, 60.0, 40.0, "neo_chinese")
        receipt, _text = declared_vs_actual_receipt(
            street, spec, solve_masterplan(spec, seed=0))
        # No fixed anchors is named, never read as complete.
        self.assertEqual(
            receipt["completeness"]["verdict"],
            "no_fixed_anchor_roles_for_layout_named")
        self.assertEqual(
            [b["anchor_role"]
             for b in receipt["completeness"]["buildings"]],
            [None, None])

    def test_oversize_declaration_capped_and_named(self):
        # Increment 256 attribution: street cells now
        # reallocate first (40m frontage honoured, neighbour
        # yields to 12m, depth expands to the 6m rear-garden
        # floor at 27m); only the still-oversize depth is
        # capped-and-named. Previously capped to the formula
        # 26x20.8m cell.
        comp = self._comp([
            self._building("A", footprint_width_m=40,
                           footprint_depth_m=30),
            self._building("B")])
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            (result.buildings[0].w_m, result.buildings[0].d_m),
            (40.0, 27.0))
        self.assertTrue(any(
            "A declared footprint 40.00x30.00m exceeds its "
            "layout anchor 40.00x27.00m; slot capped" in d.detail
            for d in result.degradations))
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(receipt["footprints"][0]["verdict"],
                         "capped_to_anchor_named_in_degradations")

    def test_courtyard_declared_footprint_hugs_plaza(self):
        comp = self._comp([
            self._building("Hall", footprint_width_m=20,
                           footprint_depth_m=8),
            self._building("West", footprint_width_m=8,
                           footprint_depth_m=12)],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 80.0, 60.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        hall, west = result.buildings
        # North anchor y=46.6: smaller hall hugs its south
        # (plaza) edge; west anchor x=2 w=16.4: wing hugs its
        # east (plaza) edge, centred along the plaza depth.
        self.assertEqual((hall.y_m, hall.w_m, hall.d_m),
                         (46.6, 20.0, 8.0))
        self.assertEqual((west.x_m, west.y_m, west.w_m, west.d_m),
                         (10.4, 24.0, 8.0, 12.0))

    def test_courtyard_anchors_reallocate_to_declared_sizes(self):
        # Increment 255: the increment-254 probe declarations
        # on the default 48x42m site were capped 3/4 by the
        # formula plaza; now the plaza yields ground and all
        # four declared sizes are honoured, named in the
        # receipt.
        comp = self._comp([
            self._building("Hall", footprint_width_m=24,
                           footprint_depth_m=16),
            self._building("West", footprint_width_m=12,
                           footprint_depth_m=10),
            self._building("East", footprint_width_m=12,
                           footprint_depth_m=10),
            self._building("Gate", footprint_width_m=8,
                           footprint_depth_m=4)],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.w_m, b.d_m) for b in result.buildings],
            [(24.0, 16.0), (12.0, 10.0), (12.0, 10.0),
             (8.0, 4.0)])
        plaza = result.public_spaces[0]
        self.assertEqual((plaza.w_m, plaza.d_m), (12.0, 10.0))
        self.assertTrue(any(
            d.element_id
            == "masterplan:courtyard_plaza_reallocation"
            and "21.12x17.64m to 12.00x10.00m" in d.detail
            for d in result.degradations))
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(
            [f["verdict"] for f in receipt["footprints"]],
            ["honored_as_declared"] * 4)

    def test_courtyard_reallocation_still_caps_what_cannot_fit(
            self):
        # Increment 255 boundary: a wing depth the site
        # cannot hold even after reallocation is still
        # capped-and-named, plaza floors respected.
        comp = self._comp([
            self._building("Hall", footprint_width_m=30,
                           footprint_depth_m=12),
            self._building("West", footprint_width_m=10,
                           footprint_depth_m=22),
            self._building("East", footprint_width_m=10,
                           footprint_depth_m=22),
            self._building("Gate", footprint_width_m=12,
                           footprint_depth_m=6)],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        hall, west, _east, gate = result.buildings
        self.assertEqual((hall.w_m, hall.d_m), (30.0, 12.0))
        self.assertEqual((gate.w_m, gate.d_m), (12.0, 6.0))
        self.assertLess(west.d_m, 22.0)
        self.assertTrue(any(
            "West declared footprint 10.00x22.00m exceeds"
            in d.detail for d in result.degradations))
        plaza = result.public_spaces[0]
        self.assertGreaterEqual(plaza.w_m, 8.0)
        self.assertGreaterEqual(plaza.d_m, 6.0)

    def test_courtyard_depth_budget_named_when_wings_yield(self):
        # Increment 260: the increment-259 rerun declarations
        # (hall 24x16, wings 12x10, spontaneous gatehouse 8x6)
        # sum to 32m of depth bands against 30m available on
        # the default 48x42m site; the gatehouse reserve is
        # paid before the wing depth, so the wings cap to
        # 12x8m -- and the reallocation receipt now names that
        # arithmetic instead of leaving the cap unexplained.
        comp = self._comp([
            self._building("Hall", footprint_width_m=24,
                           footprint_depth_m=16),
            self._building("West", footprint_width_m=12,
                           footprint_depth_m=10),
            self._building("East", footprint_width_m=12,
                           footprint_depth_m=10),
            self._building("Gate", footprint_width_m=8,
                           footprint_depth_m=6)],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.w_m, b.d_m) for b in result.buildings],
            [(24.0, 16.0), (12.0, 8.0), (12.0, 8.0),
             (8.0, 6.0)])
        self.assertTrue(any(
            d.element_id
            == "masterplan:courtyard_plaza_reallocation"
            and "depth budget: hall depth 16.00m + wing depth "
                "10.00m + gatehouse reserve 6.00m = 32.00m "
                "against 30.00m available" in d.detail
            and "gatehouse reserve is paid before the "
                "wing/plaza depth" in d.detail
            for d in result.degradations))

    def test_courtyard_depth_budget_in_prompt(self):
        # Increment 260: the composition prompt tells the
        # model the courtyard depth budget and the reserve
        # priority before it sizes a gatehouse, so a brief
        # fixing hall/wing depths can be met by sizing the
        # gatehouse to the residual (8x4m in the 255 case).
        system = build_masterplan_messages(
            "合院建筑群总图", 48.0, 42.0)[0]["content"]
        self.assertIn(
            "hall depth + wing depth (which is the plaza "
            "depth) + gatehouse depth + twice the spacing "
            "(your declared min_building_spacing_m, or the "
            "4.0m solver default each way when you omit it "
            "-- omission does not make spacing free) + 4m "
            "of edge margins must fit the site depth",
            system)
        self.assertIn(
            "size the gatehouse to the residual", system)
        self.assertIn(
            "an undeclared gatehouse still reserves a 4.5m "
            "band", system)

    def test_spacing_is_decision_variable_in_prompt(self):
        # Increment 265: the inc264 rerun archive proved the
        # model explicitly declared 4.0m spacing (not an
        # omission) and the courtyard wings capped again --
        # the budget formula alone did not make it treat
        # spacing as adjustable. The prompt now says so.
        system = build_masterplan_messages(
            "合院建筑群总图", 48.0, 42.0)[0]["content"]
        self.assertIn(
            "Spacing itself is your decision variable in "
            "that budget", system)
        self.assertIn(
            "declare a smaller min_building_spacing_m that "
            "makes the budget fit instead of keeping 4.0m "
            "and letting the wings cap", system)
        self.assertIn(
            "brief-fixed sizes outrank the default spacing",
            system)

    def test_hillside_and_street_budgets_in_prompt(self):
        # Increment 262: the footprint rerun met courtyard
        # (260 budget) and street (261 layout prior) but the
        # hillside case declared five buildings whose three
        # row depths overran the site depth and capped 4/5 --
        # the prompt had never stated the row budget. It now
        # states hillside row pairing/budget and the street
        # frontage/depth budget beside the courtyard one.
        system = build_masterplan_messages(
            "山地建筑群总图", 48.0, 42.0)[0]["content"]
        self.assertIn(
            "buildings pair into rows in composition order, "
            "two per row", system)
        self.assertIn(
            "a fifth building opens a third row", system)
        self.assertIn(
            "declared depth expands into the rear garden "
            "only to site depth - 13m", system)

    def test_courtyard_formula_anchors_unchanged_without_excess(
            self):
        # Increment 255: declarations inside the formula
        # anchors (or none) keep the formula plaza exactly.
        comp = self._comp([
            self._building("Hall", footprint_width_m=20,
                           footprint_depth_m=5),
            self._building("West")],
            layout="courtyard_complex")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        plaza = result.public_spaces[0]
        self.assertEqual((plaza.x_m, plaza.y_m, plaza.w_m,
                          plaza.d_m),
                         (13.44, 12.18, 21.12, 17.64))
        self.assertFalse(any(
            "reallocation" in d.element_id
            for d in result.degradations))

    def test_street_cells_reallocate_to_declared_sizes(self):
        # Increment 256: four formula cells on the default
        # 48x42m site are 8m wide; a declared 14x24m
        # principal takes frontage from the undeclared cells
        # (floor 6m) and depth from the rear garden, named.
        comp = self._comp([
            self._building("Main", footprint_width_m=14,
                           footprint_depth_m=24),
            self._building("B"), self._building("C"),
            self._building("D")])
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.x_m, b.w_m, b.d_m) for b in result.buildings],
            [(2.0, 14.0, 24.0), (20.0, 6.0, 24.0),
             (30.0, 6.0, 24.0), (40.0, 6.0, 24.0)])
        garden = result.public_spaces[1]
        self.assertEqual((garden.y_m, garden.d_m), (30.0, 11.0))
        self.assertTrue(any(
            d.element_id
            == "masterplan:street_anchor_reallocation"
            for d in result.degradations))
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(receipt["footprints"][0]["verdict"],
                         "honored_as_declared")

    def test_hillside_rows_reallocate_to_declared_sizes(self):
        # Increment 256: six buildings -> three formula rows
        # 8.67m deep; the declared top row (18x12m) takes
        # step from the undeclared rows and widens toward
        # the spine outside the protected corridor.
        comp = self._comp(
            [self._building(name) for name in "ABCD"] + [
                self._building("E", footprint_width_m=18,
                               footprint_depth_m=12),
                self._building("F", footprint_width_m=18,
                               footprint_depth_m=12)],
            layout="hillside_cluster")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.w_m, b.d_m) for b in result.buildings],
            [(17.28, 7.0)] * 4 + [(18.0, 12.0)] * 2)
        self.assertEqual(result.buildings[4].y_m, 24.0)
        self.assertTrue(any(
            d.element_id
            == "masterplan:hillside_anchor_reallocation"
            for d in result.degradations))
        self.assertFalse(any(
            "view corridor" in d.detail
            for d in result.degradations))

    def test_hillside_width_still_capped_at_corridor(self):
        # Increment 256 boundary: widening stops at the
        # protected corridor edge (19m on a 48m site); a
        # wider declaration is capped-and-named, the
        # corridor is not traded away.
        comp = self._comp([
            self._building("A", footprint_width_m=30,
                           footprint_depth_m=10),
            self._building("B")],
            layout="hillside_cluster")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(result.buildings[0].w_m, 19.0)
        self.assertTrue(any(
            "A declared footprint 30.00x10.00m exceeds its "
            "layout anchor 19.00x" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "intrudes" in d.detail
            for d in result.degradations))

    def test_street_hillside_formula_unchanged_without_excess(
            self):
        # Increment 256: no excess declaration -> formula
        # cells/rows exactly as before, no reallocation
        # degradation.
        comp = self._comp([
            self._building("A", footprint_width_m=6,
                           footprint_depth_m=8),
            self._building("B")])
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.x_m, b.w_m, b.d_m) for b in result.buildings],
            [(9.0, 6.0, 8.0), (26.0, 20.0, 21.84)])
        comp = self._comp(
            [self._building(name) for name in "ABCD"],
            layout="hillside_cluster")
        spec, _degs = composition_to_spec(
            comp, 48.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        self.assertEqual(
            [(b.x_m, b.y_m, b.w_m, b.d_m)
             for b in result.buildings],
            [(2.0, 2.0, 17.28, 15.0),
             (28.72, 3.5, 17.28, 15.0),
             (2.0, 21.0, 17.28, 15.0),
             (28.72, 22.5, 17.28, 15.0)])
        self.assertFalse(any(
            "reallocation" in d.element_id
            for d in result.degradations))

    def test_invalid_footprint_collected_not_coerced(self):
        for extra in (
                {"footprint_width_m": 14},
                {"footprint_depth_m": 12},
                {"footprint_width_m": True,
                 "footprint_depth_m": 12},
                {"footprint_width_m": "14",
                 "footprint_depth_m": 12},
                {"footprint_width_m": None,
                 "footprint_depth_m": 12},
                {"footprint_width_m": 14,
                 "footprint_depth_m": 0},
                {"footprint_width_m": -3,
                 "footprint_depth_m": 12}):
            with self.assertRaises(MasterplanParseError) as ctx:
                self._comp([self._building("A", **extra)])
            self.assertIn("footprint", str(ctx.exception))

    def test_bespoke_brief_and_prompt_carry_declaration(self):
        comp = self._comp([
            self._building("A", footprint_width_m=14,
                           footprint_depth_m=12)])
        brief = bespoke_building_brief(
            comp, comp.buildings[0], "临街小店")
        self.assertIn("declared this building's footprint "
                      "14x12m", brief)
        self.assertIn("exactly that size", brief)
        messages = build_masterplan_messages("校园", 80.0, 60.0)
        system = messages[0]["content"]
        self.assertIn('"footprint_width_m"', system)
        self.assertIn("honours the declared size exactly",
                      system)

    def test_invalid_declared_footprints_refused_by_name(self):
        comp = self._comp([self._building("A")])
        for marking in ((("Nope", 10.0, 8.0),),
                        (("A", 10.0, 8.0), ("A", 9.0, 8.0)),
                        (("A", 0.0, 8.0),),
                        (("A", "10", 8.0),),
                        "A"):
            spec, _degs = composition_to_spec(
                comp, 60.0, 40.0, "neo_chinese")
            spec.declared_footprints = marking
            with self.assertRaises(ValueError) as ctx:
                solve_masterplan(spec, seed=0)
            self.assertIn("declared_footprints",
                          str(ctx.exception))


class InteriorFitoutChannelTests(unittest.TestCase):
    """Increment 230: composition interior-depth intent.

    MasterplanSpec.interior_fitout defaults to shell-only
    massing, but the composition contract had no field for it,
    so an LLM-planned complex always ran shell-only and a
    decided shell-only composition read the same as an
    undeclared one.
    """

    def _street(self, **extra):
        data = {
            "layout": "street_block",
            "rationale": "street wall",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "house",
                 "rationale": "frontage"}
                for name in ("A", "B")],
        }
        data.update(extra)
        return data

    def test_declared_true_parses_and_solves_rooms(self):
        comp = parse_masterplan_json(json.dumps(
            self._street(interior_fitout=True)))
        self.assertIs(comp.interior_fitout, True)
        self.assertIs(comp.to_dict()["interior_fitout"], True)
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        self.assertIs(spec.interior_fitout, True)
        result = solve_masterplan(spec, seed=0)
        for b in result.buildings:
            self.assertTrue(
                b.typology_plan.floor_plan.rooms, b.name)
        self.assertFalse(any(
            "interior room fit-out deferred" in d.detail
            for d in result.degradations))

    def test_omitted_not_declared_shell_only_default(self):
        comp = parse_masterplan_json(json.dumps(self._street()))
        self.assertIsNone(comp.interior_fitout)
        self.assertIsNone(comp.to_dict()["interior_fitout"])
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        self.assertIs(spec.interior_fitout, False)
        result = solve_masterplan(spec, seed=0)
        for b in result.buildings:
            self.assertEqual(
                b.typology_plan.floor_plan.rooms, [])
        # Shell-only is named per building, never silent.
        self.assertEqual(sum(
            "interior room fit-out deferred" in d.detail
            for d in result.degradations), 2)

    def test_declared_false_is_decided_shell_only(self):
        comp = parse_masterplan_json(json.dumps(
            self._street(interior_fitout=False)))
        self.assertIs(comp.interior_fitout, False)
        spec, _degs = composition_to_spec(
            comp, 60.0, 40.0, "neo_chinese")
        self.assertIs(spec.interior_fitout, False)

    def test_invalid_interior_fitout_not_coerced(self):
        for bad in (1, 0, "true", "false", None):
            with self.assertRaises(MasterplanParseError) as ctx:
                parse_masterplan_json(json.dumps(
                    self._street(interior_fitout=bad)))
            self.assertIn("$.interior_fitout",
                          "; ".join(ctx.exception.errors))

    def test_prompt_asks_interior_depth_decision(self):
        system = build_masterplan_messages(
            "可走入的街区", 60.0, 40.0)[0]["content"]
        self.assertIn("Interior depth is likewise your decision",
                      system)
        self.assertIn('"interior_fitout"', system)
        self.assertIn("recorded as not declared", system)
        self.assertIn("unenforced", system)


class CheckingRuleChannelTests(unittest.TestCase):
    """Increment 232: composition checking-rule intent.

    corridor_half_width_m / setback_height_factor are
    planner-stated checking rules the solver already honours,
    but the composition contract had no field for either:
    hillside corridors always ran the 3.0m default and the
    height-aware setback check could never run for an
    LLM-planned complex. street_edge / north_offset_deg stay
    out: site facts the layouts do not honour yet.
    """

    def _hillside(self, **extra):
        data = {
            "layout": "hillside_cluster",
            "rationale": "terraces frame the view spine",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "cafe",
                 "rationale": "contour row"}
                for name in ("A", "B", "C", "D")],
        }
        data.update(extra)
        return data

    def _street(self, **extra):
        data = {
            "layout": "street_block",
            "rationale": "daylit street wall",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "office2",
                 "rationale": "frontage"}
                for name in ("A", "B")],
        }
        data.update(extra)
        return data

    def test_declared_rules_parse_and_reach_spec(self):
        comp = parse_masterplan_json(json.dumps(self._hillside(
            corridor_half_width_m=8,
            setback_height_factor=2)))
        self.assertEqual(comp.corridor_half_width_m, 8.0)
        self.assertEqual(comp.setback_height_factor, 2.0)
        self.assertEqual(
            comp.to_dict()["corridor_half_width_m"], 8.0)
        self.assertEqual(
            comp.to_dict()["setback_height_factor"], 2.0)
        spec, _degs = composition_to_spec(
            comp, 60.0, 50.0, "neo_chinese")
        self.assertEqual(spec.corridor_half_width_m, 8.0)
        self.assertEqual(spec.setback_height_factor, 2.0)

    def test_omitted_rules_not_declared_defaults_apply(self):
        comp = parse_masterplan_json(
            json.dumps(self._hillside()))
        self.assertIsNone(comp.corridor_half_width_m)
        self.assertIsNone(comp.setback_height_factor)
        self.assertIsNone(
            comp.to_dict()["setback_height_factor"])
        spec, degs = composition_to_spec(
            comp, 60.0, 50.0, "neo_chinese")
        self.assertEqual(spec.corridor_half_width_m, 3.0)
        self.assertIsNone(spec.setback_height_factor)
        result = solve_masterplan(spec, seed=0)
        # Default 3.0m half-width: the view spine is clear and
        # no height-aware check ran.
        self.assertEqual(
            result.metrics.corridor_obstruction_count, 0)
        self.assertFalse(any(
            "setback coordination" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "corridor" in d.detail or "setback" in d.detail
            for d in degs))

    def test_invalid_rules_collected_not_coerced(self):
        bad = self._hillside(corridor_half_width_m=0,
                             setback_height_factor=-0.5)
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(json.dumps(bad))
        joined = "; ".join(ctx.exception.errors)
        self.assertIn("$.corridor_half_width_m", joined)
        self.assertIn("$.setback_height_factor", joined)
        for extra in ({"corridor_half_width_m": True},
                      {"corridor_half_width_m": "wide"},
                      {"setback_height_factor": "1.0"},
                      {"setback_height_factor": None}):
            with self.assertRaises(MasterplanParseError):
                parse_masterplan_json(
                    json.dumps(self._hillside(**extra)))
        raw = json.dumps(self._hillside()).replace(
            '"rationale": "terraces frame the view spine"',
            '"rationale": "x", '
            '"setback_height_factor": 1e999')
        with self.assertRaises(MasterplanParseError) as ctx:
            parse_masterplan_json(raw)
        self.assertIn("finite", "; ".join(ctx.exception.errors))

    def test_declared_corridor_width_names_intrusions(self):
        comp = parse_masterplan_json(json.dumps(self._hillside(
            corridor_half_width_m=8)))
        spec, _degs = composition_to_spec(
            comp, 60.0, 50.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        # The 8m half-width reaches every slot edge: all four
        # buildings intrude, each named; none is moved.
        self.assertEqual(
            result.metrics.corridor_obstruction_count, 4)
        self.assertEqual(sum(
            "intrudes" in d.detail
            and "view corridor" in d.detail
            for d in result.degradations), 4)
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(
            receipt["corridor"]["declared_half_width_m"], 8.0)
        self.assertEqual(
            receipt["corridor"]["effective_basis"], "declared")
        self.assertEqual(
            receipt["corridor"]["actual_obstruction_count"], 4)
        self.assertEqual(
            receipt["corridor"]["verdict"],
            "intrusions_named_in_degradations")

    def test_declared_setback_factor_names_shortfalls(self):
        comp = parse_masterplan_json(json.dumps(self._street(
            setback_height_factor=1)))
        spec, _degs = composition_to_spec(
            comp, 60.0, 42.0, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        # 4.0m gap, 6.3m eaves: required 6.30m, named once.
        shortfalls = [d.detail for d in result.degradations
                      if "setback coordination" in d.detail]
        self.assertEqual(len(shortfalls), 1)
        self.assertIn("required 6.30m", shortfalls[0])
        receipt, _text = declared_vs_actual_receipt(
            comp, spec, result)
        self.assertEqual(
            receipt["setback"]["declared_factor"], 1.0)
        self.assertEqual(
            receipt["setback"]["actual_named_shortfall_count"],
            1)
        self.assertEqual(
            receipt["setback"]["verdict"],
            "shortfalls_named_in_degradations")

    def test_rules_without_governing_object_named(self):
        comp = parse_masterplan_json(json.dumps(self._street(
            corridor_half_width_m=8)))
        _spec, degs = composition_to_spec(
            comp, 60.0, 42.0, "neo_chinese")
        self.assertTrue(any(
            "no view corridor to govern in street_block"
            in d.detail for d in degs))
        data = self._street(setback_height_factor=1)
        data["layout"] = "single_plot"
        data["buildings"] = data["buildings"][:1]
        comp = parse_masterplan_json(json.dumps(data))
        _spec, degs = composition_to_spec(
            comp, 40.0, 36.0, "neo_chinese")
        self.assertTrue(any(
            "no building pair to govern in single_plot"
            in d.detail for d in degs))

    def test_prompt_asks_rules_and_site_facts_stay_out(self):
        system = build_masterplan_messages(
            "山地聚落保视线廊道", 60.0, 50.0)[0]["content"]
        self.assertIn('"corridor_half_width_m"', system)
        self.assertIn('"setback_height_factor"', system)
        self.assertIn("recorded as not declared", system)
        self.assertIn("unenforced", system)
        # Street edge / north are site facts, not declared
        # fields; conflicts route to capability_gaps.
        self.assertIn("site facts given to you, not fields",
                      system)
        for field in ("street_edge", "north_offset_deg"):
            with self.assertRaises(MasterplanParseError):
                parse_masterplan_json(json.dumps(
                    self._hillside(**{field: "north"})))


class DeclaredVsActualTests(unittest.TestCase):
    """Increment 231: declared-vs-actual receipt.

    Increments 227/228 declarations were named in the receipt
    but measured actuals lived only in metrics/degradations;
    closing the loop meant reading three places. The receipt
    juxtaposes declared (or solver default, basis named) with
    actual per channel, verdicts mirroring the solver checks.
    """

    def _street(self, **extra):
        data = {
            "layout": "street_block",
            "rationale": "dense street wall",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "cafe",
                 "rationale": "frontage"}
                for name in ("A", "B")],
        }
        data.update(extra)
        return data

    def _receipt(self, data, width=60.0, depth=42.0):
        comp = parse_masterplan_json(json.dumps(data))
        spec, _degs = composition_to_spec(
            comp, width, depth, "neo_chinese")
        result = solve_masterplan(spec, seed=0)
        return declared_vs_actual_receipt(comp, spec, result)

    def test_declared_spacing_met_coverage_exceeds_named(self):
        receipt, text = self._receipt(self._street(
            min_building_spacing_m=10, max_coverage_ratio=0.3))
        spacing = receipt["spacing"]
        self.assertEqual(spacing["declared_m"], 10.0)
        self.assertEqual(spacing["effective_basis"], "declared")
        self.assertEqual(spacing["actual_min_m"], 10.0)
        self.assertEqual(spacing["verdict"], "met")
        coverage = receipt["coverage"]
        self.assertEqual(coverage["declared_ratio"], 0.3)
        self.assertGreater(coverage["actual_ratio"], 0.3)
        self.assertEqual(
            coverage["verdict"],
            "exceeds_cap_named_in_degradations")
        self.assertIn("spacing declared 10m", text)
        self.assertIn("vs actual min 10m [met]", text)

    def test_omitted_channels_show_default_basis(self):
        receipt, text = self._receipt(self._street())
        self.assertIsNone(receipt["spacing"]["declared_m"])
        self.assertEqual(receipt["spacing"]["effective_m"], 4.0)
        self.assertEqual(
            receipt["spacing"]["effective_basis"],
            "solver_default")
        self.assertEqual(
            receipt["coverage"]["effective_ratio"], 0.55)
        self.assertEqual(
            receipt["skyline"]["verdict"],
            "not_declared_no_check_ran")
        self.assertIn("skyline gradient not declared", text)
        # Increment 232 channels: street_block has no view
        # corridor to check, and an undeclared setback factor
        # ran no check -- neither reads as clear/met.
        self.assertEqual(
            receipt["corridor"]["verdict"],
            "no_view_corridor_to_check")
        self.assertIsNone(
            receipt["corridor"]["actual_obstruction_count"])
        self.assertEqual(
            receipt["setback"]["verdict"],
            "not_declared_no_check_ran")
        self.assertIsNone(
            receipt["setback"]["actual_named_shortfall_count"])
        self.assertIn("setback factor declared n/a", text)

    def test_courtyard_skyline_lead_and_spacing_shortfall(self):
        data = dict(_GOOD)
        data["skyline_gradient"] = True
        receipt, _text = self._receipt(data, 60.0, 50.0)
        skyline = receipt["skyline"]
        self.assertIs(skyline["declared_gradient"], True)
        self.assertIsNone(skyline["declared_lead_m"])
        self.assertEqual(skyline["effective_lead_m"], 1.5)
        self.assertEqual(
            skyline["effective_lead_basis"], "solver_default")
        self.assertEqual(skyline["actual_lead_m"], 3.0)
        self.assertEqual(skyline["verdict"], "lead_met")
        # Hillside anchors do not widen for a declared gap:
        # the shortfall verdict mirrors the solver naming.
        hill = {
            "layout": "hillside_cluster", "rationale": "rows",
            "buildings": [
                {"name": name, "typology": "bar",
                 "style_id": "neo_chinese",
                 "program_template": "cafe",
                 "rationale": "contour row"}
                for name in ("A", "B", "C", "D")],
            "min_building_spacing_m": 15}
        receipt, _text = self._receipt(hill, 60.0, 50.0)
        spacing = receipt["spacing"]
        self.assertEqual(spacing["actual_min_m"], 12.8)
        self.assertEqual(
            spacing["verdict"],
            "shortfall_named_in_degradations")

    def test_not_applied_channels_keep_their_verdict(self):
        receipt, _text = self._receipt(self._street(
            skyline_gradient=True, principal_lead_m=2.5))
        self.assertEqual(
            receipt["skyline"]["verdict"],
            "declared_not_applied_street_block_named")
        self.assertEqual(
            receipt["skyline"]["effective_lead_basis"],
            "declared")
        data = self._street(min_building_spacing_m=9)
        data["layout"] = "single_plot"
        data["buildings"] = data["buildings"][:1]
        receipt, _text = self._receipt(data, 40.0, 36.0)
        self.assertEqual(
            receipt["spacing"]["verdict"],
            "declared_not_applied_single_plot_named")
        # No pair: the 0.0 metrics sentinel is not a measured
        # 0m gap and must not present as an actual.
        self.assertIsNone(receipt["spacing"]["actual_min_m"])

    def test_receipt_on_decision_fixed_composition_none(self):
        data = dict(_GOOD)
        data["max_coverage_ratio"] = 0.3
        comp = parse_masterplan_json(json.dumps(data))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(
                    agent, "translate_description",
                    return_value=(house(), [])):
            r = ArchitectSession("mp-dva").design(DesignBrief(
                prompt="新中式建筑群", use_llm=True,
                site_width_m=48.0, site_depth_m=42.0))
        receipt = r.decision.masterplan_declared_vs_actual
        self.assertEqual(
            receipt["schema"],
            "parti-masterplan-declared-vs-actual-v1")
        self.assertEqual(
            receipt["coverage"]["declared_ratio"], 0.3)
        self.assertTrue(any(
            a.startswith("masterplan declared vs actual:")
            for a in r.decision.assumptions))
        # Fixed composition has no declarer: receipt stays
        # None rather than juxtaposing defaults with actuals.
        r2 = ArchitectSession("mp-dva-fixed").design(
            DesignBrief(prompt="建筑群", use_llm=False,
                        is_masterplan=True,
                        site_width_m=48.0, site_depth_m=42.0))
        self.assertIsNone(
            r2.decision.masterplan_declared_vs_actual)


class LayoutPriorPromptTests(unittest.TestCase):
    """Increment 261: street layout choice audit (259 rerun).

    Both footprint-reallocation runs read "街区建筑群总图，
    主楼占地14x24米" as courtyard_complex: the catalogue gave
    the principal building (主楼) a home only in the courtyard
    north anchor, and the rule-resolved layout prior
    (street_block, from 街区) never reached the composition
    call -- it was only named after the fact on disagreement.
    The prior now reaches the call as a check (the increment
    169 single-building contract) and the catalogue states a
    principal building does not by itself make a courtyard.
    The probe brief is unchanged: it is realistic user wording,
    and rewriting it to pass would game the criterion.
    """

    def test_prior_reaches_user_message_as_check(self):
        msgs = build_masterplan_messages(
            "街区建筑群总图，主楼占地14x24米", 48.0, 42.0,
            layout_prior="street_block")
        user = msgs[1]["content"]
        self.assertIn("Layout keyword prior (check only", user)
        self.assertIn("street_block", user)
        self.assertIn("name the disagreement", user)
        self.assertIn("主楼", user)

    def test_no_prior_no_prior_line(self):
        msgs = build_masterplan_messages("校园", 80.0, 60.0)
        self.assertNotIn("Layout keyword prior",
                         msgs[1]["content"])

    def test_unknown_prior_refused_by_name(self):
        with self.assertRaises(ValueError) as ctx:
            build_masterplan_messages(
                "校园", 80.0, 60.0, layout_prior="plaza")
        self.assertIn("layout_prior", str(ctx.exception))

    def test_catalogue_principal_building_not_courtyard(self):
        system = build_masterplan_messages(
            "校园", 80.0, 60.0)[0]["content"]
        self.assertIn("not merely because it names a principal",
                      system)
        self.assertIn("街区/商业街/沿街", system)
        self.assertIn("frontage row", system)


if __name__ == "__main__":
    unittest.main()
