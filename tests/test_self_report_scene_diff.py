"""Increment 117: self-reports bound to a scene diff.

Queue item 3 (Mlin's 2026-12-27 rule): the self-report
channel must bind to a machine-checkable scene difference
or credit nothing. Presence of a registered emission in
the current scene is preset-driven (increment 101), so the
only credited state is a strict signal-count increase
against a same-style baseline; no-signal genes, missing or
style-mismatched baselines, presence without a diff,
absence and decrease are all named uncredited, and even a
diff-bound increase does not prove the planner caused it.
"""
import unittest

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.gene_expression import (
    gene_deepening_self_report_receipt,
    self_report_scene_diff_receipt)

STYLE = "neo_chinese"  # gene set "chinese"
SIGNAL_GENE = "dougong_bracket"      # registered eave_bracket
NO_SIGNAL_GENE = "roof_hierarchy"    # no registered signal


def _reports(*gene_ids):
    return gene_deepening_self_report_receipt(
        STYLE,
        [{"gene_id": g, "deepening": "deepened",
          "program_evidence": "room:living"}
         for g in gene_ids],
        consulted=True, basis="test",
        supplied_partial_ids=list(gene_ids))


def _expression(count, style=STYLE):
    return {"style_id": style, "gene_set": "chinese",
            "genes": [{"gene_id": SIGNAL_GENE,
                       "count": count},
                      {"gene_id": NO_SIGNAL_GENE,
                       "count": None}]}


class TestSceneDiffBinding(unittest.TestCase):
    def test_increase_against_same_style_baseline_credited(self):
        diff = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(6),
            _expression(2), baseline_basis="prev_v1")
        row = diff["reports"][0]
        self.assertEqual(row["status"],
                         "diff_bound_signal_increased")
        self.assertTrue(row["scene_diff_credit"])
        self.assertEqual((row["baseline_count"],
                          row["current_count"], row["delta"]),
                         (2, 6, 4))
        self.assertEqual(diff["counts"]["scene_diff_credited"], 1)
        self.assertIn("does not prove the planner caused it",
                      diff["note"])

    def test_presence_without_diff_credits_nothing(self):
        diff = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(6),
            _expression(6), baseline_basis="prev_v1")
        row = diff["reports"][0]
        self.assertEqual(row["status"], "signal_present_no_diff")
        self.assertFalse(row["scene_diff_credit"])

    def test_absent_and_decreased_named_uncredited(self):
        absent = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(0),
            _expression(0), baseline_basis="prev_v1")
        self.assertEqual(
            absent["reports"][0]["status"],
            "signal_absent_in_current_scene")
        decreased = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(1),
            _expression(4), baseline_basis="prev_v1")
        row = decreased["reports"][0]
        self.assertEqual(row["status"], "signal_decreased")
        self.assertEqual(row["delta"], -3)
        self.assertFalse(row["scene_diff_credit"])

    def test_no_signal_gene_unbindable_even_with_baseline(self):
        diff = self_report_scene_diff_receipt(
            _reports(NO_SIGNAL_GENE), _expression(6),
            _expression(0), baseline_basis="prev_v1")
        row = diff["reports"][0]
        self.assertEqual(row["status"],
                         "unbindable_no_scene_signal")
        self.assertFalse(row["scene_diff_credit"])
        self.assertIsNone(row["current_count"])

    def test_no_baseline_and_style_mismatch_unbound(self):
        no_base = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(6))
        self.assertEqual(no_base["reports"][0]["status"],
                         "unbound_no_baseline")
        self.assertEqual(no_base["reports"][0]["current_count"], 6)
        mismatch = self_report_scene_diff_receipt(
            _reports(SIGNAL_GENE), _expression(6),
            _expression(0, style="classical_villa"),
            baseline_basis="prev_other_style")
        self.assertEqual(
            mismatch["reports"][0]["status"],
            "unbound_baseline_style_mismatch")
        self.assertFalse(
            mismatch["reports"][0]["scene_diff_credit"])

    def test_invalid_report_never_diffed_into_credit(self):
        receipt = gene_deepening_self_report_receipt(
            STYLE,
            [{"gene_id": SIGNAL_GENE, "deepening": "x",
              "program_evidence": "room:living"}],
            consulted=True, basis="test",
            supplied_partial_ids=[])  # not supplied -> invalid
        diff = self_report_scene_diff_receipt(
            receipt, _expression(9), _expression(0),
            baseline_basis="prev_v1")
        row = diff["reports"][0]
        self.assertEqual(row["status"],
                         "not_self_reported_no_diff_credit")
        self.assertEqual(diff["counts"]["self_reported_total"], 0)
        self.assertEqual(diff["counts"]["scene_diff_credited"], 0)

    def test_malformed_receipts_refused_by_name(self):
        with self.assertRaises(ValueError):
            self_report_scene_diff_receipt(
                _reports(SIGNAL_GENE),
                _expression(1, style="classical_villa"))
        with self.assertRaises(ValueError):
            self_report_scene_diff_receipt(
                _reports(SIGNAL_GENE), _expression(-1),
                _expression(0), baseline_basis="prev_v1")
        stale = _expression(1)
        stale["genes"] = []
        with self.assertRaises(ValueError):
            self_report_scene_diff_receipt(
                _reports(SIGNAL_GENE), stale, _expression(0),
                baseline_basis="prev_v1")

    def test_design_carries_diff_receipt_and_baseline_basis(self):
        session = ArchitectSession()
        first = session.design(DesignBrief(prompt="一座中式住宅"))
        diff = first.decision.gene_self_report_scene_diff
        self.assertEqual(diff["baseline_basis"],
                         "no_previous_snapshot_in_session")
        self.assertEqual(diff["counts"]["self_reported_total"], 0)
        second = session.design(DesignBrief(prompt="一座中式住宅"))
        diff2 = second.decision.gene_self_report_scene_diff
        self.assertTrue(diff2["baseline_basis"].startswith(
            "previous_snapshot_version_1_style_"))
        self.assertEqual(
            session.design_log[-1]["gene_self_report_scene_diff"],
            diff2)


if __name__ == "__main__":
    unittest.main()
