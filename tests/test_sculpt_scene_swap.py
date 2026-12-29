"""Increment 146: async send + scene-swap gate (141's last remainder)."""
import unittest

from parti.sculpt import LiveSceneSwapGate


class SceneSwapGateTests(unittest.TestCase):
    def test_idle_submit_sends_now_with_coalesce_key(self):
        g = LiveSceneSwapGate("drag-1")
        r = g.submit(1.5)
        self.assertEqual(r["status"], "send_now")
        self.assertEqual(r["send_now"],
                         {"seq": 1, "delta": 1.5,
                          "coalesce_key": "drag-1"})
        done = g.complete(1, "applied")
        self.assertEqual(done["status"], "swap_scene")
        self.assertTrue(done["swap_scene"])
        self.assertEqual(done["applied_scene_seq"], 1)
        self.assertEqual(done["applied_delta_total"], 1.5)

    def test_pending_increments_accumulate_never_replace(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        r = g.submit(2.0)
        self.assertEqual(r["status"], "queued_pending_accumulated")
        self.assertIsNone(r["send_now"])
        r = g.submit(3.0)  # replacing would lose the 2.0 middle
        self.assertEqual(r["pending_delta"], 5.0)
        self.assertEqual(r["pending_count"], 2)
        done = g.complete(1, "applied")
        self.assertEqual(done["send_now"]["seq"], 2)
        self.assertEqual(done["send_now"]["delta"], 5.0)
        self.assertEqual(done["pending_count"], 0)

    def test_stale_and_duplicate_responses_never_swap(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        g.complete(1, "applied")
        dup = g.complete(1, "applied")
        self.assertEqual(dup["status"], "discarded_stale_response")
        self.assertFalse(dup["swap_scene"])
        g.submit(1.0)  # seq 2 in flight
        late = g.complete(1, "applied")
        self.assertEqual(late["status"], "discarded_stale_response")
        self.assertEqual(late["applied_scene_seq"], 1)
        self.assertEqual(late["discarded_responses"], 2)

    def test_rejected_keeps_scene_and_promotes_pending_named(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        g.submit(0.5)
        done = g.complete(1, "rejected")
        self.assertEqual(done["status"], "scene_kept_rejected")
        self.assertFalse(done["swap_scene"])
        self.assertEqual(done["applied_delta_total"], 0.0)
        self.assertEqual(done["send_now"]["delta"], 0.5)
        self.assertTrue(any("diverges from the hand" in n
                            for n in done["notes"]))

    def test_pending_accumulating_to_zero_sends_nothing_named(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        g.submit(2.0)
        g.submit(-2.0)
        done = g.complete(1, "applied")
        self.assertIsNone(done["send_now"])
        self.assertTrue(any("accumulated to zero" in n
                            for n in done["notes"]))

    def test_cancel_names_pending_drop_and_inverse_owed(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        g.complete(1, "applied")
        g.submit(2.0)
        g.submit(0.5)  # pending, dropped unsent
        r = g.cancel()
        self.assertEqual(r["status"], "cancelled")
        self.assertEqual(r["inverse_owed"], -1.0)
        self.assertTrue(any("dropped unsent" in n
                            for n in r["notes"]))
        with self.assertRaises(ValueError):
            g.submit(1.0)

    def test_cancelled_in_flight_applied_grows_inverse_by_name(self):
        g = LiveSceneSwapGate("drag-1")
        g.submit(1.0)
        g.complete(1, "applied")
        g.submit(2.0)  # seq 2 in flight at cancel
        r = g.cancel()
        self.assertEqual(r["inverse_owed"], -1.0)
        self.assertTrue(any("outcome is unknown" in n
                            for n in r["notes"]))
        late = g.complete(2, "applied")
        self.assertEqual(late["status"],
                         "discarded_cancelled_response")
        self.assertFalse(late["swap_scene"])
        self.assertEqual(late["inverse_owed"], -3.0)
        self.assertEqual(late["applied_scene_seq"], 1)

    def test_bad_inputs_named_and_zero_not_sent(self):
        with self.assertRaises(ValueError):
            LiveSceneSwapGate("  ")
        g = LiveSceneSwapGate("drag-1")
        self.assertEqual(g.submit(0)["status"],
                         "noop_zero_delta_not_sent")
        with self.assertRaises(ValueError):
            g.submit(float("nan"))
        g.submit(1.0)
        with self.assertRaises(ValueError):
            g.complete(1, "maybe")
        with self.assertRaises(ValueError):
            g.complete(True, "applied")
        # failed validation must not consume the in-flight seq
        self.assertEqual(g.complete(1, "failed")["status"],
                         "scene_kept_failed")


if __name__ == "__main__":
    unittest.main()
