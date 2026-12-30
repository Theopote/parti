"""Increment 91: site strategies injected into the LLM prompt.

Candidate f②: the increment-86 strategy receipt was post-hoc only.
Now strategy_brief renders proposed/conflict/blocked separately
with basis + not_claimed, build_messages carries it, and the
architect session records exactly what was supplied -- including
that a rule-planner fallback did not consume it.
"""
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.examples import house
from parti.llm import (CapabilityGap, GapKind, LlmConfigError,
                       build_messages)
from parti.site import NeighborBuilding, Setbacks, SiteContext
from parti.site_strategy import (derive_site_strategies,
                                site_strategy_disposition_receipt,
                                strategy_brief)

SOUTH_TOWER = NeighborBuilding("SouthTower", 5, -20, 15, -6, 30)


def _ctx():
    return SiteContext(
        20, 16, setbacks=Setbacks(south=4, north=1, east=1, west=1),
        street_edges=("south",), preferred_main_orientation="S",
        max_coverage=0.5)


class TestStrategyBrief(unittest.TestCase):
    def test_groups_statuses_and_keeps_basis_not_claimed(self):
        r = derive_site_strategies(
            _ctx(), neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S")
        brief = strategy_brief(r)
        for header in ("PROPOSED (", "CONFLICT (", "BLOCKED ("):
            self.assertIn(header, brief)
        self.assertIn("[borrow_view_s_blocked]", brief)
        self.assertIn("basis (", brief)
        self.assertIn("not_claimed:", brief)
        # Conflict/blocked discipline is in the brief itself.
        self.assertIn("capability_gaps", brief)
        self.assertIn("instead of inventing the fact", brief)
        self.assertNotIn("score", brief.lower().split("inputs:")[0])

    def test_brief_rejects_non_result(self):
        with self.assertRaises(ValueError):
            strategy_brief({"strategies": []})

    def test_build_messages_carries_and_refuses_empty(self):
        msgs = build_messages("一栋住宅",
                              site_strategy_context="STRATEGIES")
        self.assertIn("STRATEGIES", msgs[0]["content"])
        self.assertIn("name the strategy id", msgs[0]["content"])
        with self.assertRaises(ValueError):
            build_messages("一栋住宅", site_strategy_context="  ")


class TestArchitectPromptReceipt(unittest.TestCase):
    def _design(self, brief, side_effect=None, gaps=None):
        captured = {}

        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            captured["site_strategy_context"] = site_strategy_context
            captured["style_context"] = style_context
            captured["iteration_context"] = iteration_context
            captured["parti_decision_context"] = parti_decision_context
            if side_effect is not None:
                raise side_effect
            return house(), list(gaps or [])

        s = ArchitectSession("t91")
        with mock.patch.object(agent, "translate_description", fake):
            result = s.design(brief)
        return result, captured

    def test_site_context_supplied_and_recorded(self):
        r, captured = self._design(DesignBrief(
            prompt="一栋住宅", use_llm=True, site_context=_ctx(),
            site_neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S"))
        self.assertIn("[borrow_view_s_blocked]",
                      captured["site_strategy_context"])
        receipt = r.decision.site_strategy_prompt
        self.assertTrue(receipt["supplied_to_llm_prompt"])
        self.assertEqual(receipt["chars"],
                         len(captured["site_strategy_context"]))
        self.assertIn("borrow_view_s_blocked",
                      receipt["strategy_ids_by_status"]["conflict"])
        self.assertEqual(receipt["entrance_source"], "caller-stated")
        self.assertTrue(any("supplied to the LLM prompt" in a
                            for a in r.decision.assumptions))
        # Final receipt still derived and present alongside.
        self.assertIsNotNone(r.decision.site_strategies)

    def test_no_site_context_named_not_invented(self):
        r, captured = self._design(DesignBrief(
            prompt="一栋住宅", use_llm=True))
        self.assertIsNone(captured["site_strategy_context"])
        self.assertIsNone(r.decision.site_strategy_prompt)
        self.assertIsNone(captured["iteration_context"])
        self.assertIsNone(r.decision.iteration_context_prompt)
        self.assertTrue(any("no site-strategy context" in a
                            for a in r.decision.assumptions))

    def test_llm_failure_fallback_did_not_consume(self):
        r, captured = self._design(
            DesignBrief(prompt="一栋住宅", use_llm=True,
                        site_context=_ctx(),
                        site_neighbors=[SOUTH_TOWER],
                        view_compass="S"),
            side_effect=LlmConfigError("no key"))
        self.assertEqual(r.decision.source, "rule_planner")
        self.assertIsNotNone(captured["site_strategy_context"])
        self.assertFalse(
            r.decision.site_strategy_prompt["consumed_by_fallback"])
        # Entrance was not caller-stated: named as such, not
        # silently filled from the fallback program pre-LLM.
        self.assertEqual(
            r.decision.site_strategy_prompt["entrance_source"],
            "not stated before LLM call")
        self.assertTrue(any("did not" in a and "consume" in a
                            for a in r.decision.assumptions))


class TestSiteStrategyDisposition(unittest.TestCase):
    """Increment 99: conflict/blocked disposition receipt."""

    def _entries(self):
        r = derive_site_strategies(
            _ctx(), neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S", terrain_drop_m=1.2)
        return r.strategies

    def test_named_unnamed_and_proposed_uncounted(self):
        entries = self._entries()
        hard = [e for e in entries if e.status != "proposed"]
        self.assertEqual(len(hard), 3)  # 2 conflict + 1 blocked
        named = site_strategy_disposition_receipt(
            entries, [f"靠 {hard[0].id} 取舍，选南向"],
            consulted=True, basis="test")
        self.assertEqual(named["counts"], {
            "addressed_by_name": 1,
            "unresolved_not_addressed": 2,
            "not_consulted": 0})
        # Proposed listed separately, never in the three states.
        self.assertEqual(
            len(named["proposed_ids_not_required_to_name"]),
            len(entries) - 3)
        self.assertIn("not proof it was ignored", named["note"])
        cold = site_strategy_disposition_receipt(
            entries, [], consulted=False, basis="rule")
        self.assertEqual(cold["counts"]["not_consulted"], 3)
        self.assertFalse(cold["planner_consulted"])

    def test_duplicate_and_unknown_status_rejected(self):
        entries = self._entries()
        with self.assertRaises(ValueError):
            site_strategy_disposition_receipt(
                entries + entries[:1], [], consulted=True,
                basis="test")
        with self.assertRaises(ValueError):
            site_strategy_disposition_receipt(
                [{"id": "x", "status": "maybe"}], [],
                consulted=True, basis="test")

    def test_architect_fake_llm_named_vs_not(self):
        brief = DesignBrief(
            prompt="一栋住宅", use_llm=True, site_context=_ctx(),
            site_neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S", terrain_drop_m=1.2)
        gap = CapabilityGap(
            GapKind.AMBIGUOUS, "一栋住宅",
            "borrow_view_s_blocked：借景被挡，改东向开口")
        r, _ = TestArchitectPromptReceipt()._design(
            brief, gaps=[gap])
        disp = r.decision.site_strategy_disposition
        self.assertEqual(disp["counts"], {
            "addressed_by_name": 1,
            "unresolved_not_addressed": 2,
            "not_consulted": 0})
        self.assertEqual(
            disp["basis"],
            "llm_capability_gaps_checked_for_strategy_id")
        r2, _ = TestArchitectPromptReceipt()._design(brief)
        self.assertEqual(
            r2.decision.site_strategy_disposition["counts"], {
                "addressed_by_name": 0,
                "unresolved_not_addressed": 3,
                "not_consulted": 0})

    def test_architect_rule_fallback_and_no_site(self):
        # Rule round: final entries enumerated not_consulted.
        r = ArchitectSession("t99-rule").design(DesignBrief(
            prompt="一栋住宅", use_llm=False, site_context=_ctx(),
            site_neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S", terrain_drop_m=1.2))
        disp = r.decision.site_strategy_disposition
        self.assertEqual(disp["counts"]["not_consulted"], 3)
        self.assertEqual(disp["basis"],
                         "rule_planner_llm_not_consulted")
        # Fallback: brief reached attempted call only.
        r2, _ = TestArchitectPromptReceipt()._design(
            DesignBrief(prompt="一栋住宅", use_llm=True,
                        site_context=_ctx(),
                        site_neighbors=[SOUTH_TOWER],
                        entrance_edge="south", view_compass="S",
                        terrain_drop_m=1.2),
            side_effect=LlmConfigError("no key"))
        disp2 = r2.decision.site_strategy_disposition
        self.assertEqual(disp2["counts"]["not_consulted"], 3)
        self.assertIn("did_not_consume", disp2["basis"])
        # No site context: empty receipt, basis named, no invention.
        r3, _ = TestArchitectPromptReceipt()._design(
            DesignBrief(prompt="一栋住宅", use_llm=True))
        disp3 = r3.decision.site_strategy_disposition
        self.assertEqual(disp3["entries"], [])
        self.assertEqual(
            disp3["basis"],
            "no_site_context_no_strategies_supplied")
        self.assertFalse(disp3["planner_consulted"])


if __name__ == "__main__":
    unittest.main()
