import copy
import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.solver import solve
from parti.style import (PRESETS, apply_style, blend_styles,
                         parse_style_dna, translate_style)

NESTED_TANG = {
    "style_id": "neo_chinese_tang_01",
    "meta": {"name": "当代唐风 / 新中式",
             "era_reference": "Tang Dynasty / Modern Minimalist",
             "climate_affinity": ["temperate", "subtropical"]},
    "1_massing_and_proportion": {
        "symmetry_bias": 0.85,
        "tripartite_ratio": {"base": 0.15, "shaft": 0.60, "crown": 0.25},
        "vertical_vs_horizontal_emphasis": -0.6,
        "corner_treatment": "chamfered_pilaster",
        "base_plinth_height_m": 0.9},
    "2_tectonics_and_structure": {
        "structure_exposure": "expressed_frame",
        "column_profile": {"shape": "circular",
                           "radius_ratio_to_height": 0.045,
                           "entasis": 0.02},
        "roof_grammar": {"type": "hip_and_gable_curved",
                         "pitch_deg": 26.0, "eave_overhang_m": 1.8,
                         "curve_concavity": 0.18,
                         "ridge_ornament_slot": True},
        "cantilever_strategy": "stepped_brackets"},
    "3_fenestration_grammar": {
        "wwr_by_orientation": {"south": 0.48, "north": 0.22,
                               "east_west": 0.30},
        "opening_shape": {"type": "rectangular",
                          "aspect_ratio_wh": 0.75,
                          "arch_rise_ratio": 0.0},
        "rhythm_pattern": "A-B-A-B-A",
        "wall_reveal_depth_cm": 35.0,
        "shading_system": {"type": "vertical_timber_louvers",
                           "spacing_cm": 18.0, "depth_cm": 12.0,
                           "apply_to_functions": ["corridor",
                                                  "living", "office"]}},
    "4_detailing_and_profiles": {
        "molding_complexity": 0.35,
        "cornice_profile_2d": [[0, 0], [0.2, 0], [0.25, 0.1],
                               [0.6, 0.15], [0.6, 0.3], [0, 0.3]],
        "panel_joint_logic": {"enabled": True, "module_m": 1.2,
                              "groove_width_cm": 1.5}},
    "5_material_and_weathering": {
        "palette": {
            "primary_wall": {"semantic": "white_lime_plaster",
                             "roughness": 0.85},
            "roof_surface": {"semantic": "matte_grey_clay_tile",
                             "roughness": 0.70}},
        "weathering_rules": {"rain_streak_intensity": 0.4,
                             "ground_moss_height_m": 0.6,
                             "edge_wear_factor": 0.25}},
    "6_lighting_and_atmosphere": {
        "exterior_wash_temp_k": 2700,
        "accent_targets": ["under_eave", "column_base"]},
}


def solved_house():
    prog = house()
    return BuildingPlan(program=prog, plan=solve(prog))


class TestNestedSchema(unittest.TestCase):
    def test_nested_tang_parses_with_unit_conversion(self):
        dna = parse_style_dna(copy.deepcopy(NESTED_TANG))
        self.assertEqual(dna.id, "neo_chinese_tang_01")
        self.assertEqual(dna.symmetry, "axial")
        self.assertEqual(dna.tripartite_ratio, (0.15, 0.60, 0.25))
        self.assertEqual(dna.emphasis, -0.6)
        self.assertEqual(dna.roof, "hip")
        self.assertEqual(dna.eave_depth_m, 1.8)
        # cm -> m exactly once, at the parser boundary
        self.assertAlmostEqual(dna.wall_reveal_depth_m, 0.35)
        self.assertAlmostEqual(dna.shading_spacing_m, 0.18)
        self.assertAlmostEqual(dna.panel_joint_groove_m, 0.015)
        # east_west expands; overall target is the mean, stated
        self.assertEqual(dna.wwr_map()["east"], 0.30)
        self.assertEqual(dna.wwr_map()["west"], 0.30)
        self.assertEqual(dna.materials.wall, "white_lime_plaster")
        self.assertEqual(dict(dna.material_roughness)["wall"], 0.85)
        self.assertEqual(dna.validate(), [])

    def test_bespoke_genai_nodes_rejected_by_name(self):
        data = copy.deepcopy(NESTED_TANG)
        data["4_detailing_and_profiles"]["bespoke_genai_nodes"] = [
            {"anchor": "roof_ridge_end",
             "prompt": "bronze chiwen", "scale_m": 0.8}]
        with self.assertRaises(ValueError) as ctx:
            parse_style_dna(data)
        self.assertIn("bespoke_genai_nodes are rejected",
                      str(ctx.exception))

    def test_ornament_node_prompt_field_rejected(self):
        with self.assertRaises(ValueError):
            parse_style_dna({
                "id": "x", "name": "X",
                "ornament_nodes": [{"anchor": "corner", "kind": "k",
                                    "scale_m": 1.0,
                                    "prompt": "make it pretty"}]})

    def test_v1_range_validation_collects(self):
        with self.assertRaises(ValueError) as ctx:
            parse_style_dna({
                "id": "x", "name": "X", "emphasis": 2.0,
                "tripartite_ratio": [0.5, 0.5, 0.5],
                "rhythm_pattern": "AB-A",
                "lighting_wash_temp_k": 900,
                "wwr_by_orientation": {"south": 1.5, "up": 0.3}})
        msg = str(ctx.exception)
        for field_name in ("emphasis", "tripartite_ratio",
                           "rhythm_pattern", "lighting_wash_temp_k",
                           "wwr_by_orientation"):
            self.assertIn(field_name, msg)

    def test_presets_v1_valid_and_table_values(self):
        for dna in PRESETS.values():
            self.assertEqual(dna.validate(), [], dna.id)
        neo = PRESETS["neo_chinese"]
        self.assertEqual(neo.wwr_map()["south"], 0.48)
        self.assertEqual(neo.eave_depth_m, 1.8)
        self.assertEqual(PRESETS["ando_concrete"].tripartite_ratio,
                         (0.0, 1.0, 0.0))
        self.assertEqual(PRESETS["classical"].arch_rise_ratio, 0.5)


