"""Increment 92: iteration context injected into the LLM prompt.

Candidate f③: proposal_context (increment 84) and the candidate
comparison (increment 85) stopped at the decision record. Now a
trimmed brief -- partial genes intersected with the intent
subset, gap genes always in full, selected candidate plus
non-selection reasons, metrics withheld -- reaches the LLM with
a receipt, and a fallback that never consumed it says so.
"""
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.examples import house
from parti.iteration_context import (iteration_brief,
                                     partial_focus_disposition_receipt)
from parti.llm import (CapabilityGap, GapKind, LlmConfigError,
                       build_messages)

CTX = {
    "source_version": 3,
    "style_id": "neo_chinese",
    "gene_set": "chinese",
    "expressed_ids": ["courtyard_axis"],
    "partial_ids": ["roof_ridge", "lattice_screen"],
    "gap_ids": ["dougong_full"],
    "gap_policy": "gap genes are engine capability gaps",
    "proposal_ids": ["prop_deepen_roof"],
}

COMP = {
    "candidates": [
        {"candidate_id": "cand_a", "strategy": "brief_faithful",
         "axes": {"typology": "courtyard"},
         "departures_from_brief": [],
         "evaluation": {"metrics": {"area": 1}}},
        {"candidate_id": "cand_b",
         "strategy": "spatial_alternative",
         "axes": {"typology": "bar"},
         "departures_from_brief": ["typology explores bar"],
         "evaluation": {"metrics": {"area": 2}}},
    ],
    "selected_candidate_id": "cand_a",
    "selection_reason": None,
    "selection_reason_source": "not_provided",
    "non_selection_reasons": {
        "cand_b": "not selected by the architect; recorded, "
                  "not a system ranking"},
}


class TestIterationBrief(unittest.TestCase):
    def test_partial_trimmed_to_intent_subset_gap_never(self):
        brief, receipt = iteration_brief(
            CTX, None, current_style_id="neo_chinese",
            selected_gene_ids=["roof_ridge", "courtyard_axis"])
        pc = receipt["proposal_context"]
        self.assertEqual(pc["partial_focus_ids"], ["roof_ridge"])
        self.assertEqual(pc["partial_withheld_ids"],
                         ["lattice_screen"])
        # Withheld is named in the brief, gap is in full, and
        # expressed ids are trimmed to a count.
        self.assertIn("lattice_screen", brief)
        self.assertIn("withheld", brief)
        self.assertIn("dougong_full", brief)
        self.assertNotIn("courtyard_axis", brief)
        self.assertEqual(
            pc["expressed_ids_withheld_from_prompt"],
            ["courtyard_axis"])
        self.assertEqual(receipt["chars"], len(brief))

    def test_style_change_carried_not_applied(self):
        brief, receipt = iteration_brief(
            CTX, None, current_style_id="kyoto_machiya",
            selected_gene_ids=["roof_ridge"])
        pc = receipt["proposal_context"]
        self.assertFalse(pc["applied"])
        self.assertEqual(pc["partial_focus_ids"], [])
        self.assertIn("do not apply", brief)
        self.assertNotIn("roof_ridge", brief)

    def test_candidate_selection_without_invented_reason(self):
        brief, receipt = iteration_brief(
            None, COMP, current_style_id="neo_chinese")
        self.assertIn("cand_a", brief)
        self.assertIn("not_provided", brief)
        self.assertIn("do not invent one", brief)
        self.assertIn("not a system ranking", brief)
        cc = receipt["candidate_comparison"]
        self.assertEqual(cc["non_selected_ids"], ["cand_b"])
        self.assertTrue(
            cc["evaluation_metrics_withheld_from_prompt"])

    def test_carried_selection_named_as_carried(self):
        # Increment 95: a selection from an earlier round must
        # not render as a fresh choice.
        brief, receipt = iteration_brief(
            None, COMP, current_style_id="neo_chinese",
            candidate_source={
                "origin": "carried_from_session",
                "source_version": 2,
                "selected_candidate_id": "cand_a"})
        self.assertIn("in version 2", brief)
        self.assertIn("no new selection was made", brief)
        cc = receipt["candidate_comparison"]
        self.assertEqual(cc["origin"], "carried_from_session")
        self.assertEqual(cc["source_version"], 2)

    def test_neither_source_and_malformed_refused(self):
        self.assertEqual(
            iteration_brief(None, None,
                            current_style_id="plain"),
            (None, None))
        with self.assertRaises(ValueError):
            iteration_brief({"partial_ids": "roof"}, None,
                            current_style_id="neo_chinese")
        bad = dict(COMP, selected_candidate_id="cand_z")
        with self.assertRaises(ValueError):
            iteration_brief(None, bad,
                            current_style_id="neo_chinese")

    def test_build_messages_carries_and_refuses_empty(self):
        msgs = build_messages("深化住宅",
                              iteration_context="ITER")
        self.assertIn("ITER", msgs[0]["content"])
        self.assertIn("never fake a gap gene",
                      msgs[0]["content"])
        with self.assertRaises(ValueError):
            build_messages("深化住宅", iteration_context=" ")


