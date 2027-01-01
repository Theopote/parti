"""Design stages submodule extraction (increment 222).

The session-context carry stage, the disposition receipt stage
and their sole helper ``_attach_site_strategies`` moved verbatim
from ``parti.architect_agent`` to ``parti.design_stages`` as
``DesignStagesMixin``. ``ArchitectSession`` inherits the mixin and
``architect_agent`` re-exports the helper, so existing calls keep
working; the dependency is one-way (no runtime import back into
``architect_agent``). Behaviour and receipt wording are unchanged.
"""
import ast
import pathlib
import unittest

import parti.architect_agent as agent
import parti.design_stages as stages
from parti.architect_agent import (ArchitectSession, DesignBrief,
                                   plan_from_brief)

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DesignStagesModuleTests(unittest.TestCase):
    def test_mixin_in_mro_and_methods_live_in_stages(self):
        self.assertIn(stages.DesignStagesMixin,
                      ArchitectSession.__mro__)
        for name in ("_carry_session_context",
                     "_build_disposition_receipts"):
            fn = getattr(ArchitectSession, name)
            self.assertEqual(fn.__module__, "parti.design_stages",
                             name)
            self.assertTrue(
                fn.__qualname__.startswith("DesignStagesMixin."),
                name)
        self.assertIs(agent._attach_site_strategies,
                      stages.attach_site_strategies)
        self.assertIs(stages._attach_site_strategies,
                      stages.attach_site_strategies)
        self.assertIs(agent.DesignStagesMixin,
                      stages.DesignStagesMixin)

    def test_no_runtime_import_back_into_architect_agent(self):
        tree = ast.parse(
            (ROOT / "parti" / "design_stages.py").read_text(
                encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.If):
                continue  # TYPE_CHECKING annotation imports only
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                self.assertNotIn("architect_agent",
                                 ast.dump(node))

    def test_methods_not_redefined_in_architect_agent(self):
        tree = ast.parse(
            (ROOT / "parti" / "architect_agent.py").read_text(
                encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.ClassDef)
                    and node.name == "ArchitectSession"):
                defined = {item.name for item in node.body
                           if isinstance(item, ast.FunctionDef)}
                self.assertNotIn("_carry_session_context", defined)
                self.assertNotIn("_build_disposition_receipts",
                                 defined)
                bases = [ast.dump(base) for base in node.bases]
                self.assertTrue(
                    any("DesignStagesMixin" in base
                        for base in bases), bases)
                return
        self.fail("ArchitectSession not found")

    def test_disposition_stage_bases_unchanged(self):
        session = ArchitectSession("stage-module-test")
        brief = DesignBrief(prompt="住宅")
        decision = plan_from_brief(brief)
        session._build_disposition_receipts(
            brief, decision, [], None, "caller-stated",
            False, False, [], None, None, None)
        self.assertEqual(
            decision.site_strategy_disposition["basis"],
            "no_site_context_no_strategies_supplied")
        self.assertEqual(
            decision.conflict_disposition["basis"],
            "rule_planner_llm_not_consulted")
        self.assertEqual(
            decision.partial_focus_disposition["basis"],
            "no_previous_gene_audit_no_partial_focus")

    def test_orphan_site_facts_still_named_not_used(self):
        brief = DesignBrief(prompt="住宅", view_compass="south")
        decision = plan_from_brief(brief)
        degs = []
        stages.attach_site_strategies(
            brief, decision, degs, None, "caller-stated")
        self.assertEqual(len(degs), 1)
        self.assertEqual(degs[0].kind, "capability_gap")
        self.assertIn("view_compass", degs[0].detail)
        self.assertIn("not used", degs[0].detail)
        self.assertTrue(any("view_compass" in note
                            for note in decision.assumptions))


if __name__ == "__main__":
    unittest.main()
