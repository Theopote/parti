"""Increment 89: intent-scoped gene retrieval.

Pins: subset not full set, matched terms on the receipt, withheld
genes named, dimension coverage invariant, generic-term filter,
coverage fallback named as fallback, conflict proposals unresolved
and never auto-arbitrated, declared conflicts force-included past
the cap, unknown declared ids refused, no-gene style returns None
(never borrowed genes), architect decision record carries the
selection, and the server handler's validation.
"""
import unittest
from unittest import mock

from parti.gene_retrieval import (intent_terms,
                                  select_genes_for_intent)
from parti.genes import DIMENSIONS
from parti.server import handle_gene_select_request
from parti.style_genes import gene_brief, genes_for_style


class TestRetrieval(unittest.TestCase):
    def test_terms_bigrams_and_latin(self):
        terms = intent_terms("南向采光 courtyard 的")
        self.assertIn("南向", terms)
        self.assertIn("采光", terms)
        self.assertIn("courtyard", terms)
        self.assertNotIn("的", terms)

    def test_subset_with_receipt_and_withheld_named(self):
        s = select_genes_for_intent(
            "neo_chinese", "中式院落住宅，南向采光，歇山屋顶出檐深")
        self.assertEqual(len(s.selected), 6)
        self.assertEqual(len(s.not_selected_ids), 6)
        ids = [g.id for g in s.selected]
        self.assertIn("south_orientation", ids)
        self.assertIn("roof_curve_eave", ids)
        # Every dimension keeps a voice under the invariant.
        self.assertEqual({g.dimension for g in s.selected},
                         set(DIMENSIONS))
        # Brief is shorter than the full-set brief and names the
        # withheld genes instead of dropping them silently.
        full = gene_brief(genes_for_style("neo_chinese"))
        self.assertLess(len(s.brief), len(full))
        for gid in s.not_selected_ids:
            self.assertIn(gid, s.brief)
        match = {m.gene_id: m for m in s.matches}
        self.assertIn("南向", match["south_orientation"]
                      .matched_terms)
        self.assertEqual(match["bay_grid"].reason,
                         "dimension_coverage")

    def test_intent_focus_pulls_iconic_gene(self):
        s = select_genes_for_intent(
            "kyoto_machiya", "町家格子立面，单向隐私")
        self.assertIn("koshi_lattice",
                      [g.id for g in s.selected])
        # 町家/格子 appear in over half the set: generic, named.
        self.assertIn("町家", s.generic_terms)
        self.assertTrue(any("generic" in n for n in s.notes))

    def test_no_match_is_named_coverage_fallback(self):
        s = select_genes_for_intent("classical", "xyzzy plugh")
        self.assertTrue(all(m.reason == "coverage_fallback"
                            for m in s.matches))
        self.assertTrue(any("coverage fallback" in n
                            for n in s.notes))
        self.assertEqual({g.dimension for g in s.selected},
                         set(DIMENSIONS))

    def test_no_gene_style_returns_none(self):
        self.assertIsNone(select_genes_for_intent("plain", "住宅"))

    def test_budget_refusals_are_named(self):
        with self.assertRaises(ValueError):
            select_genes_for_intent("neo_chinese", "院落",
                                    max_genes=0)
        with self.assertRaises(ValueError):
            select_genes_for_intent("neo_chinese", "院落",
                                    max_chars=100)


