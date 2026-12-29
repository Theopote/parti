"""Increment 145: live-drag undo coalescing (141's named remainder)."""
import unittest

from parti.form_grammar import twin_tower_skybridge_recipe
from parti.sculpt import SculptOp, SculptSession


def _h(session):
    return {n.id: n for n in session.recipe.nodes}["west_tower"].h_m


class UndoCoalesceTests(unittest.TestCase):
    def test_same_key_live_increments_one_undo_step(self):
        s = SculptSession(twin_tower_skybridge_recipe())
        h0 = _h(s)
        r1 = s.apply([SculptOp("west_tower", "top", 1.0)],
                     coalesce_key="drag-1")
        r2 = s.apply([SculptOp("west_tower", "top", 1.0)],
                     coalesce_key="drag-1")
        r3 = s.apply([SculptOp("west_tower", "top", 1.0)],
                     coalesce_key="drag-1")
        self.assertEqual(s.undo_depth, 1)
        self.assertTrue(any("opens a new undo step" in n
                            for n in r1.notes))
        self.assertTrue(any("coalesced into the open undo step" in n
                            for n in r2.notes + r3.notes))
        self.assertEqual(_h(s), h0 + 3.0)
        s.undo()  # one Ctrl+Z: whole drag gone, no intermediates
        self.assertEqual(_h(s), h0)
        self.assertEqual(s.undo()["status"], "noop")
        s.redo()
        self.assertEqual(_h(s), h0 + 3.0)

    def test_different_or_missing_key_opens_new_step(self):
        s = SculptSession(twin_tower_skybridge_recipe())
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-1")
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-2")
        s.apply([SculptOp("west_tower", "top", 1.0)])  # keyless
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-2")  # chain broken by keyless
        self.assertEqual(s.undo_depth, 4)

    def test_rejected_batch_does_not_break_chain(self):
        s = SculptSession(twin_tower_skybridge_recipe(),
                          locked_node_ids=["podium"])
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-1")
        bad = s.apply([SculptOp("podium", "top", 1.0)],
                      coalesce_key="drag-1")
        self.assertEqual(bad.status, "rejected")
        self.assertTrue(any("does not break the coalescing chain"
                            in n for n in bad.notes))
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-1")
        self.assertEqual(s.undo_depth, 1)

    def test_key_reuse_after_undo_opens_fresh_step(self):
        s = SculptSession(twin_tower_skybridge_recipe())
        h0 = _h(s)
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="drag-1")
        s.undo()
        r = s.apply([SculptOp("west_tower", "top", 2.0)],
                    coalesce_key="drag-1")
        self.assertTrue(any("opens a new undo step" in n
                            for n in r.notes))
        self.assertTrue(any("redo stack cleared" in n
                            for n in r.notes))
        self.assertEqual(s.undo_depth, 1)
        s.undo()
        self.assertEqual(_h(s), h0)

    def test_bad_key_named_and_version_still_monotonic(self):
        s = SculptSession(twin_tower_skybridge_recipe())
        for bad in ("", "  ", 7):
            with self.assertRaisesRegex(ValueError, "coalesce_key"):
                s.apply([SculptOp("west_tower", "top", 1.0)],
                        coalesce_key=bad)
        v = s.version
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="d")
        s.apply([SculptOp("west_tower", "top", 1.0)],
                coalesce_key="d")
        self.assertEqual(s.version, v + 2)  # coalescing hides no edit


if __name__ == "__main__":
    unittest.main()
