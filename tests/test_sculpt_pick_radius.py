"""Increment 138: WP-6 EdMode fifth step -- screen-space pick radius.

Increment 123 named its gap: a fixed 60 cm world pick radius grabs
far handles zoomed out and misses anchors under the cursor zoomed
in. The tolerance is now the caller's explicit pixel radius,
converted per anchor at its own depth (perspective frustum height
2*depth*tan(fov/2) over viewport height), and the ray pick the
viewport actually performs lives in the Python contract. Bad screen
inputs are refused by name, never replaced with a default radius;
anchors behind the camera are excluded and counted; orthographic
viewports keep an explicit world radius in the C++ and are named
as such. C++ pinned by source assertions only -- not compiled.
"""
import math
import unittest
from pathlib import Path

from parti.form_grammar import FormNode, FormRecipe
from parti.sculpt import (pick_sculpt_handle_by_ray,
                          screen_pick_radius_m)

ROOT = Path(__file__).resolve().parents[1]
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"
EDMODE_H = (EDITOR / "Public/EditorModes/PartiSculptEdMode.h"
            ).read_text(encoding="utf-8")
EDMODE_CPP = (EDITOR / "Private/EditorModes/PartiSculptEdMode.cpp"
              ).read_text(encoding="utf-8")


def _recipe(**kw):
    base = dict(id="mass", op="base_mass", role="main",
                x_m=2.0, y_m=3.0, z_m=0.0, w_m=10.0, d_m=8.0,
                h_m=6.0)
    base.update(kw)
    return FormRecipe(name="pick-test", style_id="plain",
                      nodes=[FormNode(**base)])


class TestScreenPickRadius(unittest.TestCase):
    def test_formula_at_depth(self):
        # fov 90, height 1000 px, depth 10 m: frustum height 20 m,
        # 0.02 m/px, 14 px -> 0.28 m.
        r = screen_pick_radius_m(14, 1000, 90.0, 10.0)
        self.assertAlmostEqual(r["metres_per_pixel"], 0.02)
        self.assertAlmostEqual(r["radius_m"], 0.28)
        self.assertEqual(r["schema"], "parti-sculpt-pick-radius-v1")

    def test_radius_scales_with_depth_not_fixed_world(self):
        near = screen_pick_radius_m(14, 1000, 60.0, 5.0)
        far = screen_pick_radius_m(14, 1000, 60.0, 50.0)
        self.assertAlmostEqual(far["radius_m"],
                               near["radius_m"] * 10, places=5)

    def test_bad_inputs_refused_by_name_no_default(self):
        for args in [(0, 1000, 60.0, 10.0), (14, 0, 60.0, 10.0),
                     (14, 1000.5, 60.0, 10.0), (14, 1000, 0.0, 10.0),
                     (14, 1000, 180.0, 10.0), (14, 1000, 60.0, 0.0),
                     (True, 1000, 60.0, 10.0)]:
            with self.assertRaises(ValueError):
                screen_pick_radius_m(*args)


class TestPickByRay(unittest.TestCase):
    # East anchor (12, 7, 3). Camera at (12, -13, 3) looking +y:
    # east anchor depth 20 m; fov 90 / 1000 px -> 0.04 m/px there.
    def _pick(self, origin, direction=(0.0, 1.0, 0.0), px=14, **kw):
        return pick_sculpt_handle_by_ray(
            _recipe(), origin, direction, px, 1000, 90.0, **kw)

    def test_ray_through_anchor_picks_it(self):
        pick = self._pick((12.0, -13.0, 3.0))
        self.assertEqual(pick["status"], "picked")
        self.assertEqual((pick["node_id"], pick["handle"]),
                         ("mass", "east"))
        self.assertAlmostEqual(pick["distance_px"], 0.0)
        self.assertAlmostEqual(pick["depth_m"], 20.0)

    def test_pixel_tolerance_not_world(self):
        # Ray 0.4 m east of the anchor at 20 m depth = 10 px: inside
        # 14 px although beyond a 0.28 m-at-10 m world radius.
        pick = self._pick((12.4, -13.0, 3.0))
        self.assertEqual(pick["status"], "picked")
        self.assertAlmostEqual(pick["distance_px"], 10.0, places=4)
        # Same 0.4 m offset from 2 m depth = 100 px: no pick, and
        # the nearest anchor is named with its screen distance.
        near = self._pick((12.4, 5.0, 3.0))
        self.assertEqual(near["status"],
                         "no_handle_within_threshold")
        self.assertEqual(near["nearest"], "mass.east")
        self.assertGreater(near["nearest_distance_px"], 14)

    def test_behind_camera_excluded_and_counted(self):
        pick = self._pick((12.0, 30.0, 3.0))  # looking +y, away
        self.assertEqual(pick["status"],
                         "no_handle_in_front_of_camera")
        self.assertEqual(pick["anchors_behind_camera"], 9)

    def test_locked_pickable_flagged_and_tie_named(self):
        # Ray through the centre anchor (7, 7, 3) also passes the
        # south/north anchors: all at 0 px, tie broken by handle
        # order (north first) and every tied handle named.
        pick = self._pick((7.0, -13.0, 3.0),
                          locked_node_ids=("mass",))
        self.assertEqual(pick["status"], "picked")
        self.assertEqual(pick["handle"], "north")
        self.assertEqual(pick["tied_with"],
                         ["mass.south", "mass.move_x",
                          "mass.move_y", "mass.move_z"])
        self.assertTrue(pick["locked"])

    def test_bad_ray_and_screen_inputs_refused(self):
        with self.assertRaises(ValueError):
            self._pick((0, 0, 0), direction=(0.0, 0.0, 0.0))
        with self.assertRaises(ValueError):
            self._pick((0, 0, 0), px=0)
        with self.assertRaises(ValueError):
            self._pick((12.0, -13.0, 3.0),
                       locked_node_ids=("ghost",))


class TestEdModeSourcePins(unittest.TestCase):
    def test_pixel_radius_wired_ortho_named(self):
        self.assertIn("PickRadiusPx = 14.0", EDMODE_H)
        self.assertIn("OrthoPickRadiusCm = 60.0", EDMODE_H)
        self.assertIn("screen_pick_radius_m", EDMODE_H)
        self.assertIn("IsOrtho()", EDMODE_CPP)
        self.assertIn("ViewFOV", EDMODE_CPP)
        self.assertIn("orthographic world radius", EDMODE_CPP)
        self.assertIn("unusable for the screen-space pick",
                      EDMODE_CPP)


if __name__ == "__main__":
    unittest.main()
