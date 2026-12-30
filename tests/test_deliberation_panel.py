"""Increment 119: deliberation chain into the UE panel.

The design response now carries ``deliberation_trace_text``
(the rendered same-screen chain) beside the structured trace,
so the UE panel presents it verbatim under the compile
receipt. Absence is named, never a silently receipt-only
status; a malformed trace raises instead of half-rendering.

The UE-side tests pin source placement only -- the C++ is not
compiled here and panel presentation remains a real-machine
verdict on Navi's UE 5.8.4.
"""
import unittest
from pathlib import Path

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import render_deliberation_trace

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "ue-plugin/Parti/Source/PartiCore"
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"


class DeliberationPanelTests(unittest.TestCase):
    def test_response_carries_rendered_chain_verbatim(self):
        s = ArchitectSession()
        result = s.design(DesignBrief(prompt="一座小住宅"))
        payload = result.to_dict()
        self.assertEqual(payload["deliberation_trace_text_status"],
                         "rendered")
        self.assertEqual(
            payload["deliberation_trace_text"],
            render_deliberation_trace(
                result.decision.deliberation_trace))
        self.assertIn("推敲过程", payload["deliberation_trace_text"])
        self.assertIn("无合成总分",
                      payload["deliberation_trace_text"])

    def test_absent_trace_named_not_silent(self):
        s = ArchitectSession()
        result = s.design(DesignBrief(prompt="一座小住宅"))
        result.decision.deliberation_trace = None
        payload = result.to_dict()
        self.assertIsNone(payload["deliberation_trace_text"])
        self.assertEqual(payload["deliberation_trace_text_status"],
                         "absent_no_trace_named")

    def test_malformed_trace_raises_not_half_rendered(self):
        s = ArchitectSession()
        result = s.design(DesignBrief(prompt="一座小住宅"))
        result.decision.deliberation_trace = {"schema": "other"}
        with self.assertRaises(ValueError):
            result.to_dict()

    def test_ue_parser_actor_panel_placement(self):
        types = (CORE / "Public/Data/PartiHybridTypes.h").read_text(
            encoding="utf-8")
        self.assertIn("DeliberationTraceText", types)
        parser = (CORE / "Private/Data/PartiHybridParser.cpp").read_text(
            encoding="utf-8")
        self.assertIn('TEXT("deliberation_trace_text")', parser)
        actor = (CORE / "Private/Actors/PartiBuildingActor.cpp").read_text(
            encoding="utf-8")
        self.assertIn("Scene.DeliberationTraceText", actor)
        # absence named in the status, not silently receipt-only
        self.assertIn("response carried no", actor)
        panel_h = (EDITOR / "Private/UI/SPartiArchitectPanel.h").read_text(
            encoding="utf-8")
        self.assertIn("virtual void Tick(", panel_h)
        panel = (EDITOR / "Private/UI/SPartiArchitectPanel.cpp").read_text(
            encoding="utf-8")
        # Increment 190: the design-only wait generalized to
        # structured async state; arming is AwaitAsyncStatus.
        self.assertIn("AwaitAsyncStatus(Actor);", panel)
        self.assertIn("StatusText = Msg;", panel)


if __name__ == "__main__":
    unittest.main()
