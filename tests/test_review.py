import math
import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.compiler.types import (HybridCompileMetrics,
                                  HybridCompiledScene, ShellFace,
                                  ShellMesh)
from parti.review import (check_oscillation, estimate_review_cost,
                          parse_critique, plan_cameras,
                          visual_review_gate)
from parti.style import StyleDNA
from parti.solver import solve


def doc():
    prog = house()
    return BuildingPlan(program=prog, plan=solve(prog))


class TestCameras(unittest.TestCase):
    def test_four_views_deterministic(self):
        a, b = plan_cameras(doc()), plan_cameras(doc())
        self.assertEqual([v.name for v in a.views],
                         ["entrance_eye", "aerial", "interior_out",
                          "facade_closeup"])
        self.assertEqual(a.views, b.views)
        eye = a.views[0]
        self.assertEqual(eye.position_m[2], 1.65)
        self.assertEqual(eye.focal_mm, 35.0)
        # south entrance: camera south of the building, offset in x
        self.assertLess(eye.position_m[1], 0)
        self.assertEqual(a.views[1].focal_mm, 50.0)
        self.assertEqual(a.views[3].focal_mm, 85.0)

    def test_marks_cover_segments_zones_columns(self):
        plan = plan_cameras(doc())
        self.assertIn("roof", plan.mark_targets)
        self.assertTrue(any(k == "wall_segment"
                            for k in plan.mark_targets.values()))
        self.assertTrue(any(k == "column"
                            for k in plan.mark_targets.values()))
        # best-view unknown fallback is stated, not invented
        self.assertTrue(any("best-view" in d.detail
                            for d in plan.degradations))

    def test_cost_stated_and_capped(self):
        cost = estimate_review_cost(views=4, images_per_view=2,
                                    rounds=3)
        self.assertEqual(cost["vision_calls"], 24)
        with self.assertRaises(ValueError):
            estimate_review_cost(rounds=4)


class TestCritiqueSchema(unittest.TestCase):
    def setUp(self):
        self.marks = plan_cameras(doc()).mark_targets
        self.seg = next(k for k, v in self.marks.items()
                        if v == "wall_segment")

    def test_valid_critique_proposals_not_executed(self):
        receipt = parse_critique({
            "dimension_scores": {"entrance_presence": 6.0,
                                 "facade_rhythm": 7.5},
            "critique_summary": "入口压抑，立面节奏尚可",
            "visual_annotations_3d": [
                {"target_id": self.seg, "severity": "medium",
                 "label": "雨棚缺乏仪式感"}],
            "proposed_tool_calls": [
                {"tool": "patch_style_dna",
                 "args": {"patch": [{"op": "replace",
                                     "path": "/eave_depth_m",
                                     "value": 1.2}]},
                 "reason": "deepen entrance canopy"}]},
            self.marks)
        self.assertEqual(receipt.dimension_scores["facade_rhythm"], 7.5)
        self.assertEqual(len(receipt.proposed_tool_calls), 1)

    def test_merged_grade_rejected_by_name(self):
        for banned in ("overall_score", "pass_threshold"):
            with self.assertRaises(ValueError) as ctx:
                parse_critique(
                    {"dimension_scores": {"proportion": 8.0},
                     banned: 8.5}, self.marks)
            self.assertIn("no merged grade", str(ctx.exception))

    def test_unanchored_annotation_and_bad_proposals(self):
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"proportion": 8.0},
                 "visual_annotations_3d": [
                     {"target_id": "that_wall_over_there",
                      "severity": "high", "label": "x"}]}, self.marks)
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"proportion": 8.0},
                 "proposed_tool_calls": [
                     {"tool": "request_bespoke_genai_asset",
                      "args": {}, "reason": "pretty"}]}, self.marks)
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"vibes": 9.0}}, self.marks)

    def test_oscillation_flagged(self):
        history = [{"tool": "patch_style_dna", "target": "eave",
                    "direction": 1}]
        flags = check_oscillation(history, [
            {"tool": "patch_style_dna", "target": "eave",
             "direction": -1}])
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0].kind, "review_oscillation")
        self.assertEqual(check_oscillation(history, [
            {"tool": "patch_style_dna", "target": "eave",
             "direction": 1}]), [])


