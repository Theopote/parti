"""Increment 132: WP-6 EdMode fourth step -- drag-time ghost box.

Increment 123 previewed only a number. The ghost is the dragged
node's box after the exact _drag semantics, 8 corners pre-mirrored
to UE cm, drawn locally by the EdMode with no backend call until
release. It is the node box only -- roofs, facade grammar,
openings and kit instances are named as not previewed, so the
ghost never impersonates the recompiled scene. A would-collapse
delta is not clamped and its inverted box is not drawn. C++ is
pinned by source assertions only -- not compiled here; ghost
landing and drag feel wait for Navi's UE 5.8.4 machine.
"""
import unittest
from pathlib import Path

from parti.form_grammar import FormNode, FormRecipe
from parti.sculpt import SculptDrag, sculpt_ghost_preview

ROOT = Path(__file__).resolve().parents[1]
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"
EDMODE_H = (EDITOR / "Public/EditorModes/PartiSculptEdMode.h"
            ).read_text(encoding="utf-8")
EDMODE_CPP = (EDITOR / "Private/EditorModes/PartiSculptEdMode.cpp"
              ).read_text(encoding="utf-8")


def _node(**kw):
    base = dict(id="mass", op="base_mass", role="main",
                x_m=2.0, y_m=3.0, z_m=0.0, w_m=10.0, d_m=8.0,
                h_m=6.0)
    base.update(kw)
    return FormNode(**base)


class TestGhostPreview(unittest.TestCase):
    def test_east_face_ghost_grows_width_only(self):
        ghost = sculpt_ghost_preview(_node(), "east", 2.0)
        self.assertEqual(ghost["status"], "ghost_preview")
        self.assertTrue(ghost["drawable"])
        self.assertEqual(ghost["changed_fields"], ["w_m"])
        self.assertEqual(ghost["ghost_bounds_m"]["w_m"], 12.0)
        self.assertEqual(ghost["ghost_bounds_m"]["x_m"], 2.0)
        self.assertEqual(len(ghost["ghost_corners_ue_cm"]), 8)
        # East top corner: recipe (14, 3, 6) -> UE cm y-mirrored.
        self.assertIn([1400.0, -300.0, 600.0],
                      ghost["ghost_corners_ue_cm"])
        self.assertIn("node box only", " ".join(ghost["notes"]))
        self.assertIn("no backend call", " ".join(ghost["notes"]))

    def test_west_face_ghost_moves_min_corner_outward(self):
        ghost = sculpt_ghost_preview(_node(), "west", 1.5)
        self.assertEqual(ghost["changed_fields"], ["x_m", "w_m"])
        self.assertEqual(ghost["ghost_bounds_m"]["x_m"], 0.5)
        self.assertEqual(ghost["ghost_bounds_m"]["w_m"], 11.5)

    def test_rotate_ghost_turns_about_footprint_centre(self):
        ghost = sculpt_ghost_preview(_node(), "rotate", 90.0)
        self.assertEqual(ghost["unit"], "deg")
        self.assertEqual(ghost["changed_fields"], ["rotation_deg"])
        # Centre (7, 7) is invariant: corner recipe (2, 3) rotates
        # CCW about it to (11, 2) -> UE (1100, -200, 0).
        self.assertIn([1100.0, -200.0, 0.0],
                      ghost["ghost_corners_ue_cm"])

    def test_zero_delta_named_unchanged(self):
        ghost = sculpt_ghost_preview(_node(), "top", 0.0)
        self.assertEqual(ghost["status"], "unchanged_zero_delta")
        self.assertEqual(ghost["changed_fields"], [])
        self.assertEqual(ghost["ghost_corners_ue_cm"],
                         ghost["original_corners_ue_cm"])

    def test_would_collapse_named_not_drawn_not_clamped(self):
        ghost = sculpt_ghost_preview(_node(), "east", -9.9)
        self.assertEqual(ghost["status"], "would_collapse_named")
        self.assertTrue(ghost["would_collapse"])
        self.assertFalse(ghost["drawable"])
        self.assertEqual(ghost["ghost_corners_ue_cm"], [])
        self.assertEqual(len(ghost["original_corners_ue_cm"]), 8)
        # Bounds report the true (collapsing) value, not a clamp.
        self.assertAlmostEqual(ghost["ghost_bounds_m"]["w_m"], 0.1)
        self.assertIn("not clamped", " ".join(ghost["notes"]))

    def test_bad_delta_and_handle_refused_by_name(self):
        with self.assertRaises(ValueError):
            sculpt_ghost_preview(_node(), "east", float("nan"))
        with self.assertRaises(ValueError):
            sculpt_ghost_preview(_node(), "east", True)
        with self.assertRaises(ValueError):
            sculpt_ghost_preview(_node(), "diagonal", 1.0)

    def test_drag_preview_carries_ghost_recipe_untouched(self):
        recipe = FormRecipe(name="ghost-test", style_id="plain",
                            nodes=[_node()])
        drag = SculptDrag(recipe, "mass", "east", (12.0, 7.0, 3.0))
        preview = drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertEqual(preview["delta"], 2.0)
        self.assertEqual(preview["ghost"]["status"], "ghost_preview")
        self.assertEqual(
            preview["ghost"]["ghost_bounds_m"]["w_m"], 12.0)
        self.assertEqual(recipe.nodes[0].w_m, 10.0)


class TestGhostUeWiring(unittest.TestCase):
    def test_edmode_draws_local_ghost_box(self):
        self.assertIn("DrawGhostBox", EDMODE_CPP)
        self.assertIn("sculpt_ghost_preview", EDMODE_CPP)
        self.assertIn("bounds_m", EDMODE_CPP)
        self.assertIn("ghost box + live recompile", EDMODE_CPP)  # 151
        self.assertIn("not previewed", EDMODE_H)
        self.assertIn("swap_scene", EDMODE_H)  # 151 live


if __name__ == "__main__":
    unittest.main()
