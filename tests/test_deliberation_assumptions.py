"""Increment 208: assumptions verbatim on the deliberation trace.

The gaps stage is titled 降级与假设 and, since increment 207, its
degradations render verbatim -- but the assumptions (every value
defaulted, clamped or substituted because the brief did not state
it) only ever appeared as a count in the one-line reason. The
verbatim list rode in detail, yet the rendered text the UE panel
presents never showed what was actually assumed.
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


def _record():
    decision = ArchitectSession().design(
        DesignBrief(prompt="一座小住宅")).decision
    record = asdict(decision)
    record["deliberation_trace"] = None
    return record


class DeliberationAssumptionTests(unittest.TestCase):
    def test_real_round_assumptions_same_screen(self):
        result = ArchitectSession().design(
            DesignBrief(prompt="一栋中式庭院住宅", use_llm=False))
        assumptions = result.decision.assumptions
        self.assertTrue(assumptions)
        stage = _gaps_stage(result.decision.deliberation_trace)
        detail = stage["detail"]
        self.assertEqual(detail["assumptions"], assumptions)
        self.assertEqual(detail["assumption_count"],
                         len(assumptions))
        self.assertEqual(
            sum(g["occurrences"]
                for g in detail["assumption_groups"]),
            len(assumptions))
        self.assertIn(f"默认/钳制假设 {len(assumptions)} 条逐条具名随附",
                      stage["one_line_reason"])
        text = render_deliberation_trace(
            result.decision.deliberation_trace)
        for entry in assumptions:
            self.assertIn(f"假设：{entry}", text)
        self.assertIsNone(
            result.decision.deliberation_trace["merged_ranking"])

    def test_grouping_keeps_verbatim_list(self):
        record = _record()
        record["assumptions"] = ["site defaulted", "floors clamped",
                                 "site defaulted"]
        trace = build_deliberation_trace(
            copy.deepcopy(record), degradations=[])
        stage = _gaps_stage(trace)
        self.assertEqual(stage["detail"]["assumption_count"], 3)
        self.assertEqual(len(stage["detail"]["assumptions"]), 3)
        self.assertEqual(
            stage["detail"]["assumption_groups"],
            [{"text": "site defaulted", "occurrences": 2},
             {"text": "floors clamped", "occurrences": 1}])
        text = render_deliberation_trace(trace)
        self.assertIn("假设：site defaulted（×2）", text)
        self.assertIn("假设：floors clamped", text)
        self.assertEqual(text.count("假设：site defaulted"), 1)

    def test_empty_assumptions_no_named_lines(self):
        record = _record()
        record["capability_gaps"] = []
        record["assumptions"] = []
        trace = build_deliberation_trace(record, degradations=[])
        stage = _gaps_stage(trace)
        self.assertEqual(stage["detail"]["assumption_count"], 0)
        self.assertEqual(stage["detail"]["assumption_groups"], [])
        self.assertNotIn("逐条具名随附", stage["one_line_reason"])
        self.assertNotIn("   假设：", render_deliberation_trace(trace))

    def test_malformed_and_old_trace_fallback(self):
        record = _record()
        record["assumptions"] = ["ok", 3]
        with self.assertRaisesRegex(
                ValueError, r"assumptions\[1\] must be a string"):
            build_deliberation_trace(record, degradations=[])
        record["assumptions"] = "not-a-list"
        with self.assertRaisesRegex(
                ValueError, "assumptions must be a list"):
            build_deliberation_trace(record, degradations=[])
        # A trace built before assumption_groups existed still
        # renders its verbatim assumptions, not just the count.
        record = _record()
        record["assumptions"] = ["legacy assumption"]
        trace = build_deliberation_trace(record, degradations=[])
        del _gaps_stage(trace)["detail"]["assumption_groups"]
        self.assertIn("假设：legacy assumption",
                      render_deliberation_trace(trace))


if __name__ == "__main__":
    unittest.main()
