"""design() pipeline stages (architecture queue P1-2).

Increment 185 extracts the first stage verbatim; increment 186
extracts the disposition-receipts stage the same way; increment
187 extracts the finalize stage (critique/audit/snapshot);
increment 188 extracts the single-building plan/solve/compile
branch as ``_plan_single_building``; increment 189 extracts the
masterplan plan/solve/compile branch as ``_plan_masterplan``:
``ArchitectSession._carry_session_context`` -- candidate-selection
carry (increment 95), proposal-context carry (increment 84) and
the rollback re-derivation note. These tests pin the seam (the
wording lives in the stage, design() only calls it) and the
stage's behaviour in isolation, so later stage extractions can
follow the same pattern without behaviour drift.
"""
import inspect
import unittest

from parti.architect_agent import (ArchitectSession, DesignBrief,
                                   DesignSnapshot, plan_from_brief)


def _decision():
    return plan_from_brief(DesignBrief(prompt="住宅"))


def _comparison():
    return {
        "selected_candidate_id": "cand_b",
        "candidates": [{"candidate_id": "cand_a"},
                       {"candidate_id": "cand_b"}],
        "selection_reason": "daylight",
        "selection_reason_source": "architect",
    }


class TestCarrySessionContextSeam(unittest.TestCase):
    def test_design_calls_stage_and_wording_lives_there(self):
        design_src = inspect.getsource(ArchitectSession.design)
        stage_src = inspect.getsource(
            ArchitectSession._carry_session_context)
        self.assertIn("_carry_session_context(", design_src)
        self.assertNotIn("candidate selection carried", design_src)
        self.assertIn("candidate selection carried", stage_src)
        self.assertIn("proposal context:", stage_src)
        self.assertIn("rollback: re-derived", stage_src)

    def test_fresh_selection_recorded_with_origin(self):
        session = ArchitectSession("stage-test")
        decision = _decision()
        session._carry_session_context(
            decision, [], None, _comparison())
        self.assertEqual(
            decision.candidate_comparison_source["origin"],
            "selected_this_round")
        self.assertEqual(
            decision.candidate_comparison_source["source_version"],
            session.version + 1)
        self.assertTrue(any("selected 'cand_b'" in a
                            for a in decision.assumptions))

    def test_carried_selection_is_deep_copied(self):
        session = ArchitectSession("stage-test")
        session._last_candidate_comparison = _comparison()
        session._last_candidate_source_version = 3
        decision = _decision()
        session._carry_session_context(decision, [], None, None)
        self.assertEqual(
            decision.candidate_comparison_source["origin"],
            "carried_from_session")
        decision.candidate_comparison["selected_candidate_id"] = "x"
        self.assertEqual(
            session._last_candidate_comparison[
                "selected_candidate_id"], "cand_b")

    def test_proposal_context_style_mismatch_named_not_applied(self):
        session = ArchitectSession("stage-test")
        decision = _decision()
        other = ("plain" if decision.style_id != "plain"
                 else "neo_chinese")
        session._last_proposal_context = {
            "source_version": 2, "style_id": other,
            "partial_ids": [], "gap_ids": []}
        session._carry_session_context(decision, [], None, None)
        self.assertTrue(any("not applied to the new style" in a
                            for a in decision.assumptions))

    def test_rollback_of_llm_planned_version_names_gap(self):
        session = ArchitectSession("stage-test")
        old = _decision()
        old.source = "llm_planner"
        snapshot = DesignSnapshot(
            version=4, prompt="住宅", decision=old,
            metrics_summary={}, degradation_count=0, seed=7)
        decision = _decision()
        degs = []
        session._carry_session_context(
            decision, degs, snapshot, None)
        self.assertTrue(any("rollback: re-derived" in a
                            for a in decision.assumptions))
        self.assertEqual(len(degs), 1)
        self.assertEqual(degs[0].kind, "capability_gap")


