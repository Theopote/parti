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
