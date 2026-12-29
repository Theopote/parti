"""Increment 151: EdMode wires the live-drag pipeline.

Source pins only -- this C++ is not compiled inside UE yet, so
these tests pin the wiring contract (offer/send_now/swap/finish/
cancel executed by the UE caller, exactly as the pipeline header
prescribes) and name that boundary instead of claiming runtime
behaviour. The pipeline logic itself is differential-tested in
test_live_drag_pipeline_cpp.py.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ED = ROOT / "ue-plugin/Parti/Source/PartiEditor"
CORE = ROOT / "ue-plugin/Parti/Source/PartiCore"
EDMODE_H = (ED / "Public/EditorModes/PartiSculptEdMode.h").read_text()
EDMODE_CPP = (
    ED / "Private/EditorModes/PartiSculptEdMode.cpp").read_text()
ACTOR_H = (CORE / "Public/Actors/PartiBuildingActor.h").read_text()
ACTOR_CPP = (
    CORE / "Private/Actors/PartiBuildingActor.cpp").read_text()


class TestEdModeLiveWiring(unittest.TestCase):
    def test_offer_on_move_finish_on_release(self):
        self.assertIn("PartiLiveDragPipeline.h", EDMODE_H)
        self.assertIn("Pipeline.Offer(NowMs, PreviewDelta",
                      EDMODE_CPP)
        self.assertIn("Pipeline.Finish(NowMs, PreviewDelta",
                      EDMODE_CPP)
        self.assertIn("OfferLive(true)", EDMODE_CPP)
        # No second one-shot drag on top of live increments.
        self.assertNotIn("Actor->SculptFormNode();", EDMODE_CPP)

    def test_send_now_and_swap_only_on_pipeline_verdict(self):
        self.assertIn("Receipt.bHasSendNow", EDMODE_CPP)
        self.assertIn("SculptFormNodeLive", EDMODE_CPP)
        self.assertIn("Pipeline.Complete(Seq,", EDMODE_CPP)
        self.assertIn(
            "Receipt.bHasSwapScene && Receipt.bSwapScene",
            EDMODE_CPP)
        self.assertIn("ApplyLiveSculptScene", EDMODE_CPP)
        # Promoted pending is sent from the completion path.
        self.assertIn("SendLiveIncrement(State, Receipt.SendSeq",
                      EDMODE_CPP)

    def test_cancel_sends_single_inverse(self):
        self.assertIn("Pipeline.Cancel()", EDMODE_CPP)
        self.assertIn("Receipt.InverseOwed", EDMODE_CPP)
        self.assertIn("SendLiveInverse(LiveState", EDMODE_CPP)
        self.assertIn("DiscardedCancelledResponse", EDMODE_CPP)
        self.assertIn("no extra", EDMODE_CPP)

    def test_previous_drag_blocks_new_press_by_name(self):
        self.assertIn("still \"\n\t\t\t\t\t\"awaiting backend",
                      EDMODE_CPP)
        self.assertIn("bResolved", EDMODE_H)


class TestActorLiveEntry(unittest.TestCase):
    def test_live_entry_sends_without_applying(self):
        body = ACTOR_CPP.split(
            "void APartiBuildingActor::SculptFormNodeLive")[1]
        body = body.split(
            "FPartiCompileReceipt "
            "APartiBuildingActor::ApplyLiveSculptScene")[0]
        self.assertNotIn("ApplyHybridScene", body)
        self.assertIn('TEXT("applied")', body)
        self.assertIn('TEXT("rejected")', body)
        self.assertIn('TEXT("failed")', body)
        # noop mapped to rejected, named.
        self.assertIn("backend status %s", body)
        # Live snap is 0, named in the header.
        self.assertIn("Snap is sent as 0", ACTOR_H)

    def test_undo_coalescing_and_panel_guard(self):
        self.assertIn("LastLiveCoalesceKey", ACTOR_CPP)
        self.assertIn("undo step coalesced", ACTOR_CPP)
        self.assertIn("LiveSculptInFlightCount > 0", ACTOR_CPP)
        self.assertIn("wait for the drag to drain", ACTOR_CPP)

    def test_boundary_named_not_compiled(self):
        self.assertIn("not\n * compiled", EDMODE_H)
        self.assertIn("feel is", EDMODE_H)


if __name__ == "__main__":
    unittest.main()
