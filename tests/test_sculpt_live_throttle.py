"""Increment 141: WP-6 live-recompile throttle contract.

Dragging recompiled once on release (ghost box only, increment
132). The throttle is the verifiable decision half of live
recompile: leading edge due immediately, interval/unchanged/
would-collapse suppressions named, trailing edge at finish always
dues the final position, cancel names the inverse a live-sending
caller owes. It sends nothing itself and invents no clock; UE
async wiring is pending and named, not implied.
"""
import unittest

from parti.form_grammar import FormNode, FormRecipe
from parti.sculpt import LiveRecompileThrottle, SculptDrag


def _recipe():
    return FormRecipe(name="t", style_id="plain", nodes=[FormNode(
        id="mass", op="base_mass", role="main", x_m=2.0, y_m=3.0,
        z_m=0.0, w_m=10.0, d_m=8.0, h_m=6.0)])


class TestThrottle(unittest.TestCase):
    def test_first_move_due_with_increment_not_absolute(self):
        t = LiveRecompileThrottle(100)
        r = t.offer(0, 1.0)
        self.assertEqual(r["status"], "due")
        self.assertEqual(r["delta_since_last_due"], 1.0)
        r = t.offer(200, 1.5)
        self.assertEqual(r["delta_since_last_due"], 0.5)
        self.assertTrue(any("double-apply" in n for n in r["notes"]))

    def test_interval_suppression_named_with_next_due(self):
        t = LiveRecompileThrottle(100)
        t.offer(0, 1.0)
        r = t.offer(50, 2.0)
        self.assertEqual(r["status"], "suppressed_interval")
        self.assertFalse(r["due"])
        self.assertEqual(r["next_due_at_ms"], 100.0)
        self.assertEqual(r["suppressed_count"], 1)

    def test_small_moves_accumulate_against_last_due(self):
        t = LiveRecompileThrottle(100, min_delta_change=0.05)
        t.offer(0, 1.0)
        r = t.offer(200, 1.03)
        self.assertEqual(r["status"], "suppressed_unchanged_delta")
        r = t.offer(300, 1.09)  # accumulated past the threshold
        self.assertEqual(r["status"], "due")
        self.assertEqual(r["delta_since_last_due"], 0.09)

    def test_zero_delta_at_baseline_not_due(self):
        t = LiveRecompileThrottle(100)
        self.assertEqual(t.offer(0, 0.0)["status"],
                         "suppressed_unchanged_delta")

    def test_would_collapse_never_due(self):
        t = LiveRecompileThrottle(100)
        r = t.offer(0, -9.9, would_collapse=True)
        self.assertEqual(r["status"], "suppressed_would_collapse")
        r = t.finish(10, -9.9, would_collapse=True)
        self.assertEqual(r["status"], "suppressed_would_collapse")

    def test_trailing_edge_never_loses_final_position(self):
        t = LiveRecompileThrottle(100, min_delta_change=0.05)
        t.offer(0, 1.0)
        t.offer(10, 1.02)  # suppressed twice over
        r = t.finish(20, 1.02)
        self.assertEqual(r["status"], "due_final")
        self.assertEqual(r["delta_since_last_due"], 0.02)

    def test_finish_already_due_and_cancel_inverse(self):
        t = LiveRecompileThrottle(100)
        t.offer(0, 1.0)
        self.assertEqual(t.finish(200, 1.0)["status"],
                         "not_needed_already_due")
        t2 = LiveRecompileThrottle(100)
        t2.offer(0, 1.0)
        t2.offer(200, 1.5)
        c = t2.cancel()
        self.assertEqual(c["live_delta_already_due"], 1.5)
        self.assertEqual(c["inverse_delta_needed"], -1.5)

    def test_bad_inputs_named(self):
        with self.assertRaises(ValueError):
            LiveRecompileThrottle(0)
        with self.assertRaises(ValueError):
            LiveRecompileThrottle(100, min_delta_change=-1)
        t = LiveRecompileThrottle(100)
        t.offer(100, 1.0)
        with self.assertRaises(ValueError):  # clock backwards
            t.offer(50, 2.0)
        t.finish(200, 1.0)
        with self.assertRaises(ValueError):  # reuse after finish
            t.offer(300, 2.0)


class TestDragIntegration(unittest.TestCase):
    def _drag(self, throttle=None):
        return SculptDrag(_recipe(), "mass", "east", (12.0, 7.0, 3.0),
                          live_throttle=throttle)

    def test_preview_and_commit_carry_receipts(self):
        drag = self._drag(LiveRecompileThrottle(100))
        # Ray straight at the east face from +x: delta +2 m.
        p = drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0),
                         now_ms=0)
        self.assertEqual(p["live_recompile"]["status"], "due")
        self.assertEqual(p["delta"], 2.0)
        c = drag.commit(now_ms=10)
        self.assertEqual(c["status"], "committed")
        self.assertEqual(c["op"].delta, 2.0)
        self.assertEqual(c["live_recompile_final"]["status"],
                         "not_needed_already_due")
        self.assertTrue(any("double-apply" in n
                            for n in c["notes"]))

    def test_throttle_without_timestamp_refused_by_name(self):
        drag = self._drag(LiveRecompileThrottle(100))
        with self.assertRaises(ValueError):
            drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))

    def test_no_throttle_keeps_release_only_wording(self):
        drag = self._drag()
        p = drag.preview((14.0, -10.0, 3.0), (0.0, 1.0, 0.0))
        self.assertIsNone(p["live_recompile"])
        self.assertTrue(any("no recompile until release" in n
                            for n in p["notes"]))
        c = drag.cancel()
        self.assertIsNone(c["live_recompile_cancel"])


if __name__ == "__main__":
    unittest.main()
