import math
import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.review import (check_oscillation, estimate_review_cost,
                          parse_critique, plan_cameras)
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


if __name__ == "__main__":
    unittest.main()
