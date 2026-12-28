"""Increment 125: L1-L4 labels + PenaltyCode vocabulary.

Labels and names only: no layer gate/roll-up, no deductions.
"""
import unittest

from parti.aesthetic_taxonomy import (
    AESTHETIC_CHECK_LAYERS, DIMENSION_LAYERS, LAYERS, PENALTY_CODES,
    dimension_layer, group_dimensions_by_layer,
    penalty_code_vocabulary)
from parti.critique_pipeline import (
    CRITIQUE_DIMENSIONS, run_architectural_critique)


class TaxonomyCompletenessTest(unittest.TestCase):
    def test_every_critique_dimension_has_exactly_one_layer(self):
        self.assertEqual(set(DIMENSION_LAYERS),
                         set(CRITIQUE_DIMENSIONS))
        for row in DIMENSION_LAYERS.values():
            self.assertIn(row["layer"], LAYERS)
            self.assertNotIn(
                row["layer"],
                row["secondary_aspects_named_not_counted"])

    def test_unknown_dimension_is_named_error_not_default(self):
        with self.assertRaises(ValueError) as ctx:
            dimension_layer("vibes")
        self.assertIn("vibes", str(ctx.exception))

    def test_aesthetic_checks_labelled_with_known_codes(self):
        self.assertEqual(
            set(AESTHETIC_CHECK_LAYERS),
            {"homogeneous_facade_run_m", "facade_depth_planes",
             "facade_material_share",
             "ground_floor_height_ratio", "facade_closure",
             # Increment 127 added entry_readability,
             # 128 uv_module_scale, 129 facade_material_count.
             "entry_readability", "uv_module_scale",
             "facade_material_count"})
        for row in AESTHETIC_CHECK_LAYERS.values():
            self.assertIn(row["layer"], LAYERS)
            if row["penalty_code"] is not None:
                self.assertIn(row["penalty_code"], PENALTY_CODES)


class GroupingTest(unittest.TestCase):
    def test_grouping_counts_each_dimension_once_no_rollup(self):
        report = run_architectural_critique(
            "s", "scene", "bar", "neo_chinese")
        grouped = report.dimension_layers
        self.assertEqual(grouped["dimension_count"],
                         len(CRITIQUE_DIMENSIONS))
        members = [m for layer in grouped["layers"].values()
                   for m in layer["members"]]
        self.assertEqual(len(members), len(CRITIQUE_DIMENSIONS))
        self.assertEqual(
            {m["dimension"] for m in members},
            set(CRITIQUE_DIMENSIONS))
        # Member statuses verbatim; no layer status/score/gate.
        by_dim = {d.dimension: d.status
                  for d in report.dimensions}
        for m in members:
            self.assertEqual(m["status"], by_dim[m["dimension"]])
        for layer in grouped["layers"].values():
            self.assertNotIn("status", layer)
            self.assertNotIn("score", layer)
            self.assertIn("label only", layer["gate_semantics"])
        self.assertIn("dimension_layers", report.to_dict())
        self.assertNotIn("overall_score", report.to_dict())

    def test_duplicate_dimension_rejected_not_double_counted(self):
        dims = [{"dimension": "massing_proportion",
                 "status": "strong"}] * 2
        with self.assertRaises(ValueError):
            group_dimensions_by_layer(dims)

    def test_empty_layer_still_named_with_zero_members(self):
        grouped = group_dimensions_by_layer(
            [{"dimension": "circulation_logic",
              "status": "strong"}])
        self.assertEqual(
            grouped["layers"]["L4"]["member_count"], 0)
        self.assertEqual(grouped["dimension_count"], 1)


class PenaltyCodeVocabularyTest(unittest.TestCase):
    def test_six_codes_no_deduction_values_anywhere(self):
        vocab = penalty_code_vocabulary()
        self.assertEqual(
            set(vocab["codes"]),
            {"FLOATING_ELEMENT", "MISSING_CLOSURE", "FLAT_FACADE",
             "MATERIAL_OVERLOAD", "WEAK_ENTRY", "UV_SCALE"})
        for row in vocab["codes"].values():
            self.assertIn(row["layer"], LAYERS)
            for banned in ("deduction", "points", "weight",
                           "score"):
                self.assertNotIn(banned, row)

    def test_unchecked_codes_say_so_by_name(self):
        # Increment 126 moved MISSING_CLOSURE, increment
        # 127 WEAK_ENTRY and increment 128 UV_SCALE to
        # partially covered (facade_closure /
        # entry_readability / uv_module_scale checks); no
        # code remains unchecked, and none claims full
        # coverage.
        for code in ("FLOATING_ELEMENT", "FLAT_FACADE",
                     "MATERIAL_OVERLOAD", "MISSING_CLOSURE",
                     "WEAK_ENTRY", "UV_SCALE"):
            self.assertEqual(PENALTY_CODES[code]["coverage"],
                             "partially_covered_named", code)


class AestheticReceiptLabelsTest(unittest.TestCase):
    def test_receipt_checks_carry_layer_and_code(self):
        from parti.aesthetic_checks import aesthetic_checks_receipt
        from parti.examples import office_two_floor
        from parti.hybrid_compiler import compile_typology_hybrid
        from parti.style import PRESETS
        from parti.typology import solve_typology
        plan = solve_typology(office_two_floor(), typology="bar",
                              seed=0)
        scene = compile_typology_hybrid(plan, PRESETS["plain"])
        receipt = aesthetic_checks_receipt(scene)
        for name, row in receipt["checks"].items():
            label = AESTHETIC_CHECK_LAYERS[name]
            self.assertEqual(row["layer"], label["layer"], name)
            self.assertEqual(row["penalty_code"],
                             label["penalty_code"], name)


if __name__ == "__main__":
    unittest.main()
