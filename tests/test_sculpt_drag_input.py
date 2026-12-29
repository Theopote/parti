"""Increment 123: WP-6 EdMode third step -- mouse drag input.

Increment 122 drew the anchors; the drag itself (pick, ray-to-delta
projection, preview, commit/cancel) now lives in the Python contract
so it is verifiable without UE, and the EdMode wires InputKey /
MouseMove to the same semantics, sending one SculptFormNode round
trip on release. Locked presses refuse by name, a ray parallel to
its drag plane is refused rather than read as zero, previews name
would-collapse before release and never recompile, and a finished
drag cannot be reused. C++ is pinned by source assertions only --
not compiled here; anchor landing and drag feel wait for the real
machine, named as such in the mode itself.
"""
import math
import unittest
from pathlib import Path

from parti.form_grammar import FormNode, FormRecipe
from parti.sculpt import (SculptDrag, apply_sculpt_ops,
                          pick_sculpt_handle, ray_drag_delta)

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
    return FormRecipe(name="drag-test", style_id="plain",
                      nodes=[FormNode(**base)])


class TestPick(unittest.TestCase):
    def test_nearest_anchor_picked_with_distance(self):
        # East anchor is (12, 7, 3); press 0.4 m off it.
        pick = pick_sculpt_handle(_recipe(), (12.4, 7.0, 3.0), 1.0)
        self.assertEqual(pick["status"], "picked")
        self.assertEqual((pick["node_id"], pick["handle"]),
                         ("mass", "east"))
        self.assertAlmostEqual(pick["distance_m"], 0.4)
        self.assertFalse(pick["locked"])

    def test_beyond_threshold_picks_nothing_and_names_nearest(self):
        pick = pick_sculpt_handle(_recipe(), (30.0, 30.0, 30.0), 1.0)
        self.assertEqual(pick["status"],
                         "no_handle_within_threshold")
        self.assertIn(".", pick["nearest"])
        self.assertGreater(pick["nearest_distance_m"], 1.0)

    def test_locked_node_pickable_and_flagged(self):
        pick = pick_sculpt_handle(_recipe(), (12.0, 7.0, 3.0), 1.0,
                                  locked_node_ids=("mass",))
        self.assertEqual(pick["status"], "picked")
        self.assertTrue(pick["locked"])

    def test_move_handles_tie_named_deterministic(self):
        # move_x/y/z share the centre anchor (7, 7, 3).
        pick = pick_sculpt_handle(_recipe(), (7.0, 7.0, 3.0), 0.5)
        self.assertEqual(pick["handle"], "move_x")
        self.assertEqual(pick["tied_with"],
                         ["mass.move_y", "mass.move_z"])

    def test_bad_threshold_and_unknown_locked_refused(self):
        with self.assertRaises(ValueError):
            pick_sculpt_handle(_recipe(), (0, 0, 0), 0.0)
        with self.assertRaises(ValueError):
            pick_sculpt_handle(_recipe(), (0, 0, 0), 1.0,
                               locked_node_ids=("ghost",))


