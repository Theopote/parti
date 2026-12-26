"""WP-7 tests: Split-Grammar facade subdivision v0 + form compiler."""
import unittest
from dataclasses import replace

from parti.facade_grammar import (layout_facade_bays, plan_facade,
                                  split_facade_zones,
                                  string_course_boundaries,
                                  string_course_profile_cm)
from parti.form_grammar import FormNode, FormRecipe
from parti.hybrid_compiler import compile_form_recipe_hybrid
from parti.style import PRESETS


def _recipe(style_id="classical", floors=6, h=19.8):
    return FormRecipe(
        name="facade_probe", style_id=style_id,
        nodes=[FormNode(id="main", op="base_mass", role="main",
                        x_m=0.0, y_m=0.0, z_m=0.0, w_m=15.0, d_m=10.0,
                        h_m=h, floors=floors)])


class TestZones(unittest.TestCase):
    def test_tripartite_apportioned_to_floors(self):
        zones, degs = split_facade_zones(6, PRESETS["classical"])
        self.assertEqual(zones, {"base": (0,), "shaft": (1, 2, 3, 4),
                                 "crown": (5,)})
        self.assertEqual(degs, [])

    def test_declared_crown_never_rounds_away(self):
        dna = replace(PRESETS["plain"],
                      tripartite_ratio=(0.05, 0.90, 0.05))
        zones, _ = split_facade_zones(3, dna)
        self.assertEqual(zones["base"], (0,))
        self.assertEqual(zones["crown"], (2,))

    def test_low_rise_tripartite_named_not_faked(self):
        zones, degs = split_facade_zones(2, PRESETS["classical"],
                                         "main")
        self.assertEqual(zones, {"shaft": (0, 1)})
        self.assertEqual(len(degs), 1)
        self.assertIn("cannot form base/shaft/crown", degs[0].detail)

    def test_plain_ratio_is_shaft_without_degradation(self):
        zones, degs = split_facade_zones(4, PRESETS["ando_concrete"])
        self.assertEqual(zones, {"shaft": (0, 1, 2, 3)})
        self.assertEqual(degs, [])


class TestBays(unittest.TestCase):
    def test_rhythm_bays_unequal_and_whole_pattern(self):
        bays = layout_facade_bays(15.0, PRESETS["classical"], 0.30)
        self.assertEqual([b.letter for b in bays],
                         ["A", "B", "A", "B", "A"])
        self.assertGreater(bays[0].width_m, bays[1].width_m)
        self.assertGreater(bays[0].opening_width_m,
                           bays[1].opening_width_m)
        self.assertAlmostEqual(sum(b.width_m for b in bays), 15.0)

    def test_pattern_repeats_whole_on_long_span(self):
        bays = layout_facade_bays(30.0, PRESETS["classical"], 0.30)
        self.assertEqual([b.letter for b in bays],
                         ["A", "B", "A", "B", "A"] * 2)

    def test_no_rhythm_stays_uniform(self):
        bays = layout_facade_bays(15.0, PRESETS["ando_concrete"], 0.18)
        widths = {round(b.width_m, 6) for b in bays}
        self.assertEqual(len(widths), 1)

    def test_solid_corner_narrows_corner_openings(self):
        dna = PRESETS["neo_chinese"]  # chamfered_pilaster
        bays = layout_facade_bays(15.0, dna, 0.35)
        self.assertLess(bays[0].opening_width_m,
                        bays[2].opening_width_m)
        self.assertAlmostEqual(bays[0].opening_width_m,
                               bays[-1].opening_width_m)

    def test_wrapped_glass_extends_to_corner(self):
        dna = replace(PRESETS["plain"], corner_treatment="wrapped_glass")
        bays = layout_facade_bays(15.0, dna, 0.25)
        self.assertAlmostEqual(bays[0].opening_u0_m, 0.15)
        self.assertAlmostEqual(bays[-1].opening_u1_m, 14.85)
        self.assertGreater(bays[0].opening_width_m,
                           bays[1].opening_width_m)

    def test_short_span_stays_solid_and_bad_input_rejected(self):
        self.assertEqual(
            layout_facade_bays(2.0, PRESETS["classical"], 0.3), [])
        with self.assertRaises(ValueError):
            layout_facade_bays(0.0, PRESETS["classical"], 0.3)
        with self.assertRaises(ValueError):
            layout_facade_bays(15.0, PRESETS["classical"], 1.5)

    def test_plan_dict_is_json_shaped(self):
        plan = plan_facade(15.0, 6, PRESETS["classical"], 0.30)
        out = plan.to_dict()
        self.assertEqual(out["zones"]["crown"], [5])
        self.assertEqual(
            [(c["below_zone"], c["above_zone"], c["level_floor"])
             for c in out["string_courses"]],
            [("base", "shaft", 1), ("shaft", "crown", 5)])
        self.assertEqual(len(out["bays"]), 5)
        self.assertGreater(out["opening_span_ratio"], 0.0)


