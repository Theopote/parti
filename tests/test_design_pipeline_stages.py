"""design() pipeline stages (architecture queue P1-2).

Increment 185 extracts the first stage verbatim:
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


if __name__ == "__main__":
    unittest.main()
