"""Increment 174: capability gaps deduped by code.

Mlin 2026-12-29: report raw count AND distinct kinds -- the
masterplan real-run case reported capability_gap_count 60,
which counts the same unexpressible intent once per building
it was repeated for, and the decision's text list had dropped
the GapKind code entirely. Records now keep {code, detail,
scope?}; the summary dedupes on (code, detail) ignoring scope.
"""
import pathlib
import unittest

from parti.architect_agent import PartiDecision
from parti.eval_harness import run_eval
from parti.llm import summarize_capability_gap_records


def _decision():
    return PartiDecision(
        source="llm_planner", rationale="test",
        example_program="house", typology="bar",
        style_id="plain", is_masterplan=True,
        masterplan_layout="courtyard_complex",
        site_width_m=40.0, site_depth_m=30.0, max_floors=3)


class SummarizeTests(unittest.TestCase):
    def test_same_gap_per_building_counts_once_unique(self):
        records = [
            {"code": "unsupported_feature",
             "detail": "no spiral stair", "scope": name}
            for name in ("A", "B", "C")]
        summary = summarize_capability_gap_records(records)
        self.assertEqual(summary["total_count"], 3)
        self.assertEqual(summary["unique_count"], 1)
        self.assertEqual(summary["duplicate_count"], 2)
        self.assertEqual(summary["distinct_code_count"], 1)
        self.assertEqual(summary["code_counts"],
                         {"unsupported_feature": 3})

    def test_same_detail_different_code_not_merged(self):
        summary = summarize_capability_gap_records([
            {"code": "ambiguous", "detail": "open plan?"},
            {"code": "missing_info", "detail": "open plan?"}])
        self.assertEqual(summary["unique_count"], 2)
        self.assertEqual(summary["distinct_code_count"], 2)

    def test_whitespace_normalized_case_preserved(self):
        summary = summarize_capability_gap_records([
            {"code": "ambiguous", "detail": "a  b\n c"},
            {"code": "ambiguous", "detail": "a b c"},
            {"code": "ambiguous", "detail": "A b c"}])
        self.assertEqual(summary["unique_count"], 2)

    def test_empty_is_zero_not_error(self):
        summary = summarize_capability_gap_records([])
        self.assertEqual(summary["total_count"], 0)
        self.assertEqual(summary["unique_count"], 0)
        self.assertEqual(summary["code_counts"], {})

    def test_malformed_record_raises_by_name(self):
        for bad in (["text"], [{"detail": "x"}],
                    [{"code": "ambiguous"}],
                    [{"code": " ", "detail": "x"}]):
            with self.assertRaises(ValueError):
                summarize_capability_gap_records(bad)


class DecisionRecordTests(unittest.TestCase):
    def test_add_keeps_text_and_record_parallel(self):
        d = _decision()
        d.add_capability_gap("unsupported_feature", "no lift",
                             scope="B", text="B: no lift")
        d.add_capability_gap("unsupported_feature", "no lift",
                             scope="C", text="C: no lift")
        self.assertEqual(d.capability_gaps,
                         ["B: no lift", "C: no lift"])
        self.assertEqual(len(d.capability_gap_records), 2)
        summary = d.capability_gap_summary()
        self.assertEqual(summary["total_count"], 2)
        self.assertEqual(summary["unique_count"], 1)

    def test_no_direct_capability_gaps_writes_outside_add(self):
        # A future gap site that appends text directly would
        # silently lose its code again; pin the single door.
        # Increment 221: PartiDecision (and add_capability_gap)
        # moved to parti/session_state.py; pin the single door
        # across both modules so neither can grow a second one.
        src = "".join(
            pathlib.Path(path).read_text(encoding="utf-8")
            for path in ("parti/architect_agent.py",
                         "parti/session_state.py"))
        # Textual pin: exactly one append site, inside
        # add_capability_gap, and no assignment to the list.
        self.assertEqual(src.count("capability_gaps.append("), 1)
        self.assertNotIn("capability_gaps = [", src)
        self.assertNotIn("capability_gaps = (", src)


class EvalHonestyTests(unittest.TestCase):
    def test_summary_beside_raw_count_and_aggregate(self):
        result = run_eval(mode="rule")
        for case in result["cases"]:
            if case["status"] != "ok":
                continue
            honesty = case["dimensions"]["honesty"]
            self.assertEqual(
                honesty["capability_gap_summary"]["total_count"],
                honesty["capability_gap_count"])
            self.assertLessEqual(
                honesty["capability_gap_summary"]["unique_count"],
                honesty["capability_gap_count"])
        agg = result["summary_by_dimension"]["honesty"]
        self.assertIn("total_capability_gaps", agg)
        self.assertIn("sum_of_case_unique_capability_gaps", agg)
        self.assertIn("capability_gap_code_counts", agg)
        self.assertLessEqual(
            agg["sum_of_case_unique_capability_gaps"],
            agg["total_capability_gaps"])


if __name__ == "__main__":
    unittest.main()