class TestConflictProposals(unittest.TestCase):
    def test_taboo_tension_unresolved_not_arbitrated(self):
        s = select_genes_for_intent(
            "neo_chinese", "给普通民居上庑殿顶冒充等级")
        tensions = [c for c in s.conflicts
                    if c.kind == "taboo_tension"]
        self.assertTrue(any(c.gene_ids == ("roof_hierarchy",)
                            for c in tensions))
        for c in s.conflicts:
            self.assertEqual(c.status,
                             "unresolved_requires_choice")
            self.assertFalse(c.auto_arbitrated)
            self.assertIn("ask_user", c.options)
        self.assertIn("不得静默取舍", s.brief)

    def test_shared_field_reconciliation_named(self):
        s = select_genes_for_intent(
            "neo_chinese", "给普通民居上庑殿顶冒充等级")
        shared = [c for c in s.conflicts
                  if c.kind == "shared_field_reconciliation"]
        self.assertTrue(any("ridge_ornament" in c.detail
                            for c in shared))

    def test_declared_conflict_force_included_past_cap(self):
        s = select_genes_for_intent(
            "neo_chinese", "南向采光", max_genes=2,
            declared_conflicts=[("painting_caisson",
                                 "ridge_ornament",
                                 "彩画与脊饰预算之争")])
        ids = [g.id for g in s.selected]
        self.assertIn("painting_caisson", ids)
        self.assertIn("ridge_ornament", ids)
        self.assertGreater(len(ids), 2)
        self.assertTrue(any("past" in n for n in s.notes))
        declared = [c for c in s.conflicts
                    if c.kind == "declared_conflict"]
        self.assertEqual(declared[0].detail, "彩画与脊饰预算之争")

    def test_declared_conflict_unknown_id_refused(self):
        with self.assertRaises(ValueError):
            select_genes_for_intent(
                "neo_chinese", "院落",
                declared_conflicts=[("no_such_gene",
                                     "ridge_ornament", "x")])
        with self.assertRaises(ValueError):
            select_genes_for_intent(
                "neo_chinese", "院落",
                declared_conflicts=[("ridge_ornament",
                                     "ridge_ornament", "x")])


class TestWiring(unittest.TestCase):
    def test_architect_records_selection(self):
        import parti.architect_agent as agent
        from parti.architect_agent import (ArchitectSession,
                                          DesignBrief)
        from parti.examples import house
        from parti.ir import Program, Site
        base = house()
        llm_prog = Program(
            building_type=base.building_type, rooms=list(base.rooms),
            site=Site(width_m=14.0, depth_m=12.0, max_floors=1),
            corridor_width_m=base.corridor_width_m,
            stair_core=base.stair_core)
        captured = {}

        def fake_translate(prompt, style_context=None,
                           site_strategy_context=None,
                           iteration_context=None):
            captured["style_context"] = style_context
            # Increment 91: no site_context in this brief, so no
            # site-strategy brief may be sent (None, not invented).
            captured["site_strategy_context"] = (
                site_strategy_context)
            # Increment 92: first design in the session, so no
            # iteration context may be sent either.
            captured["iteration_context"] = iteration_context
            return llm_prog, []

        s = ArchitectSession("gene-retrieval")
        with mock.patch.object(agent, "translate_description",
                               fake_translate):
            r = s.design(DesignBrief(
                prompt="京都町家格子立面住宅", use_llm=True,
                site_width_m=14.0, site_depth_m=12.0,
                max_floors=1))
        self.assertIn("koshi_lattice", captured["style_context"])
        self.assertIsNone(captured["site_strategy_context"])
        self.assertIsNone(captured["iteration_context"])
        sel = r.decision.gene_selection
        self.assertIsNotNone(sel)
        self.assertIn("koshi_lattice", sel["selected_ids"])
        self.assertTrue(sel["not_selected_ids"])
        self.assertTrue(any("intent-retrieved subset" in a
                            for a in r.decision.assumptions))

    def test_server_handler(self):
        out = handle_gene_select_request(
            {"style_id": "neo_chinese", "intent": "院落南向采光"})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(len(out["selection"]["selected_ids"]), 6)
        out = handle_gene_select_request(
            {"style_id": "plain", "intent": "住宅"})
        self.assertIsNone(out["selection"])
        self.assertIn("no gene set", out["reason"])
        with self.assertRaises(ValueError):
            handle_gene_select_request({"intent": "院落"})
        with self.assertRaises(ValueError):
            handle_gene_select_request(
                {"style_id": "nope", "intent": "院落"})
        with self.assertRaises(ValueError):
            handle_gene_select_request(
                {"style_id": "neo_chinese", "intent": "院落",
                 "bogus": 1})
        with self.assertRaises(ValueError):
            handle_gene_select_request(
                {"style_id": "neo_chinese", "intent": "院落",
                 "max_genes": True})


if __name__ == "__main__":
    unittest.main()
