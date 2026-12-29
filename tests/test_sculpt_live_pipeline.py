"""Increment 147: throttle+gate composed, one reconciled ledger."""
import unittest

from parti.sculpt import LiveDragPipeline


def assert_invariant(case, receipt):
    led = receipt["ledger"]
    case.assertAlmostEqual(
        led["hand_delta"],
        led["applied_delta_total"] + led["in_flight_delta"]
        + led["pending_delta"] + led["uncommitted_delta"])
    case.assertAlmostEqual(
        led["uncommitted_delta"],
        led["throttle_remainder"] + led["lost_delta"])


class LiveDragPipelineTests(unittest.TestCase):
    def test_happy_path_ledger_and_drain(self):
        p = LiveDragPipeline("drag-1", 100)
        r = p.offer(0, 1.0)
        self.assertEqual(r["status"], "due_submitted")
        self.assertEqual(r["send_now"]["coalesce_key"], "drag-1")
        assert_invariant(self, r)
        done = p.complete(1, "applied")
        self.assertTrue(done["swap_scene"])
        self.assertEqual(done["ledger"]["applied_delta_total"], 1.0)
        fin = p.finish(50, 1.0)
        self.assertEqual(fin["status"], "finished_drained")
        self.assertEqual(fin["ledger"]["lost_delta"], 0.0)
        assert_invariant(self, fin)

    def test_suppressed_offer_queues_nothing_to_gate(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        r = p.offer(50, 2.0)  # inside interval
        self.assertEqual(r["status"], "suppressed_named")
        self.assertIsNone(r["gate"])
        self.assertEqual(r["ledger"]["throttle_remainder"], 1.0)
        self.assertEqual(r["ledger"]["lost_delta"], 0.0)
        assert_invariant(self, r)

    def test_rejected_increment_recovered_at_finish(self):
        # Without composition the rejected 1.0 is lost forever:
        # the next due increment is delta_since_last_due only.
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        p.offer(50, 2.0)
        done = p.complete(1, "rejected")
        self.assertEqual(done["ledger"]["lost_delta"], 1.0)
        fin = p.finish(60, 2.0)
        self.assertEqual(fin["corrections_submitted"], 1)
        self.assertTrue(any("divergence_correction" in n
                            for n in fin["notes"]))
        self.assertEqual(fin["ledger"]["lost_delta"], 0.0)
        # trailing edge seq 2 (1.0) then correction seq 3 (1.0)
        p.complete(2, "applied")
        last = p.complete(3, "applied")
        self.assertTrue(last["drained"])
        self.assertEqual(last["ledger"]["applied_delta_total"],
                         2.0)  # hand's final position reached
        self.assertTrue(any("final position reached" in n
                            for n in last["notes"]))

    def test_correction_itself_rejected_loss_reappears_named(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        p.complete(1, "failed")
        fin = p.finish(10, 1.0)  # already due; correction only
        self.assertEqual(fin["send_now"]["delta"], 1.0)
        done = p.complete(fin["send_now"]["seq"], "rejected")
        self.assertEqual(done["ledger"]["lost_delta"], 1.0)
        self.assertTrue(any("NOT reached" in n
                            for n in done["notes"]))
        assert_invariant(self, done)

    def test_finish_is_not_complete_while_in_flight(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        fin = p.finish(10, 3.0)
        self.assertEqual(fin["status"],
                         "finished_awaiting_responses")
        self.assertFalse(fin["drained"])
        self.assertTrue(any("awaiting_responses" in n
                            for n in fin["notes"]))
        p.complete(1, "applied")  # promotes trailing edge seq 2
        last = p.complete(2, "applied")
        self.assertTrue(last["drained"])
        self.assertEqual(last["ledger"]["applied_delta_total"],
                         3.0)

    def test_cancel_single_inverse_not_double_counted(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        p.complete(1, "applied")
        p.offer(150, 3.0)  # due 2.0, in flight at cancel
        r = p.cancel()
        # gate applied-based inverse is -1.0; throttle due-based
        # would be -3.0 over the same drag -- never summed.
        self.assertEqual(r["inverse_owed"], -1.0)
        self.assertTrue(any("must NOT be added" in n
                            for n in r["notes"]))
        late = p.complete(2, "applied")
        self.assertEqual(late["status"],
                         "discarded_cancelled_response")
        self.assertEqual(late["inverse_owed"], -3.0)

    def test_duplicate_response_does_not_double_count_loss(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        p.complete(1, "rejected")
        dup = p.complete(1, "rejected")
        self.assertEqual(dup["status"],
                         "discarded_stale_response")
        self.assertEqual(dup["ledger"]["lost_delta"], 1.0)

    def test_bad_usage_and_collapse_finish_named(self):
        p = LiveDragPipeline("drag-1", 100)
        p.offer(0, 1.0)
        p.complete(1, "applied")
        fin = p.finish(10, 5.0, would_collapse=True)
        self.assertEqual(fin["corrections_submitted"], 0)
        self.assertTrue(any("would collapse" in n
                            for n in fin["notes"]))
        with self.assertRaises(ValueError):
            p.offer(20, 1.0)
        with self.assertRaises(ValueError):
            p.cancel()
        q = LiveDragPipeline("drag-2", 100)
        q.cancel()
        with self.assertRaises(ValueError):
            q.offer(0, 1.0)
        with self.assertRaises(ValueError):
            LiveDragPipeline("  ", 100)


if __name__ == "__main__":
    unittest.main()
