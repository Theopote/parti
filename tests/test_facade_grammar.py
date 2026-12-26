"""WP-7 tests: Split-Grammar facade subdivision v0 + form compiler."""
import unittest
from dataclasses import replace

from parti.facade_grammar import (arch_opening_profile,
                                  diagonal_strut_plan,
                                  eave_bracket_plan,
                                  lattice_screen_plan,
                                  perimeter_gallery_plan,
                                  layout_facade_bays,
                                  loggia_recess_plan, plan_facade,
                                  split_facade_zones,
                                  string_course_boundaries,
                                  string_course_profile_cm)
from parti.examples import house
from parti.form_grammar import FormNode, FormRecipe
from parti.hybrid_compiler import (compile_masterplan_hybrid,
                                   compile_form_recipe_hybrid,
                                   compile_typology_hybrid)
from parti.ir import FloorPlan
from parti.masterplan import (BuildingSlot, MasterplanMetrics,
                              MasterplanResult)
from parti.style import PRESETS
from parti.typology import MassingVolume, solve_typology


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

class TestVolumeCompilerConsumption(unittest.TestCase):
    """Increment 66: typology/masterplan volumes consume the same
    grammar as the form compiler (was uniform bays + fixed floor-1
    band, named in the receipt)."""

    def _plan(self, volumes):
        tp = solve_typology(house(), typology="bar", seed=0)
        return replace(tp, volumes=volumes, courtyards=[],
                       floor_plan=FloorPlan(rooms=[], site=tp.site))

    def _main(self, floors=6, base_floor=0):
        return MassingVolume("main", "main", 0.0, 0.0, 15.0, 10.0,
                             base_floor, floors, 3.3)

    def test_classical_volume_bands_at_zone_boundaries(self):
        scene = compile_typology_hybrid(
            self._plan([self._main()]), PRESETS["classical"])
        bands = [sw for sw in scene.sweeps
                 if sw.kind == "string_course"]
        self.assertEqual(
            {b.semantic_id for b in bands},
            {"main:string_course:base->shaft",
             "main:string_course:shaft->crown"})
        self.assertTrue(all(b.closed_path for b in bands))
        # Plinth 0.6m + boundary levels 1 and 5 at fh 3.3m; the old
        # fixed band sat only at level 1 with a 12x18cm profile.
        self.assertEqual(
            sorted(round(b.path_cm[0][2]) for b in bands),
            [390, 1710])
        self.assertEqual(bands[0].profile_2d_cm[1][0], 14.4)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertNotIn("bay rhythm is uniform", details)
        self.assertNotIn("tripartite_ratio", details)

    def test_volume_rhythm_and_zone_proportions(self):
        scene = compile_typology_hybrid(
            self._plan([self._main()]), PRESETS["classical"])
        def south(floor):
            return [i for i in scene.instances
                    if f":south:f{floor}:" in i.semantic_id
                    and i.kit_tag != "door_entrance"]
        widths = {round(i.target_bounds_cm[0]) for i in south(3)}
        self.assertGreater(len(widths), 1)  # A and B openings
        heights = {f: max(i.target_bounds_cm[2] for i in south(f))
                   for f in (0, 3, 5)}
        self.assertGreater(heights[0], heights[3])   # base x1.15
        self.assertLess(heights[5], heights[3])      # crown x0.80

    def test_low_rise_volume_named_no_band(self):
        scene = compile_typology_hybrid(
            self._plan([self._main(floors=2)]), PRESETS["classical"])
        self.assertFalse(any(sw.kind == "string_course"
                             for sw in scene.sweeps))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("cannot form base/shaft/crown", details)
        self.assertIn("string-course sweep not emitted", details)

    def test_plain_ratio_no_band_and_tripartite_label_named(self):
        scene = compile_typology_hybrid(
            self._plan([self._main()]), PRESETS["plain"])
        self.assertFalse(any(sw.kind == "string_course"
                             for sw in scene.sweeps))
        dna = replace(PRESETS["plain"], composition="tripartite")
        scene = compile_typology_hybrid(
            self._plan([self._main()]), dna)
        self.assertFalse(any(sw.kind == "string_course"
                             for sw in scene.sweeps))
        self.assertIn("composition 'tripartite' with plain",
                      " ".join(d.detail
                               for d in scene.degradations))

    def test_stacked_volumes_per_volume_zones_named(self):
        podium = MassingVolume("podium", "podium", 0.0, 0.0, 15.0,
                               10.0, 0, 1, 3.3)
        tower = MassingVolume("tower", "tower", 2.0, 2.0, 11.0,
                              6.0, 1, 5, 3.3)
        scene = compile_typology_hybrid(
            self._plan([podium, tower]), PRESETS["classical"])
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("apportioned per volume", details)
        # Door comes from the ground podium, never the tower's
        # first (elevated) floor.
        doors = [i for i in scene.instances
                 if i.kit_tag == "door_entrance"]
        self.assertTrue(doors)
        self.assertTrue(all(i.semantic_id.startswith("podium:")
                            for i in doors))

    def test_masterplan_path_consumes_grammar(self):
        slot = BuildingSlot(
            id="a", name="A", x_m=0.0, y_m=0.0, w_m=15.0, d_m=10.0,
            style_id="classical",
            typology_plan=self._plan([self._main()]))
        mp = MasterplanResult(
            schema_version="1", name="t", layout="single_plot",
            site_width_m=40.0, site_depth_m=40.0, axes=[],
            public_spaces=[], buildings=[slot],
            metrics=MasterplanMetrics(
                layout="single_plot", site_area_m2=1600.0,
                building_count=1, total_footprint_m2=0.0,
                total_gfa_m2=0.0, coverage_ratio=0.0, far=0.0,
                public_space_area_m2=0.0, min_actual_spacing_m=0.0,
                max_plinth_height_m=0.0),
            degradations=[])
        scene = compile_masterplan_hybrid(mp)
        self.assertEqual(
            len([sw for sw in scene.sweeps
                 if sw.kind == "string_course"]), 2)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertNotIn("bay rhythm is uniform", details)
        self.assertNotIn("string course position is fixed", details)


