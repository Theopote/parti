"""Capture / Set-of-Mark projection contract (increment 9).

Pins the Python-side contract from the sixteenth external concept
(UE Lumen capturer): focal->FOV single conversion point, every
undrawn mark named with a reason, occluded marks never labelled
visible, and capture receipts where a path is not proof of a save.
UE mechanics themselves are unverified spike work.
"""
import unittest
from pathlib import Path

from parti.review import (CameraView, focal_to_hfov_deg,
                          project_marks, validate_capture_results)

ROOT = Path(__file__).resolve().parent.parent

VIEW = CameraView(name="entrance_eye", position_m=(6.0, -12.0, 1.65),
                  look_at_m=(6.0, 0.0, 1.65), focal_mm=35.0,
                  purpose="test")


class TestFocalConversion(unittest.TestCase):
    def test_planned_focals_convert(self):
        # UE FOVAngle is horizontal; full-frame 36 mm reference.
        self.assertAlmostEqual(focal_to_hfov_deg(35.0), 54.43, places=1)
        self.assertAlmostEqual(focal_to_hfov_deg(24.0), 73.74, places=1)
        self.assertAlmostEqual(focal_to_hfov_deg(50.0), 39.60, places=1)
        self.assertAlmostEqual(focal_to_hfov_deg(85.0), 23.91, places=1)

    def test_hardcoded_60_matches_no_planned_view(self):
        for focal in (24.0, 35.0, 50.0, 85.0):
            self.assertGreater(abs(focal_to_hfov_deg(focal) - 60.0), 3.0)

    def test_nonpositive_focal_rejected(self):
        with self.assertRaises(ValueError):
            focal_to_hfov_deg(0.0)


class TestProjectMarks(unittest.TestCase):
    def test_centre_mark_visible_at_centre(self):
        out = project_marks(VIEW, {"wall_s": (6.0, 0.0, 1.65)})
        label = out["labels"][0]
        self.assertEqual(label["status"], "visible")
        self.assertAlmostEqual(label["screen_px"][0], 640.0, places=6)
        self.assertAlmostEqual(label["screen_px"][1], 360.0, places=6)
        self.assertEqual(out["degradations"], [])

    def test_behind_and_out_of_frame_named_not_dropped(self):
        out = project_marks(VIEW, {
            "wall_behind": (6.0, -20.0, 1.65),
            "wall_far_side": (60.0, 0.0, 1.65),
            "wall_s": (6.0, 0.0, 1.65),
        })
        status = {l["id"]: l["status"] for l in out["labels"]}
        self.assertEqual(status["wall_behind"], "behind")
        self.assertEqual(status["wall_far_side"], "out_of_frame")
        named = " ".join(d.detail for d in out["degradations"])
        self.assertIn("wall_behind", named)
        self.assertIn("wall_far_side", named)
        self.assertIn("must not infer it absent", named)

    def test_edge_clipped_named(self):
        # Just inside the frame edge: drawn label would clip, so it
        # is reported edge_clipped instead of silently filtered.
        out = project_marks(VIEW, {"wall_edge": (11.9, 0.0, 1.65)},
                            margin_px=200.0)
        self.assertEqual(out["labels"][0]["status"], "edge_clipped")
        self.assertEqual(len(out["degradations"]), 1)

    def test_occluded_never_labelled_visible(self):
        out = project_marks(VIEW, {"wall_s": (6.0, 0.0, 1.65)},
                            occluded_ids={"wall_s"})
        self.assertEqual(out["labels"][0]["status"], "occluded")
        self.assertIn("occluded", out["degradations"][0].detail)


class TestCaptureReceipt(unittest.TestCase):
    def _ok(self, view):
        return {"view": view, "clean_path": f"{view}_clean.jpg",
                "som_path": f"{view}_som.jpg", "clean_saved": True,
                "som_saved": True, "error": ""}

    def test_whole_batch_passes(self):
        results = [self._ok("entrance_eye"), self._ok("aerial")]
        self.assertEqual(
            validate_capture_results(results,
                                     ["entrance_eye", "aerial"]), [])

    def test_path_without_save_is_named(self):
        # The source concept's failure mode: Save returned false,
        # path reported anyway.
        bad = self._ok("aerial")
        bad["clean_saved"] = False
        degradations = validate_capture_results(
            [self._ok("entrance_eye"), bad],
            ["entrance_eye", "aerial"])
        self.assertEqual(len(degradations), 1)
        self.assertIn("aerial", degradations[0].detail)
        self.assertIn("not proof", degradations[0].detail)

    def test_missing_and_error_views_named(self):
        err = self._ok("aerial")
        err["error"] = "spawn failed"
        degradations = validate_capture_results(
            [err], ["entrance_eye", "aerial"])
        messages = " ".join(d.detail for d in degradations)
        self.assertIn("entrance_eye missing", messages)
        self.assertIn("spawn failed", messages)


class TestCapturerDraft(unittest.TestCase):
    def test_draft_honesty_and_corrections_encoded(self):
        header = (ROOT / "ue-skeleton/Source/PartiEditor/Public"
                  "/Capture/PartiLumenCapturer.h").read_text()
        self.assertIn("UNVERIFIED", header)
        self.assertNotIn("Tectonic", header)
        for token in ("bCleanSaved", "bSoMSaved", "DroppedLabels",
                      "OnCancelled", "HorizontalFovDegrees",
                      "exactly once"):
            self.assertIn(token, header)


if __name__ == "__main__":
    unittest.main()