def _gate_scene():
    """One 20m south wall, no kits: run measures 20m, kit checks
    are named not-measurable (same shape as test_aesthetic_checks)."""
    pts = [(0, 1000, 0), (2000, 1000, 0), (2000, 1000, 600),
           (0, 1000, 600)]
    shell = ShellMesh(
        id="b:shell", building_id="b", style_id="plain",
        vertices_cm=[list(pt) for pt in pts],
        faces=[ShellFace("exterior_wall", "main:south:f0:pier_0",
                         1, [3, 2, 1, 0])])
    return HybridCompiledScene(
        schema_version="2", frame="ue_cm:x_east,y_south,z_up",
        units="cm", scene_name="t", shells=[shell], sweeps=[],
        instances=[], material_palettes={},
        metrics=HybridCompileMetrics(
            building_count=1, shell_count=1, vertex_count=4,
            face_count=1, sweep_count=0, instance_count=0,
            instance_counts_by_role={}, courtyard_count=0,
            styles_used=["plain"]))


class TestVisualReviewGate(unittest.TestCase):
    """Increment 130: deterministic checks before VLM spend."""

    def test_nothing_declared_measures_and_clears(self):
        gate = visual_review_gate(_gate_scene())
        self.assertEqual(gate["decision"], "clear_for_vlm")
        self.assertEqual(gate["vision_calls_planned"], 8)
        self.assertEqual(gate["vision_calls_saved_by_gate"], 0)
        self.assertEqual(gate["thresholds_applied"], {})
        self.assertEqual(gate["deterministic_warnings"], [])
        # Not-measurable is named, never a block.
        self.assertIn("uv_module_scale",
                      gate["not_measurable_named"])
        self.assertNotIn("overall_score", gate)

    def test_declared_breach_blocks_and_saves_calls(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0})
        self.assertEqual(
            gate["decision"],
            "blocked_deterministic_warnings_named")
        self.assertEqual(gate["vision_calls_planned"], 0)
        self.assertEqual(gate["vision_calls_saved_by_gate"], 8)
        self.assertEqual(
            gate["threshold_provenance"]
            ["max_homogeneous_run_m"], "caller_declared")
        self.assertTrue(any("homogeneous_facade_run" in w
                            for w in
                            gate["deterministic_warnings"]))

    def test_override_is_named_not_silent(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0},
            proceed_despite_warnings=True)
        self.assertEqual(gate["decision"],
                         "clear_with_named_override")
        self.assertTrue(gate["override"]["applied"])
        self.assertEqual(gate["vision_calls_planned"], 8)
        self.assertTrue(gate["deterministic_warnings"])

    def test_call_cap_blocks_without_trimming(self):
        gate = visual_review_gate(_gate_scene(),
                                  max_vision_calls=4)
        self.assertEqual(gate["decision"],
                         "blocked_vision_call_cap")
        self.assertEqual(gate["vision_calls_planned"], 0)
        self.assertEqual(
            gate["vision_cost_estimate"]["vision_calls"], 8)

    def test_both_blocks_named_warnings_first(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0},
            max_vision_calls=4)
        self.assertEqual(
            gate["blocking_reasons"],
            ["deterministic_warnings_named",
             "vision_call_cap_exceeded"])
        self.assertEqual(
            gate["decision"],
            "blocked_deterministic_warnings_named")

    def test_style_declared_line_and_caller_override(self):
        dna = StyleDNA(id="plain", name="Plain", max_materials=2)
        gate = visual_review_gate(_gate_scene(), style_dna=dna)
        self.assertEqual(gate["thresholds_applied"],
                         {"max_materials": 2})
        self.assertEqual(
            gate["threshold_provenance"]["max_materials"],
            "style_declared:plain")
        self.assertEqual(gate["style_unset_named"],
                         ["preferred_entry_cue"])
        gate = visual_review_gate(
            _gate_scene(), style_dna=dna,
            thresholds={"max_materials": 5})
        self.assertEqual(gate["thresholds_applied"]
                         ["max_materials"], 5)
        self.assertEqual(
            gate["threshold_provenance"]["max_materials"],
            "caller_declared")

    def test_bad_inputs_named(self):
        scene = _gate_scene()
        for kwargs in ({"views": 0}, {"rounds": True},
                       {"max_vision_calls": 0},
                       {"proceed_despite_warnings": "yes"},
                       {"thresholds": [("x", 1)]},
                       {"rounds": 99}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                visual_review_gate(scene, **kwargs)


if __name__ == "__main__":
    unittest.main()
