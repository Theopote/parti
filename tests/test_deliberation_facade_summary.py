"""Increment 209: facade-stage channels on the same screen.

The facade_genes stage reported audit counts and a proposal
count, but the rendered trace had no facade lines and the
gene_selection / conflict / partial / self-report / scene-diff
channels never reached it -- a round that withheld genes,
ignored a conflict and filed invalid self-reports read like a
clean one.
"""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)


def _decision_dict():
    d = ArchitectSession().design(
        DesignBrief(prompt="一座临水的中式茶馆，南向临街")).decision
    return asdict(d)


def _facade(trace):
    return [s for s in trace["stages"]
            if s["stage_id"] == "facade_genes"][0]


class FacadeSummaryTests(unittest.TestCase):
    def test_real_round_channels_named_same_screen(self):
        trace = _decision_dict()["deliberation_trace"]
        stage = _facade(trace)
        summary = stage["detail"]["facade_summary"]
        self.assertEqual(summary["critique_proposal_count"],
                         len(stage["detail"]
                             ["critique_proposals"]))
        self.assertEqual(
            sum(summary["critique_proposals_by_dimension"]
                .values()),
            summary["critique_proposal_count"])
        # rule round: no gene selection was supplied, named
        # absent rather than read as an empty supply
        self.assertEqual(summary["gene_selection"]["channel"],
                         "absent_named")
        self.assertIn("基因供给记录缺席具名",
                      stage["one_line_reason"])
        self.assertEqual(
            summary["partial_gene_expression"]["counts"]
            ["emitted"]
            + summary["partial_gene_expression"]["counts"]
            ["not_emitted"]
            + summary["partial_gene_expression"]["counts"]
            ["no_scene_signal"],
            len(stage["detail"]["partial"]))
        text = render_deliberation_trace(trace)
        self.assertIn("审查提案 [", text)
        self.assertIn("冲突未处置：", text)

    def test_supplied_and_invalid_channels_split_not_merged(self):
        d = _decision_dict()
        d["gene_selection"] = {
            "selected_ids": ["roof_hierarchy", "bay_grid"],
            "not_selected_ids": ["ridge_ornament"],
            "conflicts": [{"proposal_id": "x"}],
            "method": "lexical_bigram_retrieval",
        }
        d["gene_deepening_self_report"] = {
            "planner_consulted": True, "basis": "llm_consulted",
            "counts": {"self_reported": 1, "invalid_reports": 2,
                       "not_reported": 3},
        }
        d["gene_self_report_scene_diff"] = {
            "baseline_basis": "previous_snapshot_same_style",
            "counts": {"scene_diff_credited": 0,
                       "self_reported_total": 1},
        }
        stage = _facade(build_deliberation_trace(d))
        summary = stage["detail"]["facade_summary"]
        self.assertEqual(summary["gene_selection"]
                         ["not_selected_ids"],
                         ["ridge_ornament"])
        self.assertIn("供给 LLM 基因 2 条、扣下 1 条具名",
                      stage["one_line_reason"])
        self.assertIn("invalid_reports 2",
                      stage["one_line_reason"])
        self.assertIn("self_reported_total 1",
                      stage["one_line_reason"])
        text = render_deliberation_trace(
            build_deliberation_trace(d))
        self.assertIn("扣下未供给基因：ridge_ornament", text)

    def test_absent_channels_named_and_old_trace_renders(self):
        d = _decision_dict()
        for field in ("gene_selection", "conflict_disposition",
                      "partial_focus_disposition",
                      "partial_gene_expression",
                      "gene_deepening_self_report",
                      "gene_self_report_scene_diff"):
            d[field] = None
        stage = _facade(build_deliberation_trace(d))
        summary = stage["detail"]["facade_summary"]
        for key in ("conflict_disposition",
                    "partial_focus_disposition",
                    "partial_gene_expression",
                    "gene_deepening_self_report",
                    "gene_self_report_scene_diff"):
            self.assertEqual(summary[key]["channel"],
                             "absent_named")
            self.assertIsNone(summary[key]["counts"])
        self.assertIn("通道缺席具名", stage["one_line_reason"])
        # a pre-209 trace (no facade_summary) still renders,
        # inventing no facade lines for it
        old = copy.deepcopy(d["deliberation_trace"])
        _facade(old)["detail"].pop("facade_summary", None)
        text = render_deliberation_trace(old)
        self.assertNotIn("审查提案 [", text)

    def test_malformed_channels_refused_by_name(self):
        d = _decision_dict()
        d["critique_proposals"] = [{"id": "p"}]
        with self.assertRaisesRegex(
                ValueError, r"critique_proposals\[0\]\.dimension"):
            build_deliberation_trace(d)
        d = _decision_dict()
        d["gene_selection"] = {"selected_ids": "roof"}
        with self.assertRaisesRegex(
                ValueError, r"gene_selection\.selected_ids"):
            build_deliberation_trace(d)
        d = _decision_dict()
        d["gene_deepening_self_report"] = {
            "counts": {"self_reported": -1}}
        with self.assertRaisesRegex(
                ValueError,
                r"gene_deepening_self_report\.counts"):
            build_deliberation_trace(d)


if __name__ == "__main__":
    unittest.main()
