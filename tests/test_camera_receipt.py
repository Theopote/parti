"""Camera adjustment receipt (increment 10, eighteenth concept).

Occlusion search and fallback selection are adopted behaviour;
their silence is not. Every moved camera, missing view and
fallback zone is named. See docs/visual-review.md.
"""
import unittest
from pathlib import Path

from parti.review import (CameraPlan, CameraView, adjust_camera,
                          choose_interior_zone, validate_camera_plan)

ROOT = Path(__file__).resolve().parent.parent
HEADER = (ROOT / "ue-skeleton" / "Source" / "PartiEditor" / "Public"
          / "Capture" / "PartiCameraDirector.h")


def view(name):
    return CameraView(name=name, position_m=(0, -12, 1.65),
                      look_at_m=(0, 0, 2.0), focal_mm=35.0,
                      purpose="test")


class TestAdjustCamera(unittest.TestCase):
    def test_move_recorded_with_reason(self):
        moved, deg = adjust_camera(
            view("entrance_eye"),
            "occlusion: yaw +15 deg candidate blocked, +30 used",
            position_m=(3.0, -11.0, 1.65))
        self.assertEqual(moved.position_m, (3.0, -11.0, 1.65))
        self.assertEqual(len(moved.adjustments), 1)
        self.assertEqual(deg.kind, "camera_adjusted")

    def test_reason_mandatory(self):
        with self.assertRaises(ValueError):
            adjust_camera(view("aerial"), "  ")


class TestValidatePlan(unittest.TestCase):
    def test_empty_plan_names_every_missing_view(self):
        degs = validate_camera_plan(CameraPlan())
        self.assertEqual(len(degs), 4)
        self.assertTrue(all(d.kind == "capability_gap" for d in degs))

    def test_full_plan_quiet(self):
        plan = CameraPlan(views=[view(n) for n in (
            "entrance_eye", "aerial", "interior_out",
            "facade_closeup")])
        self.assertEqual(validate_camera_plan(plan), [])


class TestChooseInteriorZone(unittest.TestCase):
    def test_high_daylight_scenic_wins_quietly(self):
        chosen, degs = choose_interior_zone([
            {"id": "lobby", "daylight_priority": "high",
             "area_m2": 40, "has_scenic_anchor": True,
             "touches_exterior": True},
            {"id": "store", "daylight_priority": "none",
             "area_m2": 90}])
        self.assertEqual(chosen["id"], "lobby")
        self.assertEqual(degs, [])

    def test_fallback_named(self):
        chosen, degs = choose_interior_zone([
            {"id": "gallery", "daylight_priority": "diffused_only",
             "area_m2": 60, "has_scenic_anchor": True}])
        self.assertEqual(chosen["id"], "gallery")
        self.assertEqual([d.kind for d in degs], ["camera_adjusted"])

    def test_no_candidate_named_gap(self):
        chosen, degs = choose_interior_zone([])
        self.assertIsNone(chosen)
        self.assertEqual([d.kind for d in degs], ["capability_gap"])


class TestCameraHeaderDraft(unittest.TestCase):
    def test_header_unverified_and_receipted(self):
        text = HEADER.read_text()
        self.assertIn("UNVERIFIED", text)
        self.assertNotIn("Tectonic", text)
        for field in ("FPartiCameraReceipt", "ActorsToIgnore",
                      "facade_closeup", "best-view"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()
