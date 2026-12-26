"""WP-6 v0 sculpt contract: face drags, locks, undo, recompile receipt."""
import copy

import unittest

from parti.form_grammar import twin_tower_skybridge_recipe
from parti.sculpt import (SculptOp, SculptSession, apply_sculpt_ops,
                          sculpt_and_compile)
from parti.server import handle_form_sculpt_request


def _node(recipe, nid):
    return next(n for n in recipe.nodes if n.id == nid)


class TestSculpt(unittest.TestCase):
    def test_top_drag_raises_tower_and_inverse_restores(self):
        recipe = twin_tower_skybridge_recipe()
        before = copy.deepcopy(recipe)
        r = apply_sculpt_ops(recipe, [SculptOp("west_tower", "top", 3.5)])
        self.assertTrue(r.status == "applied")
        self.assertAlmostEqual(_node(r.recipe, "west_tower").h_m, 24.5)
        self.assertTrue(recipe == before)  # input never mutated
        back = apply_sculpt_ops(r.recipe, r.inverse_ops)
        self.assertTrue(back.recipe == before)  # Ctrl+Z exact


    def test_face_drags_keep_opposite_face_fixed(self):
        recipe = twin_tower_skybridge_recipe()
        r = apply_sculpt_ops(recipe, [
            SculptOp("east_tower", "west", 2.0),     # setback deepens west
            SculptOp("east_tower", "south", 1.0),
            SculptOp("skybridge", "east", 1.5),      # cantilever reach
        ])
        self.assertTrue(r.status == "applied")
        east = _node(r.recipe, "east_tower")
        self.assertTrue((east.x_m, east.w_m) == (24.0, 16.0))  # east face stays 40
        self.assertTrue((east.y_m, east.d_m) == (3.0, 17.0))  # north face stays 20
        self.assertTrue(_node(r.recipe, "skybridge").w_m == 11.5)
        self.assertTrue(r.changed_node_ids == ["east_tower", "skybridge"])


    def test_locked_node_refused_by_name_recipe_untouched(self):
        recipe = twin_tower_skybridge_recipe()
        r = apply_sculpt_ops(
            recipe,
            [SculptOp("west_tower", "top", 3.0),
             SculptOp("east_tower", "top", 3.0)],
            locked_node_ids=["west_tower"])
        self.assertTrue(r.status == "rejected")  # atomic batch
        self.assertTrue(r.recipe == recipe)
        self.assertTrue(any("west_tower" in d.detail and "locked" in d.detail)
                   for d in r.degradations)
        self.assertTrue(r.locked_preserved == ["west_tower"])


    def test_collapsing_drag_rejected_not_clamped(self):
        recipe = twin_tower_skybridge_recipe()
        r = apply_sculpt_ops(recipe, [SculptOp("skybridge", "top", -3.7)])
        self.assertTrue(r.status == "rejected")
        self.assertTrue(_node(r.recipe, "skybridge").h_m == 3.8)
        self.assertTrue(any("not clamped" in d.detail for d in r.degradations))


    def test_height_limit_breach_applied_and_named(self):
        recipe = twin_tower_skybridge_recipe()       # limit 36, west top 29
        r = apply_sculpt_ops(recipe, [SculptOp("west_tower", "top", 10.0)])
        self.assertTrue(r.status == "applied")  # drag honoured...
        self.assertTrue(any("exceeds max_height_limit_m" in d.detail)
                   for d in r.degradations)          # ...breach named


    def test_snap_and_zero_delta_are_named(self):
        recipe = twin_tower_skybridge_recipe()
        r = apply_sculpt_ops(recipe, [SculptOp("west_tower", "top", 1.24)],
                             snap_m=0.5)
        self.assertAlmostEqual(_node(r.recipe, "west_tower").h_m, 22.0)
        self.assertTrue(any("snapped" in n for n in r.notes))
        r2 = apply_sculpt_ops(recipe, [SculptOp("west_tower", "top", 0.1)],
                              snap_m=0.5)
        self.assertTrue(r2.status == "noop" and r2.recipe == recipe)
        self.assertTrue(any("zero" in n for n in r2.notes))


    def test_unknown_node_handle_and_locked_id_named(self):
        recipe = twin_tower_skybridge_recipe()
        r = apply_sculpt_ops(recipe, [SculptOp("ghost", "top", 1.0),
                                      SculptOp("podium", "diagonal", 1.0)])
        self.assertTrue(r.status == "rejected" and len(r.degradations) == 2)
        with self.assertRaisesRegex(ValueError, 'locked_node_ids'):
            apply_sculpt_ops(recipe, [], locked_node_ids=["ghost"])


    def test_session_undo_redo_semantics(self):
        s = SculptSession(twin_tower_skybridge_recipe(),
                          locked_node_ids=["podium"])
        self.assertTrue(s.undo()["status"] == "noop")  # named, not silent
        s.apply([SculptOp("west_tower", "top", 2.0)])
        v1 = s.version
        s.apply([SculptOp("west_tower", "top", 2.0)])
        self.assertTrue(s.undo()["status"] == "undone")
        self.assertTrue(_node(s.recipe, "west_tower").h_m == 23.0)
        self.assertTrue(s.redo()["status"] == "redone")
        self.assertTrue(_node(s.recipe, "west_tower").h_m == 25.0)
        s.undo()
        r = s.apply([SculptOp("east_tower", "top", 1.0)])
        self.assertTrue(any("redo stack cleared" in n for n in r.notes))
        self.assertTrue(s.redo()["status"] == "noop")
        self.assertTrue(s.version > v1)  # monotonic, no reuse


    def test_sculpt_and_compile_round_trip_within_budget(self):
        out = sculpt_and_compile(
            twin_tower_skybridge_recipe(),
            [SculptOp("west_tower", "top", 3.0)],
            locked_node_ids=["podium", "east_tower"])
        self.assertTrue(out["status"] == "applied")
        self.assertTrue(out["scene"] is not None)
        self.assertTrue(out["recompile_ms"] < 1000.0)
        self.assertTrue(out["locked_preserved"] == ["east_tower", "podium"])
        self.assertEqual(out["inverse_ops"], [
            {"node_id": "west_tower", "handle": "top", "delta": -3.0}])


    def test_server_endpoint_strict_and_rejected_receipt(self):
        recipe = twin_tower_skybridge_recipe()
        out = handle_form_sculpt_request({
            "recipe": recipe.to_dict(),
            "ops": [{"node_id": "podium", "handle": "top", "delta": 2.0}],
            "locked_node_ids": ["podium"],
        })
        self.assertTrue(out["status"] == "rejected" and out["scene"] is None)
        self.assertTrue(any("locked" in d["detail"] for d in out["degradations"]))
        with self.assertRaisesRegex(ValueError, 'unknown'):
            handle_form_sculpt_request({
                "recipe": recipe.to_dict(), "ops": [], "snap": 0.5})
