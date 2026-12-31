"""Increment 211: site-strategy channels on the same screen.

The site_massing stage counted ``site_strategies.entries`` --
a key the receipt never had (entries live under
``strategies``) -- so rounds with real strategies presented
as 无条目, and the entries, the disposition receipt and the
prompt receipt never reached the trace the UE panel presents.
The candidates stage shared receipt had the same wrong key.
"""
import copy
import unittest
from dataclasses import asdict

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)
from parti.site import SiteContext


def _stage(trace, stage_id="site_massing"):
    return [s for s in trace["stages"]
            if s["stage_id"] == stage_id][0]


def _brief(**kw):
    return DesignBrief(
        prompt="一座临街茶馆",
        site_context=SiteContext(20, 16, street_edges=("south",)),
        site_neighbors=[], **kw)


def _decision_dict():
    d = ArchitectSession().design(_brief()).decision
    return asdict(d)


class SiteStrategySummaryTests(unittest.TestCase):
    def test_recorded_rows_counts_and_render(self):
        d = ArchitectSession().design(_brief()).decision
        self.assertTrue(d.site_strategies["strategies"])
        stage = _stage(d.deliberation_trace)
        summary = stage["detail"]["site_strategy_summary"]
        self.assertEqual(summary["channel"], "recorded")
        self.assertEqual(
            sum(summary["status_counts"].values()),
            len(d.site_strategies["strategies"]))
        self.assertEqual(stage["detail"]["strategy_status_counts"],
                         summary["status_counts"])
        self.assertNotIn("无条目", stage["one_line_reason"])
        self.assertIn("条目原文与依据随附",
                      stage["one_line_reason"])
        self.assertEqual(summary["disposition"]["channel"],
                         "recorded")
        self.assertEqual(summary["prompt"]["channel"],
                         "absent_named")
        self.assertIn("未供给 LLM prompt",
                      stage["one_line_reason"])
        text = render_deliberation_trace(d.deliberation_trace)
        first = summary["rows"][0]
        self.assertIn(f"场地策略 [{first['status']}/", text)
        self.assertIn(first["id"], text)
        self.assertIn("场地策略依据", text)
        self.assertIn("场地策略不声称", text)

    def test_candidate_shared_receipt_counts_real_key(self):
        out = ArchitectSession().design_candidates(
            _brief(), count=2,
            selected_candidate_id="cand_a_brief_faithful")
        trace = out["result"].decision.deliberation_trace
        summary = _stage(trace, "candidates")["detail"][
            "candidate_summary"]["site_strategies"]
        self.assertEqual(summary["channel"], "recorded")
        self.assertTrue(summary["status_counts"])
        self.assertEqual(
            sum(summary["status_counts"].values()),
            sum(len(v) for v in
                summary["strategy_ids_by_status"].values()))
        self.assertNotIn(
            "候选共享场地策略 无条目",
            _stage(trace, "candidates")["one_line_reason"])

    def test_absent_context_names_disposition_and_old_trace(self):
        d = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        stage = _stage(d.deliberation_trace)
        summary = stage["detail"]["site_strategy_summary"]
        self.assertEqual(stage["status"], "absent_named")
        self.assertEqual(summary["channel"], "absent_named")
        self.assertIsNone(summary["rows"])
        self.assertEqual(summary["disposition"]["channel"],
                         "recorded")
        self.assertIn("no_site_context",
                      summary["disposition"]["basis"])
        self.assertIn("SiteContext", stage["one_line_reason"])
        text = render_deliberation_trace(d.deliberation_trace)
        self.assertNotIn("场地策略 [", text)
        # a pre-211 trace (no site_strategy_summary) still
        # renders, inventing no strategy lines for it
        old = copy.deepcopy(
            ArchitectSession().design(_brief()).decision
            .deliberation_trace)
        _stage(old)["detail"].pop("site_strategy_summary")
        self.assertNotIn("场地策略 [",
                         render_deliberation_trace(old))

    def test_unresolved_disposition_and_prompt_named(self):
        d = _decision_dict()
        d["site_strategies"]["strategies"].append({
            "id": "borrow_view_e_unverified",
            "category": "borrow_view", "status": "blocked",
            "action": "state a view direction first",
            "target_edges": [], "target_compass": ["E"],
            "basis": [{"source": "site_context",
                       "detail": "no view stated"}],
            "not_claimed": ["that a view exists east"]})
        d["site_strategies"]["strategy_count"] += 1
        d["site_strategy_disposition"] = {
            "planner_consulted": True,
            "basis": "llm_capability_gaps_checked_for_strategy_id",
            "entries": [{
                "strategy_id": "borrow_view_e_unverified",
                "status": "blocked", "category": "borrow_view",
                "disposition": "unresolved_not_addressed"}],
            "counts": {"addressed_by_name": 0,
                       "unresolved_not_addressed": 1,
                       "not_consulted": 0},
            "proposed_ids_not_required_to_name": [],
            "note": "naming is not proof the side was sound"}
        d["site_strategy_prompt"] = {
            "supplied_to_llm_prompt": True, "chars": 1234,
            "strategy_ids_by_status": {
                "blocked": ["borrow_view_e_unverified"]},
            "entrance_edge_used": "south",
            "entrance_source": "caller-stated",
            "note": "final receipt re-derived"}
        trace = build_deliberation_trace(d)
        stage = _stage(trace)
        self.assertIn("blocked 1", stage["one_line_reason"])
        self.assertIn("unresolved_not_addressed 1",
                      stage["one_line_reason"])
        self.assertIn("已供给 LLM prompt（1234 字",
                      stage["one_line_reason"])
        text = render_deliberation_trace(trace)
        self.assertIn("场地策略未具名面对："
                      "borrow_view_e_unverified", text)
        self.assertIn("不证明被忽略", text)

    def test_malformed_site_channels_refused_by_name(self):
        base = _decision_dict()
        bad = copy.deepcopy(base)
        bad["site_strategies"] = {"entries": []}
        with self.assertRaisesRegex(
                ValueError, r"site_strategies\.strategies"):
            build_deliberation_trace(bad)
        bad = copy.deepcopy(base)
        bad["site_strategies"]["strategy_count"] += 1
        with self.assertRaisesRegex(
                ValueError, "strategy_count .* disagrees"):
            build_deliberation_trace(bad)
        bad = copy.deepcopy(base)
        bad["site_strategies"]["strategies"][0]["status"] = "maybe"
        with self.assertRaisesRegex(
                ValueError, "unknown status 'maybe'"):
            build_deliberation_trace(bad)
        bad = copy.deepcopy(base)
        bad["site_strategy_disposition"] = {
            "planner_consulted": True, "basis": "x",
            "entries": [], "counts": {"not_consulted": 2},
            "proposed_ids_not_required_to_name": [],
            "note": None}
        with self.assertRaisesRegex(
                ValueError, "disposition.counts .* disagrees"):
            build_deliberation_trace(bad)


if __name__ == "__main__":
    unittest.main()
