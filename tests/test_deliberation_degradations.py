"""Increment 207: degradations on the deliberation trace.

The gaps stage is titled 降级与假设 and claimed 不静默降级, but
it only carried capability_gaps and assumptions. The actual
Degradation list lives on the design result, not the decision
record, so a round with many degradations (rooms scaled down,
traits not emitted, fallbacks) read on the UE panel's same-screen
text exactly like a clean round apart from gap/assumption counts.
"""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)


def _gaps_stage(trace):
    return {s["stage_id"]: s for s in trace["stages"]}[
        "gaps_assumptions"]


class DeliberationDegradationTests(unittest.TestCase):
    def test_real_round_degradations_same_screen(self):
        result = ArchitectSession().design(
            DesignBrief(prompt="一栋中式庭院住宅", use_llm=False))
        self.assertTrue(result.degradations)
        stage = _gaps_stage(result.decision.deliberation_trace)
        detail = stage["detail"]
        self.assertEqual(detail["degradation_channel"], "supplied")
        self.assertEqual(detail["degradation_count"],
                         len(result.degradations))
        self.assertEqual(
            detail["degradations"],
            [asdict(d) for d in result.degradations])
        self.assertEqual(
            sum(detail["degradation_counts_by_kind"].values()),
            len(result.degradations))
        self.assertEqual(
            sum(g["occurrences"]
                for g in detail["degradation_groups"]),
            len(result.degradations))
        self.assertIn(
            f"降级 {len(result.degradations)} 条",
            stage["one_line_reason"])
        text = render_deliberation_trace(
            result.decision.deliberation_trace)
        first = result.degradations[0]
        self.assertIn(f"降级 [{first.kind}/{first.element_id}]",
                      text)
        self.assertIn(first.detail, text)
        self.assertIsNone(
            result.decision.deliberation_trace["merged_ranking"])

    def test_not_supplied_named_not_zero(self):
        decision = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        record = asdict(decision)
        record["deliberation_trace"] = None
        trace = build_deliberation_trace(record)
        stage = _gaps_stage(trace)
        self.assertEqual(stage["detail"]["degradation_channel"],
                         "not_supplied_named")
        self.assertIsNone(stage["detail"]["degradation_count"])
        self.assertIn("不读作零降级", stage["one_line_reason"])
        self.assertIn("降级：通道未供给、具名缺席",
                      render_deliberation_trace(trace))

    def test_supplied_empty_and_grouping(self):
        decision = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        record = asdict(decision)
        record["deliberation_trace"] = None
        record["capability_gaps"] = []
        record["assumptions"] = []

        empty = _gaps_stage(build_deliberation_trace(
            copy.deepcopy(record), degradations=[]))
        self.assertEqual(empty["detail"]["degradation_count"], 0)
        self.assertIn("降级 0 条", empty["one_line_reason"])

        entry = {"kind": "area_shortfall", "element_id": "kitchen",
                 "detail": "6.9 m2 vs target 11.0 m2"}
        other = {"kind": "capability_gap", "element_id": "roof",
                 "detail": "trait not emitted"}
        trace = build_deliberation_trace(
            copy.deepcopy(record),
            degradations=[entry, dict(entry), other])
        stage = _gaps_stage(trace)
        self.assertEqual(stage["detail"]["degradation_count"], 3)
        self.assertEqual(
            stage["detail"]["degradation_counts_by_kind"],
            {"area_shortfall": 2, "capability_gap": 1})
        # Verbatim list untouched; grouping only for rendering.
        self.assertEqual(len(stage["detail"]["degradations"]), 3)
        self.assertEqual(
            stage["detail"]["degradation_groups"][0]
            ["occurrences"], 2)
        self.assertIn("（×2）", render_deliberation_trace(trace))

    def test_malformed_degradations_refused_by_name(self):
        decision = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        record = asdict(decision)
        record["deliberation_trace"] = None
        with self.assertRaisesRegex(
                ValueError, "degradations must be a list"):
            build_deliberation_trace(record, degradations="x")
        with self.assertRaisesRegex(
                ValueError, r"degradations\[0\]\.detail"):
            build_deliberation_trace(
                record, degradations=[{"kind": "k",
                                       "element_id": "e"}])
        with self.assertRaisesRegex(
                ValueError, r"degradations\[0\] must be a dict"):
            build_deliberation_trace(record, degradations=["x"])


if __name__ == "__main__":
    unittest.main()
