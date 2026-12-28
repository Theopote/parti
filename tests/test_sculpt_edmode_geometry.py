"""Increment 122: WP-6 EdMode second step -- drag geometry contract.

Increment 121 gave the viewport node bounds and handle names, but
not where a handle sits or which way a positive drag moves; the
EdMode would have had to re-derive sign conventions (west/south
positive deltas move outward along -x/-y), rotation, and the UE
y-mirror on its own. Now the manifest carries anchor + drag
direction in recipe space and pre-converted for UE, Python owns
the drag-vector-to-delta projection the mouse handler will call,
and the UE side stores the manifest and registers an EdMode that
draws the anchors. C++ is pinned by source assertions only -- not
compiled here; mouse drag input in the viewport is the next step,
named as such in the mode itself.
"""
import math
import unittest
from pathlib import Path

from parti.form_grammar import FormNode, FormRecipe
from parti.sculpt import (SculptOp, apply_sculpt_ops,
                          drag_delta_from_points, handle_anchor_m,
                          handle_drag_direction,
                          sculpt_handle_manifest)

ROOT = Path(__file__).resolve().parents[1]
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"
CLIENT_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public/Network"
            / "PartiBackendClient.h").read_text(encoding="utf-8")
CLIENT_CPP = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/Network"
              / "PartiBackendClient.cpp").read_text(encoding="utf-8")
ACTOR_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public/Actors"
           / "PartiBuildingActor.h").read_text(encoding="utf-8")
ACTOR_CPP = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/Actors"
             / "PartiBuildingActor.cpp").read_text(encoding="utf-8")
EDMODE_H = (EDITOR / "Public/EditorModes/PartiSculptEdMode.h"
            ).read_text(encoding="utf-8")
EDMODE_CPP = (EDITOR / "Private/EditorModes/PartiSculptEdMode.cpp"
              ).read_text(encoding="utf-8")
MODULE_CPP = (EDITOR / "Private/PartiEditorModule.cpp"
              ).read_text(encoding="utf-8")


def _node(**kw):
    base = dict(id="mass", op="base_mass", role="main",
                x_m=2.0, y_m=3.0, z_m=0.0, w_m=10.0, d_m=8.0,
                h_m=6.0)
    base.update(kw)
    return FormNode(**base)


class TestAnchorsAndDirections(unittest.TestCase):
    def test_face_anchors_and_outward_signs(self):
        node = _node()
        self.assertEqual(handle_anchor_m(node, "top"), (7.0, 7.0, 6.0))
        self.assertEqual(handle_anchor_m(node, "east"),
                         (12.0, 7.0, 3.0))
        self.assertEqual(handle_anchor_m(node, "west"), (2.0, 7.0, 3.0))
        self.assertEqual(handle_anchor_m(node, "north"),
                         (7.0, 11.0, 3.0))
        self.assertEqual(handle_anchor_m(node, "south"), (7.0, 3.0, 3.0))
        # Positive delta grows the mass: west/south faces move
        # outward along the negative axis.
        self.assertEqual(handle_drag_direction(node, "west"),
                         (-1.0, 0.0, 0.0))
        self.assertEqual(handle_drag_direction(node, "south"),
                         (0.0, -1.0, 0.0))
        self.assertEqual(handle_drag_direction(node, "east"),
                         (1.0, 0.0, 0.0))
        self.assertEqual(handle_drag_direction(node, "top"),
                         (0.0, 0.0, 1.0))

    def test_anchor_moves_with_the_face_it_drags(self):
        # The contract the EdMode relies on: applying +delta moves
        # the dragged face's anchor by delta along drag_direction,
        # and leaves the opposite face where it was.
        recipe = FormRecipe(name="t", style_id="plain",
                            nodes=[_node()])
        for handle in ("top", "east", "west", "north", "south",
                       "move_x", "move_y", "move_z"):
            before = handle_anchor_m(recipe.nodes[0], handle)
            direction = handle_drag_direction(recipe.nodes[0], handle)
            receipt = apply_sculpt_ops(
                recipe, [SculptOp("mass", handle, 1.5)])
            self.assertEqual(receipt.status, "applied", handle)
            after = handle_anchor_m(receipt.recipe.nodes[0], handle)
            for i in range(3):
                self.assertAlmostEqual(
                    after[i] - before[i], 1.5 * direction[i],
                    places=6, msg=handle)

    def test_rotated_node_face_anchor_and_direction_rotate(self):
        node = _node(rotation_deg=90.0)
        # East face centre (12,7) rotated CCW about centre (7,7).
        self.assertEqual(handle_anchor_m(node, "east"),
                         (7.0, 12.0, 3.0))
        self.assertEqual(handle_drag_direction(node, "east"),
                         (0.0, 1.0, 0.0))
        # move_* translates in recipe axes regardless of rotation.
        self.assertEqual(handle_drag_direction(node, "move_x"),
                         (1.0, 0.0, 0.0))
        self.assertEqual(handle_anchor_m(node, "move_x"),
                         (7.0, 7.0, 3.0))

    def test_unknown_handle_named(self):
        with self.assertRaises(ValueError) as ctx:
            handle_anchor_m(_node(), "bottom")
        self.assertIn("bottom", str(ctx.exception))