class TestTranslationLoop(unittest.TestCase):
    def test_translate_regenerates_and_compares(self):
        plan = solved_house()
        before_rooms = copy.deepcopy(plan.plan.rooms)
        res = translate_style(plan, PRESETS["neo_chinese"])
        self.assertEqual(plan.plan.rooms, before_rooms)
        # per-orientation WWR honoured above daylight minimum:
        # more glass than the plain baseline, deviation still spoken
        self.assertGreater(
            res.evaluation_after.building_window_wall_ratio,
            res.evaluation_before.building_window_wall_ratio)
        self.assertEqual(res.massing_after.massing.roof, "hip")
        kinds = {d.kind for d in res.degradations}
        self.assertIn("capability_gap", kinds)
        self.assertIn("style_rhythm_missed", kinds)

    def test_conflicts_propose_never_silently_apply(self):
        plan = solved_house()
        res = translate_style(plan, PRESETS["neo_chinese"],
                              neighbor_clearance_m=1.2,
                              max_height_m=5.0)
        by_kind = {c.kind: c for c in res.conflicts}
        self.assertIn("eave_vs_clearance", by_kind)
        self.assertIn("ridge_vs_height_limit", by_kind)
        self.assertFalse(any(c.applied for c in res.conflicts))
        # storey height untouched: no silent arbitration
        self.assertEqual(plan.program.site.floor_height_m, 3.0)

    def test_confirmed_eave_compromise_recorded(self):
        plan = solved_house()
        res = translate_style(plan, PRESETS["neo_chinese"],
                              neighbor_clearance_m=1.2,
                              confirm_compromises=True)
        eave = next(c for c in res.conflicts
                    if c.kind == "eave_vs_clearance")
        self.assertTrue(eave.applied)
        self.assertIn("style_compromise_applied",
                      {d.kind for d in res.degradations})

    def test_shading_gap_names_applicable_segments(self):
        plan = solved_house()
        res = apply_style(plan, PRESETS["neo_chinese"])
        shading = [d.detail for d in res.degradations
                   if "shading" in d.detail]
        self.assertTrue(shading)
        self.assertIn("applicable segments", shading[0])


class TestBlending(unittest.TestCase):
    def test_blend_numeric_interpolates_discrete_named(self):
        blended, notes = blend_styles(PRESETS["ando_concrete"],
                                      PRESETS["neo_chinese"], 0.5)
        self.assertAlmostEqual(sum(blended.tripartite_ratio), 1.0)
        self.assertAlmostEqual(blended.emphasis, -0.25)
        self.assertAlmostEqual(blended.wwr_map()["south"], 0.33)
        self.assertEqual(blended.validate(), [])
        joined = " | ".join(notes)
        self.assertIn("roof: discrete law", joined)
        self.assertIn("materials: discrete palette", joined)
        # unsupported traits union, nothing dropped
        # Increment 75: lattice screens emitted, no longer an
        # unsupported trait of neo_chinese.
        self.assertNotIn("lattice screens",
                         blended.unsupported_traits)
        self.assertIn("formwork tie-hole grid",
                      blended.unsupported_traits)

    def test_blend_endpoints_and_bad_t(self):
        blended, _ = blend_styles(PRESETS["plain"],
                                  PRESETS["nordic_timber"], 0.0)
        self.assertEqual(blended.window_ratio_target, 0.25)
        with self.assertRaises(ValueError):
            blend_styles(PRESETS["plain"], PRESETS["nordic_timber"], 1.5)


if __name__ == "__main__":
    unittest.main()