class TestBuildDispositionReceiptsStage(unittest.TestCase):
    def _run_stage(self, prompt="住宅", consulted=False,
                   failed=False):
        session = ArchitectSession("stage-test")
        brief = DesignBrief(prompt=prompt)
        decision = plan_from_brief(brief)
        session._build_disposition_receipts(
            brief, decision, [], None, "caller-stated",
            consulted, failed, [], None, None, None)
        return decision

    def test_design_calls_stage_and_wording_lives_there(self):
        design_src = inspect.getsource(ArchitectSession.design)
        stage_src = inspect.getsource(
            ArchitectSession._build_disposition_receipts)
        self.assertIn("_build_disposition_receipts(", design_src)
        # The instance-lock decorator stays on design(); the
        # stage runs under it (increment 184) and must not
        # steal it by insertion order.
        self.assertTrue(design_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertFalse(stage_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertNotIn("gene conflict proposals:", design_src)
        self.assertIn("gene conflict proposals:", stage_src)
        self.assertIn("site strategy conflict/blocked entries:", stage_src)
        self.assertIn("partial focus genes:", stage_src)

    def test_rule_round_bases_named_not_consulted(self):
        decision = self._run_stage()
        self.assertEqual(
            decision.site_strategy_disposition["basis"],
            "no_site_context_no_strategies_supplied")
        self.assertEqual(
            decision.conflict_disposition["basis"],
            "rule_planner_llm_not_consulted")
        self.assertFalse(
            decision.conflict_disposition["planner_consulted"])
        self.assertEqual(
            decision.partial_focus_disposition["basis"],
            "no_previous_gene_audit_no_partial_focus")

    def test_failed_llm_and_empty_prompt_bases_named(self):
        decision = self._run_stage(failed=True)
        self.assertEqual(
            decision.conflict_disposition["basis"],
            "llm_call_failed_rule_fallback_"
            "did_not_consume_proposals")
        decision = self._run_stage(prompt="")
        self.assertEqual(
            decision.conflict_disposition["basis"],
            "empty_prompt_no_selection_supplied")


class TestFinalizeDesignStage(unittest.TestCase):
    def test_design_calls_stage_and_wording_lives_there(self):
        design_src = inspect.getsource(ArchitectSession.design)
        stage_src = inspect.getsource(
            ArchitectSession._finalize_design)
        self.assertIn("return self._finalize_design(", design_src)
        # The instance-lock decorator stays on design(); the
        # stage runs under it and must not steal it.
        self.assertTrue(design_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertFalse(stage_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertNotIn("gene audit scope:", design_src)
        self.assertIn("gene audit scope:", stage_src)
        self.assertIn("snapshot version", stage_src)
        self.assertIn("deliberation_trace", stage_src)

    def test_stage_bumps_version_and_stores_snapshot(self):
        donor = ArchitectSession("stage-test")
        result = donor.design(
            DesignBrief(prompt="住宅", use_llm=False))
        session = ArchitectSession("stage-test-2")
        brief = DesignBrief(prompt="住宅", use_llm=False)
        decision = plan_from_brief(brief)
        out = session._finalize_design(
            brief, decision, [], result.scene, {},
            False, False, None, [], None, None, None,
            None, None, None, None, None, None, None,
            None)  # inc.226: _llm_program_stair_core
        self.assertEqual(out.version, 1)
        self.assertEqual(session.version, 1)
        self.assertEqual(len(session.snapshots), 1)
        self.assertEqual(session.snapshots[0].version, 1)
        self.assertEqual(len(session.design_log), 1)
        self.assertIsNotNone(decision.gene_audit)
        self.assertIsNotNone(decision.deliberation_trace)
        self.assertIsNotNone(session._last_proposal_context)

    def test_design_still_returns_result_end_to_end(self):
        session = ArchitectSession("stage-test-3")
        result = session.design(
            DesignBrief(prompt="住宅", use_llm=False))
        self.assertEqual(result.version, 1)
        self.assertEqual(len(session.snapshots), 1)
        self.assertTrue(result.scene.scene_name)


class TestPlanSingleBuildingStage(unittest.TestCase):
    def test_design_calls_stage_and_wording_lives_there(self):
        design_src = inspect.getsource(ArchitectSession.design)
        stage_src = inspect.getsource(
            ArchitectSession._plan_single_building)
        self.assertIn("_plan_single_building(", design_src)
        self.assertTrue(design_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertFalse(stage_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertNotIn("example program; only", design_src)
        self.assertIn("example program; only", stage_src)
        self.assertIn("solve_typology(", stage_src)
        self.assertIn("compile_typology_hybrid(", stage_src)

    def test_rule_stage_returns_named_tracking_defaults(self):
        session = ArchitectSession("stage-test")
        brief = DesignBrief(prompt="住宅", use_llm=False)
        decision = plan_from_brief(brief)
        degs = []
        out = session._plan_single_building(
            brief, decision, degs, None, "caller-stated",
            "balanced")
        self.assertTrue(out["scene"].scene_name)
        self.assertIsInstance(out["metrics_summary"], dict)
        self.assertFalse(out["_llm_consulted"])
        self.assertFalse(out["_llm_attempt_failed"])
        self.assertEqual(out["_llm_gap_texts"], [])
        self.assertIsNone(out["_llm_program_room_ids"])
        # Entrance resolved from the program, named as such.
        self.assertIsNotNone(out["entrance_for_strategy"])
        self.assertEqual(out["entrance_source"],
                         "program entrance edge")

    def test_caller_entrance_kept_named_caller_stated(self):
        session = ArchitectSession("stage-test")
        brief = DesignBrief(prompt="住宅", use_llm=False,
                            entrance_edge="south")
        decision = plan_from_brief(brief)
        out = session._plan_single_building(
            brief, decision, [], "south", "caller-stated",
            "balanced")
        self.assertEqual(out["entrance_for_strategy"], "south")
        self.assertEqual(out["entrance_source"], "caller-stated")


class TestPlanMasterplanStage(unittest.TestCase):
    def test_design_calls_stage_and_wording_lives_there(self):
        design_src = inspect.getsource(ArchitectSession.design)
        stage_src = inspect.getsource(
            ArchitectSession._plan_masterplan)
        self.assertIn("_plan_masterplan(", design_src)
        self.assertTrue(design_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertFalse(stage_src.startswith(
            "    @_serialized_by_instance_lock"))
        self.assertNotIn("fixed 4-building", design_src)
        self.assertIn("fixed 4-building", stage_src)
        self.assertIn("solve_masterplan(", stage_src)
        self.assertIn("compile_masterplan_hybrid(", stage_src)

    def test_rule_stage_returns_named_tracking_defaults(self):
        session = ArchitectSession("stage-test")
        brief = DesignBrief(prompt="建筑群", use_llm=False)
        decision = plan_from_brief(brief)
        self.assertTrue(decision.is_masterplan)
        degs = []
        out = session._plan_masterplan(brief, decision, degs)
        self.assertTrue(out["scene"].scene_name)
        self.assertIsInstance(out["metrics_summary"], dict)
        self.assertFalse(out["_llm_consulted"])
        self.assertFalse(out["_llm_attempt_failed"])
        self.assertEqual(out["_llm_gap_texts"], [])
        self.assertIsNone(out["_llm_composition_layout"])
        self.assertIsNone(out["_llm_composition_building_names"])
        # Fixed composition is named, never implied.
        self.assertTrue(any("fixed 4-building" in a
                            for a in decision.assumptions))

    def test_masterplan_design_end_to_end(self):
        session = ArchitectSession("stage-test-mp")
        result = session.design(
            DesignBrief(prompt="建筑群", use_llm=False))
        self.assertTrue(result.decision.is_masterplan)
        self.assertEqual(result.version, 1)
        self.assertTrue(result.scene.scene_name)


if __name__ == "__main__":
    unittest.main()