class TestFormCompilerConsumption(unittest.TestCase):
    def test_rhythm_consumed_not_named_unemitted(self):
        scene = compile_form_recipe_hybrid(_recipe())
        details = " ".join(d.detail for d in scene.degradations)
        self.assertNotIn("bay rhythm is uniform", details)
        # Increment 65: zone-boundary string courses are emitted,
        # so tripartite is no longer named unemitted here.
        self.assertNotIn("string-course sweep not emitted", details)
        self.assertNotIn("tripartite_ratio", details)
        south = [i for i in scene.instances
                 if ":exterior_south:f3:" in i.semantic_id
                 and i.kit_tag != "door_entrance"]
        widths = {round(i.target_bounds_cm[0]) for i in south}
        self.assertGreater(len(widths), 1)  # A and B openings differ

    def test_zone_proportions_change_opening_heights(self):
        scene = compile_form_recipe_hybrid(_recipe())
        def heights(floor):
            return {round(i.target_bounds_cm[2]) for i in scene.instances
                    if f":exterior_south:f{floor}:" in i.semantic_id
                    and i.kit_tag != "door_entrance"}
        self.assertGreater(max(heights(0)), max(heights(3)))
        self.assertLess(max(heights(5)), max(heights(3)))

    def test_low_rise_zone_shortfall_named_once_per_node(self):
        scene = compile_form_recipe_hybrid(
            _recipe(floors=2, h=6.6))
        hits = [d for d in scene.degradations
                if "cannot form base/shaft/crown" in d.detail]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].element_id, "main")



class TestStringCourses(unittest.TestCase):
    def test_boundaries_at_zone_junctions(self):
        bounds, degs = string_course_boundaries(
            6, PRESETS["classical"])
        self.assertEqual(
            [(b.below_zone, b.above_zone, b.level_floor)
             for b in bounds],
            [("base", "shaft", 1), ("shaft", "crown", 5)])
        self.assertEqual(degs, [])

    def test_plain_and_low_rise_have_no_band(self):
        bounds, degs = string_course_boundaries(
            6, PRESETS["ando_concrete"])
        self.assertEqual((bounds, degs), ([], []))
        bounds, degs = string_course_boundaries(
            2, PRESETS["classical"], "main")
        self.assertEqual(bounds, [])
        self.assertIn("cannot form base/shaft/crown",
                      degs[0].detail)

    def test_two_zone_ratio_one_boundary(self):
        dna = replace(PRESETS["plain"],
                      tripartite_ratio=(0.25, 0.75, 0.0))
        bounds, _ = string_course_boundaries(4, dna)
        self.assertEqual(
            [(b.below_zone, b.above_zone, b.level_floor)
             for b in bounds], [("base", "shaft", 1)])

    def test_profile_scales_with_molding_complexity(self):
        classical = string_course_profile_cm(PRESETS["classical"])
        self.assertEqual(classical[1][0], 14.4)   # protrusion cm
        self.assertEqual(classical[2][1], 20.4)   # height cm
        plain = string_course_profile_cm(PRESETS["plain"])
        self.assertEqual((plain[1][0], plain[2][1]), (6.0, 12.0))
        with self.assertRaises(ValueError):
            string_course_profile_cm(
                replace(PRESETS["plain"], molding_complexity=2.0))

    def test_form_compiler_emits_closed_bands_at_levels(self):
        scene = compile_form_recipe_hybrid(_recipe())
        bands = [sw for sw in scene.sweeps
                 if sw.kind == "string_course"]
        self.assertEqual(len(bands), 2)
        self.assertTrue(all(b.closed_path for b in bands))
        # fh = 3.3m: boundaries at floor levels 1 and 5.
        self.assertEqual(sorted(b.path_cm[0][2] for b in bands),
                         [330.0, 1650.0])
        self.assertEqual(
            {b.semantic_id for b in bands},
            {"main:string_course:base->shaft",
             "main:string_course:shaft->crown"})

    def test_plain_style_and_low_rise_emit_no_band(self):
        scene = compile_form_recipe_hybrid(
            _recipe(style_id="ando_concrete"))
        self.assertFalse(any(sw.kind == "string_course"
                             for sw in scene.sweeps))
        scene = compile_form_recipe_hybrid(_recipe(floors=2, h=6.6))
        self.assertFalse(any(sw.kind == "string_course"
                             for sw in scene.sweeps))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("string-course sweep not emitted", details)

    def test_carved_bands_clip_to_court_faces(self):
        recipe = FormRecipe(
            name="court_probe", style_id="classical", nodes=[
                FormNode(id="main", op="base_mass", role="main",
                         x_m=0.0, y_m=0.0, z_m=0.0, w_m=18.0,
                         d_m=12.0, h_m=19.8, floors=6),
                FormNode(id="court", op="carve_court", role="void",
                         x_m=6.0, y_m=4.0, z_m=0.0, w_m=6.0, d_m=4.0,
                         h_m=19.8, floors=0, is_void=True,
                         parent_id="main")])
        scene = compile_form_recipe_hybrid(recipe)
        bands = [sw for sw in scene.sweeps
                 if sw.kind == "string_course"]
        self.assertTrue(bands)
        self.assertFalse(any(b.closed_path for b in bands))
        court = [b for b in bands if ":court_" in b.semantic_id]
        self.assertTrue(court)
        # Court faces span only the void (y 4..8m -> UE -400..-800,
        # x 6..12m), never the interior decomposition seams.
        for b in court:
            for x, y, _z in b.path_cm:
                self.assertTrue(600.0 <= x <= 1200.0)
                self.assertTrue(-800.0 <= y <= -400.0)
        ids = [sw.id for sw in scene.sweeps]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