class TestArchOpenings(unittest.TestCase):
    """WP-7 remainder: true round/pointed arch opening shapes."""

    def test_round_profile_outline_and_spandrel(self):
        pr = arch_opening_profile(PRESETS["classical"], 1.2, 1.8)
        self.assertEqual(pr.shape, "round_arch")
        self.assertAlmostEqual(pr.rise_m, 0.3)
        self.assertAlmostEqual(pr.spring_m, 1.5)
        self.assertAlmostEqual(pr.curve_z(0.0), 1.5)
        self.assertAlmostEqual(pr.curve_z(0.6), 1.8)
        self.assertAlmostEqual(pr.curve_z(1.2), 1.5)
        self.assertTrue(pr.spandrel_boxes)
        # Fill never intrudes into the opening: each box bottom is
        # at/above the curve across its column.
        for u0, u1, z0, z1 in pr.spandrel_boxes:
            self.assertGreaterEqual(
                z0 + 1e-9, max(pr.curve_z(u0), pr.curve_z(u1)))
            self.assertEqual(z1, 1.8)

    def test_pointed_profile_has_crown_point(self):
        dna = replace(PRESETS["plain"], opening_shape="pointed_arch",
                      arch_rise_ratio=1.6)
        pr = arch_opening_profile(dna, 1.2, 2.4)
        self.assertAlmostEqual(pr.rise_m, 0.96)
        self.assertAlmostEqual(pr.curve_z(0.6), 2.4)
        # Slope discontinuity at crown: left arc still rising
        # steeply into the apex, unlike a round arch.
        slope = (pr.curve_z(0.6) - pr.curve_z(0.54)) / 0.06
        self.assertGreater(slope, 0.5)
        self.assertTrue(pr.spandrel_boxes)

    def test_shape_ratio_conflicts_rejected_by_name(self):
        bad = replace(PRESETS["plain"], arch_rise_ratio=0.5)
        self.assertTrue(any("conflicts" in e
                            for e in bad.validate()))
        with self.assertRaises(ValueError):
            arch_opening_profile(bad, 1.2, 1.8)
        flat_point = replace(PRESETS["plain"],
                             opening_shape="pointed_arch",
                             arch_rise_ratio=0.8)
        self.assertTrue(any("pointed_arch needs" in e
                            for e in flat_point.validate()))
        rect = arch_opening_profile(PRESETS["plain"], 1.2, 1.5)
        self.assertEqual(rect.spandrel_boxes, ())

    def test_rise_cap_is_named_not_silent(self):
        dna = replace(PRESETS["plain"], opening_shape="round_arch",
                      arch_rise_ratio=2.0)
        pr = arch_opening_profile(dna, 1.5, 1.0)
        self.assertAlmostEqual(pr.rise_m, 0.8)
        self.assertTrue(any("capped" in n for n in pr.notes))

    def test_form_compiler_emits_arch_hole_and_names_door(self):
        scene = compile_form_recipe_hybrid(_recipe("classical"))
        faces = [f.semantic_id for sh in scene.shells
                 for f in sh.faces]
        self.assertTrue(any(":arch_sp_" in f for f in faces))
        self.assertTrue(any(i.kit_tag == "window_arched"
                            for i in scene.instances))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("door opening stays rectangular", details)
        plain = compile_form_recipe_hybrid(_recipe("plain"))
        self.assertFalse(any(":arch_sp_" in f.semantic_id
                             for sh in plain.shells
                             for f in sh.faces))

    def test_volume_compiler_pointed_arch(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        plan = replace(
            tp, volumes=[MassingVolume("main", "main", 0.0, 0.0,
                                       15.0, 10.0, 0, 3, 3.3)],
            courtyards=[],
            floor_plan=FloorPlan(rooms=[], site=tp.site))
        dna = replace(PRESETS["plain"], opening_shape="pointed_arch",
                      arch_rise_ratio=1.6, window_height_m=2.2)
        scene = compile_typology_hybrid(plan, dna)
        self.assertTrue(any(i.kit_tag == "window_pointed_arch"
                            for i in scene.instances))
        self.assertTrue(any("arch_sp_" in f.semantic_id
                            for sh in scene.shells for f in sh.faces))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("entrance door opening stays rectangular",
                      details)

class TestLoggiaRecess(unittest.TestCase):
    """WP-7 remainder inc.68: recessed loggia, both compilers."""

    def test_plan_depth_and_refusals_named(self):
        dna = PRESETS["mediterranean_villa"]
        plan, notes = loggia_recess_plan(dna, 10.0, 3.3)
        self.assertEqual(plan.depth_m, 1.8)
        self.assertEqual(notes, ())
        self.assertEqual(loggia_recess_plan(
            PRESETS["plain"], 10.0, 3.3), (None, ()))
        shallow = replace(PRESETS["plain"], loggia_depth_m=0.5)
        plan, notes = loggia_recess_plan(shallow, 10.0, 3.3)
        self.assertIsNone(plan)
        self.assertIn("stand-in minimum", notes[0])
        deep = replace(PRESETS["plain"], loggia_depth_m=3.0)
        plan, notes = loggia_recess_plan(deep, 4.0, 3.3)
        self.assertAlmostEqual(plan.depth_m, 2.2)
        self.assertIn("capped", notes[0])

    def test_invalid_depth_rejected(self):
        dna = replace(PRESETS["plain"], loggia_depth_m=3.5)
        self.assertTrue(any("loggia_depth_m" in e
                            for e in dna.validate()))

    def test_form_path_emits_recess_and_railing(self):
        scene = compile_form_recipe_hybrid(
            _recipe("mediterranean_villa", floors=3, h=9.9))
        ids = [f.semantic_id for sh in scene.shells
               for f in sh.faces]
        for part in ("loggia_floor", "loggia_ceiling",
                     "loggia_cheek_l", "loggia_back_sill"):
            self.assertTrue(any(part in i for i in ids), part)
        self.assertTrue(any(i.semantic_role == "loggia_railing"
                            for i in scene.instances))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south exterior bays only", details)
        # Window instance sits in the back wall: UE y is south,
        # so a recessed (northward) window has negative y_cm
        # relative to the south facade plane at y=0.
        south_wins = [i for i in scene.instances
                      if ":exterior_south:" in i.semantic_id
                      and i.semantic_role == "window_assembly"]
        self.assertTrue(south_wins)
        self.assertTrue(all(i.location_cm[1] < -150
                            for i in south_wins))

    def test_form_plain_has_no_loggia(self):
        scene = compile_form_recipe_hybrid(_recipe("plain"))
        self.assertFalse(any("loggia" in f.semantic_id
                             for sh in scene.shells
                             for f in sh.faces))

    def test_volume_path_emits_recess_no_balcony(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        plan = replace(
            tp, volumes=[MassingVolume("main", "main", 0.0, 0.0,
                                       15.0, 10.0, 0, 3, 3.3)],
            courtyards=[],
            floor_plan=FloorPlan(rooms=[], site=tp.site))
        scene = compile_typology_hybrid(
            plan, PRESETS["mediterranean_villa"])
        ids = [f.semantic_id for sh in scene.shells
               for f in sh.faces]
        self.assertTrue(any("loggia_back_head" in i for i in ids))
        self.assertFalse(any("balcony_f" in i for i in ids))
        self.assertFalse(any("gallery_deck" in i for i in ids))
        self.assertTrue(any(i.semantic_role == "loggia_railing"
                            for i in scene.instances))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south bays only", details)

    def test_shallow_loggia_named_not_emitted_form(self):
        dna = replace(PRESETS["plain"], loggia_depth_m=0.5)
        scene = compile_form_recipe_hybrid(_recipe("plain"), dna)
        self.assertFalse(any("loggia_floor" in f.semantic_id
                             for sh in scene.shells
                             for f in sh.faces))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("stand-in minimum", details)


class TestDiagonalStruts(unittest.TestCase):
    """Increment 74: WP-7 diagonal struts v0, both compilers."""

    def test_plan_bays_alternate_and_angle_discipline(self):
        plan, notes = diagonal_strut_plan(14.4, 3.0)
        self.assertEqual(notes, ())
        self.assertEqual(plan.bay_width_m, 3.6)
        self.assertEqual([b[2] for b in plan.bays],
                         [True, False, True, False])
        self.assertTrue(25.0 <= plan.angle_deg <= 65.0)
        # Too narrow and too shallow refuse by name, not clamped.
        plan, notes = diagonal_strut_plan(2.0, 3.0)
        self.assertIsNone(plan)
        self.assertIn("braced-bay minimum", notes[0])
        plan, notes = diagonal_strut_plan(14.4, 1.2)
        self.assertIsNone(plan)
        self.assertIn("efficient band", notes[0])

    def test_form_path_emits_struts_door_bays_skipped(self):
        scene = compile_form_recipe_hybrid(FormRecipe(
            name="ht_probe", style_id="high_tech",
            nodes=[FormNode(id="main", op="base_mass", role="main",
                            x_m=0.0, y_m=0.0, z_m=0.0, w_m=14.4,
                            d_m=9.0, h_m=9.0, floors=3)]))
        struts = [sw for sw in scene.sweeps
                  if sw.kind == "diagonal_strut"]
        # 4 bays x 3 floors x 2 facades, minus the two south
        # ground members meeting at the centred door node.
        self.assertEqual(len(struts), 22)
        self.assertFalse(any(":south_f0_b1" in sw.semantic_id
                             or ":south_f0_b2" in sw.semantic_id
                             for sw in struts))
        # Members are real diagonals: endpoints differ in x and z,
        # centreline offset off the south wall face (UE y south).
        first = struts[0]
        self.assertNotEqual(first.path_cm[0][0], first.path_cm[1][0])
        self.assertNotEqual(first.path_cm[0][2], first.path_cm[1][2])
        self.assertEqual(first.path_cm[0][1], 15.0)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south/north facades only", details)
        self.assertIn("no cantilever load claim", details)
        self.assertIn("entrance bay", details)

    def test_volume_path_emits_struts_no_balcony(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        plan = replace(
            tp, volumes=[MassingVolume("main", "main", 0.0, 0.0,
                                       14.4, 9.0, 0, 3, 3.0)],
            courtyards=[],
            floor_plan=FloorPlan(rooms=[], site=tp.site))
        scene = compile_typology_hybrid(plan, PRESETS["high_tech"])
        struts = [sw for sw in scene.sweeps
                  if sw.kind == "diagonal_strut"]
        self.assertEqual(len(struts), 22)
        ids = [f.semantic_id for sh in scene.shells
               for f in sh.faces]
        self.assertFalse(any("balcony_f" in i for i in ids))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south balconies suppressed", details)
        # Plain style emits no struts and stays clean of them.
        scene = compile_typology_hybrid(plan, PRESETS["plain"])
        self.assertFalse(any(sw.kind == "diagonal_strut"
                             for sw in scene.sweeps))

    def test_carved_form_named_and_transfer_beam_still_named(self):
        scene = compile_form_recipe_hybrid(FormRecipe(
            name="ht_carved", style_id="high_tech",
            nodes=[
                FormNode(id="main", op="base_mass", role="main",
                         x_m=0.0, y_m=0.0, z_m=0.0, w_m=14.4,
                         d_m=9.0, h_m=9.0, floors=3),
                FormNode(id="court", op="carve_court", role="void",
                         x_m=5.2, y_m=3.0, z_m=0.0, w_m=4.0,
                         d_m=3.0, h_m=9.0, floors=3, is_void=True)]))
        self.assertFalse(any(sw.kind == "diagonal_strut"
                             for sw in scene.sweeps))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("float across the court void", details)
        dna = replace(PRESETS["plain"],
                      cantilever_strategy="transfer_beam")
        scene = compile_form_recipe_hybrid(_recipe("plain"), dna)
        self.assertFalse(any(sw.kind == "diagonal_strut"
                             for sw in scene.sweeps))
        self.assertIn("transfer_beam", " ".join(
            d.detail for d in scene.degradations))




class TestLatticeScreen(unittest.TestCase):
    """Increment 75: WP-7 lattice screen v0 -- real slats at the
    declared spacing in both compilers, refusals named."""

    def test_plan_kinds_porosity_and_refusals(self):
        plan, notes = lattice_screen_plan(1.8, 1.9, 0.12, 0.10,
                                          "vertical")
        self.assertEqual(notes, ())
        self.assertEqual(len(plan.vertical_centres_m), 15)
        self.assertEqual(plan.horizontal_centres_m, ())
        self.assertAlmostEqual(plan.porosity, 1 - 0.04 / 0.12,
                               places=3)
        plan, _ = lattice_screen_plan(1.5, 1.5, 0.08, 0.12, "grid")
        self.assertTrue(plan.vertical_centres_m
                        and plan.horizontal_centres_m)
        self.assertLess(plan.porosity, 0.3)
        for spacing, depth, phrase in (
                (0.0, 0.0, "not a default to invent"),
                (0.03, 0.10, "under the 0.06m minimum"),
                (0.60, 0.10, "sparse fins")):
            plan, notes = lattice_screen_plan(
                1.5, 1.5, spacing, depth, "vertical")
            self.assertIsNone(plan)
            self.assertIn(phrase, notes[0])

    def test_form_path_emits_slats_and_receipt(self):
        scene = compile_form_recipe_hybrid(_recipe("kyoto_machiya",
                                                   floors=2, h=6.6))
        slats = [sw for sw in scene.sweeps
                 if sw.kind == "lattice_screen"]
        self.assertGreater(len(slats), 100)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("lattice screen (vertical_timber_louvers) "
                      "emitted as flat slats", details)
        self.assertIn("porosity", details)
        self.assertNotIn("shading louvers", details)
        # Perforated grid: both directions present.
        scene = compile_form_recipe_hybrid(
            _recipe("islamic_courtyard", floors=2, h=6.6))
        ids = [sw.id for sw in scene.sweeps
               if sw.kind == "lattice_screen"]
        self.assertTrue(any(":lattice_v" in i for i in ids))
        self.assertTrue(any(":lattice_h" in i for i in ids))

    def test_volume_path_and_refusal_named(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        scene = compile_typology_hybrid(tp, PRESETS["kyoto_machiya"])
        self.assertTrue(any(sw.kind == "lattice_screen"
                            for sw in scene.sweeps))
        self.assertFalse(any(
            i.semantic_role == "shading_louver"
            for i in scene.instances))
        # Declared screen with no spacing: refused by name, no
        # invented density, no slats.
        dna = replace(PRESETS["plain"],
                      shading_type="perforated_screen")
        scene = compile_typology_hybrid(tp, dna)
        self.assertFalse(any(sw.kind == "lattice_screen"
                             for sw in scene.sweeps))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("perforated_screen", details)
        self.assertIn("not a default to invent", details)


class TestEaveBrackets(unittest.TestCase):
    """Increment 76: WP-7 eave brackets / 斗拱 v0, both compilers."""

    def test_plan_positions_projection_and_refusals(self):
        plan, notes = eave_bracket_plan(14.4, 1.8)
        self.assertEqual(plan.positions_m,
                         (0.0, 3.6, 7.2, 10.8, 14.4))
        self.assertEqual(plan.spacing_m, 3.6)
        self.assertEqual(plan.projection_m, 0.9)
        self.assertIn("capped at 0.90m", notes[0])
        # Tier projection grows toward the eave (出跳).
        self.assertLess(plan.tiers[0][2], plan.tiers[1][2])
        # Shallow eave / narrow span refuse by name, not clamped.
        plan, notes = eave_bracket_plan(14.4, 0.3)
        self.assertIsNone(plan)
        self.assertIn("wall decoration", notes[0])
        plan, notes = eave_bracket_plan(2.0, 1.8)
        self.assertIsNone(plan)
        self.assertIn("bracket bay", notes[0])

    def test_form_path_emits_layered_members(self):
        scene = compile_form_recipe_hybrid(FormRecipe(
            name="cn_probe", style_id="neo_chinese",
            nodes=[FormNode(id="main", op="base_mass", role="main",
                            x_m=0.0, y_m=0.0, z_m=0.0, w_m=14.4,
                            d_m=9.0, h_m=9.0, floors=3)]))
        brackets = [sw for sw in scene.sweeps
                    if sw.kind == "eave_bracket"]
        # 5 positions x 2 facades x (dou + 2 tiers x 2 arms).
        self.assertEqual(len(brackets), 50)
        # Top-tier outward arm reaches 0.9m past the south face
        # (UE y is south, so +90cm) just under the eave.
        top = next(sw for sw in brackets
                   if sw.id.endswith("south_2_t1_out"))
        self.assertEqual(top.path_cm[1][1], 90.0)
        self.assertEqual(top.path_cm[0][2], 876.0)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south/north column-head lines only", details)
        self.assertIn("not a historical bracket-set", details)
        self.assertIn("perimeter gallery", details)

    def test_volume_path_and_deep_eave_not_inferred(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        scene = compile_typology_hybrid(tp, PRESETS["neo_chinese"])
        self.assertTrue(any(sw.kind == "eave_bracket"
                            for sw in scene.sweeps))
        self.assertFalse(any(
            i.semantic_role == "eave_bracket"
            for i in scene.instances))
        # A deep eave alone is not a dougong: southeast_asian
        # (1.8m eave, no stepped_brackets) emits none.
        scene = compile_typology_hybrid(
            tp, PRESETS["southeast_asian_tropical"])
        self.assertFalse(any(sw.kind == "eave_bracket"
                             for sw in scene.sweeps))
        # Declared brackets under a shallow eave refuse by name.
        dna = replace(PRESETS["neo_chinese"], eave_depth_m=0.3)
        scene = compile_typology_hybrid(tp, dna)
        self.assertFalse(any(sw.kind == "eave_bracket"
                             for sw in scene.sweeps))
        self.assertIn("wall decoration", " ".join(
            d.detail for d in scene.degradations))


if __name__ == "__main__":
    unittest.main()


class TestPerimeterGallery(unittest.TestCase):
    """Increment 77: WP-7 perimeter gallery / 檐廊 v0, both
    compilers, declaration-driven."""

    def test_plan_positions_cap_and_refusals(self):
        plan, notes = perimeter_gallery_plan(14.4, 1.8, 3.0)
        self.assertEqual(plan.positions_m,
                         (0.0, 3.6, 7.2, 10.8, 14.4))
        self.assertEqual(plan.depth_m, 1.8)
        self.assertEqual(plan.clear_height_m, 2.75)
        # Over-deep caps by name; sub-stand-in refuses, not clamped.
        plan, notes = perimeter_gallery_plan(14.4, 3.0, 3.0)
        self.assertEqual(plan.depth_m, 2.4)
        self.assertIn("capped at 2.4m", notes[0])
        plan, notes = perimeter_gallery_plan(14.4, 0.6, 3.0)
        self.assertIsNone(plan)
        self.assertIn("stand-in minimum", notes[0])
        plan, notes = perimeter_gallery_plan(2.0, 1.8, 3.0)
        self.assertIsNone(plan)
        self.assertIn("column-bay minimum", notes[0])
        # Undeclared is silent absence, not a refusal.
        self.assertEqual(perimeter_gallery_plan(14.4, 0.0, 3.0),
                         (None, ()))

    def test_form_path_emits_deck_beam_columns(self):
        scene = compile_form_recipe_hybrid(FormRecipe(
            name="cn_probe", style_id="neo_chinese",
            nodes=[FormNode(id="main", op="base_mass", role="main",
                            x_m=0.0, y_m=0.0, z_m=0.0, w_m=14.4,
                            d_m=9.0, h_m=9.0, floors=3)]))
        cols = [sw for sw in scene.sweeps
                if sw.kind == "perimeter_gallery"]
        # South 5 positions minus the entrance-centre column,
        # plus 2 per side (corner shared with the south strip).
        self.assertEqual(len(cols), 8)
        ids = [f.semantic_id for sh in scene.shells
               for f in sh.faces]
        self.assertTrue(any("gallery_deck" in i for i in ids))
        self.assertTrue(any("gallery_beam" in i for i in ids))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("south/east/west", details)
        self.assertIn("entrance opening kept clear", details)
        self.assertNotIn("not emitted by the form compiler yet "
                         "(WP-7 facade grammar): perimeter",
                         details)

    def test_volume_path_and_deep_eave_not_inferred(self):
        tp = solve_typology(house(), typology="bar", seed=0)
        scene = compile_typology_hybrid(
            tp, PRESETS["southeast_asian_tropical"])
        self.assertTrue(any(sw.kind == "perimeter_gallery"
                            for sw in scene.sweeps))
        self.assertFalse(any(
            i.semantic_role == "column"
            and "gallery" in i.semantic_id
            for i in scene.instances))
        # A deep eave alone is not a gallery: classical
        # (tripartite, no declaration) emits none now.
        scene = compile_typology_hybrid(tp, PRESETS["classical"])
        self.assertFalse(any(sw.kind == "perimeter_gallery"
                             for sw in scene.sweeps))
        # Declared but sub-stand-in refuses by name.
        dna = replace(PRESETS["kyoto_machiya"],
                      gallery_depth_m=0.6)
        scene = compile_typology_hybrid(tp, dna)
        self.assertFalse(any(sw.kind == "perimeter_gallery"
                             for sw in scene.sweeps))
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("stand-in minimum", details)
