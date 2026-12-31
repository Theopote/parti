"""Increment 213: capability gaps deduped by code on the trace.

Increment 174 recorded structured gap records and deduped them
in the design response, but the deliberation trace the UE panel
presents verbatim still only said the raw text count -- the
inflated per-building number stayed on this screen.
"""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)
from parti.llm import summarize_capability_gap_records


def _gaps_stage(trace):
    return {s["stage_id"]: s for s in trace["stages"]}[
        "gaps_assumptions"]


def _record():
    decision = ArchitectSession().design(
        DesignBrief(prompt="一座小住宅")).decision
    record = asdict(decision)
    record["deliberation_trace"] = None
    return record


class DeliberationCapabilityGapSummaryTests(unittest.TestCase):
    def test_real_round_parity_with_response_summary(self):
        result = ArchitectSession().design(
            DesignBrief(prompt="一栋中式庭院住宅", use_llm=False))
        stage = _gaps_stage(result.decision.deliberation_trace)
        summary = stage["detail"]["capability_gap_summary"]
        expected = summarize_capability_gap_records(
            result.decision.capability_gap_records)
        self.assertEqual(summary["channel"], "recorded")
        for field in ("total_count", "unique_count",
                      "duplicate_count", "distinct_code_count",
                      "code_counts"):
            self.assertEqual(summary[field], expected[field])
        self.assertEqual(
            sum(g["occurrences"] for g in summary["groups"]),
            summary["total_count"])
        self.assertIsNone(summary["count_mismatch"])
        self.assertIn(
            f"能力缺口原始 {summary['total_count']} 条、"
            f"按码去重 {summary['unique_count']} 类",
            stage["one_line_reason"])
        text = render_deliberation_trace(
            result.decision.deliberation_trace)
        self.assertIn("缺口汇总：原始", text)

    def test_per_building_repeat_counts_once_with_scopes(self):
        record = _record()
        record["capability_gaps"] = ["gap A", "gap A", "gap B"]
        record["capability_gap_records"] = [
            {"code": "unexpressible", "detail": "curved  wall",
             "scope": "栋1"},
            {"code": "unexpressible", "detail": "curved wall",
             "scope": "栋2"},
            {"code": "missing_asset", "detail": "no tile asset"},
        ]
        trace = build_deliberation_trace(record, degradations=[])
        stage = _gaps_stage(trace)
        summary = stage["detail"]["capability_gap_summary"]
        self.assertEqual(summary["total_count"], 3)
        self.assertEqual(summary["unique_count"], 2)
        self.assertEqual(summary["duplicate_count"], 1)
        self.assertEqual(summary["distinct_code_count"], 2)
        self.assertEqual(summary["code_counts"],
                         {"missing_asset": 1,
                          "unexpressible": 2})
        self.assertEqual(summary["groups"][0]["scopes"],
                         ["栋1", "栋2"])
        text = render_deliberation_trace(trace)
        self.assertIn("缺口重复 [unexpressible]", text)
        self.assertIn("scope：栋1、栋2", text)
        # Verbatim text list untouched.
        self.assertEqual(stage["detail"]["capability_gaps"],
                         ["gap A", "gap A", "gap B"])

    def test_absent_records_named_not_deduped(self):
        record = _record()
        record["capability_gaps"] = ["only text"]
        record["capability_gap_records"] = None
        trace = build_deliberation_trace(record, degradations=[])
        stage = _gaps_stage(trace)
        summary = stage["detail"]["capability_gap_summary"]
        self.assertEqual(summary["channel"], "absent_named")
        self.assertIsNone(summary["unique_count"])
        self.assertIn("未按码去重具名", stage["one_line_reason"])
        self.assertIn("不读作不同缺口数",
                      render_deliberation_trace(trace))

    def test_count_mismatch_named_not_reconciled(self):
        record = _record()
        record["capability_gaps"] = []
        record["capability_gap_records"] = [
            {"code": "x", "detail": "orphan record"}]
        record["assumptions"] = []
        trace = build_deliberation_trace(record, degradations=[])
        stage = _gaps_stage(trace)
        summary = stage["detail"]["capability_gap_summary"]
        self.assertEqual(summary["count_mismatch"],
                         {"text_count": 0, "record_count": 1})
        self.assertNotIn("本轮无能力缺口",
                         stage["one_line_reason"])
        self.assertIn("缺口计数不一致",
                      render_deliberation_trace(trace))

    def test_malformed_records_refused_and_old_trace(self):
        record = _record()
        record["capability_gap_records"] = [
            {"code": "", "detail": "bad"}]
        with self.assertRaisesRegex(
                ValueError,
                r"capability_gap_records\[0\]\.code"):
            build_deliberation_trace(record, degradations=[])
        record["capability_gap_records"] = [
            {"code": "x", "detail": "ok", "scope": 3}]
        with self.assertRaisesRegex(
                ValueError,
                r"capability_gap_records\[0\]\.scope"):
            build_deliberation_trace(record, degradations=[])
        # Old trace without the summary invents no line.
        trace = build_deliberation_trace(
            _record(), degradations=[])
        old = copy.deepcopy(trace)
        del _gaps_stage(old)["detail"]["capability_gap_summary"]
        self.assertNotIn("缺口汇总",
                         render_deliberation_trace(old))


if __name__ == "__main__":
    unittest.main()