class TestRayDragDelta(unittest.TestCase):
    def test_east_drag_projects_onto_axis(self):
        node = _recipe().nodes[0]
        # Camera south of the east face looking north (+y); mouse
        # ray hits the drag plane 2 m east of the grab point.
        delta = ray_drag_delta(node, "east", (12.0, 7.0, 3.0),
                               (14.0, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(delta, 2.0)

    def test_west_positive_delta_moves_outward(self):
        node = _recipe().nodes[0]
        # West anchor (2, 7, 3); dragging 1.5 m further west (-x)
        # is a positive delta (face moves outward, width grows).
        delta = ray_drag_delta(node, "west", (2.0, 7.0, 3.0),
                               (0.5, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(delta, 1.5)

    def test_top_drag_vertical(self):
        node = _recipe().nodes[0]
        delta = ray_drag_delta(node, "top", (7.0, 7.0, 6.0),
                               (7.0, -10.0, 9.0), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(delta, 3.0)

    def test_ray_down_the_axis_refused_by_name(self):
        node = _recipe().nodes[0]
        with self.assertRaisesRegex(ValueError, "parallel"):
            ray_drag_delta(node, "east", (12.0, 7.0, 3.0),
                           (30.0, 7.0, 3.0), (-1.0, 0.0, 0.0))

    def test_rotate_quarter_turn_ccw(self):
        node = _recipe().nodes[0]
        # Grab at east anchor (12, 7, top z=6), pivot (7, 7); ray
        # from above hits the horizontal plane at (7, 12): +90 deg.
        delta = ray_drag_delta(node, "rotate", (12.0, 7.0, 6.0),
                               (7.0, 12.0, 30.0), (0.0, 0.0, -1.0))
        self.assertAlmostEqual(delta, 90.0)

    def test_rotate_level_ray_refused(self):
        node = _recipe().nodes[0]
        with self.assertRaisesRegex(ValueError, "parallel"):
            ray_drag_delta(node, "rotate", (12.0, 7.0, 6.0),
                           (7.0, -10.0, 6.0), (0.0, 1.0, 0.0))


class TestSculptDrag(unittest.TestCase):
    def _drag_east(self, **kw):
        return SculptDrag(_recipe(), "mass", "east",
                          (12.0, 7.0, 3.0), **kw)

    def test_preview_then_commit_one_op_applies(self):
        drag = self._drag_east()
        preview = drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertEqual(preview["delta"], 2.0)
        self.assertFalse(preview["would_collapse"])
        self.assertTrue(any("no recompile until release" in n
                            for n in preview["notes"]))
        done = drag.commit()
        self.assertEqual(done["status"], "committed")
        receipt = apply_sculpt_ops(_recipe(), [done["op"]])
        self.assertEqual(receipt.status, "applied")
        self.assertEqual(receipt.recipe.nodes[0].w_m, 12.0)

    def test_locked_refused_at_grab(self):
        drag = self._drag_east(locked_node_ids=("mass",))
        self.assertEqual(drag.status, "refused_locked")
        with self.assertRaisesRegex(ValueError, "already finished"):
            drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))

    def test_snap_and_zero_commit_named_noop(self):
        drag = self._drag_east(snap_m=0.5)
        preview = drag.preview((12.2, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertEqual(preview["delta"], 0.0)
        self.assertTrue(any("snapped" in n
                            for n in preview["notes"]))
        done = drag.commit()
        self.assertEqual(done["status"], "noop")
        self.assertIsNone(done["op"])

    def test_would_collapse_named_in_preview_not_clamped(self):
        drag = self._drag_east()
        # Drag east face 9.9 m inward: w 10 -> 0.1 < MIN_DIM_M.
        preview = drag.preview((2.1, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertAlmostEqual(preview["delta"], -9.9)
        self.assertTrue(preview["would_collapse"])
        self.assertTrue(any("not clamped" in n
                            for n in preview["notes"]))
        # Commit still sends the op; apply rejects by name.
        done = drag.commit()
        receipt = apply_sculpt_ops(_recipe(), [done["op"]])
        self.assertEqual(receipt.status, "rejected")

    def test_cancel_and_finished_drag_reuse_refused(self):
        drag = self._drag_east()
        drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertEqual(drag.cancel()["status"], "cancelled")
        with self.assertRaisesRegex(ValueError, "already finished"):
            drag.commit()

    def test_unknown_node_and_handle_refused(self):
        with self.assertRaises(ValueError):
            SculptDrag(_recipe(), "ghost", "east", (0, 0, 0))
        with self.assertRaises(ValueError):
            SculptDrag(_recipe(), "mass", "diagonal", (0, 0, 0))


class TestEdModeSourcePins(unittest.TestCase):
    def test_mouse_input_wired_to_sculpt_round_trip(self):
        self.assertIn("InputKey", EDMODE_H)
        self.assertIn("MouseMove", EDMODE_H)
        self.assertIn("EKeys::LeftMouseButton", EDMODE_CPP)
        self.assertIn("EKeys::Escape", EDMODE_CPP)
        self.assertIn("SculptFormNodeLive", EDMODE_CPP)  # 151 live
        self.assertIn("PickRadiusPx", EDMODE_CPP)  # inc. 138

    def test_locked_press_and_parallel_ray_named(self):
        self.assertIn("is locked", EDMODE_CPP)
        self.assertIn("looking down the drag axis", EDMODE_CPP)
        self.assertIn("live pipeline", EDMODE_CPP)  # 151

    def test_boundary_stated_not_compiled(self):
        self.assertIn("not\n * compiled", EDMODE_H)
        self.assertIn("live recompile during the drag is", EDMODE_H)


if __name__ == "__main__":
    unittest.main()