class TestDragProjection(unittest.TestCase):
    def test_linear_projection_ignores_sideways_motion(self):
        node = _node()
        # Dragging west handle 2 m west and 5 m north: only the
        # west component counts, as a positive (growing) delta.
        delta = drag_delta_from_points(
            node, "west", (2.0, 7.0, 3.0), (0.0, 12.0, 3.0))
        self.assertEqual(delta, 2.0)
        delta = drag_delta_from_points(
            node, "top", (7.0, 7.0, 6.0), (9.0, 9.0, 4.5))
        self.assertEqual(delta, -1.5)

    def test_rotate_delta_is_signed_ccw_degrees(self):
        node = _node()
        anchor = handle_anchor_m(node, "rotate")
        self.assertEqual(anchor, (12.0, 7.0, 6.0))
        # Quarter turn CCW about centre (7,7): east point -> north.
        delta = drag_delta_from_points(
            node, "rotate", anchor, (7.0, 12.0, 6.0))
        self.assertAlmostEqual(delta, 90.0)
        delta = drag_delta_from_points(
            node, "rotate", anchor, (7.0, 2.0, 6.0))
        self.assertAlmostEqual(delta, -90.0)

    def test_rotate_through_pivot_refused_by_name(self):
        with self.assertRaises(ValueError) as ctx:
            drag_delta_from_points(
                _node(), "rotate", (7.0, 7.0, 6.0), (12.0, 7.0, 6.0))
        self.assertIn("footprint centre", str(ctx.exception))

    def test_malformed_points_named(self):
        for bad in ((1.0, 2.0), (1.0, 2.0, math.inf), "xyz", None):
            with self.assertRaises(ValueError):
                drag_delta_from_points(_node(), "top", bad,
                                       (0.0, 0.0, 0.0))


class TestManifestGeometry(unittest.TestCase):
    def test_manifest_carries_ue_preconverted_geometry(self):
        recipe = FormRecipe(name="t", style_id="plain",
                            nodes=[_node()])
        manifest = sculpt_handle_manifest(recipe)
        handles = {h["handle"]: h
                   for h in manifest["nodes"][0]["handles"]}
        north = handles["north"]
        self.assertEqual(north["anchor_m"],
                         {"x_m": 7.0, "y_m": 11.0, "z_m": 3.0})
        # UE: cm, y south (mirrored) -- converted here, not in C++.
        self.assertEqual(north["anchor_ue_cm"], [700.0, -1100.0, 300.0])
        self.assertEqual(north["drag_direction"], [0.0, 1.0, 0.0])
        self.assertEqual(north["drag_direction_ue"], [0.0, -1.0, 0.0])
        self.assertEqual(north["drag_kind"], "linear")
        rotate = handles["rotate"]
        self.assertEqual(rotate["drag_kind"], "angular")
        self.assertEqual(rotate["pivot_m"], {"x_m": 7.0, "y_m": 7.0})
        self.assertEqual(rotate["radius_m"], 5.0)
        self.assertNotIn("pivot_m", north)


class TestUeEdModeWiring(unittest.TestCase):
    def test_client_and_actor_carry_handles_manifest(self):
        self.assertIn("HandlesJson", CLIENT_H)
        self.assertIn('ExtractObjectFieldJson(Root, '
                      'TEXT("sculpt_handles"))', CLIENT_CPP)
        self.assertIn("LastSculptHandlesJson", ACTOR_H)
        self.assertIn("LastSculptHandlesJson = HandlesJson", ACTOR_CPP)
        # Older backend without the field is named, not silent.
        self.assertIn("no sculpt_handles", ACTOR_CPP)

    def test_edmode_registered_and_draws_manifest_anchors(self):
        self.assertIn("FPartiSculptEdMode", EDMODE_H)
        self.assertIn("FEdMode", EDMODE_H)
        self.assertIn("RegisterMode<FPartiSculptEdMode>", MODULE_CPP)
        self.assertIn("UnregisterMode", MODULE_CPP)
        self.assertIn("LastSculptHandlesJson", EDMODE_CPP)
        self.assertIn("anchor_ue_cm", EDMODE_CPP)
        self.assertIn("DrawPoint", EDMODE_CPP)
        # Locked handles drawn, not hidden (manifest contract).
        self.assertIn("locked", EDMODE_CPP)
        # Increment 123 landed drag input; the honest boundary in
        # the mode is now uncompiled/unrun, stated in the header.
        self.assertIn("mouse drag input", EDMODE_H)


if __name__ == "__main__":
    unittest.main()
