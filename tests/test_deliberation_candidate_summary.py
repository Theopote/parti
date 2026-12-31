"""Increment 210: candidate channels on the same screen.

The candidates stage rendered only each loser's id, strategy
and non-selection reason; candidate rationale/axes/departures/
lock compliance/notes/split evaluation and the shared
external-asset-mapping and site-strategy receipts never
reached the trace the UE panel presents.
"""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)


def _stage(trace):
    return [s for s in trace["stages"]
            if s["stage_id"] == "candidates"][0]


def _decision_dict():
    d = ArchitectSession().design(
        DesignBrief(prompt="一座临水的中式茶馆，南向临街")).decision
    return asdict(d)


class CandidateSummaryTests(unittest.TestCase):
    def test_selected_round_rows_and_shared_receipts(self):
        session = ArchitectSession()
        out = session.design_candidates(
            DesignBrief(prompt="一座临水的中式茶馆"), count=3,
            selected_candidate_id="cand_b_spatial_alternative",
            selection_reason="采光优先")
        trace = out["result"].decision.deliberation_trace
        stage = _stage(trace)
        summary = stage["detail"]["candidate_summary"]
        self.assertEqual(summary["candidate_count"], 3)
        dispositions = {r["candidate_id"]: r["disposition"]
                        for r in summary["rows"]}
        self.assertEqual(
            dispositions["cand_b_spatial_alternative"],
            "selected")
        self.assertEqual(
            list(dispositions.values()).count("non_selected"), 2)
        self.assertEqual(
            summary["departure_count"],
            sum(len(r["departures_from_brief"])
                for r in summary["rows"]))
        self.assertEqual(
            summary["external_asset_mapping"]["status"],
            "not_declared")
        self.assertEqual(summary["site_strategies"]["channel"],
                         "absent_named")
        self.assertIn("候选偏离 brief", stage["one_line_reason"])
        self.assertIn("评估口径：", stage["one_line_reason"])
        text = render_deliberation_trace(trace)
        self.assertIn("cand_b_spatial_alternative［已选］", text)
        self.assertIn("候选评估口径：", text)
        self.assertIn("候选外部资产映射：not_declared", text)

    def test_awaiting_selection_and_declared_mapping_named(self):
        d = _decision_dict()
        comp = ArchitectSession().design_candidates(
            DesignBrief(
                prompt="一座临水的中式茶馆",
                external_asset_mapping={"roof": "kit/roof"}),
            count=2)["comparison"]
        d["candidate_comparison"] = comp
        trace = build_deliberation_trace(d)
        summary = _stage(trace)["detail"]["candidate_summary"]
        self.assertTrue(all(
            r["disposition"] == "awaiting_selection"
            for r in summary["rows"]))
        mapping = summary["external_asset_mapping"]
        self.assertEqual(
            mapping["status"],
            "declared_not_applied_awaiting_selection")
        self.assertEqual(mapping["declared_semantics"], ["roof"])
        text = render_deliberation_trace(trace)
        self.assertIn("［待选］", text)
        self.assertIn("声明语义：roof",
                      _stage(trace)["one_line_reason"])

    def test_absent_comparison_and_old_trace_render(self):
        d = _decision_dict()
        d["candidate_comparison"] = None
        stage = _stage(build_deliberation_trace(d))
        self.assertEqual(stage["status"], "absent_named")
        self.assertIsNone(stage["detail"]["candidate_summary"])
        # a pre-210 trace (no candidate_summary) still renders,
        # inventing no candidate lines for it
        old = copy.deepcopy(d["deliberation_trace"])
        _stage(old)["detail"].pop("candidate_summary", None)
        text = render_deliberation_trace(old)
        self.assertNotIn("候选评估口径：", text)

    def test_malformed_candidate_channels_refused_by_name(self):
        d = _decision_dict()
        comp = ArchitectSession().design_candidates(
            DesignBrief(prompt="一座临水的中式茶馆"),
            count=2)["comparison"]
        bad = copy.deepcopy(comp)
        bad["candidates"][0]["departures_from_brief"] = "oops"
        d["candidate_comparison"] = bad
        with self.assertRaisesRegex(
                ValueError, "departures_from_brief must be a list"):
            build_deliberation_trace(d)
        bad = copy.deepcopy(comp)
        bad["external_asset_mapping"] = "oops"
        d["candidate_comparison"] = bad
        with self.assertRaisesRegex(
                ValueError, "external_asset_mapping must be a dict"):
            build_deliberation_trace(d)
        bad = copy.deepcopy(comp)
        bad["site_strategies"] = {"strategies": "oops"}
        d["candidate_comparison"] = bad
        with self.assertRaisesRegex(
                ValueError, r"site_strategies\.strategies must be a list"):
            build_deliberation_trace(d)


if __name__ == "__main__":
    unittest.main()