class TestArchitectIterationReceipt(unittest.TestCase):
    def _fake(self, captured, side_effect=None):
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            captured["iteration_context"] = iteration_context
            if side_effect is not None:
                raise side_effect
            return house(), []
        return fake

    def test_second_design_supplies_trimmed_audit(self):
        s = ArchitectSession("t92")
        r1 = s.design(DesignBrief(prompt="新中式合院住宅",
                                  use_llm=False))
        captured = {}
        with mock.patch.object(agent, "translate_description",
                               self._fake(captured)):
            r2 = s.design(DesignBrief(
                prompt="新中式合院住宅再深化", use_llm=True))
        brief = captured["iteration_context"]
        self.assertIsNotNone(brief)
        receipt = r2.decision.iteration_context_prompt
        self.assertEqual(receipt["sources"],
                         ["proposal_context"])
        pc = receipt["proposal_context"]
        partial = [g["id"] for g in
                   r1.decision.gene_audit["partial"]]
        self.assertEqual(
            sorted(pc["partial_focus_ids"]
                   + pc["partial_withheld_ids"]),
            sorted(partial))
        for gid in pc["gap_ids"]:
            self.assertIn(gid, brief)
        self.assertEqual(receipt["chars"], len(brief))
        log = [e for e in s.design_log
               if e["event"] == "design"][-1]
        self.assertEqual(log["iteration_context_prompt"],
                         receipt)

    def test_first_design_named_no_context(self):
        s = ArchitectSession("t92-first")
        captured = {}
        with mock.patch.object(agent, "translate_description",
                               self._fake(captured)):
            r = s.design(DesignBrief(prompt="一栋住宅",
                                     use_llm=True))
        self.assertIsNone(captured["iteration_context"])
        self.assertIsNone(r.decision.iteration_context_prompt)
        self.assertTrue(any("no iteration context" in a
                            for a in r.decision.assumptions))

    def test_candidate_selection_reaches_prompt(self):
        s = ArchitectSession("t92-cand")
        captured = {}
        with mock.patch.object(agent, "translate_description",
                               self._fake(captured)):
            out = s.design_candidates(
                DesignBrief(prompt="新中式合院住宅",
                            use_llm=True),
                selected_candidate_id="cand_b_spatial_alternative")
        self.assertEqual(out["status"], "selected")
        brief = captured["iteration_context"]
        self.assertIn("cand_b_spatial_alternative", brief)
        self.assertIn("cand_a_brief_faithful", brief)
        receipt = out["result"].decision.iteration_context_prompt
        self.assertEqual(receipt["sources"],
                         ["candidate_comparison"])

    def test_llm_failure_fallback_did_not_consume(self):
        s = ArchitectSession("t92-fallback")
        s.design(DesignBrief(prompt="新中式合院住宅",
                             use_llm=False))
        captured = {}
        with mock.patch.object(
                agent, "translate_description",
                self._fake(captured,
                           side_effect=LlmConfigError("no key"))):
            r = s.design(DesignBrief(prompt="新中式合院住宅深化",
                                     use_llm=True))
        self.assertEqual(r.decision.source, "rule_planner")
        self.assertIsNotNone(captured["iteration_context"])
        self.assertFalse(
            r.decision.iteration_context_prompt[
                "consumed_by_fallback"])


