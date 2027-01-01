"""Tests for Phase 2 Form Grammar IR (parti/form_grammar.py)."""
import unittest

from parti.form_grammar import (FormNode, FormRecipe,
                                cantilever_view_villa_recipe,
                                evaluate_form_recipe,
                                neo_chinese_courtyard_hall_recipe,
                                twin_tower_skybridge_recipe)


class TestFormGrammar(unittest.TestCase):
    def test_canonical_recipes_validate_and_evaluate(self):
        v = evaluate_form_recipe(cantilever_view_villa_recipe())
        self.assertTrue(v.metrics.has_non_orthogonal)
        self.assertEqual(v.metrics.void_count, 1)
        self.assertGreater(v.metrics.net_volume_m3, 0.0)
        self.assertEqual(v.degradations, [])

        t = evaluate_form_recipe(twin_tower_skybridge_recipe())
        self.assertEqual(t.metrics.solid_count, 4)
        self.assertEqual(t.metrics.max_height_m, 29.0)
        self.assertEqual(t.degradations, [])

        c = evaluate_form_recipe(neo_chinese_courtyard_hall_recipe())
        self.assertIn("hip_gable", c.metrics.roof_forms_used)
        self.assertGreater(c.metrics.void_ratio, 0.0)

    def test_height_limit_and_cantilever_degradations_named(self):
        recipe = FormRecipe(
            name="over_limit",
            style_id="high_tech",
            max_height_limit_m=10.0,
            max_cantilever_ratio=0.30,
            nodes=[
                FormNode("base", "base_mass", "podium", 0, 0, 0, 10, 10, 6, floors=2),
                FormNode("cant", "cantilever", "wing", 5, 0, 6, 10, 10, 6, floors=2, parent_id="base"),
            ],
        )
        ev = evaluate_form_recipe(recipe)
        kinds = {d.kind for d in ev.degradations}
        self.assertIn("site_overflow", kinds)
        self.assertIn("cantilever_ratio_exceeded", kinds)

    def test_recipe_level_declarations_strict(self):
        # Increment 242: negative height limit read as unset, a
        # non-positive cantilever ratio was meaningless, and a
        # cantilever without parent_id skipped the ratio check
        # silently. All named at validate(), the shared backboard
        # every entry (compile/sculpt/fitout/evaluate) passes.
        def recipe(**kw):
            nodes = kw.pop("nodes", [FormNode(
                "base", "base_mass", "main", 0, 0, 0, 10, 10, 6)])
            return FormRecipe(name=kw.pop("name", "t"),
                              style_id=kw.pop("style_id", "classical"),
                              nodes=nodes, **kw)
        for kw, fragment in (
                ({"max_height_limit_m": -5.0}, "max_height_limit_m"),
                ({"max_height_limit_m": float("inf")},
                 "max_height_limit_m"),
                ({"max_cantilever_ratio": 0.0}, "max_cantilever_ratio"),
                ({"max_cantilever_ratio": -1.0}, "max_cantilever_ratio"),
                ({"name": "  "}, "FormRecipe.name"),
                ({"style_id": ""}, "FormRecipe.style_id")):
            with self.assertRaisesRegex(ValueError, fragment):
                evaluate_form_recipe(recipe(**kw))
        # 0 height limit is the declared unset and stays legal.
        evaluate_form_recipe(recipe(max_height_limit_m=0.0))
        orphan = recipe(nodes=[
            FormNode("base", "base_mass", "main", 0, 0, 0, 10, 10, 6),
            FormNode("cant", "cantilever", "wing", 8, 0, 6, 10, 10, 3)])
        with self.assertRaisesRegex(ValueError, "cantilever requires"):
            evaluate_form_recipe(orphan)

    def test_parent_chain_cycles_named(self):
        def node(nid, parent):
            return FormNode(nid, "add_wing", "wing", 0, 0, 0, 5, 5, 3,
                            parent_id=parent)
        for nodes in ([node("a", "a")],
                      [node("a", "b"), node("b", "a")],
                      [node("a", "b"), node("b", "c"), node("c", "b")]):
            bad = FormRecipe(name="t", style_id="classical", nodes=nodes)
            self.assertTrue(any("cycles" in e for e in bad.validate()),
                            bad.validate())
        ok = FormRecipe(name="t", style_id="classical",
                        nodes=[node("a", ""), node("b", "a")])
        self.assertEqual(ok.validate(), [])

    def test_invalid_op_and_non_void_carve_rejected(self):
        bad = FormRecipe(
            name="bad",
            style_id="plain",
            nodes=[FormNode("n1", "carve_court", "void", 0, 0, 0, 5, 5, 3, is_void=False)],
        )
        with self.assertRaises(ValueError):
            evaluate_form_recipe(bad)


if __name__ == "__main__":
    unittest.main()
