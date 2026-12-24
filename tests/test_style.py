import copy
import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.solver import solve
from parti.style import PRESETS, StyleDNA, apply_style, parse_style_dna


def solved_house():
    prog = house()
    plan = BuildingPlan(program=prog, plan=solve(prog))
    return plan


class TestStyleDNA(unittest.TestCase):
    def test_presets_all_valid(self):
        for dna in PRESETS.values():
            self.assertEqual(dna.validate(), [], dna.id)

    def test_parse_strict_unknown_field(self):
        with self.assertRaises(ValueError):
            parse_style_dna({"id": "x", "name": "X", "vibes": "cozy"})

    def test_parse_collects_errors(self):
        with self.assertRaises(ValueError) as ctx:
            parse_style_dna({"id": "x", "name": "X",
                             "window_ratio_target": 3.0,
                             "ornament_density": 2.0})
        self.assertIn("window_ratio_target", str(ctx.exception))
        self.assertIn("ornament_density", str(ctx.exception))

    def test_parse_round_trip(self):
        dna = parse_style_dna({
            "id": "courtyard", "name": "Courtyard",
            "window_widths_m": [0.9, 1.2], "roof": "hip",
            "materials": {"wall": "brick"},
            "unsupported_traits": ["moon gate"]})
        self.assertEqual(dna.window_widths_m, (0.9, 1.2))
        self.assertEqual(dna.materials.wall, "brick")
        self.assertEqual(dna.materials.floor, "oak")  # default kept

    def test_apply_plain_no_gaps(self):
        plan = solved_house()
        res = apply_style(plan, PRESETS["plain"])
        self.assertEqual(res.degradations, [])
        self.assertEqual(plan.facade.style, "plain")

    def test_apply_classical_names_every_gap(self):
        plan = solved_house()
        res = apply_style(plan, PRESETS["classical"])
        details = " | ".join(d.detail for d in res.degradations)
        for trait in PRESETS["classical"].unsupported_traits:
            self.assertIn(trait, details)
        self.assertIn("eave overhang", details)
        self.assertIn("axial symmetry", details)
        self.assertTrue(all(d.kind == "capability_gap"
                            for d in res.degradations))

    def test_apply_never_moves_rooms(self):
        plan = solved_house()
        before = copy.deepcopy(plan.plan.rooms)
        apply_style(plan, PRESETS["neo_chinese"])
        self.assertEqual(plan.plan.rooms, before)

    def test_apply_sets_facade_materials_params(self):
        plan = solved_house()
        res = apply_style(plan, PRESETS["ando_concrete"])
        self.assertEqual(plan.facade.window_ratio_target, 0.18)
        self.assertEqual(plan.materials.wall, "exposed_concrete")
        self.assertEqual(res.opening_params.window_height_m, 2.4)
        self.assertEqual(res.massing_params.roof, "flat")

    def test_roof_any_keeps_existing(self):
        plan = solved_house()
        dna = StyleDNA(id="keep", name="Keep", roof="any")
        res = apply_style(plan, dna)
        self.assertEqual(res.massing_params.roof, "flat")

    def test_invalid_dna_rejected_on_apply(self):
        plan = solved_house()
        bad = StyleDNA(id="bad", name="Bad", window_ratio_target=0)
        with self.assertRaises(ValueError):
            apply_style(plan, bad)

    def test_style_translation_deterministic(self):
        a, b = solved_house(), solved_house()
        ra = apply_style(a, PRESETS["high_tech"])
        rb = apply_style(b, PRESETS["high_tech"])
        self.assertEqual([d.detail for d in ra.degradations],
                         [d.detail for d in rb.degradations])
        self.assertEqual(a.facade, b.facade)
        self.assertEqual(a.materials, b.materials)


if __name__ == "__main__":
    unittest.main()