class TestCandidateSelectionCarry(unittest.TestCase):
    """Increment 95: selection is session memory.

    Before this, candidate_comparison stopped at the selected
    round; the following deepening round carried none, so the
    LLM never saw why the candidate was picked.
    """

    def test_carried_into_following_round_llm_prompt(self):
        s = ArchitectSession("t95-carry")
        out = s.design_candidates(
            DesignBrief(prompt="新中式合院住宅", use_llm=False),
            selected_candidate_id="cand_b_spatial_alternative",
            selection_reason="采光优先")
        self.assertEqual(
            out["result"].decision.candidate_comparison_source,
            {"origin": "selected_this_round", "source_version": 1,
             "selected_candidate_id":
                 "cand_b_spatial_alternative"})
        captured = {}

        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            captured["iteration_context"] = iteration_context
            return house(), []

        with mock.patch.object(agent, "translate_description",
                               fake):
            r2 = s.design(DesignBrief(
                prompt="新中式合院住宅再深化", use_llm=True))
        src = r2.decision.candidate_comparison_source
        self.assertEqual(src["origin"], "carried_from_session")
        self.assertEqual(src["source_version"], 1)
        brief = captured["iteration_context"]
        self.assertIn("cand_b_spatial_alternative", brief)
        self.assertIn("采光优先", brief)
        self.assertIn("cand_a_brief_faithful", brief)
        self.assertIn("no new selection was made", brief)
        receipt = r2.decision.iteration_context_prompt
        self.assertEqual(receipt["sources"],
                         ["proposal_context",
                          "candidate_comparison"])
        self.assertEqual(
            receipt["candidate_comparison"]["origin"],
            "carried_from_session")
        self.assertTrue(any(
            "carried from version 1" in a
            for a in r2.decision.assumptions))

    def test_new_selection_supersedes_rollback_clears(self):
        s = ArchitectSession("t95-supersede")
        s.design(DesignBrief(prompt="住宅", use_llm=False))
        s.design_candidates(
            DesignBrief(prompt="新中式合院住宅", use_llm=False),
            selected_candidate_id="cand_a_brief_faithful")
        r = s.design(DesignBrief(prompt="新中式合院住宅深化",
                                 use_llm=False))
        self.assertEqual(
            r.decision.candidate_comparison_source[
                "selected_candidate_id"],
            "cand_a_brief_faithful")
        self.assertEqual(
            r.decision.candidate_comparison_source[
                "source_version"], 2)
        s.design_candidates(
            DesignBrief(prompt="新中式合院住宅", use_llm=False),
            selected_candidate_id="cand_c_compact_contrast")
        r = s.design(DesignBrief(prompt="新中式合院住宅再深化",
                                 use_llm=False))
        self.assertEqual(
            r.decision.candidate_comparison_source[
                "selected_candidate_id"],
            "cand_c_compact_contrast")
        self.assertEqual(
            r.decision.candidate_comparison_source[
                "source_version"], 4)
        # Rollback past every selection clears the carry; the
        # newest selection must not leak into the rewound
        # timeline.
        rb = s.rollback(1)
        self.assertIsNone(rb.decision.candidate_comparison)
        self.assertIsNone(
            rb.decision.candidate_comparison_source)
        r = s.design(DesignBrief(prompt="住宅", use_llm=False))
        self.assertIsNone(r.decision.candidate_comparison)


class TestPartialFocusDisposition(unittest.TestCase):
    """Increment 100: naming is the not-deepened signal here,
    and unnamed is deepened-or-ignored indistinguishable --
    gene capability is a static gene-set classification, so
    no deepening is credited without evidence."""

    def test_receipt_three_states_and_uncounted_lists(self):
        r = partial_focus_disposition_receipt(
            ["roof_ridge", "lattice_screen"],
            ["cannot deepen roof_ridge this round"],
            consulted=True, basis="b",
            withheld_ids=["w1"], not_applied_ids=["n1"],
            gap_ids=["dougong_full"])
        self.assertEqual(r["counts"], {
            "named_in_capability_gaps": 1,
            "unnamed_no_evidence": 1,
            "not_consulted": 0})
        self.assertEqual(
            r["partial_withheld_ids_not_counted"], ["w1"])
        self.assertEqual(
            r["partial_not_applied_ids_not_counted"], ["n1"])
        self.assertEqual(r["gap_ids_not_counted"],
                         ["dougong_full"])
        self.assertIn("static", r["note"])
        r2 = partial_focus_disposition_receipt(
            ["roof_ridge"], ["roof_ridge"],
            consulted=False, basis="rule")
        self.assertEqual(r2["counts"]["not_consulted"], 1)
        with self.assertRaises(ValueError):
            partial_focus_disposition_receipt(
                ["a", "a"], [], consulted=True, basis="b")

    def _session_with_partial(self):
        s = ArchitectSession("t100")
        r1 = s.design(DesignBrief(prompt="新中式合院住宅",
                                  use_llm=False))
        partial = [g["id"] for g in
                   r1.decision.gene_audit["partial"]]
        self.assertTrue(partial)
        # First round: no previous audit, empty receipt named.
        d1 = r1.decision.partial_focus_disposition
        self.assertEqual(sum(d1["counts"].values()), 0)
        self.assertEqual(
            d1["basis"],
            "no_previous_gene_audit_no_partial_focus")
        return s, partial

    def test_llm_unnamed_is_no_evidence_not_deepened(self):
        s, partial = self._session_with_partial()
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            self.assertIn("does not belong in capability_gaps",
                          iteration_context)
            return house(), []
        with mock.patch.object(agent, "translate_description",
                               fake):
            r2 = s.design(DesignBrief(
                prompt="新中式合院住宅再深化", use_llm=True))
        d = r2.decision.partial_focus_disposition
        focus = r2.decision.iteration_context_prompt[
            "proposal_context"]["partial_focus_ids"]
        self.assertEqual(d["counts"]["unnamed_no_evidence"],
                         len(focus))
        self.assertEqual(
            d["counts"]["named_in_capability_gaps"], 0)
        self.assertEqual(
            sorted(d["partial_withheld_ids_not_counted"]
                   + focus), sorted(partial))
        log = [e for e in s.design_log
               if e["event"] == "design"][-1]
        self.assertEqual(log["partial_focus_disposition"], d)

    def test_llm_naming_partial_is_not_deepened_signal(self):
        s, partial = self._session_with_partial()
        gaps = [CapabilityGap(
            GapKind.UNSUPPORTED_FEATURE, "深化",
            f"cannot deepen {gid} this round")
            for gid in partial]
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            return house(), gaps
        with mock.patch.object(agent, "translate_description",
                               fake):
            r2 = s.design(DesignBrief(
                prompt="新中式合院住宅再深化", use_llm=True))
        d = r2.decision.partial_focus_disposition
        focus = r2.decision.iteration_context_prompt[
            "proposal_context"]["partial_focus_ids"]
        self.assertEqual(
            d["counts"]["named_in_capability_gaps"], len(focus))
        self.assertEqual(d["counts"]["unnamed_no_evidence"], 0)

    def test_rule_and_fallback_not_consulted(self):
        s, partial = self._session_with_partial()
        r2 = s.design(DesignBrief(prompt="新中式合院住宅再深化",
                                  use_llm=False))
        d = r2.decision.partial_focus_disposition
        # Rule round enumerates the previous partial genes
        # untrimmed: no prompt trimming ever happened.
        self.assertEqual(d["counts"]["not_consulted"],
                         len(partial))
        self.assertEqual(
            d["basis"], "rule_planner_llm_not_consulted")
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            raise LlmConfigError("no key")
        with mock.patch.object(agent, "translate_description",
                               fake):
            r3 = s.design(DesignBrief(
                prompt="新中式合院住宅再深化", use_llm=True))
        d3 = r3.decision.partial_focus_disposition
        focus = r3.decision.iteration_context_prompt[
            "proposal_context"]["partial_focus_ids"]
        self.assertEqual(d3["counts"]["not_consulted"],
                         len(focus))
        self.assertIn("did_not_consume_iteration_context",
                      d3["basis"])


if __name__ == "__main__":
    unittest.main()
